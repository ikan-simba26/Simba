"""The task's contract and the action's contract (2026-11-24, the reliability
sprint, Missions 1 and 2).

* **What the person asked for** (`contract.intent_of`): the mandatory
  constraints a goal states — how many, which class, which day, which edition,
  from where to where — kept apart from what it leaves open. Checked against
  what the site's own page shows before any final screen
  (`contract.conflicts`): a page that shows a different class, day, edition
  or quantity is not offered as the thing asked for. A choice the person made
  later in the run is their new word on it (`Intent.chose`).

* **What the person agreed to** (`contract.ActionContract`): the website, the
  press, and the amounts and choices the final screen showed, as the page
  stated them. Read again straight after "Do it"; any difference
  (`contract.drift`) and the old yes does not stand.

* **What came of it** (`contract.outcome`): confirmed only by the site's own
  confirmation appearing *after* the press; refused when the site complains;
  anything else uncertain.

Pure: no browser, no planner.
"""

import datetime

import pytest

from backend.orchestrator import contract
from shared.schema import Detail

TODAY = datetime.date(2026, 11, 24)


# --- what the person asked for ---------------------------------------------------


def test_a_shopping_goal_asks_for_one_unless_it_says_how_many() -> None:
    assert contract.intent_of("Order The Alchemist, cash on delivery", TODAY).wanted["quantity"] == "1"
    assert contract.intent_of("Order 2 copies of The Alchemist", TODAY).wanted["quantity"] == "2"
    assert contract.intent_of("Buy three notebooks", TODAY).wanted["quantity"] == "3"
    assert contract.intent_of("Order The Alchemist", TODAY).kind == "shopping"


def test_a_travel_goal_keeps_its_stations_class_and_day() -> None:
    intent = contract.intent_of(
        "Book an economy seat on a train from Lahore to Karachi on 28 November", TODAY)
    assert intent.kind == "travel"
    assert intent.wanted["class"] == "economy"
    assert intent.wanted["date"] == "2026-11-28"
    assert intent.wanted["origin"] == "lahore"
    assert intent.wanted["destination"] == "karachi"
    assert "quantity" not in intent.wanted   # tickets: the site asks for passengers


def test_what_a_goal_leaves_open_is_unresolved_not_guessed() -> None:
    intent = contract.intent_of("Book a train from Lahore to Karachi", TODAY)
    assert "date" in intent.unresolved and "class" in intent.unresolved
    assert "date" not in intent.wanted and "class" not in intent.wanted


def test_an_edition_or_format_is_a_constraint() -> None:
    assert contract.intent_of("Order the 2nd edition of Clean Code", TODAY).wanted["edition"] == "2nd"
    assert contract.intent_of("Buy The Alchemist hardcover", TODAY).wanted["format"] == "hardcover"


def test_a_look_up_has_its_field() -> None:
    intent = contract.intent_of("Find the price of the book The Alchemist", TODAY)
    assert intent.kind == "lookup"
    assert intent.wanted["field"] == "price"


# --- the page against it ---------------------------------------------------------


def test_wrong_edition_is_a_conflict() -> None:
    intent = contract.intent_of("Order the 2nd edition of Clean Code", TODAY)
    said = contract.conflicts(intent, "Clean Code, 3rd Edition  Rs. 4,195  Qty 1", [])
    assert said and "edition" in said[0].lower()
    assert contract.conflicts(intent, "Clean Code, 2nd Edition  Rs. 4,195  Qty 1", []) == []


def test_wrong_format_is_a_conflict() -> None:
    intent = contract.intent_of("Buy The Alchemist hardcover", TODAY)
    assert contract.conflicts(intent, "The Alchemist (Paperback) Rs.2065", [])
    assert not contract.conflicts(intent, "The Alchemist (Hardcover) Rs.3065", [])


def test_wrong_class_is_a_conflict() -> None:
    intent = contract.intent_of("Book an economy seat from Lahore to Karachi", TODAY)
    said = contract.conflicts(intent, "6DN Green Line  Seat type: AC Business  Rs.11650", [])
    assert said and "class" in said[0].lower()
    assert not contract.conflicts(intent, "Seat type: Economy (Seat) Rs.5600", [], strict=False)
    # A page that names no class contradicts nothing (strict=False), but it
    # has not shown the class either: before a booking that is not a match
    # (2026-11-25, the second independent review).
    assert not contract.conflicts(intent, "Total Rs.5600", [], strict=False)
    assert any("class" in s for s in contract.conflicts(intent, "Total Rs.5600", []))


def test_wrong_date_is_a_conflict() -> None:
    intent = contract.intent_of("Train from Lahore to Karachi on 28 November, economy", TODAY)
    said = contract.conflicts(intent, "", [Detail(label="Date", value="29 Nov 2026")],
                              strict=False)
    assert said and "28" in said[0]
    assert not contract.conflicts(intent, "", [Detail(label="Travel date", value="28-11-2026")],
                                  strict=False)


def test_wrong_quantity_is_a_conflict() -> None:
    intent = contract.intent_of("Order The Alchemist, cash on delivery", TODAY)
    said = contract.conflicts(intent, "The Alchemist  Qty: 2  Total Rs. 4130", [])
    assert said and "2" in said[0]
    assert contract.conflicts(intent, "", [], quantities=["3"])
    assert not contract.conflicts(intent, "The Alchemist x 1  Total Rs. 2065", [], quantities=["1"])


def test_a_choice_the_person_made_is_their_new_word_and_a_site_change_is_not() -> None:
    intent = contract.intent_of("Book an economy seat from Lahore to Karachi", TODAY)
    # The site shows AC Standard although the goal said economy: refused.
    assert contract.conflicts(intent, "Seat type: AC Standard Rs.8700", [])
    # The person chose AC Standard when asked: that is what they want now.
    # (`by_person` since 2026-11-25: only the person's own answer changes a
    # requirement the goal stated; see the review tests below.)
    changed = intent.chose([Detail(label="Seat type", value="AC Standard")], by_person=True)
    assert changed.wanted["class"] == "ac standard"
    assert not contract.conflicts(changed, "Seat type: AC Standard Rs.8700", [], strict=False)
    # And the site then showing Economy is the changed choice: refused.
    assert contract.conflicts(changed, "Seat type: Economy Rs.5600", [])


# --- what the person agreed to -----------------------------------------------------


def agreed(**extra) -> contract.ActionContract:
    base = dict(host="shop.example", target="Place order", node=42,
                amounts=frozenset({"1450.00"}), choices=frozenset({("Seat type", "Economy")}))
    base.update(extra)
    return contract.ActionContract(**base)


def test_the_same_page_keeps_the_yes() -> None:
    assert contract.drift(agreed(), agreed()) == []
    # More amounts on the page (a delivery line appeared) with the agreed ones
    # still there: the yes stands.
    assert contract.drift(agreed(), agreed(amounts=frozenset({"1450.00", "0.00"}))) == []


def test_a_changed_price_loses_the_yes() -> None:
    said = contract.drift(agreed(), agreed(amounts=frozenset({"1650.00"})))
    assert said and "1,450" in said[0]


def test_a_changed_selection_loses_the_yes() -> None:
    said = contract.drift(agreed(), agreed(choices=frozenset()))
    assert said and "Economy" in said[0]


def test_another_website_or_a_missing_button_loses_the_yes() -> None:
    assert contract.drift(agreed(), agreed(host="pay.other.example"))
    assert contract.drift(agreed(), agreed(target=None, node=None))
    assert contract.drift(agreed(), agreed(target="Place order and pay"))


# --- what came of it -----------------------------------------------------------------


def test_confirmed_only_by_a_confirmation_that_is_new() -> None:
    assert contract.outcome("Checkout Total Rs 1450",
                            "Thank you for your order. Your order no. is 4711", []) == "confirmed"
    # A banner that said it before the press proves nothing.
    banner = "Thank you for your order! 10% off your next one. Checkout Total Rs 1450"
    assert contract.outcome(banner, banner + " Please wait", []) == "uncertain"


def test_refused_when_the_site_says_why() -> None:
    assert contract.outcome("Checkout", "Checkout",
                            ["Please add a delivery address."]) == "refused"


def test_a_page_that_moved_on_without_saying_is_uncertain() -> None:
    assert contract.outcome("Checkout", "Loading...", []) == "uncertain"


# --- the independent review of 2026-11-25 ------------------------------------------------
# ChatGPT ran these functions and found five ways a wrong action could pass. Each
# test below failed on the code of 2026-11-24 before its fix.


ECONOMY = "Book an economy seat on a train from Lahore to Karachi on 28 November"


def test_a_page_fact_cannot_override_the_goals_class() -> None:
    # A: the model picked AC Business, or the page showed it; the goal said economy.
    intent = contract.intent_of(ECONOMY, TODAY)
    later = intent.chose([Detail(label="Class", value="AC Business")])
    assert later.wanted["class"] == "economy"
    assert contract.conflicts(later, "Seat type: AC Business  Total: Rs.11650", [])


def test_a_page_fact_fills_only_what_the_goal_left_open() -> None:
    intent = contract.intent_of("Book a train from Lahore to Karachi on 28 November", TODAY)
    assert intent.chose([Detail(label="Class", value="Economy")]).wanted["class"] == "economy"
    # The goal's day stays the goal's.
    assert intent.chose([Detail(label="Date", value="29 Nov 2026")]).wanted["date"] == "2026-11-28"


def test_the_selected_class_is_checked_not_any_class_on_the_page() -> None:
    # B: both classes are on the page; the one selected is AC Business.
    intent = contract.intent_of(ECONOMY, TODAY)
    text = "Fares  Economy Rs.5600  AC Business Rs.11650\nSeat type: AC Business\nTotal: Rs.11650"
    said = contract.conflicts(intent, text, [])
    assert said and "ac business" in said[0].lower(), said
    assert not contract.conflicts(intent, text.replace("Seat type: AC Business",
                                                       "Seat type: Economy"), [],
                                  strict=False)


def test_a_selected_element_says_which_class() -> None:
    intent = contract.intent_of(ECONOMY, TODAY)
    text = "Economy Rs.5600  AC Business Rs.11650"
    assert contract.conflicts(intent, text, [], selected=["AC Business"])
    assert not contract.conflicts(intent, text, [], selected=["Economy (Seat)"], strict=False)


def test_several_classes_and_none_selected_is_not_taken_as_right() -> None:
    intent = contract.intent_of(ECONOMY, TODAY)
    said = contract.conflicts(intent, "Economy Rs.5600  AC Business Rs.11650  Total: Rs.11650", [])
    assert said and "which" in said[0].lower(), said


def test_the_selected_edition_is_the_items_own() -> None:
    intent = contract.intent_of("Order the 2nd edition of Clean Code", TODAY)
    text = "Clean Code, 3rd Edition x 1  Rs. 4,195\nYou may also like: Clean Code, 2nd Edition"
    assert contract.conflicts(intent, text, [Detail(label="Item", value="Clean Code, 3rd Edition")])
    assert not contract.conflicts(
        intent, text.replace("3rd Edition x 1", "2nd Edition x 1"),
        [Detail(label="Item", value="Clean Code, 2nd Edition")])


def test_several_editions_and_none_named_by_the_item_is_not_taken_as_right() -> None:
    intent = contract.intent_of("Order the 2nd edition of Clean Code", TODAY)
    said = contract.conflicts(intent, "Clean Code 3rd Edition x 1\nAlso: Clean Code 2nd Edition", [])
    assert said and "which" in said[0].lower(), said


def test_the_selected_date_in_the_page_is_checked() -> None:
    intent = contract.intent_of(ECONOMY, TODAY)
    said = contract.conflicts(intent, "Departure date: 29-11-2026\nOther days: 28-11-2026", [],
                              strict=False)
    assert said and "28" in said[0], said


def test_a_named_train_must_be_the_selected_one() -> None:
    intent = contract.intent_of(
        "Book an economy seat on the Green Line from Lahore to Karachi on 28 November", TODAY)
    assert intent.wanted["train"] == "green line"
    text = "6DN Green Line Rs.5600\n8UP Karakoram Express Rs.5100"
    assert contract.conflicts(intent, text, [Detail(label="Train", value="8UP Karakoram Express")])
    assert not contract.conflicts(intent, text, [Detail(label="Train", value="6DN Green Line")],
                                  strict=False)


def test_a_price_limit_is_checked_against_the_selected_total() -> None:
    intent = contract.intent_of("Order The Alchemist for under Rs 2000", TODAY)
    assert intent.wanted["most"] == "2000.00"
    text = "You may also like Rs 1,500\nThe Alchemist x 1\nOrder total: Rs 2,450"
    said = contract.conflicts(intent, text, [])
    assert said and "2,450" in said[0], said
    assert not contract.conflicts(intent, text.replace("2,450", "1,950"), [])


def test_the_total_is_the_labelled_one_not_any_amount() -> None:
    assert contract.total_of("You may also like Rs 999\nOrder total: Rs 1,450") == "1450.00"
    assert contract.total_of("Subtotal Rs. 1,300\nDelivery Rs. 150\nGrand Total Rs. 1,450") \
        == "1450.00"
    assert contract.total_of("Economy Rs.5600 AC Business Rs.11650") is None


def test_a_changed_total_loses_the_yes_though_the_old_amount_is_still_there() -> None:
    # C: Rs 5,600 is still on the page (another train's fare); the total is now 5,900.
    before = agreed(amounts=frozenset({"5600.00"}), total="5600.00")
    now = agreed(amounts=frozenset({"5600.00", "5900.00"}), total="5900.00")
    said = contract.drift(before, now)
    assert said and "5,900" in " ".join(said), said
    # A total that can no longer be read is not the one agreed to either.
    assert contract.drift(before, agreed(amounts=frozenset({"5600.00"}), total=None))


def test_a_changed_item_loses_the_yes() -> None:
    said = contract.drift(agreed(item="The Alchemist"), agreed(item="The Alchemist (Deluxe)"))
    assert said


def test_another_target_with_the_same_words_loses_the_yes() -> None:
    # D: the same words, a different form or destination.
    place = ("button", "submit", "post", "https://shop.example/order")
    other = ("button", "submit", "post", "https://shop.example/subscribe")
    assert contract.drift(agreed(effect=place), agreed(effect=other))
    # The page drew the same button again (a new node, the same effect): it stands.
    assert contract.drift(agreed(effect=place, node=42), agreed(effect=place, node=97)) == []


def test_a_bare_thank_you_is_not_proof_of_this_order() -> None:
    # E: a new "Thank you for your order" with no number and no item.
    said = contract.judge("Checkout Total: Rs 1450", "Thank you for your order.", [])
    assert said.kind == "uncertain" and said.why, said


def test_a_new_reference_confirms_and_is_kept() -> None:
    said = contract.judge("Checkout Total: Rs 1450",
                          "Thank you for your order. Your order no. is 4711", [])
    assert said.kind == "confirmed" and said.reference == "4711", said


def test_an_old_reference_on_the_page_is_not_this_attempt() -> None:
    before = "Your last order no. is 4711. Checkout Total: Rs 1450"
    said = contract.judge(before, before + " Thank you for your order.", [])
    assert said.kind == "uncertain", said


def test_a_confirmation_for_another_total_is_not_this_order() -> None:
    said = contract.judge("Checkout Total: Rs 1450",
                          "Thank you for your order. Order no. 4712. Order total: Rs 2,900", [],
                          agreed=agreed(total="1450.00"))
    assert said.kind == "uncertain" and "2,900" in said.why, said


def test_a_confirmation_that_names_the_item_confirms() -> None:
    said = contract.judge("Checkout", "Thank you for your order! The Alchemist is on its way.",
                          [], agreed=agreed(item="The Alchemist"))
    assert said.kind == "confirmed", said


# --- the second independent review of 2026-11-25 ------------------------------------------
# ChatGPT inspected rc-2026-11-25 and found three more ways a wrong outcome could
# pass. Each test below failed on that tag.


def test_a_review_without_the_class_is_not_a_verified_match() -> None:
    # 2: "Economy" is nowhere on the review; it used to pass as "no conflict".
    intent = contract.intent_of(ECONOMY, TODAY)
    review = "Lahore Jn to Karachi Cantt\nDeparture date: 28-11-2026\nTotal: Rs.5600"
    said = contract.conflicts(intent, review, [])
    assert said and any("class" in s for s in said), said
    statuses = {f.key: f.status for f in contract.assess(intent, review, [])}
    assert statuses == {"class": "missing", "date": "match", "origin": "match",
                        "destination": "match"}, statuses
    # With the class shown, every requirement is a verified match.
    assert contract.conflicts(intent, review + "\nSeat type: Economy", []) == []


def test_a_review_without_the_day_is_not_verified() -> None:
    intent = contract.intent_of(ECONOMY, TODAY)
    said = contract.conflicts(intent, "Seat type: Economy\nTotal: Rs.5600", [])
    assert len(said) == 1 and "28 November" in said[0], said
    # The stations are read, and reported missing, but do not stop a booking
    # whose pages name the train instead (`contract.material`).
    statuses = {f.key: f.status for f in contract.assess(intent, "Seat type: Economy", [])}
    assert statuses["origin"] == statuses["destination"] == "missing"


def test_the_stations_and_day_may_come_from_the_page_behind_a_dialog() -> None:
    # The class dialog shows the class; the search summary behind it the trip.
    intent = contract.intent_of(ECONOMY, TODAY)
    behind = "LAHORE JN -> KARACHI CANTT  Sat, 28 Nov 2026  6DN Green Line"
    assert contract.conflicts(intent, "Seat type: Economy", [], context=behind) == []
    # But never the class: a fare table behind it names every class.
    assert contract.conflicts(intent, "Total: Rs.5600", [],
                              context=behind + " Economy Rs.5600 AC Business Rs.11650")


def test_the_quantity_must_be_shown_when_more_than_one_was_asked() -> None:
    intent = contract.intent_of("Order 2 copies of The Alchemist", TODAY)
    assert contract.conflicts(intent, "The Alchemist  Total Rs. 4130", [])
    assert not contract.conflicts(intent, "The Alchemist  Qty: 2  Total Rs. 4130", [])
    # One copy, a page silent on it: an order holds one unless it says otherwise.
    one = contract.intent_of("Order The Alchemist", TODAY)
    assert not contract.conflicts(one, "The Alchemist  Total Rs. 2065", [])


def test_a_price_limit_needs_the_total_to_be_shown() -> None:
    intent = contract.intent_of("Order The Alchemist for under Rs 2000", TODAY)
    assert contract.conflicts(intent, "The Alchemist  Rs 1,500  Rs 2,450", [])


def test_a_confirmation_naming_the_item_only_in_a_recommendation_is_not_proof() -> None:
    # 1: a new generic "order placed" with the book named only further down,
    # in "You may also like".
    after = ("Your order has been placed.\n" + "Free delivery on orders above Rs 2000. " * 12
             + "\nYou may also like\nThe Alchemist  Rs.2065\nVeronika Decides to Die  Rs.1595")
    said = contract.judge("Checkout  The Alchemist  Total: Rs.2065", after, [],
                          agreed=agreed(item="The Alchemist", total="2065.00"))
    assert said.kind == "uncertain", said


def test_a_confirmation_far_from_the_item_is_not_proof() -> None:
    after = ("Thank you for your order!\n" + "Lorem ipsum dolor sit amet. " * 40
             + "\nBestsellers: The Alchemist")
    said = contract.judge("Checkout", after, [], agreed=agreed(item="The Alchemist"))
    assert said.kind == "uncertain", said


def test_a_reference_far_from_the_confirmation_is_not_this_order() -> None:
    after = ("Thank you for your order!\n" + "Lorem ipsum dolor sit amet. " * 40
             + "\nCall us, ticket no. 88123 for complaints")
    said = contract.judge("Checkout", after, [])
    assert said.kind == "uncertain", said


def test_the_item_and_total_beside_the_confirmation_confirm() -> None:
    after = "Thank you for your order! The Alchemist x 1. Order total: Rs.2,065"
    said = contract.judge("Checkout  Total: Rs.2065", after, [],
                          agreed=agreed(item="The Alchemist", total="2065.00"))
    assert said.kind == "confirmed", said


def test_the_item_beside_the_confirmation_without_the_agreed_total_is_uncertain() -> None:
    # The total was agreed; a confirmation that names the book but states
    # another amount, or none where one was agreed, does not tie to it.
    after = "Thank you for your order! The Alchemist is on its way. Order total: Rs.4,130"
    said = contract.judge("Checkout  Total: Rs.2065", after, [],
                          agreed=agreed(item="The Alchemist", total="2065.00"))
    assert said.kind == "uncertain", said


# --- the way to pay the goal names (2026-11-28, live Readings) -----------------------------
# "Order The Alchemist by Paulo Coelho and pay by credit card" reached a final
# screen with "Cash On Delivery Rs.1534" chosen: the goal's way to pay was not a
# requirement, so nothing held it.


@pytest.mark.parametrize("goal, way", [
    ("Order The Alchemist by Paulo Coelho and pay by credit card", "card"),
    ("Buy a kettle, pay with my debit card", "card"),
    ("Order Gitanjali on Readings, cash on delivery", "cash"),
    ("Order the book and pay with JazzCash", "jazzcash"),
    ("Buy it with Easypaisa", "easypaisa"),
    ("Order the book, I'll pay by bank transfer", "bank"),
])
def test_the_way_to_pay_is_a_requirement(goal, way) -> None:
    assert contract.intent_of(goal, TODAY).wanted["payment"] == way


def test_no_way_named_is_no_requirement() -> None:
    assert "payment" not in contract.intent_of("Order The Alchemist", TODAY).wanted


def test_a_page_with_another_way_chosen_is_a_conflict() -> None:
    intent = contract.intent_of("Order The Alchemist and pay by credit card", TODAY)
    said = contract.conflicts(intent, "The Alchemist Rs.1384 Cash On Delivery Rs.1534 Change "
                                      "Place Order", [], selected=["Cash On Delivery Rs.1534"])
    assert said and "cash on delivery" in said[0].lower() and "card" in said[0].lower()
    assert not contract.conflicts(intent, "The Alchemist Rs.1384 Credit or Debit Card",
                                  [], selected=["Credit or Debit Card"])


def test_a_nav_link_about_card_discounts_is_not_a_way_to_pay() -> None:
    intent = contract.intent_of("Order The Alchemist, cash on delivery", TODAY)
    text = "Bank Card Discounts  Send Gift Card  The Alchemist Rs.1384  Cash On Delivery Rs.1534"
    assert not contract.conflicts(intent, text, [], selected=["Cash On Delivery Rs.1534"])


def test_the_persons_own_answer_changes_the_way() -> None:
    intent = contract.intent_of("Order The Alchemist and pay by credit card", TODAY)
    paying = [Detail(label="Paying", value="Cash on delivery")]
    assert intent.chose(paying).wanted["payment"] == "card"
    assert intent.chose(paying, by_person=True).wanted["payment"] == "cash"
