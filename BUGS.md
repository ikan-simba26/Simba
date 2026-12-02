# SIMBA bug list

One row per bug: id, steps, expected, actual, status. Found by the team, or by
a live run in the real window (`run.ps1`, driven over the debug port). Every
bug is reproduced live before it is fixed and marked fixed only after the same
steps pass live. Dates are 2026.

Status: **open** · **reproduced** (seen live, not fixed) · **fixed** (proved live) · **wontfix** (with why)

---

## From the team (18 Nov)

### B1 — Date selection picks the wrong year
- **Steps:** (a) the AI planner on a site with a date box, goal "… from 5 January 2028": `llm_loop.goal_date("Book a hotel from 5 January 2028", "dd-MM-yyyy")`. (b) The train search, goal "Find trains from Lahore to Karachi on 25 November 2026", read the sentence before the search.
- **Expected:** the date in the goal becomes one exact date from today's date (2026-11-18) before anything is done; a calendar is read for its shown month and year and moved until they match; the box is read back and checked; never a past date; the read-back says the full date with the year.
- **Actual (18 Nov, live + direct):**
  1. `goal_date` ignores a year written in the goal: "5 January 2028" is typed as `05-01-2027`. It also finds nothing in "25 Nov 2026", "tomorrow", "2026-11-30", "30/11", so those are left to the person or the model's guess.
  2. The read-back drops the year when it is this year: "Lahore Jn. to Karachi City, Wednesday 25 November." (a next-year date says "… 2027").
  3. The train calendar presses "Next Month" a fixed number of times counted from today, assuming the picker opens on today's month, and reads the month shown only once after the presses; a different starting month ends as "wrong month" instead of moving on.
  4. Live Pakistan Railways, "3 January" → `03-01-2027` was correct; the wrong-year case was not reproduced on that site, only the three causes above.
- **Fix (18 Nov):** `llm_loop.goal_date` now uses the one shared reader (`details.find_day`): keeps the year, understands "tomorrow", weekdays, "25 Nov", ISO and 25/11, never returns a past or impossible day; the trip calendar reads the shown month and year (`teach.shown_month`) and presses Next/Previous Month by the difference, three corrections at most; the box is read back after choosing (`_search` already refuses a form whose date is not the one chosen); every read-back says the year (`voice.day_words`).
- **Proof live (real window, Pakistan Railways):** "…25 November 2026" read back as "Wednesday 25 November 2026" and the site held `25-11-2026`; "…3 January" read back "Sunday 3 January 2027", site held `03-01-2027`; after Change, "Lahore Cantt to Karachi City, Wednesday 25 November 2026", site held `LAHORE CANTT / KARACHI CITY / 25-11-2026`. Tests: 158 passed (trip, answers, checklist, open goal, llm loop, routine run) incl. new ones for a calendar a month or a year off and for the year in a goal.
- **Status:** fixed

### B2 — Users can't tell how many websites SIMBA can use
- **Steps:** open the home screen.
- **Expected:** "Works on any website. These are tested." with a small badge on tested sites and the count shown.
- **Actual (18 Nov, live):** only "Or pick a website … See all 30"; nothing says any website works, nothing marks which are tested.
- **Fix (18 Nov):** the heading line is "Works on any website. These are tested." with "30 websites listed · 3 tested" beside it; `tested` (additive, in `data/catalogue.json`) gives a site a small "Tested" badge, and a tested site comes first in its kind on the first screen. Only sites tried live start to finish carry it (updated in Step 3 and 5).
- **Proof live:** home screen in the real window shows the line, the count and the badge on Pakistan Railways and Readings (picture in `.scratch/live/shots/b2-home2.png`). Test: `frontend/test_sites.py` (badge count equals the tested sites; none on an untried one).
- **Status:** fixed

### B3 — No way back to a previous step; it starts all over
- **Steps:** start any task with several answers (a train: from, to, day) and look at "So far".
- **Expected:** each finished step in "So far" has a Change button: keep the other answers, go back to that point on the site (by replaying the earlier answers), ask that one again, continue. Not after Do it.
- **Actual (18 Nov, live):** "So far" is a plain list ("Lahore Jn", "Karachi City", "Yes, that's right"); the only way to change one is to stop and begin again.
- **Fix (18 Nov):** each answer in "So far" has a Change button until something is done on the website (Do it / Pay now), the task ends or a help-me step is open. Pressing it ends the task on screen and starts it again on the same website with every other answer kept (`task.start.keep_answers`, additive, in `shared/schema.*`); the backend answers each matching question by the kept answer (found by the button's words, never by position), and never a final screen, a read-back or a secret; the changed question is asked again and its chip goes back where it was.
- **Proof live (Pakistan Railways):** answered "Lahore Jn." and "Karachi City", pressed Change on Lahore: only "Which Lahore station" was asked again, Karachi City stayed, chosen "Lahore Cantt" gave the read-back "Lahore Cantt to Karachi City, Wednesday 25 November 2026", the site held `LAHORE CANTT / KARACHI CITY / 25-11-2026`. First attempt failed: `task.cancel` is ignored while a question is open, so it did not restart; fixed by answering the open question with Stop first. Tests: `backend/orchestrator/test_keep_answers.py` (8), `frontend/test_change_answer.py` (4).
- **Status:** fixed

### B4 — It fills only the first option and ignores the rest of the page
- **Steps:** on Readings, goal "Order me an alchemist book on Readings"; and any form with several required fields.
- **Expected:** the whole page is read (scrolled so lazy content loads) before choosing; every real option is shown as "Which one?" cards; the first is never taken unless it is the only one; every required field of a form is filled.
- **Actual (18 Nov, live):** the first 6 tiles of the page were read, in page order, *before* the goal's words were looked at, so a match further down never reached the person; lazy-loaded tiles were never loaded; see B5 for what the cards held. A form's required fields: to be checked on the live sites (Step 3).
- **Fix (18 Nov):** `cards.read_whole_page` scrolls the page (once per address) so lazy tiles load; `find_cards` reads up to 60 tiles; `llm_loop.cards_about` keeps those about the goal (most words first) and up to 12 are shown as "Which one?"; the model's prompt says never to take the first of several matches.
- **Proof live (Readings):** searched "The Alchemist", then "Which one?" showed 12 matches with price, none taken for the person. Tests: `backend/orchestrator/test_which_one.py` (5, incl. a page whose tiles load only on scroll: 10 → 30 found).
- **Status:** fixed (cards). Required fields of a form: see Step 3.

## Found by the live smoke test (18 Nov)

### B5 — "Which one?" offers the home page's New Releases instead of the search results
- **Steps:** real window, goal "Order me an alchemist book on Readings", press "Yes, go ahead".
- **Expected:** it searches Readings for "alchemist" and shows the books it finds.
- **Actual:** four cards of the home page's "New Releases" strip (Laws, The Last Days Of Socrates, The Dialogues Of Plato, Gitnajali), none about an alchemist, with no search done. The page held 12 such books; only 4 reached the cards. Found at the smoke test; I stopped the run.
- **Cause:** the goal's "Readings" matched the titles "(Readings Classics)" (the site's own name counted as a topic), and no search had been done yet.
- **Fix (18 Nov):** the website's own name (address, start of the page title) is never a topic word (`cards_about`).
- **Proof live (Readings):** the same goal searched first and showed matches about an alchemist (see B4).
- **Status:** fixed

### B6 — Home screen's "My bookings" shows a card named "g"
- **Steps:** open the home screen.
- **Expected:** a booking card has a real title.
- **Actual:** the first card reads "g" (a stored test booking in `data/bookings.json`).
- **Status:** not reproduced after restart (the card is a stored test booking in `data/bookings.json`, which is not committed; Raham flagged it himself on 17 Nov).

### B7 — Three tests fail on main, independent of this work
- `test_calm_planner::test_a_box_for_the_persons_own_details_is_theirs_to_type` passed only on a machine with no kept name (it read the real `data/profile.json`) and pinned old wording. **Fixed** (isolated with `SIMBA_PROFILE`, wording updated).
- `test_copy::test_nothing_in_the_backend_writes_its_own_way_to_stop`: `loop.py` and `llm_loop.py` write `kind="secondary"` outside `voice.py`. Same count on main. **Open.**
- `test_first_screen::test_an_empty_box_looks_ready_to_type_in` (border 1px, expected 2px). Not checked on main. **Open.**

---

## Live-site runs (Step 3) — 18 November, real window, one realistic task each

| Site | Task | Result | Bug found |
|---|---|---|---|
| Pakistan Railways | trains Lahore to Karachi, 25 Nov 2026 | works (1 train, 26 h 20 min) | W1 |
| Readings | price of "The Alchemist" | works: searches, "Which one?" with 12 editions | W2 |
| OLX | price of a used laptop | works after fix: "Rs 33,000" | O1, O2 |
| PakWheels | find a used Suzuki Alto | works after fix | P1 |
| Zameen | house to rent in Lahore | works: "6,673 houses for rent" | — |
| Dawn (news, added) | top story | works | — |
| Wikipedia | who wrote The Alchemist | answers "Paulo Coelho" in some runs; stops on the disambiguation page in others | K1 |
| IESCO bill (live) | look up a bill | stops at an image CAPTCHA, handed to the person (correct); wording was wrong, fixed | I1 |
| PIA flights | Lahore to Karachi | stops at a bot check for the person (correct) | — |
| Chughtai Lab | price of a CBC test | wanders to "Book a Test", stopped by the final screen; nothing changed | C1 |
| FBR | how to get a tax number | a menu link named "Register…" counts as a change (final screen), or it stalls | F1 |
| NUST | admission requirements | the website does not load (Chrome error page) | N1 |

- **W1 (Railways, serious).** In a batch of three runs the first station-typing step was marked "not done" within 2 s and SIMBA stopped ("The site didn't offer me any stations"), for Lahore Jn. and Lahore Cantt alike, after four earlier passes. By hand the live list opens. After a fresh restart of the window and backend it passed again. Cause not found; the failures began after hours of one window. Treat a long-running window as suspect. **Open (see EVALUATION.md for the re-runs).** **Found and fixed 2026-11-19 (night):** not the window. The page shows a two-item language switcher (Urdu, English) about 3 s before its 340 stations arrive; on a slow answer SIMBA read the switcher as the station list. A list of fewer than 8 names is now waited past (`details.MIN_STATIONS`). Live after the fix: pass, 32 s. See W1 below.
- **W2 (Readings).** The model "asked" which edition on the front page before searching, and the run stopped. **Fixed in code** (sent back to search twice before giving up), re-run numbers in EVALUATION.md.
- **O1 (OLX).** The search box label "Find Cars, Mobile Phones and more" was read as a request for the person's phone number: it asked instead of searching and never pressed Enter. **Fixed**, test added.
- **O2 (OLX).** After searching, a drop-down with many options asked "Which one? one". **Open** (it still finishes the look-up).
- **P1 (PakWheels).** The model asked which ad; there was no drop-down, so the run stopped. **Fixed:** a list of ads or open suggestions becomes "Which one?" cards or buttons.
- **K1 (Wikipedia).** On a disambiguation page the choices are links, not options, so there is nothing to show. **Open.**
- **I1 (IESCO).** "Enter CAPTCHA code" was shown as "Type the code the website sent to your phone." **Fixed:** a picture CAPTCHA is its own kind, shown with its picture and box.
- **C1 (Chughtai).** (a) The planner typed the person's saved email into a newsletter box on a look-up and queued "Book a Test"; the final screen stopped it and nothing was sent. **Fixed:** a look-up never types the person's details. (b) It still wanders to Book buttons. **Open.**
- **F1 (FBR).** The default-deny rule treats any press with "register" as a change. Left as it is; flagged for review.
- **N1 (NUST).** Not our bug: the page does not load. Hidden/marked in the catalogue.
- **Harness note.** A minimised window makes SIMBA wait ("I waited while the window was closed"); my runner restores it.

---

## From the real Readings order (18 Nov, night, `fix/live-checkout`)

### R1 — An order press the site did not take was called done, and could be pressed again
- **Steps:** real window, Readings, "Order me Gitanjali Song Offerings on Readings, cash on delivery", an account with no delivery address.
- **Expected:** after Place Order, SIMBA reads what the site says. An order number means done; "add a delivery address" means it does what the site asks, or tells the person in the site's own words. It never presses Place Order again blindly.
- **Actual (Raham's order, 18 Nov):** Place Order brought up the site's address request instead of an order number. The page had changed, so the loop's check ("did the page change?") called the press done. Nothing read the site's message, and the AI planner tried again. Raham typed the address on the site himself.
- **Cause:** `loop.attempt_move` verifies any press by "the page changed"; for a press that orders, a validation message is a change. The site's words never reached the planner.
- **Fix:** after a change the loop reads the page on its next look: the site's confirmation (`done_words`, or `ORDER_DONE_TEXT` in the running text: "Thank you for your Order") — or its own messages (`loop.site_messages`: alerts, error-styled text, boxes marked invalid or required and empty). Those words go to the planner (`told_to_fix`). The same press straight after one the site did not take, with nothing done in between, is refused; a third try of the same press is refused; the run then stops with the site's words (`voice.site_did_not_take`), marked unconfirmed.
- **Proof:** `backend/orchestrator/test_order_outcome.py` (5): the message is read; a model that does what the site asks gets a second final screen and the order number; a model that presses again blindly presses once, and the person is told "It says: Please add a delivery address…". **Not yet proved live** (needs the real window restarted on this branch).
- **Status:** fixed in tests, live check pending

### R2 — The AI changed the cart with no final screen
- **Steps:** as R1, with copies left in the cart from earlier runs.
- **Actual:** the AI lowered a quantity and moved a book to the wishlist: a change to the account nobody agreed to.
- **Fix:** `loop.CART_EDIT_WORDS`: a press to remove, delete, move to or add to a wishlist, save for later, update or empty a cart, increase or decrease, and any quantity typed or chosen, is a change (`would_change`): it gets a final screen and waits for "Do it".
- **Proof:** `test_order_outcome.py::test_a_change_to_the_cart_waits_for_the_person` (Remove, Decrease quantity): final screen shown, "Don't do it" leaves the cart as it was.
- **Status:** fixed in tests

### T1 — The Teach a task bar covers the website's top menu
- **Steps:** home, "For helpers: teach a task", any website.
- **Actual:** the overlay shrinks to a 160px bar at the top, over a site view that stays at the window's origin, so the top 160px of the website (its menu) is under the bar.
- **Fix:** while the bar shows, the site view starts below it (`frontend/electron/main.ts`, `place`). It keeps its 1280x800 size, so the page's viewport, perception and every kept routine are unchanged; it reaches past the window's bottom edge by the bar's height, which CLAUDE.md records as measured safe. Back at the origin when the bar goes; the help-me step still places it itself.
- **Proof:** type-checked (`tsc -b tsconfig.electron.json`). **Not yet seen in the real window.**
- **Status:** fixed in code, live check pending

### R3 — "Which one?" on Readings' front page: the same book twice, and a book sharing one word
- **Seen live (18 Nov, night):** goal "Order me Gitanjali Song Offerings on Readings, cash on delivery". The front page now lists the book, so the cards came before any search: "Gitnajali (Song Offerings)" twice (two strips) and "The Song Of Achilles" (the word "song").
- **Fix:** `llm_loop.cards_about` keeps one card per name and price. When the best card says two or more of the goal's words, it drops cards that say fewer than two (or than half of the best). Tests: `test_which_one.py` (12 pass, 2 new).
- **Status:** fixed in tests; live once the backend is restarted
- **W1** (Railways stations) was seen again the same night, 20 minutes after a restart. Still open. **Fixed 2026-11-19 (night)**, cause above.


### W2 — An answer further down a long page never reaches the model
- **Steps:** live, "How much does a normal 36-page passport valid for 10 years cost on the passports website?" (and the urgent-passport time).
- **Expected:** Rs 13,500 (5 working days), read from the tables on dgip.gov.pk's ordinary passport page.
- **Actual (18 Nov, live, 1 run each):** SIMBA opens the right page, the model says "The fee table is not showing in the text here", clicks round the site and stops with "I couldn't do this on this website."
- **Cause:** the page text is 16,044 characters; the answers start at 4,128 and 5,278; the planner is shown the first 2,400 (`llm_loop.CONTENT_CHARS`).
- **Fix (18 Nov):** a page too long to give whole now leads with its parts about the goal (`llm_loop.about_the_goal`): table rows under their headers and sentences holding the goal's words, a word found on most of the page ("passport" on a passport site) not enough on its own, at most 1,200 of the 2,400 characters; the rest is the page from the top as before. Long runs with no full stops are split into 200-character pieces, not cut (FCCU's answer sat at the end of one). The answer check is unchanged.
- **Proof live (real window, one run each):** urgent passport "5 working days", 72 s; passport fee "Rs.13,500/-", 67 s; FCCU "Admissions for Computer Science are not open for the Spring.", 54 s. Tests: 5 new in `test_open_goal.py`; the six AI-planner test files 81 passed.
- **Status:** fixed

### W3 — The passports home page's "Fee" link opens a picture SIMBA cannot close
- **Steps:** live, passport fee goal, 18 Nov, run 2.
- **Actual:** the model pressed the home page's Fee link despite the site note, a picture opened in a pop-up, two presses on its close did nothing, and the stall rule stopped the run. Seen once in three runs.
- **Status:** reproduced once, not fixed. **Seen again 2026-11-19 (night), 2 runs of 2**: the model closes the picture, opens Fee again, and the stall rule stops it. Still not fixed: a lightbox that ignores its close button may close on Escape; untested.

### W4 — A link labelled "APPLY NOW" that only opens a page gets a final screen
- **Steps:** live, "Is FCCU taking Computer Science admissions for Spring 2027?".
- **Actual:** on FCCU's Admissions page the link to the Bachelor's page reads "APPLY NOW"; SIMBA treated it as a change and showed a final screen for a question. Safe (nothing was sent; the checker pressed Don't), but wrong for the person. Worked round with a site note (the next run passed); the general rule is flagged in DECISIONS.md.
- **Status:** worked round

### F1 — In the task frame the step could scroll sideways and lose its left edge
- **Found (2026-11-18, real window, 150%):** a step's icon and buttons touched the white panel's left edge; the panel had been scrolled 24px sideways.
- **Cause:** StepShell's level-1 outline (`absolute -inset-x-12`) is invisible inside the frame but was still laid out 48px wider than the middle panel, so the panel could scroll; a press scrolled it. Since the frame of 2026-11-17.
- **Fix:** the outline is not drawn inside the frame. **Status:** fixed (seen in the real window).

### F2 — Test runs filled the real My bookings
- **Found (2026-11-19, real window):** My bookings listed "Order the book for me, cash on delivery (practice)", 127.0.0.1, number 4711, many times.
- **Cause:** tests that complete a scripted order kept it through `bookings.py`, whose file is `data/bookings.json` unless `SIMBA_BOOKINGS` is set, and no test set it.
- **Fix:** `conftest.py` gives every test its own bookings file. **Proof:** 32 booking and payment tests run; `data/bookings.json` unchanged (same checksum). **Status:** fixed; the 46 old test entries are still in the file, waiting for Raham's word.


### F2, again — the subprocess backends of the tests (2026-11-19, night)
- **Found:** 13 test orders in the real My bookings after one night of test runs, though F2's fix was in; and the real recipes and trace memory emptied at about 05:59.
- **Cause:** backends that module fixtures start in a subprocess start before any test's own fixture, so they used the real `data/` files; and `test_tiles` and `test_routines` send such a backend "forget me", which clears recipes, routines, added websites, the vault and the trace memory. (The vault file was not changed: last written 17 November.) Evaluation scripts never set a bookings file at all: one replica benchmark put 30 practice orders in it.
- **Fix:** `conftest.py` sets every store's file for the whole run before anything starts; `tools/evaluation/conditions.py` sends evaluation scripts' orders to `.scratch/evaluation/bookings.json`. **Proof:** 11 store-touching test files, 254 passed, no file in `data/` or `traces.db` changed. The 13 + 30 entries removed from `data/bookings.json` (backups in `.scratch/overnight/`). **Status:** fixed.

### H1 — Two hand-over tests wait for ever
- `test_card_payment::test_in_handover_mode_nothing_is_typed` and `test_gateway::test_a_bill_paid_by_card_through_the_gateway_end_to_end`. After "Pay now" the test gateway asks for a one-time code; SIMBA hands the page over again (`help-me: other (payment)`), and the scripted person, who did the card and the code in one go, never answers. Same on `main`'s `loop.py`, line for line. The code follows the 17 November design (SIMBA presses Pay); the tests are older. **Status:** open; tests to be updated.

### O3 — OLX's search box "covered by something else"
- **Live, 2026-11-19, 2 runs of 2:** "Find Cars, Mobile Phones and more… is covered by something else (fixed at z-index 5, covering 100% of the viewport), so a click there cannot land." Likely the invisible backdrop OLX puts behind its open suggestion list. Typing (`fill`) needs no click, but the cover check ran before every way of typing. Not reproducible headless (OLX shows a headless browser an empty page). **Seen in the real window:** once the box has text, a full-screen fixed div (30% black, no text, z-index 5) is there; SIMBA's first way of typing works, the click-first way is refused. **Fixed:** only what clicks is checked for a cover (a press, and the ways of typing that click first). `test_typing_under_a_backdrop.py`, 3. **Status:** fixed, not yet re-run live.

### D1 — Dawn: an answer found, then the checker timed out
- **Live, 2026-11-19, batch B:** the model gave the top headline (with curly quotes); the checker saw no closing screen within its 80 s of quiet. The run before passed in 35 s. Not explained; a test run was using the machine at the same time. **Status:** open, seen once.

### C2 — FCCU's "Bachelor's Programs" link leads to "Page not found"
- **Live, 2026-11-19:** the model followed it, met a 404, and went round the site's links until it stopped. The website's own link; the catalogue's FCCU note may need the working address. **Status:** open.

### O4 — OLX: an answer read before searching, then gone
- **Live, 2026-11-19, 2 runs of 2 after the O3 fix:** the model typed "used laptop", then answered "Rs 11,000" without pressing Search, from what the page showed behind the open suggestion list. The list then closed, the price was no longer on the page, and SIMBA refused an answer the page no longer says ("not confirmed"). The refusal is right; the model should search first. **Status:** open.

### C3 — The live checker called a step carried on from a stop
- **2026-11-19:** the overlay keeps "I couldn't do that. I'm carrying on." in its list of steps; the checker read any "I couldn't" as SIMBA stopping, so FCCU's correct answer was recorded as stopped. **Fixed** in `live_check.py`, tested; the rerun passed. Earlier results recorded as "stopped" with that sentence may be passes.

## Found in the real window, 2026-11-20 (finishing the build)

### T1 — The ticket's To said "Yes, that's right"
- **Found:** "Find train times", after the journey was read back and agreed: the card's To line showed the button's words. **Cause:** a choice button's label was kept as a fact named by the question's words ("… to Karachi …" reads as To). **Fix:** a button that agrees or carries on is not a fact; its "So far" line is what was agreed (`journey.agrees`). `frontend/test_card_answers.py`. **Status:** fixed.

### T2 — A refused answer stayed on the card and in "So far"
- **Found:** the practice bill, reference "abc12": SIMBA said "That doesn't look like a 14-digit reference number." and asked again, but the card showed Reference abc12, "1 of 3 filled in", and "So far" kept it with a Change button. **Fix:** when the same question comes back with a note, what the last answer added is taken back (`store.refused`). **Status:** fixed, tested.

### T3 — The bill's Amount said "AUG 2026"; the pay screen lost the due date
- **Cause:** the final screen's "Bill: AUG 2026" matched the Amount line; the pay screen's details replaced the bill's. **Fix:** "Bill" alone is not an amount; a second final screen adds to the first (`store.mergeDetails`). **Status:** fixed, tested.

### T4 — A station chosen filled the line called "Bus" on a train goal
- **Found:** "trains from Lahore to Rawalpindi tomorrow", "Which Lahore station do you mean?" → "Lahore Jn." showed as Bus; and a goal saying "trains" (plural) was not a ticket at all. **Fix:** a chosen station that starts like From or To replaces it; plurals count (`journey.shapeOf`, `rideWord`). **Status:** fixed, tested.

### W4/C2, again — FCCU's deadline ended stuck
- **Found:** the home chip "Admission deadlines", live: "Bachelor's Programs" (a hover menu under the banner) refused twice as covered; the task stopped ("I'm stuck, so I've stopped." with "Ask a helper to show me once", as designed). **Fix:** the second try follows a plain link even under a cover (DECISIONS.md, 2026-11-20). `backend/orchestrator/test_link_under_a_cover.py`, 3. **Proof, live:** the chip then answered "Nov 24, 2026", which is the page's own "Deadline for Nov applications". **Status:** fixed.

### P1 — An AI answer did not say what it was about
- "Rs.2065" over "What I found", with no book and no website named. **Fix:** the chosen item names the answer; the website named in the goal is shown above it. **Status:** fixed.

### Seen, not a bug
- The SIMBA window was minimised while a task ran; SIMBA waited ("I waited while the window was closed." with Carry on), as designed. Cause of the minimising not known (nobody was at the machine).
- A script's press right after scrolling is ignored by the press guard; a person's press is not (measured: 21 s since the button last moved). Scripts must wait, as `live_check.py` does.

### R4 — A recipe that no longer worked was replayed at the start of every run
- **Found (final smoke test):** "Find the price of the book The Alchemist on Readings" passed three times earlier in the day, then ended "I'm stuck" twice in a row. The saved recipe for that goal began with an "ask" on the front page, which SIMBA refuses there ("an ask with nothing to choose between"), so every replay began with a failed move and the model started from a confused history. **Cause:** a refused ask was still recorded as a recipe move; and a recipe that failed was kept. **Fix:** a refused ask is taken off the recording; a recipe left because a move did not work is forgotten (`RecipeStore.forget`); the bad recipe removed from `data/recipes.json` (backup in `.scratch/today/backup/`). **Proof:** readings-price 2 of 2 right after (63 s and 67 s). `test_recipes.py` +1. **Status:** fixed.

### S2 — A search form's "Submit" gets a final screen on a look-up
- **Found (final smoke test):** the model used Readings' Advanced Search; the safety gate showed "I'll press “Submit” on the site. This makes a change there." with Do it / Don't, and the card turned into "Your order" with Item "Submit". Safe (nothing happens until the person chooses), but wrong for a search. Same family as W4 ("APPLY NOW"). **Status:** open, flagged for Raham (the gate's words are his decision).

### Seen, live-site variance (20 Nov evening)
- Readings' results page sometimes read with 44 to 49 elements instead of about 133 (still loading): once the model said the book's page "doesn't show a price"; once an order stopped after the results did not take a choice. Readings order to its final screen 2 of 3 today; price 4 of 5 (the fifth was R4).
- The home screen's site list, just expanded with "See all 28": the first press on a card can be ignored by the press guard (the list is still moving); a second press works. Known since 16 November (STATUS.md, Aly).
- Two `test_sign_up.py` tests fail with `'Person' object has no attribute '_websocket'` — the same on last night's commit `ca666cf`, so not from today's changes; their scripted person predates the checklist's Pause poll. **Status:** open (tests to update, like H1).

## From Raham's own testing (21 Nov) and the live checks after it

### R5 — Three prices for one book on Readings
- **Found by Raham, real window:** "Which one?" showed The Alchemist at "Rs.229", the answer said Rs.2065, and "So far" said Rs.2295; the real page then showed Rs.3145. **Causes, measured on the live page:** (1) the card took the first price in the tile, which is the crossed-out old price (`<del>Rs.2295</del> Rs.2065`); (2) the card's price was cut to one line beside a long title, so "Rs.2295" showed as "Rs.229" (and "The Alchemist" as "The Alchemi"); (3) Rs.3145 is another edition, under "More Buying Options". The answer, Rs.2065, was right. **Fix:** the card's price skips struck-through text (`cards._FIND_JS`); the card puts the price under the name, never cut (`ChoiceCards.tsx`). **Proof:** live cards now give the price paid (The Alchemist Rs.2065, the 25th anniversary Rs.4045). `test_which_one.py` +1, `frontend/test_build_card.py` +2 (100% and 150%). **Status:** fixed.

### R6 — The proof picture's ring drawn over the header
- **Found by Raham:** "See it on the real page" ringed the header's search box, on a picture scrolled past the price. The ring was the price's size: Readings, signed in, keeps its header at the top while the page scrolls, and the picture scrolled the price 40 px from the top, under it. **Fix:** room for a header (160 px), two frames waited after the scroll, the rings measured again where the page now is, and a ring whose target is hidden behind something is dropped (`loop.take_proof`). **Proof:** `test_proof.py` +1 (fails on the old code: the title's ring at y 40, under a 90 px header). Not reproduced live (needs the signed-in page). **Status:** fixed, tested on a copy.

### F1 — FCCU: "24 November" alone, when the last deadline is 5 January
- **Found by Raham:** the page's TIMELINE has three rounds (Nov 24, Dec 10, Jan 5, 2027). "Nov 24" was the next one, so not wrong, but alone it reads as the only one. **Fix:** an AI answer may hold every value the page lists that answers the goal, each checked on the page word for word, and its sentence says which is next and which is last (`llm_loop.answer_parts`, the planner's rule). **Proof, live:** "There are three deadlines: Nov 24, 2026, then Dec 10, 2026, and the last is Jan 5, 2027." 2 of 2. **Status:** fixed.

### C2, closed — FCCU's way to the Bachelor's page
- **Live, 2026-11-21:** the deadline question stopped stuck again (the menu link covered, another leading to "Page not found"). **Fix:** the AI planner may open a page of the same website at an address the site's notes write, exactly, once a run (`OpenGoalPlanner._may_open`, operation "open"). **Proof, live:** "opening /bs-programs/ from the site's notes", answered, 2 of 2. `test_open_address.py`, 3. **Status:** fixed.

### S2 and W4, closed — a search's Submit and an "APPLY NOW" link on a look-up
- **Live, 2026-11-21:** a Readings price look-up ended on a final screen for Advanced Search's "Submit" (again). **Fix, at Raham's word ("Fix both"):** `loop.only_looks`, on a goal that only looks: a plain link to another page of this website, or a Submit/Search/Find on a form with no person, card, file or message box and whose filled boxes say what to look for (or a GET form). A goal that does something keeps every final screen. `test_only_looks.py`, 5. **Proof, live:** the price look-up went through Advanced Search with no final screen. **Status:** fixed.

### R7 — A look-up opened another edition by itself
- **Live, 2026-11-21, after S2:** "Find the price of the book The Alchemist" opened and priced "The Alchemist (Translation)", Rs.1660; "Which one?" was only ever shown on a look-up when the model asked. **Fix:** on a look-up, a press on one of several matching results stands only if it is the one result named exactly as the goal names it; otherwise "Which one?" (`OpenGoalPlanner._not_the_one`). `test_which_one.py` +1; checked on the live results page (only "The Alchemist" passes). **Live after the fix:** 1 run asked "Which one?" and answered Rs.2065; 1 run replayed a recipe kept from the wrong run and priced the Translation again; the recipe has since been replaced by the good one. Why the rule did not stop the replayed press is not established (likely the Advanced Search results page): a log line now says when it cannot show cards. **Status:** fixed for the model's own pick; the replay case open.

### Trains: only one of eight shown
- **Found by Raham:** "There are 8 trains" showed the fastest and "and 7 more", with no way to see the others. **Fix:** "Show all 8" opens every train in place, scrolled inside the answer, the fastest still marked; "Show fewer" folds it (`App.tsx` Tickets). `frontend/test_closing.py` +3 (each window size). **Status:** fixed. Choosing a train to book on the live site needs Raham signed in (not started).

## The live checker (22 Nov)

### E1 — The live checker passed answers that were wrong, or not answers at all
- **Found:** reading the 21 November live runs by hand (EVALUATION.md, 2026-11-21): two Readings runs gave the wrong book, "The Alchemist (Translation)" at Rs.1660, and the checker passed both, since its pattern was only "a price". Looking further: it matched the **whole screen**, which since 18 November holds the task's goal in the rail beside the answer. Five tasks' patterns match their own goal (`pakwheels-car` "alto", `zameen-rent` "rent", `dawn-top-story` "story|dawn", and the two order tasks `fccu-apply`, `railways-book`), so on those any closing or final screen passed.
- **Fix:** `live_check.judge` reads only the answer (heading, sentence and findings: `ANSWER_JS`) or the final screen's sentence and details (`FINAL_JS`); a task may need several patterns (`expect` as a list) and may `reject` one (another edition, the crossed-out price); `checks` says whether the right answer is known (`answer`, with the day a person read it off the page) or only its form (`shape`). Each run now keeps the answer it was judged on (300 characters) and why it failed.
- **Proof:** `tools/evaluation/test_live_check.py` 16 (11 failed on the old checker), including that no task passes on its own goal's words; the two readers checked against the built overlay (`frontend/test_closing.py`, `frontend/test_build_card.py`, +1 each). Recorded answers re-judged: the Translation and the crossed-out Rs.2295 now fail, the right Rs.2065, FCCU's three deadlines, the passport fee and time pass. **Status:** fixed; not yet run live.

## Live reproduction (22 Nov), real window, stack restarted

### F2 — FCCU: the timeline reached the model cut at "Deadline for Dec"
- **Live, 2026-11-22, 07:06:** "When is the deadline for December Bachelor's admissions at FCCU?" ended on a final screen for "APPLY NOW" (the application site, another domain; the gate rightly held it; nothing pressed). The model's last reason: "The December deadline date is cut off on this page". **Cause, from the model log:** the timeline is one run of text with no full stops; `about_the_goal` splits such runs into 200-character pieces and chose only the first, which ends at "December 2026 FEAT Deadline for Dec"; "December" in the goal did not match "Dec" on the page. **Fix:** a chosen piece brings the pieces either side of it in its run, joined back into one line; a month in a goal also finds its short form (`llm_loop.about_the_goal`, `_term_pattern`). **Proof:** `test_labelled_answer.py`; live after the fix, the December question right 2 of 2 (58 s, 51 s), the general question 1 of 1 with all three cycles. **Status:** fixed.

### F3 — A bare date does not say whether it is the deadline or the test
- FCCU's timeline gives, for each cycle, "Deadline for … applications", "FEAT Accuplacer" (the test, tentative) and "Merit List to be Displayed". "Dec 10, 2026" alone does not say which, and Dec 12 is the December test. **Fix:** each value of an AI answer is shown under the page's own name for it: the model may write "name: value" (the name must be on the page right before the value, `tie`), and a value given bare takes the name of the one table row or label that holds exactly it (`name_of`). A value under a name the page does not put before it is sent back. **Proof:** live, "Deadline for Dec applications · Dec 10, 2026"; the proof picture rings the three deadline rows and none of the test rows. **Status:** fixed.

### R8 — Railways booking: the class choice is refused, and the run stops
- **Live, 2026-11-22, 07:18:** Lahore Jn. to Karachi Cantt, Friday 27 November, 6DN Green Line chosen from 8 trains, the site's "Booking" pressed. The site opened a class choice (Economy Rs.5600, AC Lower/Standard Rs.11650, AC Parlor Rs.13200, AC Business Rs.14600). The model asked "Which class would you like…?" three times; SIMBA refused each: "an ask with nothing to choose between" (its card finder found no list on the dialog), and the run ended "I'm stuck, so I've stopped." **The furthest live checkout stage: the class choice.** Sign-in, passenger details, the site's summary and payment were not reached; nothing was booked.
- **Cause:** the class choice is a set of radio buttons; an ask was answered only from a drop-down's options, an open list's `option`s or result cards. **Fix (13:00–13:45, at Raham's word "Yes, fix the class choice"):** an ask about radio buttons offers them as the question's buttons, an open dialog's own only, one group by the page's `name` (`_radio_choices`); the question loses the list of options after its colon (`_question_alone`); the one chosen is pressed (or left, when already ticked). Found on the way, each live: (a) the press of a radio changed nothing a page signature holds, so the model was told "Your last action changed nothing" (a radio press now counts once, like a box filled); (b) Economy was ticked when the dialog opened, the press was rightly skipped, and the model, shown no tick, asked again: the list now marks a ticked input `[checked]`, and a second question about a set the person already answered goes back to the model when the page holds the choice ticked (the site's radios are Element UI labels, `role="radio" aria-checked`, which the reading holds no tick for, so the tick is asked of the page, `loop.already_chosen`); (c) the ticket took "Which class would you like: Economy (Seat) Rs.5600.0" for the **Train** and kept the train card's Rs.11650 as the **Total**: a radio choice now gives "Class: Economy (Seat)" and "Price: Rs.5600.0", and the ticket puts a class in **Seat**. **Proof:** `test_class_choice.py` 7 (the ARIA case fails on the old check), `frontend/test_build_card.py` +1; live 13:42, 6DN, class asked once, Economy, straight to SIMBA's final screen for the site's Confirm with the ticket "Seat: Economy (Seat)", "Total: Rs.5600.0". **The furthest live checkout stage now: SIMBA's final screen for the class dialog's Confirm**, held there (no "Do it" pressed on a live site); sign-in, passenger details and the site's summary are behind it. **Status:** fixed to that point.

### R9 — "Karachi" becomes a station question with nothing to choose by
- **Live, 2026-11-22:** the same search gives 1 train to Karachi City and 8 to Karachi Cantt. SIMBA asks "Which Karachi station do you mean?" with only the names; a person who does not know which station has the trains can pick the one with 1. **Status:** open. Options: say how many trains each station has before asking, or search both and show them together.

### R10 — A train card's price is one class's fare
- "Which one?" showed 6DN at Rs.11650; the same train has Economy at Rs.5600. The card takes the first price in the row (AC Standard). **Status:** open; the card should say "from Rs.5600", or the class first.

### R12 — The class Confirm's final screen: page numbers without names, and "Complete"
- **Live, 2026-11-22, 13:42:** the final screen for the class dialog's Confirm lists, after the person's choices, "125: Rs.7600", "0: Rs.3750", "47: Rs.7600": seat counts and fares of other trains, read from the results table under the dialog (`amounts_on_page`). The Train row still ends "- Rs.11650" (the card's price, R10). The ticket says "Complete" and "Ready to check" though sign-in and passengers are still to come. Nothing wrong was done (the screen waits for the person), but it is not what the person is deciding. **Status:** open. Options: the page's amounts only from the open dialog when one is on top; a "Confirm" that only chooses (no money, no record) treated as a step of the booking rather than its final screen. The second is a change to the final-step rule's reach, for the team.

### R11 — Smaller things seen today
- A price look-up shows an empty "Your order" card (Item, Price, Delivery, Payment) on the right while it works: it reads as if something is being ordered. Open.
- Karachi City's result says "Arrives 08:20" for a 26 h 20 min journey leaving 06:00, without "next day" (Cantt's says it). Open.
- Readings' "Which one?" showed 12 cards for "The Alchemist", among them "Watch Hollow". Open.
- Two `test_calm_planner.py` tests failed in a 21-file run and passed when run alone (order-dependent, like `test_ai_settings` on 21 Nov). Open.


## The evening of 22 Nov (Raham away): railway accuracy, the summary, look-ups, tests

### R10 — fixed: a train's card was one class's fare
- **Fix:** a table row holding several fares is "from" its lowest (`cards._FIND_JS`); the chosen card's name and price are two facts, and the class's own price replaces "from" (`loop`, latest fact of a name). **Proof:** `test_rail_booking.py` (6DN "from Rs.5600"; the review's price Rs.5600.0 and never 11650); live 18:51, the 6DN card "from Rs.5600", the ticket "Price from Rs.5600" before the class. **Status:** fixed.

### R12 — fixed: the review listed other trains' seat counts and fares
- **Fix:** the review's amounts come from the open dialog only, without its unticked choices; a bare number is never a label; an amount already in the review is not repeated (`loop._REVIEW_TEXT_JS`, `amounts_on_page`). The ticket says "To check" on a final screen and "Confirmed" only with the site's own number. **Proof:** `test_rail_booking.py` (no 4900, 8700, 264 or 125 in the review); `frontend/test_build_card.py`. **Status:** fixed.

### R11 (part) — fixed: arrival without "next day"; the empty "Your order" on a look-up
- Card names read each cell's own words: "20:40 13:50 (next day)" (live 18:51, every Lahore-Karachi card). A goal phrased as a question gets the answer card (`journey.shapeOf`). **Status:** fixed. The Karachi City answer of the fixed plan was already right when the journey time is read.

### R8, continued — the class Confirm, and the furthest live stage
- Read from the site's own code (`backSeatPage`): the class Confirm checks the buyer, keeps the class and opens `/booking`; nothing is ordered. **Fix:** a dialog's Confirm that only confirms a choice gets no final screen (`loop.only_chooses`). **Live 18:53:** "Press Confirm." as an ordinary step, then the site's "Re-login" (the session had expired), then **the sign-in handed to Raham** ("Please sign in to the website here. I can't see your password."). **The furthest verified live stage: the site's sign-in, after the class Confirm.** Passenger details and the booking summary are verified on the replica (`replicas/railways` /buy, `test_rail_booking.py`): the run stops at a final screen for "Proceed to Payment", and "Don't" sends nothing (/pay never asked for).

### W3, O4, C2, W4, R3 — fixed in the AI planner, on local copies of each case
- **W3** a link whose address is a picture is refused ("opens a picture, not text"). **O4** an answer while a typed search has not been sent is sent back once; and a price the page does not put next to what the goal names is sent back once (written when OLX's "Rs 5.70 Lac" was taken for a featured car: it was a Lenovo Legion laptop, and the earlier OLX failure was the answer's wording for the shape check). **C2** a link that leads to "Page not found" is left by going back and never pressed again. **W4** on a look-up, any ordinary web link opens without a final screen, another website's included. **R3/R7** a price read off a list of several editions at different prices is read on the exact edition's own page, else "Which one?"; "price", "cost" and like words no longer make a card "about" the goal ("Watch Hollow"). **Proof:** `test_lookup_repairs.py` 5. **Status:** fixed on local copies; the live checks are in EVALUATION.md.

### P1 — fixed: an ignored press was silent
- The press guard ignores a press on a button that has just moved (a card scrolled into view, live 18:01: 14 ms). Nothing was shown. **Fix:** the button is outlined and a note says "That had only just appeared. Press it again." **Proof:** `frontend/test_press_guard.py` 4. **Status:** fixed.

### H1, the two `test_sign_up` tests — fixed
- **H1:** the person paid on the page during the card hand-over, and SIMBA then asked to pay again and handed over a second time, where the scripted person waited for ever. A page that already says it is paid is now reported as paid. **`test_sign_up`:** the scripted person had no `poll` (the checklist's Pause), the goal "Make me an account" was taken for a look-up, and "we sent you a verification link" for a refusal: all three fixed. **Proof:** the four tests pass (12 s and 34 s).

### The two `test_calm_planner` tests — not reproduced
- Run after `test_recipes`, `test_replay` and `test_saved_details`, with the old shared recipe and profile files, they passed (59 and 43 passed). Every test now has its own recipes and profile (`conftest.py`) as a safeguard; the cause is not established. **Status:** open, watched in the regression run.

### T2 — new, fixed the same evening: "Buy Now" got a final screen
- The rule "a press whose words say pay is never only moving on" first used the word list that includes "buy now"; Readings' Buy Now, which only opens the checkout, got a final screen (live, readings-order run 1, 18:56). Narrowed to "pay" and "payment". **Status:** fixed; readings-order re-run after it (EVALUATION.md).

### M1 — the SIMBA window was minimised while nobody was at the machine
- SIMBA rightly waits while its window is minimised ("window minimised: waiting before acting"). Restored from a script on the host's own window. If it happens during a demo: click SIMBA in the taskbar.

**J1 (found 2026-11-22, not fixed):** `frontend/src/journey.ts` `agrees()` holds a literal
backspace character where its regular expression's word boundary should be (in the last
commit, not new), so "Yes", "OK", "Go ahead" alone are never read as agreeing. One-character
fix; it changes which buttons the card treats as agreeing, so it wants a frontend test first.

## The reliability sprint (24 Nov, `fix/reliability-sprint`)

Reproduced on replicas and adversarial fixtures served under live-looking addresses (nothing
left this machine); each test below failed on the old code before its fix unless it says
otherwise. Live sites were not used.

### V1 — A "Continue" or an unnamed icon that sends a checkout form was pressed as a plain step
- **Steps:** a checkout page with a POST form whose buttons are an icon with no name and "Continue"; a move pressing either, cleared as "not a change".
- **Expected:** a press whose words say nothing, that sends a form by POST or sits on a checkout, payment or booking page, has its final screen; the lock refuses it otherwise.
- **Actual (old code):** both pressed; the form's POST reached the site (`test_safety.py::test_attempt_move_will_not_send_a_checkout_form_by_an_icon_or_continue` failed; 8 new safety tests failed).
- **Fix:** `Element.form` (perception reads which form a press sends, never by pressing); `safety.unknown_effect`, `transaction_stage`; the gate and the lock use them; the final screen says it cannot tell. **Side effect found:** the Railways replica's passenger "Continue" (`POST /booking`) and a checkout's "Continue" now ask once.
- **Proof:** `backend/perception/test_submits.py` 4, `test_safety.py` +9, 0 POSTs reach the site. **Narrowed (Raham, same evening):** the POST rule is for tasks that order, book or register; a look-up's POST-form "Next" is not asked about, unless the page is a checkout, payment or booking stage.
- **Status:** fixed on replicas; not run live.

### V2 — "Do it" was not checked against the page before the press
- **Steps:** a final screen for Place order at Rs. 1450; the page changes the total to Rs. 1650 (or the button's words) before the person answers "Do it".
- **Expected:** the old yes does not stand; the screen is shown again, updated, saying what changed; nothing pressed meanwhile.
- **Actual (old code):** pressed at once on the first yes (adversarial `stale-price`, `changed-button`).
- **Fix:** `contract.ActionContract` read when the screen is shown and again after "Do it"; `contract.drift`; up to 3 showings, then stop.
- **Proof:** `test_verified_action.py` (price, button, a page that keeps changing, "Don't" on the updated screen).
- **Status:** fixed on replicas.

### V3 — A page showing another quantity, edition or class than asked was offered for "Do it"
- **Steps:** goal "Order The Alchemist…" with the cart at Qty 2; goal "the 2nd edition" with the 3rd in the cart; goal "economy" with "AC Business" on the summary.
- **Expected:** stopped before any final screen, saying what differs.
- **Actual (old code):** the final screen was shown and, on "Do it", the order was placed (adversarial `wrong-quantity`, `wrong-edition`, `wrong-class`).
- **Fix:** `contract.intent_of`, `contract.conflicts`, checked in `carry_out` before each final screen (not for a cart edit).
- **Proof:** `test_contract.py` 18; `test_verified_action.py` quantity and edition.
- **Status:** fixed on replicas.

### V4 — A "Thank you for your order" banner counted as the site confirming; an uncertain order press could be made twice
- **Steps:** a checkout with a promotional "Thank you for your order!" line; Place order does nothing visible; the model keeps pressing it.
- **Expected:** not confirmed; never pressed a second time.
- **Actual (old code):** the banner read as confirmation, so the press was "taken"; a second final screen and a second press followed (`test_a_thank_you_banner…` failed: 2 presses).
- **Fix:** only a confirmation new since the press counts (`contract.outcome`); an uncertain change is never pressed again in the run. **Found alongside:** a later confirmed change did not clear an earlier unconfirmed press, so a run that ordered ended "not confirmed".
- **Status:** fixed on replicas.

### V5 — The person's goal went to the model unredacted
- **Steps:** `LLMPlanner._decide`, the read-back and the router with a goal holding a phone number, a CNIC, an email, a card number or a kept address.
- **Expected:** none of them in anything sent to a model or its transcript.
- **Actual (old code):** `self._task.goal` was passed as typed (confirmed in the source at `9f25824`, `llm_loop.py:357`; `router.py:281`; the read-back).
- **Fix:** `privacy.redact_goal` in all three. **Proof:** `test_privacy.py` 5. **Status:** fixed.

### V6 — Any web page could drive SIMBA over `/ws`
- **Steps:** a WebSocket to `/ws` with `Origin: https://evil.example`.
- **Expected:** refused (1008) before a word; the overlay still connects.
- **Actual (old code):** accepted, and sent the home screen's goals (`test_ws_boundary.py` 2 of 3 failed).
- **Fix:** `app.ws_refusal` (overlay origins only; the installed app's launch token, `backend.ts`); the overlay never shows the token. **Status:** fixed; the installed app not rebuilt or run with it.

### V7 — A press could take the run to another website without anyone noticing
- **Steps:** a look-up on shop.example; the model follows "Special offer" to evil.example, then presses "Claim" there.
- **Expected:** "This has taken us to another website… carry on there?" before anything is done there.
- **Actual (old code):** the run went on and pressed on the other site (`test_other_website.py` failed).
- **Fix:** `safety.site_of` (registrable domain) and the question at the top of each turn, live sites only, for tasks that order, book or register; a look-up keeps W4 (Raham's clarification). **Status:** fixed on replicas.

### R7 (continued) — A recipe kept from a wrong run replayed the wrong edition
- **Fix (24 Nov):** recipes carry a version, their start path, the item opened and the day; an old-format recipe is not replayed; a press on a variant of the goal's item is never learned nor replayed (`recipes.entity_mismatch`). `test_recipes.py` +5 (all failed before). **Status:** fixed on replicas; the live replay check not run.

### B3 (note) — Stop was ignored while a step was on screen
- **Fix (24 Nov):** a `task.cancel` while an answer is awaited is that step's Stop (`Connection.receive`). `test_cancel_while_asked.py` 3 (1 failed before). **Status:** fixed.

## The independent review and the live sprint (25 Nov, `fix/reliability-sprint`)

ChatGPT ran `contract.py` on 24 Nov and found five ways a wrong action could pass (A-E).
Each test named below failed on the code of 24 Nov before its fix.

### A — A later fact could overwrite the goal's own requirement
- **Steps:** goal "Book an economy seat …"; a model's pick or a page fact "Class: AC Business" in the run's facts.
- **Actual (24 Nov):** `Intent.chose` replaced "economy" with "ac business", so the AC Business page passed.
- **Fix:** `Intent.stated` (what the goal says); a fact fills only what the goal left open; only the person's own answer to a question (`run.answered`, `by_person=True`) changes a stated requirement.
- **Proof:** `test_contract.py::test_a_page_fact_cannot_override_the_goals_class`, `…fills_only_what_the_goal_left_open`. **Status:** fixed (pure and loop).

### B — The wrong selected item passed when the right word was elsewhere on the page
- **Steps:** a fare table naming Economy and AC Business, "Seat type: AC Business" selected; the goal says economy.
- **Actual (24 Nov):** no conflict: "economy" was somewhere on the page.
- **Fix:** `conflicts` compares what is *selected*: labelled lines ("Seat type: …", "Departure date: …", "Train: …"), the final screen's own lines, ticked radios and a list's chosen option (`loop.selected_on_page`). Several values with none selected → "I can't tell which … is chosen" (fails closed). Also a named train ("Green Line", "6DN") and a price limit ("under Rs 2000") against the labelled total.
- **Proof:** `test_contract.py` 8 tests (class, element, several classes, edition, several editions, date, train, price limit). **Status:** fixed; live false-stop rate measured on the Readings and Railways runs below.

### C — A changed total could pass because the old amount was still on the page
- **Steps:** "Price of one: Rs. 1450", "Total: Rs. 1450"; the total becomes Rs. 1650 after "Do it".
- **Actual (24 Nov):** no drift (the subset check saw 1450 still there).
- **Fix:** `contract.total_of` (the labelled total, strongest label first; none when several differ) bound into `ActionContract.total`; the item by name (`ActionContract.item`).
- **Proof:** `test_contract.py` 3; `test_verified_action.py::test_a_changed_total_is_caught_though_the_old_amount_is_still_on_the_page`. **Status:** fixed.

### D — Another button with the same words could replace the agreed one
- **Steps:** after the final screen, "Place order" is replaced by a "Place order" in a form posting to `/subscribe`.
- **Actual (24 Nov):** `drift` compared the words only; the yes stood.
- **Fix:** `ActionContract.effect`: tag, type, form method, where it sends, which form, its handler, read from the element by its node (`loop.target_effect`, nothing pressed). A node re-drawn with the same effect keeps the yes.
- **Proof:** `test_verified_action.py::test_another_button_with_the_same_words_loses_the_yes`, `…same_button_drawn_again_keeps_the_yes`. **Status:** fixed.

### E — A bare "Thank you for your order" was taken as this order confirmed
- **Steps:** Place order leads to "Thank you for your order" with no number and no item.
- **Actual (24 Nov):** confirmed; with the model's answer the run said done.
- **Fix:** `contract.judge`: confirmed only by a new confirmation tied to this attempt — a reference the page did not have before, or the agreed item named — and not when it states another total. Otherwise "uncertain" with why, re-judged on each later page (a slow confirmation), and the run ends "I pressed … once, but I can't confirm it went through …", never "done". The press's own failed check is judged the same way.
- **Proof:** `test_contract.py` 5; `test_verified_action.py::test_a_bare_thank_you_is_not_said_to_be_done`. **Side effect:** `test_handover.py`'s replica confirmation had no order number; it now has one, as real sites do. **Status:** fixed.

### V5 (continued) — Redaction removed a value the task needed typed
- **Fix:** `privacy.mask_goal`: each value gets its own mark ("[your detail 1]"); the model is told to type the mark; the backend types the value (`LLMPlanner._unmask`) and keeps it out of later prompts. **Proof:** `test_privacy.py` +2. **Status:** fixed; not exercised live (no live task carries a personal value in its goal).

### P1 — A page read while its own spinner turned (Readings, BUGS 22 Nov)
- **Fix:** `loop.settled` counts finished requests and does not settle while the page shows it is busy (a visible spinner, loader, skeleton, `aria-busy`, a progress bar). **Proof:** `test_readiness.py` 2. **Status:** fixed for pages that mark themselves busy.

### S3 — An answer from a page that is not the search's results
- **Fix:** `llm_loop.results_for`: after a search is sent, an answer is taken only from a page whose address, a box or a heading shows the searched words; once a run, the model is told to search again. Opening a result clears it. **Proof:** `test_search_results.py` 3.

### O5 — OLX: the price without what it was the price of (live, 25 Nov)
- **Steps:** "Find the price of a used laptop on OLX", live.
- **Actual:** "Rs 29,000" alone; the model's sentence ("The Lenovo ThinkPad Core i5 laptop … Rs 29,000") was dropped for its "5".
- **Fix:** `answer_sentence` also allows a number the page itself shows. **Proof:** `test_labelled_answer.py::test_a_sentence_may_carry_a_number_the_page_shows`.

### R13 — The installed app ran Railways with the benchmark's model planner (live, 25 Nov)
- **Steps:** the backend started without `SIMBA_USE_HARDCODED_PLAN` (the installed app sets none; `run.ps1` sets 1); "Find trains from Lahore to Karachi next Friday", live.
- **Actual:** the stations were chosen, then "Fill in From" showed an empty box and a disabled "Yes, do that": the model had said to type "LAHORE JN.", but that planner always asks the person to type. The run waited until the checker gave up (115 s).
- **Fix:** the packaged app's backend gets `SIMBA_USE_HARDCODED_PLAN=1` unless set (`frontend/electron/backend.ts`, Aly's area): the written plans, as `run.ps1` runs them.
- **Status:** fixed in the launcher; live Railways re-run in the product configuration below.

### L1 — The live checker pressed a hidden copy of a button
- `live_check._press` clicked `.first`, which can be the task frame's hidden copy; now the first visible, enabled match (`_first_shown`). A checker defect, not SIMBA's; it had cost one OLX-era run on 22 Nov.

### F3 — An order's final screen did not say how many, how it is paid, or delivery (live Readings, 25 Nov)
- **Actual:** "Item: Gitnajali (Song Offerings) (Readings Classics)", "Total: Rs.465", and nothing on quantity, payment or delivery.
- **Fix:** `loop.order_lines`: the quantity the page holds, the way of paying it has ticked, its delivery charge, read off the page, on every shopping final screen. **Proof:** `test_verified_action.py::test_an_orders_final_screen_says_how_many_how_paid_and_delivery`.

### R14 — "Next Friday" read differently from run to run (live, 25 Nov)
- **Steps:** "Find trains from Lahore to Karachi next Friday" (Wednesday 25 Nov), live, twice.
- **Actual:** 27 November in one run, 4 December in the next; the second searched 4 December (the read-back said so; the checker agreed). The day came from the model (`details.understand` preferred the model's date).
- **Fix:** a day the person's own words name is read from them by `details.find_day`, the same every time; the model only fills a day they do not name. **Proof:** `test_details.py::test_a_day_the_person_names_is_read_from_their_words_not_the_model`. **Status:** fixed; not re-run live.

### R15 — The class asked twice (live, 25 Nov)
- **Actual:** Economy chosen and ticked; the model pressed it again and asked again; the guard that refuses a repeated ask shared its two tries with an unrelated refusal earlier in the run, so the person was asked a second time.
- **Fix:** its own budget (three), and the model is told which buttons go on (the dialog's "Confirm"). **Live after:** asked once, then Confirm, then the site's sign-in (2 runs).

### L1 (continued) — the live checker
- It now matches answers without case or full stops and in any order (the AI's "KARACHI CANTT", the plan's "Karachi City."), confirms each press landed (the overlay ignored "KARACHI CANTT" 407 ms after it appeared and asked for it again), and ends at SIMBA's sign-in handoff, judged on the last ticket seen.

### O6 — An answer sentence carried a second price (live Readings, 25 Nov)
- **Actual:** "The Alchemist … is listed at Our Price: Rs.2065, down from Rs.2295": right, but it put the crossed-out price beside the price; it rode in on the O5 fix, which let numbers the page shows into a sentence.
- **Fix:** a number the page shows may ride in, an amount of money may not unless it is the value's or the goal's own; then the answer is shown by itself. **Proof:** `test_labelled_answer.py::test_a_sentence_never_carries_another_amount_of_money`. **Live after:** "Rs.2065 The Alchemist".

### Open after 25 Nov
- **T5 (Aly):** in the AI planner's Railways booking the ticket's Seat stays empty after the class is chosen and confirmed (the backend has "Class: Economy (Seat)" and its price as facts); the class shows only in "So far".
- **R16:** before handing over the site's sign-in, the model pressed the site's "Re-login" three times (nothing typed; the handover then came).
- **H2:** `frontend/test_window_fit.py` (3) measures the home screen of before the 18-19 Nov redesign (remembered goals, three tiles with pictures, the teach entry); the wait for a remembered goal was removed, and it now fails at the first home screen of a fresh profile. Not reworked.
- **No live transaction confirmed on this code:** orders, the application and the booking stop at their final screen or the site's sign-in.

### The second independent review (25 Nov, on rc-2026-11-25)
- **V1 — a generic confirmation passed on the item's name elsewhere on the page.** `contract.judge` took a new "order placed" with the book named in a "You may also like" strip as this order's proof. **Fix:** evidence counts only inside the confirmation's own panel (`_regions`); the item needs the agreed total beside it. **Proof:** `test_contract.py`, 5 tests from `test_a_confirmation_naming_the_item_only_in_a_recommendation_is_not_proof`.
- **V2 — a review without the class passed as "no conflict".** **Fix:** `contract.assess` (match / mismatch / ambiguous / missing); a missing `material` requirement stops before the final screen; only the page's own lines are evidence, never `run.facts`. **Proof:** `test_contract.py::test_a_review_without_the_class_is_not_a_verified_match` and 4 more. Found on the way: `test_rail_booking` showed the stations are absent from Railways' passenger page; they were made non-material (DECISIONS.md).
- **V3 — the query's words left in the search box were taken as results.** **Fix:** `llm_loop.search_state`. Found on the way: `test_calm_planner` showed a results page whose result is a paragraph, not a link, was refused; text results now count on a page that moved on and names the search. **Proof:** `test_search_results.py`, 7 new tests.
- **T5 — fixed.** The AI planner's options are "opt:"/"card:", which the ticket did not record. **Proof:** `frontend/test_card_answers.py::test_a_class_chosen_from_the_ai_planners_options_fills_the_seat` (failed before the fix).
- **R16 — fixed, not yet re-run live past the sign-in.** `helpme.wait_for_sign_in` after a press on Log in/Re-login; no repeated "press Re-login" setback straight after one. **Proof:** `test_sign_in_wait.py` (a form drawn 1.5 s after the press: not there at once, found by the wait).
- **L2 — the checker recorded a robots.txt refusal as an empty answer** (sbp.org.pk). Now a stop.

- **R17 — the date the goal named was asked for again (live Railways, 25 Nov, final sprint).** The model "typed" in the Departure Date box with no value ("since I can't tell today's date"); SIMBA showed an empty box and a disabled "Yes, do that". Only a press on a date box got the goal's date. **Fix:** an empty "type" on a date box is treated as a press: the goal's own date (`goal_date`, from `details.find_day`), else the person's. **Proof:** `test_date_from_goal.py` (2 of 4 failed before).
- **U1 — a website that says it is down ended "I couldn't do this".** gutenberg.org showed a maintenance notice (an independent fetch got HTTP 503, Retry-After 6 h); SIMBA stopped with no answer, rightly, but not with the reason. **Fix:** `SITE_DOWN` (whole phrases, a page with at most 30 usable elements) ends the run with `voice.SITE_DOWN` and no model calls. **Proof:** `test_site_down.py`.
- **R16 — not reproduced.** Two live runs on 25 Nov afternoon, read from the backend log: one Re-login press each, then the sign-in handed over 4-8 s later. The "Pressing Re-login" ×3 in the checker's record is the same line read in three places (So far, the screen-reader copy, the current line); "Date | Train | Seat | Price" is doubled the same way. The 25 Nov morning report of three presses was most likely this; the wait (`wait_for_sign_in`) is kept as a guard.
- **T5 — verified live** (25 Nov 13:12): the ticket's Seat read "Economy (Seat) Rs.4900.0" before the sign-in.
- **L3 — the checker never reached a named answer when the question was drawn as cards.** It clicked the first (hidden) card copy and looped; now named answers first, cards via the first visible copy.
- **H2 — reworked.** The measuring tool and test now read the current home (the side bar's "teach-a-task"; no remembered goals). **Still failing, on purpose: the smallest home-screen text is 15 px**, against the test's ≥ 20 px promise (2026-10 design); flagged, not changed (a redesign question). Also measured: the covered site view gave 15/20 Playwright captures at 100% (twice), while the live app sent 367 page pictures with 1 timeout the same day.

- **W5 — the SIMBA window minimised itself during unattended runs (25 Nov, 14:13 and 14:21).** SIMBA waited, correctly ("window minimised: waiting before acting"), and four live runs timed out. Not fixed in SIMBA (cause not found); for unattended runs `.scratch/final/keep_shown.ps1` restores the window of the host on port 9222 by its PID.
- **R18 — an empty search was asked of the person (live Readings, 14:18).** The model chose the search box with no words. **Fix:** `llm_loop.goal_search` fills it with what the goal is about. **Proof:** `test_date_from_goal.py` (2 tests). **Live after:** searched "Gitanjali Song Offerings" by itself (14:27).
- **R19 — a live order ran out of steps one press from its final screen (14:29), and said "I couldn't work out how".** The site spells it "Gitnajali", so the first search found nothing, and a copy left in the cart by earlier test runs made two. **Fix:** `MAX_STEPS` 12 → 20, and running out says so (`voice.OUT_OF_STEPS`). Focused tests 97 passed.
- **R20 — the cart's "-" lowered a quantity with no final screen (14:28).** A button whose only words are "+" or "-" next to a number box was not read as a change. **Fix:** `safety.steps_a_quantity`. **Proof:** `test_safety.py::test_a_plus_or_minus_beside_a_quantity_box_is_a_change`.
- **Live after (14:36):** with two copies in the cart, SIMBA stopped before checkout: "The page has 2 where you asked for 1." Correct; the extra copy is from test runs, and the cart is the account owner's to clear.

- **P1 — a fresh install with no AI said "I don't know how to do that on dgip.gov.pk yet"** (packaged app, no key, welcome skipped, 25 Nov). The reason was that no AI helper was set up. **Fix:** with `ai.configured` false the reply says so and offers "Set up my AI helper" (the welcome's AI question) beside "Show me once" (`App.tsx`, `copy.ts`; Aly's area, for review). **Proof:** `frontend/test_sites.py::test_not_yet_with_no_ai_set_up_says_so_and_offers_the_setup`.

### S3 (regression, found the same day) — the book's own page refused as not the search's results
- **Steps:** the packaged app, "Find the price of the book The Alchemist on Readings"; the person chose the book from "Which one?".
- **Actual:** on the book's page the answer was refused ("the page does not show the search it answers from"): only a model's click cleared the search, not a card chosen, and Readings names the book in the page title, not a heading. The model searched again and the run stopped (181 s).
- **Fix:** a card chosen clears the search; the page title counts. **Proof:** `test_search_results.py::test_a_result_opened_from_which_one_is_not_held_to_the_search`.

### Past the Railways sign-in (25 Nov, evening, Raham signed in)
- **Live:** the booking reached the site's sign-in (156 s); Raham signed in; SIMBA noticed it by itself (549 s later) and carried on. The site had gone back to its home page with the search gone, so SIMBA searched again.
- **R21 — the stations were asked again.** "Which Lahore station?" and "Which Karachi station?" came back, from the same lists the person had answered minutes before. **Fix:** `OpenGoalPlanner._lists_chosen`: a site list the person answered, met again with the same options, is answered with their choice. **Proof:** `test_sign_in_redo.py::test_a_list_the_person_answered_is_not_asked_again_after_the_site_starts_over` (asked twice before the fix).
- **R22 — the booking stopped after the date with "I couldn't work out how to do this on this website".** The model asked "which departure time?" with nothing to choose between; such asks are sent back twice and the third stops the run, but the two were counted over the whole run, and one had been spent before the sign-in. **Fix:** a move that does something ends a run of refused asks (`_ask_retries` reset). **Proof:** `test_sign_in_redo.py::test_refused_asks_are_counted_in_a_row_not_over_the_whole_run` (failed before), and three in a row still stop.
- **Live after the two fixes (18:39-18:42, signed in again):** each station asked once, date from the goal, Search, the 16DN train, Economy (Seat) Rs.4900.0, Confirm, to the site's passenger page (`/booking`, 360 s).
- **R23 — open, a design question: the booking stops at the passenger page.** The model pressed "Next" (towards payment); that is a change, so the page is checked against the request, and the passenger page shows train, stations and date but not the class. A material requirement the page does not show stops the run (V2, by design): "The page does not show the class economy". Flagged in DECISIONS.md; not changed without Raham's answer.
- **PR2 — the account holder's name, as the site shows it, reached the model (fixed).** Page text was redacted only of what was typed in the run; the kept details were taken out of the goal only. 11 of the run's 16 prompts (OpenRouter) held the name in the site's spelling. **Fix:** `privacy.redact_page` (kept values, and any run of two or more words of the kept name, by value only, never by pattern) on every page, feedback and history line (`LLMPlanner._decide`). **Proof:** `test_privacy.py`, 3 new tests (failed before); on the run's own 16 prompts, all 11 are redacted. The prompts already sent and `logs/llm-*.jsonl` (ignored by git) still hold it.
- **R23 — decided and fixed (Raham, 25 Nov evening: "Show it, I decide").** Before payment, a material requirement the page is silent on goes to the final screen as "Not shown on the website's page" with what the person chose ("Class: Economy (Seat) Rs.4900.0 (you chose this earlier; this page does not show it)"), and the person decides. A press that pays (`PAY_WORDS`) still stops when the page does not show it; a page that shows another value, or several, still stops. **Proof:** `test_rail_booking.py`, 2 new tests on the replica with the live site's shape (`RAILWAYS_TRAP_NO_CLASS`); the first failed before the fix (no final screen at all, as live). 51 + 101 focused tests passed.
- **K1 — a refused AI key was said as "taking too long" (live, 18:59).** OpenRouter answered every call with HTTP 403, "Key limit exceeded (total limit)": the key's own spending limit ($1.00, does not reset) was used up. **Fix:** `KEY_REFUSED` (401/402/403, limit, credit, invalid key) ends with `voice.AI_REFUSED`, which sends the person to the AI helper's settings. **Proof:** `test_ai_refused.py` (3; written with the fix, not run before it). The key's limit is the account owner's to raise.
- **Live with R23's rule (19:06-19:09):** to SIMBA's final screen for "Next" on the passenger page in 158 s, the class marked "Class: Economy (Seat) (you chose this earlier; this page does not show it)". Raham pressed Do it.
- **R24 — a covered press was said as pressed (fixed).** While the final screen was read, the site's session ended and it put "Your session has expired. Please log in again!" over the whole page (z-index 2022). SIMBA rightly did not click through it, then said "I pressed 'Next' once, but I can't confirm it went through": nothing was pressed and nothing was sent. **Fix:** a change whose click was refused as covered (`NOT_LANDED`) ends with `voice.not_pressed`, quoting the covering message's own sentences (`cover_text`, never its other lines, so not the name it greets the person with) and, for a session or sign-in, "sign in again, then start the task again". **Proof:** `test_covered_press.py` (failed before: "I pressed 'Place order' once"); 48 focused tests passed.
- **R25 — open: Pakistan Railways ends a signed-in session after about 30 minutes** (18:38 → 19:09; 17:58 → about 18:35), and an expired session is a dialog, not the sign-in page, so it is not handed to the person as a sign-in. Recommendation (not built): treat a covering "session has expired / log in again" dialog as the help-me sign-in. Today: sign in, and run the booking straight after.


### One reading of the goal and comparisons (26 Nov, live, Sonnet 5.5)
- **C1 — "Don't order anything" read as an order (fixed).** "Find The Alchemist ... which paperback is cheapest. Don't order anything." matched `order` in all three keyword classifiers; the run took the purchase path and stopped at "Which one?". **Fix:** `task_spec.py` (one model reading, negation kept). **Proof:** `test_task_spec.py::test_the_keywords_alone_misread_it_which_is_why_the_spec_decides`; live `readings-compare` PASS.
- **C2 — the comparison table opened with another book (fixed).** The card harvest matched the whole goal, and "paperback" matched "Unite Me (Paperback Deluxe ...)". **Fix:** matched on the spec's `item`; the chosen option first.
- **C3 — the comparing sentence was dropped (fixed).** "compared with The Alchemist at Rs.2065" named an amount that was not the answer's, which `answer_sentence` refuses; on PakWheels a right sentence of 250 characters was over the limit. **Fix:** amounts kept as evidence may be named; 140 more characters on a comparison. **Proof:** 2 tests in `test_task_spec.py` (the first failed before).
- **C4 — a kept value with its name refused (fixed).** PakWheels: "Price: PKR 8.75" was refused though "PKR 8.75" was kept, and the price-near-the-goal check refused a comparison's answer; the run wandered into one listing. **Fix:** `_from_evidence`; the check skipped on a comparison.
- **C5 — a bug found by the new test, before any run: a booking that forbade paying would have stopped at "Confirm booking"** (`forbids_press` caught any press when "pay" was forbidden). Fixed before commit.
- **O7 — OLX stalled: the model "typed" nothing into a price box (fixed).** On a reading task that became a step waiting for the person. **Fix:** refused with feedback. OLX still varies (one PASS, one stop, one timeout of three); not chased further.
- **O8 — OLX: a battery chosen as the cheapest laptop**, while the sentence said it was only a battery. **Fix:** the prompt: an accessory or part is not an option; the value is the option the sentence chooses. Not re-run.
- **P3 — open: PakWheels prices not always in the page text.** One run read price, year and place for 5 cars; the next said the list showed no prices and named the first listing.
- **D1 — open: Daraz's results are not read.** The site was not blocked; the product grid's prices were not in the page text and its tiles are not cards. Three answers refused as not on the page; stopped at 202 s.
- **E2 — the live checker's `railways-search-ai` needs `SIMBA_ENGINE=one`** (its note says so); run without it, it timed out at the written plan's read-back. Not a defect of the app.

### 2026-11-27 (fixed the same night, uncommitted)
- **D1 — fixed: Daraz's results.** Read by code once scrolled, compared by arithmetic; live right.
- **P3 — fixed: PakWheels prices lost their unit** ("PKR 24" for "PKR 24 lacs"); live right.
- **O8 — fixed: a battery chosen as the cheapest laptop.** Accessories and other kinds of thing
  are not the thing asked for (`compare.relevant`); OLX live right.
- **W6 — fixed: tables with cells spanning rows** slid every second row one column left (the
  passport fee screen of 26 Nov); NADRA's two-row headings and Wikipedia's fact box too.
- **W7 — fixed: an answer retyped loosely was refused and asked again** (20 of 63 refusals).
- **W8 — fixed: a comparing sentence with an amount like "65,000" was always dropped.**
- **W9 — fixed: robots.txt answered 403 was read as "no"** (NADRA); RFC 9309 says no rules.
- **W10 — fixed: a page read with no time limit**; the spinner turned for good.
- **W11 — fixed (made and found the same night): facts among sentences broke their joining**
  (`about_the_goal`, IndexError); the run died silently. Failed runs are now logged whole.
- **W12 — fixed: a search box that refuses typing** (Wikipedia, PriceOye): the form's own address.
- **Open — mega.pk once failed to open** (`ERR_QUIC_PROTOCOL_ERROR`); the overlay was not told
  the run had failed. A page that does not open should be said plainly.

## 27 Nov (evening): the website box, and a run that lost its connection

- **W13 — fixed (code; not yet re-run live): a misspelt website was said to forbid programs.**
  Steps: task "Compare Samsung phones under Rs 50,000 … cheapest", website box `price.oye.pk`.
  Expected: "I can't find a website called price.oye.pk. Did you mean priceoye.pk?" Actual: "price.oye.pk asks programs like me not to use that page": `robots.py` read a name that does not exist
  (and a site that does not answer, and an offline computer) as "robots.txt says no". Fix:
  `site_check.py` settles the website before anything opens; `robots.verdict` tells "not
  allowed" from "not answering", and `site_check.trouble` says which of no such site, down or
  offline.
- **W14 — fixed (code; not yet re-run live): a dropped connection left "working" on screen for
  good.** Live PriceOye 16:53: the overlay's WebSocket dropped partway (backend: `ClientDisconnected`
  while sending `state.changed`; the watchdog saw no freeze over 15s), the run ended with it, and the
  screen stayed on "Searching for Samsung phones…" with "I can't reach SIMBA's helper. Trying
  again." Fix: the overlay ends a task whose connection drops ("I lost my connection partway, so
  I stopped", nothing booked or paid, **Start it again**), and logs the close code. **Open: why it
  dropped** is not known; the close code is now logged in the overlay's console for next time.
- **W15 — fixed (code): a search typed with its price limit** ("Samsung phones under 50000") on a
  shop's search, and typed into a box that refused it twice (21s) before its form's address was
  tried. Now the thing is searched ("Samsung phones"), the limit is applied to the results, and
  the form's address is used first on a look-up.
- **P1 — fixed (code, tests): a payment company's result was never seen.** Read 28 Nov on
  Stripe's public test checkout (checkout.stripe.dev): the amount, the card boxes, the Pay
  button and every result are in a frame from js.stripe.com; the page around it states no
  amount. `amounts_on_page`, `done_words`, `blocked` and `site_sentence` read only the main
  document, so such a form went to "the page is yours" (no amount for the pay screen), and had it
  been paid, "paid", "declined" and the bank's 3-D Secure check would all have gone unseen.
  Fix: `pay_page.py` reads every frame; the amount from the card form's own frame.
- **P2 — fixed (code, tests): a form that wants more after Pay** (Stripe's "Your email is
  incomplete.") would have been "not confirmed". Now it goes back to the person in the help-me
  step and "Pay now" is asked again before a second press.
- **P3 — fixed (code, tests): card boxes on any website were shown to be filled in.** Now only
  the shop's own website or a known payment company's, over https (`pay_page.card_page_problem`).
- **W16 — fixed (27 Nov's own defect, found by `test_handover`): a check page that stays was
  handed to the person three times**, once by the first page's wall check (`past_the_wall`,
  27 Nov) and twice by the loop. The wall's handover now counts toward the loop's limit.
- **W17 — fixed: a payment test would have written to the person's real My bookings.**
  `conftest.py` now points `SIMBA_BOOKINGS` at `.scratch/` for every test.
- **W18 — fixed (27 Nov's own defect, found by `test_any_site`): a `javascript:` address in the
  website box was answered "I can't find a website called …"** instead of being ignored as
  before. An address of another kind (`javascript:`, `data:`, `file:`) is ignored again;
  `localhost:5000` still counts as a website. Also from 27 Nov: `test_any_site` did not expect the
  new optional `suggestion` field and stubbed `robots.allowed` where the app now asks
  `robots.verdict` (and asked the real name service): updated.
- **R26 — fixed (code, tests): "pay by credit card" reached a final screen with Cash On Delivery.**
  Live Readings, 28 Nov 03:37, Raham. The model pressed the ticked "Cash On Delivery" radio itself,
  pressed "Change" twice (SIMBA's reading of the page did not change: the panel with "Credit or
  Debit Card" never reached it, **open**), asked whether to keep looking (refused, as below), then
  pressed Place Order with cash. Nothing held the goal's way to pay. Fix: the way to pay is a
  requirement (`contract.payment_way`; another way chosen on the page stops the final screen); a
  press on another way than the goal's is replaced by the goal's way wherever the page shows it
  (a radio, a row, a tile, a link), else the page's "Change" once, else the person chooses among
  the ways shown or stops (`llm_loop._the_goals_way`). Raham declined the final screen.
- **R27 — fixed (code, tests): the person's choice of format was made for them.** The model asked
  "Paperback at Rs.1046 and Hardback at Rs.184; which format?". The two were buttons, not radios
  or a list, so the question was refused as "nothing to choose between", and the model added the
  paperback itself. Fix: buttons a question names are the person's buttons
  (`llm_loop._named_choices`); the refusal's words no longer send the model away from a page that
  has the choice.
- **R28 — fixed (code, tests): a book searched with its author found nothing** ("The Alchemist Paulo
  Coelho"), and the run wandered through Advanced Search, Fiction and the home page for 2½ minutes.
  Fix: the author after "by" is left out of a search (`compare.without_author`).
- **R29 — fixed (code): the final screen said "Item: Place Order".** The item was taken as "About
  Paulo Coelho" (two goal words) over "The Alchemist (Translation)" (one); with no item line, the
  overlay's order card filled Item from "What I'll press". Fix: the item by the words of its title,
  not the author's or the way to pay (`llm_loop.item_words`, `best_name`); the card's Item never
  takes "What I'll press" (`journey.ts`).
- **R30 — fixed (perception, tests): nameless radios.** Readings' "Select a payment method" panel
  (read from its own code, 28 Nov) is five clickable rows, each an icon, the name in a `<span>` and
  a read-only radio with no label; "Credit or Debit Card" has an arrow instead. SIMBA read four
  radios with no name and one button, so cash could not be told from JazzCash. Now a radio or tick
  box with no name takes the words of its row (`serializer._row_words`, 60 characters at most,
  5 levels up).
- **R31 — fixed (code, tests): what a site flashes was never read.** Readings' "Change" opens the
  panel only when the checkout has an email, a shipping and a billing address; otherwise it shows
  "Please first add an address" (or the email, or the shipping address) in a corner for a few
  seconds. SIMBA read the page after it had gone, saw nothing new and pressed "Change" again. Now
  what the page flashes is kept (`loop.watch_messages`, `flashed_messages`), toasts count as the
  site's messages, and after a move that changed nothing the model is told the site's words.
  **This is why the live run never saw the card option**: its checkout had no address and an
  empty email box.
- **R32 — fixed (code, tests): a cart with a book left from an earlier run could only be checked
  out whole.** Live Readings, second run (04:44): the warning "Your cart already has 2 items"
  offered only "Carry on with all of them" or Stop; Raham carried on and the checkout held two
  books. Now it offers "Keep only <the book chosen>": the model is told to remove the rest (each
  removal behind its own final screen, a change to the cart), and checking out waits until the
  cart holds only that one; a model that cannot do it gives the question back to the person, never
  a go-ahead (a refusal returning nothing was first taken as "go on": caught by the test).
- **R33 — fixed (code, tests): question buttons mixed kinds.** "Which edition … the payment list only
  shows 'Cash On Delivery'" became three buttons, the cash radio among the books. Now one kind only:
  a way to pay only when the question is about paying, and one role.
- Seen in the same run, **working**: the book searched by its title found both editions; the format
  question came back as buttons on its second try; the item named "The Alchemist". SIMBA's window
  was not signed in to Readings (guest checkout: empty Email box, Login button).
- **R34 — fixed (code, tests): the final check stopped where it could have put things right.** Live
  Readings, run 4 (05:16): the checkout opened in Readings' pop-up with Cash On Delivery ticked
  and two books (one left from run 3; the cart warning does not read the pop-up's cart). The model
  went straight for Place Order, so the way-to-pay code (which acts on a press of a way to pay)
  never ran; the final check rightly refused ("cash on delivery chosen, not card"; "2 where you
  asked for 1") and the run stopped. Now a difference the planner can put right goes back to it
  once (`put_right`): the goal's way to pay is chosen (any shape, else Change, else asked); a cart
  with more than asked is put to the person with "Keep only <the one chosen>" or Stop. Anything
  else, or a second time, stops as before.
- **R35 — open: typing was blocked in the help-me step on Readings' card form** (run 3, Raham's
  screenshot: the page greyed, no box took a click). Read-only checks afterwards, in SIMBA's own
  window: XPay's frame is the top element at 1280x800 and at the help-me sizes (952x592,
  1190x740), so the page's size is not the cause; Readings' checkout is a Bootstrap modal over a
  50% black backdrop. Not reproduced; needs a look while the step is on screen.
- **Noted:** Readings' "Add new card" places a temporary Rs. 10 charge on the card for
  verification (its own words). Pressing its "Save card" / "Proceed" is a real charge: never SIMBA's.
- **T1 — stale tests, found 28 Nov:** `test_rail_booking.py` (3 tests) books "on Friday 27 November";
  from 28 Nov that day reads as 27 November 2027 and the replica's 2026 page is rightly refused
  ("not 27 November 2027"). Time-dependent tests, not a defect in SIMBA: to be pinned to a date
  when Railways is worked on.
- **R36 — fixed (code, test): "which of the cart's books to keep" pressed the book's link.** Live
  Readings, run 6 (05:40): the answer opened that book's page, the model went back to the cart and
  asked again. A question naming the page's buttons that is about the cart now means "keep only
  that one": the rest are removed, each behind its final screen.
- **W19 — fixed: backspace characters where `` was meant**, written by shell edits on earlier days
  and found by a scan on 28 Nov: `llm_loop.KEY_REFUSED` (a refused AI key's "Error code: 401" never
  matched), `HelpMe.tsx` (the amount beside the card boxes never shown), `journey.ts` (a yes/no
  answer test). One more of today's own (`CART_QUESTION`) caught by its test. All files scanned clean.
- **R37 — fixed (code): the way to pay was put right on the cart page.** Live Readings, run 7
  (05:47): the extra book was deleted and the final check's put-right fired for both (payment,
  quantity), but the card was then looked for on the cart page, which offers no ways to pay, and the
  person was asked "I can't find a way to pay by card here" with only Stop. Now it waits until a page
  shows ways to pay or their Change. **Pattern behind runs 4-7:** every live run adds a copy to the
  same Readings guest cart and nothing empties it, so each started messier than the last.
- **R25 — fixed (code, test): a session the site ended before the agreed press ended the run.** Now the
  sign-in is handed to the person and the run goes on; the press is asked again on a fresh final screen
  (`test_session_ended.py`; `test_covered_press.py` updated to it).
- **R38 — fixed (code, tests): the planner never saw the page.** A masked, numbered picture goes with
  every call (`test_picture.py`). Addresses R30, R31 and R35's cause in general, not per site.
- **R39 — fixed (code, tests): the model's questions were refused unless code could match their words**
  to radios or buttons. Options are now named by id.
- **T2 — pre-existing, open:** `test_named_choice.py::test_an_edition_question_offers_the_editions_not_the_author`
  fails on the 28 Nov checkpoint too (written for run 8, never made to pass). The options protocol is
  the fix in the live path; the word-matching it tests is the fallback.

- **R35 — fixed (host), found by measuring the live page: typing blocked in the help-me card step.** The
  help-me frame zoomed the site view to 1.25 in a 796x495 frame, so Readings laid itself out for 637x396,
  where its modal backdrop sits over the card form (`elementFromPoint` at the card box: `modal-backdrop`).
  The host now keeps the page's 1280x800 layout, scaled to fit (`main.ts showHelp`); live run 08:51: zoom
  0.62, Raham typed into the card form. Also: the site view raised and focused every time; the picture of
  the page closed when a handover starts.
- **R40 — fixed (code, tests from the live replies and the site's own code):** live Railways on Haiku,
  30 Nov: train and Economy chosen, then the class Confirm did nothing. The site's booking check said
  "认证失败" (authentication failed): its sign-in had lapsed while the page still looked signed in, so no
  sign-in form came, and SIMBA ended with "did not take the class". A second run handed over the site's
  Re-login, which went to its home page, and the stations had to be chosen again (out of moves).
  **Now (Raham's direction): a booking signs in first.** After the read-back SIMBA asks the site itself
  (its "Sale-Token" and its own "who am I"); not signed in, it opens `/login?redirect=/buy`, the sign-in is
  handed to the person, and the site's redirect brings them back to the ticket page before anything is
  chosen. A sign-in that lapses by the Confirm opens the same way. A look-up never asks. **Not yet run live.**
- **R41 — fixed (code, tests):** live Railways, 30 Nov, 8 December asked: the model pressed "29" in the
  calendar of bare day numbers and the train was for 29 December. The goal's day is now set through the
  site's own date picker (its own format and its own rule for which days are sold) before every model move
  on the ticket and timetable pages; a day not sold is said. Never on the order lists' date filters.
- **R42 — fixed (code, tests):** same run, seat page: each coach's seat picture comes from the site's
  server when opened, and the picker gave each about a second, so nine coaches went by unseen; "Submit
  orders" was then pressed with no seat and the run ended "isn't confirmed". The picker now waits while a
  coach is loading and looks at it 2.5 s once drawn; with no seat chosen the run stops plainly
  ("I couldn't choose a seat… Nothing was booked") and never presses Submit. **Not yet run live.**
- **R43 — fixed (code, tests):** third live run, 29 December (date right, set by code): the seat page's
  own "loading" stayed set for the whole 45 s and no seat was read, so the run stopped at the seat. Now a
  seat is also found as a person sees it (a drawn seat the website made pressable, the red one its
  recommended), "loading" is believed for 6 s a coach at most, and if no seat can be chosen by code the
  seat picture is handed to the person ("Tap a free seat"), with the website's "Choose the passenger"
  pressed by code after. What the page held is logged when code cannot choose. **Not yet run live.**

- **B2b — fixed (copy and data), 30 Nov, found by Raham reading the home screen as a stranger:**
  the heading "Works on any website. These are tested." stood over 31 listed websites of which 7
  carried the Tested badge, so it claimed more than the project can show. Now "Works on any
  website. The ones marked Tested we have tried.", with the count line and the per-site badge
  unchanged. The badge flags were stale too: Passports, Forman Christian College, Wikipedia and
  the course-registration practice copy have each run live since 18 November and now carry it
  (11 of 31). gov.uk/bank-holidays deliberately does not: it was screened only, never run as a
  task. `frontend/test_sites.py` updated to the new sentence; `test_catalogue.py` 41 passed.
  DECISIONS.md, 2026-11-30.

- **R44 — fixed (code, tests), 2 Dec, Raham's direction before the evaluation: a Readings order signs
  in first.** Every live Readings order so far ran as a guest: the checkout had no email or address,
  so "Change" refused to show the ways to pay (R31), and each run left books in the guest cart (R37).
  The loop already hands any visible password form to the person, but Readings' Login is a Bootstrap
  pop-up (`#loginForm`) that is in the page from the start, hidden, so no password box ever showed.
  Now, once a run, on an order (not a look-up) on readings.com.pk, if the header shows its Login,
  SIMBA presses it (opening the form only, nothing typed) and hands the sign-in to the person:
  "First, please sign in to Readings here…". Already signed in, nothing is asked.
  `helpme.on_readings`, `readings_signed_out`, `open_readings_sign_in`; `loop.py`, before the
  sign-in check. **Proof:** `test_readings_sign_in.py` (3) on a copy of the live markup read on
  2 Dec. The signed-in header was not seen: a header with no visible Login is taken as signed in.
  **Not yet run live.** DECISIONS.md, 2026-12-02.
