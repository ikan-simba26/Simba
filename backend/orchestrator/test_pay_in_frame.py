"""A payment company's card form in a frame of another website (2026-11-28).

Written before the code (CLAUDE.md: the verification path). The shape is
Stripe's public test checkout as read on 28 Nov (checkout.stripe.dev): the
page shows no amount itself; the amount, an email box, the card boxes and the
Pay button are all in a frame from js.stripe.com; a bank's check is one more
frame, from hooks.stripe.com. The cards behave as Stripe's published test
cards do (docs.stripe.com/testing).

Served here by routing those addresses inside the browser: nothing leaves
this machine. The person's part (typing the card, the bank's check) is done
by the test on the real page, as the person would; SIMBA types nothing.
"""

import json
from types import SimpleNamespace

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.loop import Task, run_task
from backend.orchestrator.plan import About, HardcodedPlanner
from backend.orchestrator.test_asking import ScriptedConnection
from backend.orchestrator.test_checklist import run

SHOP = "https://shop.example.pk/checkout"
GATEWAY = "https://js.stripe.com/v3/checkout-inner.html"
CHALLENGE = "https://hooks.stripe.com/3d_secure_2/hosted"
ELSEWHERE = "https://secure-card-pay.xyz/form"

PAID = "4242424242424242"
ASKS_CHECK = "4000002760003184"
DECLINES = "4000000000000002"
NO_FUNDS = "4000000000009995"


def shop(gateway: str = GATEWAY) -> str:
    return (f"<title>Checkout</title><h1>Pure Glow Cream</h1>"
            f"<iframe src='{gateway}' width=600 height=600></iframe>")


GATEWAY_PAGE = """<title>Stripe</title>
<p>Total due</p><p>PKR 2,100.00</p>
<form id=f>
<label>Email <input id=email name=email autocomplete=email></label>
<label>Card information
<input id=cardNumber name=cardNumber autocomplete=cc-number placeholder="1234 1234 1234 1234">
<input id=cardExpiry name=cardExpiry autocomplete=cc-exp placeholder="MM / YY">
<input id=cardCvc name=cardCvc autocomplete=cc-csc placeholder="CVC"></label>
<label>Cardholder name <input id=billingName name=billingName autocomplete=cc-name></label>
<p id=msg></p>
<button type=submit>Pay</button>
</form>
<p>By paying you agree that declined payments are not retried.</p>
<script>
const done = () => { document.body.innerHTML =
  '<h1>Payment successful</h1><p>Receipt number: 2100-4471</p>'; };
window.addEventListener('message', (e) => { if (e.data === 'complete') done();
  if (e.data === 'fail') { document.querySelector('iframe').remove();
    document.getElementById('msg').textContent =
      'We are unable to authenticate your payment method.'; } });
document.getElementById('f').addEventListener('submit', (e) => {
  e.preventDefault();
  window.parent.postMessage('pressed', '*');
  const msg = document.getElementById('msg');
  if (!document.getElementById('email').value) {
    msg.textContent = 'Your email is incomplete.'; return; }
  const n = document.getElementById('cardNumber').value.replace(/\\s/g, '');
  msg.textContent = 'Processing…';
  setTimeout(() => {
    if (n === '4242424242424242') return done();
    if (n === '4000002760003184') {
      msg.textContent = '';
      const f = document.createElement('iframe');
      f.src = 'https://hooks.stripe.com/3d_secure_2/hosted'; f.width = 400; f.height = 300;
      document.body.appendChild(f); return; }
    if (n === '4000000000000002') { msg.textContent = 'Your card has been declined.'; return; }
    if (n === '4000000000009995') { msg.textContent = 'Your card has insufficient funds.'; return; }
    msg.textContent = 'Your card number is invalid.';
  }, 300);
});
</script>"""

CHALLENGE_PAGE = ("<title>3DS</title><h1>3D Secure 2 Test Page</h1>"
                  "<button id=ok onclick=\"parent.postMessage('complete','*')\">Complete</button>"
                  "<button id=no onclick=\"parent.postMessage('fail','*')\">Fail</button>")


class Person(ScriptedConnection):
    """Answers SIMBA's screens from a script; on a help-me step does what the
    person would on the real page: the card form (`card`, with or without the
    email), then the bank's check (`check`: "ok" or "no")."""

    def __init__(self, answers, number: str, email: bool = True, check: str = "ok") -> None:
        super().__init__(answers)
        self.page = None
        self.number, self.email, self.check = number, email, check
        self.handovers: list[dict] = []

    def gateway(self):
        return next(f for f in self.page.frames if f.url.startswith("https://js.stripe.com"))

    async def receive(self, message_type, step_index=None, on_other=None):
        wanted = (message_type,) if isinstance(message_type, str) else message_type
        if "handover.done" in wanted:
            shown = self.of("handover")[-1]
            self.handovers.append(shown)
            form = self.gateway()
            if shown["kind"] == "card" or shown["reason"] == "payment":
                if self.email or len(self.handovers) > 1:
                    await form.fill("#email", "person@example.com")
                await form.fill("#cardNumber", self.number)
                await form.fill("#cardExpiry", "12 / 34")
                await form.fill("#cardCvc", "123")
            else:
                challenge = next(f for f in self.page.frames if f.url.startswith(CHALLENGE))
                await challenge.click("#ok" if self.check == "ok" else "#no")
            return {"type": "handover.done", "payload": {"action": "done"}}
        return await super().receive(message_type, step_index, on_other)


def pay(number: str, answers=None, email: bool = True, check: str = "ok",
        gateway: str = GATEWAY) -> tuple[Person, SimpleNamespace]:
    async def inner():
        connection = Person(answers if answers is not None else [("confirm", {})],
                            number, email, check)
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            context = await browser.new_context(viewport={"width": 1280, "height": 800})
            pages = {SHOP: shop(gateway), GATEWAY: GATEWAY_PAGE, ELSEWHERE: GATEWAY_PAGE,
                     CHALLENGE: CHALLENGE_PAGE}

            async def serve(route):
                url = route.request.url
                body = next((html for address, html in pages.items() if url.startswith(address)),
                            None)
                if body is None:
                    await route.fulfill(status=404, body="")
                else:
                    await route.fulfill(status=200, content_type="text/html", body=body)

            await context.route("https://**/*", serve)
            page = await context.new_page()
            await page.expose_function("__noop", lambda *_: None)
            await page.add_init_script(
                "window.__pressed = 0; window.addEventListener('message',"
                " (e) => { if (e.data === 'pressed') window.__pressed += 1; });")
            connection.page = page
            try:
                await run_task(page, connection, HardcodedPlanner([]),
                               Task(goal="Pay for Pure Glow Cream", estimated_steps=1,
                                    about=About()), SHOP)
                after = SimpleNamespace(pressed=await page.evaluate("window.__pressed"))
            finally:
                await browser.close()
        return connection, after

    return run(inner())


@pytest.fixture(autouse=True)
def kept(monkeypatch, tmp_path):
    """My bookings in a file of the test's own."""
    path = tmp_path / "bookings.json"
    monkeypatch.setenv("SIMBA_BOOKINGS", str(path))
    monkeypatch.delenv("SIMBA_PAY_MODE", raising=False)
    return path


def bookings(path) -> list[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))["bookings"]
    except FileNotFoundError:
        return []


def pay_screen(done) -> dict:
    return next(s for s in done.of("step.presented") if s.get("final"))


def line(booking: dict, label: str) -> str | None:
    return next((l["value"] for l in booking["lines"] if l["label"] == label), None)


# --- paid -----------------------------------------------------------------------------


def test_a_card_form_in_a_payment_companys_frame_is_paid_and_kept(kept):
    done, after = pay(PAID)
    # The person's part was the card form, in the help-me step.
    assert done.handovers[0]["kind"] == "card"
    # The pay screen has the amount the frame states, and the website.
    final = {d["label"]: d["value"] for d in pay_screen(done)["final"]}
    assert "PKR 2,100.00" in final.values()
    assert final[voice.FINAL_WEBSITE_LABEL] == "shop.example.pk"
    # SIMBA pressed Pay once; the payment company's own words are the proof.
    assert after.pressed == 1
    end = done.of("task.completed")
    assert len(end) == 1 and "Payment successful" in end[0]["confirmation"]
    assert end[0]["heading"] == voice.PAID
    # A receipt in My bookings, with the website's number.
    kept_now = bookings(kept)
    assert len(kept_now) == 1
    assert line(kept_now[0], voice.PAYMENT_LABEL) == voice.PAYMENT_PAID
    assert kept_now[0]["number"] == "2100-4471"


def test_the_help_me_sentence_says_the_form_asks_for_more_than_the_card():
    done, _ = pay(PAID)
    assert done.handovers[0]["sentence"] == voice.HELP_PAYMENT_FORM


def test_the_card_never_reaches_a_message_or_the_bookings(kept, caplog):
    done, _ = pay(PAID)
    for digits in (PAID, "4242 4242", "4242"):
        assert digits not in repr(done.sent)
        assert digits not in caplog.text
        assert digits not in kept.read_text(encoding="utf-8")


# --- the bank's check ------------------------------------------------------------------


def test_a_banks_check_after_pay_is_the_persons_then_the_result_is_read(kept):
    done, after = pay(ASKS_CHECK)
    kinds = [h["reason"] for h in done.handovers]
    assert kinds == ["payment", "check"]
    assert after.pressed == 1
    assert "Payment successful" in done.of("task.completed")[0]["confirmation"]
    assert line(bookings(kept)[0], voice.PAYMENT_LABEL) == voice.PAYMENT_PAID


def test_a_failed_check_is_said_in_the_payment_companys_words(kept):
    done, _ = pay(ASKS_CHECK, check="no")
    assert "task.completed" not in done.types()
    reason = done.of("help.requested")[-1]["reason"]
    assert "unable to authenticate" in reason and voice.NOT_RETRIED in reason
    assert bookings(kept) == []


# --- declined ----------------------------------------------------------------------------


@pytest.mark.parametrize("number, said", [
    (DECLINES, "Your card has been declined."),
    (NO_FUNDS, "Your card has insufficient funds."),
])
def test_a_decline_is_said_in_the_banks_words_and_not_retried(kept, number, said):
    done, after = pay(number)
    assert after.pressed == 1
    assert "task.completed" not in done.types()
    assert done.of("help.requested")[-1]["reason"] == voice.declined(said)
    # Nothing is kept for a payment that did not go through.
    assert bookings(kept) == []


# --- something missing on the form -----------------------------------------------------


def test_a_form_missing_something_goes_back_to_the_person_then_asks_again(kept):
    done, after = pay(PAID, answers=[("confirm", {}), ("confirm", {})], email=False)
    assert [h["reason"] for h in done.handovers] == ["payment", "payment"]
    assert done.handovers[1]["sentence"] == voice.payment_missing("Your email is incomplete.")
    # Asked twice: the second press only after a second "Pay now".
    assert len([s for s in done.of("step.presented") if s.get("final")]) == 2
    assert after.pressed == 2
    assert "Payment successful" in done.of("task.completed")[0]["confirmation"]


def test_dont_pay_after_the_form_was_missing_something_pays_nothing(kept):
    done, after = pay(PAID, answers=[("confirm", {}), ("decline", {})], email=False)
    assert after.pressed == 1
    assert done.of("task.failed")[-1]["reason"] == voice.NOTHING_CHANGED
    assert bookings(kept) == []


# --- where the card form is --------------------------------------------------------------


def test_a_card_form_on_an_unknown_website_is_not_shown_to_fill_in(kept):
    done, after = pay(PAID, gateway=ELSEWHERE)
    assert done.handovers == []
    assert after.pressed == 0
    assert done.of("task.failed")[-1]["reason"] == voice.card_page_not_trusted(
        "secure-card-pay.xyz")
    assert not any(s.get("final") for s in done.of("step.presented"))
