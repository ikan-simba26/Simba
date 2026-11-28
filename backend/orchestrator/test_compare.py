"""Comparing listings by arithmetic (2026-11-27), with names and prices as the
real Daraz, PakWheels, PriceOye and OLX pages wrote them."""

import pytest

from backend.orchestrator import compare
from backend.orchestrator.compare import (amount, choose, is_accessory, limit_of, relevant,
                                          sentence, wanted_order, year_of)


def test_amounts_as_pakistani_sites_write_them() -> None:
    assert amount("Rs. 12,899") == 12899
    assert amount("PKR 24 lacs") == 2_400_000
    assert amount("PKR 27.5 lacs") == 2_750_000
    assert amount("PKR 3,400,000") == 3_400_000
    assert amount("1.2 crore") == 12_000_000
    assert amount("Rs.15,000/-") == 15000
    assert amount("£14.19") == 14.19
    assert amount("Model 2019") is None


def test_a_limit_the_goal_sets() -> None:
    assert limit_of("Compare Samsung phones under Rs 50,000") == 50000
    assert limit_of("used laptops below 80k in Lahore") == 80000
    assert limit_of("cars within 30 lacs") == 3_000_000
    assert limit_of("Compare Casio watches") is None


def test_a_battery_is_not_a_laptop_but_is_a_battery() -> None:
    assert is_accessory("Dell Latitude 5490 battery original", "used laptop")
    assert not is_accessory("Dell Latitude 5490 i5 8th gen", "used laptop")
    assert not is_accessory("Duracell AA battery pack", "AA battery")


def test_the_cheapest_laptop_is_not_the_battery() -> None:
    listed = [("HP EliteBook 840 G5 i5", "Rs 65,000"),
              ("Dell laptop battery 4 cell", "Rs 3,500"),
              ("Lenovo ThinkPad T480", "Rs 58,000"),
              ("MacBook Air 2017", "Rs 95,000")]
    choice = choose(listed, "Compare used laptops under 80,000 and tell me the cheapest",
                    "used laptops")

    assert choice is not None
    assert choice.chosen.name == "Lenovo ThinkPad T480"
    # Within the limit first, then the one over it; the battery is not a laptop.
    assert [o.name for o in choice.options] == ["Lenovo ThinkPad T480", "HP EliteBook 840 G5 i5",
                                                "MacBook Air 2017"]
    assert choice.left_out == 1


def test_cars_in_lacs_compare_by_their_real_amounts() -> None:
    listed = [("Suzuki Alto 2019 VXR", "PKR 24 lacs"), ("Suzuki Alto 2022 L Upgrade", "PKR 33 lacs"),
              ("Suzuki Alto 2006 VXR (CNG)", "PKR 1,030,000")]
    cheapest = choose(listed, "Compare used Suzuki Alto cars and find the cheapest", "Suzuki Alto")
    newest = choose(listed, "Which is the newest Suzuki Alto?", "Suzuki Alto")

    assert cheapest is not None and cheapest.chosen.name == "Suzuki Alto 2006 VXR (CNG)"
    assert newest is not None and newest.chosen.name == "Suzuki Alto 2022 L Upgrade"
    assert year_of("Suzuki Alto 2019 VXR") == 2019


def test_a_goal_that_asks_no_order_is_left_to_the_model() -> None:
    assert choose([("A", "Rs 1"), ("B", "Rs 2")], "Compare these phones", "phones") is None


def test_the_sentence_says_names_and_prices_as_the_page_wrote_them() -> None:
    listed = [("Casio F-91W", "Rs. 8,090"), ("Casio Vintage-Style Digital", "Rs. 639"),
              ("Casio AE-1200WH", "Rs. 12,899")]
    choice = choose(listed, "Compare Casio watches and tell me the cheapest", "Casio watch")

    assert choice is not None
    assert sentence(choice) == (
        "The cheapest I found is Casio Vintage-Style Digital, at Rs. 639, compared with "
        "Casio F-91W at Rs. 8,090 and Casio AE-1200WH at Rs. 12,899; nothing was ordered.")


def test_earphones_and_a_fitness_band_are_not_samsung_phones() -> None:
    """Live PriceOye, 27 Nov: both were compared as Samsung phones."""
    assert not relevant("P9 Wireless On-Ear Stereo Earphones", "Samsung phones")
    assert not relevant("Samsung Galaxy Fit 3 (1 Year Brand Warranty)", "Samsung phones")
    assert not relevant("Samsung Galaxy Buds FE", "Samsung phones")
    assert relevant("Samsung Galaxy A08", "Samsung phones")


def test_a_toy_is_not_a_casio_watch() -> None:
    """Live Daraz, 27 Nov: a Spiderman "Wrist" toy compared as a Casio wrist watch."""
    toy = ("Spider web shooter- Spiderman Web Shooterr Toy Kids Plastic Spiderman Launcher "
           "Gloves Wrist Toys Set")
    assert not relevant(toy, "Casio men's wrist watches")
    assert relevant("Original Casio F-91W Digital Watch for Men", "Casio men's wrist watches")
    assert relevant("Casio Vintage-Style Chronograph Digital", "Casio men's wrist watches")


def test_a_car_must_be_the_make_and_model_asked_for() -> None:
    assert relevant("Suzuki Alto 2019 VXR", "used Suzuki Alto cars")
    assert not relevant("Suzuki Cultus 2019 VXL", "used Suzuki Alto cars")


def test_nothing_within_the_limit_is_said_plainly() -> None:
    listed = [("Samsung Galaxy A08", "Rs 55,999"), ("Samsung Galaxy A18", "Rs 99,999"),
              ("P9 Wireless On-Ear Stereo Earphones", "Rs 945")]
    choice = choose(listed, "Compare Samsung phones under Rs 50,000 on priceoye.pk and tell me "
                    "the cheapest", "Samsung phones")

    assert choice is not None and choice.over == "under Rs 50,000"
    assert sentence(choice) == (
        "Nothing listed is under Rs 50,000; the closest I found is Samsung Galaxy A08, at "
        "Rs 55,999, compared with Samsung Galaxy A18 at Rs 99,999; nothing was ordered.")


def test_by_price_and_model_year_is_by_price_lowest_first() -> None:
    assert wanted_order("Compare used Suzuki Alto cars in Lahore", "price and model year") ==         "cheapest"
    assert wanted_order("Compare these", None) is None


def test_the_currency_after_the_amount() -> None:
    """mega.pk, 27 Nov: "53,999 - PKR"."""
    assert amount("53,999 - PKR") == 53999
    assert amount("33,999 PKR") == 33999
    choice = choose([("Infinix Hot 60i 6GB", "53,999 - PKR"), ("Infinix Smart 9", "24,999 - PKR"),
                     ("Infinix Hot 50", "33,499 - PKR")],
                    "Compare Infinix phones under Rs 40,000 on mega.pk and tell me the cheapest",
                    "Infinix phones")
    assert choice is not None and choice.chosen.name == "Infinix Smart 9"


def test_long_names_are_said_in_a_sentence_short_enough_to_show() -> None:
    long_names = [(f"Infinix Hot 60i 6GB RAM 128GB Storage PTA Approved variant {n}", f"{n}3,999 - PKR")
                  for n in range(5, 9)]
    choice = choose(long_names, "Compare Infinix phones under Rs 40,000 and tell me the cheapest",
                    "Infinix phones")
    assert choice is not None and choice.over == "under Rs 40,000"
    said = sentence(choice)
    assert len(said) <= 300 and said.startswith("Nothing listed is under Rs 40,000; the closest")


# --- a book searched by its title (2026-11-28, live Readings) ------------------------------

@pytest.mark.parametrize("typed, goal, searched", [
    ("The Alchemist Paulo Coelho", "Order The Alchemist by Paulo Coelho and pay by credit card",
     "The Alchemist"),
    ("The Alchemist by Paulo Coelho", "order the alchemist by paulo coelho", "The Alchemist"),
    ("Atomic Habits James Clear", "Buy Atomic Habits by James Clear, cash on delivery",
     "Atomic Habits"),
    # Nothing to leave out, or too little left.
    ("The Alchemist", "Order The Alchemist by Paulo Coelho", "The Alchemist"),
    ("Coelho", "books by Paulo Coelho", "Coelho"),
    # "by card" is a way to pay, not an author.
    ("kettle card", "Order a kettle and pay by card", "kettle card"),
])
def test_a_book_is_searched_by_its_title(typed, goal, searched):
    assert compare.without_author(typed, goal) == searched
