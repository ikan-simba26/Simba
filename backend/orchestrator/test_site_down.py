"""A website that says it is down is stopped on with that reason (2026-11-25,
gutenberg.org showed a maintenance notice; SIMBA stopped without an answer,
rightly, but said "I couldn't do this", which is not why)."""

from backend.orchestrator.llm_loop import SITE_DOWN


def test_the_ways_a_site_says_it_is_down() -> None:
    for text in ("Project Gutenberg is down for maintenance.",
                 "This site is under scheduled maintenance. We'll be back soon.",
                 "503 Service Unavailable",
                 "The service is temporarily unavailable."):
        assert SITE_DOWN.search(text), text


def test_ordinary_pages_that_mention_maintenance_are_not_down() -> None:
    for text in ("Car maintenance tips and used cars for sale",
                 "Maintenance charges: Rs 5,000 per month",
                 "Sharp Objects £47.82 In stock"):
        assert not SITE_DOWN.search(text), text
