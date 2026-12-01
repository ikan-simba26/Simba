"""Front matter text: abstract, keywords, acknowledgement, contributions, revision history."""

TITLE = "SIMBA"
SUBTITLE = "Simplified Interface for Mindful Browsing Assistance"
TEAM = [("261925943", "M. Raham Wasim"), ("261937062", "Nahail Irfan"), ("261910678", "Aly Mujtaba")]
ADVISOR = "Ms. Samia Asloob Qureshi"
# The department's title page carries both advisor lines. This project was
# supervised by one advisor, so the second line says so rather than being
# left off the page (the advisor's review of 1 December asked for it back).
SECOND_ADVISOR = "None (single-advisor project)"
# Printed under the college on the title page (the advisor's review of
# 1 December asked for a date or session; Raham gave the session on 1 December).
SESSION = "Session 2022–2026"
SUBMITTED = "December 2026"

ABSTRACT = [
    "Essential services in Pakistan have moved online. An electricity bill is checked on a distribution company's "
    "portal, a train seat is booked on Pakistan Railways' website, a passport fee is read on the Directorate General "
    "of Immigration and Passports' pages, an identity card fee on NADRA's, and a book or a phone is ordered from a "
    "shop that exists only on the web. Every one of those websites assumes a reader who scans a dense page quickly, "
    "holds a reference number in mind while hunting for the box it goes in, and is not thrown by a pop-up on arrival "
    "or a menu of forty links. A large number of people are not that reader. For someone with an attention "
    "difficulty, with dyslexia, with a memory difficulty or with anxiety, and equally for an older adult or a person "
    "who reads English slowly, the website is the hardest part of the task, not the task itself. The barrier is not a "
    "missing label that a screen reader would announce; it is the amount the page asks the person to deal with at "
    "once. Cognitive Load Theory names this the extraneous load: the part of the demand that comes from how a task is "
    "presented rather than from the task, and the part that design can take away (Sweller, 1988). The consequence is "
    "not inconvenience but exclusion: the bill goes unpaid, the ticket is bought through someone else, the fee is "
    "asked of a relative, and a person who could do the task is made dependent for it.",
    "The tools that exist today do not close this gap, because each of them solves a neighbouring problem. Screen "
    "readers were built for blindness and read a page out in full, which adds load for a sighted person who is "
    "already overwhelmed. Reader modes and ad blockers quieten a page but leave the person to navigate the site and "
    "fill its forms. Text aids help with reading and complete nothing. At the other end, the recent large language "
    "model browser agents do complete a task, and are built for a capable user who wants speed: they take the task "
    "over, they do not adapt to how the person is coping, and they decide, on the person's behalf and often with "
    "their money, at the moments where the person is the only one who should decide. Nothing in that landscape both "
    "finishes a real task on a real website and leaves the person in charge of it.",
    "This report presents SIMBA (Simplified Interface for Mindful Browsing Assistance), a Windows desktop "
    "application built to occupy exactly that gap. The person says what they want in one plain sentence. SIMBA opens "
    "the real website in a browser view of its own and covers that view completely with its own interface, so every "
    "click lands on the real site, with its real session and its real security checks, while the person never sees "
    "the clutter. A perception stage reads each page over the Chrome DevTools Protocol into a numbered list of the "
    "elements a person could actually use, joining the accessibility tree with the document and a layout snapshot so "
    "that controls the tree misses are still found. A planner, either a written plan for a known site, a routine a "
    "helper taught once, or a large language model for any other website, chooses one action at a time by number; "
    "the language model never emits a selector, never receives a credential or a payment detail, and never receives "
    "anything the person typed. After every action the page is read again and the effect checked against what the "
    "plan expected, and a step that did not take effect is retried once in a different way before the task stops "
    "with a plain explanation. A cognitive load estimator, a ridge regression trained on 23 people's ratings of 63 "
    "real pages, sets how much the interface shows and folds it simpler when the page is heavy or the person "
    "hesitates. Anything that books, orders, registers, submits or changes a record happens only after a dedicated "
    "final screen that states in plain words what is about to happen and offers two buttons with no default. Card "
    "numbers, one-time codes and CAPTCHAs are never typed, read or stored by SIMBA: the card form is zoomed out of "
    "the real page in a help-me step, the person types into the real website, and SIMBA learns only whether the "
    "boxes are filled before pressing the site's own Pay button on an explicit \"pay now\".",
    "SIMBA works. The trained estimator caught 6 of 8 overwhelming pages where the hand-written rules it replaced "
    "caught 2 of 8, with a rank correlation against human ratings of 0.778 against 0.492. Finding pop-ups from "
    "layout rather than markup cut mean task time from 61.3 s to 17.1 s and removed a guaranteed timeout. A task "
    "taught once by a helper replayed 10 times out of 10 with no model call at all. On nine live Pakistani and "
    "international websites, including four never seen before the run, every look-up and price comparison returned "
    "the right answer, checked by hand, in 27 to 66 seconds for $0.067 of model calls across 80 calls. On Pakistan "
    "Railways, a booking ran end to end with no error, live: signed in, the one open class and its fare offered, the "
    "seat taken, the order submitted and the payment company's card page handed to the person, at 10 model calls and "
    "$0.123, stopping where it must, on the person's refusal to pay. A real order was placed on a live bookshop "
    "through the final screen, cash on delivery, by a team member with their own account. The regression gate stands "
    "at 2,201 backend and tool tests passing with none failing, and the application installs from a single 200.1 MB "
    "installer and reaches its first screen in 6.4 seconds. What SIMBA shows is that task completion and cognitive "
    "accessibility are not opposed: a system can finish the real task and still leave every decision, every payment "
    "and every secret in the hands of the person it is working for.",
]

KEYWORDS = ("Cognitive accessibility, cognitive load, extraneous load, web automation, web agents, large language "
            "models, human-in-the-loop control, assistive technology, Electron, Playwright, Chrome DevTools "
            "Protocol, FastAPI, ridge regression, learning from demonstration.")

ACK = [
    "We are grateful to our advisor, Ms. Samia Asloob Qureshi, for her guidance throughout the year. Her direction "
    "of 12 November 2026, that SIMBA must carry out real tasks on real websites and not appear limited to a few "
    "fixed flows, changed the project for the better, and her questions about safety and control shaped the "
    "final-screen and payment rules described in this report.",
    "We thank the Department of Computer Science at Forman Christian College (A Chartered University) for the "
    "courses and facilities on which this work rests, and the faculty whose teaching in software engineering, "
    "human-computer interaction, databases and machine learning we drew on directly.",
    "We thank the 23 people who rated web pages for the cognitive load study, often on their own time, and everyone "
    "who tried early versions of SIMBA and told us plainly where it was confusing. We also thank the maintainers of "
    "the open-source projects SIMBA is built on, among them Electron, React, Playwright, FastAPI, Pydantic and "
    "scikit-learn.",
    "Finally, we thank our families for their patience during a long year of building, testing and rewriting.",
]

# (member, modules, what they built, where it is in this report)
CONTRIB_INTRO = (
    "SIMBA was built by three people over one academic year. The division below is the division of ownership: the "
    "owner of a module designed it, wrote the greater part of its code and its tests, and reviewed every change "
    "another member made to it. Anyone was free to work anywhere, and in the last weeks all three worked across the "
    "whole system, so the table states who is answerable for each part rather than who touched it last. The module "
    "boundaries are the ones in the component diagram (Figure 3.4) and the package diagram (Figure 3.3)."
)

CONTRIB = [
    ("**M. Raham Wasim**\n261925943", "Orchestrator and Estimator",
     "The task engine: the perceive, score, decide, act, verify loop; the three planners (written plans, taught "
     "routines, the language model planner) behind one acting path; the prompt and element-numbering interface to "
     "the model; verification, single retry and honest stopping; the final-screen and payment rules in one enforced "
     "function; the Pakistan Railways and bookshop task paths; traces and replay. The cognitive load estimator: the "
     "rating tool, the corpus of 63 pages and 23 raters, the page-feature set, the ridge regression, its "
     "cross-validation and its comparison against the hand-written rules it replaced.",
     "Sections 3.2, 3.4, 3.7; Chapter 4 (TC-9 to TC-26)"),
    ("**Nahail Irfan**\n261937062", "Perception",
     "Page reading over the Chrome DevTools Protocol: the single-session capture of the accessibility tree, the "
     "document and the layout snapshot, and their join into one numbered element list; the finder for controls the "
     "accessibility tree misses, read from computed cursor and sibling structure; overlay and pop-up detection from "
     "position, z-index and bounds, with no markup assumed; readers for tables and fact lists; the page-side "
     "features the estimator consumes; the element budget that keeps a prompt short without changing the model's "
     "choice.",
     "Sections 3.7 (perception), 3.5; Chapter 4 (TC-18 to TC-20)"),
    ("**Aly Mujtaba**\n261910678", "Interface, Electron host and everything else",
     "The overlay: the three detail levels and the folding between them, the question screens, the choice cards, the "
     "final screen, the help-me step, the result panel, the trust panel and \"See the real page\", My bookings, Your "
     "tasks and reading a step aloud. The Electron host: the two views, the covering rule, the fitting to the "
     "screen, the window lifecycle. The first-time setup, the encrypted profile and credential vault, the website "
     "catalogue, the Windows installer and the packaged application, and the design language the screens are built "
     "from.",
     "Sections 3.3, 3.6, 3.7 (design language); Chapter 4 (TC-1, TC-27 to TC-30)"),
]

REVISIONS = [
    ("M. Raham Wasim, Nahail Irfan, Aly Mujtaba", "19 November 2026",
     "First complete report: system as built, evaluation to date, planned tests", "1.0"),
    ("M. Raham Wasim, Nahail Irfan, Aly Mujtaba", "1 December 2026",
     "Second revision. Problem statement expanded with its evidence and a section on how SIMBA helps each user "
     "class; division of work added; six diagrams added (context and level-1 data flow, packages, communication, "
     "the language model planner and the taught-routine sequences, view layering) and every figure given a written "
     "reading; price comparison, website settling, the readers, the payment hand-over to a payment company, the "
     "interface redesign and the installed application added to the design and the evaluation; screens retaken; "
     "test results brought up to date; Turnitin similarity result recorded in the plagiarism appendix", "2.0"),
]
