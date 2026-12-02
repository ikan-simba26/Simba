"""The backend's half of what the interface says.

`frontend/src/copy.ts` holds every sentence the overlay writes itself. It
cannot hold these, because the contract has the backend author them: the
instruction on each step, its detail line, the labels on its buttons, the
suggestion on the stuck screen, the reason on the failed screen, and the
caption in the trust panel all arrive as strings in a message.

Until this file existed those strings were scattered across three plans, the
LLM planner, replay, the loop and the mock backend, with nothing checking any
of them — so the voice was set in two places and only one was enforceable.
Now everything that is not specific to one task is here, and everything that
*is* specific to one task (a plan's own instructions) is checked against the
same rules by `frontend/test_copy.py`:

  * a sentence ends with a full stop or a question mark, and a button label
    ends with nothing;
  * no word the reader would have to be taught — "step", "session",
    "verify", "retry", "overlay" — and never "the user", because the person
    reading it *is* the user;
  * straight apostrophes only, the same as `copy.ts`;
  * no web address in anything a person reads;
  * every step offers the same way to stop, in the same words;
  * where the backend and `copy.ts` voice the same situation, the same
    sentence.

Imports nothing but the schema, so a plan, the mock backend and a test can
all use it without pulling in a browser.
"""

import datetime
import re

from shared.schema import StepAction

# --- the two buttons on every step ------------------------------------------

#: Agrees to a move the planner described in its own words. Used by every
#: planner that does not write a label per step — the LLM, and replay.
GO_AHEAD = "Yes, do that"

#: A page the AI was taken to that has nothing for the goal (2026-11-19):
#: SIMBA goes back to the page before, as a checklist line.
GOING_BACK = "Going back to the page before"
#: A checklist line (2026-11-21): the page with the answer, opened by its address.
OPENING_PAGE = "Opening the page that has it"

#: The way out of any step. The same words on every step of every plan,
#: because the person should never have to read the second button to find out
#: whether it is still the one that stops.
STOP = "Stop this"

CONFIRM_ID = "confirm"
CANCEL_ID = "cancel"


def actions(label: str) -> list[StepAction]:
    """The primary action, named for this step, and the one way to stop."""
    return [
        StepAction(id=CONFIRM_ID, label=label, kind="primary"),
        StepAction(id=CANCEL_ID, label=STOP, kind="secondary"),
    ]


# --- a yes-or-no question about one move (2026-10-16) ------------------------
#
# Some moves are the person's to choose and are not the task: a site asking
# about cookies. They are asked as a question, "Shall I say yes?", with Yes
# and No. Yes does the move; No leaves it undone and the task goes on. Never
# "I'll say yes" with a button to agree to it.

YES = "Yes"
NO = "No"
#: The `step.response` action id for No: the move is not done, and the task
#: carries on. Not a way to stop.
DECLINE_ID = "decline"


def yes_or_no() -> list[StepAction]:
    """Yes, No, and the one way to stop."""
    return [
        StepAction(id=CONFIRM_ID, label=YES, kind="primary"),
        StepAction(id=DECLINE_ID, label=NO, kind="primary"),
        StepAction(id=CANCEL_ID, label=STOP, kind="secondary"),
    ]


#: The cookie question (2026-10-16). It used to say "I'll say yes." and offer
#: a button to agree to that: the decision made for the person, then shown.
ASK_COOKIES = "This site asks about cookies. Shall I say yes?"


# --- a question, and its answers ---------------------------------------------
#
# When something the task needs was not said, the person is asked — one thing
# at a time, as an ordinary `step.presented`. Where the answers are few they
# are buttons; otherwise there is one box to type in and one button to say
# that is it. Either way the same way to stop is underneath.

#: What every button that answers a question has at the front of its id. The
#: one id that stops is `CANCEL_ID`; anything else a question offers is an
#: answer, and the overlay carries on rather than showing its stop screen.
CHOICE_PREFIX = "choice:"

#: Said when a picture of the page could not be had in time (2026-10-16).
#: `copy.ts` has the same words, `TRUST.noPicture`, for when nothing came.
NO_PICTURE = "I couldn't get a picture just now."

#: Each finishes a typed answer, and says what it does with it (2026-10-15).
#: Until then all four were "That's it", which says nothing about what
#: happens next.
USE_STATION = "Use this station"
USE_DAY = "Use this day"
USE_NUMBER = "Use this number"
USE_COURSE = "Use this course"
#: All four: what tells a typed question's answer from a go-ahead.
TYPED_ANSWERS = (USE_STATION, USE_DAY, USE_NUMBER, USE_COURSE)

#: The most answers a question shows as buttons. More than this is a list to
#: read, which is the thing this interface exists to spare someone.
MAX_CHOICES = 4


def choices(labels: list[str]) -> list[StepAction]:
    """One button per answer, and the one way to stop."""
    return [
        *(StepAction(id=f"{CHOICE_PREFIX}{index}", label=label, kind="primary")
          for index, label in enumerate(labels)),
        StepAction(id=CANCEL_ID, label=STOP, kind="secondary"),
    ]


# --- the checklist: what SIMBA is doing by itself (2026-10-14) -------------
#
# Once the person has decided, the safe mechanical moves run without a press
# each, and each is one line of a checklist that ticks off. Labels: no full
# stop, said as what is happening.

DOING_FROM = "Filling in where you're starting from"
DOING_TO = "Filling in where you're going"
DOING_CALENDAR = "Opening the calendar"
DOING_SEARCH = "Searching"
DOING_LOOKUP = "Looking up your bill"
DOING_FULL_BILL = "Opening the full bill"
DOING_NOTICE = "Closing the portal's notice"


def doing_day(words: str) -> str:
    """`Choosing 15 October`."""
    return f"Choosing {words}"


#: When the person pressed Pause on the checklist. Nothing more is done until
#: they say so.
PAUSED = "I've paused. Carry on when you're ready."
#: The `step.response` action id the checklist's Pause sends.
PAUSE_ID = "pause"

# The stages of each task, by name, shown in place of a count (2026-10-14).
# Labels: no full stop, and never the word the rules forbid.
TRIP_STAGES = ["From", "To", "Day", "Search", "Trains"]
BILL_STAGES = ["Reference", "Look up", "Your bill"]
# Signing in first since 2026-10-16: which course is asked from the
# portal's own list, which is only there once signed in.
COURSE_STAGES = ["Sign in", "Course", "Register", "Done"]

ASK_FROM = "Where are you travelling from?"
ASK_TO = "Where are you travelling to?"
ASK_DAY = "What day are you travelling?"
DAY_TODAY = "Today"
DAY_TOMORROW = "Tomorrow"
DAY_PICK = "Pick another day"
ASK_WHICH_DAY = "Which day? You can type it like 3 October."
#: The question for a day after one could not be used.
ASK_TRAVEL_DAY = "Which day would you like to travel?"
#: The question when a few stations are offered for a name the list lacks.
ASK_CLOSEST = "Did you mean one of these?"

# What was wrong with an answer: one kind sentence, sent as the step's `note`
# beside the question asked again, never inside it (2026-10-14). The overlay
# clears it once a valid answer is chosen; until then the question still
# reads on its own.
NOT_CAUGHT = "I didn't catch that."
DAY_NOT_CAUGHT = "I didn't catch that day."

#: Answers to a question about a station, past the stations themselves: the
#: way back to the whole list when none of the few offered is the one.
NONE_OF_THESE = "None of these"

# --- reading the journey back, once, before anything is done (2026-10-06) --

READ_BACK_YES = "Yes, that's right"
READ_BACK_NO = "No, change something"
ASK_CHANGE = "What would you like to change?"
CHANGE_FROM = "Where from"
CHANGE_TO = "Where to"
CHANGE_DAY = "The day"
#: The search step, once the journey has been read back and agreed. Saying
#: the whole journey a second time is reading it back twice.
READY_TO_SEARCH = "Everything is filled in. Shall I search for your trains?"


def station_name(name: str) -> str:
    """A station as a person reads it. The site writes `LAHORE CANTT`; a name
    in capitals is harder to read, so it is shown as `Lahore Cantt`. A name
    already in mixed case is left as the site wrote it."""
    return name.title() if name.isupper() else name


_TRIP_GOAL = re.compile(r"Find trains from (.+?) to (.+?) on \d{4}-\d{2}-\d{2}\.?")
_BILL_GOAL = re.compile(r"Find the amount due for reference number (\d{4,})\.?")
_COURSE_GOAL = re.compile(r"Register for the course (\S+?)\.?")


def short_label(goal: str) -> str | None:
    """A remembered goal in a few words, for the home screen's one line
    (2026-10-16): "Trains Lahore Cantt to Rawalpindi", "Bill ending 7890",
    "Course CS-401". Built from the sentences the briefs write
    (`details.*Brief.sentence`), which are what is remembered; anything else
    has no label and is shown in its own words."""
    if (trip := _TRIP_GOAL.fullmatch(goal.strip())) is not None:
        return f"Trains {station_name(trip[1])} to {station_name(trip[2])}"
    if (bill := _BILL_GOAL.fullmatch(goal.strip())) is not None:
        return f"Bill ending {bill[1][-4:]}"
    if (course := _COURSE_GOAL.fullmatch(goal.strip())) is not None:
        return f"Course {course[1]}"
    return None


def when_words(day, today) -> str:
    """The day of a journey the way a person would check it: `tomorrow,
    7 October`, `today, 6 October`, or `Friday 16 October`."""
    delta = (day - today).days
    if delta == 0:
        return f"today, {day_words(day, today)}"
    if delta == 1:
        return f"tomorrow, {day_words(day, today)}"
    return f"{day.strftime('%A')} {day_words(day, today)}"


def route_heading(origin: str, destination: str, day, today) -> str:
    """Above the trains found: `Lahore Cantt to Karachi Cantt, Thursday 15
    October` — the journey the person agreed, not anything the page said."""
    return f"{origin} to {destination}, {day.strftime('%A')} {day_words(day, today)}"


def read_back(origin: str, destination: str, when: str) -> str:
    """The journey, once, before anything on the site is touched."""
    return f"{origin} to {destination}, {when}. Is that right?"


# --- an answer that cannot be used, said kindly, and asked again ------------
#
# Each one says what was understood and what to do instead, and never that
# the person was wrong. Every answer is checked before anything is done.


def day_gone(said: str) -> str:
    return f"{said} has already passed."


def day_too_far(last: str) -> str:
    return f"I can only look up trains up to {last}."


def no_such_day(said: str) -> str:
    return f"There is no {said} in the calendar."


def not_a_station(typed: str) -> str:
    """A name the site's list does not have."""
    return f"I couldn't find a station called {typed}."


def many_stations(typed: str) -> str:
    return f"Lots of stations have {typed} in their name."


def same_station(name: str) -> str:
    """Where to, when it is where from."""
    return f"{name} is where you're starting from."
ASK_REFERENCE = "What is the reference number on your bill?"
REFERENCE_DETAIL = "It is the 14-digit number at the top left of your bill."
REFERENCE_NOT_RIGHT = "That doesn't look like a 14-digit reference number."
ASK_COURSE = "Which course would you like to register for?"
COURSE_DETAIL = "A course code looks like CS-401."
COURSE_NOT_CAUGHT = "I didn't catch that course."
#: Above the portal's own list of courses, once signed in (2026-10-16).
COURSES_OFFERED = "These are the courses the portal offers. Type the first few letters."
#: `help.requested.reason` when the portal lists no course to register for.
NO_COURSES = "The portal didn't show any courses to register for."


def course_not_offered(course: str) -> str:
    """The note beside the course question, when the one named is not on the
    portal's list (2026-10-16): caught at the question, not at the button."""
    return f"The portal doesn't offer {course}."

#: The label beside the box a typed answer goes in.
FIELD_FROM = "From"
FIELD_TO = "To"
FIELD_DAY = "Day"
FIELD_REFERENCE = "Reference number"
FIELD_COURSE = "Course"
FIELD_STATION = "Station"

#: `help.requested.reason` when the same question has been asked three times.
NOT_UNDERSTOOD = "I asked a few times and still couldn't work out what you meant."


def day_words(day, today=None) -> str:
    """A date the way a person says it, always with the year: `3 October 2026`
    (B1, 2026-11-18: a read-back without the year let a wrong year pass for
    the right one). `today` is kept so every caller still reads the same."""
    return f"{day.day} {day.strftime('%B')} {day.year}"


def which_station(place: str) -> str:
    return f"Which {place} station do you mean?"


def narrow_station(place: str) -> str:
    return f"There are several {place} stations. Can you type more of the name?"


def confirm_search(origin: str, destination: str, day: str) -> str:
    """The one sentence before a search, so the person can see what is about
    to be looked up and stop it if it is not what they meant."""
    return f"Trains from {origin} to {destination} on {day}. Shall I search?"


def no_station(place: str) -> str:
    """When the site offered nothing for a place the person named.

    It says what happened and not what it means, because the two cases cannot
    be told apart from here. On 2026-09-30 this read "I couldn't find a
    station called Lahore." and was shown for Lahore, which has two stations
    on that site: the name had gone into the box but the list had not opened
    yet, and a list that has not arrived looks exactly like a place that has
    no stations (EVALUATION.md).
    """
    return f"The site didn't offer me any stations for {place}."


NO_TRAINS = "I searched, and no trains came back for that day."
WRONG_MONTH = "The calendar on the page isn't showing the month you asked for."
FORM_CHANGED = "The page no longer holds what I put in it, so I haven't searched."


# --- the sentence on the closing screen ------------------------------------
#
# One plain sentence above the result, saying what it means: "There are 3
# trains. The fastest takes 6 hours 3 minutes." (2026-10-03). Built only from
# values the page returned — every number in it is one the page printed, or a
# count of them — and when a value is not in a shape these can read safely, the
# sentence says less rather than guess: no sentence at all, or the page's own
# words where a rewording would have been.

_JOURNEY = re.compile(r"\s*(\d+)\s*h\s*(\d+)\s*min\s*")


def _minutes(journey: str) -> int | None:
    """`6 h 3 min` as 363, or None for anything else."""
    match = _JOURNEY.fullmatch(journey)
    return int(match[1]) * 60 + int(match[2]) if match else None


_CLOCK = re.compile(r"\s*(\d{1,2}):(\d{2})\s*")


def _clock(time: str) -> int | None:
    """`06:20` as minutes past midnight, or None for anything else."""
    match = _CLOCK.fullmatch(time)
    return int(match[1]) * 60 + int(match[2]) if match else None


#: How far a journey's end may be from leaving time plus journey time and
#: still be that journey's end: the site rounds neither, but says so nowhere.
_CLOCK_SLACK = 5


def days_later(leaves: str, arrives: str, journey: str = "") -> int:
    """How many days after it leaves a train arrives (2026-10-15).

    From the journey time when the page gives one that agrees with the two
    clock times: the live site's 14DN leaves 19:09, takes 24 h 16 min and
    arrives at 19:25 — a later clock time, and still the next day. Without a
    journey time that agrees, only what the clocks say: arriving at an
    earlier time than it left is the next day. Never a guess past that.
    """
    left, came = _clock(leaves), _clock(arrives)
    if left is None or came is None:
        return 0
    taken = _minutes(journey)
    if taken is not None:
        total = left + taken
        gap = abs(total % 1440 - came)
        if min(gap, 1440 - gap) <= _CLOCK_SLACK:
            return round((total - came) / 1440)
    return 1 if came < left else 0


def arrival(row: dict[str, str]) -> dict[str, str]:
    """A results row with its arrival said as the day it is: "00:50, next
    day", "19:25, 2 days later". A row that arrives the day it leaves, or
    has no arrival, is as it was."""
    arrives = row.get("Arrives", "")
    days = days_later(row.get("Leaves", ""), arrives, row.get("Journey", ""))
    if not arrives or days == 0:
        return row
    return {**row, "Arrives": f"{arrives}, {NEXT_DAY if days == 1 else f'{days} days later'}"}


#: After an arrival time on the day after the train leaves.
NEXT_DAY = "next day"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def duration(journey: str) -> str:
    """`6 h 3 min` as `6 hours 3 minutes`; anything else exactly as the page
    wrote it."""
    minutes = _minutes(journey)
    if minutes is None:
        return journey.strip()
    hours, rest = divmod(minutes, 60)
    parts = [_plural(hours, "hour")] if hours else []
    if rest or not hours:
        parts.append(_plural(rest, "minute"))
    return " ".join(parts)


def _readable(*values: str) -> bool:
    """Nothing in a sentence a person reads may be a web address (the same
    rule as every other string here)."""
    return all(v and "://" not in v and "www." not in v.lower() for v in values)


def _listed(names: list[str]) -> str:
    """"A and B", "A, B and C"."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def explain_trains(found: dict[str, list[str]], seen: dict[str, list[str]],
                   rows: list[dict[str, str]] | None = None) -> str | None:
    """How many trains came back, and which is fastest or how long it takes.

    From the results whole when there are rows (2026-10-05): a row is a train,
    and its journey is its own. `found` drops a repeated value, so two trains
    with one journey time there are two trains and one time; read from it the
    count is right only because train numbers do not repeat.

    With rows and two trains or more, the fastest is named, because a row says
    which train each time belongs to (2026-10-06): "The fastest is 1UP, at 6
    hours 3 minutes." A tie is said as a tie rather than one train picked:
    two or three are named, more are counted, and when every train ties the
    sentence says they all take the same. One train, or no rows, keeps the
    wording that names no train, since without rows nothing says whose the
    shortest time is.
    """
    if rows:
        listed = [row for row in rows if row.get("Train")]
        trains = [row["Train"] for row in listed]
        journeys = [row.get("Journey", "") for row in listed]
    else:
        trains = found.get("Train") or []
        journeys = found.get("Journey") or []
    if not trains:
        return None
    count = (f"There is {_plural(1, 'train')}." if len(trains) == 1
             else f"There are {len(trains)} trains.")
    minutes = [_minutes(j) for j in journeys]
    if not journeys or None in minutes or not _readable(*journeys):
        return count
    best = min(minutes)
    fastest = duration(journeys[minutes.index(best)])
    if rows and len(trains) > 1 and _readable(*trains):
        named: list[str] = []
        for train, taken in zip(trains, minutes):
            if taken == best and train not in named:
                named.append(train)
        if len(named) == 1:
            return f"{count} The fastest is {named[0]}, at {fastest}."
        if len(named) == len(set(trains)):
            return f"{count} They {'both' if len(named) == 2 else 'all'} take {fastest}."
        if len(named) <= 3:
            return (f"{count} {_listed(named)} are the fastest, "
                    f"{'both' if len(named) == 2 else 'all'} at {fastest}.")
        return f"{count} {len(named)} of them are the fastest, all at {fastest}."
    return f"{count} {'It takes' if len(trains) == 1 else 'The fastest takes'} {fastest}."


_AMOUNT = re.compile(r"\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?")
_PAGE_DATE = re.compile(r"(\d{2})-(\d{2})-(\d{4})")
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"]


def rupees(amount: str) -> str:
    """An amount the billing site prints bare, `14,382`, as `Rs 14,382`
    (2026-10-16). The site says all its amounts are in Pakistani Rupees; it
    puts no sign beside them. The figures are the page's own; anything that
    is not a plain amount is as the page wrote it."""
    text = amount.strip()
    return f"Rs {text}" if _AMOUNT.fullmatch(text) else amount


def page_date(text: str) -> str:
    """A date the billing site writes `15-09-2026`, day first, as `15
    September 2026` (2026-10-16). Anything else, or a day that is not in the
    calendar, as the page wrote it."""
    match = _PAGE_DATE.fullmatch(text.strip())
    if match is None:
        return text
    day, month, year = int(match[1]), int(match[2]), int(match[3])
    try:
        datetime.date(year, month, day)
    except ValueError:
        return text
    return f"{day} {_MONTHS[month - 1]} {year}"


def explain_bill(found: dict[str, list[str]], seen: dict[str, list[str]],
                 rows: list[dict[str, str]] | None = None) -> str | None:
    """The amount and the date it is due, in plain words from the page's own
    figures: "Your bill is Rs 14,382, due 15 September 2026." """
    amount, due = found.get("Your bill") or [], found.get("Due") or []
    if len(amount) != 1 or not _readable(*amount):
        return None
    if len(due) == 1 and _readable(*due):
        return f"Your bill is {rupees(amount[0])}, due {page_date(due[0])}."
    return f"Your bill is {rupees(amount[0])}."


#: The closing screen's last line, for a search: what was done and what was
#: not (2026-10-16). Nothing in this project books or pays, and the person
#: should not have to wonder.
ONLY_LOOKED_UP_TIMES = "I only looked up times. I did not book a ticket or pay for anything."
#: The same, for a bill.
ONLY_LOOKED_AT_BILL = "I only looked at your bill. I did not pay it."


#: The proof picture's caption (2026-10-16).
PROOF_CAPTION = "What I read is ringed."
#: When no picture of the page could be had at the end.
NO_PROOF_PICTURE = "I couldn't get a picture of the page to show you."
#: When what was read is not on the page that is open at the end.
NOT_ON_THIS_PAGE = ("What I read isn't on the page that's open now, so I have no "
                    "picture of it.")
#: `help.requested.reason` when the page, read again before closing, says
#: something other than what was about to be shown (2026-10-16).
ANSWER_CHANGED = ("The page changed after I read it, so I can't be sure the answer is "
                  "right. You can ask me to look again.")


def not_confirmed(action: str, who: str = "portal") -> str:
    """When a step that changes something was tried and the site did not
    confirm it (2026-10-16). Plain, and never "done": it may or may not have
    happened, and the person should look."""
    return (f"I tried to press \u201c{action}\u201d, but the {who} has not confirmed it, "
            f"so I can't tell you it worked. Please check the {who} before you rely on it.")


def site_did_not_take(action: str, said: list[str]) -> str:
    """When a press that orders or changes something was not taken by the
    website, which said why (2026-11-18, the real Readings order). Its own
    words, quoted; never "done", and nothing pressed again."""
    if not said:
        return not_confirmed(action, "website")
    quoted = " ".join(f"“{text}”" for text in said)
    return (f"I pressed “{action}”, but the website didn't take it. It says: "
            f"{quoted} I haven't pressed it again. Please check the website before you "
            f"rely on it.")


def portal_says(heading: str, label: str | None = None, value: str | None = None,
                who: str = "portal") -> str:
    """The site's own confirmation, quoted (2026-10-16): 'The portal says
    "Registration Confirmed", with confirmation number REG-10234-2026.'"""
    if label and value:
        return (f"The {who} says \u201c{heading}\u201d, with {label[0].lower()}{label[1:]} "
                f"{value}.")
    return f"The {who} says \u201c{heading}\u201d."


def site_also_says(sentence: str, who: str = "portal") -> str:
    """The site's own warning about what was confirmed, quoted whole
    (2026-10-16): 'The portal also says "Registration is not final until
    tuition and fees are paid or a payment plan is in place".' Its words,
    never a summary of them: the closing screen never says more than the
    site, nor less."""
    return f"The {who} also says “{sentence.rstrip('.')}”."


def explain_course(course: str):
    """For a registration: which course the confirmation named, as it named it."""
    def explain(found: dict[str, list[str]], seen: dict[str, list[str]],
                rows: list[dict[str, str]] | None = None) -> str | None:
        named = [v for v in seen.get("Course") or [] if course.casefold() in v.casefold()]
        if not named or not _readable(named[0]):
            return None
        return f"You are registered for {named[0]}."
    return explain


# --- saved sign-in details -------------------------------------------------
#
# A step that asks for a password offers to remember it; once remembered, the
# step says it will use it and offers to forget it (`vault.py`, 2026-10-03).
# The password itself is never in any of these, or in any message at all.

#: Agrees to the step and keeps the password typed into it.
REMEMBER_ID = "remember"
#: Deletes what was saved for this site, and asks again.
FORGET_ID = "forget"

#: The detail line on a step that will sign in with saved details.
USING_SAVED = "I'll use the sign-in details you saved for this site."
#: A move taken from a recipe, not asked of a model (`recipes.py`, 2026-11-18):
#: the step's line reads "Worked out with what I did last time."
FROM_RECIPE = "what I did last time"
FROM_RECIPE_WHY = "This worked last time for the same task."
#: Several accounts saved for one website (2026-11-18).
WHICH_ACCOUNT = "You have more than one account saved here. Which one should I use?"


def sign_in_as(username: str) -> str:
    return f"Use {username}" if username else "Use the saved account"
#: The detail line once they have been forgotten, on the same step asked again.
FORGOTTEN = "I've forgotten them. Type them in to sign in this time."
FORGET = "Forget my saved password"


def remember(label: str) -> str:
    """The button that does the step and keeps the password: the step's own
    words, then what else it does."""
    if label == GO_AHEAD:
        return "Yes, and save my password"
    return f"{label} and save my password"


# --- making an account (2026-11-14) -----------------------------------------
#
# Making an account is one of the hardest things on the web for the people
# SIMBA is for: long forms, password rules, a box to type the password again,
# terms to agree to, an email to open. Each of those has its own plain step.

#: A new password, made by SIMBA, typed in every box that asks, and kept.
MAKE_PASSWORD_ID = "make_password"
MAKE_PASSWORD = "Make a strong password for me"
#: The detail line on a step that asks for a new password.
NEW_PASSWORD_HELP = ("Type a new password, or I can make a strong one, type it in for you "
                     "and keep it safe. Then you never need to remember it.")
#: The history line once one was made: never the password itself.
MADE_PASSWORD = "Made a strong password and kept it safe"

#: A box to agree to the website's terms: the person's own choice, asked.
AGREE_ID = CONFIRM_ID
DISAGREE_ID = "disagree"
AGREE_TERMS = "This website asks you to agree to its rules (its terms)."
AGREE_TERMS_DETAIL = ("You can read them on the website first. I'll tick the box only if "
                      "you agree.")
I_AGREE = "I agree"
I_DONT_AGREE = "I don't agree"
#: `task.failed.reason` when the person did not agree.
DID_NOT_AGREE = "You didn't agree to the website's rules, so I stopped. Nothing was sent."

#: The website sent an email with a link to press.
CHECK_EMAIL = "The website has sent you an email."
CHECK_EMAIL_DETAIL = ("Open your email, find the message from this website, and press the "
                      "link in it. Then come back here and press “I've done it”.")
DONE_EMAIL = "I've done it"


# --- when a run ends without finishing --------------------------------------

#: `help.requested.suggestion`. `test_copy.py` requires this to be exactly
#: `STOPPED.suggestion` in `copy.ts`, which is the frontend's fallback for the
#: same screen — so the stuck screen reads the same whichever side supplied it.
#:
#: It says what happens, because that is all it can truthfully say. When this
#: is sent the run has ended and the socket is about to close: nothing
#: resumes, and the person cannot reach the page to help. It used to ask them
#: to "do this part" and promise to "carry on after".
HELP_SUGGESTION = "I won't do any more on this. You can ask me for something else."

#: `task.failed.reason` when the person pressed `STOP`. It used to read "The
#: user chose not to continue." — about the person, in the third person, to
#: them. Since 2026-09-17 the overlay does not show it: it knows the person
#: pressed stop, and shows its own sentence rather than a failure screen.
YOU_STOPPED = "You asked me to stop."

# --- the window, put away during a task (2026-10-06) -----------------------

#: Shown when the SIMBA window comes back after being minimised or hidden while
#: the run had something to do. Nothing was done while it was away: a
#: minimised window paints about once a second, and a click there waits for a
#: page that never settles (EVALUATION.md, 2026-10-05d). The run goes on only
#: when the person says so.
WINDOW_BACK = "I waited while the window was closed. Ready to carry on?"
CARRY_ON = "Carry on"

# --- the trust panel --------------------------------------------------------

#: The caption when there is no move to describe.
PREVIEW_CAPTION = "This is the page I'm working on."

# Keys, said the way a person would say them. "ArrowDown" is a thing the
# keyboard has; "move down the list" is the thing that is about to happen, and
# the trust panel is where someone decides whether to let it.
KEY_CAPTIONS = {
    "ArrowDown": "move down the list",
    "ArrowUp": "move up the list",
    "Enter": "choose what's highlighted",
    "Escape": "close this without choosing",
    "Tab": "move to the next field",
}


def caption(kind: str, where: str, key: str = "") -> str:
    """What is about to happen, for the trust panel. Never the value being typed."""
    if kind == "fill":
        return f"I'm about to type your {where} in here."
    if kind == "select":
        return f"I'm about to choose an option in {where}."
    if kind == "press":
        return f"I'm about to {KEY_CAPTIONS.get(key, f'press {key}')} on {where}."
    return f"I'm about to click {where}."


# --- what was found ---------------------------------------------------------

#: How many values a finding shows before it says how many are left.
#:
#: A results table can have twenty rows, and the closing screen shows a
#: finding in the largest type on it — the whole point being that the answer
#: is readable at a glance. Four values and a count keeps that true while
#: still saying, out loud, that there are more.
SHOWN_VALUES = 4


def found(values: list[str]) -> str:
    """Several values for one label, as one line a person can read.

    "2DN, 14DN" rather than "2DN" — a goal that asks which trains run is
    answered by all of them. Past `SHOWN_VALUES` it counts the rest instead of
    filling the screen.
    """
    if len(values) <= SHOWN_VALUES:
        return ", ".join(values)
    shown = ", ".join(values[:SHOWN_VALUES])
    return f"{shown} and {len(values) - SHOWN_VALUES} more"


def table_sentence(headers: list[str], grid: list[list[str]], which: int) -> str:
    """An answer laid out from a page's table, said in one sentence of its own
    cells (2026-11-27): "36 Pages, 10 Years: Urgent Fee Rs.22,500/-." Up to
    four rows are each said; more are said to be below."""
    def name(line: list[str]) -> str:
        return ", ".join(cell for cell in line[:which] if cell)

    def values(line: list[str]) -> str:
        return ", ".join(f"{header} {cell}" for header, cell
                         in zip(headers[which:], line[which:]) if cell)

    if len(grid) <= SHOWN_VALUES:
        return "; ".join(f"{name(line)}: {values(line)}" for line in grid) + "."
    return (f"The page lists {len(grid)}, each below with its "
            f"{', '.join(headers[which:]).lower()}.")


# --- a move a planner chose, as an instruction ------------------------------


def describe(kind: str, label: str) -> str:
    """The instruction for a single operation a planner chose.

    Used by the LLM planner and by replay, which both produce one operation at
    a time and have no plan author to write the sentence.

    Not yet in the assistant's voice — "Fill in From." reads as an order to the
    person, where every hand-written plan says "Let me…". Left as it is on
    purpose: this sentence is also what the LLM is shown as its own history
    ("Already done: 1. Fill in From."), so rewording it changes the prompt, and
    the one LLM run the project is waiting on should measure the prompt that
    was designed for it. Flagged in STATUS.md.
    """
    if kind in ("fill", "type"):
        return f"Fill in {label}."
    if kind == "select":
        return f"Choose an option in {label}."
    return f"Click {label}."


# --- any goal, on any website (2026-11-13) ----------------------------------
#
# The model's answer is never the answer until the page says it word for word
# and the person says it is what they wanted (`llm_loop.OpenGoalPlanner`).

#: The answer the model found, asked about before anything is closed. In
#: the question's own sentence, which every level shows.
IS_THIS_IT = "Is this what you wanted?"


def found_this(answer: str) -> str:
    """The question about an answer: 'The page says: 26 December. Is this
    what you wanted?'"""
    return f"The page says: {answer}. {IS_THIS_IT}"


#: The finding's name on the closing screen.
WHAT_I_FOUND = "What I found"
THATS_IT = "Yes, that's it"
KEEP_LOOKING = "No, keep looking"
#: `help.requested.reason` when the model could not choose a move twice over.
AI_COULD_NOT = "I couldn't work out how to do this on this website."
#: When a task used every step it may take and did not finish (2026-11-25).
OUT_OF_STEPS = ("I stopped before finishing: this took more steps than I allow for one "
                "task. Anything that orders, books or pays still waits for your yes.")
#: `help.requested.suggestion` with it: what the overlay's button does.
AI_THEN_TEACH = "A helper can show me once. Then I can do it on my own."
#: `help.requested.reason` when the AI planner is going round in circles
#: (2026-11-14): the same press again, or three moves that changed nothing.
#: It stops rather than wander, and the stuck screen offers a helper.
AI_NO_PROGRESS = "I couldn't do this on this website. Nothing was changed."
#: `task.failed.reason` when the website itself says it is down (2026-11-25,
#: gutenberg.org under maintenance): its reason, not "I couldn't".
SITE_DOWN = ("The website says it is down or under maintenance right now, so I stopped. "
             "Nothing was changed. Please try again later.")
#: `task.failed.reason` when a website would not open at all (2026-11-16).
COULD_NOT_OPEN = "I couldn't open that website. I didn't change anything."
#: A website that turns programs away (2026-11-27): said at the start.
TURNED_AWAY = ("This website turns programs like me away, so I can't do this for you. "
               "Nothing was done. You can still use it yourself.")
#: `help.requested.reason` when no AI service answered in time (2026-11-14).
AI_TOO_SLOW = "The AI service is taking too long to answer just now, so I've stopped."
#: A key the AI service refuses: over its spending limit, out of credit, or not
#: accepted (HTTP 401/402/403; 2026-11-25, live: "Key limit exceeded").
AI_REFUSED = ("The AI service refused my request, so I've stopped: its account has no credit "
              "left, or the key I use has reached its own spending limit (a key can have one "
              "even when the account has credit), or the key is not accepted. Whoever set up "
              "my AI helper can fix this in the service's key settings.")
#: A model the AI service does not offer (2026-11-26): the configured name
#: is wrong. Said plainly, never as "taking too long", and nothing else is used.
AI_MODEL_REFUSED = ("The AI service does not offer the model I am set up to use, so I've "
                    "stopped. Whoever set up my AI helper can choose another model in its "
                    "settings.")
_FORBIDDEN_WORDS = {"order": "order anything", "book": "book anything", "pay": "pay",
                    "register": "register", "submit": "send anything",
                    "add_to_cart": "add anything to a cart", "sign_in": "sign in",
                    "account_change": "change your account", "change": "change anything"}


def stopped_before(label: str, forbidden: str) -> str:
    """The run's end when the next press would do what the goal said not to
    (2026-11-26, `task_spec.forbids_press`)."""
    what = _FORBIDDEN_WORDS.get(forbidden, "change anything")
    if forbidden == "change":
        return (f"You asked me only to look, so I stopped before pressing \"{short_name(label)}\". "
                "Nothing was changed.")
    return (f"You asked me not to {what}, so I stopped before pressing \"{short_name(label)}\". "
            "Nothing was changed.")


def forbidden_setback(label: str, forbidden: str) -> str:
    """What the planner is told when it reached for a press the goal forbids."""
    what = _FORBIDDEN_WORDS.get(forbidden, "change anything")
    return (f'Do not press "{label}": the person asked you not to {what}; this task only '
            "reads. If the page already shows what the goal asks for, answer with it now. "
            "Otherwise look elsewhere on the website.")


#: Under an open goal's answer when the run changed nothing (2026-11-14).
AI_ONLY_LOOKED = "I only looked. I didn't order, pay or change anything."

# --- an open goal, read back once (2026-11-14) --------------------------------
#
# The AI planner works like the built-in tasks (DECISIONS.md, *The AI planner
# asks once*): what it is about to do is read back once and agreed once; then
# the safe moves run by themselves as lines of the checklist.

#: The read-back's two answers.
READ_BACK_GO = "Yes, go ahead"
READ_BACK_STOP = "No, stop"
#: Under the read-back, at the fuller levels: what still asks.
READ_BACK_DETAIL = ("I'll do the looking and the clicking. I'll ask you before anything is "
                    "ordered, paid, sent or changed.")
SHALL_I = "Shall I?"


def open_read_back(sentence: str) -> str:
    """`I'll search Readings for Atomic Habits and tell you the price. Shall I?`"""
    return f"{sentence.rstrip('.!? ')}. {SHALL_I}"


_ADDRESS = re.compile(r"\b(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*"
                      r"\.(?:com|pk|org|edu|gov|net|io|co|uk)(?:\.[a-z]{2,3})?(?:/\S*)?",
                      re.IGNORECASE)


def spec_read_back(outcome: str, site: str = "") -> str:
    """The model's reading of the goal as SIMBA's own sentence (2026-11-26):
    "Find the fee..." becomes "I'll find the fee...", and a web address in it
    becomes the website's name, since no address is put in front of the person."""
    words = " ".join((outcome or "").split()).rstrip(".!? ")
    words = _ADDRESS.sub(site or "the website", words)
    if not words:
        return ""
    return f"I'll {words[0].lower()}{words[1:]}"


def plain_read_back(goal: str, site: str) -> str:
    """The read-back when no model wrote one: the person's own words, quoted."""
    return f"On {site}, I'll do this: “{goal.strip().rstrip('.!?')}”. {SHALL_I}"


def read_back_actions() -> list[StepAction]:
    return [
        StepAction(id=CONFIRM_ID, label=READ_BACK_GO, kind="primary"),
        StepAction(id=CANCEL_ID, label=READ_BACK_STOP, kind="secondary"),
    ]


# --- a move the AI planner chose, in plain words (2026-11-14) -----------------
#
# What is about to happen, said as a person would say it: "Search for Atomic
# Habits.", "Open Atomic Habits.", "Press Add to Cart." Never "Click element
# 13", never the site's own run of labels ("Fill in Keyword | Title | Author |
# ISBN | Publisher."), and never a value the person typed. Each comes with its
# checklist line, said as what is happening: "Searching for Atomic Habits".

#: The most of a site's label said in a step.
PLAIN_LABEL_CHARS = 60
#: What a button that closes a pop-up is called.
CLOSE_WORDS = re.compile(
    r"^\W*(close|dismiss|no,? thanks?|not now|maybe later|skip|got it|x|×|✕|cancel)\W*$",
    re.IGNORECASE)
_FIELD_LEAD = re.compile(r"^(please\s+)?(enter|type|your|input|provide)\s+(your\s+)?", re.IGNORECASE)


def short_name(label: str, limit: int = PLAIN_LABEL_CHARS) -> str:
    """A site's label on one line, cut at a word when it is long."""
    label = " ".join((label or "").split()).strip(" :*|-")
    if len(label) <= limit:
        return label
    return label[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-|") + "…"


def field_name(label: str) -> str:
    """A box's label as the thing it asks for: "Enter Email *" is "email"."""
    name = _FIELD_LEAD.sub("", short_name(label, 40)).strip(" :*")
    if not name:
        return "answer"
    return name if name.isupper() else name[0].lower() + name[1:]


def plain_move(kind: str, role: str, label: str, value: str | None = None, *,
               search: bool = False, overlay: bool = False,
               password: bool = False) -> tuple[str, str]:
    """A move in plain words: the step's sentence, and its checklist line.

    `value` is only ever something the planner took from the goal; a box the
    person fills themself has none, and is asked for by what it wants."""
    name = short_name(label)
    if kind in ("fill", "type"):
        if password:
            return "Type your password.", "Typing your password"
        if value and search:
            return f"Search for {value}.", f"Searching for {value}"
        if value:
            box = f"the {field_name(label)} box" if name else "the box"
            return f"Type {value} in {box}.", f"Typing {value} in {box}"
        return f"Type your {field_name(label)}.", f"Typing your {field_name(label)}"
    if kind == "select":
        if value:
            return f"Choose {value}.", f"Choosing {value}"
        return f"Choose your {field_name(label)}.", f"Choosing your {field_name(label)}"
    if overlay and CLOSE_WORDS.match(label or ""):
        return "Close the pop-up.", "Closing a pop-up"
    if not name:
        return "Press a button that has no words on it.", "Pressing a button"
    if role in ("option", "radio", "menuitemradio"):
        return f"Choose {name}.", f"Choosing {name}"
    if role in ("checkbox", "switch", "menuitemcheckbox"):
        return f"Tick {name}.", f"Ticking {name}"
    if role in ("link", "tab", "menuitem"):
        return f"Open {name}.", f"Opening {name}"
    return f"Press {name}.", f"Pressing {name}"


#: `help.requested.reason` when the page is a bot check, a CAPTCHA, a
#: one-time code or a refusal (2026-11-13). SIMBA never gets past one.
#: A page that would not let itself be read, twice (2026-11-27).
PAGE_NOT_ANSWERING = ("The website stopped answering, so I've stopped here. "
                      "Nothing was changed.")
BLOCKED = ("The website wants to check that a person is using it. That part is "
           "yours to do, so I've stopped here.")
# --- handing the page to the person (2026-11-13) ------------------------------
#
# Paying, a one-time code, a CAPTCHA: the person's to do, on the real page.
# SIMBA never types, reads, logs or keeps what they enter there.

#: On the handover bar, to pay.
HANDOVER_PAYMENT = ("Your turn: pay on the page below. Type your card details or code there "
                    "yourself. I don't see or keep them. Press I've finished when it's done.")
#: On the handover bar, for a check that a person is there.
HANDOVER_CHECK = ("The website wants to check that a person is using it. Please do that on "
                  "the page below, then press I've finished.")
# --- "Which one?", one item, the cart (2026-11-17) ---------------------------------

WHICH_ONE = "Which one?"
WHICH_ONE_SITE = "These are the choices the website gives. Pick one and I'll choose it for you."
WHICH_ONE_DETAIL = "These are the ones on the page. Choose one and I'll open it."
FACT_CHOSEN = "You chose"
FACT_PAYING = "Paying"
#: On a final screen: what is being ordered, as its own page named it (2026-11-22).
FACT_ITEM = "Item"
#: On a final screen: which of the person's choices the site's page itself
#: states, and which it does not (2026-11-22). Said, never decided on: the
#: person still chooses.
CHECKED_ON_PAGE = "Checked on the website's page"
NOT_ON_PAGE = "Not shown on the website's page - check before you go on"


def unshown_choice(key: str, chosen: str) -> str:
    """One requirement a page before payment does not show (2026-11-25, R23):
    what the person chose, said as theirs, not as the page's."""
    name = {"class": "Class", "date": "Day", "train": "Train", "edition": "Edition",
            "format": "Format", "most": "Price limit", "quantity": "How many"}.get(key, key)
    return f"{name}: {chosen} (you chose this earlier; this page does not show it)"
#: The price an option of the site's states, apart from its name (2026-11-22).
FACT_PRICE = "Price"
FACT_IN_CART = "Items in cart"
CART_GO_ON = "Carry on with all of them"


def cart_has(things: int) -> str:
    return f"Your cart already has {things} items, not only the one you asked for."


CONFIRMING_PASSWORD = "Typing the same password again"
TYPE_AND_PICK = "Start typing, then choose the one you mean from the list."


def which_named(name: str) -> str:
    """"Which city?" - the question for a list's choice, in the site's own word."""
    return f"Which {name.lower()}?" if name and name != "one" else WHICH_ONE


DATE_WORD = "Date"
TYPE_DATE = "Please type the date the way the box shows it."
REMEMBER_DETAIL = "Remember this for next time"


def ask_detail(said: str) -> str:
    return f"Please type {said}."


def which_detail(said: str) -> str:
    """Several of the person's own kept, or an address (2026-11-18)."""
    return f"Which of {said}es should I use?" if said.endswith("address") \
        else f"Which of {said}s should I use?"


WHICH_DETAIL_DETAIL = "You can also type a new one, for this order only."

_NEW_DETAIL = {"address": "A new address", "phone": "A new phone number",
               "email": "A new email", "name": "A different name", "city": "A different city"}


def new_detail(kind: str) -> str:
    return _NEW_DETAIL.get(kind, "A new one")


def stop_choice() -> StepAction:
    """The way to stop beside a question's choices: the voice's, here only."""
    return StepAction(id=CANCEL_ID, label=STOP, kind="secondary")


def card_other_ways() -> list[StepAction]:
    """Beside "use this card" (2026-11-18, moved here from `loop.py` so the
    voice is set in one place): type it myself, or don't pay now."""
    return [StepAction(id=MYSELF_ID, label=TYPE_MYSELF, kind="secondary"),
            StepAction(id=DECLINE_ID, label=DONT_PAY_NOW, kind="secondary")]


def typing_detail(said: str) -> str:
    return f"Type {said}"


def typing_detail_doing(said: str) -> str:
    return f"Typing {said}"


# --- the help-me step (2026-11-17) -----------------------------------------------
#
# Only the small part of the real page the person must use is shown, zoomed;
# they click or type straight into it. One plain sentence says what to do.

HELP_CAPTCHA = "Please tick the box."
HELP_CODE = "Type the code the website sent to your phone."
HELP_CARD = "Enter your card details here."
HELP_OTHER = "The website needs you for this part. Please do it on the page below."
#: The sign-in, handed to the person on the real page (2026-11-22). The
#: password is theirs to type; SIMBA never reads it.
HELP_SIGN_IN = ("Please sign in to the website here. I can't see your password. "
                "When you are signed in, I'll carry on.")
#: The website signed the person out before an agreed press (2026-11-28, R25).
HELP_SIGN_IN_AGAIN = ("The website signed you out, so nothing was booked or paid. Please sign "
                      "in again here. Then I'll go back to your booking with the same choices "
                      "and show you the final check again.")
#: Readings, before an order (2026-12-02, Raham): signed in, the checkout has
#: the person's email and address, which its ways to pay need (BUGS.md R31).
READINGS_SIGN_IN = ("First, please sign in to Readings here, with your email and password. "
                    "I can't see your password. When you are signed in, I'll find your book.")
HELP_NEVER_SEEN = "I can't see what you type here, and neither can the AI."
HELP_DONE = "I've done it"
HELP_STOP = "Stop"
HELP_STILL_THERE = "Still there?"
HELP_TRY_AGAIN = "Try again"
HELP_SENTENCES = {"captcha": HELP_CAPTCHA, "code": HELP_CODE, "card": HELP_CARD,
                  "signin": HELP_SIGN_IN, "other": HELP_OTHER}


def help_sentence(kind: str) -> str:
    return HELP_SENTENCES.get(kind, HELP_OTHER)


#: The closing screen's heading when the page says the payment went through.
PAID = "The website says it went through."
#: Under it, always: what SIMBA did not do while the page was theirs.
PAID_CAVEAT = "You paid on the website yourself. I didn't see or keep your card details or code."
#: `help.requested.reason` when, after paying, the page says nothing either way.
PAYMENT_NOT_SEEN = ("I can't tell from the page whether the payment went through. "
                    "Please check your bank or the website before you try again.")
#: `task.failed.reason` when the person stopped while the page was theirs.
HANDED_BACK_STOPPED = "I've stopped, as you asked. I didn't change anything."
#: The same, when nobody came back to the page for its whole wait (2026-11-22):
#: a timeout is not the person asking to stop.
HANDED_BACK_TIMED_OUT = ("I stopped because nothing happened on the page for 20 minutes. "
                         "I didn't change anything. You can start again when you're ready.")


def handed_back(how: str) -> str:
    """Why a run ended after the page was the person's: they stopped, or it
    timed out."""
    return HANDED_BACK_TIMED_OUT if how == "timeout" else HANDED_BACK_STOPPED
#: A final screen's detail read from the page's own words: its amounts.
ON_THE_PAGE = "On the page"


def site_says(text: str) -> str:
    """The page's own words, quoted: 'The website says: “Payment successful”.'"""
    return f"The website says: “{text}”."


#: `goal.answered`'s `not_allowed`, said by the overlay; here for the log.
NOT_ALLOWED = "This website asks programs like me not to use that page."


def is_this_it() -> list[StepAction]:
    """Yes, No, and the one way to stop."""
    return [
        StepAction(id=CONFIRM_ID, label=THATS_IT, kind="primary"),
        StepAction(id=DECLINE_ID, label=KEEP_LOOKING, kind="primary"),
        StepAction(id=CANCEL_ID, label=STOP, kind="secondary"),
    ]


# --- the final step (2026-10-16) ---------------------------------------------
#
# A move that books, pays, registers or changes a record happens only on a
# replica, and only after a final screen: what will happen in plain words,
# what, how much and when as the page states them, and two answers, neither
# the default (CLAUDE.md, the final-step rule).

#: Under every final screen's sentence: nothing moves on by itself.
FINAL_WAITS = "Nothing happens until you choose."
#: `task.failed.reason` when the person chose "don't" on a final screen.
NOTHING_CHANGED = "I didn't do it. Nothing was changed."
#: The two answers of a final screen that names no others.
DO_IT = "Do it"
DONT_DO_IT = "Don't do it"
#: The one detail a final screen can show when the page states none: the
#: button it would press.
WHAT_I_PRESS = "What I'll press"


def final_actions(do: str = DO_IT, dont: str = DONT_DO_IT) -> list[StepAction]:
    """The final screen's two answers and nothing else: no default between
    them, and no third way to stop, because "don't" is it."""
    return [
        StepAction(id=CONFIRM_ID, label=do, kind="primary"),
        StepAction(id=DECLINE_ID, label=dont, kind="primary"),
    ]


def final_routine(label: str) -> str:
    """A routine's final screen, with what the page states read below it."""
    return f"I'll press “{label}” on the site, with these details. This makes a change there."


def final_press(label: str) -> str:
    """A final screen with nothing read from the page: what will be pressed."""
    return f"I'll press “{label}” on the site. This makes a change there."


def another_website(host: str) -> str:
    """When a press has taken the run to another website (2026-11-24)."""
    return f"This has taken us to another website, {host}. Shall I carry on there?"


ANOTHER_WEBSITE_DETAIL = ("It isn't the website you started on. If you didn't expect it, "
                          "stop here: nothing has been done on it.")


#: A final screen shown again because the page changed after "Do it"
#: (2026-11-24): its first line, above the updated details.
CHANGED_SINCE = "Changed since you said yes"


def kept_changing(changes: list[str]) -> str:
    """When the page kept changing between a final screen and "Do it"."""
    return ("The website kept changing after you said yes, so I didn't press anything. "
            + " ".join(changes[:3]) + " Please check the website.")


def not_what_you_asked(problems: list[str]) -> str:
    """When the page before a final screen shows something other than what
    the person asked for (2026-11-24, `contract.conflicts`). Nothing pressed."""
    return ("The website shows something different from what you asked for, so I "
            "stopped before pressing anything. " + " ".join(problems[:3]))


def final_press_unknown(label: str) -> str:
    """A final screen for a press whose words do not say what it does, on a
    form or a checkout page (2026-11-24, `safety.unknown_effect`)."""
    name = label or "the button with no name"
    return (f"I'll press “{name}” on the site. I can't tell from the page whether this "
            "only goes on or makes a change, so I'm asking you first.")


#: `help.requested.reason` when a move that would book, pay or change
#: something comes up on a site that is not one of ours. Never done.
NOT_ON_A_REAL_SITE = ("That would book, pay or change something on the real site, and I "
                      "don't do that. Nothing was changed.")
#: When the page does not state what its final screen has to show.
NO_FINAL_SCREEN = ("I couldn't read from the page exactly what would happen, so I haven't "
                   "done it. Nothing was changed.")


# --- booking the train the person picked, on our replica (2026-10-16) --------

#: The stage the booking is in, after the trains are found.
BOOK_STAGE = "Book"
#: The quiet second button on a search's closing screen, on a replica only,
#: and the `step.response` id it sends (2026-10-16). It was a question after
#: every search, "Would you like to book one of these trains?".
BOOK_ONE = "Book one of these"
BOOK_ID = "book"
#: The booking's first question, from the trains found.
ASK_WHICH_TRAIN = "Which train would you like to book?"
#: Finishes choosing a train from a list, when there are too many for buttons.
USE_TRAIN = "Book this train"
FIELD_TRAIN = "Train"


def train_choice(train: str, leaves: str = "") -> str:
    """A train as an answer: "13UP, leaves 07:25"."""
    return f"{train}, leaves {leaves}" if leaves else train


DOING_BOOKING_FORM = "Opening the booking form"
ASK_PASSENGER = "What name should the ticket be in?"
PASSENGER_DETAIL = "Type it as it is on your ID card."
FIELD_NAME = "Name"
USE_NAME = "Use this name"
NAME_NOT_CAUGHT = "I didn't catch that name."
ASK_CLASS = "Which class would you like?"
CLASS_DETAIL = "These are the classes the booking form offers."
#: `help.requested.reason` when the form offers no class to choose.
NO_CLASSES = "The booking form didn't offer any class to choose."
BOOK_IT = "Book it"
DONT_BOOK = "Don't book it"


def doing_booking(klass: str) -> str:
    """The checklist line that fills in the form: `Filling in the name and AC Standard`."""
    return f"Filling in the name and {klass}"


def final_book(train: str) -> str:
    """The booking's final screen."""
    return f"I'll book one seat on {train} for you, with these details."


def booked_scope(train: str) -> str:
    """The closing line once the site has confirmed the booking."""
    return f"I booked one seat on {train} for you."


#: The closing screen's heading once the site has confirmed the booking, in
#: place of "That's done." (2026-10-17).
BOOKED_PRACTICE = "Booked on the practice site."
#: Under it, after the booking number: what the practice copy did not do.
NO_REAL_TICKET = "This was a practice copy, so no real ticket was booked and no money was taken."
#: The buttons on the booking's safe moves, for a person who asked to be
#: asked before each thing.
OPEN_IT = "Open the form"
FILL_IN = "Fill it in"
TYPED_ANSWERS = (*TYPED_ANSWERS, USE_NAME, USE_TRAIN)


# --- paying the bill the person looked up, on our replica (2026-10-16) ------

#: The stage the payment is in, after the bill is found.
PAY_STAGE = "Pay"
#: The quiet second button on a bill's closing screen, on a replica only.
PAY_THIS_BILL = "Pay this bill"
#: The final screen when the bill is paid by card through the test gateway
#: (2026-11-13): SIMBA opens the card page; the person pays there.
FINAL_PAY_CARD = ("I'll open the card payment page for this bill. You'll type your card "
                  "details there yourself.")
#: The same final screen when SIMBA types the card itself (2026-11-16): the
#: next screen asks which card, and has its own final screen with the amount.
FINAL_PAY_CARD_SIMBA = ("I'll open the card payment page for this bill. Next I'll ask which "
                        "card to use, and you'll say yes before I pay.")
PAY_BY_CARD = "Go to card payment"
PAY_ID = "pay"
DOING_PAYMENT_PAGE = "Opening the payment page"
OPEN_PAYMENT = "Open the page"
#: The payment's final screen. It is a practice payment, and says so.
FINAL_PAY = "I'll pay this bill for you. It is a practice payment, and no card is used."
PAY_IT = "Pay it"
DONT_PAY = "Don't pay"
#: The closing line once the site has confirmed the payment.
PAID_SCOPE = "I paid your bill on the practice site. No card was used."
#: The closing screen's heading once the site has confirmed the payment, in
#: place of "That's done." (2026-10-17).
PAID_PRACTICE = "Paid on the practice site."
#: Under it, after the receipt number: what the practice copy did not do.
NO_REAL_MONEY = "This was a practice copy, so no money was taken."


# --- registering, behind the same final screen (2026-10-16) -----------------

REGISTER_IT = "Register"
DONT_REGISTER = "Don't register"


def final_register(course: str) -> str:
    """The registration's final screen."""
    return f"I'll register you for {course}, with these details."


# --- the real site: read, never booked or paid (2026-10-16) -----------------

#: The closing line of a search on the live site.
#: 2026-11-16: it said "I don't book tickets or pay on the real site", which has
#: not been the rule since 2026-11-13 (a live site's change goes behind the final
#: screen, and a payment is handed to the person). It now says only what this
#: run did, as the practice sites' closing line does.
NOT_ON_REAL_SITE_TIMES = ONLY_LOOKED_UP_TIMES
#: The same, for a bill on a site that is not ours.
NOT_ON_REAL_SITE_BILL = ONLY_LOOKED_AT_BILL
#: A page that offers more than one way to pay (2026-11-16, Raham: "it should adapt
#: to the website"): which is the person's to choose, from the page's own words.
#: Cash on delivery is then an order SIMBA places after the final screen; a card,
#: bank or wallet page is handed to the person.
PAY_HOW = "How do you want to pay?"
PAY_HOW_DETAIL = "This website offers more than one way. It is your choice."
PAY_ID_PREFIX = "pay:"


#: `help.requested.reason` when a step would type card or bank details.
#: Never, on any site.
NO_PAYMENT_DETAILS = ("This page asks for card or bank details. I never type those, so I've "
                      "stopped. Nothing was paid.")


# --- a change the site qualifies (2026-10-16) --------------------------------


def registered_practice(course: str | None) -> str:
    """The closing screen's heading once the portal has confirmed a
    registration on our copy (2026-10-17), as a booking's and a payment's
    are: "Registered for CS-401 on the practice site." """
    return (f"Registered for {course} on the practice site." if course
            else "Registered on the practice site.")


#: Under it, after the confirmation number: what the practice copy did not do.
#: The portal's own caveat follows it, in plain words, when the page says it.
NO_REAL_REGISTRATION = "This was a practice copy, so no real registration was made."


def registered(course: str) -> str:
    """Above a registration the portal confirmed, in place of "That's done."
    when the portal says it is not final."""
    return f"You're registered for {course}."


def practice_copy(label: str | None, reference: str | None, said: str) -> str:
    """Under a change made on a practice copy (2026-10-17): the reference the
    site gave, by its own label, then what the copy did not do — "Booking
    number PR-482193. This was a practice copy, so no real ticket was booked
    and no money was taken." Without a reference, the second sentence alone."""
    if label and reference:
        return f"{label[0].upper()}{label[1:]} {reference}. {said}"
    return said


def site_qualifies(sentence: str, confirms) -> str:
    """What the site says against what it confirmed: in the task's plain words
    when it has them — "The portal says it isn't final until tuition and fees are
    paid, or a payment plan is in place."
    — else its own sentence, quoted. Only ever called when the page says it."""
    plain = getattr(confirms, "caveat_plain", None)
    if plain:
        return f"The {confirms.who} says {plain}."
    return site_also_says(sentence, confirms.who)


# --- the person's own tiles (2026-10-18) -------------------------------------------

#: The answer to "Shall I keep this on your home screen?", as the overlay sends it.
KEEP_ID = "keep"
#: What a kept bill is called until the person renames it.
KEEP_BILL = "My bill"


def keep_trains(destination: str) -> str:
    """What a kept journey is called until renamed: "Trains to Karachi" — the
    place, not the station, since a short name is what fits on a tile."""
    place = (destination or "").split()[0] if destination else ""
    # As people write it: the site names its stations in capitals.
    return f"Trains to {place.capitalize()}" if place else "My trains"



# --- "Show me once" (2026-11-04) ----------------------------------------------------
#
# A helper does a task once while SIMBA watches (`teach.py`); the person then
# runs it from a tile (`routines.py`). The helper reads these while teaching,
# and the person reads the rest while it runs.

#: The task's name while a helper is watched, and on the read-back.
TEACH_GOAL = "Show me once"
#: Why watching stopped, on a live site: the press was held and never made.
TEACH_STOPPED_CHANGE = ("I've stopped watching. That would book, pay or change something on a "
                        "real website, and there I only read. I didn't press it, and nothing "
                        "was kept.")
TEACH_STOPPED_CARD = ("I've stopped watching. That box is for card or bank details, and I never "
                      "keep or type those. Nothing was kept.")
TEACH_SUGGESTION = "You can show me something else from Change my settings."
TEACH_NOT_AN_ADDRESS = "That isn't a website address I can open, so I haven't started watching."
TEACH_CANNOT_KEEP = "I can't keep anything safely on this computer, so I can't learn a task here."
TEACH_NO_ROOM = ("There are already three tiles on the home screen. Take one off, and then "
                 "show me.")
TEACH_ANSWER_FIRST = "First, tell me whether what you typed is the same every time."
TEACH_NOTHING_YET = "You haven't shown me anything yet. Do the task on the page first."
#: Undo could not take the website back to the page the last thing was done
#: on (2026-11-10): nothing is let through until Start again.
TEACH_NOT_BACK = ("I couldn't take the website back to where it was. Press Start again to "
                  "show me from the first page, or stop.")
TEACH_START_AGAIN_FIRST = "First, press Start again. The website isn't where it was."
TEACH_NOT_RESTARTED = ("I couldn't open the first page again. Stop watching, and show me "
                       "from Change my settings.")
POINT_AGAIN = "I couldn't tell what that is. Click right on the words or the number you want."
TEACH_READ_BACK = "Here's what I learned. Is it right?"
TEACH_NAME_IT = "Give it a name for the home screen. Then it runs with one press."
FIELD_ROUTINE_NAME = "Name on the home screen"
FIELD_ANSWER_NAME = "What the answer is"
KEEP_ROUTINE = "Keep it"
NAME_IT_FIRST = "Give it a name first."
TEACH_KEPT_SCOPE = "Press it on the home screen, and I'll do it the way you showed me."


def taught_kept(label: str) -> str:
    return f"It's on the home screen now, as {label}."


def _where(step) -> str:
    """What a move is done to, by its name on the page, or by what it is."""
    return step.label or f"the {step.role} with no name"


def _ended(text: str) -> str:
    """A sentence ending in a name that may end in its own full stop, as
    "Reference No." does: one full stop, not two."""
    return text if text.endswith((".", "!", "?")) else f"{text}."


#: The words a column's header may end in that say it names something, not
#: what it names: "Train No." names a train.
_NAMING = {"no", "no.", "nos", "nos.", "number", "num", "#", "id", "code", "name", "ref",
           "ref."}


def row_noun(header: str) -> str:
    """What a row is, from the header of the column that names it: "Train
    No." is a train. "one" when the header says nothing else."""
    words = (header or "").split()
    while words and words[-1].casefold() in _NAMING:
        words.pop()
    return " ".join(words).casefold() or "one"


def which_row(header: str) -> str:
    """The person's choice of row, as the built-in booking asks for a train."""
    return f"Which {row_noun(header)}?"


ROWS_DETAIL = "These are the ones the page shows now."
USE_ROW = "Use this one"


def no_rows(header: str) -> str:
    """A routine's stop when the page has no rows to choose from."""
    noun = row_noun(header)
    return (f"The page didn't show any {noun} to choose from, so I stopped there."
            if noun != "one" else "The page didn't show anything to choose from, so I stopped "
            "there.")


def pressed_in_row(step) -> str:
    """A row's press without the row's name: "Book train"."""
    return " ".join(step.label.replace("{}", " ").split()) or f"the {step.role}"


def routine_line(step, consent: bool = False) -> str:
    """One move of a routine, in plain words, for the helper's read-back. A
    value the helper typed is said; a password never is, since none is kept."""
    where = _where(step)
    if getattr(step, "row", None):
        line = (f"Ask which {row_noun(step.row)} they want, from the page's own list, and "
                f"press {pressed_in_row(step)} for it.")
        if step.changes:
            line += " I only do this on a practice site, after asking on a final screen."
        return line
    if step.day:
        if step.ask:
            return "Ask which day, and choose it on the calendar."
        return f"Choose {step.label} on the calendar."
    if step.pick:
        return "Choose the one they said from the list."
    if step.kind == "fill":
        if step.secret:
            return f"Type the password in {where}. I use the saved one, or ask for it."
        if step.ask:
            return f"Ask what to type in {where}, and type it."
        return _ended(f"Type {step.value} in {where}")
    if step.kind == "select":
        if step.ask:
            return f"Ask what to choose in {where}, and choose it."
        return _ended(f"Choose {step.value} in {where}")
    if step.kind == "press":
        return _ended(f"Press {step.value or 'Enter'} in {where}")
    if step.changes:
        return (f"Press {where}. I only do this on a practice site, after asking on a final "
                f"screen.")
    if consent:
        return f"Ask about cookies, and press {where} if the answer is yes."
    if step.role == "link":
        return _ended(f"Open {where}")
    return _ended(f"Press {where}")


def kept_line(step) -> str:
    """One thing kept while a helper shows a task, in a few words, for the
    bar's list (2026-11-10): what was done and where, never what was typed.
    A password is a password and nothing more."""
    where = _where(step)
    if step.kind == "fill":
        return "Typed a password." if step.secret else _ended(f"Typed in {where}")
    if step.kind == "select":
        return _ended(f"Chose from {where}")
    if step.kind == "press":
        return _ended(f"Pressed {step.value or 'Enter'} in {where}")
    if step.day:
        return _ended(f"Chose {step.label} on the calendar")
    if getattr(step, "row", None):
        return _ended(f"Pressed {pressed_in_row(step)}")
    if step.role in ("textbox", "combobox", "searchbox"):
        return _ended(f"Clicked in {where}")
    if step.role == "link":
        return _ended(f"Opened {where}")
    return _ended(f"Pressed {where}")


def taught_line(step, same: bool | None, typed: str | None = None,
                consent: bool = False) -> str:
    """A move as it stands while it is shown: a typed value is said as typed
    until the helper says whether it changes."""
    from dataclasses import replace

    if step.kind in ("fill", "select") and not step.secret:
        step = replace(step, ask=same is False, value=None if same is False else typed)
    if step.day:
        step = replace(step, ask=same is False)
    return routine_line(step, consent)


def answer_line(reads: str, example: str | None) -> str:
    """The read-back's last line: what is read, and what it says now."""
    if example:
        return f"Read the answer from {reads} on the page. It says {example.rstrip('.')} now."
    return f"Read the answer from {reads} on the page."


def routine_lines(routine, example: str | None = None) -> list[str]:
    from backend.orchestrator.routines import asks_consent

    return [*(routine_line(step, asks_consent(step)) for step in routine.steps),
            answer_line(routine.answer.reads, example)]


def routine_do(step) -> str:
    """A routine's move, said before it is done, when the person asked to be
    asked before each thing."""
    where = _where(step)
    if step.day:
        return "I'll choose the day on the calendar."
    if step.pick:
        return "I'll choose it from the list."
    if step.kind == "fill":
        return _ended(f"I'll type in {where}")
    if step.kind == "select":
        return _ended(f"I'll choose in {where}")
    if step.kind == "press":
        return _ended(f"I'll press {step.value or 'Enter'} in {where}")
    if step.role == "link":
        return _ended(f"I'll open {where}")
    return _ended(f"I'll press {where}")


#: A routine's question about a value the helper said changes.
def routine_ask(label: str) -> str:
    return f"What should I type in {label}?"


def routine_choose(label: str) -> str:
    return f"What should I choose in {label}?"


ASKED_EACH_TIME = "Your helper said this changes, so I ask you each time."
#: A routine's question about a day: the train search's own (`ASK_DAY`).
ASK_ROUTINE_DAY = "Which day?"
DOING_CHOOSE_DAY = "Choosing the day on the calendar"
DOING_PICK = "Choosing it from the list"


def not_in_list(said: str) -> str:
    return f"I couldn't find {said} in the list on the page."


#: When a routine changes something, on our copies only (stage 2).
ROUTINE_PRACTICE_SCOPE = ("I did what your helper showed me, on the practice site. Nothing real "
                          "was booked or paid.")
USE_THIS = "Use this"
TYPED_ANSWERS = (*TYPED_ANSWERS, USE_THIS)


def doing_type(label: str) -> str:
    return f"Typing in {label}"


def doing_choose(label: str) -> str:
    return f"Choosing in {label}"


def doing_press(label: str) -> str:
    return f"Pressing {label}"


def doing_open(label: str) -> str:
    return f"Opening {label}"


def doing_key(key: str, label: str) -> str:
    return f"Pressing {key} in {label}"


def routine_changed(label: str) -> str:
    """The honest stop: something the helper pressed is not on the page."""
    return (f"I couldn't find {label} on the page. The site may have changed since your helper "
            f"showed me, so they may need to show me again.")


def routine_did_not_work(label: str) -> str:
    return (f"{label} didn't do what it did when your helper showed me. The site may have "
            f"changed, so they may need to show me again.")


ROUTINE_NO_ANSWER = ("I did everything your helper showed me, but the answer wasn't on the page. "
                     "They may need to show me again.")
ROUTINE_SCOPE = "I only did what your helper showed me. I didn't book, pay or change anything."
#: Offered after the honest stop, only when a model is set up: the person
#: says whether a model may try the rest (`routines.RoutinePlanner`).
ROUTINE_TRY = ("I can try to work out the rest myself. That means sending what's on the page to "
               "an online service. Shall I try?")
TRY_IT = "Try it"


def try_or_not() -> list[StepAction]:
    """The offer of a model's help: try it, no, and the one way to stop. No
    keeps the honest stop."""
    return [
        StepAction(id=CONFIRM_ID, label=TRY_IT, kind="primary"),
        StepAction(id=DECLINE_ID, label=NO, kind="primary"),
        StepAction(id=CANCEL_ID, label=STOP, kind="secondary"),
    ]


# --- paying by card, typed by SIMBA (2026-11-16) -----------------------------
#
# The card is kept on this computer, locked with the Windows account, and typed
# into the page by the backend; the model never sees it. Everything the person
# reads about it is here.

CARD_ASK = "Which card should I pay with?"
CARD_ASK_DETAIL = ("I type it into the website for you. It stays on this computer, locked "
                   "with your Windows account, and the AI never sees it.")
CARD_NAME_LABEL = "Name on the card"
CARD_NUMBER_LABEL = "Card number"
CARD_EXPIRY_LABEL = "Expiry date (month/year)"
CARD_CVV_LABEL = "Security code (CVV)"
USE_CARD_ID = "use_card"
KEEP_CARD_ID = "keep_card"
MYSELF_ID = "myself"
USE_CARD = "Use this card"
KEEP_CARD = "Use it and keep it"
TYPE_MYSELF = "I'll type it myself"
#: Beside the card question again, by which box was wrong.
CARD_NOTES = {
    "name": "I need the name that is on the card.",
    "number": "That card number doesn't look right. Please check the digits.",
    "expiry": "That expiry date doesn't look right, or the card has expired.",
    "cvv": "The security code is the 3 or 4 digits on the card.",
}
CARD_NOT_KEPT = "I couldn't keep it on this computer, so I used it only for this payment."


def pay_card_final(host: str, spoken: str) -> str:
    return (f"I'll pay on {host} with your {spoken}. "
            "This takes money from your card.")


def pay_final(host: str) -> str:
    """The pay screen when the person typed the card themselves (2026-11-17)."""
    return (f"You've entered your card. I'll press Pay on {host} now. "
            "This takes money from your card.")


#: Under the closing screen when the person typed the card and SIMBA pressed Pay.
PAID_CAVEAT_HELP = ("You typed your card yourself, and I pressed Pay after you said yes. "
                    "I didn't see or keep your card, and the AI never did.")
PAID_CAVEAT_HELP_FINISHED = ("You typed your card and finished on the page yourself. "
                             "I didn't see or keep your card, and the AI never did.")

PAY_NOW = "Pay now"
DONT_PAY_NOW = "Don't pay"
FINAL_AMOUNT_LABEL = "Amount"
FINAL_WEBSITE_LABEL = "Website"
FINAL_CARD_LABEL = "Card"

#: The checklist while SIMBA types: one line per box, in the page's words.
TYPING_PART = {
    "number": "Typing the card number",
    "name": "Typing the name on the card",
    "expiry": "Typing the expiry date",
    "exp_month": "Choosing the expiry month",
    "exp_year": "Choosing the expiry year",
    "cvv": "Typing the security code",
}
PRESSING_PAY = "Pressing the Pay button"

#: The hand-over bar when SIMBA could not finish typing, or could not tell
#: which button pays.
HANDOVER_CARD_PART = ("I couldn't fill in {part}. Your turn: finish the card on the page "
                      "below and press Pay. Press I've finished when it's done.")
HANDOVER_PRESS_PAY = ("I've filled in your card but I can't tell which button pays. Your turn: "
                      "check it and press Pay on the page below. Press I've finished when "
                      "it's done.")
#: Under the closing screen when SIMBA paid.
PAID_CAVEAT_CARD = ("I typed your card into the page and pressed Pay after you said yes. "
                    "The AI never saw your card.")
#: Under the closing screen when SIMBA typed the card and the person finished.
PAID_CAVEAT_CARD_FINISHED = ("I typed what I could of your card after you said yes, and you "
                             "finished on the page. The AI never saw your card.")
#: After a decline the page states, so a second try is the person's call.
NOT_RETRIED = "I didn't try again."


def not_pressed(action: str, site_said: str) -> str:
    """A final press never made: the site covered the button (2026-11-25, R24)."""
    said = f" It says: “{site_said}”" if site_said else ""
    again = (" Sign in on the website again, then start the task again."
             if re.search(r"session|log ?in|sign ?in", site_said or "", re.IGNORECASE) else "")
    return (f"I didn't press “{action}”: the website put a message over the page.{said} "
            f"Nothing was sent.{again}")


def not_sure_it_went_through(action: str, why: str) -> str:
    """A change pressed once whose outcome the site never made clear
    (2026-11-25): said plainly, never "done", never pressed again."""
    return (f"I pressed “{action}” once, but I can't confirm it went through. "
            f"{why + ' ' if why else ''}Please check the website or your email before "
            f"trying again, so it isn't done twice.")


# --- the payment page, read across its frames (2026-11-28, `pay_page.py`) ----------------

#: The help-me sentence when the payment form asks for more than the card
#: (Stripe's asks for an email first).
HELP_PAYMENT_FORM = "Fill in the payment form here: your card, and anything else it asks for."
#: The pay screen's row, and My bookings' line, for how the payment stands.
PAYMENT_LABEL = "Payment"
PAYMENT_PAID = "Paid by card"
PAYMENT_PRESSED = ("Pay was pressed but the result wasn't seen. Check with the website or "
                   "your bank before paying again.")
#: After a decline the page states.
NOTHING_WENT_THROUGH = "No payment went through."


def card_page_not_trusted(host: str) -> str:
    """Card boxes on a website that is neither the shop's nor a payment
    company's, or not over https: the form is not shown to be filled in."""
    return (f"The card form is on {host}, which isn't this website or a payment company I "
            f"know. I stopped, and nothing was paid.")


def payment_missing(said: str) -> str:
    """The form said something is missing after Pay: the person's, again."""
    return f"{site_says(said)} Please fill it in here. I'll ask you again before paying."


def declined(said: str) -> str:
    """A payment the page says was declined, in its own words."""
    return f"{site_says(said)} {NOTHING_WENT_THROUGH} {NOT_RETRIED}"
#: The help-me sentence for a bank's check after Pay that is neither a code
#: box nor a CAPTCHA (a 3-D Secure page with its own buttons).
HELP_BANK_CHECK = "Your bank wants to check it's you. Please do what it asks here."


def pay_way_missing(way: str) -> str:
    """The way to pay the goal names is not on the page (2026-11-28)."""
    return f"I can't find a way to pay by {way} here. How do you want to pay?"


PAY_WAY_MISSING_DETAIL = "I won't pay another way unless you choose it. Nothing is ordered yet."


#: The cart warning's third answer (2026-11-28): keep only the thing chosen.
THE_ONE_YOU_CHOSE = "the one you chose"


def cart_keep_only(item: str) -> str:
    return f"Keep only {short_name(item) or item}"


def keep_only_told(item: str) -> str:
    """For the model, after the person chose to keep only one thing."""
    return (f'The person wants only one "{item}" in the cart. If its quantity is more than 1 '
            f'(it was added twice), lower it to 1 with the page\'s minus or Decrease button, '
            f'or by setting its quantity box to 1 and updating. Remove every other item with '
            f'its own Remove or Delete button, one at a time. Only then check out. Never '
            f'remove "{item}" itself.')
#: The cart question when the count is not known (2026-11-28).
CART_MORE = "Your cart has more in it than the one you asked for."


# --- Pakistan Railways' checkout (2026-11-28, `rail_checkout.py`) -----------
#: The checklist line while SIMBA takes the website's recommended seat.
RAIL_CHOOSING_SEAT = "Choosing a seat: the one the website recommends"
#: The final screen's line for the seats chosen.
FACT_SEAT = "Seat"
#: The class the person chose, under any question (2026-11-28).
FACT_CLASS = "Class"
#: "How do you want to pay?" on Railways' pay page: each way has its own charge.
RAIL_PAY_DETAIL = ("Each way has its own service charge; the total for each is on its "
                   "button. You type your card or account details yourself, on the payment "
                   "company's page. I never see them.")
#: The detail when the page says how long the seat is held for.
def rail_pay_detail(time_left: str) -> str:
    if not time_left.strip():
        return RAIL_PAY_DETAIL
    return f"The website holds your seat for {time_left.strip()} more. {RAIL_PAY_DETAIL}"
#: "Don't" once the seat is held as an unpaid order: true, not "nothing changed".
RAIL_NOT_PAID = ("I didn't pay. The website is holding your seat as an unpaid order; it "
                 "cancels it by itself when the payment time runs out (half an hour on this "
                 "website). Until then it won't "
                 "start another booking for you, so if you don't want this one, cancel it "
                 "in My orders on the website.")
#: The way chosen did not take on the page.
RAIL_WAY_NOT_TAKEN = ("The website did not take the way to pay you chose. Nothing was paid. "
                      "Please start the task again.")
#: The payment, as Railways' own My orders states it.
def rail_order_said(number: str, state: str) -> str:
    words = {"ticketed": "Ticketed", "ticketing": "Paid, ticketing in progress",
             "paid": "Paid"}.get(state, state)
    return f"My orders on the website: order {number}, {words}."
#: The payment company's page said it was paid but My orders does not.
RAIL_ORDER_UNPAID = ("The website's My orders still shows this order as unpaid, so I can't "
                     "say it was paid. Please check My orders on the website, or your bank, "
                     "before you try again.")
#: Pakistan Railways said "No Train Information" for the stations and day.
#: Pakistan Railways refuses a new booking while the account has an order not yet
#: paid (its "E0109", 2026-11-29): nothing SIMBA can press changes it. The
#: website cancels an unpaid order itself after a while, and limits how many
#: a person may cancel in a day (its own settings, `rail_checkout.order_rules`).
def rail_unpaid_order(minutes: int, cancels: int) -> str:
    return ("Pakistan Railways won't start a new booking while your account has a ticket "
            "order that isn't paid yet. The website cancels an unpaid order by itself "
            f"{minutes} minutes after it was made, so you can ask me again then. Or open "
            "My orders on the website and pay or cancel it there (the website allows "
            f"{cancels} cancellations a day). Nothing new was booked.")


#: An unpaid order in the way of a new booking (2026-11-29): the person may have
#: SIMBA cancel it, on the website's own Cancel, after this screen.
RAIL_CANCEL_ASK = "Cancel your unpaid ticket order?"
RAIL_CANCEL_BUTTON = "Cancel that order"
RAIL_CANCEL_OPENING = "Opening your unpaid orders"
RAIL_BACK_TO_BOOKING = "Your unpaid order is cancelled. Going back to your booking."
RAIL_CANCEL_NOT_TAKEN = ("The website did not cancel that order, so I've stopped. It may have "
                         "reached its cancellations for today. Nothing new was booked; you "
                         "can check My orders on the website.")


def rail_cancel_detail(summary: str, minutes: int, cancels: int) -> str:
    """Under "Cancel your unpaid ticket order?": what it is, why, and the
    website's own limit, said before the press, never after."""
    return (f"Pakistan Railways won't start a new booking while this order is unpaid: "
            f"{summary}. Cancelling it means it is never paid, and frees your account for the "
            f"new booking. The website allows {cancels} cancellations a day, and after that it "
            f"won't sell you tickets that day. Or stop: the website cancels it by itself "
            f"{minutes} minutes after it was made.")


#: Every class in the train's "Select Seat Type" is sold out (2026-11-29).
RAIL_ALL_SOLD_OUT = ("Every class on this train is sold out, so I can't book it. Nothing was "
                     "booked. Ask me again for another train or another day.")
#: The class the person chose did not take in the website's dialog.
#: The day of travel, set on Pakistan Railways' page by code (2026-11-30).
def rail_date_not_open(day: str) -> str:
    return (f"Pakistan Railways isn't selling tickets for {day}. Nothing was booked. "
            "Try another day.")


#: The seat picture handed to the person (2026-11-30): when SIMBA cannot tell
#: which seats are free, the person taps one.
RAIL_PICK_SEAT = "Tap a free seat on the picture (a green one). I'll do the rest."
RAIL_NO_SEAT = ("I couldn't choose a seat for you: the website showed no free seat I could "
                "press. Nothing was booked. Try again, or another train.")
#: A Railways booking, before anything is chosen (2026-11-30): the sign-in first.
RAIL_SIGN_IN_OPENING = "First, sign in to Pakistan Railways. A ticket can't be booked without it."
#: Its sign-in had lapsed by the class's Confirm (2026-11-30).
RAIL_SIGN_IN_AGAIN = ("Pakistan Railways needs you to sign in again before it books. "
                      "Then I'll carry on from the ticket page.")
RAIL_CLASS_NOT_TAKEN = ("The website did not take the class you chose. Nothing was booked. "
                        "Please ask me again.")
RAIL_CLASS_ASK = "Which class would you like?"


def rail_class_detail(sold_out: list[str], wanted: str | None) -> str:
    """Under "Which class?": what is sold out, and that the fares are the website's."""
    said = []
    if wanted and any(wanted in name.lower() for name in sold_out):
        said.append(f"{wanted.capitalize()} is sold out on this train.")
    elif sold_out:
        said.append(f"Sold out on this train: {', '.join(sold_out)}.")
    said.append("The fares are as the website shows them, for one seat.")
    return " ".join(said)


RAIL_NO_TRAINS = ("No train is available between these two stations on that day: the "
                  "website says so. Try again with another station (a city's main station, like Lahore "
                  "Junction, has the most trains) or another day.")
