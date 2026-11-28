"""A round button or a tick box with no name of its own takes the words of the
row it sits in (2026-11-28). Written before the code.

Live Readings, 28 Nov: its "Select a payment method" panel is five rows, each
a clickable box holding an icon, the method's name in a `<span>` and, on the
right, a read-only radio with no label. SIMBA read four nameless radios and one
inferred "Credit or Debit Card" button, so neither the model nor the code could
tell cash from JazzCash. The markup below is that panel's, as Readings' own
code builds it."""

from playwright.sync_api import Page

from backend.perception.serializer import read

ROW = ('<div onclick="0" style="display:flex;cursor:pointer;justify-content:space-between;'
       'padding:12px"><div style="display:flex;gap:12px"><svg width="32" height="20">'
       '<rect width="32" height="20"/></svg><div><span>{name}</span></div></div>'
       '<div>{right}</div></div>')
RADIO = '<input type="radio" name="{group}" readonly {checked}>'
ARROW = '<svg width="16" height="16"><path d="M0 0L8 8L0 16"/></svg>'

PANEL = ("<h2>Select a payment method</h2>"
         + ROW.format(name="Cash", right=RADIO.format(group="paymentMethod", checked="checked"))
         + ROW.format(name="Bank Transfer", right=RADIO.format(group="onlinePaymentMethod",
                                                              checked=""))
         + ROW.format(name="Credit or Debit Card", right=ARROW)
         + ROW.format(name="JazzCash", right=RADIO.format(group="onlinePaymentMethod", checked=""))
         + ROW.format(name="Easypaisa", right=RADIO.format(group="onlinePaymentMethod",
                                                          checked=""))
         + "<button>Place Order</button>")


def test_a_nameless_radio_takes_its_rows_words(page: Page) -> None:
    page.set_content(PANEL)
    named = [(e.role, e.label, e.value) for e in read(page).elements]
    assert ("radio", "Cash", "checked") in named
    assert ("radio", "Bank Transfer", "") in named
    assert ("radio", "JazzCash", "") in named
    assert ("radio", "Easypaisa", "") in named
    assert any(label == "Credit or Debit Card" for _, label, _ in named)
    assert not any(role == "radio" and not label for role, label, _ in named)


def test_a_radio_with_its_own_label_keeps_it(page: Page) -> None:
    page.set_content('<div style="cursor:pointer"><span>Fast delivery</span>'
                     '<input type="radio" id="r" name="d"><label for="r">Express</label></div>')
    radios = [e for e in read(page).elements if e.role == "radio"]
    assert [e.label for e in radios] == ["Express"]


def test_a_row_with_too_many_words_names_nothing(page: Page) -> None:
    long = "word " * 40
    page.set_content(f'<div><p>{long}</p><input type="radio" name="x"></div>')
    radios = [e for e in read(page).elements if e.role == "radio"]
    assert [e.label for e in radios] == [""]
