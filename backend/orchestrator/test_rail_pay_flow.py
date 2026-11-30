"""Pakistan Railways from the seat page to the payment company and back
(2026-11-28), with no live site and no AI service.

The pages are served at their real addresses inside the test browser, so
`rail_checkout` and the loop see www.pakrailways.gov.pk and the payment
company's own host, as live. Their shape is the website's own, as read live
on 28 Nov: a seat picture under a fixed header, each seat a group holding its
box and its number, the page left scrolled down; "Choose the passenger" and
its Confirm; "Submit orders", which makes the order and opens /pay; tabs of
payment companies and their ways; Pay, which opens the payment company's card
page; My orders. The card is typed by the test, on the page, as the person
does; SIMBA types nothing.

What has to hold, end to end:
  * the seat is taken by code, under the header, and the model is never
    asked anything on the seat page or the pay page;
  * "Submit orders" and "Pay" each wait for "Do it" on a final screen;
  * "How do you want to pay?" names each way with its total;
  * the card page is the person's (the help-me step), then the pay screen;
  * "Don't pay" ends it, nothing pressed on the card page, and the person is
    told the seat is held unpaid; "Pay now" ends with My orders' own word.
"""

import json

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, run_task
from backend.orchestrator.plan import About
from backend.orchestrator.test_asking import ScriptedConnection
from backend.orchestrator.test_checklist import run

SITE = "https://www.pakrailways.gov.pk"
SEAT = f"{SITE}/seat"
PAY = f"{SITE}/pay"
ORDERS = f"{SITE}/order/all"
GATEWAY = "https://payments.jazzcash.com.pk/CustomerPortal/transactionmanagement/merchantform/"
RETURN = f"{SITE}/payresult"
GOAL = "Book a train ticket from Lahore to Karachi on 30 November 2026, economy class"

HEADER = """<style>
 body { margin: 0; padding-top: 80px; font-family: sans-serif; }
 header { position: fixed; top: 0; left: 0; right: 0; height: 80px; z-index: 10;
          background: #0a5; color: #fff; }
 header ul { display: flex; gap: 40px; margin: 0; padding: 28px; list-style: none; }
 .el-button.is-disabled { opacity: .5; }
</style>
<header class="el-header"><ul><li class="nav-item">Home</li><li class="nav-item">Train Timings</li>
<li class="nav-item">Tickets</li><li class="nav-item">Order</li><li class="nav-item">Logout</li></ul>
</header>"""

SEAT_PAGE = HEADER + """
<title>Pakistan Railways</title>
<p>38DN Economy (Seat) LAHORE JN. 30-11-2026 06:00:00 26 h 20 min KARACHI CITY
 01-12-2026 08:20:00</p>
<div class="navSeat"><div class="el-tabs__item is-active" id="tab-2">Coach#2 Vacant : 2</div>
<div class="el-tabs__item" id="tab-3">Coach#3 Vacant : 29</div></div>
<div id="trainArea2"><svg width="700" height="260">
 <g id="2#70B%70%EC"><rect id="2@70B" x="40" y="20" width="100" height="50" fill="#fc543b"
   style="cursor: pointer"></rect><text x="75" y="50">70B</text></g>
 <g id="2#71B%71%EC"><rect id="2@71B" x="160" y="20" width="100" height="50" fill="#ccc"></rect>
   <text x="195" y="50">71B</text></g>
 <g id="2#03B%3%EC"><rect id="2@03B" x="280" y="20" width="100" height="50" fill="#52C41A"
   style="cursor: pointer"></rect><text x="315" y="50">03B</text></g>
</svg></div>
<div style="height: 1600px"></div>
<table><tr><th>Name</th><th>Seat</th><th>Coach</th></tr>
<tr><td>Passenger</td><td id="seat"></td><td id="coach"></td></tr></table>
<div id="dialog" hidden><p>Choose the passenger</p>
 <label><input type="radio" checked> Passenger</label>
 <button id="seatConfirm" class="el-button" onclick="confirmSeat()">Confirm</button></div>
<button id="sub" class="el-button sub is-disabled" disabled onclick="submitOrders()">Submit orders</button>
<button class="el-button pre">Previous</button>
<script>
const vm = {nameArr: [{seatName: '', coachNo: '', disable: false}],
  capacityList: [
    {elementId: '2#70B', seatNumber: '70', selected: 0, isRecommended: true},
    {elementId: '2#71B', seatNumber: '71', selected: 0, isRecommended: false},
    {elementId: '2#03B', seatNumber: '3', selected: 0, isRecommended: false}],
  dialogVisible: false, picked: null, clicks: []};
vm.$data = vm;
document.querySelector('#sub').__vue__ = {$data: {}, $parent: vm};
// The website listens on the seat's group (and its box): a press anywhere in it.
for (const g of document.querySelectorAll('g')) {
  const box = g.querySelector('rect');
  if (!/pointer/.test(box.getAttribute('style') || '')) continue;
  g.addEventListener('click', () => { vm.clicks.push(box.id); setTimeout(() => {
    vm.picked = box.id; vm.dialogVisible = true;
    document.getElementById('dialog').hidden = false; }, 300); });
}
function confirmSeat() {
  const [coach, seat] = vm.picked.split('@');
  vm.nameArr[0].seatName = seat; vm.nameArr[0].coachNo = coach;
  vm.capacityList.find(s => s.elementId === coach + '#' + seat).selected = 1;
  vm.dialogVisible = false; document.getElementById('dialog').hidden = true;
  document.getElementById('seat').textContent = seat;
  document.getElementById('coach').textContent = coach;
  const sub = document.querySelector('#sub'); sub.disabled = false;
  sub.classList.remove('is-disabled');
}
function submitOrders() {
  localStorage.setItem('orderNo', 'R2611300001');
  localStorage.setItem('submitted', String(Number(localStorage.getItem('submitted') || 0) + 1));
  location.href = '/pay';
}
// Left scrolled down, as the passenger page's Next leaves it: the first row
// of seats is above the view, and "into view" puts it under the header.
addEventListener('load', () => scrollTo(0, 900));
</script>"""

PAY_PAGE = HEADER + """
<title>Pakistan Railways</title>
<p>38DN Economy (Seat) LAHORE JN. 30-11-2026 06:00:00 KARACHI CITY Coach 2 Seat 70B</p>
<div class="el-tabs__item is-active" id="tab-1">Jazz Cash</div>
<div class="el-tabs__item" id="tab-2">Easypaisa</div>
<div class="el-tab-pane" id="pane-1">
 <div class="payCard" onclick="method('1','1')"><div class="pay-type"><span>Mobile Account</span></div>
  <div class="ser">Service charges : Rs.0.00</div></div>
 <div class="payCard" onclick="method('1','2')"><div class="pay-type"><span>Credit/Debit Card</span></div>
  <div class="ser">Service charges : Rs.50.00</div></div>
</div>
<div class="el-tab-pane" id="pane-2" style="display:none">
 <div class="payCard" onclick="method('2','1')"><div class="pay-type"><span>Mobile Account</span></div>
  <div class="ser">Service charges : Rs.0.00</div></div>
</div>
<div class="many_t">Total : Rs.<span id="total">3750.00</span></div>
<div class="many_b"><span>14 min 10 s</span>minutes left in the payment time.</div>
<button id="pay" class="el-button">Pay</button>
<script>
const vm = {avail: [
  {availablePlatform: '1', availableMethods: [{method: '1', serviceCharge: '0.00', totalFare: 3750},
                                              {method: '2', serviceCharge: '50.00', totalFare: 3800}]},
  {availablePlatform: '2', availableMethods: [{method: '1', serviceCharge: '0.00', totalFare: 3750}]}],
  payment: {paymentPlatform: '1', paymentType: '1', orderNo: localStorage.getItem('orderNo')},
  totalFare: 3750, time: '14 min 10 s', isPaying: false, load: false};
vm.$data = vm;
document.querySelector('#pay').__vue__ = {$data: {}, $parent: vm};
for (const p of ['1', '2']) document.getElementById('tab-' + p).onclick = () => {
  for (const q of ['1', '2']) document.getElementById('pane-' + q).style.display = q === p ? '' : 'none';
  const first = vm.avail.find(a => a.availablePlatform === p).availableMethods[0];
  vm.payment.paymentPlatform = p; vm.payment.paymentType = first.method; vm.totalFare = first.totalFare;
  document.getElementById('total').textContent = vm.totalFare.toFixed(2); };
function method(p, m) { vm.payment.paymentPlatform = p; vm.payment.paymentType = m;
  vm.totalFare = vm.avail.find(a => a.availablePlatform === p).availableMethods
    .find(x => x.method === m).totalFare;
  document.getElementById('total').textContent = vm.totalFare.toFixed(2); }
document.getElementById('pay').onclick = () => {
  localStorage.setItem('way', vm.payment.paymentPlatform + '/' + vm.payment.paymentType);
  // As live (2026-11-29): the website asks its server for the payment link
  // first, and the payment company's page arrives about two seconds later.
  setTimeout(() => { location.href = '""" + GATEWAY + """?pp_Amount=' +
    Math.round(vm.totalFare * 100); }, 2500); };
</script>"""

GATEWAY_PAGE = """<title>JazzCash Payment</title>
<h2>JazzCash</h2><p>Merchant: Pakistan Railways</p>
<p>Amount: PKR <span id="amount"></span></p>
<form id="f">
 <label>Card Number <input id="cardNumber" name="cardNumber" autocomplete="cc-number"></label>
 <label>Expiry <input id="expiry" name="expiry" autocomplete="cc-exp" placeholder="MM/YY"></label>
 <label>CVV <input id="cvv" name="cvv" autocomplete="cc-csc"></label>
 <button id="payNow" type="submit">Pay</button>
</form>
<p id="msg"></p>
<script>
const cents = Number(new URLSearchParams(location.search).get('pp_Amount') || 0);
document.getElementById('amount').textContent =
  (cents / 100).toLocaleString('en-US', {minimumFractionDigits: 2});
window.__pressed = 0;
document.getElementById('f').addEventListener('submit', (e) => {
  e.preventDefault(); window.__pressed += 1;
  document.body.innerHTML = '<h1>Transaction Successful</h1><p>Your payment has been ' +
    'received. Transaction reference: T20261128001</p>';
  // Back to the merchant's return address, as a payment company does.
  setTimeout(() => { location.href = '""" + RETURN + """'; }, 800);
});
</script>"""

ORDERS_PAGE = HEADER + """
<title>Pakistan Railways</title><h2>My orders</h2>
<div id="list"></div>
<script>
const no = 'R2611300001';
document.getElementById('list').innerHTML =
  '<p>Order No ' + no + ' LAHORE JN. KARACHI CITY 30-11-2026 Rs.3800.00 ' +
  (localStorage.getItem('paid') ? 'Paid' : 'Unpaid Pay Cancel order') + '</p>' +
  '<p>Order No R2611200007 RAWALPINDI LAHORE JN. Cancelled</p>';
</script>"""

RESULT_PAGE = HEADER + """<title>Pakistan Railways</title><h2>Payment result</h2>
<p>Your payment was received.</p>
<script>localStorage.setItem('paid', '1');</script>"""

PAGES = {RETURN: RESULT_PAGE, SEAT: SEAT_PAGE, PAY: PAY_PAGE, GATEWAY: GATEWAY_PAGE, ORDERS: ORDERS_PAGE}


class Model:
    """The AI service: the seat page and the pay page are code's, so any call
    there is recorded, and answered with nothing to do."""

    label = "Gemini"

    def __init__(self) -> None:
        self.pages: list[str] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.pages.append(page)
        return Action(action="answer", element_id=None, value="",
                      reasoning="(the model was asked)")


class Person(ScriptedConnection):
    """Says "Do it" to Submit orders and Pay, takes JazzCash's card, types a
    card on the payment company's page when it is theirs, then says `last`
    ("pay" or "dont") on the pay screen."""

    def __init__(self, last: str) -> None:
        super().__init__([])
        self.page = None
        self.last = last
        self.handovers: list[dict] = []

    async def receive(self, message_type, step_index=None, on_other=None):
        wanted = (message_type,) if isinstance(message_type, str) else message_type
        if "handover.done" in wanted:
            self.handovers.append(self.of("handover")[-1])
            if self.handovers[-1].get("sentence") == voice.RAIL_PICK_SEAT:
                # Handed the seat picture: they tap a seat (2026-11-30).
                await self.page.evaluate("tapSeat()")
                await self.page.wait_for_timeout(500)
                return {"type": "handover.done", "payload": {"action": "done"}}
            await self.page.fill("#cardNumber", "4242424242424242")
            await self.page.fill("#expiry", "12/34")
            await self.page.fill("#cvv", "123")
            return {"type": "handover.done", "payload": {"action": "done"}}
        step = self.of("step.presented")[-1] if self.of("step.presented") else {}
        actions = step.get("actions", [])
        labels = [a["label"] for a in actions]
        if step.get("final") and voice.PAY_NOW in labels:
            pick = actions[0 if self.last == "pay" else 1]["id"]
        elif step.get("final"):
            pick = actions[0]["id"]  # "Do it"
        else:
            pick = next((a["id"] for a in actions
                         if a["label"].startswith("Jazz Cash Credit/Debit Card")),
                        actions[0]["id"] if actions else "confirm")
        return {"type": "step.response",
                "payload": {"step_index": step_index, "action_id": pick, "input_values": {}}}


#: The seat page as code cannot read it (2026-11-30, live): no seat marked
#: pressable, so the seat picture is the person's, who taps 03B.
SEAT_PAGE_UNREAD = SEAT_PAGE.replace('style="cursor: pointer"', '').replace(
    "function confirmSeat() {",
    "function tapSeat() { setTimeout(() => { vm.picked = '2@03B'; vm.dialogVisible = true; "
    "document.getElementById('dialog').hidden = false; }, 300); } function confirmSeat() {")


def book(last: str, seat_page: str = SEAT_PAGE):
    model = Model()

    async def inner():
        person = Person(last)
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            context = await browser.new_context(viewport={"width": 1280, "height": 800})

            async def serve(route):
                url = route.request.url.split("?")[0]
                body = PAGES.get(url) or PAGES.get(url.rstrip("/"))
                if url.rstrip("/") == SEAT:
                    body = seat_page
                if body is None:
                    await route.fulfill(status=404, body="")
                else:
                    await route.fulfill(status=200, content_type="text/html", body=body)

            await context.route("https://**/*", serve)
            # Signed in, as a booking past the class is (2026-11-30: a booking
            # not signed in starts on the website's sign-in).
            await context.add_cookies([{"name": "Sale-Token", "value": "kept", "url": SITE}])
            page = await context.new_page()
            person.page = page
            try:
                await run_task(page, person, OpenGoalPlanner(model, Task(
                    goal=GOAL, estimated_steps=6, about=About())),
                    Task(goal=GOAL, estimated_steps=6, about=About()), SEAT)
                seen = {"url": page.url,
                        "submitted": await _stored(page, SITE, "submitted"),
                        "paid": await _stored(page, SITE, "paid"),
                        "way": await _stored(page, SITE, "way")}
            finally:
                await browser.close()
        return person, seen

    person, seen = run(inner())
    return person, model, seen


async def _stored(page, origin: str, key: str):
    """What the website kept in its own storage, read on its own origin."""
    other = await page.context.new_page()
    try:
        await other.goto(f"{origin}/order/all")
        return await other.evaluate(f"localStorage.getItem({json.dumps(key)})")
    finally:
        await other.close()


@pytest.fixture(autouse=True)
def kept(monkeypatch, tmp_path):
    monkeypatch.setenv("SIMBA_BOOKINGS", str(tmp_path / "bookings.json"))
    monkeypatch.delenv("SIMBA_PAY_MODE", raising=False)


def finals(person) -> list[dict]:
    return [s for s in person.of("step.presented") if s.get("final")]


def test_dont_pay_ends_with_the_seat_held_and_nothing_pressed_on_the_card_page():
    person, model, seen = book("dont")
    # The seat page and the pay page are code's: the model is never asked there.
    assert not model.pages, [p[:300] for p in model.pages]
    shown = finals(person)
    words = [s["instruction"] for s in shown]
    # Submit orders, then Pay, then the pay screen: each its own final screen.
    assert len(shown) == 3, words
    assert "Submit orders" in words[0] and "Pay" in words[1], words
    assert seen["submitted"] == "1"
    # The way chosen is JazzCash's card, pressed on the page before Pay.
    assert seen["way"] == "1/2"
    # The card page was the person's.
    assert person.handovers and person.handovers[0]["kind"] == "card"
    # The pay screen has the payment company's amount and its website.
    screen = {d["label"]: d["value"] for d in shown[2]["final"]}
    assert screen.get(voice.FINAL_WEBSITE_LABEL) == "payments.jazzcash.com.pk", screen
    assert any("3,800.00" in v for v in screen.values()), screen
    # "Don't pay": nothing pressed there, and the person told what is left.
    assert seen["paid"] is None
    end = person.sent[-1]
    assert end[0] == "task.failed", end
    assert end[1]["reason"] == voice.RAIL_NOT_PAID


def test_pay_now_ends_with_my_orders_own_word():
    person, model, seen = book("pay")
    assert not model.pages, [p[:300] for p in model.pages]
    assert seen["paid"] == "1"
    end = person.sent[-1]
    assert end[0] == "task.completed", end
    assert "Paid" in json.dumps(end[1]), end


def test_a_seat_code_cannot_read_is_handed_to_the_person_and_the_booking_goes_on():
    """Live 2026-11-30: no seat could be read by code, and handing the seat
    picture over crashed (a help-me kind the contract does not carry)."""
    person, model, seen = book("dont", seat_page=SEAT_PAGE_UNREAD)
    seat_handovers = [h for h in person.handovers if h.get("sentence") == voice.RAIL_PICK_SEAT]
    assert len(seat_handovers) == 1 and seat_handovers[0]["kind"] == "other", person.handovers
    assert seen["submitted"] == "1", seen
    finals = [s for s in person.of("step.presented") if s.get("final")]
    assert any("03B" in str(f) for f in finals), "the seat tapped is said on the final screen"
