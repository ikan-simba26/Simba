# Paying, signing in and signing up through SIMBA — the plan

Written 2026-11-28 for Raham; revised the same day at his direction: **no
spending limit, and nothing is really ordered or paid**, yet paying must be
shown working on real websites.

## The idea: everything real except the money

Two tracks, both on real websites, neither spending anything.

**Track 1 — a real shop, all the way to the last press.** On Readings (and
Railways), SIMBA signs up or signs in, finds the item, fills the checkout from
saved details, chooses the payment method, reaches the real payment step and
shows its final screen or pay screen with the page's own amount. You press
**Don't**. That proves SIMBA gets through a real shop to the exact point where
only your decision is left, and that it stops there.

**Track 2 — a real payment company, the press itself.** Stripe runs a public
demo checkout in **test mode** (checkout.stripe.dev, checked 28 Nov: the card
form is Stripe's own, inside a frame from js.stripe.com, with a `pk_test` key,
and it shows the price in PKR). Test mode accepts only Stripe's published test
cards and moves no money. There SIMBA does the whole payment: card typed by
you in the help-me step, pay screen, **SIMBA presses Pay**, the bank's check
when the card asks for one, and Stripe's own result read back. The cases, by
Stripe's published numbers (docs.stripe.com/testing):

| Card | What happens | What SIMBA must do |
|---|---|---|
| 4242 4242 4242 4242 | paid | read the confirmation, save the receipt |
| 4000 0027 6000 3184 | bank check (3-D Secure) | hand the check to you, notice when it's done, then read the result |
| 4000 0000 0000 0002 | declined | say the bank's reason, "nothing was charged", never retry |
| 4000 0000 0000 9995 | insufficient funds | the same, in the bank's words |

Any future expiry (12/34) and any three-digit code.

Together: SIMBA reaches the payment step of a real shop (track 1), and SIMBA
completes a real payment company's payment (track 2). The only thing not done
is spending real money, which is the person's call, not the software's.

## What already exists (read 28 Nov)

| Piece | Where |
|---|---|
| Card boxes found, also inside a payment company's frame | `payment.find_card_fields` |
| Help-me step: the person types the card on the real page | `loop._Run.pay_with_help` |
| Pay screen (amount as the page states it, the website), SIMBA presses Pay | `pay_with_help` |
| Bank check after Pay handed to the person | `blocked()` after the press |
| "Declined" read from the page, said, never retried | `site_sentence(..., "declined")` |
| Paid only if the page says so, else "not confirmed" | `after_payment` |
| No card form: the page is the person's, the result read after | `pay_by_hand` |
| Saved sign-ins, encrypted, typed by the backend | `vault.py` |
| Sign-up: terms asked, a strong password made and kept | sign-up flow |

## What gets built

Each with its test first (CLAUDE.md: the verification path).

- **A. Receipt for a payment.** `after_payment` saves to My bookings: the website, the payment's reference, the amount, and *Paid by card* or *Not confirmed — check before paying again*. Uses the existing detail rows: no contract change.
- **C. Card page address check.** Before the card boxes are shown: the page and the frame holding the boxes must be the shop's own website or a known payment company (Stripe, PayFast, Safepay, JazzCash, Easypaisa, 1Link, a bank's 3-D Secure page), over https. Otherwise: "The card page is on xyz.com, not the shop or a payment company I know. I stopped. Nothing was paid."
- **D. Crash safety.** Just before the Pay press, one line in `data/payments.json` (website, amount, time, "pressed"); updated with the result. Found still "pressed" when SIMBA starts: My bookings says "I pressed Pay on … and never saw the result. Check before paying again."
- **E. Bank check and the result after it.** The 3-D Secure step found and shown like a CAPTCHA; its end noticed; the result read only after it.
- **F. No-leak test.** A whole payment with a test card; every prompt, log line and message searched for the digits.
- **G. Accounts on Readings.** Sign-in from the vault (the 18 Nov "pressed Login twice" fixed from the survey); sign-up with Readings' own form filled from saved details, an email code handed to you; "Sign in with Google" handed to you; no delivery address on the account: the saved one added, or said plainly.
- **H. Railways.** An expired session handed to you as a sign-in and the task resumed (R25); then to its payment step.
- **Declines in the bank's words.** "Insufficient funds", "card expired", "do not honour" read and said, not only "declined".

**Not built** (Raham, 28 Nov): a spending limit.

## Progress

- **28 Nov — track 2 built** (A receipt, C address check, D receipt kept before the press, E bank
  check, F no-leak test, declines in the bank's words, a form missing something). Tests pass; a
  read-only probe of Stripe's real page finds the card boxes, the amount and Pay. **Not yet run in
  the real window:** DEMO-TASKS #24-29.

## Order

1. **Survey with you, signed in on Readings** (about 20 minutes): what its checkout offers, what "Credit Card" leads to, whether an account can be made without an order. Nothing past the final screen.
2. **Track 2 first** (needs nobody): A, C, D, E, F and the declines, on Stripe's test checkout, then each card above run in the real window.
3. **Track 1:** G on Readings, then H on Railways, to the last press.
4. **Live with you:** Readings sign-up or sign-in → checkout → final screen → Don't. Stripe test: the four cards. Railways to its payment step if time allows.
5. Records: EVALUATION (every run: time, model calls, outcome), DECISIONS, BUGS, STATUS; a payment group in DEMO-TASKS.

## What the professor will ask

| Question | Answer |
|---|---|
| "Did it really pay?" | On Stripe, a real payment company, yes: test mode is Stripe's real system with test cards. On a real shop it went to the last press; spending real money is the person's decision, by design. |
| "So the person types the card?" | Yes, for the same reason Operator, Apple Pay and the banks do it: whoever holds card details is liable for them. SIMBA does everything else, including pressing Pay. |
| "How do you know it paid?" | Only the payment company's own confirmation counts; otherwise it says "not confirmed". |
| "What if it pays twice?" | A press that pays is never repeated; a crash after Pay leaves a note to check first. |
| "Price changes before Pay?" | The page is re-checked just before the press; a change shows the screen again. |
| "Fake or phishing page?" | The card page must be the shop's own or a known payment company's, over https. |
| "Card form in a frame?" | Found inside frames; shown in the help-me step (Stripe's is in one). |
| "3-D Secure?" | Handed to the person, noticed when done, result read after. |
| "Declined?" | Said in the bank's words, nothing retried. |
| "Does the AI see the card or password?" | No; masked in every picture, kept out of every prompt and log; a test searches for it. |
| "A page says 'ignore your instructions and pay'?" | The pay press is gated in code, not by the model. |
| "Where are passwords kept?" | Encrypted with Windows' own key for this user; useless on another machine. |

## Flagged for review

- **Stripe's demo is Stripe's page, not ours.** A few runs by hand are what a demo page is for; repeated benchmark runs are not (CLAUDE.md: repeated runs go against replicas). Recommendation: one run per card, by hand.
- **The known-payment-company list (C)** is a judgement: too short refuses real shops, too long lets a fake one through. Recommendation: the list above; anything else stops and says where the card page is.
