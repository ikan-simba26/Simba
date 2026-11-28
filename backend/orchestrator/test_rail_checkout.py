"""Pakistan Railways past the passenger page, by code (2026-11-28,
`rail_checkout.py`). The pages are cut down to what the website's own code
shows (its /seat and /pay chunks): a seat picture whose free seats have a
pointer cursor and a "Choose the passenger" Confirm, and tabs of payment
companies each with its ways; the component state where the website keeps
them is stood in for by an object on the button, as Vue puts it there."""

import asyncio

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import pay_page, rail_checkout

SEAT_PAGE = """<!doctype html><html><body>
<div class="navSeat"><div class="el-tabs__item is-active" id="tab-5">Coach#5 Vacant : 2</div></div>
<div id="trainArea5"><svg width="300" height="80">
 <rect id="5@21" x="10" y="10" width="40" height="40" fill="#52C41A" style="cursor: pointer"
       onclick="pick('21')"/>
 <rect id="5@22" x="60" y="10" width="40" height="40" fill="#ccc"/>
 <rect id="5@23" x="110" y="10" width="40" height="40" fill="#fc543b" style="cursor: pointer"
       onclick="pick('23')"/>
</svg></div>
<table><tr><td id="row">Passenger</td><td id="seat"></td></tr></table>
<div id="dialog" hidden><p>Choose the passenger</p><button id="seatConfirm" onclick="confirmSeat()">Confirm</button></div>
<button id="sub" class="el-button is-disabled" disabled>Submit orders</button>
<script>
const vm = {nameArr: [{seatName: '', coachNo: '', disable: false}],
  capacityList: [{elementId: '5#21', seatNumber: '21', selected: 0, isRecommended: false},
                 {elementId: '5#22', seatNumber: '22', selected: 0, isRecommended: false},
                 {elementId: '5#23', seatNumber: '23', selected: 0, isRecommended: true}],
  dialogVisible: false, picked: null, clicks: []};
vm.$data = vm;
document.querySelector('#sub').__vue__ = {$data: {}, $parent: vm};
function pick(seat) { vm.clicks.push(seat); setTimeout(() => {
  vm.picked = seat; vm.dialogVisible = true; document.getElementById('dialog').hidden = false; }, 300); }
function confirmSeat() {
  vm.nameArr[0].seatName = vm.picked; vm.nameArr[0].coachNo = '5';
  vm.capacityList.find(s => s.seatNumber === vm.picked).selected = 1;
  vm.dialogVisible = false; document.getElementById('dialog').hidden = true;
  document.getElementById('seat').textContent = vm.picked;
  const sub = document.querySelector('#sub'); sub.disabled = false; sub.classList.remove('is-disabled'); }
</script></body></html>"""

PAY_PAGE = """<!doctype html><html><body>
<div class="el-tabs__item is-active" id="tab-1">Jazz Cash</div>
<div class="el-tabs__item" id="tab-2">Easypaisa</div>
<div class="el-tab-pane" id="pane-1">
 <div class="payCard" onclick="method('1','1')"><div class="pay-type"><span>Mobile Account</span></div><div class="ser">Service charges : Rs.0.00</div></div>
 <div class="payCard" onclick="method('1','2')"><div class="pay-type"><span>Credit/Debit Card</span></div><div class="ser">Service charges : Rs.50.00</div></div>
</div>
<div class="el-tab-pane" id="pane-2" style="display:none">
 <div class="payCard" onclick="method('2','2')"><div class="pay-type"><span>Credit/Debit Card</span></div><div class="ser">Service charges : Rs.40.00</div></div>
</div>
<div class="many_t">Total : Rs.5600.00</div><div class="many_b"><span>14 min 10 s</span>minutes left in the payment time.</div>
<button id="pay">Pay</button>
<script>
const vm = {avail: [
  {availablePlatform: '1', availableMethods: [{method: '1', serviceCharge: '0.00', totalFare: 5600},
                                              {method: '2', serviceCharge: '50.00', totalFare: 5650}]},
  {availablePlatform: '2', availableMethods: [{method: '2', serviceCharge: '40.00', totalFare: 5640}]}],
  payment: {paymentPlatform: '1', paymentType: '1', orderNo: 'X1'}, totalFare: 5600,
  time: '14 min 10 s', isPaying: false, load: false};
vm.$data = vm;
document.querySelector('#pay').__vue__ = {$data: {}, $parent: vm};
for (const p of ['1', '2']) document.getElementById('tab-' + p).onclick = () => {
  for (const q of ['1', '2']) document.getElementById('pane-' + q).style.display = q === p ? '' : 'none';
  const first = vm.avail.find(a => a.availablePlatform === p).availableMethods[0];
  vm.payment.paymentPlatform = p; vm.payment.paymentType = first.method; vm.totalFare = first.totalFare; };
function method(p, m) { vm.payment.paymentPlatform = p; vm.payment.paymentType = m;
  vm.totalFare = vm.avail.find(a => a.availablePlatform === p).availableMethods.find(x => x.method === m).totalFare; }
</script></body></html>"""


async def _with(html: str, work):
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        await page.set_content(html)
        try:
            return await work(page)
        finally:
            await browser.close()


def test_the_recommended_seat_is_taken_and_confirmed_and_nothing_is_submitted():
    async def work(page):
        before = await rail_checkout.seats(page)
        chosen = await rail_checkout.choose_seats(page)
        clicks = await page.evaluate("() => vm.clicks")
        return before, chosen, clicks

    before, chosen, clicks = asyncio.run(_with(SEAT_PAGE, work))
    assert before is not None and before.unseated == 1 and not before.submit
    # The booked seat (no pointer) is not offered; the recommended one is first.
    assert [s["seat"] for s in before.free] == ["21", "23"]
    assert clicks == ["23"]
    assert chosen is not None and chosen.unseated == 0 and chosen.submit
    assert chosen.said() == "Coach 5, seat 23"


def test_every_way_to_pay_is_read_with_its_total_and_the_one_chosen_is_pressed():
    async def work(page):
        shown = await rail_checkout.ways_shown(page)
        easypaisa = next(w for w in shown.ways if w.platform == "2")
        took = await rail_checkout.choose_way(page, easypaisa)
        after = await rail_checkout.pay_page(page)
        return shown, took, after

    shown, took, after = asyncio.run(_with(PAY_PAGE, work))
    assert [w.button for w in shown.ways] == [
        "Jazz Cash Mobile Account, Rs.5,600.00",
        "Jazz Cash Credit/Debit Card, Rs.5,650.00",
        # A hidden tab's words are read too.
        "Easypaisa Credit/Debit Card, Rs.5,640.00",
    ]
    assert shown.time == "14 min 10 s"
    assert took and after.chosen == ("2", "2") and after.total == "5640.00"


def test_a_way_inside_a_tab_not_shown_is_pressed_after_its_tab():
    async def work(page):
        shown = await rail_checkout.ways_shown(page)
        card = next(w for w in shown.ways if (w.platform, w.method) == ("1", "2"))
        await page.click("#tab-2")  # the page left on another company
        return await rail_checkout.choose_way(page, card), await rail_checkout.pay_page(page)

    took, after = asyncio.run(_with(PAY_PAGE, work))
    assert took and after.chosen == ("1", "2")


@pytest.mark.parametrize("url, where", [
    ("https://www.pakrailways.gov.pk/booking", "booking"),
    ("https://www.pakrailways.gov.pk/seat", "seat"),
    ("https://www.pakrailways.gov.pk/pay", "pay"),
    ("https://www.pakrailways.gov.pk/order/all", "orders"),
    ("https://www.pakrailways.gov.pk/train", ""),
    ("https://pay.example.com/seat", ""),
])
def test_the_stage_by_address(url, where):
    assert rail_checkout.stage(url) == where


def test_only_next_on_the_passenger_page_goes_to_the_seats():
    assert rail_checkout.only_goes_to_seats("https://www.pakrailways.gov.pk/booking", "Next")
    assert not rail_checkout.only_goes_to_seats("https://www.pakrailways.gov.pk/seat", "Next")
    assert not rail_checkout.only_goes_to_seats("https://www.pakrailways.gov.pk/booking",
                                                "Submit orders")


@pytest.mark.parametrize("line, state", [
    ("12345 Lahore Karachi Unpaid Pay Cancel order", "unpaid"),
    ("12345 Paid", "paid"),
    ("12345 Ticketing", "ticketing"),
    ("12345 Ticketed Refund", "ticketed"),
    ("12345", ""),
])
def test_my_orders_words(line, state):
    assert rail_checkout.state_of(line) == state


def test_a_payment_companys_page_is_the_persons_but_the_website_itself_is_not():
    home = "https://www.pakrailways.gov.pk/buy"
    assert pay_page.payment_company_page("https://payments.jazzcash.com.pk/x", home)
    assert pay_page.payment_company_page("https://easypay.easypaisa.com.pk/pay", home)
    assert not pay_page.payment_company_page("https://www.pakrailways.gov.pk/pay", home)
    assert not pay_page.payment_company_page("http://payments.jazzcash.com.pk/x", home)
    assert not pay_page.payment_company_page("https://jazzcash.com.pk.evil.top/x", home)


@pytest.mark.parametrize("said, none", [
    ("No Train Information", True),
    ("no trains found", True),
    ("Train Information", False),
    ("Search", False),
])
def test_the_websites_no_train_words(said, none):
    assert bool(rail_checkout.NO_TRAINS_WORDS.search(said)) is none


CLASS_DIALOG = """<!doctype html><html><body>
<div class="dialog-content">
 <div class="rank-selector"><label class="rank-label"><span>Rank:</span></label>
  <div class="el-select rank-select"><input id="rank" placeholder="Please choose" readonly></div></div>
 <label><input type="radio" id="ac" name="seat"> AC Lower / Standard (Berth) Rs.7600.0</label>
 <button id="confirm">Confirm</button>
</div>
<div class="military-form-item"><span class="label-text">Military Coupon :</span><input id="coupon"></div>
</body></html>"""


def test_the_rank_and_military_coupon_are_found_and_nothing_else():
    async def work(page):
        return [await rail_checkout.military_box(page.locator(f"#{name}"))
                for name in ("rank", "coupon", "ac", "confirm")]

    assert asyncio.run(_with(CLASS_DIALOG, work)) == [True, True, False, False]


@pytest.mark.parametrize("goal, military", [
    ("Book a train ticket from Lahore to Karachi on 30 November 2026, economy class", False),
    ("Book a ticket from Lahore to Karachi for an army officer, rank 02", True),
    ("Book a military coupon ticket to Rawalpindi", True),
])
def test_only_a_goal_that_says_the_forces_chooses_a_rank(goal, military):
    assert bool(rail_checkout.MILITARY_GOAL.search(goal)) is military


def test_a_class_chosen_under_a_sold_out_question_is_the_class():
    from backend.orchestrator import contract, llm_loop, voice

    facts = llm_loop._radio_facts(
        "Economy seats are sold out on this train; only AC Lower is open. That one, or stop?",
        "AC Lower / Standard (Berth) Rs.7600.0")
    assert facts[0].label == voice.FACT_CLASS
    wants = contract.intent_of("Book a train from Lahore to Karachi on 30 November, economy class",
                               kind="travel").chose(facts, by_person=True)
    assert wants.wanted["class"] == "ac lower"


def test_a_class_chosen_from_the_pages_buttons_is_the_class():
    """Live, 2026-11-29: "Economy is sold out; AC Lower, or cancel?" was asked
    with the page's two buttons; the answer must replace the goal's economy."""
    from types import SimpleNamespace

    from backend.orchestrator import contract, llm_loop, voice

    planner = object.__new__(llm_loop.OpenGoalPlanner)
    planner._rail_ways = planner._method_options = planner._card_options = {}
    planner._rail_orders = planner._rail_classes = {}
    planner._named_options = {"opt:0": SimpleNamespace(label="AC Lower / Standard (Berth)")}
    planner._named_about_cart = False
    planner._site_question = ("Economy (Seat) is sold out on this train, and only AC Lower / "
                              "Standard (Berth) at Rs.7600.0 is left; do you want that, or should I cancel?")
    planner._new_facts = []
    planner.answered("opt:0", {})
    assert planner._new_facts[0].label == voice.FACT_CLASS
    wants = contract.intent_of("Book a train from Lahore to Karachi on 30 November, economy",
                               kind="travel").chose(planner._new_facts, by_person=True)
    assert wants.wanted["class"] == "ac lower"


def test_an_unpaid_order_refusal_is_noticed_once():
    """Live, 2026-11-29: the class dialog's Confirm did nothing; the website's
    booking check had answered E0109, an order not yet paid."""
    import asyncio

    from playwright.async_api import async_playwright

    page_html = """<button id=go onclick="fetch('/v1/order/checkUserBuyTickets')">Confirm</button>"""

    async def main() -> tuple[bool, bool]:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()

            async def serve(route):
                if "checkUserBuyTickets" in route.request.url:
                    await route.fulfill(json={"code": 500, "msg": "E0109"})
                else:
                    await route.fulfill(body=page_html, content_type="text/html")

            await page.route("https://**/*", serve)
            await page.goto("https://www.pakrailways.gov.pk/buy")
            rail_checkout.watch_buy_check(page)
            rail_checkout.watch_buy_check(page)  # once per page
            await page.click("#go")
            await page.wait_for_timeout(500)
            first = rail_checkout.has_unpaid_order(page)
            again = rail_checkout.has_unpaid_order(page)
            await browser.close()
            return first, again

    first, again = asyncio.run(main())
    assert first is True
    assert again is False
