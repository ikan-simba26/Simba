"""Chapter 1: Introduction."""


def ch1(d):
    d.h1("Introduction")
    d.h2("Introduction")
    d.ps(
        "Over the last decade the services that ordinary life depends on have moved onto websites. In Pakistan a "
        "household checks its electricity bill on a distribution company's portal, books a train on Pakistan Railways' "
        "site, applies to a university through an online form, reads passport fees on the Directorate General of "
        "Immigration and Passports' pages and identity card fees on NADRA's, and orders books or a phone from a shop "
        "that exists only on the web. Each of those websites was designed for a user who reads quickly, holds several "
        "things in mind at once, and is not unsettled by a pop-up on arrival, a menu of forty links or a table of "
        "fares. Many people are not that user.",
        "People with attention difficulties such as ADHD, with dyslexia, with memory difficulties or with anxiety are "
        "usually not blocked by these websites in the way a blind user is blocked by a missing label. They are "
        "overwhelmed. The page offers too many things at once, the one button that matters is hidden among forty that "
        "do not, and every step asks the person to remember what they were doing while they decode the next screen. "
        "The same barrier reaches older adults, people with low literacy and people who are not fluent in English. "
        "Designing for the hardest case helps all of them.",
        "Cognitive Load Theory gives a precise account of why this happens. Working memory holds only a few items at "
        "once. The load a task places on it has an intrinsic part, which comes from the task itself, and an "
        "extraneous part, which comes from how the task is presented (Sweller, 1988). Paying a bill has a small "
        "intrinsic load: find the reference number, read the amount. A cluttered portal adds a large extraneous load "
        "on top of it, and extraneous load is the part most likely to make someone give up. It is also the part that "
        "design can remove.",
        "The tools available today attack this problem from the wrong side. Screen readers such as NVDA and JAWS read "
        "every element aloud, which is essential for blind users and adds load for everyone else. Reader modes and ad "
        "blockers restyle or hide parts of a page, but the person still has to navigate the site and fill its forms. "
        "Text aids such as Read&Write support reading but complete nothing. At the other extreme, AI browser agents "
        "(Anthropic's computer use and Claude in Chrome, OpenAI Operator, Google's Project Mariner) can now complete "
        "a web task on their own, but they are built for capable users who want speed. They take the task over, they "
        "do not adapt to how the person is coping, and they decide for the person at moments when the person should "
        "decide.",
        "SIMBA (Simplified Interface for Mindful Browsing Assistance) was built to sit between these two extremes. It "
        "does the web task, as an agent would, but it keeps the person in charge of every decision and shows them "
        "only what they need at each moment. The real website loads out of sight, in a browser view that the SIMBA "
        "window covers. The person sees one calm question at a time, watches the result they asked for, such as a "
        "ticket, a receipt or an answer, being filled in, and decides at every point that matters: which train, which "
        "address, and, on a dedicated final screen, whether to book, order or pay at all. When SIMBA cannot continue, "
        "it says so plainly instead of guessing.",
    )
    d.h3("Background: web agents and their users")
    d.ps(
        "A web agent is a program that reads a web page, decides on an action such as clicking a button or typing "
        "into a box, performs it, and repeats until a goal is reached. Research agents built on large language models "
        "follow the ReAct pattern of interleaving reasoning and acting (Yao et al., 2023) and are measured on "
        "benchmarks such as WebArena (Zhou et al., 2024) and Mind2Web (Deng et al., 2023). Those benchmarks score "
        "whether the task finished. They do not ask whether the person understood what happened, whether they agreed "
        "to it, or how they felt while it happened. For SIMBA's users those questions matter as much as completion.",
        "Two technical facts about real websites shaped the design. First, the accessibility tree that browsers "
        "expose, which agents usually read, often misses controls. On the live Pakistan Railways search, six station "
        "options were visible on screen and the accessibility tree reported none of them, because the site's "
        "component library drew them as plain list items. Second, the page a person sees is not always the state the "
        "website will submit: in one measured case a date field displayed the right value while the site submitted an "
        "empty one. An agent that only reads the page can be wrong without knowing it. SIMBA answers both with "
        "structure: it reads layout as well as semantics, and it checks the effect of every action.",
    )
    d.h3("Background: the desktop approach")
    d.ps(
        "SIMBA is a desktop application rather than a browser extension or a website. A desktop application can hold "
        "the real website in a browser view of its own and cover it completely, so the person never sees the clutter "
        "but every click still happens on the real site, with its real session, cookies and security checks. The "
        "Electron framework provides exactly that: a window holding two views, one with the website and one with "
        "SIMBA's interface on top. An early experiment (the spike described in Section 3.4, drawn in Figure 3.14) "
        "showed that the obvious alternative of hiding the website view breaks screenshots, which the person's \"See "
        "the real page\" button depends on, while covering it keeps them reliable: 20 of 20 captures succeeded with a "
        "covered view against 2 of 5 with a hidden one.",
    )
    d.h3("Report organisation")
    d.ps(
        "Chapter 2 reviews related work and states the requirements: user classes, constraints, assumptions, "
        "twenty-four use cases with the use case diagram, and the non-functional requirements. Chapter 3 presents the "
        "design, beginning with the two data flow diagrams that place SIMBA among the systems around it, then the "
        "package, component, class and data models, the interactions between components as sequence, communication "
        "and state diagrams, the deployment architecture, the evaluation of the technology choices, the interfaces to "
        "external systems, the workflow and screens, and the design of perception, the estimator and the safety "
        "rules. Every figure in that chapter is followed by a written reading of it, so that a reader who is not "
        "fluent in UML can still follow the design. Chapter 4 specifies the test cases, both those run and those "
        "planned, and summarises results and defects by module. Chapter 5 concludes with a summary, the problems "
        "faced and lessons learned, and future work. The appendices give a glossary, an installation guide, a user "
        "manual and the administrative forms.",
    )

    d.h2("Objectives")
    d.p("The project committed to six objectives. Each is stated with the measure by which it is judged, and with "
        "where in this report the evidence for it can be found.")
    d.table(
        ["ID", "Objective", "How it is measured", "Status at submission"],
        [
            ["O1", "Carry out real tasks on real websites, across at least five genres (shopping, travel, bills, education, information).",
             "Tasks completed end to end on live sites in the real window; at least one real order placed by a team member with their own account.",
             "Met. Nine live websites answered correctly in one run each (TC-31); a real Readings order, number 329308, placed cash on delivery through the final screen (TC-9); a Pakistan Railways booking carried live to the payment company's card page (TC-32)."],
            ["O2", "Keep the person in control.",
             "The person makes every real choice; anything that books, orders, registers or pays happens only after a final screen and an explicit \"Do it\".",
             "Met. Enforced in one function (carry_out) for every planner; covered by tests (TC-9 to TC-13) and seen live."],
            ["O3", "Never act wrongly without saying so.",
             "Every action is verified; a failed step is retried once, then the task stops with a plain explanation; three moves without progress also stop it.",
             "Met in design, tests and live running (TC-16, TC-17). Defect W1, which stopped the railway station step, was found and fixed (Section 4.2)."],
            ["O4", "Adapt the interface to the person.",
             "A trained cognitive load estimator sets one of three detail levels; the person's behaviour folds a step simpler.",
             "Met. The estimator catches 6 of 8 overwhelming pages against 2 of 8 for the rules it replaced (TC-22)."],
            ["O5", "Work beyond fixed websites.",
             "Any address can be typed; an AI planner handles sites with no written plan; a helper can teach a task once.",
             "Met. A catalogue of 31 websites by genre, 11 of them tested live; five websites answered correctly on their first run, never having been seen before (TC-31); \"Show me once\" replayed 10 of 10 with no model call (TC-24)."],
            ["O6", "Evaluate honestly.",
             "Task success with steps, model calls, time and cost; estimator validated against human ratings; defects reported whether or not they were fixed.",
             "Met for the measurements, which are reported with their failures in Chapter 4 and in EVALUATION.md. The expert review and the user pilot remain specified and not yet run (TC-35, TC-36), and are named as such."],
        ],
        [5, 25, 35, 35], title="Project objectives and their status", size=19)

    # ----------------------------------------------------------- problem
    d.h2("Problem Statement")
    d.ps(
        "**The problem.** A person who finds cluttered interfaces overwhelming cannot reliably complete an ordinary "
        "web task — look up a fee, compare two prices, pay a bill, book a seat — on the websites that now carry "
        "those services. Existing software either removes the clutter without completing the task, or completes the "
        "task without leaving the person in control of it. No tool does both: carries the task through on the real "
        "website while showing only what is needed at each moment, adapting what it shows to how heavy the page is "
        "and how the person is coping, and keeping every decision, every payment and every secret in the person's own "
        "hands.",
        "SIMBA solves that problem. It is a complete, self-contained Windows application, installed from a single "
        "installer and set up by four questions on first use. It is not a component of a larger system, although it "
        "depends on two kinds of external system: the websites it operates, and, for websites with no written plan or "
        "taught routine, a language model service reached over HTTPS (Figure 3.1). Everything the person types or "
        "stores stays on their own computer; personal details are encrypted with Windows DPAPI, and nothing personal "
        "is sent to the model.",
    )

    d.h3("What the barrier is, in concrete terms")
    d.ps(
        "It is tempting to describe the barrier in general words — \"cluttered\", \"confusing\" — and stop there. "
        "The barrier is more specific than that, and the specifics are what the design had to answer. Building SIMBA "
        "meant reading the same Pakistani websites that the people it is for have to use, and the obstacles it met "
        "are the obstacles they meet. Four of them, each observed and recorded during this project, stand for the "
        "rest.",
    )
    d.bullets([
        "**The page does not say what it is.** On the live Pakistan Railways search, six station options were drawn "
        "on screen and the browser's own accessibility tree reported none of them, because the site's component "
        "library drew them as plain list items rather than as a list box. A person sees six things they could press; "
        "assistive software is told there is nothing there. SIMBA had to find them from layout instead "
        "(Section 3.7).",
        "**The page is covered before it is read.** The passports site opens with a pop-up over the fee table. It has "
        "no dialog markup, so nothing identifies it as a pop-up except its position, its stacking order and its size "
        "— which is how SIMBA now finds it. Until it could, the mean time to an answer on pages like it was 61.3 "
        "seconds with a guaranteed timeout; afterwards, 17.1 seconds (TC-18).",
        "**What is shown is not what is submitted.** In one measured case a date box displayed the right date while "
        "the website submitted an empty one. A person has no way to know this, and neither does software that only "
        "reads the page. It is the reason every SIMBA action is followed by a second reading of the page and a check "
        "against what the move expected.",
        "**The task branches where the person is least able to follow.** A live railway booking asked for a class "
        "that was sold out, then for a rank on a military coupon form, then refused an order with the website's own "
        "code E0109 because an earlier unpaid order was still open. Each of those is a small decision for a confident "
        "user and a place to abandon the task for someone who is already at their limit.",
    ])
    d.p("None of these is solved by making the page prettier. They are solved by a system that reads the page as it "
        "really is, acts on it, checks what happened, and asks the person only the questions that are genuinely "
        "theirs to answer.")

    d.h3("Who the problem affects")
    d.p("The favoured user class is defined in Section 2.2. In short, SIMBA is built for an adult who can use a mouse "
        "and type a short sentence, and who is overwhelmed by a dense page: someone with an attention, reading, "
        "memory or anxiety difficulty, an older adult, or a person with low literacy or limited English. A second "
        "class, the helper — a family member, carer, teacher or support worker — sets SIMBA up and may show it a "
        "task once. The consequence of the barrier for the first class is not inconvenience. It is dependence: the "
        "bill is paid by a relative, the ticket is bought through an agent, the fee is asked of somebody else, and a "
        "person who is capable of the task is made to ask for help with it.")

    d.h3("Why the existing tools do not close the gap")
    d.table(
        ["Kind of tool", "Examples", "What it does", "Why the gap stays open"],
        [
            ["Screen reader", "NVDA, JAWS", "Announces every element and lets the user move through the page by keyboard.",
             "Built for blindness. It adds information rather than removing it, which raises load for a sighted person who is already overwhelmed, and it completes nothing."],
            ["Reader mode, ad blocker", "Firefox Reader, uBlock Origin", "Strips styling and advertising from a page.",
             "The page is quieter, but the person still has to find the control, fill the form and understand the result. Nothing is done on their behalf."],
            ["Reading and writing aid", "Read&Write, Immersive Reader", "Reads text aloud, spaces it out, defines words.",
             "Helps with reading a page, not with carrying out a task on it."],
            ["Simplification research", "Browser-based text and layout simplification",
             "Rewrites or re-lays-out a page automatically.",
             "Usually evaluated on readability of a page, not on whether a person completed a real task on a real site, and generally one-size-fits-all rather than adapting as the person works."],
            ["AI browser agent", "Anthropic computer use and Claude in Chrome, OpenAI Operator, Google Project Mariner",
             "Completes a web task autonomously, often with its own browser.",
             "Built for a capable user who wants speed. It takes the task over, shows a transcript rather than a step, does not adapt to how the person is coping, and decides — including about money — where the person should decide."],
            ["**SIMBA**", "This project",
             "Completes the task on the real website, one plain step at a time, at a detail level set by the page and the person.",
             "—"],
        ],
        [14, 20, 30, 36], title="Existing tools against the problem this project states", size=18)

    d.h3("How SIMBA helps: the same tasks, before and after")
    d.p("The clearest statement of the contribution is what changes for the person. Each row below is a task that was "
        "actually run during this project, on the live website named, with the measurement taken from the run "
        "(Chapter 4 and EVALUATION.md give the full records).")
    d.table(
        ["The task", "What the website asks of the person today", "What SIMBA asks instead", "Measured"],
        [
            ["\"How much does an urgent passport cost?\" (dgip.gov.pk)",
             "Close a pop-up that covers the page; find the fee table among several; read four rows whose labels run together; match pages against validity against period.",
             "Type the question. SIMBA closes the pop-up by itself, reads the table and says the four urgent fees, each beside its number of pages and its period, in one sentence, with the page it was read from.",
             "44 s, one run, answer right (TC-31)"],
            ["\"Compare Samsung phones under Rs 50,000 and tell me the cheapest\" (priceoye.pk)",
             "Guess the address; use the site's search; read a grid of phones with crossed-out prices; hold several prices in mind to compare them.",
             "Type the goal. SIMBA settles the address (\"Did you mean priceoye.pk?\"), searches through the form's own address, reads every listing and names the cheapest with its price and what it was compared against.",
             "66 s, 0 model calls for the answer itself (TC-31)"],
            ["Book a train, Lahore to Karachi (pakrailways.gov.pk)",
             "Sign in; pick stations from a list the page does not announce; find that the class wanted is sold out; choose a seat on a map under a fixed header; submit an order; reach a payment company; notice that an earlier unpaid order blocks the new one.",
             "Answer which journey and confirm it read back. SIMBA signs in first, offers the classes that are actually open with their fares, takes the seat by code, and puts the order and the payment each behind a final screen. The card is typed by the person on the real page.",
             "End to end with no error, 10 model calls, $0.123 (TC-32)"],
            ["Order a book, cash on delivery (readings.com.pk)",
             "Search, choose an edition, manage a cart that may hold more than was asked for, fill an address form, choose a way to pay, press Place order.",
             "Say the goal. Every safe move runs as a checklist with one Pause; the cart is brought back to one copy; the order waits for a final screen that states the book, the price and the address in plain words.",
             "Real order 329308 placed, 6 steps, 7 model calls, 168 s (TC-9)"],
            ["Any of the above, on a page that is heavy",
             "Nothing changes: the page is as dense as it ever was.",
             "The screen folds to its simplest level and says why: \"This website is busy, so I'm showing you less.\"",
             "Estimator catches 6 of 8 overwhelming pages against 2 of 8 for the rules it replaced (TC-22)"],
        ],
        [17, 28, 33, 22], title="What changes for the person, task by task", size=18)
    d.p("Two things in that table are worth stating plainly, because they are what makes SIMBA different from a web "
        "agent that happens to have a calm interface. The first is that the person's decisions are never taken: the "
        "class, the seat, the edition, the address and the order itself each wait for them, and the final screen "
        "before anything is booked or paid has two buttons, no default and no timer. The second is that the person's "
        "secrets are never taken either: SIMBA never types, reads, logs or keeps a card number, a one-time code or a "
        "CAPTCHA answer. It shows the card boxes of the real page, zoomed, and the person types into the website "
        "itself; SIMBA learns only that the boxes are filled, as a count of characters, and then presses the site's "
        "own Pay button when the person says to.")

    d.h3("What would count as solving it")
    d.p("So that the claim can be checked rather than asserted, the problem is taken to be solved to the extent that "
        "all five of the following hold. Chapter 4 reports each one against evidence, including where the evidence "
        "is a single run rather than a rate.")
    d.numbered([
        "A person's goal, typed in one plain sentence, is carried out on a live website the project did not write, "
        "to an answer or to a final screen.",
        "Nothing is booked, ordered, registered, submitted or paid without a dedicated screen that states what will "
        "happen and is answered by the person.",
        "No card number, one-time code, CAPTCHA answer or credential is ever typed by SIMBA, sent to a language "
        "model, or written to a log.",
        "Every action is verified against what it was expected to do, and a task that cannot continue stops and says "
        "why, rather than guessing.",
        "What the person is shown adapts to the page and to them, and the adaptation is driven by a model trained on "
        "human judgements rather than by hand-written rules.",
    ])

    d.h2("Scope")
    d.p("SIMBA is built to work on any website. It is demonstrated and measured on a tested set of live sites across "
        "genres, and on local replicas for repeatable tests. The catalogue shipped with the application lists 31 "
        "websites by genre, of which 11 are marked as tested, meaning they have been run live by the team; any other "
        "address can be typed into the website box.")
    d.table(
        ["Genre", "Live sites (examples)", "Tasks"],
        [
            ["Shopping and marketplaces", "Readings, Daraz, OLX, PriceOye, Shophive, mega.pk",
             "Find a price; compare prices and name the cheapest; order one item, cash on delivery or by card"],
            ["Travel", "Pakistan Railways", "Find trains on a date; book a seat with the person's own account, to the payment company"],
            ["Cars and homes", "PakWheels, Zameen", "Find a used car by price and city; find a house to rent"],
            ["Education", "Forman Christian College", "Admission deadlines and openings; apply (planned, TC-34)"],
            ["Government information", "DGIP passports, NADRA, FBR", "Fees and processing times, read word for word from the page"],
            ["News and reference", "Dawn, Wikipedia", "The top story; answer a plain question from an article"],
            ["Bills and payments", "Practice utility site and the test gateway; Stripe's test checkout; IESCO (look-up only)",
             "Look up a bill; pay it with the person typing the card into the real page"],
            ["Any other website", "Typed by the person, or settled from a name", "The AI planner, or a helper's \"Show me once\""],
        ],
        [18, 37, 45], title="Genres, sites and tasks in scope", size=19)
    d.lead("In scope.", "Typed goals in English, and goals mixing English and Urdu words such as \"50 hazar se kam "
           "sab se sasta Infinix mobile\"; any website address, and a website settled from a bare name with a \"Did "
           "you mean...?\" question; a catalogue of 31 sites by genre with per-site notes; look-ups and price "
           "comparisons answered word for word from the page; real orders, bookings and sign-ups behind the final "
           "screen; the help-me step for cards, one-time codes and CAPTCHAs; the trained estimator and three detail "
           "levels; Teach a task; My bookings; reading a step aloud in the system voice; the Windows installer and "
           "first-time setup; the evaluation in Chapter 4.")
    d.lead("Out of scope.", "Typing or storing card numbers, one-time codes or CAPTCHA answers (always the person's); "
           "getting around any CAPTCHA or bot check; websites whose robots.txt or terms forbid automation; repeated "
           "benchmark runs against live websites (local replicas only); macOS, Linux and mobile; local or offline "
           "language models; computer vision libraries such as OpenCV; voice input and a full Urdu interface, which "
           "remain future work (Section 5.3).")
