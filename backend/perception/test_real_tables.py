"""Tables as three real public pages lay them out (copied 2026-11-27).

Each fixture is the page's own table markup with only its classes and styles
taken off: the passport office's fee table (cells spanning two rows), NADRA's
fee table (column names over two rows), and Wikipedia's fact box (a title row,
sections, and a `<style>` inside a cell). Before 2026-11-27 the passport table's
second rows slid one column left, so "10 Years" read as a serial number and the
answer put a fee beside the wrong period.
"""

from playwright.sync_api import Page

from backend.perception.content import Content, clean_label
from backend.perception.serializer import read

PASSPORT = """<table><thead><tr><th>Sno.</th><th>Category</th><th>Period</th>
<th>Normal Fee</th><th>Urgent Fee</th></tr></thead><tbody>
<tr><td rowspan="2">1</td><td rowspan="2">36 Pages</td><td>5 Years</td><td>Rs.9,000/-</td><td>Rs.15,000/-</td></tr>
<tr><td>10 Years</td><td>Rs.13,500/-</td><td>Rs.22,500/-</td></tr>
<tr><td rowspan="2">2</td><td rowspan="2">72 Pages</td><td>5 Years</td><td>Rs.16,500/-</td><td>Rs.27,000/-</td></tr>
<tr><td>10 Years</td><td>Rs.24,750/-</td><td>Rs.40,500/-</td></tr></tbody></table>"""

NADRA = """<table><thead><tr><th rowspan="2">Identity Document Type</th><th colspan="3">Priorities</th></tr>
<tr><th>Normal</th><th>Urgent</th><th>Executive</th></tr></thead><tbody>
<tr><td>New CNIC</td><td><div><span>0/-</span><span>15 days</span></div></td>
<td><div><span>1,150/-</span><span>12 days</span></div></td><td><div><span>2,150/-</span><span>06 days</span></div></td></tr>
<tr><td>New Smart NIC</td><td><div><span>750/-</span><span>31 days</span></div></td>
<td><div><span>1,500/-</span><span>23 days</span></div></td><td><div><span>2,500/-</span><span>09 days</span></div></td></tr>
</tbody></table>"""

WIKIPEDIA = """<table><tbody>
<tr><th colspan="2"><div>Lahore</div><div><style>.mw-parser-output .hlist dl{margin:0}</style>Megacity</div></th></tr>
<tr><th>Country</th><td>Pakistan</td></tr>
<tr><th colspan="2">Population<div>&nbsp;(<span><a>2023</a></span>)<sup><a>[9]</a></sup></div></th></tr>
<tr><th><div>&nbsp;•&nbsp;<a>Megacity</a></div></th><td>13,004,135</td></tr>
<tr><th>&nbsp;•&nbsp;Metro&nbsp;density</th><td>7,339/km<sup>2</sup></td></tr>
<tr><th colspan="2">Time zone</th></tr>
<tr><th>Postal code</th><td>54000</td></tr>
</tbody></table>"""


def content_of(page: Page, markup: str) -> Content:
    page.set_content(f"<html><body>{markup}</body></html>")
    return read(page).content


def test_a_cell_spanning_two_rows_fills_both(page: Page) -> None:
    content = content_of(page, PASSPORT)

    assert content.rows_for(["Category", "Period", "Urgent Fee"]) == [
        ("36 Pages", "5 Years", "Rs.15,000/-"),
        ("36 Pages", "10 Years", "Rs.22,500/-"),
        ("72 Pages", "5 Years", "Rs.27,000/-"),
        ("72 Pages", "10 Years", "Rs.40,500/-"),
    ]


def test_every_urgent_fee_is_under_its_column(page: Page) -> None:
    content = content_of(page, PASSPORT)

    assert content.values_for("Urgent Fee") == [
        "Rs.15,000/-", "Rs.22,500/-", "Rs.27,000/-", "Rs.40,500/-"]
    assert "10 Years" not in content.values_for("Sno.")


def test_column_names_over_two_rows_name_each_column(page: Page) -> None:
    content = content_of(page, NADRA)
    table = content.tables[0]

    assert table.headers == ("Identity Document Type", "Normal", "Urgent", "Executive")
    assert content.rows_for(["Identity Document Type", "Urgent"]) == [
        ("New CNIC", "1,150/- 12 days"), ("New Smart NIC", "1,500/- 23 days")]


def test_a_fact_box_keeps_its_sections_and_drops_its_code(page: Page) -> None:
    content = content_of(page, WIKIPEDIA)

    assert content.value_for("Population (2023) — Megacity") == "13,004,135"
    assert content.value_for("Country") == "Pakistan"
    assert content.value_for("Time zone — Postal code") == "54000"
    everything = " ".join(p.label + " " + p.value for p in content.pairs)
    assert "mw-parser-output" not in everything
    assert all("mw-parser-output" not in " ".join(t.headers) + t.caption
               for t in content.tables)


def test_a_title_row_is_the_caption_not_the_column_names(page: Page) -> None:
    content = content_of(page, WIKIPEDIA)

    assert content.tables[0].headers == ()
    assert content.tables[0].caption.startswith("Lahore")


def test_a_label_reads_as_a_person_says_it() -> None:
    assert clean_label(" • Population ( 2023 ) [ 9 ]") == "Population (2023)"
    assert clean_label("1868 [ 148 ] [ f ]") == "1868"
