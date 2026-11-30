"""Pakistan Railways: the day of travel and the seat, by code (2026-11-30).

Live that morning, on Haiku: "Book an economy ticket from Lahore to Karachi
Cantt on 8 December" ran with 29 December, because the model pressed a "29"
in a calendar of bare numbers; and on the seat page every coach was passed by
in about a second, before its seat picture had come from the website's server,
so no seat was chosen and "Submit orders" was pressed with none.

What has to hold:
  * the goal's day is set through the website's own date picker, in that
    picker's own format, and the box then shows it;
  * a day the website does not sell is said, not searched;
  * a coach whose seat picture is still coming is waited for, not skipped;
  * a coach that is drawn with no free seat is left for the next one;
  * with no free seat anywhere, no seat is claimed.
"""

import asyncio
import time

from playwright.async_api import async_playwright

from backend.orchestrator import rail_checkout

SITE = "https://www.pakrailways.gov.pk"

#: The ticket page's date picker, its shape: Element's `el-date-editor` with the
#: component's own `valueFormat`, `pickerOptions.disabledDate` and v-model
#: `input`, which the website's search reads (`queryParams.travelDate`).
DATE_PAGE = """<!doctype html><title>Pakistan Railways</title>
<div class="el-date-editor el-input"><input class="el-input__inner" value="29-12-2026"></div>
<script>
const box = document.querySelector('.el-date-editor input');
const today = new Date(2026, 10, 30);
const vm = {
  $props: {valueFormat: 'yyyy-MM-dd HH:mm:ss', pickerOptions: {}},
  valueFormat: 'yyyy-MM-dd HH:mm:ss',
  // The website's rule: from today, for its presale period of 30 days.
  pickerOptions: {disabledDate: d => d < today || d > new Date(2027, 0, 29)},
  value: '2026-12-29 00:00:00',
  emitted: [],
  $emit(name, value) {
    this.emitted.push(name);
    if (name !== 'input') return;
    this.value = value;
    const [y, m, d] = value.slice(0, 10).split('-');
    setTimeout(() => { box.value = d + '-' + m + '-' + y; }, 50);
  },
};
document.querySelector('.el-date-editor').__vue__ = vm;
window.picker = vm;
</script>"""


def on_page(html: str, work, path: str = "/buy"):
    async def main():
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()

            async def serve(route):
                await route.fulfill(status=200, content_type="text/html", body=html)

            await page.route("https://**/*", serve)
            await page.goto(f"{SITE}{path}")
            try:
                return await work(page)
            finally:
                await browser.close()

    return asyncio.run(main())


def test_the_goals_day_is_set_in_the_pickers_own_format():
    async def work(page):
        done = await rail_checkout.set_date(page, "2026-12-08")
        return done, await page.evaluate("window.picker.value")

    done, value = on_page(DATE_PAGE, work)
    assert done.found and done.open and done.changed, done
    assert value == "2026-12-08 00:00:00"
    assert done.shown == "08-12-2026", done


def test_a_day_already_held_is_left_alone():
    async def work(page):
        await page.evaluate("window.picker.value = '2026-12-29 00:00:00'")
        done = await rail_checkout.set_date(page, "2026-12-29")
        return done, await page.evaluate("window.picker.emitted")

    done, emitted = on_page(DATE_PAGE, work)
    assert done.found and done.open and not done.changed, done
    assert emitted == []


def test_a_day_the_website_does_not_sell_is_said():
    async def work(page):
        return await rail_checkout.set_date(page, "2027-03-01")

    done = on_page(DATE_PAGE, work)
    assert done.found and not done.open, done


def test_an_order_lists_date_box_is_never_touched():
    async def work(page):
        done = await rail_checkout.set_date(page, "2026-12-08")
        return done, await page.evaluate("window.picker.emitted")

    done, emitted = on_page(DATE_PAGE, work, path="/order/all")
    assert not done.found and emitted == [], done


def test_a_page_with_no_date_picker_is_left_alone():
    async def work(page):
        return await rail_checkout.set_date(page, "2026-12-08")

    assert not on_page("<p>Seats</p>", work).found


def seat_page(draw_after_ms: int, first_coach_free: bool, second_coach_free: bool) -> str:
    """The seat page, its shape (`test_rail_pay_flow`): two coaches; the shown
    one's seat picture arrives `draw_after_ms` later (the website's `loaded`
    while it comes); a coach opened draws after the same wait."""
    return """<!doctype html><title>Pakistan Railways</title>
<div class="navSeat"><div class="el-tabs__item is-active" id="tab-2">Coach#2 Vacant : 18</div>
<div class="el-tabs__item" id="tab-3">Coach#3 Vacant : 29</div></div>
<div id="area"></div>
<div id="dialog" hidden><p>Choose the passenger</p>
 <button id="seatConfirm" class="el-button" onclick="confirmSeat()">Confirm</button></div>
<button id="sub" class="el-button sub is-disabled" disabled>Submit orders</button>
<script>
const FREE = {2: %s, 3: %s};
const vm = {nameArr: [{seatName: '', coachNo: '', disable: false}], capacityList: [],
  dialogVisible: false, loaded: true, picked: null, opened: ['2']};
vm.$data = vm;
document.querySelector('#sub').__vue__ = {$data: {}, $parent: vm};
function draw(coach) {
  vm.loaded = true;
  document.getElementById('area').innerHTML = '';
  setTimeout(() => {
    const free = FREE[coach];
    const style = free ? ' style="cursor: pointer"' : '';
    document.getElementById('area').innerHTML =
      '<svg width="400" height="100"><g id="' + coach + '#12A%%12%%EC"><rect id="' + coach +
      '@12A" x="20" y="20" width="100" height="50" fill="' + (free ? '#52C41A' : '#ccc') + '"' +
      style + '></rect><text x="50" y="50">12A</text></g></svg>';
    vm.capacityList.push({elementId: coach + '#12A', seatNumber: '12', selected: 0,
                          isRecommended: false});
    const g = document.querySelector('g');
    if (free) g.addEventListener('click', () => setTimeout(() => {
      vm.picked = coach + '@12A'; vm.dialogVisible = true;
      document.getElementById('dialog').hidden = false; }, 300));
    vm.loaded = false;
  }, %d);
}
for (const tab of document.querySelectorAll('.el-tabs__item')) {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.el-tabs__item').forEach(t => t.classList.remove('is-active'));
    tab.classList.add('is-active');
    const coach = tab.id.split('-')[1];
    vm.opened.push(coach);
    draw(coach);
  });
}
function confirmSeat() {
  const [coach, seat] = vm.picked.split('@');
  vm.nameArr[0].seatName = seat; vm.nameArr[0].coachNo = coach;
  vm.dialogVisible = false; document.getElementById('dialog').hidden = true;
  const sub = document.querySelector('#sub'); sub.disabled = false;
  sub.classList.remove('is-disabled');
}
window.seatVm = vm;
draw('2');
</script>""" % ("true" if first_coach_free else "false",
                "true" if second_coach_free else "false", draw_after_ms)


def test_a_coach_still_coming_from_the_website_is_waited_for():
    """Live: each coach's picture took longer than the second it was given."""
    async def work(page):
        chosen = await rail_checkout.choose_seats(page, wait_s=20)
        return chosen, await page.evaluate("window.seatVm.opened")

    chosen, opened = on_page(seat_page(4000, True, True), work)
    assert chosen is not None and chosen.unseated == 0, chosen
    assert chosen.said() == "Coach 2, seat 12A"
    assert opened == ["2"], "the first coach was left before it was drawn"


def test_a_drawn_coach_with_no_free_seat_is_left_for_the_next():
    async def work(page):
        chosen = await rail_checkout.choose_seats(page, wait_s=20)
        return chosen, await page.evaluate("window.seatVm.opened")

    chosen, opened = on_page(seat_page(800, False, True), work)
    assert chosen is not None and chosen.said() == "Coach 3, seat 12A", chosen
    assert opened == ["2", "3"]


def test_no_free_seat_anywhere_claims_none_and_does_not_wait_out_the_clock():
    async def work(page):
        started = time.monotonic()
        chosen = await rail_checkout.choose_seats(page, wait_s=40)
        return chosen, time.monotonic() - started

    chosen, took = on_page(seat_page(500, False, False), work)
    assert chosen is None
    assert took < 15, took


#: Live 2026-11-30, the third run: the website's own "loading" stayed set and
#: its list of seats was empty, while the coach's seats were drawn and pressable.
STUCK_LOADING_PAGE = """<!doctype html><title>Pakistan Railways</title>
<div id="seats"><div class="navSeat"><div class="el-tabs__item is-active" id="tab-9">Coach#9 Vacant : 18</div></div>
<div id="trainArea9"><svg width="400" height="100">
 <g id="9#12%12%EC"><rect id="9@12" x="20" y="20" width="60" height="50" fill="#ccc"></rect></g>
 <g id="9#13%13%EC" style="cursor: pointer"><rect id="9@13" x="100" y="20" width="60" height="50"
   fill="#52C41A" style="cursor: pointer"></rect><text id="9#13%13%EC" x="120" y="50" style="cursor: pointer">13</text></g>
 <g id="9#14%14%EC" style="cursor: pointer"><rect id="9@14" x="180" y="20" width="60" height="50"
   fill="#fc543b" style="cursor: pointer"></rect></g>
</svg></div></div>
<div id="dialog" hidden><p>Choose the passenger</p>
 <button id="seatConfirm" class="el-button" onclick="confirmSeat()">Confirm</button></div>
<button id="sub" class="el-button sub is-disabled" disabled>Submit orders</button>
<script>
const vm = {nameArr: [{seatName: '', coachNo: '', disable: false}], capacityList: [],
  dialogVisible: false, loaded: true, picked: null};
vm.$data = vm;
document.querySelector('#sub').__vue__ = {$data: {}, $parent: vm};
for (const g of document.querySelectorAll('g[style]')) {
  g.addEventListener('click', () => setTimeout(() => {
    vm.picked = g.querySelector('rect').id; vm.dialogVisible = true;
    document.getElementById('dialog').hidden = false; }, 300));
}
function confirmSeat() {
  const [coach, seat] = vm.picked.split('@');
  vm.nameArr[0].seatName = seat; vm.nameArr[0].coachNo = coach;
  vm.dialogVisible = false; document.getElementById('dialog').hidden = true;
}
window.seatVm = vm;
</script>"""


def test_a_seat_drawn_pressable_is_chosen_whatever_the_websites_own_list_says():
    async def work(page):
        started = time.monotonic()
        chosen = await rail_checkout.choose_seats(page, wait_s=30)
        return chosen, time.monotonic() - started

    chosen, took = on_page(STUCK_LOADING_PAGE, work, path="/seat")
    # The red one is the website's recommended seat.
    assert chosen is not None and chosen.said() == "Coach 9, seat 14", chosen
    assert took < 15, took


def test_the_seat_picture_handed_over_is_done_once_the_website_asks_whose_seat():
    from backend.orchestrator import helpme

    async def work(page):
        target = await helpme.find(page, "seat")
        before = await target.finished(page)
        await page.click('g[id="9#13%13%EC"]')
        await page.wait_for_timeout(600)
        return target, before, await target.finished(page)

    target, before, after = on_page(STUCK_LOADING_PAGE, work, path="/seat")
    assert target.has_part and target.kind == "seat"
    assert before is False and after is True
