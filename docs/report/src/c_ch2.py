"""Chapter 2: Requirements Analysis."""

FIG = "fig/"


def uc(d, uid, name, purpose, priority, pre, post, typical, alternate):
    d.h3(name)
    d.kv_table([
        ("Identifier", uid), ("Purpose", purpose), ("Priority", priority),
        ("Pre-conditions", pre), ("Post-conditions", post),
        ("__span__", "Typical Course of Action", "E7E6E6", True), ("__steps__", typical),
        ("__span__", "Alternate Course of Action", "E7E6E6", True), ("__steps__", alternate),
    ], f"{uid}: {name}")


def ch2(d):
    d.h1("Requirements Analysis")
    d.h2("Literature Review")
    d.p("SIMBA draws on four bodies of work: cognitive load, AI for web accessibility, cognitive accessibility in "
        "practice, and web agents. A fifth, learning from demonstration, informs the Teach a task feature.")
    d.h3("Cognitive load and its measurement")
    d.ps(
        "Sweller's Cognitive Load Theory (1988) separates the intrinsic load of a task from the extraneous load added "
        "by its presentation, and holds that extraneous load is the part design can remove. Later work in human-computer "
        "interaction measured load during interaction rather than after it. The NASA Task Load Index (Hart and Staveland, "
        "1988) asks people to rate demand after a task; behavioural measures such as hesitation before a press, pointer "
        "movement and repeated corrections have been used as live signals that track load while it happens. SIMBA uses "
        "both kinds of evidence: a model of how heavy a page looks, trained on people's ratings, and live behaviour "
        "signals from the person using it.",
        "Our own rating study added one finding of practical weight. Agreement between raters about how overwhelming a "
        "page feels was weak (Krippendorff's alpha 0.318 among the first 15 raters), while each rater was consistent "
        "with themselves (repeated pairs correlated at 0.803). How heavy a page feels differs from person to person, "
        "which argues that the person's own level and live behaviour must stay in charge of the screen, with the page "
        "model only as a starting point.",
    )
    d.h3("AI in web accessibility")
    d.ps(
        "Two systematic reviews published in 2025, of 53 and 31 primary studies (Campoverde-Molina and Lujan-Mora, "
        "2025; and a companion review in Computer Standards and Interfaces, 2025), find research on AI for web "
        "accessibility concentrated on visual impairment: generating alternative text for images and checking "
        "compliance automatically. Both name non-visual, and in particular cognitive, disability as the most prominent "
        "gap in the field.",
    )
    d.h3("Cognitive accessibility in practice")
    d.ps(
        "The Web Content Accessibility Guidelines 2.2 (W3C, 2023) include success criteria aimed at cognitive "
        "accessibility, such as consistent help and redundant entry. Qualitative work with people with cognitive "
        "impairments (Volkmann, Eller and Hennighausen, 2025) found that even websites that comply remain hard to use. "
        "Waiting for every website to change is therefore not a plan. Adaptation has to happen on the user's side, "
        "which is where SIMBA works.",
    )
    d.h3("Web agents")
    d.ps(
        "Agents that operate a browser on a person's behalf are now both products and a research area. ReAct (Yao et "
        "al., 2023) established the loop of reasoning, acting and observing that most agents follow. WebArena (Zhou et "
        "al., 2024) and Mind2Web (Deng et al., 2023) provide realistic websites and tasks to measure them. Commercial "
        "systems followed: Anthropic's computer use (2024) and Claude in Chrome, OpenAI's Operator (2025) and Google's "
        "Project Mariner. All aim for autonomy and speed, assume a capable user, and judge success by whether the task "
        "finished.",
        "Our own measurements show why completion alone is a weak measure. In one ablation, completion was 10 of 10 in "
        "every condition, including a condition that hid a 30-second failure inside every run. Mean task time, the "
        "number of steps and the number of model calls are what exposed it. SIMBA's evaluation therefore reports all of "
        "them.",
    )
    d.h3("Learning from demonstration")
    d.ps(
        "Teaching a task by showing it once mirrors how special-education teachers and carers already teach: model the "
        "task step by step, then let the person repeat it. Classic macro recorders replay screen positions and fail "
        "silently when a page moves. SIMBA records what each element means (its role and its label, such as \"the "
        "From box\" or \"the Search button\") rather than where it sat, checks every replayed step, and falls back to the "
        "AI planner, or stops honestly, when the site has changed.",
    )
    d.h3("Comparison with existing systems")
    d.table(
        ["System", "Completes tasks", "Designed for cognitive load", "Keeps the person in control", "Adapts to the person", "Payments and secrets stay with the person"],
        [
            ["Screen readers (NVDA, JAWS)", "No", "No", "Yes", "No", "Yes"],
            ["Reader modes, ad blockers", "No", "Partly", "Yes", "No", "Yes"],
            ["Text aids (Read&Write, Helperbird)", "No", "Partly", "Yes", "No", "Yes"],
            ["AI browser agents (Operator, Mariner, Claude in Chrome)", "Yes", "No", "Partly", "No", "Partly"],
            ["Research agents (WebArena, Mind2Web baselines)", "Yes", "No", "No", "No", "No"],
            ["**SIMBA**", "**Yes**", "**Yes**", "**Yes**", "**Yes**", "**Yes**"],
        ],
        [28, 12, 15, 15, 13, 17], title="SIMBA compared with related systems", size=19, center_cols=(1, 2, 3, 4, 5))
    d.p("We are not aware of a system that combines task completion with load-adaptive presentation for this audience, "
        "and neither systematic review surfaced one. That combination, and its evaluation, is the contribution of this "
        "project.")

    d.h2("User Classes and Characteristics")
    d.table(
        ["User class", "Characteristics", "What they use", "Priority"],
        [
            ["Person (favoured class)", "An adult with attention, reading, memory or anxiety difficulties, an older adult, or someone with low literacy or limited English. Can use a mouse and type a short sentence; is overwhelmed by cluttered pages; may hesitate, go back or lose track.",
             "Home screen, typed goals and website cards, one-step questions, Which one? cards, final screen, help-me step, See the real page, Change, Pause and Stop, detail level, Read this aloud, My bookings, own task tiles.", "Primary"],
            ["Helper", "A family member, carer, teacher or support worker who sets SIMBA up and shows it tasks. Comfortable with websites.",
             "First-time setup, the AI provider key, \"For helpers: teach a task\", sharing a taught task as a file, changing tiles.", "Secondary"],
            ["Developer and evaluator", "The project team and examiners. Runs the stack from source, the tests and the evaluation scripts.",
             "run.ps1, the replicas, pytest suites, tools/evaluation scripts, logs, EVALUATION.md.", "Supporting"],
        ],
        [17, 38, 35, 10], title="User classes and characteristics", size=19)

    d.h2("Design and Implementation Constraints")
    d.bullets([
        "**Two processes and one contract.** The interface (Electron, React, TypeScript) and the engine (Python, FastAPI) "
        "talk only over one WebSocket. Every message is defined in CONTRACT.md and mirrored in shared/schema.py and "
        "shared/schema.ts. Additive optional fields are allowed; renames and removals need all three module owners.",
        "**The website is covered, never hidden.** The site view stays visible at 1280x800 at the window's origin and "
        "the overlay is placed on top of it. A hidden view gave 2 of 5 screenshots; a covered view gave 20 of 20.",
        "**The viewport is frozen at 1280x800.** The estimator measures text density per visible area, so a changing "
        "viewport would change the load numbers independently of the page.",
        "**The language model never emits a selector.** Perception gives each element an integer id; the model says "
        "click(14); the engine resolves 14 to a live element.",
        "**The language model never sees a credential, a payment detail or anything the person typed.** Values are "
        "injected by the engine and redacted from prompts.",
        "**No real purchase in development or testing.** Tests use replicas, the test payment gateway with its published "
        "test cards, or stop at the final screen. Repeated benchmark runs use local replicas only.",
        "**No OpenCV and no local language models**; text-to-speech only through the operating system's own voice.",
        "**Windows only** for this release, packaged with electron-builder as an NSIS installer.",
        "**Respect for live services.** robots.txt and terms are checked; CAPTCHAs and bot checks are never bypassed.",
    ])

    d.h2("Assumptions and Dependencies")
    d.bullets([
        "The person has a Windows 10 or 11 computer with an internet connection, and a screen at least 1280 pixels wide "
        "at 100% scaling (measured to work at 125% and 150% scaling on a 1080p laptop).",
        "For websites without a written plan or taught routine, a language model is reachable through OpenRouter, with "
        "Google Gemini and Groq as automatic fallbacks. Cost, measured on live running: a night of 80 model calls on "
        "Claude Haiku 5.5, covering look-ups and price comparisons on nine websites, cost $0.067 in all, because "
        "most comparisons are answered from the page itself with no model call; a live railway booking on Claude "
        "Sonnet 5.5, which sends a picture of the page with every call, costs $0.12 to $0.21 a run. Without a key, "
        "written plans and taught routines still work and goal routing falls back to keywords.",
        "Target websites behave as they did when tested. A site that changes its layout, blocks automation or goes down "
        "will make a task stop with an honest message, not succeed.",
        "Third-party components: Electron 32, React 18, Vite, Tailwind CSS, Zustand, Framer Motion, Python 3.12, FastAPI, "
        "Uvicorn, Pydantic, Playwright, scikit-learn (training only), SQLite, Flask (replicas and tests only).",
        "Windows DPAPI is available to encrypt the person's stored details on their own account.",
        "The person, not SIMBA, owns the accounts used on live sites; a booking needs their own sign-in.",
    ])

    d.h2("Functional Requirements")
    d.p("All functional requirements are expressed as use cases. UC-1 to UC-16 and UC-21 to UC-24 belong to the "
        "person, UC-17 to UC-19 to the helper, and UC-20 is behaviour the system performs on every step of every "
        "task. UC-21 to UC-24 were added in the second revision of this report and describe work that was built "
        "after the first: answers and price comparisons read from the page, settling which website is meant, and "
        "the hand-over to a payment company. The use case diagram in Section 2.6 shows how they relate.")

    uc(d, "UC-1", "Complete First-Time Setup",
       "Let a new person start SIMBA, give the name it should use, choose how much it shows and, optionally, let a helper add an AI key.",
       "High", "SIMBA is installed and opened for the first time on this Windows account.",
       "The name, the starting detail level and any AI settings are stored on this computer; the home screen is shown.",
       [("Opens SIMBA from the Start menu.", "Shows the logo while the engine starts, then the welcome screen."),
        ("Reads \"What should I call you?\" and types a first name.", "Explains that the name stays on this computer and enables Next."),
        ("Presses Next.", "Asks how much to show on each step, with a preview of each level."),
        ("Chooses a level.", "Shows a short screen on reading steps aloud and asking before each move."),
        ("Presses Finish.", "Saves the choices locally and shows the home screen greeting the person by name.")],
       [("Presses Skip this.", "Continues without a name; the greeting omits it."),
        ("A helper presses \"Set up AI\" and pastes a key.", "Checks the key with one request and shows which provider answered, never the key."),
        ("Presses \"Forget me and start again\".", "Clears the stored name and choices and returns to the first screen.")])

    uc(d, "UC-2", "Start a Task in Plain Words",
       "Let the person say what they want in one sentence and have SIMBA work out the rest.",
       "High", "The home screen is shown and the engine is connected (\"Connected · Ready\").",
       "A task is running on the right website with every needed detail known and agreed.",
       [("Types a goal, such as \"Find trains from Lahore to Karachi next Friday\", and presses Start.", "Sends task.start; routes the goal to a site and a kind of task."),
        ("", "Reads the details from the sentence (places, a date turned into an exact date with the year, an item)."),
        ("", "Opens the website in the covered view; shows \"SIMBA is working\"."),
        ("Reads the plan read back, such as \"Lahore Jn. to Karachi City, Friday 27 November 2026\", and presses \"Yes, go ahead\".", "Starts the task as a checklist of safe moves."),
        ("Watches the result panel fill in.", "Fills each field of the result the moment it is known.")],
       [("The goal leaves out a detail.", "Asks for it, one question at a time (UC-5), before touching the website."),
        ("The goal names no website SIMBA knows.", "Asks the person to pick one, or to type an address (UC-4)."),
        ("Presses \"No, stop\" at the read-back.", "Ends the task; nothing on the website was touched.")])

    uc(d, "UC-3", "Pick a Website from the Catalogue",
       "Let the person start from a familiar website card instead of typing.",
       "Medium", "The home screen shows website cards under \"Works on any website. The ones marked Tested we have tried.\"",
       "The chosen website's tasks are offered, or a typed goal runs on that site.",
       [("Presses a card such as Pakistan Railways.", "Shows the site's common tasks and a box to type a goal for that site."),
        ("Presses a task, such as \"Find train times\".", "Starts UC-2 with the site already chosen.")],
       [("Presses \"See all 31\".", "Shows every catalogued site grouped by genre, with a Tested badge on the sites tried live end to end."),
        ("Chooses a site marked \"Look up only\".", "Offers look-ups only; nothing that changes a record is offered.")])

    uc(d, "UC-4", "Use Any Other Website",
       "Let the person or helper use a website that is not in the catalogue.",
       "High", "A language model key is configured, or a taught routine exists for the site.",
       "The task runs with the AI planner, or SIMBA stops honestly and offers Show me once.",
       [("Presses \"Another website\" and types an address.", "Checks the address and the site's robots.txt, then opens it covered."),
        ("Types what they want there.", "Plans each move with the AI planner, guided by the page text and any site note."),
        ("Answers any question.", "Carries the task out under the same safety rules as every other planner.")],
       [("The site forbids automation.", "Says so in one sentence and does not continue."),
        ("No progress for three moves.", "Stops with \"I couldn't do this on this website. Nothing was changed.\" and offers Show me once.")])

    uc(d, "UC-5", "Answer a Question",
       "Let SIMBA ask for a detail only the person has, one question at a time.",
       "High", "A task is running and SIMBA needs a detail (a station, a date, a name, an address).",
       "The answer is used, shown under \"So far\", and can be changed later (UC-11).",
       [("Reads the question, such as \"Which Lahore station?\"", "Shows the question with a few large buttons where the answers are few, or one box otherwise; the frame turns amber for \"Your turn\"."),
        ("Presses an answer or types one.", "Checks the answer can be used; continues the task."),
        ("", "Adds the answer to \"So far\" with a Change button.")],
       [("The answer cannot be used (for example a station the site does not list).", "Explains in one line and asks again; after three unusable answers the task stops as stuck."),
        ("The question is about a saved detail (an address already kept).", "Offers the kept values as buttons plus \"A new one\"; never chooses for the person.")])

    uc(d, "UC-6", "Choose One of Several Matches",
       "Present several real matches as calm cards instead of a cluttered result page.",
       "High", "A search on the website returned more than one match.",
       "The person's choice is pressed on the website; nothing was chosen for them.",
       [("", "Scrolls the page so lazy results load; reads up to 60 tiles; keeps those about the goal."),
        ("Reads \"Which one?\" with up to 12 cards (name, price, time).", "Shows the cards in large type, one per line."),
        ("Presses a card.", "Presses that item on the website and verifies the page moved on.")],
       [("Only one match.", "Uses it and says so; no card screen."),
        ("A seat map or other cluttered picker.", "Redraws it as large buttons."),
        ("None of the cards is right.", "Presses \"None of these\"; SIMBA searches again or stops.")])

    uc(d, "UC-7", "Approve or Refuse the Final Screen",
       "Make every booking, order, registration, submission or record change wait for the person's explicit decision.",
       "High", "The next move would book, order, pay, register, submit or change a record (including a cart edit).",
       "The action happened once after \"Do it\", or nothing changed after \"Don't\".",
       [("", "Reads what, how much and when from the page and shows the final screen with two buttons and no default or timer."),
        ("Reads \"I'll press Place order on readings.com.pk for Rs 465.\"", "Keeps the result panel showing the finished ticket or receipt."),
        ("Presses \"Do it\".", "Presses the website's own button once and reads what the site says."),
        ("", "Shows the confirmation (for example an order number) and keeps the booking under My bookings.")],
       [("Presses \"Don't\".", "Ends the task and says \"Nothing was changed.\""),
        ("The site answers with a message instead of a confirmation (for example \"Please add a delivery address\").", "Reads the message, tells the person in the site's own words, and never presses the same button again blindly."),
        ("The cart holds more than was asked for.", "Says so before checkout.")])

    uc(d, "UC-8", "Pay in the Help-Me Step",
       "Let the person pay by typing their own card into the real page while SIMBA never sees the card.",
       "High", "The person pressed \"Do it\" and the website shows a card form.",
       "The payment was made by the person's own typing and SIMBA's press on Pay now, or nothing was paid.",
       [("", "Shows the help-me step: only the card boxes of the real page, zoomed, with \"Enter your card details here.\""),
        ("Types the card number, expiry and code straight into the real page.", "Learns only how many characters each box holds, never the text."),
        ("Presses \"I've done it\".", "Shows the pay screen with the amount as the page states it and the website's name."),
        ("Presses \"Pay now\".", "Presses the page's own Pay button and reads the confirmation.")],
       [("Presses \"Don't pay\".", "Ends the task; nothing was paid."),
        ("No typing for two minutes.", "Asks \"Still there?\"."),
        ("The site offers cash on delivery or pay at the counter.", "Prefers it; no card is needed.")])

    uc(d, "UC-9", "Enter a One-Time Code or CAPTCHA",
       "Hand a one-time code or a picture CAPTCHA to the person in the same help-me step.",
       "High", "The website asks for a code sent to the person's phone, or shows an image CAPTCHA or a bot check.",
       "The person completed it and the task continues, or the task stops for them.",
       [("", "Shows only that part of the real page with the right sentence: the phone code or the picture code."),
        ("Types the code into the real page.", "Notices the box is filled; never reads its value."),
        ("Presses \"I've done it\" (or SIMBA notices it is done).", "Continues the task.")],
       [("A bot check SIMBA cannot hand over (for example PIA's).", "Stops and says the website wants to check the person is not a robot; nothing is bypassed.")])

    uc(d, "UC-10", "See the Real Page",
       "Let the person check what SIMBA is doing on the real website at any time.",
       "Medium", "A task is running.", "The person has seen the live page and returned to the step.",
       [("Presses \"See the real page\".", "Takes a picture of the covered view with a ring around the element SIMBA is about to touch; card boxes are masked."),
        ("Looks, then presses Back.", "Returns to the same step.")],
       [("The page is still loading.", "Waits for it to settle, then shows it.")])

    uc(d, "UC-11", "Change an Earlier Answer",
       "Let the person change one answer without starting again.",
       "Medium", "A task is running; nothing has yet been done on the website (no Do it or Pay now).",
       "Only the changed question was asked again; every other answer was kept.",
       [("Presses Change next to an answer under \"So far\".", "Restarts the task on the same site with every other answer kept."),
        ("", "Answers each earlier question from the kept answers, matched by the button's words."),
        ("Answers the changed question.", "Continues; the read-back shows the new choice.")],
       [("A Do it, a Pay now or a help-me step has already happened.", "The Change buttons are no longer shown.")])

    uc(d, "UC-12", "Stop or Pause a Task",
       "Let the person stop at any time, or pause the checklist.",
       "High", "A task is running.", "The task is paused and can resume, or it has ended with nothing further done.",
       [("Presses Pause during the checklist.", "Finishes the current move and waits."),
        ("Presses Resume.", "Continues from the same move."),
        ("Presses Stop.", "Ends the task and says what was and was not done.")],
       [("Minimises the window.", "Pauses, and says \"I waited while the window was closed\" when it comes back.")])

    uc(d, "UC-13", "Change How Much Is Shown",
       "Let the screen adapt to the page and the person, and let the person override it.",
       "Medium", "A task is running.", "The step is shown at the chosen detail level.",
       [("", "Scores the page; on a busy page or when the person hesitates, folds the side panels away and says \"This website is busy, so I'm showing you less.\""),
        ("Presses \"Show more\" or a dot on the Show control.", "Unfolds to the chosen level and keeps it locked for the task.")],
       [("Adaptation is switched off by the helper.", "Keeps the level the person chose at setup.")])

    uc(d, "UC-14", "Have a Step Read Aloud",
       "Read the current step aloud in the system's own English voice when the person asks.",
       "Low", "A step is shown; reading aloud is off by default.", "The step was read once.",
       [("Presses \"Read this aloud\".", "Reads the step's sentence in the Windows voice."),
        ("", "Stops reading when the step changes.")],
       [("No system voice is installed.", "The button is not shown.")])

    uc(d, "UC-15", "Run a Saved Task from Its Tile",
       "Repeat a taught or completed task with one press and no language model calls.",
       "Medium", "A taught routine or a task SIMBA completed has been kept as a tile under \"Your tasks\".",
       "The task ran from the routine, checking every step, or fell back to the AI where the page had changed.",
       [("Presses a tile, such as \"Trains to Karachi\".", "Asks only the answers that change each time (for example the day)."),
        ("Answers.", "Replays each step by meaning (role and label), verifying each one."),
        ("", "Shows the result; zero model calls when nothing on the site changed.")],
       [("A step no longer matches the page.", "Hands that step to the AI planner, or stops honestly and offers Show me once.")])

    uc(d, "UC-16", "View My Bookings",
       "Let the person find what SIMBA booked or ordered for them.",
       "Low", "At least one booking or order was completed.", "The booking card was shown.",
       [("Looks at My bookings on the home screen, or presses See all.", "Shows each booking with its title, site, date, number and amount, as the website confirmed them."),
        ("Presses a booking.", "Shows its details; never a card, code or identifying detail.")],
       [("No bookings yet.", "Shows a short empty message.")])

    uc(d, "UC-17", "Teach a Task Once",
       "Let a helper show SIMBA a task once so it can run without AI.",
       "Medium", "A helper is present; the website is open in SIMBA's teach bar.",
       "A routine is kept, recording what each element means, and appears as a tile.",
       [("Presses \"For helpers: teach a task\" and types the website.", "Shows the real website under a thin teach bar and starts watching."),
        ("Does the task on the real page.", "Records each press and each typed box by role and label; marks secrets and personal details so their values are never kept."),
        ("Marks which answers change each time (for example the date).", "Turns those into questions for later runs."),
        ("Presses Finish and names the task.", "Saves the routine and adds the tile.")],
       [("Presses Undo on the bar.", "Removes the last recorded step."),
        ("Presses Cancel.", "Keeps nothing.")])

    uc(d, "UC-18", "Share a Taught Task",
       "Let a helper move a taught task to another computer.",
       "Low", "A routine exists.", "The routine was exported to a file, or imported from one.",
       [("Chooses Export on a tile.", "Writes the routine as a file; no secret or personal value is in it."),
        ("On another computer, chooses Import and picks the file.", "Checks the file is a routine and adds the tile.")],
       [("The file is not a routine.", "Refuses it with one sentence.")])

    uc(d, "UC-19", "Set Up the AI Provider",
       "Let a helper connect SIMBA to a language model service.",
       "Medium", "SIMBA is installed; the helper has an API key.", "The key is stored encrypted and tested.",
       [("Opens Change my settings and chooses AI.", "Shows the provider choice (OpenRouter by default) and a box for the key."),
        ("Pastes the key and presses Check.", "Makes one small request and shows which provider and model answered; the key itself is never displayed again.")],
       [("The key is rejected or has no quota.", "Says so; written plans and taught routines keep working.")])

    uc(d, "UC-20", "Check Every Action and Recover",
       "Make sure every action did what it was meant to, and stop honestly when it did not.",
       "High", "A move has been decided.", "The move is verified, retried once in a different way, or the task stops with a reason.",
       [("", "Takes a snapshot of the page before acting."),
        ("", "Resolves the element number to a live element and acts once."),
        ("", "Reads the page again and compares it with what the move expected (a URL, a label gone or present, a value held, a list opened)."),
        ("", "Continues when the expectation holds.")],
       [("The expectation fails.", "Retries once with a different strategy (for example a keyboard press instead of a click)."),
        ("It fails again, or the move waits for a list or changes something.", "Does not try again (a second press could change something twice); stops and offers Show me once."),
        ("Three moves without progress.", "Stops with a plain message.")])


    uc(d, "UC-21", "Get an Answer Read from the Website",
       "Answer a plain question from a website, in words taken from the page rather than from a model's memory.",
       "High", "A goal that asks for a fact, a fee, a time or a price; a website, named or settled by UC-23.",
       "One sentence that answers the question, with the page it was read from, and nothing changed on the website.",
       [("Types a question such as \"How much is the urgent passport fee?\".", "Reads the goal once and settles it as a look-up: ordering, paying and adding to a cart are forbidden for the whole task."),
        ("", "Opens the website, closes anything covering the page, and reads it."),
        ("", "Tries the readers first: a fact list, a table, or the figure that stands beside the words of the question."),
        ("", "Asks the language model only for the next move, never for the answer itself."),
        ("Reads the sentence.", "Says the answer in one sentence, with its amount or period as the page writes it, and offers the page it came from.")],
       [("The page gives no such figure.", "Says so plainly rather than estimating: \"the page text gives no prices, so I can only name the first listing\"."),
        ("The website refuses automated reading (robots.txt).", "Stops before opening it and says which website refused."),
        ("The answer is on a page further in.", "Opens that page to read it; opening a page to read is a safe move and runs in the checklist.")])

    uc(d, "UC-22", "Compare Prices and Name the Cheapest",
       "Compare the real listings on a website and name the cheapest, with what it was compared against.",
       "High", "A goal that asks to compare, or for the cheapest of something, with or without a price limit.",
       "A sentence naming the cheapest match with its price, how many were compared, and nothing ordered.",
       [("Types \"Compare Samsung phones under Rs 50,000 and tell me the cheapest\".", "Reads the goal as a comparison and takes the search words and the limit out of it (\"Samsung phones\", most 50,000)."),
        ("", "Searches through the website's own search form, by its address where the box refuses typing."),
        ("", "Reads every listing on the results page: the name, the price paid (never a crossed-out one), and what else the card states."),
        ("", "Keeps only the listings that are the thing asked for, dropping the accessories and unrelated items a site mixes in."),
        ("Reads the sentence.", "Names the cheapest with its price, what it was compared against, and how many were compared.")],
       [("The page states no prices.", "Says so, and names what it can instead of inventing a comparison."),
        ("Two websites are named in the goal.", "Asks which one to use first; one website at a time."),
        ("Nothing matches under the limit.", "Says that nothing was found under the limit, and names the cheapest there was.")])

    uc(d, "UC-23", "Settle Which Website to Use",
       "Work out which website is meant, from a bare name, a misspelling, or a goal that names one itself.",
       "High", "A goal has been typed; the website box may be empty, a name, or a full address.",
       "One website is settled and opened, or the person is asked which of two to use.",
       [("Types a name such as \"nadra\" rather than an address.", "Tries the endings in the order they are used in this country and takes the first that answers: nadra.gov.pk in 1.4 s."),
        ("", "Checks that website's robots.txt under RFC 9309 before opening anything."),
        ("", "Opens the settled website and carries on with the task.")],
       [("The name does not exist, but a near one does.", "Asks \"Did you mean priceoye.pk?\" and waits for the answer."),
        ("The box names one website and the goal another.", "Asks which of the two to use; it never silently picks one."),
        ("Nothing near the name exists.", "Says so and asks for the address.")])

    uc(d, "UC-24", "Pay on a Payment Company's Page",
       "Finish a payment the website hands over to a payment company, without SIMBA ever holding the card.",
       "High", "The person pressed \"Do it\" on the final screen and the website opened a payment company's page.",
       "The company's own Pay button is pressed once on the person's word, or nothing is pressed and the task ends.",
       [("", "Waits for the company's page to arrive before reading anything (measured at 4.1 s on JazzCash; a read after 1 s saw nothing)."),
        ("", "Checks that the card form belongs to a known payment company over https, and refuses an unknown host."),
        ("", "Shows the help-me step: the card boxes of the real page, zoomed, with \"Enter your card details here.\""),
        ("Types the card into the real page.", "Learns only how many characters are filled, never the text; the card boxes are masked in every picture of the page."),
        ("", "Shows the pay screen: the amount as the page states it, and the website it will be paid on."),
        ("Presses \"Pay now\".", "Presses the company's own Pay button once, reads the outcome, and keeps the receipt.")],
       [("Presses \"Don't pay\".", "Presses nothing; says what was left unpaid and that nothing was changed."),
        ("The company declines the card.", "Says so in the company's own words and keeps nothing; the person may try again."),
        ("The form asks for more than the card (email, address).", "Says so in the help-me step and asks for the whole form to be filled."),
        ("The bank asks for a one-time code.", "Hands it to the person as UC-9, and waits.")])

    d.h2("Use Case Diagram")
    d.p("Figure 2.1 shows the twenty-four use cases inside the system boundary, the two primary actors (the person and the "
        "helper) and the two secondary actors (the website, live or a local replica, and the AI model service). "
        "UC-20 is included in every task; the help-me step for a code or CAPTCHA extends a running task, and paying "
        "extends the final screen.")
    d.figure(FIG + "f21_use_cases.png", "Use case diagram of SIMBA", width_in=6.6)

    d.h2("Nonfunctional Requirements")
    d.h3("Performance Requirements")
    d.table(
        ["ID", "Requirement", "Target", "Measured"],
        [
            ["PR-1", "A look-up or a price comparison on a live website completes in reasonable time.", "Under 3 minutes", "27 to 66 s on nine live websites, one run each (TC-31); 30 to 203 s on the earlier seven-site set"],
            ["PR-2", "Prompt size per AI step stays small to keep cost and latency low.", "Under 2,500 tokens on average", "1,722 tokens mean over 7 pages, down 21% from 2,183"],
            ["PR-3", "A repeated goal uses fewer model calls than its first run.", "Fewer calls", "9 calls against 17 over five look-ups"],
            ["PR-4", "Goal routing never blocks the person for long.", "8 s at most, then keywords", "Bounded at 8 s by design"],
            ["PR-5", "The interface stays calm while working: little main-thread work during animation.", "Within 0.15 s of the idle baseline in 5 s", "Within budget after one halo removed (0.34 s before)"],
            ["PR-6", "The engine starts quickly.", "No heavy imports at start", "scikit-learn removed from start-up (5.6 s saved); the app reads plain weights"],
            ["PR-7", "The installed application is usable soon after it is opened.", "Under 20 s cold, under 10 s afterwards", "17.6 s on the first launch after installing; 7.0 s and 6.4 s on the two launches after that (TC-30)"],
        ],
        [7, 43, 20, 30], title="Performance requirements", size=19)
    d.h3("Safety Requirements")
    d.bullets([
        "**SR-1.** Nothing that books, orders, pays, registers, submits or changes a record happens without a final "
        "screen and the person's explicit \"Do it\"; there is no default button and no timer.",
        "**SR-2.** \"Don't\" ends the task and states that nothing was changed, and that statement must be true.",
        "**SR-3.** Never more than one of anything unless the goal says so; a cart holding more than was asked for is "
        "said before checkout; a cart edit is itself a change and waits for the person.",
        "**SR-4.** A press that changes something is never repeated blindly; the site's own message is read and passed on.",
        "**SR-5.** Payment, one-time codes and CAPTCHAs are always the person's; bot checks are never bypassed.",
        "**SR-6.** No real purchase is made in development or testing.",
        "**SR-7.** All rules are enforced in one place (carry_out), whichever planner proposed the move.",
    ])
    d.h3("Security Requirements")
    d.bullets([
        "**SE-1.** The language model never receives a credential, a payment detail or anything the person typed. Prompts "
        "carry element numbers and page text with personal values redacted.",
        "**SE-2.** The language model never produces a selector or code that touches the page; it names an element number.",
        "**SE-3.** The person's details (name, CNIC, phone, email, address, city) and site passwords are stored encrypted "
        "with Windows DPAPI under the person's own account and are never committed or logged.",
        "**SE-4.** SIMBA never types, reads, logs or keeps a card number, expiry or security code; card boxes are masked "
        "in every picture of the page.",
        "**SE-5.** API keys are kept in an ignored .env file or the encrypted settings and are never printed.",
        "**SE-6.** The engine listens only on 127.0.0.1; the WebSocket and the debugging port are not exposed to the network.",
    ])
    d.h3("Additional Software Quality Attributes")
    d.table(
        ["Attribute", "How SIMBA addresses it"],
        [
            ["Usability", "One decision per screen; consistent words for the same situation; green means SIMBA is working, amber means it is the person's turn; the Atkinson Hyperlegible typeface; layouts verified at 100%, 125% and 150% scaling."],
            ["Correctness", "Every action verified against an explicit expectation; answers to look-ups must appear word for word on the page."],
            ["Reliability", "Retry once, then stop with a reason; automatic fallback across three model providers; taught routines that need no model."],
            ["Maintainability", "Two modules with one written contract; one execution path shared by all planners; every decision logged in DECISIONS.md with its alternatives."],
            ["Testability", "Local replicas of the train search, the bill portal and course registration, plus a test payment gateway; over 2,100 automated tests."],
            ["Portability", "Packaged for Windows; the engine and interface are cross-platform code, so macOS and Linux remain possible future targets."],
            ["Privacy", "Local storage only; nothing personal leaves the computer except to the website the person is using."],
        ],
        [18, 82], title="Software quality attributes", size=19, first_col_bold=True)

    d.h2("Other Requirements")
    d.bullets([
        "**Data.** Local files only: SQLite for trace memory (traces.db), JSON for routines, recipes, the catalogue, "
        "bookings and the estimator's weights, and DPAPI-encrypted JSON for the profile and vault (Section 3.1).",
        "**Interfaces.** The WebSocket contract between interface and engine; the Chrome DevTools Protocol between the "
        "engine and the covered site view; HTTPS to websites and model providers (Section 3.5).",
        "**Language.** English goals and English screens in this release; Urdu is future work.",
        "**Ethics.** The expert review and user pilot run only with the advisor's approval and written consent; data is "
        "stored under participant numbers, never names.",
        "**Disclosure.** AI tools used during development, and the AI-generated logo, are declared.",
    ])
