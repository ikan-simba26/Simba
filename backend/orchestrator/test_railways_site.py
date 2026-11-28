"""A train booking named on any Pakistan Railways website starts on the ticket
page (2026-11-29: live, the model named railways.gov.pk, the information site)."""
from backend.orchestrator.app import railways_site


def test_every_railways_website_counts() -> None:
    for site in ("railways.gov.pk", "https://www.railways.gov.pk/",
                 "https://www.pakrailways.gov.pk/buy", "pakrail.gov.pk"):
        assert railways_site(site), site


def test_other_websites_do_not() -> None:
    for site in (None, "", "https://daewoo.com.pk", "https://notrailways.gov.pk",
                 "https://railways.gov.pk.example.com"):
        assert not railways_site(site), site
