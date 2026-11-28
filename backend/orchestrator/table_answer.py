"""An answer laid out from the page's own table (2026-11-27).

When the values an answer gives are cells of one table on the page, the
closing screen shows that table's own rows, not the values in a line. On the
passport office's fee page the model gave "36 Pages | 5 Years | Rs.15,000/- |
10 Years | ..." and the screen showed "36 Pages, 5 Years, Rs.15,000/-, 10 Years
and 6 more": four urgent fees, with the labels from two rows run together, and
the person could not tell which fee went with which passport.

Everything shown is a cell of the page: nothing is retyped by a model. What is
chosen, and only that:

  * the rows: the ones the answer's values are in; when the goal names no row
    (nothing in it that tells one row from another), every row of the table,
    so a person asking "the urgent fee" sees all four; when the goal's words
    pick out some rows ("a new ID card": New CNIC, New Smart NIC), those;
  * the columns: the ones that say which row it is (Category, Period), then the
    value column the answer is in; when the goal names none of the value
    columns, every value column ("Normal", "Urgent", "Executive").
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.orchestrator import voice
from backend.perception.content import Content, Table
from shared.schema import Finding

#: A cell that holds money: a currency, the "/-" Pakistani prices end with, or
#: thousands with commas. "5 Years" is a period, which says which row it is.
_MONEY = re.compile(r"(?:\brs\.?|\bpkr|\busd|\$|£|€|₨)\s?\d|\d\s?/-|\b\d{1,3}(?:,\d{3})+\b",
                    re.IGNORECASE)
#: Columns that only number the rows.
_SERIAL = re.compile(r"^\s*(s\.?\s*no\.?|sr\.?\s*(no\.?)?|sno\.?|#|no\.?|serial)\s*$", re.IGNORECASE)
#: Words that never tell one row from another.
_COMMON = frozenset(
    "a an the of for to in on at by and or is are what how much many fee fees cost costs price "
    "prices me my i you your tell show find give get please do does on this that it its with "
    "much from page website site".split())
#: The most rows an answer lists; past it, the rows the answer named.
MOST_ROWS = 12


@dataclass(frozen=True)
class TableAnswer:
    findings: list[Finding]
    #: The cells the answer shows, for the proof to ring.
    values: list[str]
    sentence: str


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+|\d+", (text or "").lower()) if w not in _COMMON}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text or ""))


def _plain(text: str) -> str:
    return " ".join((text or "").split()).lower()


def _holds(cell: str, wanted: set[str]) -> str | None:
    """The answer value this cell is, or begins with, or None. NADRA's cells
    are "1,150/- 12 days" (the fee, then the time it takes), and a model gives
    the fee alone (2026-11-27)."""
    plain = _plain(cell)
    if plain in wanted:
        return plain
    return next((v for v in wanted if plain.startswith(v + " ")), None)


def _percent_column(table: Table, column: int) -> bool:
    """Most of the column's cells are a percentage ("+16.9%"): a measure, not a name."""
    cells = [row.values[column] for row in table.rows if column < len(row.values)
             and row.values[column].strip()]
    return bool(cells) and sum(bool(re.fullmatch(r"\s*[+\-−–]?\s*\d[\d.,]*\s*%\s*", c))
                               for c in cells) * 2 > len(cells)


def _value_column(table: Table, column: int) -> bool:
    """Most of the column's cells are amounts, counts or durations."""
    cells = [row.values[column] for row in table.rows if column < len(row.values)
             and row.values[column].strip() not in ("", "-", "—")]
    return bool(cells) and sum(bool(_MONEY.search(c)) for c in cells) * 2 > len(cells)


def _holding(content: Content, values: list[str]) -> tuple[Table, set[int]] | None:
    """The table with headers holding most of the values, and their columns."""
    wanted = {_plain(v) for v in values if v.strip()}
    best: tuple[int, Table, set[int]] | None = None
    for table in content.tables:
        if not table.headers or len(table.rows) < 2:
            continue
        columns: set[int] = set()
        hits = set()
        for row in table.rows:
            for column, value in enumerate(row.values):
                held = _holds(value, wanted)
                if held is not None:
                    hits.add(held)
                    columns.add(column)
        if hits and (best is None or len(hits) > best[0]):
            best = (len(hits), table, columns)
    if best is None:
        return None
    _, table, columns = best
    # Every value the answer gives must be a cell of this one table, or the
    # answer is not this table's to lay out.
    if any(all(_holds(v, {w}) is None for row in table.rows for v in row.values)
           for w in wanted):
        return None
    return table, columns


def from_table(content: Content | None, values: list[str], goal: str) -> TableAnswer | None:
    """The answer as rows of the page's own table, or None when its values are
    not all cells of one table with column names."""
    if content is None or not values:
        return None
    found = _holding(content, values)
    if found is None:
        return None
    table, answer_columns = found
    width = len(table.headers)
    goal_words = _words(goal)

    value_columns = [c for c in range(width) if _value_column(table, c)]
    which = [c for c in range(width) if c not in value_columns
             and not _SERIAL.match(table.headers[c]) and table.headers[c].strip()
             and not _percent_column(table, c)]
    named = [c for c in value_columns if _words(table.headers[c]) & goal_words
             and _words(table.headers[c]) - {"fee", "fees"}]
    answered = answer_columns & set(value_columns)
    shown_values = sorted(set(named) | answered) if named else value_columns
    if not shown_values:
        return None

    wanted = {_plain(v) for v in values}
    rows = list(table.rows)

    def identity(row) -> str:
        return " ".join(row.values[c] for c in which if c < len(row.values))

    picked = [row for row in rows if any(_holds(v, wanted) for v in row.values)]
    singled = [row for row in picked
               if _numbers(identity(row)) and _numbers(identity(row)) <= _numbers(goal)
               or (_words(identity(row)) and _words(identity(row)) <= goal_words)]
    # A table whose rows are years is a history: the answer is its own row,
    # not every year (2026-11-27, live Wikipedia: the 2023 population came with
    # the census of every decade since 1881).
    yearly = bool(rows) and all(re.fullmatch(r"\s*(1[6-9]|20)\d{2}\s*", identity(row) or "")
                                for row in rows)
    if singled:
        chosen = singled
    elif yearly and picked:
        chosen = picked
    else:
        sharing = [row for row in rows if _words(identity(row)) & goal_words]
        chosen = sharing or rows
    chosen = chosen[:MOST_ROWS]

    columns = which + [c for c in shown_values if c not in which]
    if not which:
        return None
    grid = [[row.values[c] if c < len(row.values) else "" for c in columns] for row in chosen]
    findings = []
    for index, column in enumerate(columns):
        cells = [line[index] for line in grid if line[index]]
        findings.append(Finding(label=table.headers[column],
                                value=voice.found(cells) if cells else "",
                                values=cells, rows=grid if index == 0 else []))
    shown = [line[i] for line in grid for i in range(len(which), len(columns)) if line[i]]
    return TableAnswer(findings=findings, values=shown,
                       sentence=voice.table_sentence(
                           [table.headers[c] for c in columns], grid, len(which)))
