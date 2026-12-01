"""Chapter 3: System Design."""

FIG = "fig/"


def ch3(d):
    d.h1("System Design")

    # =================================================== 3.1 architecture
    d.h2("Application and Data Architecture")
    d.ps(
        "SIMBA is two programs that talk over one WebSocket: a desktop window the person sees, and a Python engine "
        "that drives the real website behind it. This section builds the picture outwards, from the system's place "
        "among the things around it, through the data that flows inside it, to the packages, components, classes and "
        "stores it is actually made of. Every figure in this chapter is followed by a reading of it, so that the "
        "design can be followed without first being fluent in UML.",
    )

    d.h3("The system in its surroundings: context diagram")
    d.p("Figure 3.1 is the context diagram, that is, the level-0 data flow diagram. It fixes the boundary of what was "
        "built and names everything outside it that SIMBA exchanges data with.")
    d.figure(FIG + "f3a_context.png", "Context diagram (data flow diagram, level 0)", width_in=6.5)
    d.lead("How to read it.", "The single ellipse is the whole system, numbered 0 as the convention requires. The "
           "four rectangles are external entities: things SIMBA exchanges data with but does not control. Each arrow "
           "is a flow of data, labelled with what actually travels along it, and the direction of the arrowhead is "
           "the direction the data moves.")
    d.lead("What it shows.", "Four boundaries, and what may cross each. The person gives a goal in plain words, the "
           "answers to questions, and the two decisions that matter (\"Do it\" and \"Pay now\"); they receive one step "
           "at a time, the choices, the final screen and the result. The website receives clicks, typing and "
           "navigation in the person's own session, and returns the page in three forms at once: the accessibility "
           "tree, the document and a layout snapshot. The language model service receives the goal and a numbered "
           "list of the elements on the page, and returns one move by number; the label on that flow is a design "
           "rule, not a description — no secret, nothing the person typed, and no card detail is ever put in that "
           "message. Windows DPAPI holds the key that encrypts the person's profile, which is decrypted in memory "
           "only for as long as it takes to type a value into a page.")
    d.lead("What to notice.", "There is no server in this diagram, because there is no server: SIMBA has no back end "
           "of its own, no account, and nothing is uploaded. The card is the clearest case of the boundary doing "
           "work. It is not drawn as a flow into SIMBA at all, because it never is one: the person types it into the "
           "website's own page, and SIMBA learns only that the boxes are no longer empty.")

    d.h3("What happens inside: level-1 data flow diagram")
    d.p("Figure 3.2 opens process 0 into the seven processes that do the work, and the five stores they keep data in.")
    d.figure(FIG + "f3b_dfd1.png", "Data flow diagram, level 1", width_in=6.6)
    d.lead("How to read it.", "Each circle is a process, numbered so that it can be referred to; the number is above "
           "the line and the name below it. Each open-ended rectangle labelled D1 to D5 is a data store on the "
           "person's own disk. The rectangles at the edges are the same external entities as Figure 3.1. An arrow "
           "into a store is a write, an arrow out of one is a read.")
    d.lead("What it shows.", "The loop that is the heart of the system. Process 1 settles what was asked and which "
           "website is meant, reading the catalogue (D2) for the site's genre and notes. Process 2 reads the page. "
           "Process 3 scores how heavy that page is, taking the person's own behaviour — hesitation, pointer path, "
           "re-reads — as a second input, and hands a detail level with its reason to process 5. Process 4 decides "
           "one move, calling the language model where no written plan or taught routine covers the site. Process 5 "
           "is the only process that talks to the person while a task runs: it asks a question, offers a choice, or "
           "puts up the final screen, and it reads the profile (D1) when a page asks for a detail the person has "
           "already given once. Process 6 carries the move out and immediately asks process 2 to read the page again, "
           "which is the verification. Process 7 presents the result and keeps what is worth keeping: the booking "
           "(D5), the trace of every step (D4), and the completed task as a recipe (D3) so that the same goal costs "
           "fewer model calls next time.")
    d.lead("What to notice.", "Two arrows carry the safety rule. A move that would change a record cannot reach "
           "process 6 except through process 5, and process 5 cannot pass it on until the person has answered. The "
           "arrow from 6 back to 2 is the other rule: nothing is believed to have worked because it was attempted. "
           "Both are one function in the code (carry_out), which is why they hold for every planner.")

    d.h3("How the code is organised: package diagram")
    d.p("Figure 3.3 is the package diagram. It is the same system again, now divided the way the source tree divides "
        "it, and coloured by who owns each part.")
    d.figure(FIG + "f3c_packages.png", "Package diagram, with the owner of each package", width_in=6.6)
    d.lead("How to read it.", "Each tabbed rectangle is a package: a folder of source files that belong together. "
           "Nesting means containment. A dashed arrow is a «use» dependency, pointing from the package that "
           "depends on the one it depends upon. The colour of a package is the member who owns it, in the sense "
           "defined in the Division of Work at the front of this report.")
    d.lead("What it shows.", "Two top-level packages and one shared one. Nothing in frontend/ imports anything in "
           "backend/, or the reverse; the only thing both depend on is shared/, which holds the contract, the "
           "Pydantic models and the TypeScript types that mirror them. Inside the engine, the orchestrator depends on "
           "the planners, the estimator, perception, the vault and the catalogue; the planners depend on the readers "
           "and on the model providers; perception's readers depend on perception itself and on nothing above them.")
    d.lead("What to notice.", "The dependency arrows all point in one direction, inwards and downwards: the "
           "orchestrator knows about perception, and perception knows nothing about the orchestrator. That is what "
           "allows perception to be tested against saved pages with no engine running, and the planners to be "
           "swapped for one another without touching either. The one deliberate bottleneck is the WebSocket: it is "
           "the only line crossing between the two processes, and every message on it is named in Table 3.1.")

    d.h3("What it is built from: component diagram")
    d.p("Figure 3.4 shows the running components rather than the folders, with the data each one owns.")
    d.figure(FIG + "f31_components.png", "Component diagram: application and data architecture")
    d.lead("How to read it.", "Each rectangle with the small two-pronged icon is a component: a part of the running "
           "system with a job and an interface. The ball-and-socket pair between the two large packages is a provided "
           "and required interface, which here is the WebSocket. The cylinders at the bottom are data stores. Dashed "
           "arrows are dependencies; solid ones carry data to an external system.")
    d.lead("What it shows.", "The Electron half holds four components and the site view. The main process creates one "
           "window holding two views: the site view, a Chromium WebContentsView with the real website at a fixed "
           "1280x800, and the overlay view, the React application, added after it so that it covers it — the "
           "relationship marked «covers». The engine half holds the WebSocket endpoint, the orchestrator, the "
           "planners, the safety gate, teaching and recipes on one side, and perception, the estimator, the model "
           "providers, the vault and the catalogue on the other.")
    d.lead("What to notice.", "The safety gate is drawn in red because it is the component with the unusual "
           "property: it is not optional and not bypassable. Every planner's move reaches the page through it. Note "
           "also the dashed arrow from the engine to the site view: the engine does not own a browser of its own, it "
           "attaches over the Chrome DevTools Protocol to the very view the person could look at by pressing \"See "
           "the real page\". There is exactly one browser in this system, and the person can always see it.")

    d.h3("Domain model: class diagram")
    d.p("Figure 3.5 shows the classes at the centre of the engine and how they are related.")
    d.figure(FIG + "f32_classes.png", "Class diagram of the engine's core")
    d.lead("How to read it.", "Each box is a class, with its name, then its attributes, then its operations. A "
           "hollow triangle points from a subclass to its parent; a plain arrow is an association; a filled diamond "
           "is composition, meaning the part does not exist without the whole. Italic names are abstract.")
    d.lead("What it shows.", "The loop asks a Planner for one Move at a time. A Move carries what to show the person "
           "(instruction and detail), what to do (a list of Operations, each naming an element by its integer id), "
           "what must be true afterwards (an Expectation), and three flags that decide how it is treated: question "
           "(it needs an answer), safe (it may run without a press of its own) and changes (it books, pays, registers "
           "or alters a record, so it must pass the final screen). Six planners implement the same interface: "
           "HardcodedPlanner and TripPlanner follow written plans, LLMPlanner and its subclass OpenGoalPlanner ask a "
           "language model, TracePlanner replays a remembered run and RoutinePlanner a taught one. Language models "
           "are reached through a Provider interface with an Anthropic implementation, an OpenAI-compatible one (used "
           "for OpenRouter, Gemini and Groq) and a FallbackProvider that tries them in order when one is busy.")
    d.lead("What to notice.", "The three flags on Move are where the project's rules live in the type system rather "
           "than in a convention. A planner cannot carry out an action; it can only describe one and say what kind it "
           "is. Because all six planners return the same object, the same verification, the same retry and the same "
           "final screen apply to all of them, and the comparison between them in Chapter 4 is a fair one.")

    d.h3("Data model")
    d.p("SIMBA has no server and no shared database: everything is kept on the person's own computer. Figure 3.6 "
        "gives the logical data model.")
    d.figure(FIG + "f33_data_model.png", "Logical data model of the local stores (crow's foot notation)")
    d.lead("How to read it.", "Each box is an entity, with its key marked PK and its fields listed with their types. "
           "The line ends carry the relationship: a crow's foot means many, a single bar means exactly one, and a "
           "circle means optional, so a bar-and-crow's-foot pair reads \"one to many\".")
    d.lead("What it shows.", "Five stores and how they relate. The catalogue of websites and their tasks is a JSON "
           "file, one row per website, carrying its genre, whether it has been tested live, and any note that helps "
           "a planner. Trace memory — the record of runs that succeeded, keyed by goal and site — is a SQLite "
           "table. Taught routines and the recipes learned from completed AI tasks are JSON files of steps that "
           "record meaning (a role and a label) rather than a position or a selector, which is why they survive a "
           "page being re-laid-out. Bookings keep only what the person chose and what the website confirmed. The "
           "profile (name, phone, email, address, city, CNIC) and the site credentials are encrypted with Windows "
           "DPAPI.")
    d.lead("What to notice.", "There is no table of card numbers, and no field anywhere that could hold one. The "
           "booking entity keeps the amount as the website stated it and the website's own reference, which is what a "
           "person needs in order to ask about an order later, and nothing that could be used to make a payment. "
           "Nothing in this model is committed to the repository: the encrypted files are created on the person's "
           "machine at first use.")

    # ======================================= 3.2 interactions
    d.h2("Component Interactions and Collaborations")
    d.p("The architecture above says what the parts are. This section says how they talk: first one ordinary step, "
        "then the two interactions where the rules matter most (a payment, and a website nobody wrote a plan for), "
        "then the same collaboration drawn by structure rather than by time, and finally the states the person sees.")

    d.h3("One step, from the goal to the verified action")
    d.figure(FIG + "f34_seq_step.png", "Sequence diagram: one task through the perceive, decide, act and verify loop", max_h_in=8.6)
    d.lead("How to read it.", "Time runs downwards. Each vertical dashed line is a lifeline: one participant's "
           "existence through the interaction. A solid arrow is a call, a dashed one a return. A box labelled loop, "
           "alt or opt is a combined fragment: loop repeats while its condition holds, alt chooses between two "
           "operands separated by a dashed line, and opt happens only if its condition holds.")
    d.lead("What it shows.", "The overlay sends task.start with the goal. The orchestrator routes it, reads its "
           "details and asks for anything missing before touching the website. Then it loops. Perception reads the "
           "page through three Chrome DevTools Protocol calls and returns a numbered list of elements and what the "
           "page says. The estimator scores the page and the overlay is told the detail level with a reason. The "
           "planner is asked for the next move; when it is the AI planner, the prompt carries element numbers and "
           "page text with personal values redacted, and the model answers with an action such as click(14). The alt "
           "fragment is the division that gives the system its character: a move that is a real choice, a detail to "
           "type, or a change to a record is presented to the person and waits; a move that is merely safe runs as "
           "part of a visible checklist with one Pause. The orchestrator then resolves the number to a live element, "
           "acts once, reads the page again and verifies the expectation. The opt fragment at the bottom is recovery: "
           "one retry with a different strategy, and if that fails too, a stop with the reason and the offer of \"Show "
           "me once\".")
    d.lead("What to notice.", "The model's reply is a number, never a selector, and it crosses only one lifeline "
           "boundary before the engine turns it into a live element. Notice also that perception is called twice per "
           "iteration — once to decide and once to check. That doubles the reading cost of a step and is the price "
           "of never claiming an action worked when it did not.")

    d.h3("The final screen and the payment hand-over")
    d.figure(FIG + "f35_seq_final_pay.png", "Sequence diagram: the final screen and the payment hand-over", max_h_in=8.6)
    d.lead("What it shows.", "Any planner may propose a move that changes something; only the safety gate may carry "
           "it out. The gate reads what, how much and when from the page itself, and puts up the final screen. The "
           "alt fragment covers the two answers. \"Don't\" ends the task with nothing changed and says so. \"Do it\" "
           "presses the site's own button once — once, because a second press could place a second order. The opt "
           "fragment below is the payment: if the page then asks for a card, the help-me step shows only the card "
           "boxes of the real page, zoomed; the person types into the real page; the gate polls for how many "
           "characters each box holds and nothing else; and the pay screen states the amount as the page states it "
           "before SIMBA presses the page's own Pay button.")
    d.lead("What to notice.", "Follow the card. It travels from the person to the website along an arrow that never "
           "touches the gate's lifeline. The only arrow from the page back to the gate is labelled \"counts only, "
           "never the text\". That is the whole of the payment design: SIMBA presses the button, the person types the "
           "number, and the two never meet.")

    d.h3("A website nobody wrote a plan for")
    d.p("Figure 3.9 is the interaction the advisor's direction of 12 November made central: a goal on a website the "
        "project has never seen, with the address itself only half given.")
    d.figure(FIG + "f3e_seq_ai.png", "Sequence diagram: an unfamiliar website, through the language model planner", max_h_in=8.4)
    d.lead("What it shows.", "The goal is read once, and settled as a comparison; from that moment, ordering, paying "
           "and adding to a cart are forbidden for the whole task, whatever the model later proposes. The website "
           "box says price.oye.pk, which does not exist, so the settling component tries the endings in the order "
           "they are used in this country and comes back with priceoye.pk; the opt fragment is the question \"Did you "
           "mean priceoye.pk?\", which is asked rather than assumed. robots.txt is fetched and read under RFC 9309 "
           "before the site is opened at all. Then the loop runs as in Figure 3.7, with one difference, drawn as the "
           "alt fragment: the readers are tried first, and when a reader can answer from the page — a table, a fact "
           "list, a grid of prices — the answer costs no model call at all. The model is asked only for the next "
           "move, and never for the answer.")
    d.lead("What to notice.", "The order of the alt operands is the cost design of the whole system. On the nine "
           "live websites measured in Chapter 4, most comparisons ended with no model call for the answer itself, "
           "which is why a night of thirty-two live runs cost $0.067. It is also an accuracy design: an answer read "
           "from the page can be quoted back word for word and checked against the page, and an answer from a model "
           "cannot.")

    d.h3("Teaching a task, and running it with no model at all")
    d.figure(FIG + "f3f_seq_teach.png", "Sequence diagram: teaching a task once, and replaying it", max_h_in=8.0)
    d.lead("What it shows.", "Two interactions, each in a ref frame. In the first, a helper is present. The site view "
           "moves below the teach bar and is shown rather than covered — one of only two places in the whole design "
           "where the person sees the real website inside the SIMBA window. Every click and every piece of typing the "
           "helper does is recorded, and each one is described the way it will have to be found again: by its role, "
           "its words and its place, never by a selector that the site's next deployment would break. In the second, "
           "which may be days later and without the helper, the person presses a tile. Each step is found on the page "
           "as it is now, carried out, and verified, and a step that would change a record still goes to the final "
           "screen.")
    d.lead("What to notice.", "The language model has no lifeline in this diagram, because it takes no part. That is "
           "the point of the feature: a taught task runs with no key, no network call to a model and no cost, which "
           "is what makes it the fallback when a model is unavailable, when a site is too unusual to plan, or when a "
           "family simply does not want a model involved in a routine task. It replayed 10 times out of 10 in "
           "testing (TC-24).")

    d.h3("The same collaboration, drawn by structure")
    d.figure(FIG + "f3d_collab.png", "Communication diagram of one step", width_in=6.4)
    d.lead("How to read it.", "A communication diagram shows the same messages as a sequence diagram, arranged by "
           "who talks to whom rather than by time. Each box is an object, each line is a link between two objects "
           "that can talk, and the numbers give the order of the messages along those links.")
    d.lead("What it shows.", "Which objects are actually connected. The overlay talks to the person and to the task "
           "loop, and to nothing else. The planner talks only to the loop. The site view is reached by two objects "
           "only: the safety gate, which carries out moves, and the loop, which reads the page to verify them.")
    d.lead("What to notice.", "Count the lines touching :SiteView. There are two, and one of them is read-only. "
           "Every write to the real website in the entire system passes through message 10, from the gate, after "
           "message 9 has come back from the person. A reader checking the claim \"nothing happens without the "
           "person\" can check it here by structure, without reading the code.")

    d.h3("The states a task moves through")
    d.figure(FIG + "f38_states.png", "State machine of a task as shown to the person")
    d.lead("How to read it.", "Each rounded box is a state the task can be in; each arrow is a transition, labelled "
           "with what causes it. The filled circle is the start and the ringed circle the end.")
    d.lead("What it shows.", "The states are deliberately the ones the person is shown in the status chip at the top "
           "of the screen, not internal ones: reading the request, working, waiting for you, acting, stuck, done, "
           "stopped. There is no silent state.")
    d.lead("What to notice.", "Every path out of this machine ends somewhere the person is told about. \"Stuck\" is a "
           "first-class state with its own sentence and its own offer, rather than an error; it is what the system "
           "does instead of guessing, and it is reached deliberately by the rule that three moves without progress "
           "end a task.")

    d.h3("The WebSocket contract")
    d.p("Every message between the two halves has the envelope {type, task_id, payload} and is defined once in "
        "CONTRACT.md, with Pydantic models in shared/schema.py and TypeScript types in shared/schema.ts. Table 3.1 "
        "lists the principal messages. Nothing crosses the boundary that is not in this table: a field may be added "
        "if it is optional, but a rename or a removal needs all three owners to agree.")
    d.table(
        ["Direction", "Message", "Purpose"],
        [
            ["Engine to overlay", "history.offered", "On connect: recent goals, the person's tiles, catalogue sites and genres"],
            ["Overlay to engine", "task.start", "The goal as typed, optionally a site, a routine, or answers to keep (Change)"],
            ["Engine to overlay", "state.changed, task.started", "Status for the chip; the task's id and estimated steps"],
            ["Engine to overlay", "step.presented", "One step: instruction, detail, fields, actions, kind (question, final, help-me, checklist)"],
            ["Overlay to engine", "step.response", "The action chosen and any typed values (never sent to a model)"],
            ["Engine to overlay", "load.updated", "Detail level and the one-line reason"],
            ["Overlay to engine", "level.override", "The person's own level, optionally locked"],
            ["Overlay to engine", "telemetry", "Hesitation, pointer path and presses for the level rules"],
            ["Overlay to engine", "trust.requested", "See the real page"],
            ["Engine to overlay", "page.preview", "A picture of the covered view with a ring on the target; card boxes masked"],
            ["Engine to overlay", "step.failed, help.requested", "A step carried past, or a stop with its reason"],
            ["Engine to overlay", "task.completed, task.failed", "The result (answer, booking) or the end with what was and was not done"],
            ["Overlay to engine", "task.cancel", "Stop"],
            ["Overlay to engine", "teach.start, teach.answer", "Teach a task: start watching, answer its questions"],
            ["Engine to overlay", "teach.watching", "Each step recorded while teaching"],
            ["Both", "routine.export, routine.file, routine.import", "Share a taught task as a file"],
            ["Overlay to engine", "site.add", "Add a website to the person's catalogue"],
        ],
        [18, 30, 52], title="Principal WebSocket messages (CONTRACT.md)", size=19)

    # ====================================== 3.3 system architecture
    d.h2("System Architecture")
    d.ps(
        "Figure 3.13 is the deployment view: what runs where, on one machine.",
    )
    d.figure(FIG + "f36_deployment.png", "Deployment diagram")
    d.lead("How to read it.", "Each three-dimensional box is a node: a device or an execution environment. The boxes "
           "inside them are the artefacts deployed on that node. The lines between nodes are communication paths, "
           "labelled with the protocol.")
    d.lead("What it shows.", "Everything runs on the person's Windows PC. SIMBA.exe is the Electron process; its main "
           "process places the views and opens the Chrome DevTools Protocol port 9222 on 127.0.0.1. The Python "
           "runtime, bundled by the installer, runs Uvicorn and FastAPI on 127.0.0.1:8000. The engine attaches to the "
           "site view with Playwright's connect_over_cdp, so it drives the same browser view the person could look "
           "at. Outside the PC are the target websites over HTTPS, the language model providers over HTTPS, and, "
           "during development and testing only, the local Flask replicas and the test payment gateway.")
    d.lead("What to notice.", "Both local ports are bound to 127.0.0.1 and not to the machine's address, and the "
           "overlay's own origin is the only one the engine accepts: a request from another origin is refused with "
           "403, which was checked on the packaged application. The deployment is also the reason the installer is "
           "200 MB: it carries Electron, a Python runtime with the engine's packages, and Playwright's Chromium, so "
           "that the person needs nothing else installed and no command line.")

    d.h3("The two views, and why the website is covered rather than hidden")
    d.p("One decision shapes every other: how the real website is kept out of sight while remaining fully alive. "
        "Figure 3.14 draws the three arrangements and the measurements that settled the choice.")
    d.figure(FIG + "f3g_views.png", "How the site view and the overlay are layered, and the measured alternatives", width_in=6.6)
    d.lead("What it shows.", "On the left, the ordinary arrangement: the site view is added to the window first at a "
           "fixed 1280x800 at the window's origin and left visible, and the overlay view is added after it, so that "
           "it is composited on top of every part of the site view the window shows. On a screen smaller than "
           "1280x800 the rest of the site view simply lies past the window's edge. In the middle, the help-me step, "
           "where a region of the real page is placed and zoomed inside the window so the person can type into the "
           "website itself. On the right, the teach bar, where the site view starts below the bar and is deliberately "
           "shown, because the helper is working on the real website.")
    d.lead("What to notice.", "The table beneath the three panels is the reason for all of it. Covering the view "
           "gives a full viewport, working clicks and 20 screenshots out of 20. Hiding it with setVisible(false) "
           "keeps the viewport and the clicks but gives 2 screenshots out of 5, because Chromium stops repainting a "
           "surface it believes nobody can see, and \"See the real page\" depends on those screenshots. Positioning "
           "the view outside the parent window collapses its viewport to 0x0, after which reads still work but every "
           "click fails with \"element is outside of the viewport\" — the most misleading of the three failures, "
           "because the system appears to be working.")

    # ====================================== 3.4 architecture evaluation
    d.h2("Architecture Evaluation")
    d.p("Each major technology choice was made against an alternative and, where possible, measured rather than "
        "argued. Table 3.2 records the choices.")
    d.table(
        ["Concern", "Chosen", "Alternative considered", "Why"],
        [
            ["Application shell", "Electron desktop app", "Browser extension; website", "Only a desktop shell can cover the real site completely while every click still lands on the real page with its real session."],
            ["Hiding the website", "Covered by the overlay", "setVisible(false); off-window", "Covered: 20 of 20 screenshots. Hidden: 2 of 5. Off-window: viewport collapses to 0x0 and every click fails."],
            ["Browser control", "Playwright over CDP", "Selenium; a browser extension's DOM access", "Drives Electron's own view; reads the accessibility tree, DOM and layout snapshot in one session."],
            ["Engine language", "Python 3.12, FastAPI", "Node.js in Electron", "scikit-learn for the estimator, Playwright's Python API, typed models with Pydantic shared with the contract."],
            ["Interface", "React, TypeScript (strict), Tailwind, Zustand", "Plain HTML", "Typed components, one store, layouts tested at three scalings."],
            ["Agent loop", "Written directly", "LangChain", "SIMBA needs its own verification, retry and safety behaviour; the framework does not provide it."],
            ["Language model access", "OpenRouter with Gemini and Groq fallbacks", "One provider", "Reliability and cost: when one is busy the next answers (TC-21)."],
            ["Pop-up detection", "Structure from layout", "OpenCV on screenshots", "Out of scope by rule; layout detection proved reliable and cut mean task time from 61.3 s to 17.1 s."],
            ["Reading an answer", "Readers over the page's own text", "Asking the model to answer", "An answer read from the page can be quoted and checked; most comparisons now cost no model call for the answer."],
            ["Estimator", "Ridge regression on 9 features", "Image and motion features; hand-written rules", "Visual features did not help (held-out error 0.528 against 0.524); rules caught 2 of 8 overwhelming pages, the model 6 of 8."],
            ["Storage", "Local SQLite and JSON, DPAPI encryption", "A cloud database", "Nothing personal needs to leave the computer."],
            ["Paying", "The person types the card; SIMBA presses Pay", "SIMBA types a stored card", "The card never enters SIMBA's memory, logs, pictures or prompts, so no amount of later carelessness can leak it."],
        ],
        [16, 20, 20, 44], title="Technology choices and their justification", size=18)
    d.h3("The covered-view experiment")
    d.ps(
        "Before any feature was built, a spike tested the one assumption the whole design rests on: that a website "
        "can be kept out of the person's sight and still be driven and photographed reliably. Three placements of the "
        "site view were measured, and are drawn in Figure 3.14. Covering it with the overlay kept a 1280x800 "
        "viewport, clicks worked, and 20 of 20 screenshots succeeded. Hiding it with setVisible(false) kept the "
        "viewport and clicks, but screenshots alternated between success and failure (2 of 5), because Chromium stops "
        "repainting a surface it believes is invisible; content was correct whenever a capture did return, and "
        "lazy-loaded content still fired, so it is compositing alone that is at risk. Positioning it outside the "
        "window collapsed the viewport to 0x0: reads still worked but every click failed. The covered design was "
        "adopted, and later shown safe at 125% and 150% scaling on a 1080p laptop, where the window is smaller than "
        "the site view.",
    )
    d.table(
        ["Placement", "Viewport", "Screenshots", "Click"],
        [["Covered by the overlay, visible", "1280x800", "20 of 20", "Works"],
         ["setVisible(false)", "1280x800", "2 of 5", "Works"],
         ["Positioned outside the window", "0x0", "0 of 5", "Fails"]],
        [40, 20, 20, 20], title="Measured effect of how the website view is hidden", size=20, center_cols=(1, 2, 3))

    # ====================================== 3.5 external interfaces
    d.h2("Component-External Entities Interface")
    d.p("Table 3.4 states each boundary from Figure 3.1 as an interface, with what is allowed to cross it and what is "
        "not. The right-hand column is the one that was designed; the others follow from it.")
    d.table(
        ["External entity", "Interface", "What crosses it", "What never crosses it"],
        [
            ["Target website", "HTTPS, through the covered Chromium view", "Clicks, typed values the person agreed to, page loads", "Anything the person did not agree to; a second press of a change"],
            ["Payment company (JazzCash, Stripe test checkout)", "The company's own page, loaded in the same view", "One press of the company's Pay button, after \"Pay now\"", "The card number, expiry or code — these are typed by the person into the company's page"],
            ["Language model service (OpenRouter; Gemini and Groq as fallback)", "HTTPS JSON (OpenAI-compatible or Anthropic API)", "System prompt, numbered element list, redacted page text, the goal", "Credentials, card details, typed personal values, selectors"],
            ["Windows", "DPAPI; the system speech voice; the file system", "Encrypted profile and vault; text read aloud on request", "Plain-text secrets"],
            ["Local replicas and test gateway", "HTTP on 127.0.0.1 (5000, 5100, 5200)", "Test runs, published test cards", "Real money"],
        ],
        [20, 23, 29, 28], title="Interfaces to external entities", size=19)
    d.p("The orchestrator's prompt to the language model is built so that the model can only choose; it cannot act. "
        "It names an element by number and, for typing, refers to a value by key; the engine substitutes the real "
        "value after the model has answered. A site note from the catalogue can guide the model (for example \"the "
        "fee table is on the ordinary passport page\"), and a page too long to send whole leads with the parts about "
        "the goal. Trimming the element list this way took the mean prompt from 2,183 to 1,722 tokens a step, a fall "
        "of 21%, without changing the model's choice on any of seven pages (TC-20).")

    # ====================================== 3.6 screens
    d.h2("Screenshots/Prototype")
    d.h3("Workflow")
    d.p("Figure 3.15 is the complete workflow as an activity diagram with one swim lane each for the person, the "
        "overlay, the engine and the website.")
    d.figure(FIG + "f37_activity.png", "Activity diagram of a task, with swim lanes", max_h_in=8.6)
    d.lead("How to read it.", "Each vertical lane belongs to one participant, and an action is drawn in the lane of "
           "whoever performs it. A diamond is a decision, with its answers on the outgoing arrows. The filled circle "
           "is the start; the ringed circle is the end.")
    d.lead("What it shows.", "The whole task from the typed goal to the kept result, and in particular which "
           "participant does what. Reading across the lanes at any decision shows who is deciding: the branch for a "
           "real choice and the branch before anything is changed both cross into the person's lane, and no other "
           "branch does.")
    d.lead("What to notice.", "The loop back from verification to perception, and the two exits from it: a successful "
           "check continues the task, a failed one goes once round a different way, and a second failure leaves the "
           "diagram through \"stop and say why\" rather than through the end node. A task that cannot be done has an "
           "ending of its own, and it is a designed one.")
    d.h3("Screens")
    d.p("The screens below are captures of the real overlay at its frozen 1280x800, built from the source as it "
        "stands and driven into each screen in turn by a scripted engine (tools/screenshots.py). They are not "
        "mock-ups: every pixel is the application's own React code rendering the messages of Table 3.1. Because the "
        "engine is scripted rather than live, the values in them are sample values; the scripted engine sends no "
        "catalogue, so the grid of website cards that sits under the two boxes on a running system is absent "
        "from Figure 3.17; and in Figure 3.23 the area where the real page's card boxes would appear is empty, "
        "because the capture has no website behind it.")
    d.p("The interface was rebuilt in late November 2026 in what the team called the ledger look: one raised "
        "element on a screen (the thing to press), hairline cards, a two-column grid of websites with uniform "
        "69-pixel cards, and capitals reserved for the names of fields and sections rather than for sentences said "
        "to the person. The measurements of that change are in Section 4.2. A dark green rail on the left carries "
        "the task and what is done so far, the step sits in the centre, and the result being built fills the card "
        "on the right.")
    shots = [
        ("shot_welcome.png", "First-time setup, the first thing a new person sees: one question, and where the answer stays"),
        ("shot_home.png", "The home screen: what to do, which website, the quick tasks, and My bookings"),
        ("shot_readback.png", "The plan read back, before anything is done on the website"),
        ("shot_working.png", "SIMBA working: the step in the centre, the result waiting to be filled on the right"),
        ("shot_choose.png", "\"Which one?\": a real choice offered as cards, with what distinguishes them"),
        ("shot_final.png", "The final screen: what will happen, what it costs, and two buttons with no default and no timer"),
        ("shot_folded.png", "The simplest detail level, which the estimator chooses on a heavy page and explains"),
        ("shot_helpme.png", "The help-me step for a card: the sentence, the site, and the person's two buttons"),
        ("shot_answer.png", "A finished look-up: the answer as the website stated it, and where it came from"),
    ]
    for f, t in shots:
        d.figure(FIG + f, t, width_in=6.4)

    d.h2("Other Design Details")
    d.h3("Perception")
    d.ps(
        "Perception turns a page into the numbered list the planners choose from. One CDP session makes three calls: "
        "the full accessibility tree, the DOM, and a layout snapshot with bounds and computed styles. "
        "serializer.build_elements joins them by node and keeps what a person could use. Three modules read the same "
        "parsed snapshot so that they agree on what the page looks like. overlays.py finds what covers what, "
        "including pop-ups with no dialog markup, from position, z-index and bounds. interactivity.py finds controls "
        "the accessibility tree calls text: an element with a computed pointer cursor, or three or more siblings with "
        "the same class inside a floating panel, is something a person is being told to click; such elements are "
        "flagged inferred and given a role. content.py reads what the page says: headings, table rows paired with "
        "their column headers, label and value pairs, and unusually large text.",
    )
    d.figure(FIG + "f39_perception.png", "Perception pipeline")
    d.lead("How to read it.", "The diagram is a pipeline: the three captures enter on the left, are joined in the "
           "middle, and leave on the right as the two things the rest of the system consumes — the numbered "
           "element list and the page's content.")
    d.lead("What to notice.", "The join is the whole idea. Neither the accessibility tree nor the layout alone is "
           "enough: the tree knows roles and names but misses the six station options that a component library drew "
           "as list items, and the layout knows that six boxes sit in a floating panel but not what they mean. "
           "Joined, they produce a list in which those six options are numbered like any other control, which is "
           "what lets a model choose one by number.")
    d.h3("The readers: answering from the page")
    d.ps(
        "Three readers sit on top of perception and answer directly from the page's own words. tables.py pairs rows "
        "with their column headers, which is how the four urgent passport fees come back each beside its number of "
        "pages and its period. facts.py reads label-and-value pairs and the figure that stands nearest the words of "
        "the question. compare.py reads a list of results — name, the price actually paid rather than a crossed-out "
        "one, and whatever else the card states — keeps only the entries that are the thing asked for, and names the "
        "cheapest with what it was compared against.",
        "Two rules make the readers honest. An answer must be quoted from the page rather than composed, so that it "
        "can be checked against the page the person is offered; and where the page gives no figure, the reader says "
        "so instead of estimating. The second rule is what produced the sentence \"the page text gives no prices, so "
        "I can only name the first listing\" on one live run — an honest non-answer, which is the correct behaviour "
        "and was counted as such in Chapter 4.",
    )
    d.h3("Settling which website is meant")
    d.ps(
        "A person does not type an address; they type a name. site_check.py turns \"nadra\" into nadra.gov.pk by "
        "trying the endings in the order they are actually used in this country and taking the first that answers, "
        "which takes 0.7 to 5.0 seconds for a real name and 0.7 seconds to conclude that a name is not real. Where "
        "the name does not exist but a near one does, SIMBA asks — \"Did you mean priceoye.pk?\" — rather than "
        "choosing. Where the website box names one website and the goal names another, it asks which to use; it "
        "never silently picks one. robots.txt is then read under RFC 9309 before the site is opened at all.",
        "An earlier version asked every ending to the end and put .pk first; it took 2.0 to 16.5 seconds and guessed "
        "\"nadra\" and \"hec\" wrongly, because real-looking names exist under many endings: nadra answers under five "
        "of eight, daraz under five, hec under five. Stopping at the first real answer, in the order these endings "
        "are actually used, is both faster and right more often.",
    )
    d.h3("The cognitive load estimator")
    d.ps(
        "The estimator predicts how overwhelming a page will feel. Nine features are computed from the page: "
        "controls, links, inferred controls, text density in the visible area, nesting depth, overlays, form fields, "
        "the ratio of dead links, and reading grade. A ridge regression, chosen because it is small, interpretable "
        "and suited to a small labelled set, maps them to a predicted rating on the five-point scale of the rating "
        "study. The application reads the trained weights from a JSON file, so scikit-learn is needed only for "
        "training.",
        "Ratings were collected online from 23 October to early November 2026, in three sets of page pictures, on the "
        "question \"How overwhelming does this page feel?\"; ratings made on phones were excluded, leaving 23 raters "
        "and 63 pages. Text density did most of the work (Spearman 0.82 with the page means in the first round), "
        "while overlays added almost nothing. Adding image area and motion features did not improve held-out error "
        "(0.528 against 0.524), so the simpler model was kept.",
    )
    d.figure(FIG + "f310_estimator.png", "Estimator and detail-level pipeline")
    d.lead("What it shows.", "Two inputs meet. The page's own features give a predicted load, which sets the "
           "starting detail level. The person's behaviour — hesitation before answering, a wandering pointer, a step "
           "read more than once — then folds a step simpler while it is on screen. The person's own choice "
           "overrides both and can be locked.")
    d.lead("What to notice.", "The model only ever chooses between three levels, and every change is accompanied by "
           "a sentence saying why (\"This website is busy, so I'm showing you less.\"). A wrong prediction therefore "
           "costs a person one press, not a failed task, which is the reason a small interpretable model was "
           "preferred to a more accurate opaque one.")
    d.h3("Three ways to plan, one way to act")
    d.ps(
        "Written plans exist for the original three flows (the train search, the bill and course registration); they "
        "are fast and predictable. The AI planner handles every other site and goal. Taught routines replay a "
        "helper's demonstration with no model calls, and a task the AI completes is saved the same way as a recipe, "
        "so the second run of the same goal needed 9 model calls where the first needed 17. All of them produce the "
        "same Move objects and pass through the same execution, verification and safety path. That is what makes a "
        "fair comparison between them possible, and it is also why a safety rule fixed once is fixed for every "
        "planner.",
    )
    d.h3("Verification and recovery")
    d.ps(
        "Every Move states what must be true afterwards: a URL containing something, a label gone or present, a "
        "field holding a value, a list opening, the page saying something, or at least some rows. After acting, the "
        "engine reads the page again and checks. A failed check is retried once with a different strategy. Two kinds "
        "of step get one attempt only: a step that waits for a list to open, and a step that changes something, "
        "because a second press could make the change twice. Three moves without progress stop the task with a plain "
        "sentence and the offer of \"Show me once\".",
    )
    d.h3("Dates")
    d.ps(
        "A date in a goal is turned into one exact date from today's date before anything is done: \"next Friday\", "
        "\"tomorrow\", \"25 Nov\", \"30/11\" and ISO dates are understood, a year written in the goal is kept, and a "
        "past or impossible day is refused. A calendar on the website is read for the month and year it shows and "
        "moved by the difference, with at most three corrections; the box is read back after choosing, and every "
        "read-back says the full date with the year.",
    )
    d.h3("Design language")
    d.ps(
        "The interface was redesigned twice. The first redesign, in early November 2026, followed feedback that the "
        "earlier version looked childish: it introduced the forest green and off-white palette, the Atkinson "
        "Hyperlegible typeface designed for legibility, consistent sentences for the same situation, and one colour "
        "rule — green means SIMBA is working, amber means it is the person's turn.",
        "The second, at the end of November, was about weight rather than colour. Measured in the real window at "
        "1266x632, the first screen went from three raised elements to one (the button to press), a task screen from "
        "two to none while there is nothing to press, the website grid from three uneven columns to two uniform ones "
        "with no name wrapping to a second line, and the accent colour from twelve uses on the home screen to six in "
        "three defined roles. Sixteen contrast tests hold the palette at AAA for body ink and at least 4.5:1 for "
        "every other pairing, in both light and dark. The rule that came out of it, and is now written into the "
        "stylesheet, is that capitals and letter-spacing belong to the names of fields and sections and never to a "
        "sentence said to the person, because a sentence in capitals shouts.",
    )
