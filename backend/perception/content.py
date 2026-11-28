"""The second output channel: what the page *says*, not what it offers.

Perception has only ever returned interactive elements, and that turns out to
be half a page. Two consequences, both recorded before this module existed:

  * The billing replica's whole goal is to read an amount. The amount lives
    in the sixth cell of a table row, the column headings are in a different
    row, and nothing in the cell says what it is. No step could assert the
    amount was found, so `BILLING_TASK.success` checks that the right *page*
    was reached instead — a proxy for the goal, and openly labelled as one.
  * The railways search has `success=None` outright. Its results are a table
    of static text in a single-page app: the URL does not change, the title
    does not change, no row is interactive. There was nothing to assert
    against at all.

Both are the same missing channel. This module adds it, reading the same
DOMSnapshot the other two readers already use — no extra round trip.

Four shapes, because four shapes cover what a form-and-table portal actually
puts on a page:

  * **Headings**, with their level, so a planner can tell where it is.
  * **Tables**, with every row's cells paired to the column header above
    them. This is the one that solves the sixth-cell problem: `14,382` on its
    own is a number, and `("P/WITHIN", "14,382")` is an answer.
  * **Label/value pairs**, from definition lists, from `th`/`td` rows, and
    from the flattened table rows above.
  * **Prominent standalone values** — text set noticeably larger than the
    page's own baseline. A portal that wants you to see one number makes it
    big, and that is a signal available from computed styles for free.

Nothing here is interactive and nothing here gets an element id. Content is a
separate channel precisely so a planner cannot confuse "the page says 14,382"
with "there is a button called 14,382".
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median

from backend.perception.snapshot import TEXT_NODE, Document, visible

HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
CELL_TAGS = {"td", "th"}
HEADER_ROLES = {"columnheader", "rowheader"}
CELL_ROLES = {"cell", "gridcell", *HEADER_ROLES}

# How much larger than the page's own median text a value has to be set before
# it reads as deliberately prominent. Relative, not absolute, because a portal
# with 11px body text and a portal with 16px body text both have a "big
# number" and it is not the same number of pixels.
PROMINENCE_RATIO = 1.45
# Prominent *values* are short. A large paragraph is a large paragraph.
MAX_VALUE_CHARS = 40
# Repeated sibling records need at least this many to read as a list of rows.
MIN_RECORDS = 2

# A panel stacked out of flow above the page is transient UI, not content.
# Same test the other two snapshot readers use, so all three agree on what a
# floating panel is.
FLOATING_POSITIONS = {"absolute", "fixed"}
MIN_FLOAT_LEVEL = 5


@dataclass(frozen=True)
class Heading:
    level: int
    text: str


@dataclass(frozen=True)
class Row:
    """One row, already paired against the column headers above it.

    `cells` is ordered, so a row still reads left to right, and it is pairs,
    so no caller has to count columns to find out what a value means.
    """

    cells: tuple[tuple[str, str], ...]

    def get(self, header: str) -> str | None:
        for name, value in self.cells:
            if name == header:
                return value
        return None

    @property
    def values(self) -> tuple[str, ...]:
        return tuple(value for _, value in self.cells)


@dataclass(frozen=True)
class Table:
    headers: tuple[str, ...]
    rows: tuple[Row, ...]
    caption: str = ""


@dataclass(frozen=True)
class Pair:
    label: str
    value: str


@dataclass(frozen=True)
class Value:
    """A short piece of text the page has set noticeably larger than its own."""

    text: str
    font_size: float


@dataclass
class Content:
    headings: list[Heading] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    pairs: list[Pair] = field(default_factory=list)
    values: list[Value] = field(default_factory=list)
    #: Everything the page shows as text, in the order of the page, runs of
    #: spaces as one (2026-11-13). Not shown to a planner — the parts above
    #: are — but what an answer is checked against (`shows`): on Readings'
    #: book page the price was in plain text, in none of the parts above, and
    #: the right answer was refused twice (EVALUATION.md, 2026-11-13h).
    text: str = ""

    def __bool__(self) -> bool:
        return bool(self.headings or self.tables or self.pairs or self.values)

    def labelled(self, value: str) -> list[str]:
        """Every label this page attaches to a value. The lookup answer."""
        return [pair.label for pair in self.pairs if pair.value == value]

    def values_for(self, label: str) -> list[str]:
        """Every value this page gives that label, in the order they appear.

        A results table has one row per result, so a label like `Train No.`
        has as many values as there are trains. Reading only the first
        answered "which trains run?" with one train — on 2026-09-09 two came
        back and the finding named one of them (EVALUATION.md, 2026-09-18b).

        Duplicates are dropped, keeping the first: the same value in two rows
        of the same column is one answer said twice, and a table often
        repeats a value (both trains run `LAHORE CANTT KARACHI CANTT`).
        """
        found: list[str] = []
        for pair in self.pairs:
            if pair.label == label and pair.value not in found:
                found.append(pair.value)
        return found

    def rows_for(self, headers: Sequence[str]) -> list[tuple[str, ...]]:
        """Every table row that has a value under the first header, as its
        cells under each of these headers, in order, repeats kept.

        `values_for` reads one column and drops a repeated value, which is
        right for "which trains run?" and wrong for "how long does each take?":
        two trains with one journey time give two trains and one time, and
        anything pairing the two lists by position puts a time beside the wrong
        train (EVALUATION.md, 2026-10-05b). A row keeps one result's cells
        together, so nothing has to pair them. A header the row does not have
        reads as "".
        """
        if not headers:
            return []
        rows: list[tuple[str, ...]] = []
        for table in self.tables:
            for row in table.rows:
                if row.get(headers[0]):
                    rows.append(tuple(row.get(header) or "" for header in headers))
        return rows

    def value_for(self, label: str) -> str | None:
        """The first value for this label, for a label a page uses once.

        `values_for` is the one to use where a label can repeat.
        """
        values = self.values_for(label)
        return values[0] if values else None

    def says(self, text: str) -> bool:
        """Whether the text appears anywhere in the readable content.

        The blunt instrument, for a success condition that only needs to know
        the page mentions something at all.
        """
        text = text.strip()
        if not text:
            return False
        haystacks = [h.text for h in self.headings]
        haystacks += [v.text for v in self.values]
        for pair in self.pairs:
            haystacks += [pair.label, pair.value]
        for table in self.tables:
            haystacks += list(table.headers)
            for row in table.rows:
                haystacks += list(row.values)
        return any(text in h for h in haystacks)

    def shows(self, text: str) -> bool:
        """Whether the page shows this text, word for word, anywhere a person
        can read it: in the readable content, or in the page's visible text.

        For an answer the model gives (`OpenGoalPlanner`, `loop.carry_out`).
        Only spaces are evened out — a run of them is one, and one beside
        punctuation is none, since perception itself puts a space between two
        pieces of text the page shows joined (`Rs.` `3896`, read as
        "Rs. 3896"; EVALUATION.md, 2026-11-13i). Every letter, figure and stop
        must be as the page has it. Text the page hides — `display: none`, a
        script — is not in `text`, so it is never an answer. `says` stays the
        narrower check, for success conditions.
        """
        wanted = " ".join((text or "").split())
        if not wanted:
            return False
        return self.says(wanted) or _tight(wanted) in _tight(self.text)


    def as_shown(self, text: str) -> str | None:
        """The page's own words for text a reader retyped loosely, or None.

        A model copying "Rs.15,000/-" writes "Rs 15,000" or "rs. 15000", and
        each was refused and asked again, one paid call each (20 of 63 refusals
        on 26 Nov). The same letters and figures, in the same order, with only
        spaces and punctuation between them, are the same words: the page's
        version is returned, so what is kept is exactly what the page shows.
        Never inside a longer word or number ("15,000" is not in "115,000").
        """
        wanted = re.sub(r"[\W_]", "", (text or "").lower())
        if len(wanted) < 2 or len(text) > 160:
            return None
        pattern = r"[\W_]*".join(re.escape(char) for char in wanted)
        found = re.search(rf"(?<![^\W_]){pattern}(?![^\W_])", self.text, re.IGNORECASE)
        return found.group(0).strip() if found else None


#: A space beside a character that is neither a letter, a figure nor a space.
_BESIDE_PUNCTUATION = re.compile(r"\s*([^\w\s])\s*")


def _tight(text: str) -> str:
    """`text` with runs of spaces as one, and none beside punctuation."""
    return _BESIDE_PUNCTUATION.sub(r"\1", " ".join(text.split()))


#: Elements whose text is never on the screen, whatever their style says.
NOT_SHOWN = {"script", "style", "noscript", "template", "head", "title", "meta"}


def _page_text(document: Document, transient: set[int]) -> str:
    """The page's visible text, in document order, whitespace-collapsed.

    A text node counts if the browser laid it out (it has a box), and nothing
    above it is hidden or never shown. A floating panel's text is left out,
    as it is from the rest of the content (`_transient`)."""
    pieces: list[str] = []
    hidden: dict[int, bool] = {}

    def shown(node: int) -> bool:
        if node in hidden:
            return not hidden[node]
        style = document.styles.get(node)
        parent = document.parents[node] if node < len(document.parents) else -1
        out = ((style is not None and not visible(style))
               or (document.is_element(node) and document.tag(node) in NOT_SHOWN)
               or node in transient
               or (parent >= 0 and not shown(parent)))
        hidden[node] = out
        return not out

    for node in range(len(document)):
        if document.node_types[node] != TEXT_NODE or node not in document.bounds:
            continue
        value = document.node_values[node]
        if value.strip() and shown(node):
            pieces.append(value)
    return " ".join(" ".join(pieces).split())


def extract(document: Document | None) -> Content:
    """Read a page's readable content out of a parsed DOMSnapshot. Pure."""
    if document is None:
        return Content()

    transient = _transient(document)
    content = Content()
    content.headings = _headings(document, transient)
    content.tables = _adopt_headers(
        _tables(document, transient) + _record_lists(document, transient)
    )
    content.pairs = _pairs(document, content.tables, transient)
    content.values = _prominent(document, transient)
    content.text = _page_text(document, transient)
    return content


def _without_gutter(headers: tuple[str, ...], width: int) -> tuple[str, ...] | None:
    """`headers` cut to `width`, or None if they cannot be.

    A component library that scrolls a table's body adds a spacer column to
    the heading strip, the width of the scrollbar, with no text in it —
    Element UI calls it a gutter. The strip then has one cell more than every
    row beneath it.

    That is state, not markup: the same page pairs correctly when the body
    does not scroll. On 2026-09-17 a live railways run searched, found its
    train, and reported no answer at all, because the results heading strip
    had five cells to the body's four and the join below refused (EVALUATION.md,
    2026-09-17i). Only *empty* trailing cells are dropped, and only as many as
    the mismatch needs, so a real column is never discarded to force a fit.
    """
    if len(headers) == width:
        return headers
    if len(headers) < width:
        return None
    if any(cell.strip() for cell in headers[width:]):
        return None
    return headers[:width]


def _adopt_headers(tables: list[Table]) -> list[Table]:
    """Join a lone header row to the rows it names.

    A framework that builds a table out of `div`s builds the heading strip out
    of `div`s too, and it is a different group of them — a different class, a
    different parent — so it arrives here as a separate one-row table. The
    live railways results come out exactly like that: `Train No. | From/To |
    Time | Duration` in one, `2DN | LAHORE CANTT KARACHI CANTT | 08:04 06:20 |
    22 h 16 min` in the next, and neither means much without the other.

    Joined only when the widths match, once any empty trailing spacer cell is
    discounted (`_without_gutter`). A mismatch that is not a spacer leaves
    both alone rather than naming columns wrongly.
    """
    joined: list[Table] = []
    index = 0
    while index < len(tables):
        table = tables[index]
        following = tables[index + 1] if index + 1 < len(tables) else None
        widths = {len(row.cells) for row in following.rows} if following else set()
        headers = (
            _without_gutter(table.rows[0].values, widths.pop())
            if following is not None
            and not table.headers
            and not following.headers
            and len(table.rows) == 1
            and following.rows
            and len(widths) == 1
            else None
        )
        if headers is not None:
            joined.append(
                Table(
                    headers=headers,
                    rows=tuple(
                        Row(cells=tuple(zip(headers, row.values)))
                        for row in following.rows
                    ),
                    caption=following.caption,
                )
            )
            index += 2
            continue
        joined.append(table)
        index += 1
    return joined


def _transient(document: Document) -> set[int]:
    """Everything inside a floating panel — a picker, a dropdown, a menu.

    These are controls, and they already reach a planner through the
    interactive channel. Read as *content* they are worse than noise: the
    live railways date picker is a properly built `<table>` with `Sun`..`Sat`
    headers and six rows of days, so "the page has at least one row of
    results" was satisfied by opening a calendar. A success condition that a
    date picker can satisfy is not a success condition.

    The cost is that content genuinely inside a modal is skipped too. That is
    a real limitation and it is recorded in STATUS.md rather than guessed at
    here — a modal's content is also blocking content, and the loop's job
    with one of those is to dismiss it.
    """
    floating: set[int] = set()
    for node_index, style in document.styles.items():
        if style.get("position") not in FLOATING_POSITIONS:
            continue
        try:
            level = int(style.get("z-index") or "")
        except ValueError:
            continue
        if level >= MIN_FLOAT_LEVEL:
            floating |= document.subtree(node_index)
    return floating


# --- headings ---------------------------------------------------------------


def _headings(document: Document, transient: set[int]) -> list[Heading]:
    headings: list[Heading] = []
    for node_index in range(len(document)):
        if not document.is_element(node_index):
            continue
        if not _shown(document, node_index, transient):
            continue

        tag = document.tag(node_index)
        level = HEADING_TAGS.get(tag)
        if level is None and document.attribute(node_index, "role") == "heading":
            try:
                level = int(document.attribute(node_index, "aria-level") or 2)
            except ValueError:
                level = 2
        if level is None:
            continue

        text = document.text_of(node_index, limit=200)
        if text:
            headings.append(Heading(level=level, text=text))
    return headings


# --- tables -----------------------------------------------------------------


def _tables(document: Document, transient: set[int]) -> list[Table]:
    """Real `<table>` markup, and ARIA grids built out of `div`s."""
    tables: list[Table] = []
    for node_index in range(len(document)):
        if not document.is_element(node_index):
            continue
        tag = document.tag(node_index)
        role = document.attribute(node_index, "role")
        if tag != "table" and role not in {"table", "grid"}:
            continue
        if not _shown(document, node_index, transient):
            continue

        grid = _grid(document, node_index)
        if not grid:
            continue

        title, headers, body = _split_grid(grid)
        caption = ""
        for child in document.subtree(node_index):
            if document.tag(child) == "caption":
                caption = document.text_of(child, limit=200)
                break

        built = [_pair_row(headers, cells) for cells in body]
        tables.append(
            Table(headers=tuple(headers), rows=tuple(built), caption=caption or title)
        )
    return tables


# --- a table as the browser lays it out (2026-11-27) -------------------------
#
# A cell can span rows (`rowspan`) or columns (`colspan`). Read cell by cell, a
# row under a spanning cell is one cell short, and every value after the gap
# slides one column left: on the passport office's fee table "10 Years" was read
# as the serial number and "Rs.13,500/-" as the category, and the answer said
# the 36-page passport's fee beside the wrong period. NADRA's fee table names
# its columns over two rows ("Priorities" spanning Normal, Urgent, Executive).
# Laid out as a grid, each spanning cell fills every slot it covers, so every
# value sits under its own column, as a person sees it.


@dataclass(frozen=True, eq=False)
class _Cell:
    """One cell of the page; the same object fills every slot it spans."""

    header: bool
    text: str


#: A span larger than this is a page's mistake, not a layout.
MAX_SPAN = 50


def _span(document: Document, node_index: int, name: str) -> int:
    try:
        return max(1, min(int(document.attribute(node_index, name) or 1), MAX_SPAN))
    except ValueError:
        return 1


def _row_nodes(document: Document, table_index: int) -> list[int]:
    """The table's own shown rows, in order, nested tables' rows excluded."""
    rows: list[int] = []
    for node_index in sorted(document.subtree(table_index)):
        if node_index == table_index or not document.is_element(node_index):
            continue
        if document.tag(node_index) != "tr" and document.attribute(node_index, "role") != "row":
            continue
        if _nearest_table(document, node_index) != table_index:
            continue
        if _shown(document, node_index):
            rows.append(node_index)
    return rows


def _grid(document: Document, table_index: int) -> list[list[_Cell]]:
    """Every row as the slots a person sees, spanning cells repeated."""
    grid: list[list[_Cell]] = []
    from_above: dict[tuple[int, int], _Cell] = {}
    for row_node in _row_nodes(document, table_index):
        number = len(grid)
        row: list[_Cell] = []

        def carry_down() -> None:
            while (number, len(row)) in from_above:
                row.append(from_above.pop((number, len(row))))

        for child in document.children.get(row_node, ()):
            if not document.is_element(child):
                continue
            tag = document.tag(child)
            role = document.attribute(child, "role")
            if tag not in CELL_TAGS and role not in CELL_ROLES:
                continue
            carry_down()
            cell = _Cell(header=tag == "th" or role in HEADER_ROLES,
                         text=document.text_of(child, limit=200))
            down = _span(document, child, "rowspan")
            for _ in range(_span(document, child, "colspan")):
                for below in range(1, down):
                    from_above[(number + below, len(row))] = cell
                row.append(cell)
        carry_down()
        if row:
            grid.append(row)
    return grid


def _one_cell(row: list[_Cell]) -> bool:
    """A row that is one cell across the whole table: a title or a section."""
    return len(row) >= 2 and all(cell is row[0] for cell in row)


def _split_grid(
    grid: list[list[_Cell]],
) -> tuple[str, list[str], list[list[tuple[bool, str]]]]:
    """The table's title, its column names, and its body rows.

    A row names the columns only if every cell in it is a header cell with
    text, and it is not the last row, as before 2026-11-27. Two
    such rows in a row name the columns together, the lower one more exactly:
    NADRA's "Priorities" over "Urgent" names that column "Urgent". Where two
    columns would end with one name, each keeps its upper one too.
    """
    at = 0
    title = ""
    while at < len(grid) - 1 and _one_cell(grid[at]) and grid[at][0].header:
        title = title or grid[at][0].text
        at += 1
    heading_rows: list[list[_Cell]] = []
    while (at < len(grid) - 1
           and all(cell.header and cell.text for cell in grid[at])
           and not _one_cell(grid[at])):
        heading_rows.append(grid[at])
        at += 1

    width = max(len(row) for row in grid)
    parts: list[list[str]] = []
    for column in range(width):
        names: list[str] = []
        for row in heading_rows:
            text = row[column].text if column < len(row) else ""
            if text and text not in names:
                names.append(text)
        parts.append(names)
    headers = [names[-1] if names else "" for names in parts] if heading_rows else []
    repeated = {name for name in headers if name and headers.count(name) > 1}
    headers = [" ".join(parts[column]) if name in repeated else name
               for column, name in enumerate(headers)]

    body: list[list[tuple[bool, str]]] = []
    for row in grid[at:]:
        cells: list[_Cell] = []
        for cell in row:
            # Without column names a spanning cell is one piece of text, read once.
            if headers or not cells or cells[-1] is not cell:
                cells.append(cell)
        body.append([(cell.header, cell.text) for cell in cells])
    return title, headers, body


def _nearest_table(document: Document, node_index: int) -> int:
    for ancestor in document.ancestors(node_index):
        if document.tag(ancestor) == "table":
            return ancestor
        if document.attribute(ancestor, "role") in {"table", "grid"}:
            return ancestor
    return -1


def _pair_row(headers: list[str], cells: list[tuple[bool, str]]) -> Row:
    paired: list[tuple[str, str]] = []
    for position, (_, cell) in enumerate(cells):
        header = headers[position] if position < len(headers) else ""
        paired.append((header, cell))
    return Row(cells=tuple(paired))


def _record_lists(document: Document, transient: set[int]) -> list[Table]:
    """Rows built from repeated `div`s, which is how a SPA renders a table.

    A framework that renders results as a list of identically-classed
    containers has a table in every sense except the tag. Without this the
    railways results — the whole point of the search — are invisible for
    exactly the reason the dropdown was.
    """
    groups: dict[tuple[int, str, str], list[int]] = {}
    for node_index in range(len(document)):
        if not document.is_element(node_index):
            continue
        tag = document.tag(node_index)
        if tag in {"tr", "option", "script", "style"}:
            continue
        parent = document.parents[node_index]
        classes = document.attribute(node_index, "class").strip()
        if parent < 0 or not classes or node_index in transient:
            continue
        groups.setdefault((parent, tag, classes), []).append(node_index)

    tables: list[Table] = []
    for members in groups.values():
        if len(members) < MIN_RECORDS:
            continue
        if any(_nearest_table(document, m) >= 0 for m in members):
            continue  # a real table already covered it

        records = [_record_cells(document, m) for m in members]
        records = [r for r in records if len(r) >= 2]
        if len(records) < MIN_RECORDS:
            continue
        # Every record has to have the same shape, or this is a coincidence
        # of styling rather than a repeated row.
        widths = {len(r) for r in records}
        if len(widths) != 1:
            continue

        tables.append(
            Table(
                headers=(),
                rows=tuple(Row(cells=tuple(("", c) for c in r)) for r in records),
            )
        )
    return tables


def _record_cells(document: Document, node_index: int) -> list[str]:
    """The distinct text pieces inside one record, as its cells."""
    cells: list[str] = []
    for child in document.children.get(node_index, ()):
        if not document.is_element(child) or not _shown(document, child):
            continue
        text = document.text_of(child, limit=120)
        if text:
            cells.append(text)
    return cells


# --- label/value pairs ------------------------------------------------------


def _pairs(document: Document, tables: list[Table], transient: set[int]) -> list[Pair]:
    pairs: list[Pair] = []

    # Every table row, flattened against its headers. This is the one that
    # turns the billing replica's sixth cell into an answer.
    for table in tables:
        for row in table.rows:
            for header, value in row.cells:
                if header and value:
                    pairs.append(Pair(label=header, value=value))

    # The section a fact box's rows sit under, per table (2026-11-27): Wikipedia's
    # "• Megacity 13,004,135" means the population only under its "Population
    # (2023)" row, so the label carries it: "Population (2023) — Megacity".
    sections: dict[int, str] = {}
    first_rows: set[int] = set()
    for node_index in range(len(document)):
        if not document.is_element(node_index) or not _shown(document, node_index, transient):
            continue
        tag = document.tag(node_index)

        if tag == "dl":
            pairs += _definition_pairs(document, node_index)
        elif tag == "tr" or document.attribute(node_index, "role") == "row":
            table = _nearest_table(document, node_index)
            heading = _section_heading(document, node_index)
            if heading is not None:
                # A table's first row across it is its title, not a section.
                if table not in first_rows:
                    first_rows.add(table)
                else:
                    sections[table] = heading
                continue
            first_rows.add(table)
            section = sections.get(table, "")
            for pair in _header_cell_pairs(document, node_index):
                label = clean_label(pair.label)
                if section and label:
                    label = f"{section} — {label}"
                pairs.append(Pair(label=label or pair.label, value=pair.value))

    seen: set[tuple[str, str]] = set()
    unique: list[Pair] = []
    for pair in pairs:
        key = (pair.label, pair.value)
        if key not in seen:
            seen.add(key)
            unique.append(pair)
    return unique


#: A reference mark a page puts after a word: "[9]", "[ f ]", "[note 2]".
_REFERENCE = re.compile(r"\[\s*[\w ]{1,8}\s*\]")


def clean_label(text: str) -> str:
    """A label as a person would say it: no reference marks, no leading bullet."""
    text = _REFERENCE.sub("", text or "")
    text = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", " ".join(text.split())))
    return text.lstrip("•·-–— ").strip()


def _section_heading(document: Document, row_index: int) -> str | None:
    """The text of a row that is one header cell across the table, else None."""
    cells = [child for child in document.children.get(row_index, ())
             if document.is_element(child)
             and (document.tag(child) in CELL_TAGS
                  or document.attribute(child, "role") in CELL_ROLES)]
    if len(cells) != 1:
        return None
    only = cells[0]
    if document.tag(only) != "th" and document.attribute(only, "role") not in HEADER_ROLES:
        return None
    if _span(document, only, "colspan") < 2:
        return None
    return clean_label(document.text_of(only, limit=120)) or None


def _definition_pairs(document: Document, list_index: int) -> list[Pair]:
    pairs: list[Pair] = []
    label = ""
    for child in document.children.get(list_index, ()):
        tag = document.tag(child)
        if tag == "dt":
            label = document.text_of(child, limit=120)
        elif tag == "dd" and label:
            value = document.text_of(child, limit=200)
            if value:
                pairs.append(Pair(label=label, value=value))
    return pairs


def _header_cell_pairs(document: Document, row_index: int) -> list[Pair]:
    """`<th>Consumer name</th><td>...</td>` — a label and its value in a row.

    Repeats across the row, because a portal will happily put two or three
    label/value pairs side by side in one `tr`.
    """
    pairs: list[Pair] = []
    label = ""
    for child in document.children.get(row_index, ()):
        if not document.is_element(child):
            continue
        tag = document.tag(child)
        role = document.attribute(child, "role")
        text = document.text_of(child, limit=200)
        if tag == "th" or role in HEADER_ROLES:
            label = text
        elif (tag == "td" or role in CELL_ROLES) and label:
            if text:
                pairs.append(Pair(label=label, value=text))
            label = ""
    return pairs


# --- prominent values -------------------------------------------------------


def _prominent(document: Document, transient: set[int]) -> list[Value]:
    sizes: list[float] = []
    candidates: list[tuple[int, float]] = []

    for node_index, style in document.styles.items():
        if node_index in transient:
            continue
        if not document.is_element(node_index) or not visible(style):
            continue
        size = _px(style.get("font-size"))
        if size is None:
            continue
        # Only nodes with their own text, so a wrapper does not inherit its
        # child's prominence and get reported twice.
        if not _has_direct_text(document, node_index):
            continue
        sizes.append(size)
        candidates.append((node_index, size))

    if len(sizes) < 3:
        return []

    baseline = median(sizes)
    threshold = baseline * PROMINENCE_RATIO

    values: list[Value] = []
    seen: set[str] = set()
    for node_index, size in sorted(candidates, key=lambda c: -c[1]):
        if size < threshold:
            break
        if document.tag(node_index) in HEADING_TAGS:
            continue  # already reported as a heading
        text = document.text_of(node_index, limit=MAX_VALUE_CHARS + 1)
        if not text or len(text) > MAX_VALUE_CHARS or text in seen:
            continue
        seen.add(text)
        values.append(Value(text=text, font_size=size))
    return values


def _has_direct_text(document: Document, node_index: int) -> bool:
    return any(
        document.node_types[child] == 3 and document.node_values[child].strip()
        for child in document.children.get(node_index, ())
    )


def _px(value: str | None) -> float | None:
    if not value or not value.endswith("px"):
        return None
    try:
        return float(value[:-2])
    except ValueError:
        return None


def _shown(document: Document, node_index: int, transient: set[int] = frozenset()) -> bool:
    """Whether the node is displayed content. No box, or floating: neither."""
    if node_index in transient:
        return False
    style = document.styles.get(node_index)
    return style is not None and visible(style)
