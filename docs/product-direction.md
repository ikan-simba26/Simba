# SIMBA: what it should become

*22 November 2026. Written from the two proposals, the repository and today's
live checks in the real window (EVALUATION.md, 2026-11-22). Willingness to pay
is a hypothesis throughout: nobody has been asked to pay.*

## The recommendation, in one line

> **SIMBA reads official websites for people who find them overwhelming, and
> answers in one plain line: every date, fee or figure under the page's own
> words for it, ringed on the real page, so nobody has to take an AI's word for
> a deadline.**

The first workflow to bring up to a sellable standard is **admissions facts
with proof**: for a university and a programme, the application deadline of
each cycle, the entry test date, and the fee, each one named as the page names
it and ringed on the page, with an honest stop when the page does not say it.

## Three directions compared

Each one builds on a workflow that already runs live.

| | A. Assisted booking (Pakistan Railways) | B. Live price check (Readings and other shops) | C. Verified answers from official sites (FCCU, passports) |
|---|---|---|---|
| **User** | Older adults and people with cognitive difficulties who travel by train and cannot manage the booking site | Shoppers who want a price without the clutter | Students and families applying to universities; anyone who needs a date or fee from a government or university site |
| **Who might pay** (hypothesis) | Families paying for a relative; travel agents | Unclear: comparison is free elsewhere | School college-counselling offices and education consultants who track dozens of universities each cycle; disability-support organisations and carers |
| **Recurring problem** | A few trips a year | Occasional | Every admission cycle (FCCU alone has three this season), fees and rules change every year, many institutions per family |
| **Why SIMBA, not by hand** | Station and class codes (ACSB, ACLZ), seat lists, sign-in and payment in one go | Search, editions, struck-out prices | Menus, links that lead to "Page not found", dense timelines that mix deadlines, tests and merit lists |
| **Why SIMBA, not an existing tool** | The site's own app still shows the clutter; an agent that books for you takes the decision away | Price comparison sites already exist | A chatbot answers from what it once read and cannot show where a date came from; SIMBA reads the live page, refuses what is not there, and rings it |
| **What works today** (live, 2026-11-22) | Search: 8 trains Lahore Jn. to Karachi Cantt, the fastest marked. Booking: the train chosen, Booking pressed, the class asked and chosen, then **SIMBA's final screen for the site's Confirm** (R8 fixed that afternoon; held there) | The Alchemist at Rs.2065 the same on every screen; another edition gets "Which one?" | FCCU: the December deadline, and all three cycles, each named and ringed (was failing this morning). Passport fee and time |
| **Expensive to keep up** | Sign-in, CAPTCHA, payment handover, seat and class rules per train, liability for a wrong booking | Every shop's layout, variants and stock | A note per institution (a few lines of data each), timeline layouts |
| **Depends on third parties** | pakrailways.gov.pk and its payment gateway; no API | Each shop; Daraz forbids automation | Each institution's site; no sign-in, no payment |
| **Risk if wrong** | Money and a wrong ticket, behind a final screen | Low | A missed deadline: high, which is why the proof matters |

**Why C.** It is where SIMBA's real difference, checking every answer against
the live page and showing the proof, matters most, and where its weakest
parts (sign-in, payment, CAPTCHA) are not needed at all. It is read-only, so a
pilot carries no money or account risk. The need recurs every cycle, and the
people who carry it for others (counsellors, consultants, carers) are
reachable as organisations. A and B stay in the product as what SIMBA can
also do; they are the wrong place to start selling.

## The strongest objection

> *"If SIMBA gets a deadline wrong, a student loses a year. Why trust an AI with
> that, and what happens when the site changes?"*

What we can show, all of it in the app today:

1. **Every value under the page's own name, ringed on the page.** The answer is
   "Deadline for Dec applications: Dec 10, 2026", not "Dec 10". "See it on the
   real page" shows the three deadline rows ringed, and the test dates (Dec 12,
   tentative) and merit lists left alone.
2. **SIMBA refuses a value under the wrong name.** If the model offers the
   December test date as the deadline to apply, it is sent back, because the
   page puts "FEAT Accuplacer" before Dec 12, not "Deadline for Dec
   applications" (`test_labelled_answer.py`).
3. **It never answers from memory.** Each value must be on the page word for
   word, and still there when the answer is shown; otherwise "I couldn't
   confirm it" or "I'm stuck, so I've stopped. Nothing was changed."
4. **We measure it.** The live checker now judges the answer itself against an
   answer a person read off the page, not a word somewhere on the screen
   (BUGS.md E1). Today's figures are in EVALUATION.md, 2026-11-22.

What it does not answer yet: how often a site changes under us, over weeks.
That needs repeated checks over time, which is milestone 3.

## Today's evidence

See EVALUATION.md, 2026-11-22 for every run. In short:

- **The three known issues, reproduced live.** Railways' few departures:
  "Karachi" becomes a station question, and Karachi City has 1 train where
  Karachi Cantt has 8, with nothing to say so. Book prices: now the same on
  every screen (R5 is fixed); the train card's price is one class's fare.
  Deadlines: the model was shown the FCCU timeline cut at "Deadline for Dec"
  and went to the application form instead.
- **Railway checkout:** the furthest stage reached is the **class choice**
  after the train's Booking button (Economy Rs.5600 to AC Business Rs.14600).
  SIMBA refused the model's question there and stopped. Sign-in, passenger
  details, the summary and payment were not reached. Nothing was booked.
- **The fix:** answers tied to the page's own name for each value, and the
  whole timeline shown to the model. FCCU December deadline: failed before,
  right after.

## Next three milestones, in order

1. **For the defense (matters most for the defense): the live table and the
   rehearsed demo.** Each answer-checked task run 3 times with the new
   checker, reported with its failures; the two-minute demo (DEMO.md)
   rehearsed in the real window, with recorded fallback clips.
2. **Railways to the summary.** The class question it refused this morning
   is asked since the afternoon (R8); next, the class Confirm's final screen
   (R12), then the sign-in as a help-me step, passenger details from the
   profile, and stop at the site's own summary. This makes the booking story
   whole for the demo and is the second-strongest live flow.
3. **For a first customer pilot: "Admissions watch" for counsellors.** A saved
   list of programmes at 10 to 15 universities; each checked on demand and on
   a schedule; every value named and ringed; a change since the last check
   said plainly; an export a counsellor can send. Measured over four weeks:
   right, wrong, and "could not confirm" per check. One school counselling
   office or consultancy as the pilot, free, with their consent; whether they
   would pay is the question the pilot answers.
