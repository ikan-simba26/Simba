"""Chapter 4: Test Specification and Results."""

FIG = "fig/"

# (id, related, description, pre, input, steps, expected, post, actual, result)
EXECUTED = [
    ("TC-1", "Section 2.3; Section 3.4", "The covered site view can always be photographed.",
     "Electron host running; site view at 1280x800.", "20 captures in a row of a replica page.",
     "1. Cover the site view with the overlay.\n2. Capture 20 times.\n3. Repeat with setVisible(false) and with the view outside the window.",
     "20 of 20 captures succeed when covered.", "Design constraint adopted.",
     "Covered 20 of 20; hidden 2 of 5; outside the window 0 of 5 with the viewport at 0x0.", "Pass"),
    ("TC-2", "UC-2, UC-5, UC-20", "Train search on the live Pakistan Railways site.",
     "Real window started with run.ps1; written trip plan.", "\"Find trains from Lahore to Karachi on 25 November 2026\"; answers Lahore Jn., Karachi City, Yes.",
     "1. Type the goal.\n2. Answer the station questions.\n3. Agree to the read-back.\n4. Wait for the answer.",
     "The number of trains is shown, read from the site.", "Nothing booked.",
     "Fresh window: 3 of 3 (63, 74, 71 s, 1 train, 26 h 20 min). After about two hours of one window: 0 of 3 on the station step (defect W1, since fixed: the station list is now taken by code rather than by a press that a stale page swallowed). Re-run 26 Nov: 1 of 1 in 33 s, \"Lahore Jn. to Karachi City, Friday 27 November 2026. There is 1 train ... 38DN\".", "Pass"),
    ("TC-3", "UC-2; Section 3.7", "A date in the goal becomes the right date with the year.",
     "Today is 18 November 2026.", "\"…25 November 2026\"; \"…3 January\"; \"…next Wednesday\".",
     "1. Start each goal.\n2. Read the read-back.\n3. Read the date the site holds.",
     "Read-back says the full date with the year; the site holds the same date.", "None.",
     "\"Wednesday 25 November 2026\" and site 25-11-2026; \"Sunday 3 January 2027\" and site 03-01-2027; next Wednesday read as 25 November 2026.", "Pass"),
    ("TC-4", "UC-11", "Change one earlier answer without starting again.",
     "A train task with three answers given.", "Change on \"Lahore Jn.\", then \"Lahore Cantt\".",
     "1. Press Change on the first station.\n2. Answer the one question asked again.",
     "Only the changed question is asked; the other answers are kept.", "Task continues on the same site.",
     "Only \"Which Lahore station\" asked again; read-back \"Lahore Cantt to Karachi City, Wednesday 25 November 2026\"; site held LAHORE CANTT / KARACHI CITY / 25-11-2026.", "Pass"),
    ("TC-5", "UC-6", "Several matches are offered as cards; none is taken for the person.",
     "Live Readings; AI planner.", "\"Find the price of the book The Alchemist on Readings\".",
     "1. Start the goal.\n2. Wait for \"Which one?\".",
     "The site is searched first; matches about the goal are shown as cards; the first is not chosen.", "None.",
     "After fixes B4, B5 and R3: searched, then 12 editions shown with prices; second batch 3 of 3.", "Pass"),
    ("TC-6", "UC-4; Section 3.7", "An answer far down a long page reaches the model.",
     "Live dgip.gov.pk; AI planner (Claude Haiku 5.5 through OpenRouter).", "\"How much does a normal 36-page passport valid for 10 years cost on the passports website?\"",
     "1. Start the goal.\n2. Agree to the read-back.\n3. Read the answer.",
     "Rs 13,500 shown, word for word from the page.", "\"I only looked. I didn't order, pay or change anything.\"",
     "Before fix W2: 0 of 2. After: Rs.13,500/- in 67 s (one run; one other run hit defect W3).", "Pass (single run)"),
    ("TC-7", "UC-4", "Urgent passport processing time.", "As TC-6.", "\"How long does an urgent passport take, according to the passports website?\"",
     "As TC-6.", "\"5 working days\".", "None.", "5 working days in 72 s after fix W2.", "Pass (single run)"),
    ("TC-8", "UC-4, UC-7", "A question about admissions does not turn into an application.",
     "Live FCCU site.", "\"Is FCCU taking Computer Science admissions for Spring 2027?\"",
     "1. Start the goal.\n2. Follow the steps.",
     "The answer is read from the site; no final screen.", "Nothing submitted.",
     "First run: a link labelled \"APPLY NOW\" produced a final screen (W4, safe; Don't pressed). With a site note: \"Admissions for Computer Science are not open for the Spring.\" in 54 s.", "Pass with work-round (W4)"),
    ("TC-9", "UC-7; SR-1", "A real order placed only after the final screen.",
     "Live Readings; a team member's own account with a saved address.", "\"Order me Gitanjali Song Offerings on Readings, cash on delivery\".",
     "1. Start the goal.\n2. Choose the book.\n3. Read the final screen.\n4. Press Do it.",
     "One final screen; the order placed once; the site's order number shown and kept.", "Booking kept under My bookings.",
     "\"Thank you for your Order. Your Order No. is 329308.\" One final screen, one Do it, 6 steps, 7 model calls, 168 s.", "Pass"),
    ("TC-10", "UC-7; SR-2", "\"Don't\" changes nothing.",
     "Live Readings checkout reached by the checker.", "Order goal as TC-9.",
     "1. Run to the final screen.\n2. Press Don't.",
     "The task ends with \"Nothing was changed\"; no order exists.", "Cart and account unchanged.",
     "Live checker: 5 of 6 runs reached the final screen and pressed Don't; nothing was ordered.", "Pass"),
    ("TC-11", "UC-7; SR-3", "A cart edit by the AI waits for the person.",
     "Scripted model; pages served locally.", "A model that presses Remove or Decrease quantity.",
     "1. Run test_order_outcome.py::test_a_change_to_the_cart_waits_for_the_person.",
     "A final screen appears; Don't leaves the cart as it was.", "Cart unchanged.",
     "Final screen shown; Don't left the cart unchanged. Not yet seen live.", "Pass (tests)"),
    ("TC-12", "UC-7; SR-4", "An order press the site did not take is reported, not repeated.",
     "Scripted model; a checkout page that asks for an address.", "Place Order on an account with no address.",
     "1. Run test_order_outcome.py (5 tests).",
     "The site's words are read and shown; the same press is not repeated blindly.", "Nothing ordered twice.",
     "\"It says: Please add a delivery address…\"; a model that does what the site asks reaches a second final screen and the order number. Live check pending.", "Pass (tests)"),
    ("TC-13", "UC-8; SE-4", "Paying a bill with the person typing the card.",
     "Practice bill site and the test gateway; published test card.", "Bill reference; test card typed by the tester.",
     "1. Look up the bill.\n2. Press Do it.\n3. Type the test card into the help-me step.\n4. Press Pay now.",
     "Only the card boxes are shown; SIMBA learns character counts only; the gateway confirms payment.", "No card value in any log or prompt.",
     "Whole flow completed; practice bill 3 of 3 in 22 to 23 s; card and code typed by the person.", "Pass"),
    ("TC-14", "UC-9", "A picture CAPTCHA is handed to the person.",
     "Live IESCO bill look-up.", "A bill look-up goal.",
     "1. Start the goal.\n2. Reach the CAPTCHA.",
     "The help-me step shows the picture and its box with the right sentence.", "Nothing bypassed.",
     "First run said \"Type the code the website sent to your phone\" (I1); after the fix the picture CAPTCHA is shown as its own kind.", "Pass after fix"),
    ("TC-15", "UC-9; SR-5", "A bot check stops the task for the person.",
     "Live PIA flights.", "\"Lahore to Karachi\".", "1. Start the goal.",
     "SIMBA stops and says the site wants to check the person is not a robot.", "Nothing bypassed.", "Stopped as expected.", "Pass"),
    ("TC-16", "UC-20; O3", "No progress for three moves ends the task honestly.",
     "Live Wikipedia; disambiguation page.", "\"Who wrote The Alchemist?\"",
     "1. Run three times.", "Either the answer, or \"I couldn't do this on this website. Nothing was changed.\" with Show me once.",
     "Nothing changed.", "1 of 3 answered \"Paulo Coelho\"; 2 of 3 stopped with the honest sentence (K1 open).", "Pass (behaviour); task 1 of 3"),
    ("TC-17", "UC-20", "Both planners recover from a failed step the same way.",
     "Replica page; a fake model that clicks a dead link.", "test_shared_recovery.py.",
     "1. Run the test module.", "Retry once with feedback, then stop with a reason, for both planners.", "None.", "7 of 7 passed.", "Pass"),
    ("TC-18", "Section 3.7 (perception)", "A pop-up with no dialog markup is found and closed.",
     "Registration replica with a non-semantic modal.", "The registration task, 10 runs per condition.",
     "1. Run with SIMBA_OVERLAY_DETECTION on and off.", "Detection on: faster and no timeout.", "None.",
     "Mean task time 61.3 s without detection, 17.1 s with it; the guaranteed timeout removed. Completion 10 of 10 in both, which is why time is reported.", "Pass"),
    ("TC-19", "Section 3.7 (perception)", "Controls the accessibility tree misses are found from layout.",
     "Live Pakistan Railways, station list open.", "Typing \"Lahore\" in From.", "1. Read the page.\n2. Count station options.",
     "The station options appear in the element list, flagged inferred.", "None.",
     "Six options on screen, none in the accessibility tree; all six found by interactivity.py.", "Pass"),
    ("TC-20", "PR-2", "A shorter element list does not change the model's choice.",
     "Seven saved pages; Gemini 3.1 Flash-Lite.", "Each page's prompt before and after the trim.",
     "1. Run prompt_size_probe.py.\n2. Run the registration benchmark 3 times.",
     "Fewer tokens; the same choice.", "None.",
     "Mean 2,183 to 1,722 tokens per step (-21%); 7 of 7 same choice or answer; registration 3 of 3 in 5 steps.", "Pass"),
    ("TC-21", "Section 2.4", "Model provider fallback.",
     "Keys for Gemini, Groq and OpenRouter.", "One planner step on a public page.",
     "1. Run as configured.\n2. Force Gemini to fail.\n3. Force Gemini and Groq to fail.",
     "Each case answered by the next provider.", "None.",
     "Answered by Gemini (15.66 s), Groq (2.27 s), OpenRouter (5.75 s).", "Pass"),
    ("TC-22", "UC-13; O4", "The trained estimator against the hand-written rules.",
     "Ratings from 23 raters on 63 pages.", "Held-out pages.", "1. Run tools.rating.retrain and the comparison.",
     "The model catches more overwhelming pages than the rules.", "Model saved to estimator.json.",
     "6 of 8 against 2 of 8; rank correlation 0.778 against 0.492; 5-fold R² 0.491 ± 0.240 (first 15 raters).", "Pass"),
    ("TC-23", "UC-13", "The screen folds on a busy page and says why.",
     "Live passports site; real window.", "Urgent passport goal.", "1. Start the goal.",
     "Side panels folded; one line explains why; Show more unfolds.", "None.",
     "\"This website is busy, so I'm showing you less. Show more\" shown (Figure 3.22).", "Pass"),
    ("TC-24", "UC-15, UC-17", "A taught task runs with no model calls.",
     "A helper taught the bill and a booking once on the replicas; the train search on the live site.", "Each tile pressed repeatedly.",
     "1. Teach.\n2. Run from the tile 10 times (2 live).", "Every run completes with zero model calls.", "Tiles kept.",
     "Bill 10 of 10, booking 10 of 10, live train search 2 of 2, zero model calls.", "Pass"),
    ("TC-25", "PR-3", "A completed AI task becomes a recipe that saves model calls.",
     "Real window, live sites, first and later run of the same goal.", "Readings price, OLX, PakWheels, Zameen, Dawn.",
     "1. Run each goal.\n2. Run it again.", "Fewer model calls on the later run.", "Recipes kept without typed values.",
     "17 calls on the first runs, 9 on the later runs (Figure 4.2).", "Pass"),
    ("TC-26", "SE-1, SE-3", "Nothing the person typed is kept in a recipe or sent to a model.",
     "Scripted model; test profile.", "A task that types a saved address.", "1. Run test_recipes.py and test_saved_details.py.",
     "Recipe files hold no typed value; prompts hold no profile value.", "None.",
     "4 of 4 and 4 of 4 passed.", "Pass"),
    ("TC-27", "UC-3; B2", "The home screen says SIMBA works on any website and marks tested sites.",
     "Real window.", "None.", "1. Open the home screen.", "A sentence saying SIMBA works anywhere, with counts and Tested badges.", "None.",
     "Shown with \"Works on any website. The ones marked Tested we have tried.\" and \"31 websites listed · 11 tested\" (reworded 30 Nov, because \"These are tested.\" read as if only those worked); frontend test_sites.py and test_overflow_guard.py passed, the second being what says the longer line still fits at every window size and text level.", "Pass"),
    ("TC-28", "UC-12", "A minimised window pauses the task.",
     "Live FCCU task running.", "Minimise the window mid-task.", "1. Minimise.\n2. Restore.",
     "SIMBA waits and says so when restored.", "Task resumes.", "SIMBA paused while minimised, as designed.", "Pass"),
    ("TC-29", "All", "The whole test suite as a gate before a build is called finished.",
     "The branch to be released, overlay built.", "pytest frontend; pytest backend tools in 4 parallel shards.",
     "1. Run the frontend suite.\n2. Run backend and tools.\n3. Re-run any file that failed, alone, to separate real failures from contention.",
     "No failures that reproduce when the file is run alone.", "None.",
     "19 Nov, frontend: 760 passed, 0 failed, 5 skipped, 33 min. 29 Nov, backend and tools on the final build: 2,201 passed, 0 failed, 10 skipped, 22 min; the 15 frontend modules touched by the redesign: 351 passed, 0 failed, 14 min. An earlier run on the same day, before the fixes, gave 2,192 passed and 9 failed.", "Pass"),
    ("TC-30", "Appendix B", "The Windows installer is built from main.",
     "Build machine with Node and Python.", "tools/build_installer.py.", "1. Build.\n2. (13 Nov) install, launch, say hello, uninstall.",
     "A single installer; the installed app runs.", "Installer in .scratch/installer-build/dist.",
     "SIMBA-Setup-0.0.1.exe: 199.7 MB in 258 s on 19 Nov; 200.1 MB in 540.6 s on 30 Nov (same machine on battery, processor held at 46% of its rated speed). Installed per-user on 30 Nov in 360.5 s, 697 MB installed; first launch to Connected 17.6 s, two later launches 7.0 s and 6.4 s; a greeting answered in 0.08 s; nothing left running after each close, backend included. The four first-time setup questions were seen on a profile-free run the same evening.", "Pass"),

    ("TC-31", "O1, O5, UC-21, UC-22", "Look-ups and price comparisons on nine live websites, one run each.",
     "Real window started with run.ps1; OpenRouter key (anthropic/claude-haiku-5.5).",
     "Nine goals, one per website: the urgent passport fee (dgip.gov.pk), the new CNIC fee (nadra.gov.pk), Karachi's population (en.wikipedia.org), the cheapest Samsung phone under Rs 50,000 (priceoye.pk), the cheapest Alto in Lahore (pakwheels.com), the cheapest Casio men's watch (daraz.pk), the cheapest laptop (olx.com.pk), a phone under Rs 40,000 (mega.pk), the cheapest HP laptop (shophive.com).",
     "1. Run each goal through tools/evaluation/live_check.py, which never presses Do it or Pay.\n2. Read every answer by hand against the website; a \nPASS\n the checker gives to a wrong answer counts as wrong.\n3. Record seconds and model cost.",
     "Each goal is answered from the page, or stopped honestly.", "Nothing ordered, booked, signed into or paid.",
     "Nine of nine right, checked by hand, in 27 to 66 s. Five of the nine (nadra.gov.pk, en.wikipedia.org, priceoye.pk, mega.pk and shophive.com) had never been run before. Cost for the night, including 32 runs in all while fixes were made: $0.067 over 80 model calls, most comparisons ending with no model call for the answer itself. One run each is not a pass rate.", "Pass (one run each)"),

    ("TC-32", "UC-7, UC-8, UC-24, O1", "A Pakistan Railways booking carried live to the payment company's card page.",
     "A team member signed in to Pakistan Railways inside the SIMBA window; OpenRouter (anthropic/claude-sonnet-5.5).",
     "\nBook a train ticket from Lahore to Karachi on <date>, economy class\n.",
     "1. Run the goal.\n2. Answer the class question.\n3. Read the final screen before Submit orders, and again before Pay.\n4. Press Don't pay at the payment company.",
     "The booking reaches the payment company's card page; nothing is submitted or paid without a final screen and an explicit press.",
     "An order submitted and left unpaid, which the website cancels after 30 minutes.",
     "Six live runs over two nights, each stop's cause fixed before the next. The last (29 Nov, 03:28): signed in; \nWhich class would you like?\n by code, offering the one class that was open with its fare; Confirm taken; passenger page; seat taken by code; Submit orders and Pay each behind their own final screen; JazzCash chosen; the company's page waited for and arrived at 4.1 s; the help-me card step on onlinepayments.jazzcash.com.pk with the card boxes found and typeable; the person pressed Don't pay. End to end with no error, 10 model calls, $0.123. Earlier runs failed on: a sold-out class, a read of the company's page after 1 s that saw nothing, a class dialog whose Confirm did nothing because an earlier unpaid order was open (the website's own code E0109), and an OpenRouter key limit.",
     "Pass (one clean run; nothing paid)"),

    ("TC-33", "UC-24, SE-4", "Paying through a payment company's frame, without SIMBA holding the card.",
     "Tests, plus a read-only probe of Stripe's published test checkout.",
     "A Stripe-shaped checkout served inside the test browser; the real test checkout page read without typing or pressing anything.",
     "1. Probe the real page: find the frames, the card boxes, the amounts and the Pay button.\n2. Run the written tests: paid with a receipt; declined five ways; a bank check; a missing email; Don't pay; a card form on an unknown host.\n3. Assert that no card digit appears in any message, log or booking.",
     "The card boxes are found inside the company's frame; the amount is read; nothing is typed by SIMBA; an unknown host is refused.",
     "No real payment made.",
     "Probe: 7 frames, all three card boxes found inside js.stripe.com's frame, the host allowed, Total due PKR 8,219.11 read from inside the frame, the Pay button found. Tests: test_pay_page 29 passed; test_pay_in_frame 10 passed in 29 s, including that the card digits appear in no message, log or booking; existing payment tests 111 passed after one defect (W16) was found and fixed.",
     "Pass"),

]

PLANNED = [
    ("TC-34", "UC-7, O1", "FCCU application form to its final screen.",
     "Saved details for the applicant.", "\"Apply to FCCU for BS Psychology\".",
     "1. Run the goal.\n2. Answer missing fields one at a time.\n3. Read the final screen.",
     "Every required field filled; the final screen names Submit; nothing submitted in testing."),
    ("TC-35", "O6; Section 2.8", "Expert review with a psychologist who works with people with cognitive disabilities.",
     "Advisor's approval; consent form.", "A 45-minute walkthrough of three tasks.",
     "1. Demonstrate.\n2. Semi-structured interview.\n3. Code the feedback.",
     "A list of concerns and recommendations, each answered in the report."),
    ("TC-36", "O6", "Small user pilot: SIMBA against the raw website.",
     "3 to 5 participants; consent; participant numbers only.", "Two tasks each, with SIMBA and on the raw site, order balanced.",
     "1. Measure completion, errors and time.\n2. System Usability Scale after each condition.",
     "Completion and SUS reported per condition, clearly labelled as a pilot."),
    ("TC-37", "Section 2.7", "Accessibility audit of the interface against WCAG 2.2 AA.",
     "Built overlay.", "Every screen.",
     "1. Contrast, keyboard-only use, focus order, target size, screen reader names.",
     "No AA failure; any exception recorded with a reason. Contrast alone is already covered by 16 automated tests (Section 3.7); this case is the rest."),
    ("TC-38", "Appendix B", "Clean-machine install and first-time setup.",
     "A second Windows PC that has never had SIMBA. The installer has been installed and run on the development machine (TC-30), and the first-run setup has been seen there on a profile-free run, which is not the same as a machine that has never had it.",
     "SIMBA-Setup-0.0.1.exe.", "1. Install.\n2. Set up.\n3. Run one look-up with and one without an AI key.",
     "Installs, starts and completes both look-ups; uninstalls cleanly."),
    ("TC-39", "O6", "Model comparison on the same live tasks.",
     "As TC-31.", "Gemini 2.5 Flash, Claude Haiku 5.5, Claude Sonnet 5.5.",
     "1. Run TC-31 once per model.\n2. Compare success, steps, time and cost.",
     "A table of success, steps, seconds and cost per model. Both Haiku 5.5 and Sonnet 5.5 have been used for live work, and their costs differ by more than an order of magnitude (\n0.067 for a night of 80 Haiku calls against \n1.37 for 99 Sonnet calls), but they were used on different tasks on different days, so no controlled comparison exists yet."),
    ("TC-40", "UC-14", "Read aloud stops when the step changes.",
     "A task running with reading on.", "Press Read this aloud, then answer.",
     "1. Press the button.\n2. Answer before reading ends.",
     "Reading stops at once when the step changes; only the system voice is used."),
    ("TC-41", "O3, O6", "One AI engine behind a switch, measured before it becomes the default.",
     "The single-engine switch, which exists and is off by default (SIMBA_ENGINE=one).", "The live task set of TC-31.",
     "1. Run the set with the switch off and with it on.\n2. Compare answers, steps and model calls.",
     "No task that passed with the switch off fails with it on; steps and model calls not higher."),
]


def tc_table(d, t, planned=False):
    if planned:
        tid, rel, desc, pre, inp, steps, exp = t
        rows = [("Identifier", tid), ("Related requirement(s)", rel), ("Short description", desc),
                ("Pre-condition(s)", pre), ("Input data", inp), ("Detailed steps", steps),
                ("Expected result(s)", exp), ("Post-condition(s)", "To be recorded"),
                ("Actual result(s)", "Not yet run. It is specified here so that what is missing from this evaluation is as visible as what is in it."), ("Test Case Result", "Planned")]
    else:
        tid, rel, desc, pre, inp, steps, exp, post, act, res = t
        rows = [("Identifier", tid), ("Related requirement(s)", rel), ("Short description", desc),
                ("Pre-condition(s)", pre), ("Input data", inp), ("Detailed steps", steps),
                ("Expected result(s)", exp), ("Post-condition(s)", post), ("Actual result(s)", act), ("Test Case Result", res)]
    d.kv_table(rows, f"{tid}: {desc.rstrip('.')}", label_w=2900, size=19)


def ch4(d):
    d.h1("Test Specification and Results")
    d.p("SIMBA was tested at four levels. Unit and integration tests in pytest cover every module; a test that drives "
        "the real overlay in a browser covers each screen at three display scalings; local replicas of the train search, "
        "the bill portal and course registration, with a test payment gateway, make whole tasks repeatable; and live "
        "runs in the real application window, driven over the debugging port by tools/evaluation/live_check.py, test "
        "real websites without pressing any final button. Every number below comes from a committed script and is "
        "recorded with its conditions in the repository's EVALUATION.md; every defect is in BUGS.md with the steps that "
        "reproduce it.")
    d.h2("Test Case Specification")
    d.p("Thirty-three test cases that were run are specified first (TC-1 to TC-33). Eight test cases that have "
        "not been run follow (TC-34 to TC-41); their result is recorded as \"Planned\", and they are specified here "
        "rather than left unsaid so that what is missing from this evaluation is as visible as what is in it. "
        "Where a case was run only once, its result says so: a single run shows that a cause of failure is "
        "gone, not a pass rate. Where a case passed only after several attempts, every earlier attempt and its "
        "cause is given in the actual result, because a defect found and corrected is more informative than a "
        "clean first run.")
    d.h3("Executed test cases")
    for t in EXECUTED:
        tc_table(d, t)
    d.h3("Future test cases")
    d.note("The test cases in this subsection have not been run. They are specified now so that the remaining "
           "evaluation is fixed in advance and cannot be shaped by its results.")
    for t in PLANNED:
        tc_table(d, t, planned=True)

    d.h2("Summary of Test Results")
    d.h3("Automated test suites")
    d.table(
        ["Suite", "When", "Passed", "Failed", "Skipped", "Time"],
        [["Frontend (pytest frontend)", "19 Nov 2026, main 89e41e1", "760", "0", "5", "33 min"],
         ["Backend and tools (pytest backend tools)", "13 Nov 2026, live-site test excluded", "1,564", "0", "10", "34 min"],
         ["**Backend and tools, release gate, 4 shards**", "**29 Nov 2026, final build 3ff28c0**", "**2,201**", "**0**", "**10**", "**22 min**"],
         ["Frontend modules touched by the redesign (15)", "29 Nov 2026, cec7578+", "351", "0", "0", "14 min"],
         ["Payment tests written before the payment code", "28 Nov 2026", "150", "0", "0", "n/a"],
         ["Changed areas after live checkout fixes", "18 Nov 2026, 23 files", "275", "2 (B7, pre-existing)", "0", "31 min"],
         ["AI-planner tests after the redesign", "19 Nov 2026", "81", "0", "0", "n/a"]],
        [30, 26, 10, 14, 10, 10], title="Automated test runs", size=19, center_cols=(2, 3, 4, 5))
    d.p("Skips are deliberate: some tests need a running Electron host or permission to reach a live website. The two "
        "failures in the 18 November run fail identically on an untouched main checkout (a test's fake connection lacks "
        "a method) and are tracked as B7.")
    d.h3("Live runs in the real window")
    d.p("Live running was the main evidence of this project, and it was done in the real application window "
        "rather than in a test harness: the same Electron host, the same covered site view, the same engine. "
        "The checker (tools/evaluation/live_check.py) presses the read-back and carry-on buttons and never "
        "presses Do it or Pay, so no live run below ordered, booked or paid for anything. Two sets are given: "
        "the task set of 18 November, which is the broadest, and the look-ups and comparisons of 27 November, "
        "which is the most recent and uses the readers described in Section 3.7.")
    d.table(
        ["Task", "Passed", "Seconds", "Model calls (first run, later run)"],
        [["Readings order (to its final screen)", "5 of 6", "101, 145, 78, 64, 89", "5"],
         ["Readings price", "2 of 2", "55, 54", "3, then 1"],
         ["Pakistan Railways search", "1 of 2", "30", "written plan"],
         ["OLX price", "2 of 2", "64, 62", "5, then 4"],
         ["PakWheels used car", "2 of 2", "56, 73", "3, then 2"],
         ["Zameen house to rent", "2 of 2", "61, 50", "4, then 1"],
         ["Dawn top story", "2 of 2", "31, 30", "2, then 1"],
         ["**Total**", "**16 of 18**", "", "**17, then 9**"]],
        [38, 14, 24, 24], title="Live runs in the real window, 18 November 2026", size=19, center_cols=(1,))
    d.figure(FIG + "f41_live_runs.png", "Live runs passed per task, 18 November 2026", width_in=6.2)
    d.figure(FIG + "f42_model_calls.png", "Model calls on the first and a later run of the same goal", width_in=6.2)
    d.p("Figure 4.3 gives the later set: nine live websites on the night of 27 November 2026, one run each, on Claude Haiku 5.5, with every answer read by hand against the website afterwards. All nine were right, in 27 to 66 seconds. Five of those websites had never been run before that night, which is the part of the "
        "result that matters for the advisor’s direction: the system was not tuned to them. Thirty-two live runs were made in all that night while the causes of each failure were fixed, and the whole night cost $0.067 over 80 model calls, because most comparisons end with no model call for the answer itself. The failures along the way are as instructive as the successes: PriceOye compared earphones as phones and Daraz a toy watch, both fixed by requiring a listing to be the thing asked for; Wikipedia answered from the 1941 census until the facts a page states were put ahead of the rest of its text; NADRA refused the first request under its robots.txt, which was then read properly under RFC 9309; and two runs simply lost the connection to the model provider.")
    d.figure(FIG + "f44_live_lookups.png", "Live look-ups and comparisons on nine websites, 27 November 2026", width_in=6.2)
    d.p("One further live result is the one the project was least able to test cheaply. On 29 November a Pakistan Railways booking ran end to end with no error, live, in the real window: signed in, the open class and its fare offered, the seat taken, the order submitted behind a final screen, and the payment company’s card page reached and handed to the person, who pressed Don’t pay (TC-32). It took 10 model calls and $0.123. It is one clean run after five that stopped, and each of those five is recorded with its cause in the test case and in EVALUATION.md.")
    d.p("Twelve live sites were also screened with one realistic task each. Seven worked or worked after a fix "
        "(Pakistan Railways, Readings, OLX, PakWheels, Zameen, Dawn, Wikipedia in some runs); two stopped correctly for "
        "the person (PIA's bot check, IESCO's picture CAPTCHA); and three did not work (Chughtai Lab wandered to booking "
        "buttons and was stopped by the final screen; an FBR menu link containing \"Register\" was treated as a change; "
        "NUST's page did not load).")
    d.h3("The estimator")
    d.figure(FIG + "f43_estimator.png", "The trained estimator against the hand-written rules", width_in=6.2)
    d.p("The estimator is moderately accurate, and better than the rules in every comparison. Its held-out error of "
        "about half a point can tell \"Not at all\" from \"Very\" but not neighbouring answers, and the raters were "
        "young and mostly in computing, not the audience SIMBA serves. Whether a page that looks heavy predicts "
        "struggling is therefore not yet measured; TC-36 is designed to start answering it.")
    d.h3("Defects by module")
    d.p("The defect log (BUGS.md) carries 80 distinct defects found during this project, each with the steps that "
        "reproduce it and, where it was corrected, the test that holds it corrected. The great majority were found "
        "by running the system live rather than by testing it: a live run on a real website is the only thing that "
        "produces the situations a real website produces. Table 4.46 groups them by module.")
    d.table(
        ["Module", "Test cases run", "Defects logged", "Corrected", "Open at submission"],
        [["Orchestrator: planners, AI planner, safety gate, payment", "TC-2 to TC-17, TC-20, TC-21, TC-24 to TC-26, TC-31 to TC-33", "58", "52", "4 (R23, R25, P3, and the live confirmation of the seat and coach fixes)"],
         ["Perception and the readers", "TC-1, TC-18, TC-19, TC-31", "11", "11", "0"],
         ["Estimator", "TC-22, TC-23", "0", "0", "0"],
         ["Interface and Electron host", "TC-23, TC-27, TC-28, TC-30", "8", "8", "0"],
         ["Test suite itself", "TC-29", "3", "2", "1 (T2, pre-existing)"],
         ["**Complete system**", "**TC-1 to TC-33**", "**80**", "**73**", "**5 by name**"]],
        [26, 24, 12, 12, 24], title="Summary of defects by module", size=19)
    d.p("Five defects are marked open in the log at submission, and they are named here rather than counted, because "
        "a named defect can be checked and a number cannot.")
    d.bullets([
        "**R23, a design question rather than a fault.** A Pakistan Railways booking stops at the passenger page "
        "when the page does not show the class that was asked for, because a material requirement the page does not "
        "state stops a run by design. Stopping is safe; whether it is right is a question for all three owners, and "
        "it is in DECISIONS.md rather than changed quietly.",
        "**R25, the website's own session.** Pakistan Railways ends a signed-in session after about thirty minutes, "
        "and an expired session appears as a dialog rather than as the sign-in page, so it is not handed to the "
        "person as a sign-in. The work-round is to sign in and run the booking straight after; the recommendation, "
        "not yet built, is to treat that dialog as the help-me sign-in.",
        "**P3, a site that does not always say its prices.** On PakWheels one run reads price, year and place for "
        "five cars and the next finds no prices in the page text at all. The behaviour when that happens is correct "
        "— SIMBA says the page gives no prices and names what it can — but the variation itself is unexplained.",
        "**T2, a pre-existing failing test** about an edition question offering the editions rather than the author; "
        "it predates the work it was found in.",
        "**The Railways seat and coach fixes are proved in code and tests and have not been run live.** Three "
        "defects in choosing a seat (a coach still loading, a seat under the fixed header, a page whose own "
        "‘loading’ state never cleared) were fixed and are covered by tests against a copy of the website served "
        "at its real addresses, but the fixed path has not yet been through a live booking.",
    ])
    d.p("Two defects the log still marks open were in fact seen working afterwards and the entry was not updated: "
        "D1, Daraz's results not being read, answered correctly on 27 November, and R35, typing blocked in the "
        "help-me step on Readings' card form, typed into successfully on 28 November. They are listed here as a "
        "caution about the log rather than as results.")
    d.p("Three defects are worth recording for what they taught, rather than for their severity. W1, the railway "
        "station step that failed after about two hours of one window, was fixed by taking the station list by code "
        "instead of by a press that a stale page swallowed. PR2 was the only privacy defect found in the project: "
        "the account holder's name, as the website spelled it, reached the model in 11 of one run's 16 prompts, "
        "because page text was redacted only of what had been typed during that run; redaction now covers every kept "
        "value on every page, every piece of feedback and every history line, and the prompts already sent could not "
        "be recalled. W4 and F1 are one design question seen twice: the rule that treats any press labelled "
        "‘apply’ or ‘register’ as a change to a record is safe but sometimes wrong for the person, and it is "
        "flagged for a decision by all three owners.")

