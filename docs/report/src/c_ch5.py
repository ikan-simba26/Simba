"""Chapter 5, references and appendices A to C and F."""


def ch5(d):
    d.h1("Conclusion and Future Work")
    d.h2("Project summary")
    d.ps(
        "SIMBA set out to complete real web tasks for people who find busy websites overwhelming, without taking "
        "decisions, payments or secrets away from them. The finished system does that. A person types what they "
        "want in one sentence, the real website opens out of sight, and SIMBA carries the task out while the person "
        "sees one plain step at a time, makes every real choice, and decides on a dedicated final screen whether "
        "anything is booked, ordered or paid. Cards, one-time codes and CAPTCHAs stay with the person in the help-me "
        "step, and the language model never sees them, nor anything else the person typed.",
        "The evaluation supports the main claims and is candid about the rest. The covered-view design gave 20 of 20 "
        "screenshots where hiding the view gave 2 of 5. Reading layout as well as the accessibility tree found the "
        "six station options the tree missed, and detecting pop-ups structurally cut mean task time from 61.3 s to "
        "17.1 s and removed a guaranteed timeout. The trained estimator caught 6 of 8 overwhelming pages against 2 "
        "of 8 for the rules it replaced. Taught tasks ran 10 of 10 times with no model calls, and recipes learned "
        "from completed tasks roughly halved the model calls on a second run of the same goal, from 17 to 9. On nine "
        "live websites, five of which the system had never seen, every look-up and price comparison was answered "
        "correctly in 27 to 66 seconds, for $0.067 of model calls across the whole night. A Pakistan Railways "
        "booking ran live from the goal to the payment company's card page with no error, and a real book order was "
        "placed through the final screen, cash on delivery, with a team member's own account. The release gate "
        "stands at 2,201 backend and tool tests passing with none failing, and the application installs from one "
        "200.1 MB installer and reaches its first screen in 6.4 seconds.",
        "What is not claimed matters as much. Most of the live results above are one run each, which shows that a "
        "cause of failure is gone, not a rate at which the system succeeds. The Railways booking is one clean run "
        "after five that stopped. Five defects are open by name. The model comparison was never run as a controlled "
        "experiment, and the two studies that would say whether SIMBA actually helps the people it is for — an "
        "expert review and a small user pilot — are specified in Chapter 4 and have not been carried out. The "
        "raters who trained the estimator were young and mostly in computing, which is not the audience either.",
        "Against its objectives, SIMBA meets O1 (real tasks on real websites, including a real order and a live "
        "booking to a payment page), O2 (control), O3 (honest stopping), O4 (adaptation) and O5 (beyond fixed "
        "websites). O6 is met for the measurements that were taken, which are reported here with their failures, "
        "and unmet for the two human studies.",
    )
    d.h2("Problems faced and lessons learned")
    d.lead("Live websites are not test pages.", "Replicas made the core loop reliable, but almost every live site "
           "found a new defect: a search box read as a request for a phone number, a site's own name matched as a "
           "book title, a date picker opening on an unexpected month, an answer sitting beyond the part of the page "
           "sent to the model, a seat under a fixed header, a class dialog whose Confirm did nothing because an "
           "unpaid order from twenty minutes earlier was still open. Eighty defects are logged, and the great "
           "majority were found by running the system, not by testing it. The lesson was to reproduce every defect "
           "live before fixing it and to prove the fix live, which is how BUGS.md is kept.")
    d.lead("Completion is a weak measure.", "A condition that hid a 30-second failure in every run still completed "
           "10 of 10. Reporting time, steps, model calls and cost beside success changed what we built — most "
           "directly in the decision to answer from the page with readers rather than from the model, which is both "
           "cheaper and checkable.")
    d.lead("A right-shaped answer can be a wrong answer.", "An automatic checker passed a run in which SIMBA named "
           "a laptop battery as the cheapest laptop: the sentence had the right shape, a product and a price, and "
           "was wrong. Every live answer reported in Chapter 4 was afterwards read by hand against the website, and "
           "a pass the checker gave to a wrong answer is counted as wrong. Any evaluation of an agent that scores "
           "the shape of its output rather than its truth will flatter it.")
    d.lead("Asking too often is its own barrier.", "The October design asked the person to confirm every move; ten "
           "confirmations for one task overwhelmed the very people SIMBA serves. Safe moves now run as a visible "
           "checklist with one Pause, and only real choices, things only the person knows, and changes to a record "
           "wait for a press.")
    d.lead("A safety rule must live in one place.", "With six kinds of planner, a rule enforced in only one of them "
           "is a rule that can be skipped. Every change now reaches the page through one function, carry_out, which "
           "is why the final-screen rule holds whichever planner asked and why fixing it once fixed it everywhere.")
    d.lead("The safest design for a secret is not to have it.", "The payment rule went through three versions in "
           "four days: SIMBA typing a stored card, then SIMBA typing a card the person entered, and finally the "
           "person typing into the real page while SIMBA presses only the Pay button. The last is the only one where "
           "no mistake in logging, screenshotting or prompting can leak a card, because there is no card in the "
           "system to leak. The same reasoning produced the masking of card boxes in every picture of a page.")
    d.lead("Patching without a plan multiplies defects.", "A week of quick fixes on live sites in mid-November "
           "produced uneven results. The team then reset its approach: audit first, change one area at a time, write "
           "acceptance criteria and tests before the code, and measure each change against a fixed task set before "
           "merging. The payment work of 28 November was done that way — 29 tests and 10 integration tests written "
           "before the code — and it is the part of the system that needed the fewest live corrections afterwards.")
    d.lead("Agreement between people is low.", "Raters disagreed about which pages are overwhelming (Krippendorff's "
           "alpha 0.318) while agreeing with themselves. The estimator therefore only sets a starting level; the "
           "person's own level and their behaviour stay in charge, and every change of level says why it happened.")
    d.lead("Design is part of the function.", "An early interface was judged childish, and a later one was measured "
           "to be shouting: a typographic rule meant for the names of fields had been applied to whole sentences "
           "said to the person. The redesigns were tested like code — contrast at AAA, fit at three display "
           "scalings, raised elements counted, main-thread work while animating — and one animated halo was removed "
           "because it cost 0.34 s of work in 5 s.")
    d.lead("A single measurement can mislead about the system you have installed.", "The installer was built, "
           "installed and measured on 30 November, and the harness recorded that the first-run setup had not "
           "appeared because a profile already existed. An hour later the profile was gone for reasons still "
           "unexplained, the setup did appear, and the earlier conclusion was wrong. It is recorded in EVALUATION.md "
           "as a correction rather than quietly replaced, because the useful part of the record is that the first "
           "measurement was believed.")
    d.h2("Future work")
    d.numbered([
        "**The two human studies, which are the real test of the claim.** An expert review with a psychologist who "
        "works with people with cognitive disabilities, and a small pilot of SIMBA against the raw website with "
        "three to five participants (TC-35, TC-36). Everything in this report measures the system; neither measures "
        "whether it helps, and that is the gap that matters most.",
        "**Validate the estimator with the audience it serves:** ratings and behaviour from people with cognitive "
        "disabilities, recruited through the expert reviewer, and a test of whether a page the model calls heavy is "
        "a page on which a person actually struggles.",
        "**A controlled model comparison** across Gemini 2.5 Flash, Claude Haiku 5.5 and Claude Sonnet 5.5 on the "
        "same task set (TC-39), and the single engine behind its switch measured before it becomes the default "
        "(TC-41).",
        "**Close the named open defects:** the website session that ends after thirty minutes and appears as a "
        "dialog rather than a sign-in (R25), the site whose prices are sometimes absent from the page text (P3), "
        "the live confirmation of the seat and coach fixes, and the design question about links labelled "
        "‘apply’ or ‘register’ that only open a page (W4, F1), which is for all three owners to settle.",
        "**Urdu and voice:** goals typed or spoken in Urdu and steps read aloud in Urdu. Goals already work when "
        "they mix Urdu words with English (“50 hazar se kam sab se sasta Infinix mobile”), which is the common "
        "way of writing, but the interface itself is English only.",
        "**More platforms and a signed installer:** macOS and Linux builds from the same code, and a signing "
        "certificate so that Windows SmartScreen does not warn a first-time user — a warning is exactly the kind "
        "of obstacle this project exists to remove.",
        "**Helpers at a distance:** a helper teaching or checking a task from another computer, with the person's "
        "consent and with nothing personal leaving the person's machine.",
    ])


REFERENCES = [
    "Anthropic (2024). Introducing computer use, a new Claude 3.5 Sonnet, and Claude 3.5 Haiku. https://www.anthropic.com/news/3-5-models-and-computer-use",
    "Braille Institute of America (2019). Atkinson Hyperlegible typeface. https://www.brailleinstitute.org/freefont/",
    "Brooke, J. (1996). SUS: A quick and dirty usability scale. In P. W. Jordan et al. (Eds.), Usability Evaluation in Industry, Taylor and Francis, London, 189-194.",
    "Campoverde-Molina, M., and Lujan-Mora, S. (2025). Artificial intelligence in web accessibility: A systematic mapping study. Computer Standards and Interfaces.",
    "Deng, X., Gu, Y., Zheng, B., Chen, S., Stevens, S., Wang, B., Sun, H., and Su, Y. (2023). Mind2Web: Towards a generalist agent for the web. Advances in Neural Information Processing Systems (NeurIPS), 36.",
    "Hart, S. G., and Staveland, L. E. (1988). Development of NASA-TLX (Task Load Index): Results of empirical and theoretical research. In Human Mental Workload, Advances in Psychology, 52, 139-183.",
    "Hoerl, A. E., and Kennard, R. W. (1970). Ridge regression: Biased estimation for nonorthogonal problems. Technometrics, 12(1), 55-67.",
    "Koster, M., Illyes, G., Zeller, H., and Sassman, L. (2022). Robots Exclusion Protocol. RFC 9309, Internet Engineering Task Force. https://www.rfc-editor.org/rfc/rfc9309",
    "Krippendorff, K. (2011). Computing Krippendorff's alpha-reliability. Annenberg School for Communication, University of Pennsylvania.",
    "Microsoft. Playwright for Python documentation. https://playwright.dev/python/",
    "OpenAI (2025). Introducing Operator. https://openai.com/index/introducing-operator/",
    "OpenJS Foundation. Electron documentation: WebContentsView. https://www.electronjs.org/docs/latest/api/web-contents-view",
    "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825-2830.",
    "Sweller, J. (1988). Cognitive load during problem solving: Effects on learning. Cognitive Science, 12(2), 257-285.",
    "Towards accessible website design through artificial intelligence: A systematic literature review (2025). Computer Standards and Interfaces.",
    "Volkmann, A., Eller, E., and Hennighausen, C. (2025). The impact of digital accessibility on the user experience of people with cognitive impairments. Journal of Accessibility and Design for All, 15(2).",
    "World Health Organization (2022). Global report on health equity for persons with disabilities. WHO, Geneva.",
    "World Wide Web Consortium (2023). Web Content Accessibility Guidelines (WCAG) 2.2. W3C Recommendation. https://www.w3.org/TR/WCAG22/",
    "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., and Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. International Conference on Learning Representations (ICLR).",
    "Zhou, S., Xu, F. F., Zhu, H., Zhou, X., Lo, R., Sridhar, A., Cheng, X., Ou, T., Bisk, Y., Fried, D., Alon, U., and Neubig, G. (2024). WebArena: A realistic web environment for building autonomous agents. International Conference on Learning Representations (ICLR).",
]

GLOSSARY = [
    ("Accessibility tree", "The browser's semantic view of a page (roles and names) used by assistive technology."),
    ("AI planner", "SIMBA's planner that asks a language model for one move at a time (LLMPlanner, OpenGoalPlanner)."),
    ("CAPTCHA", "A test meant to tell people from programs; SIMBA always hands it to the person."),
    ("carry_out", "The function that enforces SIMBA's safety rules for every planner (the safety gate)."),
    ("CDP", "Chrome DevTools Protocol, through which the engine reads and drives the site view."),
    ("CONTRACT.md", "The document defining every message between the interface and the engine."),
    ("Covered view", "The site view kept visible but underneath SIMBA's overlay, so it can be photographed and driven."),
    ("Detail level", "How much each step shows: 1 full detail, 2 usual, 3 simplest."),
    ("DPAPI", "Windows Data Protection API, used to encrypt the person's details on their own account."),
    ("Element id", "The integer perception gives each usable element; the model names elements only by id."),
    ("Estimator", "The ridge regression that predicts how overwhelming a page will feel from nine features."),
    ("Final screen", "The dedicated screen before any booking, order, payment, registration or change, with Do it and Don't."),
    ("Help-me step", "Showing only part of the real page (card boxes, a code box, a CAPTCHA) for the person to fill in."),
    ("Inferred control", "A control found from layout (pointer cursor, repeated siblings) that the accessibility tree calls text."),
    ("Ledger look", "The interface design adopted in late November 2026: one raised element a screen, hairline cards, capitals only on the names of fields and sections."),
    ("Move", "One decided action: what to show, what to do, what must be true after, and whether it is safe or a change."),
    ("OpenRouter", "A service giving one API key access to many language models."),
    ("Overlay", "SIMBA's own interface, drawn over the covered website."),
    ("Pay screen", "The screen after the card is typed: the amount as the page states it and the website, with Pay now and Don't pay."),
    ("Payment company", "A service a website hands a payment to (JazzCash, Stripe); SIMBA may press its Pay button but never types a card into it."),
    ("Readers", "The modules that answer from the page's own words: tables, fact lists and comparisons of listings."),
    ("Recipe", "The steps of a completed AI task, kept by meaning so the same goal needs fewer model calls next time."),
    ("Replica", "A local copy of a website flow (train search, bill portal, course registration) used for repeatable tests."),
    ("robots.txt", "The file in which a website states what automated clients may fetch, read here under RFC 9309."),
    ("Routine", "A task taught once by a helper (Show me once) and replayed with no model calls."),
    ("Safe move", "A move that only reads or prepares (searching, opening a page, opening a calendar) and may run without a press."),
    ("Settling a website", "Turning a bare name (\"nadra\") into an address (nadra.gov.pk), asking the person when it is a guess."),
    ("SUS", "System Usability Scale, a ten-item questionnaire."),
    ("Trace memory", "The SQLite store of successful runs keyed by goal and site."),
    ("WebSocket", "The single two-way connection between the interface and the engine."),
]


def back(d):
    d.h1("References", kind="plain")
    for r in REFERENCES:
        d.p(r, after=120, ind='<w:ind w:left="480" w:hanging="480"/>', jc="left")

    d.h1("Glossary", kind="appendix")
    d.table(["Term", "Meaning"], [list(g) for g in GLOSSARY], [26, 74], title="Glossary of terms", size=20, first_col_bold=True)

    d.h1("Deployment/Installation Guide", kind="appendix")
    d.h2("For a person or helper: the installer")
    d.numbered([
        "On a Windows 10 or 11 PC, run SIMBA-Setup-0.0.1.exe (200.1 MB). The installer is not signed, so Windows "
        "SmartScreen may warn the first time: choose More info, then Run anyway.",
        "Choose where to install and finish. Installing took 360 seconds on a laptop running on battery, and leaves "
        "about 697 MB on disk. A Start menu entry and a desktop shortcut are created.",
        "Open SIMBA. The first launch after installing takes about 18 seconds to reach \"Connected\"; later launches "
        "take 6 to 7 seconds. The first-time setup asks for a first name and how much to show on each step "
        "(Appendix C).",
        "Optional: a helper opens Change my settings, chooses AI, pastes an OpenRouter key and presses Check. "
        "Without a key, written plans and taught tasks still work; other websites need the key. A helper who "
        "prefers not to paste a key into the application can instead place a .env file holding it in the "
        "application's own folder under %APPDATA%\\\\SIMBA, which the setup then reports as already connected.",
        "To remove SIMBA, use Windows Settings, Apps. The person's stored details remain in their own profile folder "
        "until \"Forget me and start again\" is used.",
    ])
    d.h2("For a developer: from source")
    d.table(["Requirement", "Version used", "Check"],
            [["Python", "3.12.3", "python --version"], ["Node.js", "24.12.0", "node --version"],
             ["npm", "11.6.2", "npm --version"], ["git", "any", "git --version"]],
            [30, 30, 40], title="Software needed to build SIMBA from source", size=20)
    d.numbered([
        "Clone the repository and open Windows PowerShell (not an editor's integrated terminal, which may set "
        "ELECTRON_RUN_AS_NODE).",
        "Backend: `cd backend`, `python -m venv venv`, `.\\venv\\Scripts\\Activate.ps1`, `pip install -r requirements-dev.txt`, "
        "`playwright install chromium`, `cd ..`.",
        "Frontend: `cd frontend`, `npm ci`, `npm run build`, `cd ..`. A type error here is a real error: the project "
        "is TypeScript strict with no any. Check both projects together with "
        "`npx tsc -b tsconfig.app.json tsconfig.electron.json`, which catches build errors that `tsc --noEmit` "
        "alone does not.",
        "Optional model key: copy .env.example to .env and set SIMBA_LLM_PROVIDER and the key; pin an exact model "
        "name. .env is never committed.",
        "Prove the install: `python -m pytest backend tools test_basetemp.py` and `python -m pytest frontend` (run "
        "in two halves; each takes 20 to 35 minutes, and the backend set is faster in four parallel shards).",
        "Run: `.\\run.ps1` starts the replicas, the Electron host and the engine in order and prints \"ready\". "
        "`.\\run.ps1 railways-local` rehearses on the local train search; `.\\run.ps1 mock` runs the overlay against "
        "a scripted engine. Ctrl+C stops everything it started.",
        "Build the installer: `backend\\venv\\Scripts\\python tools/build_installer.py` (9 to 15 minutes); the result "
        "is in .scratch/installer-build/dist/.",
    ])

    d.h1("User Manual", kind="appendix")
    d.p("This manual is written for the person using SIMBA and for a helper sitting with them.")
    d.h2("Starting a task")
    d.numbered([
        "Open SIMBA. The home screen says \"What would you like to do?\".",
        "Type what you want in one sentence, for example \"Find trains from Lahore to Karachi next Friday\", and "
        "press Start. Or press a quick task such as \"Find train times\", or a website card.",
        "If you know which website you want, type its name in the website box underneath. A name is enough: "
        "\"nadra\" finds nadra.gov.pk. If SIMBA has to guess, it asks first: \"Did you mean priceoye.pk?\".",
        "SIMBA reads your plan back, for example \"Lahore Jn. to Karachi City, Friday 27 November 2026\". Press "
        "\"Yes, go ahead\" if it is right, or \"No, stop\".",
    ])
    d.h2("While SIMBA works")
    d.bullets([
        "**Green** at the top means SIMBA is working. **Amber** means it is your turn.",
        "The left side shows your task and what is done so far. The right side shows the result filling in.",
        "When SIMBA asks a question, press an answer or type it. Only one question is asked at a time.",
        "**Which one?** shows real choices as cards. Press the one you want; SIMBA never chooses for you.",
        "**Change** next to an earlier answer asks that one question again and keeps the rest.",
        "**See the real page** shows the actual website with a ring around what SIMBA is about to press.",
        "**Read this aloud** reads the step in your computer's voice. It stops when the step changes.",
        "**Show** at the top changes how much is shown. SIMBA may show less on a busy website and will say why.",
        "**Pause** stops the checklist after the current move; **Stop** ends the task.",
    ])
    d.h2("Asking a question or comparing prices")
    d.bullets([
        "Ask in plain words: \"How much is the urgent passport fee?\" or \"What is the fee for a new ID card?\". "
        "SIMBA answers in one sentence, in the website's own words, and can show you the page it read.",
        "Ask it to compare: \"Compare Samsung phones under Rs 50,000 and tell me the cheapest\". SIMBA names the "
        "cheapest with its price and says how many it compared.",
        "If the page does not give prices, SIMBA says so rather than guessing.",
        "Nothing is ever ordered while answering a question. If you want to buy something, say so.",
    ])
    d.h2("Booking, ordering and paying")
    d.bullets([
        "Before anything is booked, ordered or paid, SIMBA shows a final screen with what, how much and when. "
        "Nothing happens until you press **Do it**. **Don't** ends the task and nothing is changed.",
        "If the website asks for a card, SIMBA shows only the card boxes of the real page, made larger. Type your "
        "card there yourself. SIMBA cannot see what you type; it can only tell that the boxes are no longer empty.",
        "Then check the amount on the pay screen and press **Pay now**, or **Don't pay**. SIMBA presses the "
        "website's own Pay button; it never types your card.",
        "If the website sends a code to your phone or shows a picture code, type it into the box shown and press "
        "**I've done it**.",
        "Where a website offers cash on delivery or paying at the counter, that is offered first.",
        "Finished bookings appear under **My bookings** on the home screen.",
    ])
    d.h2("For helpers: teaching a task")
    d.numbered([
        "On the home screen press \"For helpers: teach a task\" and type the website's address.",
        "Do the task on the real website, as the person would. SIMBA records what each button and box means.",
        "Mark the answers that change each time, such as the date. Press Undo on the bar to remove a mistake.",
        "Press Finish and give the task a name. It appears under \"Your tasks\" and runs with one press, with no AI.",
        "To use it on another computer, export it to a file and import it there.",
    ])
    d.h2("When something goes wrong")
    d.table(["What you see", "What it means", "What to do"],
            [["\"I couldn't do this on this website. Nothing was changed.\"", "SIMBA made no progress for three moves or a step failed twice.", "Try again later, or have a helper press Show me once."],
             ["The website wants to check you are not a robot.", "A bot check SIMBA must not get around.", "Use the website yourself for this task."],
             ["\"Did you mean ...?\"", "The website name you typed does not exist, but a close one does.", "Press Yes if it is the one you meant, or type the address."],
             ["A long wait on the first screen.", "The AI is not reachable; SIMBA falls back after 8 seconds.", "A helper checks the AI key in settings."],
             ["\"I waited while the window was closed.\"", "The window was minimised; SIMBA paused.", "Carry on; nothing was lost."]],
            [32, 34, 34], title="Messages and what to do", size=20)

    d.h1("Student Information Sheet", kind="appendix")


def plag_report(d):
    d.h1("Plagiarism Report", kind="appendix")
    d.p("The text of this report was submitted to Turnitin, the similarity checking service the department uses. "
        "The integrity overview it returned is reproduced below as the service states it. The full report, which "
        "marks every matched passage in the text itself and lists its source, accompanies this submission as a "
        "separate document.")
    d.table(["Measure", "As Turnitin reports it"],
            [["Submission ID", "trn:oid:::3618:160500710"],
             ["Length of the submitted file", "120 pages"],
             ["Overall similarity", "5%"],
             ["Filtered from the report", "Bibliography"],
             ["Internet sources", "3%"],
             ["Publications", "0%"],
             ["Submitted works (student papers)", "5%"],
             ["Matches with neither citation nor quotation marks", "139 matches, 5%"],
             ["Matches still very similar to source material", "6 matches, 0%"],
             ["Matches with quotation marks but no in-text citation", "0 matches, 0%"],
             ["Matches with an in-text citation but no quotation marks", "0 matches, 0%"]],
            [52, 28], title="Turnitin integrity overview", size=20)
    d.lead("How to read it.", "The overall figure, 5%, is the combined total of every match across all of "
           "Turnitin's databases, counting overlapping sources once. The three source figures do not add to it for "
           "that reason: a passage matched by both an internet page and a student paper is counted in both rows and "
           "once in the total. A match is any run of words that appears elsewhere, not a finding of misconduct; "
           "technical terms, product and standard names, the department's own template wording and ordinary "
           "phrasing all match something.")
    d.lead("What is in the 5%.", "139 of the 145 matches carry neither a citation nor quotation marks, and 6 are "
           "close paraphrases of a source. No single source accounts for more than a small part of the text, and "
           "nothing in the submission is a quotation left unmarked: the matches are short and scattered, which is "
           "the pattern a report written from its own system and its own measurements produces. The references in "
           "this report are cited in the text and listed at the end, and the bibliography was filtered out of the "
           "check, as the overview states, so none of the 5% comes from the reference list.")
