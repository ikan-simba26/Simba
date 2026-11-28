"""Where card boxes may be, and what a payment page says after Pay
(2026-11-28, `pay_page.py`). Pure: no browser."""

import pytest

from backend.orchestrator.pay_page import Reading, card_page_problem, outcome, registrable


@pytest.mark.parametrize("host, owner", [
    ("www.readings.com.pk", "readings.com.pk"),
    ("js.stripe.com", "stripe.com"),
    ("checkout.stripe.dev", "stripe.dev"),
    ("dgip.gov.pk", "dgip.gov.pk"),
    ("pakrail.gov.pk", "pakrail.gov.pk"),
    ("ipg.bankalfalah.com", "bankalfalah.com"),
    ("example.co.uk", "example.co.uk"),
    ("localhost", "localhost"),
])
def test_the_owner_of_a_host(host, owner):
    assert registrable(host) == owner


@pytest.mark.parametrize("card, page, home", [
    # The shop's own form.
    ("https://www.readings.com.pk/checkout", "https://www.readings.com.pk/checkout", None),
    # Stripe's demo: the card form is js.stripe.com's, in a frame of checkout.stripe.dev.
    ("https://js.stripe.com/v3/embedded-checkout-inner.html", "https://checkout.stripe.dev/checkout",
     "https://checkout.stripe.dev/"),
    # A shop that sends the whole page to its payment company.
    ("https://ipg.gopayfast.com/pay", "https://ipg.gopayfast.com/pay", "https://shop.pk/"),
    # The shop's own other host.
    ("https://pay.readings.com.pk/", "https://www.readings.com.pk/cart", None),
    # A frame with no address of its own, and this computer.
    ("about:srcdoc", "data:text/html,x", None),
    ("http://127.0.0.1:5100/gateway/checkout", "http://127.0.0.1:5100/bill/pay", None),
])
def test_card_boxes_on_the_shop_or_a_known_payment_company_are_allowed(card, page, home):
    assert card_page_problem(card, page, home) is None


@pytest.mark.parametrize("card, page, home, bad", [
    ("https://secure-card-pay.xyz/form", "https://www.readings.com.pk/checkout", None,
     "secure-card-pay.xyz"),
    # Known name, but not over https.
    ("http://js.stripe.com/form", "https://shop.pk/checkout", None, "js.stripe.com"),
    # The page itself moved to a host that is neither the shop nor a payment company.
    ("https://readings-pay.top/card", "https://readings-pay.top/card", "https://www.readings.com.pk/",
     "readings-pay.top"),
    # A look-alike of a payment company is not that company.
    ("https://stripe.com.secure-pay.net/x", "https://shop.pk/", None, "stripe.com.secure-pay.net"),
])
def test_card_boxes_anywhere_else_are_not(card, page, home, bad):
    assert card_page_problem(card, page, home) == bad


FORM = Reading(lines=["Pure Glow Cream", "PKR 8,217.27", "Card information", "Pay",
                      "By paying you agree that declined payments may be retried",
                      "Thank you for shopping with us"],
               frames=["https://checkout.stripe.dev/checkout",
                       "https://js.stripe.com/v3/embedded-checkout-inner.html"])


def after(*lines, frames=()):
    return Reading(lines=[*FORM.lines, *lines], frames=[*FORM.frames, *frames])


def test_nothing_new_says_nothing():
    # "declined" and "thank you" were on the form before Pay: not an outcome.
    assert outcome(FORM, FORM).kind is None


def test_a_payment_company_saying_it_went_through():
    found = outcome(FORM, after("Payment successful"))
    assert (found.kind, found.said) == ("paid", "Payment successful")
    assert outcome(FORM, after("Thanks for your payment")).kind == "paid"


@pytest.mark.parametrize("sentence", [
    "Your card has been declined.",
    "Your card has insufficient funds.",
    "Your card has expired.",
    "Your card's security code is incorrect.",
    "Transaction failed: Do not honour",
])
def test_a_decline_in_the_banks_own_words(sentence):
    found = outcome(FORM, after(sentence))
    assert (found.kind, found.said) == ("declined", sentence)


def test_a_decline_beside_a_thank_you_is_a_decline():
    assert outcome(FORM, after("Thank you for your order", "Payment failed")).kind == "declined"


def test_a_banks_check_by_its_frame_or_its_words():
    assert outcome(FORM, after(frames=["https://hooks.stripe.com/3d_secure_2/hosted?x=1"])).kind \
        == "check"
    assert outcome(FORM, after("3D Secure 2 Test Page", "Complete authentication")).kind == "check"
    assert outcome(FORM, after("Enter the OTP sent to your phone")).kind == "check"
    # A new frame whose address only happens to hold the letters is not a check.
    assert outcome(FORM, after(frames=["https://shop.pk/places/map"])).kind is None


def test_a_form_saying_something_is_missing():
    found = outcome(FORM, after("Your email is incomplete."))
    assert (found.kind, found.said) == ("missing", "Your email is incomplete.")


def test_still_working():
    assert outcome(FORM, after("Processing…")).kind == "working"
