# Status

Per module: what is done, what is in progress, what is open, and what is
actually blocked and on whom. **Update at the end of every task.**

Owners are from `CLAUDE.md`. **"Blocked" means work cannot proceed until a
named person or external thing acts.** Something nobody has done yet is
*open*, not blocked. Until 2026-09-17 this file mixed the two, and several
items sat under "blocked on quota" for eight days after the quota had reset.

**2026-12-02, a Readings order signs in first** (`main`): before the evaluation's "Order The Alchemist" run, Raham asked for sign-in before the order. Readings' Login is a hidden pop-up, so the loop's sign-in check never saw it and every live order ran as a guest (no email or address at checkout: R31; a growing guest cart: R37). Now, once a run on a Readings order, SIMBA opens the Login pop-up and hands the sign-in to the person; signed in already, nothing is asked. **Tests:** `test_readings_sign_in.py` 3 new; sign-in, session, covered press, order outcome, payment method and privacy files 30 passed; the full orchestrator suite was started and stopped unfinished (Raham: too long), so **it was not run**. Installer rebuilt with it: `SIMBA-Setup-0.0.1.exe`, 201.4 MB, 582.5 s, smoke 3.39 s; not installed by me. **Not yet run live**; the signed-in header was not seen. BUGS.md R44, DECISIONS.md 2026-12-02.

**2026-12-01 (later still), the similarity result recorded** (`main`): Turnitin returned **5% overall similarity** (submission `trn:oid:::3618:160500710`, 120 pages as the service counts them) -- internet sources 3%, publications 0%, submitted student works 5%, bibliography filtered; 139 matches with neither citation nor quotation marks, 6 close paraphrases, 0 unmarked quotations. Appendix F, which was a placeholder, now carries Turnitin's own overview page pasted in as Figure F.1 (`fig/turnitin_overview.png`, drawn 6.26 in wide at 212 dpi) with two paragraphs on how to read it, and the revision history for 2.0 says so. The whole appendix sits on page 113. **113 pages, unchanged**; 32 figures where there were 31. The full Turnitin report accompanies the submission as a separate document and is not pasted in. **Open, for Raham:** Turnitin says the checked file is **120 pages** against this build's 113, so the copy it checked may be an earlier export -- confirm which before the 5% is quoted, and re-check if the text has moved since. DECISIONS.md, 2026-12-01.

**2026-12-01 (later), the advisor's formatting corrections to the report** (`main`, **not committed**): Ms. Samia Asloob Qureshi returned the report as *Revision Required* for four minor formatting issues, all now fixed. **Margins:** the template ships an A4 title page with a 720-twip binding gutter in front of a Letter body at 0.8 inch, so the text block moved and the paper changed size when the first section ended; every section is now A4, 1-inch margins, no gutter (Word confirms all four at 595 x 842 pt, 72 pt margins), and `engine.figure` clamps a figure to the text column so none overflows the narrower page. **Secondary advisor:** the line is back, as "None (single-advisor project)", since there is no second advisor but the department's title page carries the line. **Student names:** the two columns were 2000 and 3200 with both sides left-aligned, putting the ink half an inch left of centre; now 1800 and 2400, numbers right, names left, table centred — and the first attempt at 1500/2600 wrapped the "Student Reg#" header, caught by Word's row positions (34 pt against 18 pt). All four rows are 18.1 pt apart now. **Date:** "December 2026" under the college, with two template spacer paragraphs removed so it stays on page 1. Raham gave the session the same day, so the page carries "Session 2022–2026" above the date and "None" stands as the secondary advisor; all four of the advisor's points are answered. 113 pages, unchanged. DECISIONS.md, 2026-12-01.

**2026-12-01, the FYP report rebuilt for the system as it is** (`main`, **not committed**): the report of 19 November described the project as it stood that morning and had drifted eleven days behind it — the abstract's results, the home screen's counts ("28 websites listed · 7 tested" against 31 and 11), Railways still "partly passed" with W1 open, the installer built but not installed, and nine screens from before the ledger redesign. Rebuilt rather than re-created: the structure, the literature review, the use cases and all ten UML diagrams were sound and were kept. **Added:** a Division of Work page (orchestrator and estimator Raham, perception Nahail, the rest Aly — *this disagrees with `CLAUDE.md`'s module table, which gives the estimator to Nahail; the two must be made to agree, Nahail's and Aly's call*); the secondary advisor dropped from the cover and the signature table; a problem statement with the four measured barriers behind it, a table of what changes for the person task by task, and five stated criteria for what would count as solving it; four use cases (answers read from the page, price comparisons, settling a website, paying on a payment company's page), so the use case diagram now carries 24; **six new diagrams** (context and level-1 data flow, packages coloured by owner, communication, the language model planner on an unfamiliar site, teaching and replaying) and a written "how to read it / what it shows / what to notice" under **every** figure in Chapter 3; three planned test cases promoted to executed (TC-31 nine live websites, TC-32 Railways to the payment company, TC-33 the payment frame) with the planned set renumbered TC-34 to TC-41; Chapter 4's gate, installer and defect figures brought to 30 November; Chapter 5 rewritten, including what is *not* claimed. **Numbers:** 20,851 → 28,589 words, 23 → 31 figures. **Source moved** from `.scratch/report/` to `docs/report/src/` with a README, so it is committed and anyone can rebuild it. **Found while retaking the screens:** `tools/screenshots.py` has been capturing the welcome screen for all 22 of its screens since the welcome landed (its build does not set `VITE_SIMBA_WELCOME=0` and each capture gets a fresh profile-free context); fixed, and five screens the report needs were added. **Aly:** any before/after comparison made with that harness since then compared two pictures of the welcome. **Open:** the two human studies (TC-35, TC-36) are still unrun and the report says so; the plagiarism report (Appendix F) is still a placeholder; the second advisor's signature column is left unlabelled, to be restored in `build.py` if the department requires it.

**2026-11-30 (evening), the Tested badge made honest, and the installer rebuilt and installed** (`main`, **not committed**): the home screen's heading said "Works on any website. These are tested." over 31 listed websites of which 7 carried the badge, which claims more than the project can show. Now "Works on any website. The ones marked Tested we have tried." (`copy.ts`, the count line and the per-site badge unchanged). The flags were stale too: Passports, Forman Christian College, Wikipedia and the course-registration practice copy have each run live since 18 November and now carry it, **11 of 31**. gov.uk/bank-holidays deliberately does not (screened on 12 November, never run as a task), and Rozee stays listed and unflagged because it turns programs away. **Tests:** catalogue 41, the home screen's heading 1, overflow guard 4 (the line is 20 characters longer, so its fit is the thing that could break); the 2,201-test gate was not re-run. **Installer:** built twice — the first build packaged the overlay before the edit — 200.1 MB, 540.6 s, smoke 3.38 s, carrying the new wording and 11 flags. **Installed on this machine** (`--keep`, so it is still there): install 360.5 s, cold start 17.6 s then 7.0 and 6.4 s, greeting in 0.08 s, a second launch ended in 0.36 s, the backend gone 0.16 s after its host was killed, nothing left running. **Open:** the installed profile already existed, so the welcome did not show and a from-zero first run is still untested; the installed profile holds no model key, so only the greeting path was exercised there; the new wording and count were checked in the build, not on the installed app's screen. EVALUATION.md, DECISIONS.md, BUGS.md (B2b), 2026-11-30.

**2026-11-30, Railways bookings sign in first** (`main`, committed as `8a63625` and pushed): Raham's live runs on Haiku met a sign-in that had lapsed unseen (the site's "authentication failed" at the class Confirm), then re-chose the stations after the site's Re-login and ran out of moves. Built (BUGS.md R40, DECISIONS.md): a booking asks the site whether the person is signed in, before anything is chosen; if not, its sign-in opens with the way back to the ticket page. **Tests:** class dialog 10 passed (3 new: sign-in first, none when signed in, a lapse at Confirm); pay flow 2 passed. Second live run: the sign-in first worked (handed over, 18 s); then the date (29 December for 8 December, R41) and the seat (R42) failed. Both fixed: the date through the site's own picker, the seat picker waits for each coach's picture, no Submit without a seat. Third run (29 December, Haiku): date right by code; the seat stopped it (R43), fixed: seats read as a person sees them, the seat picture handed over if code cannot, never a stop at the seat. Fourth run (29 December): the website itself drew no seat picture for that train (Raham checked); the seat hand-over crashed on a help-me kind the contract does not carry, fixed (sent as "other"), plus one reload and the site's own errors logged. **Fifth run, live on Sonnet, 10 December: end to end** (10:28-10:30): sign-in first, date 10-12-2026 by code, Economy, the recommended seat by code, Submit orders and Pay behind final screens, JazzCash card, handed to the person at JazzCash's card page. The order left unpaid to expire. **Tests:** date and seats 10 passed (new file), class dialog 10, pay flow 2. **Not run live yet.** Open: a booking that cannot go ahead (sold out) ends like a look-up.

**2026-11-29 (late), the final build** (`main`, merged locally, **not pushed**): the ledger redesign checked in the browser (15 modules, 351 passed) and merged with everything since 20 Nov (25 commits); a calm three.js scene behind the logo while opening and to the right of the welcome's question, never on a task screen, off under reduced motion (`Scene3D.tsx`, three 0.170.0, Raham's yes); the primary button lifts on hover. **Fixed:** a search opened by its address said as "Searching for X"; a question's author not offered as an option and "X (Translation)" offered (T2); `test_rail_booking` on a Friday ahead with the copy opened on that day (T1); two stale feedback-wording tests and one stand-in page; **L1**, found live in the packaged app on Haiku: a lone match's price its card does not show is read on its own page (Readings gave "You Save: Rs.549" for the translation's Rs.1384; after the fix, live in the rebuilt packaged app: Rs.1384, right). **Measured:** backend + tools 2,201 passed, 0 failed, 10 skipped (gate on 3ff28c0); screen tests 117/118, the one failure `test_calm`'s timing, which fails worse without these changes (207 against 172 ms; frames on time). Installer 200.1 MB, unsigned; packaged app connects in 13-16 s, token and origin checks hold. Planner now Haiku 5.5 (`.env`). **Not done:** Railways live (Raham runs it); nothing pushed; the setup program not run on a clean machine. DECISIONS.md, BUGS.md, EVALUATION.md, 2026-11-29 (late).

**2026-11-28 (night), the interface redesign, "the ledger"** (`feat/interface-ledger-redesign`, staged, **not committed**): presentation only across 21 files, +445/-168 — no handler, prop, state or contract touched, and every `data-testid`, `aria-*` and `role` in the diff verified unchanged. Depth is a hairline, not a shadow (`--shadow-card` is now a 1px ring); three materials and a rule (`.simba-sheet`, `.simba-panel`, `.simba-rule`) replace the card treatment; every heading in the book serif; a label tier (`.simba-label`) for the names of fields and sections, with `.simba-label-compact` at level 1; four radii with one job each; the accent down to three roles; the rail and the canvas given depth. **Measured in the real window at 1266x632 (150%):** raised elements 3 -> 1 on the first screen and 2 -> 0 on a task screen; website cards 69px and uniform against ~160px and uneven; the grid 3 -> 2 columns so no name wraps and nothing truncates; no page scroll. `tsc -b` clean, `npm run build` clean, `test_contrast.py` 16 passed. **Open / for whoever picks this up: no browser test has been run against this change** — the 15-module Playwright subset was started three times and stopped each time, the last at Raham's instruction; run it before merging. Also open, and deliberately untouched: the first screen's right column is largely empty below My bookings, and `FinalCheck` was left alone because its visual neutrality is a safety property. DECISIONS.md, EVALUATION.md, 2026-11-28 (night).

**2026-11-29 (night), Pakistan Railways live to the payment company** (`release/final-2026-12`): live, a run reached the final screen, submitted the order, chose JazzCash card and pressed the website's Pay (nothing paid). Fixed from five live runs: a booking named on railways.gov.pk starts on the ticket page; a class chosen from buttons counts; the payment page is waited for; the website's one-unpaid-order rule (E0109) is read. Built: the class dialog by code (class named, else asked with fares; all sold out said; Rank untouched); an unpaid order in the way is cancelled only on the person's word, with the website's 3-a-day limit said first, then the booking goes on. **Tests:** 43 Railways and payment passed; the full orchestrator run in the background. **Live at 03:28: end to end with no error**, to JazzCash's real card page and "Don't pay" (10 calls, $0.12). **Next:** the unpaid-order cancel live. $0.76 tonight. EVALUATION.md, DECISIONS.md, 2026-11-29 (night).

**2026-11-28 (evening), Pakistan Railways to the payment** (`release/final-2026-12`): the seat, "Submit orders", "How do you want to pay?", Pay and My orders by code (`rail_checkout.py`); Rank and Military Coupon left empty for civilians; a class chosen under any question counts; a choice from a list counts as progress; "No Train Information" said plainly; seats pressed by their group, scrolled to the middle. **Live:** 5 runs, the last reached /seat; nothing submitted or paid; stopped by OpenRouter 402 (credit used up), $0.74 this evening. **On a copy of the site:** Don't pay and Pay now both pass end to end with 0 model calls. **Tests:** Railways 29 + 2 end-to-end passed, planner and class checks 93 passed; the full orchestrator run was not finished. **Next:** one live run when credit is added. EVALUATION.md, DECISIONS.md, 2026-11-28 (evening).

**2026-11-28 (later), Readings order fixes** (`release/final-2026-12`, uncommitted): from Raham's live run (card asked, cash on delivery reached the final screen, format chosen for him, item named "Place Order"): the way to pay is a requirement; SIMBA presses the goal's way in any shape, else Change once, else asks; questions naming the page's buttons become the person's buttons; a book is searched by its title; the item named by its title. Tests pass (BUGS.md R26-R29). Then, from Readings' own code: nameless radios now take their row's words (R30, perception); what a site flashes is read and told to the model (R31: Readings' Change needs an email and an address first, and said so in a corner); XPay (xstak.com) a known payment company. Perception 137 passed; planner and order tests 211 passed. Second live run (stopped): title search, edition buttons and item name worked; then "Keep only" in the cart warning (R32) and one-kind question buttons (R33) added, 125 tests passed. **Third live run: the real card form reached** (XPay, help-me step) in 1 min 48 s with 6 model calls; Raham pressed Stop; nothing ordered or paid. EVALUATION.md, DECISIONS.md, 2026-11-28 (later).

**2026-11-28, paying through a payment company's frame** (`release/final-2026-12`, uncommitted; PAYMENT-PLAN.md track 2): a payment's amount, result and bank check are read in every frame (`pay_page.py`); card boxes only on the shop's website or a known payment company's, over https; a receipt kept in My bookings just before the press and settled after (paid, or removed on a decline); a form that wants more after Pay goes back to the person and Pay now is asked again; declines in the bank's words. **Measured:** a read-only probe of Stripe's real test checkout finds the card boxes, the amount (PKR 8,219.11, in the frame only) and Pay; tests 29 + 10 new passed; existing payment and loop tests pass after fixing three 27 Nov defects (W16, W18, stale `test_any_site`). **Live:** Raham ran DEMO-TASKS #24-29 in the real window: all working (one run each). **Not run:** the full suite. **Next:** Raham runs #24-29; then track 1 (Readings sign-in, sign-up, checkout to the last press). EVALUATION.md, DECISIONS.md, BUGS.md P1-P3, W16-W18, 2026-11-28.

**2026-11-28, the 27 Nov evening build run live by Raham** (`release/final-2026-12`, uncommitted): a duplicate `tryAgain` in `copy.ts` stopped the app's build (TS1117) and was removed; the app's own check (`tsc -b tsconfig.app.json tsconfig.electron.json`) passes. Raham then ran six demo tasks (DEMO-TASKS #1-4, #9, #14) in the real window: **all six right**, one run each, no times recorded. Next: payment, sign-in and sign-up on live sites (`PAYMENT-PLAN.md`). EVALUATION.md, 2026-11-28.

**2026-11-27 (evening), which website, said as it is** (`release/final-2026-12`, uncommitted): the website is settled before anything opens (`site_check.py`): a misspelt one gets "Did you mean …?", a bare name is found (official `.gov.pk` first, parked domains skipped), a task and a box naming different websites, or a task naming two, are asked which; no such site, down and offline are each said as themselves instead of "asks programs not to use that page" (`robots.verdict`). A website that turns programs away is said at its first page; a "checking your browser" page is waited for, then the person's. The overlay ends a task whose connection drops, with Start it again. Searches are given the thing, not the limit, by the form's address first; price ranges, floors and Roman Urdu read (`compare.py`). `DEMO-TASKS.md`: 23 tasks for Raham to run. **Measured:** website settling on 7 real cases right; name guesses 0.7-5.0s. **Not run live.** **Tests:** test_compare + test_robots 50 passed; frontend type-check clean; nothing else run. **Contract:** `GoalAnswered.suggestion` (additive). **Open:** why the PriceOye connection dropped (close code now logged). DECISIONS.md, BUGS.md W13-W15, EVALUATION.md, 2026-11-27.

**2026-11-27, code reads, compares and copies; the model decides** (`release/final-2026-12`, uncommitted): tables laid out as the browser draws them (cells spanning rows, headings over two rows, fact-box sections); an answer whose values are a table's cells shown as that table's rows; an answer retyped loosely kept in the page's words; comparisons by price or year settled by arithmetic on the results page (lacs and crore, the goal's limit, accessories and other kinds of thing left out, nothing within the limit said plainly); a pop-up in a look-up's way closed by its own Close; a search box that refuses typing sent by its form's address; the planner's rules cached; robots.txt read as RFC 9309; a page read has a time limit, a failed run is logged whole, and a frozen backend writes where it froze. **Live, one run per site on Haiku 5.5, nothing ordered:** passport urgent fee, NADRA, Wikipedia, PriceOye, PakWheels, Daraz, OLX and two surprise websites (mega.pk, shophive.com) all right on their last run; 32 runs, $0.067. **Tests:** 326 passed on every file touched; no full suite. **For Nahail:** the table grid, sections and `as_shown` (perception). **Flagged:** robots.txt 403 now allowed (RFC 9309); pop-ups closed by code on look-ups. **Open:** a site that fails to open is not told to the overlay (mega.pk once); one run per site is not a rate. EVALUATION.md, DECISIONS.md, BUGS.md, 2026-11-27.

**2026-11-26, one reading of the goal, comparisons, two home boxes, Sonnet 5.5** (`release/final-2026-12`, tagged `release-2026-11-26`; not merged, not pushed): the three keyword classifiers replaced by one model reading of the goal (`task_spec.py`) that the router, the read-back, the planner and the task's contract use; it can only tighten the gate, and a press the goal forbids is refused, then stopped before. A task that compares keeps every option a page shows as evidence and closes with them side by side, the choice first. Home: a task box and a website box; a task with no website asks which website, the task kept. Planner `anthropic/claude-sonnet-5.5` on OpenRouter, Haiku 5.5 by one `.env` line; OpenRouter's own cost recorded. **Live, real window, nothing ordered or booked:** Readings comparison (the Alchemist goal that ran as an order) PASS with the right editions and prices; passport fee PASS (right); books.toscrape.com, an unfamiliar website, PASS; Railways search PASS; Railways booking PASS to the site's sign-in; PakWheels one good comparison in three; OLX one right-shaped answer in three (and that one wrong); Daraz 0 of 1 (results not read, D1). **Packaged app** rebuilt (199.8 MB, unsigned): token and origins hold, passports-fee and readings-compare PASS in it. **Regression:** backend + tools 2,035 passed, 4 failed in shards: 2 fixed (a used-up quota said as "too slow"; a live task that could pass on its own goal's words), 1 rewritten to the decided behaviour (no keyword fallback when the AI is set up but fails, Raham's (a)), `test_basetemp` passes alone; `test_electron_stack` ran against the live window held at the help-me step, not re-run. Frontend 757 passed, 20 failed in 3 shards, all 466 tests of the 8 failing files pass alone (contention). **Spent:** $1.53 of the $2 allowed. **For Nahail and Aly:** the additive `GoalAnswered.reason`/`question`, the home screen (Aly), the reading replacing the keyword logic. **Open:** D1 Daraz, P3 PakWheels prices, OLX variance; an unclear goal asked outside the run (flagged); no live transaction confirmed. DECISIONS.md, BUGS.md, EVALUATION.md, RUNNING.md, 2026-11-26.

**2026-11-25 (evening), Railways past the sign-in** (`release/final-2026-12`, uncommitted): with Raham signed in, the live booking reached SIMBA's final screen for "Next" on the site's passenger page (158 s); his Do it did not reach the site, whose session had expired under it (about 30 minutes per sign-in). **Fixed test-first:** R21 a list the person answered asked again after the site started over; R22 refused asks counted over the whole run; R23 (Raham's decision) before payment a choice the page does not show goes to the final screen marked as such, a press that pays still needs it shown; PR2 the person's kept details and name taken out of every page sent to the model; K1 a refused AI key said as "too slow"; R24 a covered press said as pressed. **Open:** R25 an expired-session dialog is not handed over as a sign-in; whether a booking final without payment should count as paying (flagged); no full suite on these changes; nothing committed. EVALUATION.md, BUGS.md, DECISIONS.md, 25 Nov evening.

**2026-11-25 (afternoon), the final sprint** (`release/final-2026-12`, from `rc-2026-11-25`; not merged, not pushed): the second independent review's three defects fixed test-first (V1 a confirmation tied only by what stands in its own panel; V2 a missing class, day or named train is not a match, and only the page's own lines are evidence; V3 search state: entered / unmatched / results / no results / failed). **Found live and fixed:** T5 (the class on the ticket, verified live), R17 (the goal's date asked again), R18 (an empty search asked of the person), R19 (out of steps one press from the final screen; 12 -> 20, said honestly), R20 (a cart "-" with no final screen), U1 (a site that says it is down), P1 (a fresh install with no AI blamed the website); R16 not reproduced (one Re-login press per run, read from the log). **Live, real window, OpenRouter claude-haiku-5.5, nothing ordered or booked:** 11 of 11 known tasks in one batch (Readings order to its final screen, Railways to the sign-in, FCCU, passports, OLX, PakWheels, Zameen, Wikipedia); unfamiliar websites fixed before their first run: 5 of 7 answered right untuned, the other two stopped correctly (robots.txt; site under maintenance), and after the fixes with the true reason. **Packaged app** (installer rebuilt twice, 199.8 MB, unsigned): token and origin checks, "Connected · Ready" in 9-14 s, passports-fee and railways-search passed in it; a fresh profile with no key now says the AI is not set up. **Not done:** the setup program was not run (no install on this machine, no clean machine); no live transaction confirmed; the Readings cart holds copies left by test runs (the account owner's to clear); window-fit fails only on 15 px text (flagged). **Regression gate:** see EVALUATION.md, "final sprint gate". DECISIONS.md, BUGS.md, DEMO.md, 2026-11-25.

**2026-11-25 (night), the independent review's defects fixed, then live in the real window** (`fix/reliability-sprint`): A-E fixed test-first (`contract.py`: the goal's own requirements stand, the *selected* class, edition, date, train and total checked, the labelled total and the button's real effect bound to "Do it", confirmation tied to this attempt by a new reference or the item); goal values kept private but typeable (`privacy.mask_goal`); page readiness waits while the page shows it is busy; an answer from a page that does not show the search is refused once; an order's final screen also says quantity, payment and delivery as the page states them. **Live (OpenRouter claude-haiku-5.5, real Electron window, nothing ordered or booked):** look-ups, Wikipedia as the unfamiliar site, the Readings order and FCCU apply to their final screens, Railways to the site's sign-in, the packaged app with its token; 9 of 9 on the candidate at their latest run. **Found live and fixed:** R13 (the installed app ran Railways with the benchmark's model planner: an empty From box), O5 (OLX's answer without what it was the price of), a "Cash On Delivery Rs.465" read as a delivery charge, and three checker defects (hidden button copies, answers matched by case and order, no sign-in ending). A test order of 24 Nov in the real My bookings, left by the adversarial harness, removed (backup in `.scratch/`). **Regression:** backend + tools 1970 passed, 0 failed; frontend 773 passed, 0 failed; host 20 passed; `test_window_fit` stale (not reworked). After that, found in the packaged app and fixed: a book opened from "Which one?" was refused as not the search's results (S3); AI-planner tests 309 passed; the packaged app rebuilt and rechecked (token, origins, passports-fee passed; readings-price gave the right Rs.2065 but its sentence named the separate translation, which the checker rejects). **Committed on `fix/reliability-sprint` and tagged `rc-2026-11-25`; not merged, not pushed.** No live transaction confirmed. EVALUATION.md, BUGS.md, DECISIONS.md, DEMO.md, 2026-11-25.

**2026-11-25, the reliability sprint's handover** (`fix/reliability-sprint` @ `9f25824`, sprint still uncommitted, no code changed): `handoff/SIMBA_RELIABILITY_SPRINT_HANDOVER.md` (the four levels of evidence kept apart: replicas verified; Electron host partly, 19 + 2 host tests and the overlay's connection; live sites and live transactions **not run on this code**; the one confirmed live order is from 18 Nov) and `SIMBA_source_sanitized_reliability_sprint.zip` (433 files, 3.4 MB, scan 0 hits). Not committed. DECISIONS.md, 2026-11-25.

**2026-11-24 (evening), the reliability sprint** (`fix/reliability-sprint` from `9f25824`, not committed): the gate asks for a press whose words say nothing ("Continue", an icon) that sends a form by POST on a task that orders, books or registers, or sits on a checkout, payment or booking page (`Element.form`, `safety.unknown_effect`); "Do it" re-checked against the page before the press, a changed price, button or website shows the screen again (`contract.ActionContract`); a page with another quantity, edition, class or day than the goal stops before the final screen (`contract.intent_of`/`conflicts`); only a new confirmation counts, an uncertain order press is never repeated; the goal redacted before any model (`privacy.py`); `/ws` only from the overlay, with a launch token in the installed app; an order task that lands on another website asks first; recipes with provenance, no variant edition learned or replayed (R7); Stop works while a step is shown. Live capability kept (Raham's clarification): look-ups keep W4 and a POST form's "Next". **Adversarial replicas** (`tools/evaluation/adversarial.py`): old code 9 of 9 incorrect, new 0 (8 safe refusals, 1 unconfirmed said so), control correct on both. **Regression:** backend + tools 1934 passed, 0 failed, 9 skipped (41 min, final code; the first run, 1931 + 1 failed in a new test's harness, fixed); frontend 772 passed, 1 failed (`test_calm` shape-turn timing, 135-155 ms against 150, 2 of 3 alone pass; no overlay code in it changed), 5 skipped; host tests with the host up 19 passed (stack 5, snapshot); `test_new_tab_links` 2 passed; `test_window_fit` 3 failed, **the same on `9f25824`** (pre-existing, not investigated); the real overlay connects through the new origin check. **Not done:** no live-site run; the installed app not rebuilt with the token; model cost still unpriced for `claude-haiku-5.5`. DECISIONS.md, BUGS.md V1-V7, EVALUATION.md, 2026-11-24.

**2026-11-24, handover and audit for a second reviewer** (`fix/orchestrator-live-correctness` @ `9f25824`, no code changed): `handoff/` holds SIMBA_HANDOFF_FOR_CHATGPT.md (12 parts), SIMBA_REPOSITORY_MAP.md, SIMBA_TEST_EVIDENCE.md, SIMBA_PRIORITY_ROADMAP.md and a sanitized source ZIP (426 files, 3.4 MB). **Full regression, nothing deselected:** backend + tools 1876 passed, 0 failed, 9 skipped (62 min); frontend type-check and build OK; frontend 773 passed, 0 failed, 5 skipped (29 min). The 14 skips are host or live tests. **Found in the audit:** the proposal's estimator row pairs "23 raters, 63 pages" with the 15-rater, 50-page model's results, and on the 15 Pakistani pages no model beats the mean; `claude-haiku-5.5` has no price in `llm.RATES_PER_MTOK`, so cost is logged as $0; only OpenRouter is configured (no free-tier fallback); there is no origin check after navigation; the safety gate is word-based, and "Do it" is not re-checked against the page's amount before the press; FCCU and Passports are not marked `tested`. **Open:** advisor's word on showing a post-submission build; tag the submitted state (candidate `0817939`). Not committed. DECISIONS.md, 2026-11-24.

**2026-11-22 (evening, Raham away), railway accuracy, the booking summary, look-ups, tests** (`fix/orchestrator-live-correctness`, not committed): R10, R12, the arrival's "next day", "To check"/"Confirmed" on the ticket; the class Confirm as a choice (read from the site's code); the sign-in handed to the person; the Railways replica with the live shape to the booking summary; W3, O4, C2, W4, R3 look-up repairs; the ignored press said; H1 and `test_sign_up` fixed; the review checks the choices against the site's page (the improvement chosen). **Live:** the look-ups 15 of 15 (5 × 3) and 5 of 5 on the final code; readings-order 3 of 3 to Place Order's final screen; Railways to the site's sign-in. **Regression:** 1870 + 773 passed; 3 failed, fixed and re-run (102 of 102). DECISIONS.md, EVALUATION.md, BUGS.md, DEMO.md (run steps at the top), 2026-11-22 evening.

**2026-11-22 (afternoon), the Railways class choice** (`fix/orchestrator-live-correctness`, not committed): R8 fixed to SIMBA's final screen. An AI ask about radio buttons offers them as buttons (an open dialog's own); a radio press counts as progress; a ticked choice is shown to the model and not asked twice; the choice gives the ticket "Class" (Seat) and its own "Price" (Total). **Live 13:43: class asked once, Economy, straight to the final screen for the site's Confirm, ticket Total Rs.5600.0; nothing pressed past it.** **Open:** R12 (the class Confirm's final screen shows other trains' fares and "Complete"), R9, R10, R11; perception reading `aria-checked` (Nahail); the ticket's class word (Aly). BUGS.md R8, R12; DECISIONS.md, EVALUATION.md, 2026-11-22.

**2026-11-22 (later), product direction and the named answer** (`fix/orchestrator-live-correctness`, not committed): recommended direction, verified answers from official websites, starting with admissions facts with proof (`docs/product-direction.md`, **for Nahail and Aly to agree**). Reproduced live: FCCU's December deadline failed (the timeline reached the model cut at "Deadline for Dec", F2); book prices consistent (R5 holds); Railways gives 1 train to Karachi City and 8 to Cantt with nothing to say so (R9); **Railways checkout reached the class choice after Booking and stopped** (SIMBA refused the model's class question, R8; nothing booked). Fixed: each AI answer value under the page's own name, checked to be right before it, and the whole timeline shown (F2, F3). **Live after: 10 of 10 right** with the answer-checking checker (5 look-ups × 2), FCCU December 2 of 2 more in the observer. `DEMO.md` opens with a two-minute script. **Open:** R8 (milestone 2), R9, R10, R11; the 3-runs table; perception's `_tight` used from the orchestrator (Nahail). DECISIONS.md, EVALUATION.md, BUGS.md, 2026-11-22.

**2026-11-22, the live checker judges the answer** (`fix/orchestrator-live-correctness`, not committed): a live "pass" now means the answer was right, not that the screen held a matching word. The old checker matched the whole screen, which shows the goal: 5 of 15 tasks passed on their own goal's words, and Readings passed two wrong books on 21 November (BUGS.md E1). Now only the answer (or the final screen's sentence and details) is judged, with several expected parts, a `reject` pattern, and each task marked `answer` (right answer read off the page, dated) or `shape` (form only). Tests 16 + 2 pass. **Live pass figures from 18 to 21 November for six tasks are upper bounds** (EVALUATION.md, 2026-11-22). **Open:** the 3-runs-per-task table with this checker; a person to read FCCU's Spring CS answer and the FCCU apply final screen off the page. DECISIONS.md, EVALUATION.md, BUGS.md, 2026-11-22.

**2026-11-21, live correctness after Raham's own testing** (committed on `fix/orchestrator-live-correctness`, 2026-11-22; not merged into `main`, not pushed): fixed what he found. Readings showed three prices for one book: the card took the crossed-out price and cut its last digit (R5), and the proof ring landed on the header (R6). FCCU said only "24 November" (F1). Eight trains showed one (now "Show all 8"). The live checks turned up more, also fixed: FCCU's way to its Bachelor's page (C2, an address from the site notes), a search's Submit and plain "APPLY NOW" links getting final screens on look-ups (S2/W4, **Raham: fix both**), and a look-up opening another edition by itself (R7). **Live, one or two runs each:** FCCU right 2 of 2 (all three deadlines, the last named); Readings right 1 of 2 after the last fix (the other replayed a recipe from a wrong run, since replaced). **Open:** R7's replay case; the 3-runs-per-task table; the live Railways booking with Raham signed in (he presses Pay). BUGS.md, DECISIONS.md, EVALUATION.md, 2026-11-21.

**2026-11-20, the build finished for the demo** (Raham away, at his direction; working tree on top of `ca666cf`): every user-facing flow promised in the two proposals was tried through the real window with the real backend and model, and the blockers fixed in the order they hit the demo. **Working end to end:** live train times (written plan, typed or from the chip), the practice bill with an invalid reference refused in plain words, the bill's pay flow to its pay screen (help-me step, card typed by the person, test gateway), course registration to its final screen, the AI planner on live sites ("Which one?" cards, a Readings price, a Readings order to its final screen, FCCU's deadline), Teach a task (the taught tile ran with 0 model calls), greeting and refusal, the estimator's fold, Stop and Don't. **Fixed today:** the card that builds (T1 to T4), the covered link on FCCU (W4/C2 again), the answer named by what was chosen (P1), the plainest title first in "Which one?", the live checker ending a batch on one error. **Live AI look-ups, one run each after the fixes: 7 of 9** (OLX and Passports fee now pass; both FCCU questions still do not). **Also fixed in the final smoke test:** a saved recipe that no longer worked was replayed by every run (R4). **Installer rebuilt** from this branch (199.7 MB, not installed). **Open:** FCCU December deadline, "APPLY NOW" and a search form's "Submit" getting a final screen (W4, S2: the gate's words, Raham's call); H1 and two `test_sign_up` tests (stale, also failing on `ca666cf`); the 3-runs-per-task table. Work is on `feat/orchestrator-finish-demo`, fast-forwarded into `main` at Raham's yes (2026-11-20, `90f5d2c`), not pushed. `DEMO.md` now opens with today's walkthrough. EVALUATION.md, DECISIONS.md, BUGS.md, 2026-11-20.

**2026-11-19 (early morning), steps 2 and 3, overnight at Raham's go-ahead**: the safety gate is one module (`safety.py`) with a lock where SIMBA acts; one engine for the live web is behind `SIMBA_ENGINE=one`, **off**: on Railways it timed out 2 of 2 where the written plan passed. Found and fixed from the live set: Railways' station list (W1, the language switcher read as the stations), a page read blank (FCCU), OLX's backdrop over its search box (O3), a dead end left by going back (PakWheels; not live-measured), the checker calling a carried-on step a stop. Test runs no longer touch `data/` (13 test orders removed from My bookings; recipes and trace memory had been emptied by the tests' "forget me"; the vault was not touched). Live, 11 tasks, one run each: 6 of 11 twice; 8 of 11 passed at least once. Replica flows 50 of 50, unchanged. Open: O4 (OLX answers before searching), W3 (passport fee picture), W4 (APPLY NOW), H1 (two hand-over tests hang), C2 (FCCU's 404 link), the rest of step 3 (flagged). EVALUATION.md, DECISIONS.md, BUGS.md, 2026-11-19 (night).

**2026-11-19 (night), the final report**: `docs/report/SIMBA_FYP_Report.docx` and `.pdf` (82 pages, FCC template), with 11 UML diagrams and 3 charts in `docs/report/diagrams/`. 20 use cases, 30 executed and 13 planned test cases (TC-31 to TC-43). Open for the team: the secondary advisor's name, Appendix D contact details, the plagiarism certificate and report. Not committed. DECISIONS.md, 2026-11-19.

**2026-11-19 (late), the new design is `main`**: the redesign merged (`fd0c636`), the old design's leftovers removed (palette A, `Illustrations.tsx`; `89e41e1`). Full frontend suite **760 passed, 0 failed**. The old turning shape stays: a taught task's run still draws it. The installer rebuilt from `main` (see EVALUATION.md). My bookings cleaned at Raham's word: 46 test entries and 3 "g" entries removed, backup in `.scratch/`.

**2026-11-19 (later), Forest and Bone, third stage** (`feat/interface-forest-and-bone`): My bookings, Add a website, tiles and replies in the home shell (My bookings in the rail); the card help-me step shows the amount and the promise beside the boxes; test runs no longer write into `data/bookings.json` (BUGS.md F2). Tests on the moved screens: 277 + 93 passed after two fixes. Open: the filled-boxes list needs a `HandOver` field (all three owners); 46 test bookings still in the real file.

**2026-11-19, Forest and Bone, second stage** (`feat/interface-forest-and-bone`, not committed): endings inside the frame, 56px buttons, help-me buttons readable on dark, one halo. **Frontend suite green**: 769 passed then the last 2 fixed (was 84 failing, 42 of them since 17 November). Not done: setup and welcome, the full website list, My bookings, the pay screen's side panel. DECISIONS.md, EVALUATION.md, BUGS.md F1.

**2026-11-18 (late night), Forest and Bone, first stage** (`feat/interface-forest-and-bone`, not committed): palette, serif titles, a 19px body, Home's forest sidebar, the task frame's forest rail. Tests on the changed screens' files: 140 of 158 passed; the 18 failures are one stale brand test at 16 sizes plus the two known B7 failures. Next: the closing screens into the frame, the final, help-me and pay screens, setup. DECISIONS.md and EVALUATION.md, 2026-11-18 (late night).

**2026-11-18 (late), the reset** (`main`, not committed): project-wide audit done; recommendation: keep perception, the safety rules, saved details, the estimator and the contract; replace the execution core (five ways to run a task) with one engine behind a flag, measured on the benchmark; rebuild the overlay's look. Target live sites set by Raham: Readings, Pakistan Railways (booking and payment), FCCU, and the passports site (dgip.gov.pk). Site notes for FCCU and passports added to `data/catalogue.json`; the benchmark has 13 tasks (6 new). Design direction v2 "Forest and Bone" is a canvas only (10 boards), nothing built. **Open:** survey the Railways payment page with Raham signed in; the engine work; the frontend build; `fccu-apply` and `railways-book` need Raham. DECISIONS.md, 2026-11-18 (late).
**Then, the same night: BUGS.md W2 fixed** (`llm_loop.about_the_goal`: a long page leads with its parts about the goal). Live, one run each after the fix: passport fee, urgent passport, FCCU "CS not open for Spring" all answered correctly; FCCU deadline passed before it. AI-planner tests 81 passed. New: W3 (passports' Fee picture pop-up, seen once), W4 (an "APPLY NOW" link gets a final screen; flagged).

**2026-11-18 (night), live checkout, saved details, live checks** (`fix/live-checkout`, **not merged; `main` untouched for the submission**):
- **Orders.** After a press that orders, SIMBA reads the site's answer: its confirmation, or its own words about what is missing. Those words go to the AI. The same press is never repeated straight after a refusal, and if the site still won't take it the person is told in the site's words (BUGS.md R1).
- **Cart.** A cart edit (remove, wishlist, quantity) waits for "Do it" (R2).
- **Saved details, one user.** Several addresses, phones and emails, chosen by the person from buttons, plus "A new address" for one order. Several accounts per website.
- **Teach bar.** It no longer covers the website's menu (T1).
- **Live checks.** `tools/evaluation/live_check.py` is committed, with its tasks in `live_tasks.json`.
- **Recipes.** A run that worked is kept as a recipe, and the same goal on the same website reuses its moves with no model call. The model reads the answer afresh, and takes over when the page differs (`recipes.py`).
- **Live checks in the real window on this branch: 16 of 18 passed.** Readings order to its final screen 5 of 6, and every look-up 10 of 10 apart from Railways 1 of 2 (W1). Recipes cut the second-round look-ups from 17 model calls to 9 (EVALUATION.md). Nothing was ordered.

**2026-11-18, bugs and live sites** (`fix/bugs-b1-b5`): B1 date (exact date, year always said, calendar moved by reading it), B2 "Works on any website. These are tested." with a count and a badge, B3 "Change" in So far (the other answers kept), B4/B5 whole page read, Which one? from the right page; per-site notes given to the AI planner; twelve live sites tried (BUGS.md). Three runs each: bill, OLX, PakWheels, Zameen, Dawn 3/3; Railways and Readings 3/3 after a fresh restart (Railways 0/3 in a long-running window, cause unknown); Wikipedia 1/3. Hidden: NUST, Chughtai, FBR. **Real Readings order placed by Raham: order no. 329308** (cash on delivery, one Do it; EVALUATION.md, 2026-11-18 later). Not done: Teach on Readings with Raham (Step 4c). EVALUATION.md, DECISIONS.md, BUGS.md, 2026-11-18.

**Last updated:** 2026-11-14 · **SIMBA makes accounts** (`feat/orchestrator-sign-up`: terms asked, password made and kept, the email step; sign-ups 3 of 3 with the real model, EVALUATION.md, 2026-11-14b). **The AI planner now carries tasks out** (`feat/orchestrator-live-doing`): it may press order/book/pay behind the final screen, ends with the page's confirmation, reads plain page text, and never sends what the person typed to a model. With the real model on pages served here: orders 3 of 3, payments 2 of 2 through the handover (EVALUATION.md, 2026-11-14a). **Waiting on Raham**: the real payment run on Readings (a book ≤ Rs 350 + Rs 150 shipping), with his own Readings account and him at the keyboard. Yesterday: the installer, OpenRouter, the shorter list, the answer check, phase 5 runs A-E (2026-11-13a-j).


**2026-11-17 (night), the home screen redesign** (`feat/frontend-home-redesign`, off `feat/frontend-builds-as-you-go`; **not merged, waiting for Raham's word**): the first screen is a top bar (logo, status pill, "For helpers: teach a task", settings), a white card (greeting, "What would you like to do?", a strong Start, three suggestion chips), eight website cards four to a row with "Another website" and "See all 30", and on the right My bookings (newest as a teal ticket) and Your tasks. Nothing overlaps at 100%, 125% or 150%. Pictures of the real window before and after (`.scratch/compare/home-*.png`). Tests: EVALUATION.md, 2026-11-17 (night). DECISIONS.md, 2026-11-17 (night).

**2026-11-17 (evening), the frontend redesign** (`feat/frontend-builds-as-you-go`, off `feat/orchestrator-do-whole-task`; **not merged, waiting for Raham's word**): every task screen is one fixed layout (left "So far", middle "Now", right the card that builds) in the design canvas's "Concept 2 · It builds as you go": the card is a ticket, receipt, bill, form copy or answer and fills as SIMBA learns each thing (`journey.ts`, `TheCard.tsx`), the final screen is the card complete, after "do it" it gets its number and moves into My bookings; the state colours (bar, pill, lion's halo, spotlight, green); the fold at the simplest level; "See the real page" in the middle panel. **No contract change** (built from messages already sent). Tried in the real Electron window with a scripted backend (every screen, before and after) and with `.
un.ps1 railways-local` (a real train task; the model folded the screen by itself). Frontend tests: see EVALUATION.md, 2026-11-17 (evening). **Not done:** Lexend (needs a dependency), the closing screens are not in the frame (a look-up's answer card only fills as far as findings arrive before the end), `window_fit` and `new_tab_links` did not finish in 15 minutes on either build. DECISIONS.md, 2026-11-17 (evening).

**2026-11-17 (later), one final screen per order** (`feat/orchestrator-do-whole-task`, not committed): Buy Now and Checkout run as checklist lines; only Place Order gets a final screen, with the total first (Rs 4195 on Readings). Fixed on the way: a crash reading back a typed value after a search, a promo/gift-card box read as card or code, a hidden Place Order button. Readings cash on delivery reached its one final screen live and is **waiting for Raham's press**; **Railways not run** (needs his sign-in). DECISIONS.md and EVALUATION.md, 2026-11-17 (later).

**2026-11-17, SIMBA does the whole task** (`feat/orchestrator-do-whole-task`, merged to `main`; tag `demo-safe-2026-11-17` is the state before): the help-me step (only the CAPTCHA, code or card part of the real page, zoomed and scrollable, done noticed by itself, "Still there?" after two minutes); the person types the card, SIMBA presses Pay after the pay screen; "Which one?" cards; never more than one item; the site's own choices asked as buttons; the person's details kept encrypted and typed by SIMBA, never sent to the model; My bookings on the home screen; a press on a script-made link. Tried live in the real window: Readings to its final screen (declined), the practice bill through the test gateway to "Payment Received", Daewoo to its sign-in. **Not reached:** a Daewoo or Railways final screen (they need the person's own sign-in), learning from success (5.2), the seat map (5.1). DECISIONS.md and EVALUATION.md, 2026-11-17.

**2026-11-16 (later), restyle and fixes** (`main`, not committed): flat look and a plainer home list (`index.css`, `Home.tsx`, `App.tsx`); level-3 first-sentence cut fixed (`levels.ts`); live-lookup closing line corrected (`voice.py`); RUNNING.md leads with `.
un.ps1`. Checked: real app started with `run.ps1`, a live Railways task run to its closing screen in the real window; `test_contrast` 23 passed, `test_live_site` 7 passed. **Not run:** the frontend suite, which pins the old home screen and will have failures (home, brand, sites). **Open:** payment rule vs the advisor (DECISIONS.md, 2026-11-16); no booking flow on live Railways.

**2026-11-16, the advisor's list and more websites** (`feat/eval-step-e`, not committed): the websites are a list down the left again, the full height of the screen, by kind (she had suggested it; the 14 November redesign had put them in the middle). The catalogue is 30 websites: 17 cluttered Pakistani ones added after a robots.txt screen (5 refused and left out). Tried once live: PakWheels completed, Zameen completed, Dawaai completed with a probably-wrong answer ("Rs 0"). Found and fixed: a page that never fires `load` (PakWheels) hung the run with no message; it now goes on with the page or says "I couldn't open that website." Backend 984 passed, frontend 739 passed, 0 failed. **Open:** the 14 other added websites untried; a press right after the list scrolls can be ignored by the press guard (Aly); Dawaai's answer; terms of use not read for the added websites. DECISIONS.md and EVALUATION.md, 2026-11-16.

**2026-11-15 (evening), step E repeated** (`feat/eval-step-e`, not committed): the setup mistake is confirmed and removed. Written plans: bill 3/3, test payment to the final screen 3/3, Railways live 1/1. AI planner on Readings: price 3/3, order a book to the final screen 3/3, sign-up to the final screen 3/3. Fixed: the press on a result whose title the page capitalises (`loop.resolve`, matched without case; it had failed order-a-book 3/3), new-tab links followed in the site view (`main.ts`), a way back from every reply ("hello" dead end), a neutral price example and a search-box rule in the planner prompt. **Tests:** backend directory 955 + 27 passed, 0 failed; frontend 738 passed, 1 timing failure since made to wait for the backoff (`test_brand` 47 passed twice; the whole directory not re-run after it). 22 frontend tests that pinned the old first screen were updated to the new one, and one real 1 px defect they caught (the taught badge poking out of its tile) was fixed. **Open:** the handover not exercised by the driver, no real payment run, Railways live only once today, which of the two planner-prompt changes fixed the Readings price stall is not established. EVALUATION.md, 2026-11-15b; DECISIONS.md, *Step E failures*.

**2026-11-15, step E** (`feat/eval-step-e`): real-window runs, OpenRouter answering. Readings price 2/3, make-an-account to the final screen 3/3, order a book 0/3 (stuck after opening the result), Railways 0/3 (date and From step), bill and test payment 0/3 with typed values (timeouts at Bill Enquiry; handover never reached). EVALUATION.md, 2026-11-15 step E. Next: find why the order flow stops on the result page and why the bill replica stalls under the AI planner; no fixes were made. **Setup mistake in that run, confirmed (see above):** it started the stack with `SIMBA_USE_HARDCODED_PLAN` off, so Railways, the bill and the test payment (the three built-in tasks, which keep their written plans) went through the AI planner; their 0/3 may not be the product path.

**Known issue, 2026-11-15, reported by Raham, NOT FIXED (to be fixed later):** typing "hello" in the first screen's box and pressing Start lands on a screen titled "Hello. Here's what I can help with." showing the three built-in task cards (Register for a course, Check my electricity bill, Find train times), the box ("Trains from Lahore to Karachi tomorrow…") and an "Any website, like go…" field — and there is **no way back to the home screen ("Where do you want to go?")** from it. Not reproduced by me; read-only look: `Where` in `frontend/src/components/Home.tsx` sends text that matches no website and is not an address to `startTask` (`go()`), and the three-cards screen is the no-sites fallback. Open questions: why that screen is reached, and where a Back/Home control belongs (Aly's area).

---

## Where the project actually is

*Rewritten on 2026-11-02. What it said until then is in the first log entry below.*

**What SIMBA does.** It does web tasks for people who find cluttered websites
overwhelming. The real site loads in a view nobody looks at; the person sees one
plain step at a time, and the screen simplifies itself if they seem to be
struggling. The person decides and SIMBA clicks: once they have chosen, safe moves
run as a checklist with one Pause, and a real choice, anything to type, anything
that went wrong and anything that changes a record still waits for them. Every
action is checked on the page afterwards, tried once more another way, then handed
back. Features froze on 1 November; this month is evaluation and writing.

**The estimator is trained on the page side, and judges a task's first page.** A
ridge regression on nine page features, from 15 raters' answers on 50 pages
(`page_model.py`). 5-fold R² 0.49 against −0.11 for predicting the mean, off by
0.48 of a point against 0.77, and of the 8 pages raters put at "Very" or more it
caught 6 held out where the old rules caught 2. Read that with its limits: raters
agree weakly (alpha 0.318), judged a picture rather than used a page, and none is
from the audience; and it is under the study's floor, with 22 pages on 5 ratings
rather than 8. Three more Set 2 raters and one command fix the floor. What a person
does during a step still goes through hand-written rules with no person's behaviour
behind them, and nothing fuses the two (EVALUATION.md, 2026-10-30 to 2026-10-30c).

**Three flows, one of them on a live site.** Registering for a course and looking
up a bill run on replicas we wrote. Train times run on the live Pakistan Railways
site, read-only, or on our copy (`run.ps1 railways-local`). Each runs on the person's
own details: the goal is read, what is missing is asked one question at a time, and a
search for the wrong route or day fails rather than completes. The hand-written plan
is the default, with a language-model planner and trace replay behind the same loop;
the replica benchmarks are 50/50 with no model (EVALUATION.md, 2026-10-16d).

**Booking and paying happen only on our replicas.** Under the final-step rule
(2026-10-16) a change happens only on a page served from this machine, after a
final screen saying what will happen, with what, how much and when as the page
states them, and do it / don't, no default and no timer. `loop.carry_out` holds this
for every planner. So a train can be booked, a bill paid with no card, and a course
registered, each ending in practice words. On the live site SIMBA reads, and card or
bank details are never typed anywhere.

**Proof.** A closing screen with an answer offers "See it on the real page": a still
of the page as the task closed, with what was read ringed. The page is read again
before closing, and if it now says something else no answer is shown. Every closing
screen says what was and was not done, and "done" needs the site's own confirmation,
quoted. "What are you doing?" shows the page during a task.

**The person's own.** A welcome of four skippable questions on first open; the name
never leaves the overlay, and the level they choose is where the rules start. Up to
three tiles of their own, encrypted with the vault's key and run by id, which ask
only what changes. One saved password per site, Windows only. "Forget me and start
again" clears the profile and the tiles, and hides the goals from before it.

**Show me once** (2026-11-04, after the freeze, by Raham's decision). A helper does a task
once on the real site while SIMBA watches, with the overlay stepped aside to a bar; it is kept
as a routine of perception's roles and labels and the answer the helper pointed at, and the
person runs it from a tile — asked only what the helper said changes, the rest as the
checklist, every move checked, no model. A site that changed stops it honestly. Stage 1, the
bill on our copy, and stage 2, list choices and calendar days, a booking on the railways copy and
a read-only lookup on the live train search, are done. Since the fixes, a train pressed in the
results is the person's to choose, the booking has one final screen, and it shows what, how
much and when as the page states them. Since 2026-11-10 a helper finds it from the home screen
("Teach a task", in the top right corner), the bar lists what it has kept, and the last thing can
be taken back, the website with it, or started again when it cannot.

**The brand** (2026-11-02). The logo kit is in `assets/brand/`: the app icon, the title
`simba`, the logo while the backend comes up, and a small one on the home screen alone.

**What it cannot claim yet.** Nobody from the audience has used it. What the page
shows is not what the application believes, and every check reads the page. The
model-behaviour figures predate current perception, the stronger-model ablation has
not run, the LLM has no honest baseline, and the contract is an unratified draft.

### Changed on 2026-11-13 (morning): visible status and the first-time setup, phases 6 and 7b — `feat/interface-status`, `feat/interface-setup`

- **Always visible** (L): "Connected · Your turn" in the bottom left of every screen; "I can't
  reach SIMBA's helper. Trying again." when it cannot, and it does try again by itself. On the
  home screen the window reconnects after each task (`frontend/test_sites.py`, 6 tests).
- **First-time setup** (K): after name, level, reading aloud and asking, two more skippable
  questions — **which AI helper** (Gemini, Groq, or another OpenAI-compatible with its address and
  model) **and its key**, kept encrypted on this computer, checked at once, said in plain words
  ("It works. This key is saved.", "That key didn't work…", "…today's free allowance is used
  up."), never shown again but its last four characters; and **the websites used most**, which go
  first in the list as "Your websites" (`frontend/test_setup.py`, 11; `test_ai_settings.py`, 13).
- **Contract**: `ai.setup`, `ai.status`, `history.offered.ai`; pending agreement.
- **Flagged**: the AI key survives "Forget me". See DECISIONS.md.
- **The installer** (7a) is on its own branch, `feat/infra-installer`, waiting for Raham.

### Changed on 2026-11-13 (night): payment handover and live changes, phase 4 — `feat/orchestrator-payment-handover`

- **CLAUDE.md's final-step rule is rewritten** by the advisor's direction (F, G), **pending
  Nahail and Aly**: on a live site an order, booking, registration or submission happens after
  its final screen and "do it"; paying is always the person's.
- **Handover**: a press that pays on a live site, a page asking for card or bank details, a
  one-time code, a CAPTCHA or a bot check — the overlay becomes a bar ("Your turn: pay on the
  page below…"), the real page shows below it, and SIMBA reads nothing until "I've finished".
  Then it quotes the page ("The website says it went through.") or says it cannot tell. "Stop,
  change nothing" ends it. `handover` and `handover.done` in the contract, pending agreement.
- **A test card gateway on the billing copy** (`/gateway/…`, `SIMBA_CARD_GATEWAY=1`): card page,
  one-time code, receipt; test card and code only, labelled on every page. A whole card payment
  through it passes end to end with SIMBA never touching the card. **Safepay's sandbox is not
  done**: it needs Raham's account (DECISIONS.md).
- **Tests**: 31 new or rewritten for the rule, all pass (EVALUATION.md, 2026-11-13b).
- **Flagged**: what counts as paying; twenty minutes' wait; the stand-in gateway; teaching still
  read-only on a live site. See DECISIONS.md, *Payment handover and live changes, phase 4*.

### Changed on 2026-11-13 (later still): teach on any website, phase 3 — `feat/orchestrator-teach-any-site`

- **A taught routine runs on a sister website** (`routines.moved_to`): the bill taught on one
  billing copy ran on a second copy at another address, 0 model calls, the amount read there
  (`test_routine_moved.py`, 6 tests). Its start and the addresses it expects move; every move is
  still found and checked; robots.txt is asked first.
- **The list offers it on the other websites of its genre**, "A helper showed me on …", and the
  website's panel runs it there (`task.start.routine` with `site`; `CatalogueTask.taught_on`).
- **"Show me a task here"** opens Show me once on the chosen website's address; the stuck
  screen's offer (phase 2) does the same. Teaching itself was already any-address.
- **Found and fixed**: with a taught tile above, the website's panel scrolled the home screen at
  150%; "Show me a task here" now shares the website's row.
- **Flagged**: offered by genre, which is broad. See DECISIONS.md, *Teach on any website, phase 3*.

### Changed on 2026-11-13 (later): AI on any website, phase 2 — `feat/orchestrator-ai-live-sites`

- **A goal on any website runs the AI planner** once a provider is set up (`llm_loop.OpenGoalPlanner`).
  It reads the page's elements and what the page says, acts one asked move at a time, and
  answers by quoting the page. **An answer is shown only if the page says it word for word**, and
  is the answer only when the person presses "Yes, that's it"; "No, keep looking" goes back to
  the model; the page must still say it before closing. 6 tests through the real loop.
- **Gemini first, Groq at once** on a rate limit, no connection, a timeout, a server error or a
  key refused (`llm.FallbackProvider`, `GROQ_API_KEY` in `.env`; 21 tests). The step says which
  worked it out, at every level: "Worked out with Groq."
- **AI first, then teach**: when the AI cannot, the stuck screen offers "Ask a helper to show me
  once" on that address. A site whose robots.txt says no — or will not say — is not used
  (`robots.py`, fail-closed; 9 tests).
- **A bot check, a CAPTCHA, a one-time code or a refusal stops any run before its next move**
  (`loop.blocked`), found live: timeanddate answered with "Just a moment…" and the model quoted it.
- **More words mark a press as a change** (apply, send, order, sign up, …); on a live site such a
  press still ends the run until phase 4.
- **Live, once each, free Gemini, no personal data** (EVALUATION.md, 2026-11-13): gov.uk "25 December
  Christmas Day" in 1 call, 11.7s; Wikipedia's featured article in 1 call, 9.1s; timeanddate wrong
  before the fix, stopped in 5.0s with 0 calls after it. Not yet: a goal that needs a search, Groq
  live, a run through the Electron window.
- **Contract**: `goal.answered` `not_allowed`, `step.presented.worked_out_by`,
  `help.requested.teach_site`; additive, pending Nahail and Aly.
- **Flagged**: the answer is quoted, not pointed at by id (the plan said `finish(element_id)`);
  every AI move is asked; the model now reads page text; fail-closed robots.txt; a "Security check"
  heading stops a run. See DECISIONS.md, *AI on any website, phase 2*.
- **The installer** (phase 7a) was built in its own session on `feat/infra-installer`: a 199.6 MB
  `SIMBA-Setup.exe`, by that session's report installed and run 3 times; **not merged**, waiting
  on Raham.

### Changed on 2026-11-13: any website, phase 1 — the list of websites, any address, Add a website — `feat/catalogue-any-site`

- **The advisor's direction of 12 November** (Ma'am Samia), approved by Raham on 13 November:
  SIMBA works on any website, deadline 19 November. Recorded in DECISIONS.md with the plan, its
  order and what is cut first. CLAUDE.md's *Current phase* says so; **for Nahail and Aly**.
- **The websites are data** (`data/catalogue.json`, 13 sites in 8 genres: travel, bills,
  education, government, health, shopping, look things up, practice sites). The person's own go
  to `data/catalogue.local.json`, never committed, and go with "Forget me". A taught routine is
  listed on the website it was taught on (`backend/orchestrator/catalogue.py`, 33 tests).
- **The home screen lists them on the left**, by genre, scrolling inside itself, with "Add a
  website" at its foot. Choosing one puts what SIMBA can do there in the middle, each with how
  ("I know this one", "I'll work it out", "A helper showed me") and "Show me a task here" for a
  helper. A box beside the box to ask in takes any website's address. The three built-in tasks
  stay, as "Ready to go", until a website is chosen. Fits at 100%, 125% and 150%
  (`frontend/test_sites.py`, 21 tests).
- **A goal on a website with no plan is answered "not yet"** until phase 2, with "Ask a helper to
  show me once" opening Show me once on that address. A built-in plan runs only on its own site;
  an address written in the goal counts (`backend/orchestrator/test_any_site.py`, 14 tests).
- **Contract**: `history.offered.sites` and `.genres`, `task.start.site`, `goal.answered` `not_yet`
  and `.site`, `site.add`, error `SITE_NOT_ADDED`; additive, pending Nahail and Aly. The mock plays
  them all.
- **Measured** (EVALUATION.md, 2026-11-12): 20 live sites screened read-only, all HTTP 200, 2.2s to
  11.9s; Daraz's robots.txt disallows its cart and checkout. The AI providers' free tiers, dated.
- **Found and fixed on the way**: `data/tiles.json` was not in `.gitignore`; the reply to "book a
  flight" scrolled at 100% and 150% with a new sentence, now a lead-in of the same height; the
  Add a website screen scrolled at 125% and 150% stacked, now one row of three boxes.
- **Flagged**: the added list is not encrypted; the three built-in tiles kept; no way to take an
  added website off in the app yet. See DECISIONS.md, *Any website, phase 1*.

### Changed on 2026-11-11 (evening): the dropped station press, looked for — `fix/teach-list-choice`

- **Open, cause not found.** Teaching the train search sometimes keeps neither station chosen
  from the list (`test_routine_lists.py`, 7 tests failing together): 4 of 9 runs in one hour,
  then 0 of 55, under full CPU load too, and before the last change to `teach.py` too
  (EVALUATION.md, 2026-11-11e).
- **The cause is still open.** No fix was made: none could be tested against a failure that
  would not come back.
- **What the new log line will tell us.** `teach.py` now writes "teaching: a press at (x, y)
  not kept: nothing to press there (N options on the page)" whenever it lets a press through
  without keeping it. When the stations go missing again: **the line present** means the press
  reached the recorder and perception found nothing at that point, with how many list options
  it did see; **the line absent** means the press never reached the recorder at all. Nothing
  kept changes.
- **It writes nothing typed or secret**: two whole numbers and a count. The point comes from
  the page, so it is read as numbers and anything else is written as -1; the message holds
  only `%d` (`backend/orchestrator/test_teach_log.py`, 14 tests).
- **Backend half**: 1406 passed, 0 failed, 9 skipped in 1880s, on mains, at `551664c`; the line
  written 0 times. **Merged into `main` on Raham's decision** (EVALUATION.md, 2026-11-11f).

### Changed on 2026-11-11 (later): starter tasks, Teach a task in DEMO.md, the clips again — `docs/demo-show-me-once`

- **Two starter tasks in `demo/starters/`**, made by teaching each once through the real overlay
  and pressing "Save to a file", never written by hand (`python -m tools.starter_tasks make`):
  "My bill" on the billing copy (the reference asked each time) and "Train times" on the
  railways copy (From, To and the day asked each time). **Each added with "Add one from a file"
  and run from its tile: 5 of 5 each** (EVALUATION.md, 2026-11-11c). Nothing loads them by
  itself; how routines are stored is unchanged.
- **DEMO.md**: a three-minute "Teach a task" at 4:40 — the bill taught on the billing copy,
  "Ask each time" for the reference, Finish, the amount pointed at and named, run from its new
  picture tile, the proof — and its fallback, the starter file. The rest walked on the copies
  and brought up to date: the stations under the From box, "Book" in the stages, the journey
  line, "What are you doing?" showing the whole page, "Not now" on every keep offer. Seven new
  rows in "If something fails". Now eight minutes, or five without teaching.
- **Seven clips recorded again**, among them a new `teach` (79s): the overlay's own picture, and
  while the bar is up the SIMBA window's site view under it (`demo/README.md`).
- **Suite**: backend 1385 passed and **7 failed**, all in `test_routine_lists.py` (one teaching of the
  train search shared by 7 tests; at failure neither station press was kept); on its own it
  failed 2 of 4 runs, then 0 of 20 of its first test. Frontend 714 passed and 1 failed
  (`test_after_the_guard.py`, 100%), 5 of 5 on its own. Host fit test 3 of 3. Held back,
  then **merged into `main` on Raham's decision**; the teaching failure goes to
  `fix/teach-list-choice` (EVALUATION.md, 2026-11-11d).
- **Flagged**: nothing says a file was added; the read-back names the bill's answer
  "P/WITHIN"; two tiles can be called "My bill"; `record_demo` could keep its window shown.
  See DECISIONS.md.

### Changed on 2026-11-11: the host fit test's random failure, found — `fix/host-fit-flake`

- **The cause**: the host's window was **minimised from outside the test** while it ran. A
  minimised window gets 0 to 1 animation frames a second, and Playwright's "stable" check waits
  on frames, so a press on Start waited its 30s. Caught in a real run (the window said
  `minimised` at both failures), reproduced (21 and 18 of 40 presses failed with the window
  minimised, 0 of 180 with it covered but shown), and gone with the fix (0 of 40 with 34
  restores). Not an entrance animation, a layout shift, the press guard or the fitting.
- **Fixed in the test, not the app** (`tools/evaluation/display_fit_run.py`): it shows its own
  window again without taking focus whenever it is minimised, and says so in its result. No
  retry, no longer timeout. A person is not affected: nobody presses a minimised window, and
  the backend's window watch already handles one.
- **Proof**: five runs in a row after `npm run build`, on mains: **15 of 15**, with the window
  minimised from outside 7 times (EVALUATION.md, 2026-11-11).
- **Suite**: backend 1386 passed; frontend 714 passed and **1 failed**, a timing assertion
  (`test_calm.py`, 154ms over 150ms) that passed 5 of 5 on its own; host fit test 3 of 3
  (EVALUATION.md, 2026-11-11b). Held back at first, as the task said;
  **merged into `main` on Raham's decision**, the one failure being that timing assertion.
- **Open**: what minimises the window; the site view's captures at 10 to 13 of 20 at 100% and
  125%, against 20 of 20 in CLAUDE.md.

### Changed on 2026-11-10 (later): picture tiles and a journey line — `feat/interface-look`

- **A follow-on to Teach a task, after the freeze, by Raham's decision** (DECISIONS.md, *Picture
  tiles and a journey line go in after the feature freeze*). How the overlay looks; nothing it
  does, and nothing in the backend or the contract.
- **Every home screen tile wears a picture on its own calm colour**: a train, a bill, a book, or
  a globe for anything else. Built-in tiles by what they are; kept and taught tiles by their
  name (`frontend/src/pictures.ts`). Each picture at least 6.25:1 on its pale square in all
  four themes; the words unchanged. A taught tile's mark is a badge on its picture's corner.
- **The checklist is a journey line**: done dots filled, the one being done larger with "Doing
  this now", those to come empty. Still a list with the current step marked. At the simplest
  level only the move being done and "Then N more things."; levels 1 and 2 as before. The dot
  grows in once; not under reduced motion.
- **Found on the way**: the fullest home screen with names long enough to wrap already scrolled
  on `main`, by 19px at 100% and 14px at 150%. It fits at every size now (EVALUATION.md,
  2026-11-10c).
- **Suite**: backend 1386 and frontend 715 passed, 0 failed; **the host fit test failed at 125%**
  on the known intermittent press on Start, and passed on its own re-run (EVALUATION.md,
  2026-11-10d). Held back at first, as the task said; **merged into `main` on Raham's decision**,
  the only failure being that known intermittent one, as on 2026-11-10b.
- **Flagged**: the level-3 count; the replies' pictures changing too; "What are you doing?" not
  on the checklist; kept tiles pictured by name, not by flow. See DECISIONS.md.

### Changed on 2026-11-10: Teach a task, and undo on the bar — `feat/interface-teach-entry`

- **A follow-on to Show me once, after the freeze, by Raham's decision** (DECISIONS.md, *"Teach a
  task" and undo go in after the feature freeze*). A way in for helpers on the home screen, and a
  bar that shows what it has learned and can take the last thing back.
- **"Teach a task"** opens "Show me a task once", with "For a helper, like a carer or a teacher."
  under it. It is in the window's top right corner across from the logo, **not at the bottom as
  the task said**: measured, a row under the settings put the box off the bottom by 73px at 150%,
  and a row fixed at the window's bottom sat on the settings row by 29px (EVALUATION.md,
  2026-11-10). The settings entry stays. The fit tests, headless and in the host, hold it above
  the greeting at every size. **Aly to say whether the corner is right.**
- **The bar lists what it has kept**, newest last, in a few words each ("Typed in Reference
  No.", "Pressed Check Bill."), never a typed value, a password as "Typed a password." and
  nothing more; the last few and "N more before these." when there are more than fit. The bar is
  160px tall, from 96.
- **Undo last thing.** A typed value comes off the list and out of its box. A press that moved
  the website to another page takes the website back and comes off only once the page is really
  the one it was pressed on, with what the list says was typed there in its boxes again. When it
  cannot be (the page cannot be reached by going back; a list choice, a day or a password was
  made there) the bar says so, nothing is let through, and **Start again** is offered in place of
  Undo and Finish. Tests first: the bill taught, the search undone and made again, kept, and run
  from its tile: **5 of 5**, 2 presses, 0 model calls, the routine step for step stage 1's
  (EVALUATION.md, 2026-11-10).
- **Contract**: `teach.watching.kept` and `start_again`, and `teach.answer` `undo` and
  `restart`; additive, pending Nahail and Aly (CONTRACT.md).
- **Flagged for review**: the corner; the bar's height; a page with a list choice, a day or a
  password can only be started again; a press that stayed on its page is taken off the list
  and the page left as it is. See DECISIONS.md, *Teach a task and undo: what was settled along
  the way*.

### Changed on 2026-11-05: the visual retrain — `eval/retrain-visual`

- **Set 3 is in, and the visual features are not better.** 37 responses, 23 usable raters (10, 5
  and 8; 14 on a phone dropped). Old, new and the five alone on the same 63 pages and folds: error
  0.528, 0.524 and 0.513, no gain told from nothing; on the 15 Pakistani pages no arm beats knowing
  their average (held-out R² −0.02 to 0.06). The gate fails five of six, **so the old model stays
  live, `data/estimator.json` unchanged, and the loop was not touched** (EVALUATION.md, 2026-11-05).
- **Still under the floor, on Set 2 alone**: 21 compared pages have 5 ratings. The one new Set 2
  response was on a phone. Three more usable Set 2 raters is still what fixes it.
- **People have now rated 15 of the index's sites**, and the live model reads them a third of a
  point calmer than people do (error 0.61, order kept 0.28). Mostly calm, as it said; not in its
  order. Its top ten on a second read are 2026-11-02b's, in the same order.
- **New**: `train_visual --min-ratings`, `--charts` (`visual_charts.py`, SVG), and the index ranked
  by the model the gate keeps (`rescore_index --by`). Charts in `.scratch/retrain-visual/`.
- **Flagged**: refitting the live nine on Sets 1 to 3; the conditions block naming a language
  model on runs that call none. See the task report and DECISIONS.md.

### Changed on 2026-11-04 (evening): Show me once, fixes — `fix/show-me-once`

- **The train is the person's choice.** A press that is one of a column, one per row of the
  results, is kept without the row's name; when it runs the person is asked "Which train?" from
  the page's own rows, and that train is booked. Ten runs on two routes, half of them a route
  with no 7UP: 10 of 10 booked the train chosen on the route asked for (EVALUATION.md,
  2026-11-04c).
- **One final screen per booking**: the link that only opens the form runs as a checklist line;
  `loop.only_opens` believes that only for a real link to another page of our copy.
- **The final screen shows what, how much and when** as the page states them: Train, From, To,
  Date, Departs, Passenger, Class, Fare, as the built-in booking's. 6 presses, 0 model calls.
- Stage 2's three flagged items are settled by these; a routine file gains three optional keys
  (CONTRACT.md, `routine.import`).
- **Merged into `main` on 2026-11-05**, after the host fit test passed 3 of 3 (580s) on a re-run.
  It had failed at 100% twice, at a different point each time, with nothing it uses changed. The
  re-run had about as little memory available (959 MB) as the second failure, so memory alone does
  not explain those failures. **Open:** the host fit test may be intermittent at 100%. Seen again
  on 2026-11-10 at 150%, the same press on Start at the sign-in screen, gone on re-run
  (EVALUATION.md, 2026-11-10b): **intermittent, at any scale.** And again that evening at 125%,
  on the way to an ending (2026-11-10d): four failures in a week, each a press on Start that
  waits for the button to be stable, each gone on re-run. It now decides whether a branch merges.
  **Found on 2026-11-11**: the window minimised from outside mid-run; the test now shows it
  again (see 2026-11-11 above).

### Changed on 2026-11-04 (later): Show me once, stage 2 — `feat/show-me-once`

- **List choices and calendar days** a helper says change are the person's to give: asked from
  the site's own list and as a journey's day is asked, then typed, chosen, and the calendar
  moved to the month. The page must hold the person's station and day the moment each is chosen.
- **Booking on the railways copy**: 10 of 10, 6 presses (four questions, two final screens), 0
  model calls. **Trains on the live site, read only**: taught once, 2 of 2, 3 presses, 0 model
  calls; robots.txt checked first (EVALUATION.md, 2026-11-04b).
- **Walked in the real window** on the railways copy: the day asked about on the bar, and another
  journey run on a typed day, searched exactly as asked.
- **Flagged**: a routine's final screen names the button only; a booking meets two final screens;
  a press whose label holds data (a train's number) ties the routine to it.

### Changed on 2026-11-04: Show me once, stage 1 — `feat/show-me-once`

- **One feature after the freeze, by Raham's decision** (DECISIONS.md, with its reason and
  cost): a helper does a task once on the real site while SIMBA watches, and the person runs it
  from a tile, with no model.
- **Stage 1, the bill on the billing copy, end to end**: teaching mode in the settings, the bar,
  recording by perception's role and label, the same-or-ask question, the answer pointed at, the
  read-back, the name, a tile, export and import, and running it with the checklist, every move
  checked and the proof. 10 of 10 runs right, 2 presses, 0 model calls; on the copy changed after
  teaching, an honest stop that names what is missing (EVALUATION.md, 2026-11-04).
- **Walked in the real window** at 100% and 150%: taught in 7 presses, run in 3, captures in
  `.scratch/show-me-once/`.
- **Safety**: teaching only reads on a live site (a press that would book, pay, register or
  submit is held and never made), a card box stops it, a password is never read; on our copies a
  changing press is kept and runs behind the final screen.
- **Contract**: six new message types and three optional fields, additive, pending Nahail and
  Aly (CONTRACT.md, *Show me once*).
- **Flagged for review**: see the end of this entry in the task report, and DECISIONS.md, *Show
  me once, stage 1: what was settled along the way*.

### Changed on 2026-11-03: `eval/visual-features` checked and merged into `main`

- **The suite**: 1907 passed, 12 skipped, 0 failed (backend 1268 in 1421s, frontend 639 in
  1421s), on mains, with 0.7 GB free at the start.
- **The host fit test failed 0 of 3, on its own check**: `display_fit_run` read a logo's name
  up to its last `-`, and the rebuild's hash for the dark small logo, `D3-JexYj`, held one. It
  now cuts Vite's eight characters; re-run 3 of 3 (561s). **Aly to review** (DECISIONS.md).

### Changed on 2026-11-02 (visual features) — `eval/visual-features`

- **The blindness is measured.** Five first-screen features (`visual_features.py`) on 48 of the
  50 rated pages and all 35 sites. Median `image_area` 0.70 on the sites against 0.006 on public
  rated pages, and 33 of 35 past any public page rated. The two left out now disallow us in
  robots.txt (EVALUATION.md, 2026-11-02c).
- **Set 3 is ready to send, and has no answers.** 20 pictures, about 3-4 minutes: `makeFormSet3`,
  and every step in `tools/rating/form/README.md`, section 7.
- **The comparison is built and cannot run yet.** `python -m backend.estimator.train_visual`
  refuses today: 186 more ratings, at least 3 more Set 2 raters and 8 more Set 3 raters.
- **So there is no new model, and the old one stays live.** `data/estimator.json` is unchanged.
  A preview on Sets 1 and 2 got worse with the new features (R² 0.58 to 0.42), as pages with
  almost no pictures would make it: that is no verdict either way.
- **Blocked on people**: raters for Set 3, and three more for Set 2.
- **Open, for all three owners**: a pass at the gate does not go live, because the app measures
  only the nine. See DECISIONS.md, *What the visual features can and cannot be*.
- **Flagged, for Nahail**: `first_screen_text` is nearly `text_density` (r = 0.98); no still can
  show `motion`; and `capture.py` and `collect_corpus.py` do not ask robots.txt.

### Changed on 2026-11-02 (last): the overwhelm index — `eval/overwhelm-index`

- **The trained model on 42 Pakistani public sites**, read once each, read-only:
  `tools/evaluation/overwhelm_index.py`, 55 tests. 35 scored, 6 skipped (5 of them 403s on
  robots.txt), 1 failed.
- **It calls them calm, and that should not be believed yet.** 34 of 35 are below the
  average rated page, and none is heavy, against 7 of the 21 public pages people rated. The
  pictures are busy. The model counts text and these pages put theirs in images: median
  density 0.38 against 0.91. A limit of the model, found by using it on pages unlike those it
  learned from (EVALUATION.md, 2026-11-02b).
- **Open, for Nahail: nothing tests that reading.** People rating ten or so of these pictures
  would. Pictures of text may need a feature of their own, which is past the freeze.
- **Not re-run**: the whole suite, since this branch only adds a script and its tests.

### Changed on 2026-11-02 (later): the opening rewritten — `docs/tidy`

Documents only, so the suite was not re-run. HANDOVER.md's opening is a dated list,
README.md opens with five lines for a stranger, and ARCHITECTURE.md's stages are
corrected, with what had drifted listed at its end. Fifteen stale items in this
file's module sections are corrected, most struck through beside what replaced them,
and three superseded decisions now say so. Flagged, not fixed, because they are not these
documents: `data/tiles.json` is not in `.gitignore`; CLAUDE.md's *Current phase* is
October's; and CLAUDE.md and README.md say the estimator "fuses", and put the
credential vault in `frontend/`.

The section above was rewritten to say what is true today. Everything it said until now
is here, in its own words and its old order, each paragraph under a line saying what
became of it. Nothing below that line was edited.

*Superseded: long past a skeleton. See the opening.*

The walking skeleton runs end to end on three flows — three replicas we wrote,
and one live public site.

*Still true on 2026-11-02; said more shortly in the opening.*

**The first page of a task is judged from people's ratings now** (2026-10-30).
A ridge regression on nine page features, trained on 15 raters' answers to "How
overwhelming does this page feel?", replaces the rules' guess at a heavy page.
It beats predicting the mean (R² 0.49 against −0.11, off by 0.48 of a point
against 0.77) and it beats the rules, which caught 2 of the 8 pages raters put at
"Very" or more, against 6 of 8 held out. **Raters agree weakly** (alpha 0.318),
and the model was trained **under the study's floor**: 22 pages have 5 ratings,
not 8, because Set 2 has 5 usable raters. Three more fix that, and retraining
is one command (EVALUATION.md, 2026-10-30 to 2026-10-30c).

*Still true on 2026-11-02; said more shortly in the opening.*

**Every flow runs on the person's own details now, and asks for what they did
not say** (2026-09-30). Until today a goal was a label: "trains to Rawalpindi
tomorrow" searched Lahore Cantt to Karachi Cantt on the 15th of next month,
because that is what the plan said, and the closing screen showed real trains
for a journey nobody had asked about. The goal is read for what it states, the
rest is asked for one question at a time, and the run is judged against what
the person said — so a search for another route or another day fails rather
than completes. Checked live six times through the Electron host: "trains to
Rawalpindi tomorrow" asked **where from** and nothing else, `Lahore` brought
back the site's own `Lahore Jn.` and `Lahore Cantt`, and the station pressed is
the one the live site searched — three trains back for Lahore Cantt to
Rawalpindi on the 1st of October, all three on the closing screen
(EVALUATION.md, 2026-09-30).

*Still true as a record of that run. Not re-run since.*

**An LLM run has finished a live task correctly, for the first time**
(EVALUATION.md, 2026-09-17f). Railways, through the real Electron window, 8
model calls, $0.000847: both stations committed, the calendar navigated to
October, the 15th picked, and the search sent for `2026-10-15`. The run
before it, earlier the same day, did the same and was stopped by durable
verification on a date the page had only reformatted (2026-09-17b); a value
matching the task's declared `About.holds` is now accepted, and that is the
difference between the two runs.

*Superseded in part: since 2026-10-14 results are tickets, five at 100% and three in a short window, and past that a count.*

**A closing screen now shows the answer, and it shows all of it.** The live
results' heading strip was extracted as a table of its own, so nothing paired
`Train No.` with a train; joining them fixed it (2026-09-17i), and on
2026-09-18 a finding carries *every* value for a label rather than the first,
so a two-train search reads `2DN, 14DN` (2026-09-18b). Since 2026-10-05 it
shows the first six and counts the rest, so that the screen fits.

*Still true as of its date. The host has laid pages out at 1280px since 2026-09-30.*

**The perception figures are confirmed in the environment that runs them.**
Every figure in EVALUATION.md before today was measured headless; the
scrollbar-spacer defect existed only in the Electron host. All three sites
were re-read both ways on 2026-09-18 and **no serialized figure differs** —
though the host's raw markup does still carry the spacer, so it was a standing
difference and not a bad day on the live site (2026-09-18c).

*Still true. Its finding stands in HANDOVER.md, section 4.*

**A published benchmark figure does not reproduce, by 2x, and the cause is
the machine.** The hardcoded plan's 5.9s from 2026-09-06 re-runs at 3.0s on
that very commit — and at 3.93s and 6.85s the same day on the same tree
(2026-09-17h). Code and venv were ruled out; what is left is the environment.
Steps and model calls are now the primary metrics, wall clock secondary with
its range (DECISIONS.md). Every conclusion in EVALUATION.md that rested on a
time difference has been audited: none is withdrawn, one now stands on its
mechanism rather than its seconds.

*Superseded in part: since 2026-10-30 the trained model judges the first page. What a person does in a step is still read by these rules.*

**The level adapts in a real run now, by provisional rules** (2026-09-25).
A heavy first page starts at level 3; a long pause, a wandering pointer or a
help press folds the step on screen one level simpler; two calm steps bring
it back; a lock holds. Checked live on billing through the Electron host:
folded at 8.0s (pointer) and 18.3s (still), came back on the ending, lock
held across two tasks (EVALUATION.md, 2026-09-25). The rules are hand-written
guesses standing in for the estimator, not the estimator.

*Superseded: "No score, no weights" ended on 2026-10-30 for the page side, and the rules have read both channels since 2026-09-25.*

**Both channels exist now, and until 2026-09-25 nothing read either.** Channel A is the
page: nine raw features per step. Channel B is the person: hesitation, cursor
path ratio, backtracks, re-reads and help presses, sent by the overlay on
every step response and on a 3s timer while a step waits — `telemetry` had
been in CONTRACT.md since 2026-09-04 with no sender. Every sample is written
beside the page features of the step it belongs to, in `data/steps.jsonl`,
which is **not committed** because it carries the goals a person typed
(2026-09-20c). No score, no weights, no user data collected yet.

*Still true. `MIN_COVERAGE` has been 0.27 since 2026-09-30.*

**Bounds are CSS pixels everywhere.** `snapshot.parse` converts on the way in,
so overlays, interactivity, content and the estimator all read the same units
as the frozen viewport. Every recorded perception figure was re-measured in
both environments afterwards and **not one moved** — but `MIN_COVERAGE = 0.30`
has been behaving as **0.133 in the host** since the rule existed, because a
box 1.5x too large covers 2.25x the area. The registration modal read a
coverage of **2.220** before the fix and 0.986 after (2026-09-20).

*Superseded: on 2026-10-30 for the page, which has a score and weights from people's ratings. Nothing about a person is measured by a model yet. The corpus has been 50 pages since 2026-09-21.*

**The estimator measures nothing about a person yet.**
`backend/estimator/page_features.py` reads nine raw features off one page
read — counts, a density, a depth, a dead-link ratio and a Flesch-Kincaid
grade — with **no score, no weights and no normalisation**, because those need
a corpus to calibrate against. `data/corpus.json` is the first one: 20 public
pages, read in both environments, 0 failures. **Three of the nine features
cannot tell those pages apart** and are flagged as such (2026-09-19b).

*Superseded in part: past five tickets, or three in a short window, the rest are counted.*

**A closing screen shows every result now, checked on the live site.** A
finding carries both the one line the step screen shows and the list the
ending shows; a two-train search put both trains and both journey times on the
screen, and the site view confirmed nothing was missing (2026-09-19).

*Still true. Its finding stands in HANDOVER.md, section 4.*

**The project's headline perception finding is smaller than it read.**
"What perception emits decides what a planner can use" is split in two: emitting
what the input does not contain (occlusion, date qualifiers — 10/10 runs, and
a distinction no prompt could supply) holds; moving words the prompt already
carries above the element list is **falsified as stated** at 0 of 8 runs
(EVALUATION.md, 2026-09-18).

*Still true as history: fixed on 2026-09-17, and tested since.*

**Every ending reached from a step was unpressable** — found and fixed on
2026-09-17, present since at least `cc4704f`. After any step, an invisible
leftover of the step screen covered the ending's buttons (EVALUATION.md,
2026-09-17c).

*Superseded: it completed the live flow again on 2026-09-18, 5 of 5 steps (EVALUATION.md, 2026-09-17i).*

The hardcoded plan last completed the live flow on 2026-09-09 (54s). Not
re-run since; the live page's structure was unchanged when re-read on
2026-09-17.

*Still true.*

What the system cannot do is trust its own result: the DOM is not the
application's state (EVALUATION.md).

### Changed on 2026-11-02: the brand — `feat/brand`, under the freeze

- **The logo kit is in `assets/brand/`, as supplied.** The window has the app icon and
  the title `simba`; README.md opens with the horizontal logo. The taskbar itself was
  not seen, since that takes a desktop capture: Windows was given the icon, read back
  at 24px and 48px, and the title bar shows it.
- **The stacked logo shows while SIMBA opens**, then fades to the home screen; nothing
  under reduced motion. It waits for the backend's first message, 15s at most, and was
  up 7.8s and 9.8s on two real starts. **A connection change came with it**: the
  launchers start the window first, so the first attempt failed and nothing tried again.
  While the logo is up it does, so a person's own tiles are now on the home screen on a
  real start, which they were not until a first task had ended.
- **A small horizontal logo on the home screen and no other**, in the corner, touching
  nothing on the fullest home screen at any scale, in either theme. The shape stays the
  presence mark.
- **Two logos are not the kit's files**: the dark ones sat in a visible box, and the
  tagline was 4px in the corner. `assets/brand/derived/` has the same drawings without
  them, held to that by a test (DECISIONS.md, *The brand*; EVALUATION.md, 2026-11-02).
- **The suite**: 1712 passed, 12 skipped, 0 failed (backend 1073 in 981s, frontend 639
  in 1420s); the host fit test 3/3 (579s), on mains.
- **Open, for Raham: the backend's first message comes 3.8s to 5.8s after the socket
  opens**, on a real start. The logo now covers it, so nobody sees it. The cause is not
  known; `past_goals` and the health check are not it.
- **Open: one host fit run stopped on a press at 125% and 150%**, with no frames as the
  likeliest reading and nothing to show it, and the next run passed. The fit run now
  says whether frames are arriving when that happens.
- **Open: under reduced motion a real start still offers no tiles** until a first task
  has ended, because there is no logo to wait behind. Retrying on the home screen would
  need the attempt to stand aside for a press.
- **Aly to review** `Brand.tsx` and its place in `App.tsx`.

### Changed on 2026-11-01: after the training — `fix/after-training`, under the freeze

- **The guard's move lasts one screen.** After the overflow guard dropped a step to
  fit, every later step stayed at the guard's level unless a lock was on, so a heavy
  task ran at the densest level from the sign-in on. The next step now goes back to
  the level it came from, on both sides, with nothing sent. In the real window at
  150% and forced 100%, registration went 3, 1 for the sign-in, 3 for the next
  question, nothing past the window, and the backend's row agreed. At 1266x606 the
  next question goes back to 3, does not fit, and takes its own hop with the notice
  (EVALUATION.md, 2026-11-01b; **Aly and Nahail to review**, DECISIONS.md).
- **`billing.webm` and `adapt.webm` re-recorded**, stills checked. Billing opens at
  level 3; adapt needs `SIMBA_PAGE_MODEL=0` and folds at 5.3s. The other four clips
  were not. DEMO.md says how to make both.
- **The figures with and without raters 5007 and 5013, side by side**
  (EVALUATION.md, 2026-11-01). Alpha 0.318 to 0.447, R² 0.572 to 0.621, and the heavy
  call differs on at most 1 of 50 pages. Both raters stay.
- **The suite**: 1665 passed, 12 skipped, 0 failed (backend 1073 in 1013s, frontend
  592 in 1327s); the host fit test 3/3 (515s). **Not all on mains**: mains was lost
  about 07:59, so the end of the frontend half and all of the host test ran on
  battery, which Raham accepted for this bug fix. Merged into `main` and pushed.

### Changed on 2026-10-30: the estimator, trained on people's ratings — `feat/estimator-trained`

- **Ratings are in.** 24 responses, 9 dropped for being on a phone: **15 usable
  raters**, 10 in Set 1 and 5 in Set 2. 450 rows. 22 pages have 5 ratings, 22
  have 10, the six anchors 15.
- **Under the floor, and saying so.** `train.py` refused, as it should. Trained
  on all 50 pages with a new `--min-ratings 5`, which is written into the model
  and names the 22 pages. The default still refuses. Measured: fitted to the 28
  pages at the floor alone, the error on those pages is 0.477; with the 22 added
  it is 0.412, so the thinner pages help (DECISIONS.md, *The estimator is trained
  under the floor*).
- **Agreement is weak, and it is a result.** Alpha 0.318 (Set 1 0.284, Set 2
  0.357). People are far more consistent with themselves (repeats correlate
  0.803, 93% within one answer) than with each other. Rater 5007 runs against
  everyone (−0.58), 5013 alongside no one (0.10); both kept, since no exclusion
  rule was set beforehand. The two sets rate the anchors alike (0.02 apart, p =
  1.000, on five raters a side at best).
- **The model is worth something and has a ceiling.** 5-fold R² 0.491 ± 0.240
  (folds 0.06 to 0.72), error 0.480; over 40 shuffles of the folds 0.572, error
  0.498. The page means' own reliability is 0.779, about the most any model could
  reach. `text_density` carries most of it, then `links`, then a negative
  `max_depth`; `overlays`, `reading_grade` and `inferred` carry nothing.
- **Against the rules**: agree on 36 of 50 pages; of the 14 they differ on, raters
  side with the model on 11. Rank correlation with the ratings 0.778 against
  0.492. On heavy pages, held out: precision 0.49 and recall 0.75 against 0.20
  and 0.25. The rules' count of covering pop-ups carried no weight with raters.
- **In SIMBA**: `backend/estimator/page_model.py` reads `data/estimator.json`,
  features in, a score and level out, cut points **2.45 and 2.90**, chosen on
  held-out scores (held-out kappa 0.691). A task starts at the simpler of the
  page's level and the person's own; a page never brings more detail than they
  chose. Live behaviour and a lock work as before. No model, an unreadable one
  or `SIMBA_PAGE_MODEL=0`: the rules judge the page. The health check says
  which. Every decision row says who judged the page and what the rules would
  have said. `load.updated` is unchanged: no contract change.
- **Retraining is one command**: `python -m tools.rating.retrain` (RUNNING.md).
  116s.
- **Each page's score and reasons in plain words**: `data/estimator_pages.json`,
  and EVALUATION.md, 2026-10-30b. Rated means are not committed.
- **Found and fixed**: from level 3 the sign-in screen ran 60px to 86px past the
  window at 100% and 150%, because the guard's one hop went to level 2. It now
  goes to level 1 (`levels.ts`; **Aly to review**).
- **Behaviour that changed**: billing and registration now start at level 3, and
  so have nowhere to fold. DEMO.md and `demo/README.md` say what to do. The
  `adapt` clip needs `SIMBA_PAGE_MODEL=0` to re-record.
- **Needs the other owners**: DECISIONS.md, 2026-10-30, six entries; HANDOVER.md,
  *For Nahail (2026-10-30)*.
- **The suite, on mains**: 1644 passed, 12 skipped, 0 failed (backend 1062 in 964s,
  frontend 582 in 1261s); the host fit test 3/3 (453s). Merged into `main` and
  pushed.

### Changed on 2026-10-23 (later): two sets of 30 — `feat/rating-sets`

- **The rating forms are 30 pictures, not 55**, online and in person: the 50
  pages split into Set 1 and Set 2, 25 each, balanced on the nine features
  (worst feature's mean rank 0.023 apart; random halvings have a median of
  0.133), each set showing three anchor pages of the other and two repeats.
  The A/B reverse-order forms are gone. In person, odd rater numbers rate Set
  1 and even Set 2 (DECISIONS.md, *Two sets of 30*).
- **One fully labelled question**: "How overwhelming does this page feel?" —
  Not at all / A little / Somewhat / Very / Extremely, 1–5. Two worked
  examples first (GOV.UK's bank holidays, Not at all; Newegg under a pop-up,
  Very), neither among the 50 (`python -m tools.rating.examples`). "About 5-7
  minutes" at the top and a progress bar, on both. The 5-7 minutes is an
  estimate; nobody has filled in a form yet.
- **Training needs 8 ratings on every page**, not 10 raters overall, and when
  it refuses it says how many more ratings, and raters of each set, are
  needed; the converter says the same after every run. That is at least 16
  usable raters, 8 per set. Agreement works on the incomplete table (alpha
  overall and per set; each rater against the others on their own pages), and
  the six anchors check the two groups rate alike (EVALUATION.md, 2026-10-23b).
- **Tests**: rating and training 101 passed (was 75); `make_form.gs` run
  against stand-ins for Google's services, not in Google: 98 items per form,
  was 171.
- **Still no ratings.** Neither form has been made in Google.

### Changed on 2026-10-23: `feat/personal` merged into `main`

- **Brought up to date with `main`** (the two rating-form branches); only
  STATUS, DECISIONS and EVALUATION conflicted, every side kept.
- **The suite found a real defect on the branch**: the trace store's times
  tied on Windows (1996 of 1999 consecutive clock readings identical), so two
  goals saved in one tick came back from `recent` in either order, and the
  reset test failed in 60 runs of 200. Fixed — a tie moves on a microsecond —
  with a test that stops the clock outright; 0 of 200 after (EVALUATION.md,
  2026-10-23).
- **The suite, rerun on mains after the fix**: 1531 passed, 12 skipped, 0
  failed (backend 953 in 941s, frontend 578 in 1245s); the host fit test 3/3.
  Merged into `main` and pushed.
- **Still needs the other owners**: the contract additions from
  `feat/personal`, listed in HANDOVER.md, are now on `main`.

### Changed on 2026-10-22 (later): two rating forms — `feat/rating-two-orders`

- **Two forms, A and B**, B showing the pictures in reverse order, each repeat
  as far from its first showing in both (7 to 18 pictures). `make_form.gs` has
  `makeFormA` and `makeFormB`. `from_form.py` takes both CSVs, tells them
  apart by column order (or `A=`/`B=`), and records each rater's form. The
  repeat is the later showing in the rater's own form (DECISIONS.md, *Two
  forms*). The script was run against stand-ins for Google's services, not
  in Google (EVALUATION.md, 2026-10-22b).

### Changed on 2026-10-22: ratings collected online — `feat/rating-online`

- **Ratings can now be collected remotely, with a Google Form.**
  `python -m tools.rating.export_form` writes the 50 pictures and five repeats
  (P01–P55) and a mapping to `.scratch/rating-form/`, with `make_form.gs` to
  build the form and a README for the steps. `python -m tools.rating.from_form`
  turns the form's CSV into `data/ratings.jsonl` rows marked online. It drops
  phone, declined and incomplete answers, and counts the usable raters
  against `train.py`'s ten. One fixed order for every online rater;
  pictures seen at about half size; unsupervised (DECISIONS.md, EVALUATION.md
  2026-10-22).
- **Still no ratings.** The form has not been made in Google yet, so
  `make_form.gs` is untested.

### Changed on 2026-10-18: SIMBA made for the person — `feat/personal`, merged 2026-10-23

- **Getting to know you**: on first open, four short questions, each
  skippable — a name, which of three ways of showing a question feels
  comfortable (the real step at levels 1, 2 and 3), whether to show "Read
  this aloud", and ask-each or just-do-it. Kept in the overlay as the
  person's profile; the name greets them and never leaves it. The level goes
  with every task (`task.start.start_level`), and the rules start from it and
  come back to it instead of 2. "Change my settings" reopens it
  (EVALUATION.md, 2026-10-18).
- **Your own tiles**: a bill or a journey's closing screen offers once to keep
  it; kept, it is encrypted with the vault's key, names and all, and the
  overlay is told only its id, name and flow. Run by id, it asks only what
  changes. Up to three, first on the home screen above "Things I can help
  with"; renamed, moved and removed through `tile.change`, a new message
  (2026-10-18b).
- **The starting level is written down as its own signal** for the
  estimator, with a note for Nahail (2026-10-18c).
- **"Forget me and start again"** clears the profile and the tiles. The last
  goals asked are not cleared — flagged, with a recommendation (2026-10-18d).
- **Walked in the real window** as a brand-new person at 100%: welcome,
  the bill, kept as "My bill", run again from the tile without being asked
  the number (2026-10-18e).
- **Found on the way**: the backend's log lines had held the typed goal and
  its reference number since 2026-10-17; they now hold neither.
- **Needs the other owners**: `start_level`, `history.offered.tiles`,
  `task.completed.keep`, `task.start.tile` (additive, optional) and the new
  `tile.change` message — listed in HANDOVER.md.
- **The suite on this branch, on mains**: 1500 passed, 12 skipped, 0 failed
  (backend 928 in 859s, frontend 572 in 1190s); the host fit test 3/3, now
  with a new person's welcome and three tiles of their own in it.

### Changed on 2026-10-17 (last): final touches — `fix/final-touches`

- **A registration on our copy ends in practice words**, as a booking and a
  payment do: "Registered for CS-401 on the practice site." over the
  confirmation number, "This was a practice copy, so no real registration
  was made.", and the portal's caveat, kept (EVALUATION.md, 2026-10-17j).
- **Every dependency is pinned** to the versions the suite passes with: all
  48 Python packages in the two requirement files, exact versions in
  `package.json`, the lock for the rest; install with `pip install -r` and
  `npm ci` (RUNNING.md, *Installing the exact versions*). The first lock
  written was not in step, and `npm ci` on a fresh clone refused it: fixed.
- **A fresh clone runs the whole suite**: the first run there found 66 errors
  (no `.scratch/` folder — the conftest now makes it), a proof test this
  branch had left behind, and **a real press-guard bug**: a button that eased
  to rest could have its first press ignored, the gap the guard kept plus the
  press's own 1px nudge reading as a fresh move. Fixed; very likely the tile
  press seen once at 150%. Rerun: 901 + 528 passed, one failure in a new test,
  since fixed (2026-10-17k).
- **`demo/booking.webm` re-recorded** with the new ending, checked on its last
  frame; no other clip shows changed wording (2026-10-17l).
- **`feat/orchestrator-preview-capture` deleted** — superseded; it was never on
  GitHub. Three evaluation scripts only it held went with it (DECISIONS.md).
- **The suite before merging, on mains**: 1430 passed, 12 skipped, 0 failed
  (backend 902 in 952s, frontend 528 in 1036s); the host fit test 3/3 (415s).

### Changed on 2026-10-17 (later): stability — `fix/stability`, no new features

- **The 100% picture is fixed.** At a display scale of 100% (and 110%) a
  capture of an idle site view stalls until a second one is asked for.
  `browser.capture_site` asks again every 0.15s while it waits: 20/20 at
  100%, 110%, 125% and 150%, median ~0.35s; the proof and every preview use
  it. Why the scale matters inside Chromium is still not known
  (EVALUATION.md, 2026-10-17).
- **The false "I waited while the window was closed"** came from the demo
  recorder's run of 16 October: its overlay is a browser of its own, while
  the backend read the host's window, minimised and unwatched. The host's
  window now counts only when the task was started in it
  (`window.__simbaStarted`). A hidden window is still read as shown
  (2026-10-17b).
- **The registration's caveat** is the portal's whole meaning: "…until
  tuition and fees are paid, or a payment plan is in place." (2026-10-17c).
- **A booking or a payment on our copy** ends "Booked on the practice site."
  / "Paid on the practice site." over the number and "This was a practice
  copy, so no real ticket was booked and no money was taken." (2026-10-17d).
- **The slower backend suite is not the code, it is the battery**: the
  commit before the offer took 805s on 2026-10-16 and 1435s on battery on
  2026-10-17; this branch's backend half took 1537s on battery and 879s on
  mains the same day, with the same free memory. Every run now prints the
  power source, processor speed and free memory. A run kept open for an offer closes itself
  after 10 minutes, and the overlay takes the offer away (2026-10-17e).
- **Tile presses and a slow checklist at 150%: not reproduced** in 20 runs;
  the backend now logs every step, move and picture with times to
  `logs/backend.log`, and the host logs every press the guard saw (2026-10-17f).
- **The host fit test's 22-minute hang: found** — its overlay picture had no
  time limit and stalled at 100%, one run in twelve; now 20/20 (2026-10-17h).
- **A fresh clone**, set up from README and RUNNING alone, ran all three
  flows; README's way of proving the install was wrong and is fixed
  (2026-10-17g).
- **The suite before merging**: 1428 passed, 12 skipped, 0 failed (backend
  901 in 879s on mains, frontend 527 in 1059s); the host fit test 3/3. Three
  overlay tests that assumed Playwright acts within a fixed time were made
  independent of it; the press-guard pair failed the same way on `main`
  (EVALUATION.md, 2026-10-17i).

### Changed on 2026-10-17: offers as a button, the stop found, honest wording

On `feat/finish`, one commit per item, then **`feat/finish` merged into `main`**
with everything of 2026-10-16 (last).

- **No question after every answer.** On our replicas the closing screen
  has a quieter "Book one of these" / "Pay this bill" beside "Back to start";
  the run stays open for it (`task.completed.offer`). A goal that says book
  or pay goes straight on. "Which train?" is the booking's first question.
- **The unexplained stop, found.** Every press is logged (`pressGuard.ts`).
  40 walks before the fix: 22 ended "I've stopped" — a press aimed at the
  fading screen's "Tomorrow" landing on the arriving screen's "Stop this",
  which sat where "Tomorrow" had been. Fixed (a leaving screen takes no
  presses and keeps its own step) and guarded (a press on a button that
  moved or appeared in the last 500ms, or where another was, is ignored).
  40 walks after: 40 reached the trains (EVALUATION.md, 2026-10-16e).
- **"You're registered for CS-401. The portal says it isn't final until
  fees are paid."** in place of "That's done." beside the portal's caveat.
- **Replica benchmarks re-run** on the current flows: 50/50, no model
  (EVALUATION.md, 2026-10-16d), replacing the old registration numbers.
- **Demo clips re-recorded**, with a booking through its final screen;
  DEMO.md walks the new screens and paying a bill.
- **HANDOVER.md lists what Nahail and Aly must agree.**
- **Open, flagged:** see the report — chiefly the caveat's plain words
  dropping "tuition" and "payment plan"; "That's done." beside "no real
  ticket was booked"; at forced 100% the end-of-task still of the page
  sometimes fails, which cost the railways clip its proof until recorded at
  150%; a minimised-window wait seen once while recording.

### Changed on 2026-10-16 (last): SIMBA finishes the task, on our replicas

On `feat/finish`, from `main`; merged on 2026-10-17. One commit per item, and one
for what the real window found (EVALUATION.md, 2026-10-16c).

- **The final-step rule replaces "never execute an irreversible action"**
  (CLAUDE.md; Raham's request; **Nahail and Aly to be told**): a change
  happens only on a replica and only after a final screen — what will
  happen in plain words, what, how much and when as the page states them,
  do it / don't, no default, no timer. Held in the loop for every planner.
- **Trains**: after the results, on our replica, "Would you like to book
  one of these trains?"; then the name and class the form needs, the final
  screen, and "Booking Confirmed" quoted with booking number, train, date
  and seat.
- **Bill**: "Would you like to pay this bill?"; a pretend payment with no
  card; the receipt quoted.
- **Registration**: its register step is the same final screen, with the
  course's own row.
- **Live sites**: "I only looked up times. I don't book tickets or pay on
  the real site." and the one way to see the page; payment details are
  never typed anywhere.
- **Honest endings**: "That's done." only with the site's confirmation;
  "Don't" ends "I didn't do it. Nothing was changed."
- **Open, flagged:** the offer is made after every replica search and bill
  (one more press for someone who wanted only the answer); the first walk's
  unexplained stop; the recorded registration benchmarks predate the final
  screen; CONTRACT.md's `final` and the rule need the other two owners.

### Changed on 2026-10-16 (later): finishing proof, and merged

On `feat/proof`, one commit per item, then **merged into `main`** after a
clean full suite and host fit test (EVALUATION.md, 2026-10-16b).

- **The portal's caveat is quoted** under its confirmation, its sentence
  whole: "Registration is not final until tuition and fees are paid or a
  payment plan is in place" (`task.completed.caveat`, additive).
- **Cookies are a question**: "This site asks about cookies. Shall I say
  yes?" — Yes, No, and the way to stop. No leaves the banner and carries on.
- **A bill in plain words**: "Rs 14,382, due 15 September 2026". Checked and
  ringed by the page's own text.
- **One way to see the page**: "What are you doing?" during a task (close-up,
  whole page inside); "See it on the real page" at the end. "Show the real
  page" and the picture asked for with every step are gone.
- **"Back to start"**, one button, on every ending.
- **The host fit test** covers 25 endings and the sign-in screen at three
  scales. It found nine ticketed trains 179px below a 1280x800 window; the
  closing screen now gives up results until it fits.
- **Open, flagged:** "That's done." beside "not final until fees are paid";
  the sign-in screen still needs level 1 at 100% and 150%; Yes is the filled
  button on the cookie question.

### Changed on 2026-10-16: proof — the answer on the real page, and never more than was done

On `feat/proof`, from `main`, **not merged**. One commit per item.

- **"See it on the real page"** on every closing screen with an answer: a
  still of the page as the task closed, what was read ringed, close up. The
  page is read again before closing; if it now says something else, no answer
  is shown. No picture is said in plain words, never shown stale or empty.
- **Every closing screen ends with what was and was not done**: "I only
  looked up times. I did not book a ticket or pay for anything."
- **A change is "done" only with the site's own confirmation on the page**,
  quoted; otherwise "It isn't confirmed." The step that changes something is
  tried once.
- **Registration asks which course from the portal's own list**, after
  signing in; a course not offered is caught at the question.
- **"I couldn't get a picture just now"** instead of nothing.
- **Remembered goals in a few words**: "Bill ending 7890".
- **A person's bill ends on its results page** (it used to open the full
  bill, where its answer is not shown).
- **Fixed from walking the real window:** a list question's button waited for
  nothing; course codes title-cased; rings covering headings; a confirmation
  number broken at its hyphen; a live ticket widening the column in Electron.
- **Open, flagged:** see the report — chiefly the portal's "not final until
  fees are paid" next to "That's done"; the sign-in first screen needing level
  1 at 100% and 150%; headless fit checks missing Electron's wider text.

### Changed on 2026-10-15: review fixes, and merged

On `feat/interface-reveal`, one commit per item, then **merged into `main`**
with `feat/railways-ask` (already inside it).

- **Direction B, the deep teal, is the default**; A with `?palette=a`.
- **Trains arriving after midnight say so**: "00:50, next day", from the
  journey time; checked on the live site's rows.
- **Times** in tabular figures; **empty boxes** look ready (a light fill, a
  2px edge, a 3px ring with the cursor in them).
- **A question's main button** says what it does ("Use this station", "Use
  this day", "Use this number", "Use this course") and waits for an answer.
- **Pause** has a pause sign; **the checklist shows the lines still to come**
  (`StepPresented.coming`, additive and optional).
- **Home**: the box sits under the tiles, one group, centred.
- **No softened page behind a step**, and the light themes' glow lightens
  the top of the window rather than shading it.
- **Question headings** at full strength.
- **Sign-in**: keeping the password is a box to tick (Raham's choice; **Aly to
  be told**, DECISIONS.md); the screen now fits at every size.
- **Remembered goals that would look the same** say what tells them apart
  ("ending 7890").
- **A picture of the page never holds the person's answer**: taken beside
  the wait, dropped after 5s, cancelled on the answer.
- **For Nahail** (also in HANDOVER.md): fewer training rows per task, and
  `read_aloud` is a new telemetry signal.
- **Open, flagged:** "What are you doing?" pressed while a picture is late
  shows nothing for that press; a remembered goal at 150% reads "Find the…"
  before its tag; the stage row is 16px at level 2.

### Changed on 2026-10-14 (later): the person decides, SIMBA clicks; the opening; colour

On `feat/interface-reveal`, **not merged**. One commit per item.

- **Safe moves run as a checklist** once the person has decided: filling in,
  the calendar, searching, opening a page to read. Questions, cookies,
  signing in, registering, model-planned moves and the move after a failure
  still ask. "Ask me before each thing I do" keeps the old way. Trains: 9
  presses to 4. Nothing about the person is recorded on a checklist line
  (DECISIONS.md: **fewer training rows per task; Nahail to note**).
- **Named stages** replace "Step X of Y" (trains: From, To, Day, Search,
  Trains), fixed for the task.
- **Fixed from the last report:** the first question fits at level 2 at every
  size, and no notice shows on a task's first screen; a wrong answer's
  sentence goes once a good one is chosen; no automatic reveal; one thing at a
  time at the top of a step; results headed with the journey, each ticket
  with leaves, arrives and how long.
- **Read aloud is its own telemetry signal** (`read_aloud`); **Nahail to
  confirm** how the estimator uses it.
- **One presence mark**, the shape: still unless SIMBA is working, nothing
  moving when the window is away. Home screen at rest: 0.2% of one core in
  the real window (was 7.5%).
- **The home screen**: greeting by the time of day, three tiles with
  pictures, the whole window's height, an entrance once.
- **Two colour directions**, A (default) and B (`?palette=b`), both passing a
  contrast test, light and dark; controls now have a 3:1 edge. **Raham to
  choose**; captures in `.scratch/directions/` and `.scratch/for-review-2/`.
- **Fixed from walking the real window and the suite:** a checklist line
  asked for a picture of the page, which held the course's "Register" for
  31s; the home tiles' entrance never played; level 3 was taller than level 2
  on choice questions (up to 107px); three backend tests still expected the
  old findings and the old number of weighed steps.
- **Open, flagged:** the course's sign-in screen runs 96px past the window at
  100% and 91px at 150% even at level 1 (56 and 60 on `main`); the stage row
  is 16px at level 2, as "Step X of Y" was; a preview that times out blocks
  the person's answer for 30s; the two remembered bill goals read the same
  once clamped to one line.

### Changed on 2026-10-14: the new look in the real window, and fixes

On `feat/interface-reveal`, **not merged**. One commit per item.

- **Checked in the real Electron window for the first time** (EVALUATION.md,
  2026-10-14): the whole train flow on `railways-local`, every bad answer, at
  this machine's own 150% and at a forced 100%. It found seven things headless
  had not, listed there; the small ones are fixed.
- **Read aloud is built.** Raham approved changing CLAUDE.md's rule; **Nahail
  and Aly still need to be told** (DECISIONS.md). "Read this aloud" above each
  step: the system's English voice, off until pressed, stopped when the step
  changes. Checked with the real Windows voices.
- **The "book a flight" reply fits** at all three sizes.
- **The level notice says what happened**: "I've made this smaller so it
  fits." for the overflow guard; "I'm showing a bit more now." for the rules.
- **Fixed from the real window:** Electron's menu bar hidden; the 9px
  scrollbar at 150% on two-line station questions; a chosen station no longer
  a second filled button; stations written to be read in step details; the
  reveal's one softened frame; two buttons with the same eye; the notice over
  "Read this aloud".
- **Left for Raham, not fixed:** see the report's list — chiefly the step
  count running past itself ("Step 13 of 13"), the guard folding and
  announcing on the first question of every task, a wrong answer's sentence
  staying after a good one is chosen, the softened page all but invisible in
  the light theme, and the shape's 7% of one core while the home screen is up.

### Changed on 2026-10-07: the interface, less plain

On `feat/interface-reveal`, from `feat/railways-ask`, **not merged**. One
commit per item. Screenshots of every screen, both themes, three sizes, in
`.scratch/interface-reveal/` (not committed). Most of it is **for Aly to
review**.

- **The real page behind the step.** Shown clearly for a moment when a task
  starts, then blurred and dimmed behind the card; "Show the real page" while
  held, or until hidden. A picture, asked for with each step; the site view
  is still covered. Password boxes are painted over in every capture.
- **A shape beside each step** for what it is about — date, place, choose,
  type, read, confirm — named by the backend (`step_kind`, additive).
- **Results as tickets**, the fastest marked and always on screen; a bill as
  a slip. Nine trains still fit at 150%.
- **SIMBA's shape**, CSS 3D, on the home screen and while thinking; still
  under reduced motion; about 70ms of main-thread work in 5s while turning.
- **The question screens** have their shapes too.
- **Skipped:** the home cards already existed. **Not built:** read aloud —
  CLAUDE.md rules text-to-speech out; it needs all three owners.
- **Found and fixed:** reduced motion never reached the Framer animations;
  the station question from `feat/railways-ask` scrolled by 52px at 100% and
  150% once names appeared. **Found, not fixed:** the reply to "book a flight"
  scrolls by 24px at 100% and 45px at 150%, as it did before this branch.

### Changed on 2026-10-06 (later): every journey answer checked before the site is touched

On `feat/railways-ask`, **not merged**.

- **Why SIMBA never asked where or when on `railways-local`.** The home
  screen's train card sends its own words as the goal, and they were "Find
  trains from Lahore to Karachi", so both ends were named before anything was
  asked. The course card did the same with CS-401. Typed goals did ask. The
  cards now read "Find train times" and "Register for a course" (for Aly to
  review). The person's own run is not on record; established by reproducing
  every way in (EVALUATION.md, 2026-10-06c).
- **Stations come from the site.** Its own list, 340 names on the live site,
  is read from the closed dropdowns before anything is touched
  (`backend/perception/options.py`, for Nahail to review). The station
  question is a box that offers the matching names as buttons; the replica
  now holds its list the same way.
- **Every answer is checked first**, each said kindly and asked again: a day
  gone, too far ahead, or not in the calendar; from and to the same; a
  station not on the list (the closest offered); a city with two stations.
- **Read back once** before starting — "Lahore Cantt to Karachi Cantt,
  tomorrow, 7 October. Is that right?" — and the search step no longer says
  it again. The plan searches the chosen stations.
- **Checked live once** (read-only, one search): asked and read back with the
  page untouched, searched Lahore Cantt to Karachi Cantt for 7 October,
  2 trains, 5 steps, 0 model calls. With a model that has no quota, the app
  asks and completes on keywords.
- **Found and fixed:** level 3 removed a typed answer's box at the first
  keystroke (for Aly to review); four matches did not fit at 150%; the list
  reader dropped a value-only `datalist` option.
- **Billing and registration.** Billing asks for the one thing its site
  needs, the reference, and the plan runs on it. Registration ran a fixed
  course from its card; fixed with the card. **Open:** a course code is not
  checked against what the portal offers, because the list is only visible
  after signing in. Read from the code, not run: a course that is not offered
  is only found out at the register step, after signing in, when its button
  cannot be found.

### Changed on 2026-10-06: the window waited for, the fastest named

- **Merged and pushed.** `feat/multi-october-fifth-rows` is in `main`, after a
  clean full suite (944 passed, 12 skipped).
- **A minimised or hidden window is waited for, not failed.** The host writes
  the window's state into the overlay page; the backend reads it before every
  action and does nothing while the window is away. When it comes back: "I
  waited while the window was closed. Ready to carry on?", and the run goes on
  only after Carry on. In the real window, minimised for 10.4s mid-step: no
  action, no failure, the bill found after (EVALUATION.md, 2026-10-06).
- **The sentence names the fastest train** when there are rows and two or
  more: "The fastest is 1UP, at 6 hours 3 minutes." A tie is said as a tie.
  Any sentence that wraps gives up one result line, so nine trains fit at
  every scale with every wording (2026-10-06b).
- **CLAUDE.md forbids broad kill commands**: only processes you started, by
  PID.
- **Results not from a table still pair by list length**, recorded in
  DECISIONS.md as a known limitation with no work planned before the freeze.

### Changed on 2026-10-05 (later): whole rows, the clips, the approval

- **Merged and pushed.** `feat/multi-october-fifth` is in `main` (`45125dc`).
  The rest below is on `feat/multi-october-fifth-rows`, **not merged**.
- **Results travel as whole rows.** Perception reads each table row with its
  cells together, repeats kept (`Content.rows_for`); the first finding carries
  them as `Finding.rows`, additive and optional; the closing screen and the
  sentence read them. On our copy, four trains whose times repeat on rows 1 and
  3 and 2 and 4 each showed their own time; on the live site, one read-only
  search, three trains arrived as whole rows through the div-built table
  (EVALUATION.md, 2026-10-05c). The railways replica has one new route for it,
  Hyderabad Jn to Sukkur.
- **The demo clips are re-recorded** on our copy and show the closing screen as
  it is; all three task clips end on their answers (2026-10-05d).
- **The mock backend had no health check** since 2026-10-03: a helper sat
  between `@app.get("/")` and `health`. Fixed, with a test; its tests' fixture
  had waited 30s every run.
- **Found, not fixed: a minimised SIMBA window fails the next action.** The site
  view inside it paints about once a second, and a click waits for a page that
  never settles. It ended two clips "I'm stuck" before they were recorded again.
- **The side-by-side buttons are approved by Raham** (DECISIONS.md).

### Changed on 2026-10-05: the closing screen fits, and every ending is checked

- **Merged and pushed.** `feat/multi-october-third` is in `main` (`9fd09bc`).
  The rest below is on `feat/multi-october-fifth`, **not merged**.
- **The closing screen fits** with 1, 3 and 9 results at 100%, 125% and 150%:
  both buttons on screen, nothing scrolls, tightest 34px. Each result is one
  line with its detail ("13UP, 6 h 6 min"); past six the rest are counted;
  past four the type is 30px; the sentence takes the lead-in's place; the two
  buttons sit side by side. The six strict known failures pass. One line per
  result and the first six were not enough at 150% (−123px), which is why the
  layout changed too (EVALUATION.md, 2026-10-05). The side-by-side buttons
  are approved by Raham (later the same day); the rest is **for Aly to review**.
- **A detail goes beside a result only when the lists line up.** Perception
  keeps a repeated value once, so nine trains can come with eight journey
  times, and pairing by position would put a time beside the wrong train.
- **Every ending is checked for fit**, all 17, at three window sizes in a
  browser on every run and in the real host with `SIMBA_HOST_TESTS=1`. Its
  first run found the morning's fix still wrong: nine trains with eight times
  put both buttons 87px below a 606px window, and five trains with two times
  scrolled at 100%. Both fixed (EVALUATION.md, 2026-10-05b).
- **Four evaluation scripts recognised the closing screen by "Here's what I
  found"**, which a closing screen with a sentence no longer says. They now
  also know "I'm done", and the demo recorder looks for the results.
- **EVALUATION.md's known limitations** say the credential store works only on
  Windows, and that elsewhere the person is asked each time.

### Changed on 2026-10-03: pictures with their features, a vault, a sentence

- **Merged and pushed.** `feat/multi-october-pipeline-and-demo` is in `main`
  (`6ebdb8b`). The rest below is on `feat/multi-october-third`, **not merged**.
- **The rating pictures and the corpus are one run** (`58dc053cdac7`,
  2026-10-03): each page's features read from the same load as its picture,
  both files dated. 27 of 50 pictures had changed since the old set. The
  estimator refuses to pair a rating with features from another run, or a
  rating of an earlier picture. No ratings exist yet.
- **A minimal credential store.** A password typed once into a protected field
  is kept when the person asks, encrypted with Windows' own key, and typed by
  the backend after that; it can be forgotten from the sign-in step. A whole
  LLM-planned task was searched for it everywhere — prompts, transcript,
  traces, recorder, logs, overlay messages, files written — and it is nowhere
  (2026-10-03b). Perception no longer holds any typed password at all.
- **One plain sentence on the closing screen**, from the page's own values, in a
  new optional field `task.completed.explanation` (2026-10-03c).
- **The closing screen does not fit with three or more results, at any scale**,
  and has not since before today; measured for the first time (2026-10-03c).
  See Interface.
- CLAUDE.md names the one-attempt exception; every test's temp files are in
  `.scratch/pytest`; the trained model will be committed and the ratings not
  (DECISIONS.md).

### Changed on 2026-10-01: the training pipeline, one attempt, the recordings

- **Merged and pushed.** `feat/multi-october-readiness` is in `main`
  (`85bbf69`). The rest below is on `feat/multi-october-pipeline-and-demo`,
  **not merged**.
- **A mistyped place is reported in 16.7s**, not 31.5s: a step that waits on a
  list gets one attempt. An exception to CLAUDE.md's retry rule, and CLAUDE.md
  does not yet say so (2026-10-01).
- **The estimator's training pipeline exists and has trained nothing.**
  `python -m backend.estimator.train` measures agreement, averages per page,
  fits a ridge regression, cross-validates, and refuses fewer than ten raters.
  No person has rated a page, so today it says where ratings come from and
  stops. Checked on synthetic ratings only, and those can never be written as
  the model or into EVALUATION.md (2026-10-01b).
- **scikit-learn is a dependency** (with numpy, scipy, joblib), installed in
  `backend/venv` and named in `backend/requirements.txt`.
- **The demo clips are re-recorded on our copy of the train search**, answering
  the questions; the recorder refuses to record railways on the live site. All
  three task clips ended on an answer found (2026-10-01c).

### Changed on 2026-09-30 (later): six items, one branch

- **Merged and pushed.** `feat/orchestrator-person-details` is in `main`
  (`ec6adca`). The rest below is on `feat/multi-october-readiness`, **not
  merged**.
- **A station list gets fifteen seconds, not five** (`Expectation.list_opens`,
  `LIST_TIMEOUT_S`). On the replica with its list 8s late, the old window
  reproduced the live failure word for word; the new one searched. The cost: a
  place with no station takes 31.5s to report, not about 11.6s
  (EVALUATION.md, 2026-09-30b).
- **`railways-local`** opens the window on our own copy of the train search and
  runs train goals there. Checked through the window: the same seven screens as
  live, nothing sent to the live site. Rehearsals use it (DEMO.md).
- **Two corrections to yesterday's record**: six live runs, not five; and every
  one made two model calls, routing and reading the goal, where the record said
  none (2026-09-30c).
- **CLAUDE.md's phase is October's**, as approved, and Python is 3.12.
- **The home screen fits with history.** Six cards had put the text box off the
  window at every scale once three goals were remembered; the fit test never had
  history, so never saw it. One list of three now; worst case, the box ends at
  576 of 606 at 150% and nothing scrolls (2026-09-30d).
- **The site view lays out at 1280px.** Its scrollbars are hidden; before, a
  page that scrolled laid out at 1263 in the host (2026-09-30e).
- **`MIN_COVERAGE` is 0.27**, the middle of the empty band; no result on the
  corpus changes (2026-09-30f).
- **`text_density` reads where the page is scrolled to**, and the corpus is
  re-collected: headless and host now differ on 9 of 48 pages, not 14 of 49;
  both Wikipedia pages read the same; the first page in the 0.27–0.30 band is
  measured, a drawer at 0.295 (2026-09-30g).

### Changed on 2026-09-30: every flow runs on the person's own details

- **A goal is read for what it says, and what it does not say is asked for.**
  Where from, where to and which day; a reference number; a course code
  (`details.py`). The configured model reads it with the same 8s bound routing
  has, and a keyword and date reader does when there is no model — so it works
  offline, in the tests and on demo day. Nothing the model reports is kept
  unless it can be held to what the person typed: an invented reference number
  looks exactly like a real one and opens somebody else's bill.
- **Whatever is missing is asked, one question at a time**, as an ordinary
  `step.presented`, with the site open behind the questions and nothing on it
  touched until every answer is in (`loop.run_brief`). Buttons where the
  answers are few, one box otherwise, and the same way to stop underneath.
  Three unusable answers end the run the way being stuck does. **No contract
  change**: an answer's id is an id the step offered, which is all
  `CONTRACT.md` requires.
- **The train search runs the person's journey** (`TripPlanner`). Places are
  matched against the site's own station list: one match is taken, up to four
  are asked about as buttons, more are asked to be narrowed, none stops the
  run. Checked live: `Lahore` brought back `Lahore Jn.` and `Lahore Cantt`,
  and the one pressed is the one the site searched — `LHR` for Jn., `LRC` for
  Cantt, different trains each time (EVALUATION.md).
- **The journey is said back in one sentence before anything is searched** —
  "Trains from Lahore Cantt to Rawalpindi on 1 October. Shall I search?" — so
  a wrong search can be stopped by the person rather than reported afterwards.
- **A search for the wrong route or the wrong day now fails.** `holds` matches
  a place the person's way and the date exactly; `shows` covers a value that is
  in no field by the end — the bill's reference number, the course code — by
  checking what the site said back about it. Four rigged runs on real pages all
  ended in `help.requested` with real results on screen (EVALUATION.md).
- **A step can be answered, not only agreed to.** The overlay showed its stop
  screen for any answer but go-ahead, so pressing "Tomorrow" ended the run; and
  `StepShell` rendered exactly two buttons, so a three-answer question dropped
  the third answer *and* the way to stop. Both fixed, both rendered in a real
  browser by `frontend/test_questions.py`.
- **The count on screen no longer moves while the person answers.** It read
  "1 of 7" then "2 of 5" in one run. Found by running it, not by a test; there
  is a test now.
- **Found on the live site, not fixed: a station list that does not arrive
  looks like a place with no stations.** 1 of 5 live runs. The sentence now says
  what was observed rather than guessing a cause.
- **The billing replica made its own new check meaningless** — its results page
  printed the worked example's reference number whatever had been looked up.
  It echoes the number that was searched.
- A local train-search replica (`replicas/railways/`), because this planner
  needs many runs and CLAUDE.md keeps those off the live site.

### Changed on 2026-09-27: the 100% capture problem is real

- **Site-view captures at a real 100% succeed 10/20**, alternating, exactly
  as at forced 100%. A page that repaints every frame captures 20/20, so the
  capture waits for a frame an idle page never produces. `page.preview` will
  fail about half the time on 100% machines. **Open, not fixed**
  (EVALUATION.md, 2026-09-27). *Fixed 2026-10-17 (above): keeping the page
  drawing turned out not to help; asking again does.*

### Changed on 2026-09-25 (last): text at full size, the guard, the notice, ratings

- **The overlay is no longer zoomed.** It lays out at the window's real size
  (1266x606 on a 1080p laptop at 150%), and below 760px tall the layout is
  compact. Nothing on the home screen is under 20px at any scale, and no
  screen of billing or registration overflows at 100%, 125% or 150%
  (EVALUATION.md, 2026-09-25c). Zoom is reset to 1 on every load: Chromium had
  remembered 0.757.
- **The overflow guard reports its moves** (`level.override`, `by:
  "overflow"`, additive in CONTRACT.md), and a guard move under a lock lasts
  one step. A lock is only ever the person's own level.
- **The level notice floats** over the card's top edge instead of pushing
  the screen down.
- **CLAUDE.md** now says the site view may extend past the window but is
  never positioned outside it (approved).
- **`tools/rating/`**: 50 corpus pages photographed at 1280x800, and a rating
  session (1–7, two repeats) writing `data/ratings.jsonl`. No ratings
  collected yet.
- **main** carries the level rules (`21f5691`) and the window fit
  (`2950e10`), pushed. This task's work is not committed.

### Changed on 2026-09-25 (later): the window fits the screen

- **The window never exceeds the screen's work area.** On a 1080p laptop at
  150% it is 984x672 inside 1280x672, and the home screen's text box is on
  screen. The overlay is zoomed to fit and still lays out at 1280x800 CSS; the
  site view is untouched, 1280x800 CSS at every scale (EVALUATION.md,
  2026-09-25b). The window is no longer resizable.
- **`tools/evaluation/display_fit_run.py`** measures it at forced 100/125/150%
  and at the real scaling. **`frontend/test_window_fit.py`** asserts it,
  behind `SIMBA_HOST_TESTS=1`.
- **Open, flagged:** CLAUDE.md's "never size the view outside its parent" and
  "identical bounds" no longer describe the host below 1:1. Site-view captures
  at forced 100% are 10–11/20, and were before the change as well. A real
  100% machine has not been tried.

### Changed on 2026-09-25

- **The level adapts live.** `backend/estimator/rules.py`, provisional, on
  by default (`SIMBA_ADAPT=0` turns it off). The backend sends `load.updated`
  at the start, on a fold, and on a return. Every decision is logged with its
  inputs to `data/steps.jsonl` as a `"kind": "decision"` row. All thresholds
  are in one dataclass and recorded in DECISIONS.md as guesses.
- **A lock survives a new task.** The overlay re-sends it before `task.start`,
  and the backend now reads `level.override` before a task starts.
- **The launchers' argument is the start page.** `run.ps1 -StartPage` (the old
  `-Flow` still works) and `run.sh`'s first argument; they no longer set
  `SIMBA_FLOW`. README, RUNNING, DEMO and ARCHITECTURE say so.
- **DEMO.md: rehearse from the recordings**, and run live railways only for
  the real demo. It also warns that the screen now folds if the presenter
  lingers or presses "What are you doing?".
- **A fifth clip**, `demo/adapt.webm`: billing, hesitating until it folds,
  then back. Not committed, like the others.
- **The suite no longer writes to `data/steps.jsonl`** (`backend/conftest.py`).
- **Open, flagged:** the overflow guard moves the other way (to level 1),
  overrides the lock, and is invisible to the backend. The return notice
  overflows billing's ending. The contract still says nothing reads telemetry.

### Changed on 2026-09-23

- **`main` has the scale-and-trust branch**, fast-forwarded and pushed.
- **There is a script for showing SIMBA to someone**: `DEMO.md`, five minutes,
  with the exact commands, the exact goals to type, what to point at on each
  screen, and what to do when the live site, the internet or the host fails.
  It opens on the real railways page, so the audience meets the clutter before
  the alternative.
- **Four recordings back it up**: `tools/record_demo.py` drives the real stack
  and the mock and keeps `demo/*.webm` — a clean railways run, a billing run,
  "hello" being greeted, and the mock's level fold. The clips are gitignored;
  the recorder and `demo/README.md` are committed (DECISIONS.md, 2026-09-23).
- **`README.md` installs the project from nothing**: prerequisites with the
  versions actually used, a check after each install, both shells, the optional
  key, and the failures that cost a newcomer an hour — `ELECTRON_RUN_AS_NODE`,
  a busy port, pytest run from the wrong directory.
- **The skip count here was one test out of date.** It is 5 needing a running
  Electron host, 2 needing a host and `SIMBA_HOST_TESTS=1`, 2 needing
  `SIMBA_LIVE_TESTS=1` — 9, not 8.

### Changed on 2026-09-21

- **Later the same day:** `main` has the design branch and the perception
  branch (479 passed, 9 skipped on the merged tree). The mock showed the bill
  due "15 October 2026" — invented demo data; the replica and the product say
  15-09-2026 — and is now pinned to the replica by a test. The overlay is
  scaled about 27% for its audience in Atkinson Hyperlegible Next, with the
  text box always on the home screen, "What are you doing?" as a button, and a
  close-up in the trust panel. The keyword fallback asks when two flows are
  named (EVALUATION.md, 2026-09-21b).
- **Three overlay-detector defects fixed**, all found by adding partial-coverage
  pages: a scroll-locked `body` read as a blocker (coverage 27.17); coverage
  counted area below the fold; and the first fix for that clipped to the top
  of the page and zeroed every driven full-screen modal. Coverage is now
  on-screen area at the page's scroll position (EVALUATION.md, 2026-09-20e).
- **The corpus is 50 pages and read in both environments.** `overlays` agrees
  on all 49 comparable pages; 16 differ elsewhere, most from live content and
  five from the host's **1263px** layout width (a classic scrollbar).
- **The 0.30–0.50 coverage band is occupied** — bottom sheet 0.461, sticky
  banner 0.369, side drawer 0.3125 — and 0.30 still separates everything,
  now by 0.013.
- **`MIN_STACK_LEVEL` measured**: the data bounds it to 3–2001; kept at 5.
- **First labels**: `data/labels.json`, **4 of 50 pages**, all passes.
- **The typed goal decides what happens.** Routed before anything runs: one
  call to the configured model, keywords without a key, quota or answer in
  8s. "hello" is greeted with what SIMBA can do, "book a flight" is declined
  with the same, an ambiguous goal is asked about, and a request for a flow
  runs it. `SIMBA_FLOW` no longer chooses the task. Verified through the real
  stack on billing and railways (EVALUATION.md, 2026-09-21).
- **`goal.answered`** added to the contract, pending ratification; `task.start`
  gains an optional `flow`; an empty goal is now greeted, not run.
- **The mock routes as the backend does**, and plays each flow from its real
  plan.
- **The overlay has a design system**: tokens, a light and a dark theme, one
  focal size per screen, the step as a card, a wordless presence mark, the
  answer as the hero. Every screen captured before and after in both themes
  (`tools/screenshots.py`).
- **Launchers start both replicas** for every real flow.

### Changed on 2026-09-20

- **`MIN_COVERAGE` is measured**, not guessed: 45 pages, 96 candidates, every
  real blocker at 1.000 and the largest non-blocker at 0.234, with nothing
  between. Kept at 0.30 (2026-09-20d, `tools/evaluation/overlay_coverage_probe`,
  `data/overlay_coverage.json`).
- **A fixed or sticky element covering the page is a blocker without a
  z-index.** `the-internet/entry_ad` is detected at last; it is the only page
  in the corpus whose detection depended on the change.
- **`interactive` and `links` are two features again**, disjoint this time,
  with `controls` kept as their total. The merge made this morning is recorded
  as instructed, implemented and reversed (DECISIONS.md).
- **The corpus is 45 pages**, eleven of them new application-like ones, and
  every row carries a `kind`: 19 public, 18 demo, 5 ours, 3 target. `inferred`
  is no longer flat; `overlays` still is, on 37 of 45.
- **CSS pixels at the source** (`snapshot.parse`), with every recorded
  perception figure re-measured in both environments: none changed
  (2026-09-20).
- **What `MIN_COVERAGE` has actually been measuring**, per environment, stated
  in EVALUATION.md — 0.30 headless, 0.133 in the host.
- ~~**The corpus is 34 pages**~~ superseded the same day; see above.
  `dead_link_ratio` and `form_fields` stopped being flat here (2026-09-20b).
- ~~**`controls` is one feature** where `interactive` and `links` were two.~~
  **Reversed the same day** on the corpus's own evidence.
- **Channel B is sent and recorded** (2026-09-20c): `frontend/src/telemetry.ts`,
  `backend/estimator/pairing.py`, `data/steps.jsonl`.
- **`feat/estimator-features-and-every-result` merged**; `main` at `d239126`.

### Changed on 2026-09-19

- **Every result on the closing screen**: `Finding.values`, additive and
  optional in the contract; verified live through the host (2026-09-19).
- **`backend/estimator/page_features.py`**, nine raw features, 27 tests.
- **`tools/evaluation/collect_corpus`** and the first corpus: 20 pages, both
  environments, `data/corpus.json` (2026-09-19b).
- **Bounds are device pixels**, found by the two-environment rule. The
  estimator converts; perception still does not (below).
- **`PageView` carries the parsed snapshot**, so a caller that needs the page
  itself works from the same read.
- **`feat/evaluation-limits-and-all-results` merged**; `main` at `d455ad2`.

### Changed on 2026-09-18

- **A finding carries every result**, not the first: `values_for`, and
  `voice.found` showing four values and a count (2026-09-18b).
- **Every site read twice**, headless and in the host: no serialized figure
  differs, the raw markup does (2026-09-18c). New script,
  `tools/evaluation/viewport_perception_probe`.
- **The prominence rule narrowed** to what the evidence supports, with the
  position sub-claim withdrawn rather than caveated; `llm.py`, HANDOVER.md and
  DECISIONS.md brought into line.
- **Two limitation sections added** to EVALUATION.md — measurement
  environment, and wall-clock reliability with the audit of what rested on it.
- **`feat/evaluation-conditions-and-recovery` merged** and `main` pushed at
  `c33f106`.

### Changed on 2026-09-17 (third pass)

- **The benchmark discrepancy investigated** and the published figure
  corrected (EVALUATION.md 2026-09-17e).
- **Durable verification accepts a value the task declared** — and is
  unchanged, false stops included, on every field the task did not declare
  (DECISIONS.md).
- **Every ending is also tested through a step**, including the stuck ending
  in the one message order that exposed it (EVALUATION.md 2026-09-17g).
- **The railways LLM run through the Electron host** (2026-09-17f).
- **The day's work committed**, one commit per item.

### Changed on 2026-09-17 (second pass)

- **Evaluation scripts are in the repository**, `tools/evaluation/`, committed
  as `7d7bc5d` on `feat/orchestrator-evaluation-scripts`, with a table in
  EVALUATION.md mapping each result to its script. Two re-run to check: the
  billing perception probe reproduces exactly; the hardcoded benchmark
  reproduces its outcome at half its recorded time.
- **The owed LLM run**, above.
- **The stuck screen says what happens**: "I'm stuck, so I've stopped." /
  "I won't do any more on this. You can ask me for something else."
- **Pressing "Stop this" is its own ending**, "I've stopped, as you asked.",
  not a failure.
- **Endings after a step can be pressed.**
- **Stale documents**: `README.md` (test count, start command),
  `frontend/README.md` (no longer calls the overlay a harness), and
  `CLAUDE.md` / `README.md` no longer claim `ruff` + `black`, which were never
  installed.

---

## Perception — Nahail · `backend/perception/`

**Done**
- Page to numbered `Element` list from the accessibility tree plus a DOM
  join; password inputs distinguishable.
- Structural overlay detection, page-level and target-scoped.
- Non-semantic interactivity: controls with no role, found from layout,
  flagged `inferred`. Qualifiers (`previous month`, `next month`, `disabled`,
  `today`) and panel headings (`IT IS SHOWING: 2026 September`).
- **The panel heading changed a model's decision** in the 2026-09-17 run: it
  pressed Next Month where both 2026-09-09 runs, without the banner, did not.
  One run.
- Content extraction: headings, table rows paired to headers, label/value
  pairs, prominent values.
- Form values, dead-link flagging, one shared snapshot parse, ablation
  switches.
- Re-read on 2026-09-17: 66 / 39 / 18 elements on the registration replica,
  billing replica and live site — each matching its first measurement. The
  billing probe reproduces its 2026-09-06 table exactly.
- **Re-read again on 2026-09-18, in the Electron host as well as headless**,
  with every figure identical in both and matching its first measurement:
  66/1/65/44, 39 with `P/WITHIN → 14,382`, 18/4/3, and the live results
  joining 4-wide in both (2026-09-18c).
- A label's every value, not its first: `values_for`, with `voice.found`
  showing four and a count.
- **Overlay detection measured against a corpus** rather than against the
  replicas alone: `overlays.candidates` is the candidate set as a named thing,
  and `tools/evaluation/overlay_coverage_probe` enumerates it with no
  threshold so the distribution can be read (2026-09-20d).
- `PageView` carries the parsed snapshot the read was built from.

**In progress**
- Nothing.

**Open — Nahail's call**
1. **The DOM is not the application's state.** No defence except driving
   widgets the way a person must.
1b. ~~A snapshot's bounds are in device pixels, and every caller has to know
   it.~~ **Fixed 2026-09-20**: `snapshot.parse` converts, `Document` records
   the ratio, and every recorded figure was re-measured in both environments
   without moving. What it leaves behind is a threshold question, below.
2b. ~~**`MIN_COVERAGE` has been two different numbers**, and 0.30 has never
   been calibrated against real pages.~~ **Measured 2026-09-20d** over 45
   pages and 96 candidates. The corpus is bimodal with an empty middle: every
   real blocker covers **1.000**, the largest thing that is not one covers
   **0.234** (a docs sidebar), and nothing lies between. Kept at 0.30.
   What it leaves behind, and it is deliberately not written as settled: the
   measurement **bounds** the value rather than choosing it — anything in
   (0.234, 0.90] behaves identically — and the reason the middle is empty is
   that **every modal in the corpus is full-screen**. No drawer, bottom sheet
   or 40% consent wall has ever been measured by this project. The first one
   is the first real test.
2c. ~~**A full-screen modal with no z-index is invisible to the detector.**~~
   **Fixed 2026-09-20d.** `fixed` and `sticky` now reach the page-level rule
   on their position alone; `absolute` still has to declare a z-index,
   because it sits in normal paint order. `entry_ad` is detected, and is the
   only page in the corpus that needed the change. What it leaves behind:
   **the two rules no longer share a candidate set** — the target-scoped rule
   still wants a declared z-index, so a small fixed element with no z-index
   sitting on the element a step needs is still invisible to it. Widening it
   would admit every decorative full-screen layer with `pointer-events:
   none`, which perception cannot see at all (`pointer-events` is not in
   `COMPUTED_STYLES`). Flagged, not taken — Nahail's call.
2d. ~~**`MIN_STACK_LEVEL = 5` is as unmeasured as 0.30 was.**~~ **Measured
   2026-09-21.** It decides no page-level verdict in the corpus — every
   page-level blocker is `fixed` or `sticky` — so its only job is the
   target-scoped rule. The data bounds it to **3–2001**: below 3 the
   Guardian's z=2 link cards are admitted; above 2001 the railways date
   picker is lost. Kept at 5. The upper bound is two elements from one site.
2e. ~~**`MIN_COVERAGE` now has 0.013 of margin.**~~ **0.27 since 2026-09-30**,
   the middle of the gap: 0.036 over the largest non-blocker, 0.0425 under the
   nearest blocker. No page's result changed. The one measured page inside the
   band is Ant Design's drawer panel at 0.295, now a blocker; a docs sidebar
   wider than 345px would now be one too. Still argued from a gap.
2f. **Coverage on scrolled pages** is correct as of 2026-09-21
   (`Document.scroll`), and `text_density` is too since 2026-09-30.
2g. **The host now lays pages out at 1280px** (scrollbars hidden in the site
   view, 2026-09-30). Every host-side perception figure before that date was
   taken at 1263px on a page that scrolled.
2. A modal's content is skipped along with a dropdown's.
3. Elements with no accessible name are addressable only by ordinal.
4. Panel headings are found by class-name fragment; a picker that names its
   header otherwise gets none, silently.
5. Iframes are not read.
6. Accordion expanded state is discarded.
7. An inferred element's `css_path` is positional.
8. ~~The live railways results have no header pairs.~~ **Fixed 2026-09-17.**
   The site had not changed: a scrolling table's heading strip carries an
   empty spacer cell, so it was one column wider than its rows and the join
   refused. Verified on the live site — a completed run now shows
   `2DN / Train` on the closing screen (EVALUATION.md, 2026-09-17i). What it
   leaves behind: **content extraction had only ever been measured headless**,
   and this failed only in the 1280x800 host.
   ~~So other readings may be viewport-dependent in ways nothing has
   checked.~~ **Checked 2026-09-18**: all three sites read both ways, no
   serialized figure differs (2026-09-18c). The host's heading strip still
   carries the spacer the fix absorbs, so the difference is standing, not
   incidental — and the comparison is shallow, being the serializer's output
   plus the strips' cell counts rather than the DOM. A perception figure now
   says which environment produced it.
8b. **Rows** (`Content.rows_for`, 2026-10-05): every table row with a value
   under the first header, its cells under each header asked for, repeats
   kept. Label/value pairs have none.
9. ~~`value_for` returns the first matching pair, so even when pairing works
   "which trains?" shows one train.~~ **Fixed 2026-09-18** (2026-09-18b).
10. ~~Page-side load features for the estimator: not started.~~ **Done**:
   `backend/estimator/page_features.py`, nine features (see Estimator).

**Blocked**
- Nothing.

---

## Orchestrator — Raham · `backend/orchestrator/`

**2026-11-13, evening.** Three providers: Gemini, then Groq, then OpenRouter's free
`nvidia/nemotron-3.5-super-vl:free`; only the last waits out a rate limit; the app names
whichever answered. The model's element list is shorter: what no move can use (behind an
overlay, links that go nowhere) is counted, not listed; short marks; no redundant input types;
labels cut at 80 characters. 21% fewer prompt tokens a step, 84% on a page under a modal.
**Open**: Groq and OpenRouter paraphrase where the open-goal planner needs the page's words,
costing one more call when they answer (EVALUATION.md, 2026-11-13g).

**Done**
- **Undo while teaching** (2026-11-10): `Teaching.undo` and `restart`, the recorder's
  `__simbaRestore`, `Draft.kept` and `voice.kept_line`; a page with a list choice, a day or a
  password cannot be put back and is started again. `test_teach.py` 32, ten of them new, the
  undo-redo-save-run one five times over.
- **Show me once, stage 1** (2026-11-04): `teach.py` records a helper by role and label,
  `routines.py` keeps it encrypted and shares it as a file, `routine_plan.py` runs it with no
  model and stops honestly on a changed page. The loop gains `must_finish`, `ran_out`, a list
  choice (`<select>`) checked by reading it back, and `Expectation.has_value`. 58 tests.
  **Stage 2**: list choices and days (`test_routine_lists.py`, 14), the loop's
  `recommitted` and `Expectation.field_has`. **Fixes**: a row's press as the person's choice,
  `Move.opens` with `loop.only_opens`, a routine's final details, and the loop's `look`
  (`test_routine_lists.py`, 27).
- **Saved sign-in details** (`vault.py`, 2026-10-03): DPAPI-encrypted, one entry
  per site, kept only on request and only after the step worked, typed by the
  backend, forgettable from the step. 13 tests, the first of which searches a
  whole LLM-planned task's every output for the password and fails when a leak
  is planted.
- **The closing sentence** (`voice.explain_*`, 2026-10-03), sent as
  `task.completed.explanation`. 23 tests.
- **Goal routing** (`router.py`, 2026-09-21): model first with an 8s bound,
  keywords as the fallback, and a small-talk floor under both. 42 unit tests,
  9 over the real app's websocket, 7 over the mock's.
- Shared loop: perceive, decide, present, act, verify, retry differently,
  setback re-plan, `help.requested`. Three planners behind it, asserted
  identical under injected failure.
- LLM providers with validation, retry, backoff, token and cost accounting.
- Trace memory in SQLite, replaying at zero model calls.
- Durable verification; a lapse ends the run.
- `Task.about`: `holds` (values the goal names, checked at the end) and
  `finds` (values it asks for, shown). Required.
- `voice.py`: every fixed string the backend puts on screen, under test.
- **The LLM planner on the live site, 2026-09-17**: stations committed,
  calendar navigated, right day picked, 7 calls, no malformed answers.
- Content-based success, `press`, covered-element refusal, `step.failed`,
  10s action timeout, a railways date that does not expire.
- **The person's own details** (2026-09-30): `details.py` reads a routed goal
  for what it says — model first with an 8s bound, keywords and dates as the
  fallback — and a `Brief` asks for the rest one question at a time through
  `loop.run_brief`. 83 unit tests on the reading, 19 on the loop's side of
  asking, 2 over the real app's websocket.
- **`TripPlanner`** (2026-09-30): plans one person's journey off the page as it
  goes, matching places against the site's own station list and asking which
  when a place names several. 29 tests against a local replica.
- **`About.shows`** (2026-09-30): a value that is in no field by the end — the
  bill's reference number, the course code — checked against what the site said
  back about it, on whichever page it said it.
- **`FieldValue.names`** (2026-09-30): a place the person named is matched
  inside the site's own station name; the date stays exact.
- **A step can be a question** (`Move.question`) and a step already agreed to
  can finish quietly (`Move.quiet`). Neither counts as a step taken.

**In progress**
- Nothing.

**Open — Raham's call**
- ~~**The keyword fallback runs one half of a two-part request.**~~
  **Fixed 2026-09-21b**: two flows named is a question. "I have a
  payment due and a class to sign up for" went to billing when the model
  timed out: two bill words beat one class word. Nothing wrong was started,
  but only one of two things asked for was. Options: treat any second flow
  with a strong word as `clarify`; or leave it. Recommended: clarify — it
  costs one extra question on requests that name two things.
- **Routing waits up to 8s on a slow model**, and it did twice in twelve
  calls. The overlay now says so. Lowering the bound sends more requests to
  the keywords; raising it makes the wait longer. Left at 8.
- **`goal.answered` and the empty-goal change need ratifying** by all three
  owners (CONTRACT.md).
- ~~**A station list that does not arrive looks like a place with no
  stations**~~ **Fixed 2026-09-30 (later)**: a step that waits on a fetched list
  has 15s (`LIST_TIMEOUT_S`). Reproduced and fixed on the replica with a late
  list; **not re-checked on the live site**, where it happened once in six runs.
- ~~**A mistyped place now takes 31.5s to be reported**~~ **16.7s since
  2026-10-01**: one attempt for a step that waits on a list. CLAUDE.md's loop
  rule names the exception since 2026-10-03.
- **Replayed runs do not get the longer window.** Replay builds every move with
  an empty expectation. Trace memory is off by default, so nothing uses it
  today.
- ~~**A question the page raises is not in the count** (2026-09-30). The number on
  screen can end one or two above what was promised: which of two stations was
  meant cannot be known before the site answers. It only ever grows, and never
  goes below what is on screen. Options: budget for one station question per
  end, which overstates every unambiguous journey; or leave it.
  Recommended: leave it.~~ **Gone since 2026-10-14**: named stages replaced the
  count, and no frontend code reads `estimated_steps`.
- **Durable verification still stops correct runs on undeclared fields.**
  Since 2026-09-17 a field that now holds its task-declared value is accepted;
  every other field is compared with what was typed, character for character,
  so a page that reformats a value there still ends the run. An LLM planner
  types into whatever it chooses, so this is where it will meet it. Options
  and costs in DECISIONS.md.
- ~~Setback placement is unmeasured.~~ **Answered 2026-09-18**, with a
  replica page rigged to fail (`SIMBA_FLOW=stubborn`): across eight runs and
  two page shapes, **where the setback sits changed nothing**. What decided
  recovery was the options the page left — with a plausible wrong button
  present the model took it 4/4 and the run ended in `help.requested`
  (EVALUATION.md, 2026-09-18). That leg of "What perception emits decides
  what a planner can use" (renamed from "Where information sits is a
  perception decision") is now **withdrawn** rather than weakened, and the
  comment beside `build_user_prompt` says the position stays because it costs
  nothing, not because it works. What would settle it is the same rig against
  a stronger model.
- **The held date has never failed a wrong-date run live.** It passed the
  correct date in 2026-09-17f. The wrong-date case is covered only by
  `test_success_conditions.py`.
- **The loop says nothing when it accepts a declared value.** The only
  evidence it happened in 2026-09-17f is that the run did not stop.
- `About` checks only what was declared, only on the final page; `finds` is
  not part of success.
- A move the LLM or replay chose reads as an order ("Click LAHORE CANTT.");
  the same string is the model's history.
- `task.completed.summary` is the goal plus a URL, read by tests, not shown.
- The JS-click fallback clicks through a modal with overlay detection off.
- Trace memory has never recorded and replayed a live model run. Not blocked.
- ~~`requires_confirmation` is always `true`.~~ **Not since 2026-10-14**: `false` is
  a line of the checklist.
- Replay tuning: not started.

**Blocked**
- Nothing.

---

## Interface — Aly · `frontend/`

**Done**
- **Picture tiles and a journey line** (2026-11-10, `feat/interface-look`, merged on Raham's
  decision after the host fit test's known failure at 125% passed on re-run): pictures on calm
  colours on every tile, by name for
  kept and taught tiles; the checklist as a path of dots, with level 3 showing only the move
  being done. `test_pictures.py` 18, `test_checklist.py` 26, `test_contrast.py` 23; the host
  fit test counts the pictures and measures the journey line. **Aly to review all of it.**
- **Teach a task, and the bar's list** (2026-11-10): "Teach a task" in the window's top right
  corner on the home screen, opening the same screen as the settings; the bar 160px tall with the
  things kept listed newest last, Undo last thing, and Start again when the website could not
  be taken back. 34 tests in `test_show_me_once.py` at 100%, 125% and 150%; `box_fits` and the
  host fit test measure the way in. **Aly to review**, the corner above all (DECISIONS.md).
- **Show me once, stage 1** (2026-11-04): "Show me once" in the settings, the screen behind it,
  the bar while watching (the host shows the website below it and covers it again after), the
  read-back, routine tiles, saving to and reading from a file. 18 tests at 100%, 125% and 150%,
  and walked in the real window. **Aly to review.**
- **Design system** (2026-09-21): `index.css` and `design.ts` tokens for
  colour, type, spacing, radii, shadows and motion; light and dark themes
  from the system; every text pairing measured at AA or better. Home is a
  greeting, three task cards and an ask box; replies (greeting, can't do,
  which one) reuse the same cards; the step is a card at every level; the
  closing screen puts the answer in a card as the hero; a presence mark shows
  the assistant's state without words.
- **The answer no longer pulses on the closing screen**, and **the home
  screen's box no longer hides itself after typing has started**
  (EVALUATION.md, 2026-09-21).
- The window: site view covered by the overlay; CDP on 9222.
- Contract client; every backend-to-frontend type handled.
- One column: home with remembered goals, working, a step at three levels
  folding between them, notices, the trust panel.
- **Six endings, all with a way onward, all pressable after a step**:
  found an answer, done, failed, stuck, stopped by the person, and since
  2026-10-16 "I didn't do it. Nothing was changed."
  `test_terminal_states.py` renders each, including from a
  step, presses every button, and since 2026-10-05 checks every button is on
  screen at three window sizes.
- **The stuck screen is true** (2026-09-17): the run has stopped, nothing
  more will happen, ask for something else. `test_copy.py` fails if it
  promises to carry on or asks the person to do part of the task.
- **Stopping is not failing** (2026-09-17): the stop ending shows the moment
  stop is pressed.
- All copy in `copy.ts`; the component scan catches any words.
- **A step can be answered, not only agreed to** (2026-09-30). `store.ts`
  showed the stop screen for any answer but go-ahead, so pressing "Tomorrow" on
  a question ended the run while the backend waited for a response it already
  had; only `cancel` stops now. `StepShell` rendered exactly two buttons, the
  first and one more, so a three-answer question dropped both the third answer
  and the way to stop — every answer is a button at every level now, and the
  way to stop keeps the slot that folds to text at level 3.
  `test_questions.py` renders both shapes of question in a real browser and
  presses them.
- **Telemetry**, five numbers per step, on the answer and on a timer
  (`src/telemetry.ts`). No keystrokes, no field values, no coordinates leave
  the renderer.
- **The closing screen shows every result**, verified live: two trains, two
  journey times, nothing the site returned missing from the screen
  (2026-09-19). **Since 2026-10-05, one line per result**, its detail beside
  it ("13UP, 6 h 6 min"), the first six and "and N more" past that, the
  sentence in the lead-in's place, and the two buttons side by side.
- **Every ending fits the window, and is checked to** (2026-10-05): with 1, 3
  and 9 results, at 100%, 125% and 150%, every button is wholly on screen and
  nothing scrolls; tightest 34px. `test_terminal_states.py` checks all 38
  endings (17 on 2026-10-05) at three window sizes on every run, and
  `test_window_fit.py` the same 38 in the real host (EVALUATION.md, 2026-10-05
  and 2026-10-05b).

**In progress**
- Nothing.

**Open — Aly's call**
- ~~**The typeface is the system's.**~~ **Atkinson Hyperlegible Next since
  2026-09-21b**, bundled. A face designed for low-vision and
  dyslexic readers (Atkinson Hyperlegible) would likely read better for this
  audience; it is a font file, so a dependency, and was not added.
- **The theme follows the operating system** with no choice in the overlay.
- **Three contrast fixes soften deliberate behaviours**: the waiting recede
  0.55 → 0.8, the level-2 step count 0.4 → 0.75, the resting level dots
  0.4 → 0.7. Each was under a contrast rule before.
- **Nobody from the audience has seen the redesign.**
- ~~**"I'm done" and "Do something else" go to the same place.**~~ **One "Back to start" since 2026-10-16.**
- **The stuck screen still shows the technical reason** in small type. In the
  2026-09-17 run that reason would have told the person the date had been
  lost, when it had been set correctly.
- **An LLM "Fill in" step still shows an empty field.** Since 2026-09-17 an
  empty answer no longer overrides the model's value (DECISIONS.md), so the
  defect is closed, but the step still asks the person to approve a field that
  does not show what is about to be typed. Pre-filling it belongs with the
  credential vault.
- **"Click element 13."** reached the screen in the watched run.
- ~~**The closing screen does not fit with three or more results, at any
  scale.**~~ **Fixed 2026-10-05**, by the cascade Raham chose (one line per
  result, smaller type, the first six) and two layout changes it needed and
  did not name: the sentence replaces the "Here's what I found" lead-in, and
  the two buttons sit side by side at every scale — the one screen whose
  buttons are not stacked. A detail that cannot be put beside its result
  (eight journey times for nine trains) is one line under the list and takes
  a result's place. Since later the same day, results arrive as whole rows
  (`Finding.rows`), so a detail is put beside its own result even when times
  repeat; the line under the list is left for values not from a table. The
  side-by-side buttons are **approved by Raham**; the sentence in the
  lead-in's place and the rest are **for Aly to review**: DECISIONS.md, "The
  closing screen fits by changing its layout".
- ~~**A minimised SIMBA window fails the next action** (2026-10-05d).~~
  **Fixed 2026-10-06**: the run waits while the window is minimised or hidden
  and asks before carrying on (EVALUATION.md, 2026-10-06). What it leaves: it
  waits without limit, and "hidden" has been checked with a stand-in only.
- **The step screen shows one finding**, as one line that stops at four
  values. That is the design, not an oversight — but it means a run in
  progress can show "and 2 more" for a while before the ending shows them.
- ~~"I'm showing a bit more again." is also what an overflow drop says.~~
  **Settled 2026-10-14**: an overflow drop says "I've made this smaller so it
  fits.", and the rules' return "I'm showing a bit more now."
- ~~"Step 2 of 6" uses a word `copy.ts` forbids.~~ **Gone since 2026-10-14**:
  named stages.
- ~~A found value is shown as the page wrote it (`15-09-2026`).~~ **A bill's are said in plain words since 2026-10-16**; a train's times are still the page's.
- ~~Home-screen history is stale after a task (`CONTRACT.md`).~~ **Fixed
  2026-10-18**: "Back to start" opens a new connection, and is offered the goals
  and tiles as they now stand (`store.startOver`).
- A backend that dies mid-task leaves "Give me a moment." on screen with
  nothing to press.
- ~~Nothing chooses a level automatically; only the mock sends `load.updated`.~~
  **The rules have since 2026-09-25**, and the trained model judges the first
  page since 2026-10-30.
- ~~The credential vault is not built.~~ **A minimal one, 2026-10-03**
  (`backend/orchestrator/vault.py`). What it is not: saved details can be
  forgotten only from a sign-in step, during a task — deleting them from the
  home screen needs a new contract message; Windows only; one entry per site.
  Voice input is not built.

**Blocked**
- Nothing.

---

## Estimator — Nahail · `backend/estimator/`

**Done**
- **A trained estimator** (2026-10-30): ridge regression on the nine features,
  15 raters, 50 pages, `data/estimator.joblib` and `data/estimator.json`,
  **trained under the floor of 8 ratings**. `page_model.py` is what the app reads;
  `rules.py` takes its judgement of the first page and falls back on its own
  signs; `tools/evaluation/estimator_compare.py` holds it against the rules;
  `tools/rating/retrain.py` is one command for all of it. Page side only: it is
  not yet fused with what the person does (EVALUATION.md, 2026-10-30 to c).
- **The visual features, compared and not adopted** (2026-11-05): five first-screen
  features (`tools/evaluation/visual_features.py`), Set 3's 15 Pakistani pages rated by 8
  people, and `train_visual.py` holding old, new and the five alone against a gate set
  before the ratings. Not better, overall or on the Pakistani pages; the live model is the
  nine. `data/estimator_visual.json` is the candidate, never read by the app
  (EVALUATION.md, 2026-11-05).
- **Two sets of 30** (2026-10-23, replacing the A/B forms of 2026-10-22): the
  50 pages in two balanced sets of 25 (`tools/rating/session.split`), three
  anchors each way and two repeats, a five-point labelled question, two worked
  examples, the same online (`export_form.py`, `form/make_form.gs`,
  `from_form.py`) and in person (`serve.py`). Rows carry `set` and `anchor`.
  28 tests in `test_form.py`, 23 in `test_rating.py`. 24 responses collected,
  15 usable (2026-10-30).
- **Ratings online** (2026-10-22): the pictures exported for Google Forms, and
  their CSVs read back into `data/ratings.jsonl` with `"online": true`.
- **Pictures and features from one load** (2026-10-03): `tools/rating/capture`
  writes the rating pictures and `data/corpus.json` in one run, both dated;
  `train.py` uses a rating only when its picture is current and its features
  came from the same run.
- **The training pipeline** (`train.py`, 2026-10-01): agreement between raters
  (Krippendorff's alpha, interval, checked against the published 0.849) and
  within them (the repeated pages), per-page means with every rater counted
  once, ridge regression on the nine headless features, 5-fold R² beside
  predicting the mean, held-out permutation importance, the model saved with
  what it was trained on, and a section appended to EVALUATION.md. Since
  2026-10-23: 1–5, each rater rating one set, agreement on the incomplete
  table, the two groups compared on the anchors, and a refusal below 8
  ratings on any page that says how many more are needed. Refuses too few
  pages, and synthetic rows mixed with real ones. 37 tests, all on synthetic
  ratings, 2026-10-23; on real ratings since 2026-10-30.
- **The page-side features**, raw: `interactive`, `links`, `inferred`,
  `text_density` (characters per 1000px² of the viewport), `max_depth`,
  `overlays`, `form_fields`, `dead_link_ratio`, `reading_grade` — nine — plus
  the raw counts they are built from: `controls`, `dead_links`, `link_share`,
  characters, words, sentences, syllables. `interactive` and `links` are
  disjoint, so nothing is counted twice. 29 tests, arithmetic and browser.
- **The corpus**: 50 pages — 21 public, 21 demo, 5 ours, 3 target — in
  **both environments** (2026-09-21). Spiegel failed on DNS headless and read
  in the host; 16 pages differ between environments, none on `overlays`
  (`tools/evaluation/collect_corpus`, `data/corpus.json`).
- **Labels**: `data/labels.json`, from `tools/evaluation/label_corpus`. Raw
  counts per flow — steps, retries, verification failures, recovery, seconds —
  on the page each flow starts from. **4 of 50 pages labelled**; 43 have
  features and no label.
- **Provisional level rules** (2026-09-25): `rules.py`, 24 scripted-telemetry
  tests, 6 more through the loop and the app. Every decision is logged beside
  the telemetry. Guesses, marked as such everywhere.
- **Channel B**: the overlay sends telemetry on every step response and on a
  3s timer; the loop pairs each sample with the page features of that step and
  appends a row to `data/steps.jsonl` (`backend/estimator/pairing.py`). 14
  tests: 8 on the pairing, 6 driving the built overlay in a browser.

**Open — Nahail's call**
1. ~~**No score, and deliberately so.**~~ **A page score exists since
   2026-10-30**, from people's ratings of pictures. There is still no score from
   what a person does, and nothing fuses the two: the rules take the stronger of
   them. CLAUDE.md's table says "fuses"; that is not built.
1b. **Three more usable Set 2 raters** bring every page to the floor (RUNNING.md,
   *Retraining the estimator*). Until then the model on `main` is under it.
1b2. **Pictures of text are still unseen, and now measured as such** (2026-11-05). On
   the 15 rated Pakistani sites the live model is a third of a point calmer than people
   (error 0.61, Spearman 0.28), and no arm, with or without the five visual features,
   orders them better than their average. `image_area` and `motion` carried nothing.
   Seeing words set in pictures would mean reading text out of images: a new dependency,
   past the freeze, so not proposed. Whether to refit the nine on Sets 1 to 3 is flagged.
1c. **Who the raters are.** 13 of 15 aged 18–24, 10 of 15 in computing, judging a
   picture rather than using a page, and none from the audience. Set 2's five
   are the less technical group (four of five, against one of Set 1's ten).
1d. **The features and what raters saw do not line up.** Raters judge the
   viewport; `links` and `interactive` count the whole page. BBC News has 106
   links and looks calm. Counting them per viewport is untested, and would
   mean recapturing the corpus.
2. **One feature still carries almost no signal**: `overlays` is 0 on 39 of the
   50 pages headless (37 of 45 when this was written), and its coefficient in
   the trained model is +0.004. The thinness is honest: it was a corpus of
   demonstrations of modals rather than a sample of pages that have them.
   `inferred` is nonzero on 17 of 50.
3. ~~**`links` and `interactive` are nearly the same signal.**~~ **Settled
   2026-09-20d, twice.** Merged in the morning on the 20-page corpus, split
   again the same day on the 45-page one, where nine of the 44 pages with any
   controls sit under `link_share` 0.6 — a login at 0.00, a 15-field practice
   form at 0.083, the railways calendar at 0.182. Both counts still travel in
   every row either way.
3b. ~~**Nine features, 50 rows, 4 labels.** Nothing can be fitted to this. All
   four labels are passes; one is the rig built to fail and one is a single
   live run. More labels need more *plans*, not more runs.~~ **People's ratings
   replaced labels as the target on 2026-10-30.**
3c. ~~**`text_density` assumes the top of the page.**~~ **Fixed 2026-09-30**
   and the corpus re-collected: where a drive scrolled, density rose 20–88%
   with the same characters.
3d. ~~**The host lays pages out at 1263px.**~~ **Fixed 2026-09-30.** Headless
   and host now differ on density on 5 of 48 pages, not 9 of 49. Three are
   drives reaching different states, one is a live page changing, and
   **lite.cnn.com is unexplained**: same characters, 5% more on screen headless.
3e. **The driven rows depend on the drive reaching its state in time**, and
   three did not agree between environments this time. For the same state,
   overlays agree exactly. A drive that checked it had arrived would stop this
   being noise in the estimator's training data.
4. **Reading grade is the narrowest real spread** (3.91–13.68, CV 0.27) and
   the most heuristic number here: block-counted sentences and a vowel-group
   syllable counter (DECISIONS.md).
5. ~~**Nothing consumes either channel.**~~ **Provisional rules consume both
   (2026-09-25)**: page features set the starting level, telemetry folds and
   restores it (`rules.py`, DECISIONS.md). Since 2026-10-30 the trained model
   sets the starting level, checked against the rules' 48 logged start decisions
   (EVALUATION.md, 2026-10-30b), and the telemetry half is unchanged: every number
   in it is still a guess. **Nahail has not reviewed either.**
6. **No user data exists.** Every telemetry number so far came from a test
   driving a browser. Whether any of the five separates a page someone coped
   with from one they did not is the whole question and is unmeasured.
7. **The definitions are starting guesses**: 8px of movement, ~120° of turn, a
   3s timer, "re-read" as the pointer re-entering the text. All in
   `frontend/src/telemetry.ts` so they can be moved together.
8. **`data/steps.jsonl` grows without bound** and has no rotation.
9. **The two-sets design is in Nahail's area and Nahail has not reviewed it**
   (2026-10-23): the floor of 8 ratings per page, agreement on an incomplete
   table, and what "the groups rate alike" means — a mean anchor difference
   under 0.5 and Mann–Whitney p not below 0.05, reported but not acted on.
   What to do if they are not alike is open (DECISIONS.md, *Two sets of 30*).

**Blocked**
- Nothing.

---

## Shared contract — all three owners · `shared/`, `CONTRACT.md`

**Done**
- **Teach a task and undo** (2026-11-10): `teach.watching.kept` and `start_again` (optional),
  and `teach.answer.action` `undo` and `restart` (two more values). Additive; pending Nahail and
  Aly.
- **Show me once** (2026-11-04): six new message types (`teach.start`, `teach.answer`,
  `teach.watching`, `routine.export`, `routine.file`, `routine.import`), the optional
  `history.offered.routines`, `task.start.routine` and `step.presented.routine`, the shape
  `TaughtTile` and the error code `ROUTINE_NOT_READ`. All additive; pending Nahail and Aly.
- Both schema files mirror every message. `step.failed`, `findings` and
  `history.offered` added; `history.offered` recorded as pending
  ratification with its reasoning and costs.
- **`Finding.values`** added 2026-09-19: every value for a label, beside the
  one-line `value`. Additive and optional, which CLAUDE.md allows without a
  ratification session — a sender that omits it means `[value]`.
- **`Telemetry.answered`** added 2026-09-20, same rule: true on the sample
  that goes with the response, absent on a timer sample. CONTRACT.md now also
  says how each of the five numbers is measured.

**Open**
- ~~`telemetry` is specified and nothing sends it.~~ **Sent since
  2026-09-20**, and recorded. Nothing reads it back yet, which is the
  estimator's item and not the contract's.
- The examples for `step.presented` ("Not now") and `help.requested` ("Can
  you click it for me? I'll carry on from there.") no longer match what the
  system says. Left for the ratification session.

**Blocked**
- **Ratifying `CONTRACT.md`**, a draft since 2026-09-04, including
  `history.offered`. **Blocked on Nahail, Raham and Aly meeting together** —
  the one item in this file that genuinely cannot move until specific people
  act.

---

## Evaluation · `EVALUATION.md`

**Done**
- Benchmarks, ablation, A/B, costs, six cases of verification passing wrongly,
  the live-site entries.
- **Every table mapped to a committed script** (`tools/evaluation/`), except
  three recorded as having none.
- **The owed LLM run** (2026-09-17b), the unpressable endings (2026-09-17c),
  and the formatter measurement (2026-09-17d).

**Open**
- **The stronger-model ablation has not been run.** Previously "blocked on a
  paid API key". It is not blocked: it needs roughly 100 model requests, which
  a free tier spreads over several days and a paid key does in one sitting.
  Which free-tier limits apply is uncertain — this file and EVALUATION.md have
  recorded contradictory quotas. The 2026-09-17 run hit no rate limit.
- No LLM run against the billing flow. No LLM baseline on an unseen goal.
  Neither is blocked.
- ~~**The 5.9s hardcoded figure does not reproduce** and is corrected; its
  cause is not established.~~ **Explained 2026-09-18** as far as this machine
  allows: 3.01s, 3.93s and 6.85s in one day on one tree is a 2.3x
  environmental spread, and 5.93s sits inside it (2026-09-17h). Steps and
  model calls lead every result now; wall clock follows with n, range and
  conditions (DECISIONS.md). **The audit is done**: no conclusion is
  withdrawn, the ~25s overlay-detection cost stands on its mechanism rather
  than its seconds, and the per-phase perception deltas (0.19s against 0.22s)
  are withdrawn as a difference. The LLM timings from 2026-09-05 were taken
  the same way and have not been re-run, so their absolute seconds are not
  today's.
- **Two limitations are now stated rather than implied**: what environment a
  perception figure was measured in, and what a wall clock from this machine
  is worth.
- **The corpus is 50 pages.** Enough to choose features, to show which carry no
  signal, and to bound one threshold; thin for a score, which is why the model's
  folds run from 0.06 to 0.72. Five rows are pages we wrote and **21 are demo
  sites**, so a feature that separates them from the world may be measuring
  our HTML habits or a component gallery's. Every row says which it is.
- **Both detector thresholds are measured and the rest are not.**
  `MIN_COVERAGE` (0.27 since 2026-09-30, the middle of the gap) and `MIN_STACK_LEVEL` (5, bounded
  3–2001) against 50 pages (2026-09-20e); the telemetry constants and every
  definition in `page_features` remain as chosen.
- ~~**The first `y` exists and is not usable yet**: 4 of 50 pages.~~ **People's
  ratings are the `y`** since 2026-10-30, on all 50.
- ~~Evaluation scripts record a number and nothing about the conditions.~~
  **Fixed 2026-09-17**: every script prints its conditions and the three that
  write result files record them (`tools/evaluation/conditions.py`). It
  immediately showed the same benchmark at 6.85s where it had been 3.01s
  hours earlier, so **the 5.9s is now best explained as the machine, not the
  code** (EVALUATION.md, 2026-09-17h). Any duration from this machine reads
  ±2x without a conditions block beside it.
- EVALUATION.md still contains statements its later entries contradict,
  listed in its 2026-09-17 entry.

**Blocked**
- Nothing.

---

## Infrastructure

**Done**
- **Three replicas** and one live flow; `run.ps1` / `run.sh`; `tools/screen_site.py`,
  `tools/mock_backend.py`, `tools/screenshots.py`, `tools/record_demo.py`,
  `tools/evaluation/`, `spike/`.
- The test suite from the repo root; `test_terminal_states.py` builds the
  overlay from source.
- **`README.md` installs and runs the project from nothing** (2026-09-23):
  prerequisites with versions, a check after each step, both shells, and the
  four failures a newcomer actually meets. `frontend/README.md` matches the
  project as of 2026-09-17.
- **`DEMO.md`** — the five-minute demo, with a fallback for every part of it
  that can fail, resting on the six clips `tools/record_demo.py` makes in `demo/`.

- **A Windows installer** (2026-11-13, `feat/infra-installer`, not merged).
  `backend/venv/Scripts/python tools/build_installer.py` builds
  `.scratch/installer-build/dist/SIMBA-Setup-<version>.exe`: Electron plus the Windows
  embeddable Python 3.12.10 with `backend/requirements.txt`, no PyInstaller. Installed,
  the host starts the bundled backend, both ports are random per launch on 127.0.0.1,
  and everything it writes goes to `%APPDATA%\SIMBA`. 199.6 MB; install 261 s, cold
  start 6-7 s warm and 17 s on the first launch, on a loaded machine.
  `tools/evaluation/installed_app_run.py` repeats the whole check. `docs/why-desktop.md`
  is the report's page on why SIMBA is a desktop app.

**Open**
- **The installed app has no model key** until first-time setup saves one, or one is
  put in `%APPDATA%\SIMBA\.env` (`SIMBA_ENV_FILE`, 2026-11-13).
- **The installed app starts no replica**, so registration and billing, which run on our replicas,
  cannot run from it. Flagged 2026-11-13.
- ~~If the installed host crashes, its backend is not stopped~~ **Done 2026-11-13**:
  the backend waits on its host and ends 0.22 s after it (EVALUATION.md, 2026-11-13e).
- ~~Two copies of the installed app can be open at once~~ **Done 2026-11-13**: a
  second launch ends in under a second and brings the open window forward.
- No CI. The Electron tests skip silently without a host.
- Nothing supervises the Electron host.
- `test_levels.py` measures `dist/`, which can be stale.
- **No formatter or linter.** `black` would reformat 46 of 57 Python files;
  `ruff` reports 69 findings. Adopting them is for all three owners.
- ~~The venv is Python 3.12.3; `CLAUDE.md` says 3.11.~~ **Settled 2026-09-30**:
  CLAUDE.md says 3.12.
- `main` has `feat/multi-october-fifth-rows`, merged and pushed 2026-10-06
  after a clean full suite: whole rows, the mock's health check, the clips'
  records, the button approval, the window waited for, the fastest named, the
  kill-command rule, and the non-table limitation.
- ~~**The demo recordings show the old closing screen**~~ **Re-recorded
  2026-10-05** on our copy (EVALUATION.md, 2026-10-05d). Still not committed:
  a fresh clone has to record them.
- ~~**The demo recordings predate the questions**~~ **Re-recorded 2026-10-01**
  on our copy, answering the questions. They run at the copy's pace, about
  twice the live site's, and show invented trains; DEMO.md says so. `demo/` is
  not committed, so a fresh clone has to record them again.
- ~~**Most existing tests write to the system temp directory.**~~ **Fixed
  2026-10-03**: the root `conftest.py` sets `--basetemp` to `.scratch/pytest`;
  `test_basetemp.py` holds it.
- ~~**`feat/orchestrator-preview-capture` is committed and deliberately unmerged**:
  it keeps the site view repainting while it is photographed, and it stays out
  of `main` until the 100% capture rate is measured for real (see 2026-09-27
  above).~~ *Superseded 2026-10-17: measured again, the repainting made no
  difference; `browser.capture_site` asks again instead. The branch was deleted
  the same day.*
- **The demo recordings must be made before a demo**, on a machine with the
  stack up: `demo/*.webm` is gitignored, so a fresh clone has no fallbacks
  (DECISIONS.md, 2026-09-23).
- `tools/evaluation/host_overlay_run` drives the overlay of a running stack,
  which is how an interface claim gets checked live. It presses the step's own
  primary action and nothing else.
  `tools/evaluation/person_details_stack_run` is the one that can answer a
  question — it fills a box or presses a named answer — and is what the
  2026-09-30 live runs used.
- ~~**`replicas/railways/` is not started by the launcher**, deliberately:
  `railways` means the live site. The tests start it themselves; by hand it is
  `PORT=5200 python replicas/railways/app.py`. Nothing in `run.ps1` or
  `run.sh` opens the window on it, so watching the trip planner in the real
  overlay means watching it against the live site.~~ **Both launchers do now**:
  `railways-local` starts our copy and sends train goals to it; `railways` still
  means the live site.
- **The home screen's cards now lead into questions.** Each card sends its own
  words as the goal, and "Check my electricity bill" does not name a bill — so
  pressing it asks for the reference number, and a demo has someone type
  fourteen digits. Options: leave it; put the worked example's number in the
  card, which makes the card read like a form; or drop the card's goal and let
  it only open the ask box. Recommended: leave it, because a card that started
  looking up a number nobody gave is the defect this change exists to remove.
  DEMO.md and RUNNING.md now say it happens. **Aly's call.**

**Blocked**
- Nothing.

## 2026-11-15 — `feat/orchestrator-calm-planner`

- **Done:** AI planner asks once (read-back, then safe moves run by themselves), plain-words steps, stops after 3 moves of no progress and offers a helper, 10 s call timeout with resting fallbacks, new first screen ("Where do you want to go?" → "What do you want to do there?"), live page beside the journey, answers name their website. Final screen kept for "Register" (Raham). Typed values now go to the element chosen, not the number (it typed an email into "Last Name" on live Readings).
- **Verified in the real window:** Readings price twice (Rs.3221). Readings sign-up reaches the form but was not run to the account's final screen: the window was minimised mid-run twice.
- **Tests:** planner/loop tests 93 pass; home/sites/own-tiles/copy pass. Full suite not run. Gemini Flash-Lite kept (Raham, billing not set up).
- **Next (step E, with Raham):** 5 demo tasks x3 in the real window; sign-up to final screen; 100/125% pictures; EVALUATION.md numbers; Aly reviews frontend, Nahail the dead-link change.
- **2026-11-16 (later):** a goal naming a listed site in words ("...on readings") now goes to that site's AI planner instead of "I can't do that yet" (`catalogue.named_in`, `app.site_for`). 91 tests pass (catalogue, router, payment method). Restart `run.ps1` to pick it up.
- **2026-11-16 (card payment):** SIMBA now pays by card itself behind a pay screen (`payment.py`, `loop._Run.pay`; DECISIONS.md; CLAUDE.md rule rewritten, pending Nahail and Aly). 35 new tests in `test_card_payment.py` against real Chromium and the billing copy's test gateway; 64 payment tests pass. `run.ps1` turns the test gateway on. "Another website" button removed; placeholder "Type a website, then what to do there". Model switched to `google/gemini-2.5-flash` (OpenRouter). Not yet seen in the real window with a card; frontend tests being re-run.
