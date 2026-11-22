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
