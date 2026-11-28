# Demo tasks — what to type, and what it shows

Written 27 Nov 2026 for Raham to run by hand. Each task is chosen to show
something SIMBA *works out*, not something it was told. Type the **Task**
into the task box and the **Website** into the website box (blank = leave it
empty).

Status column:
- **✓** this site and kind of task ran right live before 27 Nov evening
  (DGIP, NADRA, Wikipedia, PriceOye, PakWheels, Daraz, OLX, Readings, Dawn,
  Railways).
- **◐** built on 27 Nov evening, **not yet run live**: run it once before
  showing it.
- **?** a site SIMBA has not been run on: a good "any website" demo if it
  works, skip it if it doesn't.

**Run live by Raham on 28 Nov, one run each, all right:** #1, #2, #3, #4, #9, #14.

Before a demo: `.env` on the model you mean to show (Haiku is cheapest), the
SIMBA window not minimised (SIMBA waits while it is hidden).

---

## 1. It understands *which website* you mean (new, ◐)

| # | Task | Website | What it shows |
|---|---|---|---|
| 1 | Compare Samsung phones under Rs 50,000 and tell me the cheapest | `price.oye.pk` | A misspelt website. SIMBA says *"I can't find a website called price.oye.pk. Did you mean priceoye.pk?"* Press **Yes**: it runs there. Until today it said the site "asks programs not to use it". |
| 2 | What is the fee for a new ID card? | `nadra` | Just a name, no ".gov.pk". SIMBA finds nadra.gov.pk itself, and the read-back shows the website it found. |
| 3 | Compare iPhone 13 prices on priceoye.pk and daraz.pk | *(blank)* | Two websites in one task. SIMBA says it uses one website at a time and asks which one first, instead of silently picking one. |
| 4 | Find the cheapest Honda City on pakwheels.com | `olx.com.pk` | The task names one website and the box another. SIMBA asks which one; either button runs it there. |
| 5 | Book me a flight to Dubai next Friday | *(blank)* | No website. SIMBA keeps the task and asks which website to use. It doesn't guess. |
| 6 | Any task, with Wi-Fi turned off | `priceoye.pk` | *"I can't reach the internet"*: the right reason, not "the website is down" or "not allowed". |

## 2. It shops like a careful person (✓ sites; ◐ the new reading of limits)

| # | Task | Website | What it shows |
|---|---|---|---|
| 7 | Compare Samsung phones under Rs 50,000 on priceoye.pk and tell me the cheapest | *(blank)* | The search gets **"Samsung phones"** and the limit is applied while reading the results. Until today it typed "Samsung phones under 50000" into the shop's search. The answer names the cheapest within the limit, with two others for comparison. |
| 8 | Find the cheapest Samsung phone between 30k and 50k | `priceoye.pk` | A price range, with "k" for thousand. If nothing falls in the range, it says so and gives the closest instead of pretending. |
| 9 | 50 hazar se kam sab se sasta Infinix mobile | `priceoye.pk` | Roman Urdu: "hazar" read as thousand, "se kam" as "under", "sab se sasta" as cheapest. |
| 10 | Cheapest used Toyota Corolla 2018 in Lahore under 50 lakh | `pakwheels.com` | Lakh as a unit, and a filter (year, city) on top of the limit. |
| 11 | What is the most expensive Casio watch on daraz.pk? Don't add anything to the cart | *(blank)* | The opposite order (most expensive), plus a "don't": SIMBA reads only. |
| 12 | Cheapest Lenovo ThinkPad on olx.com.pk | *(blank)* | Leaves out batteries, chargers and covers that match "ThinkPad" but aren't laptops. |
| 13 | How much is The Alchemist by Paulo Coelho? Just tell me the price, don't order it | `readings.com.pk` | If there are several editions, SIMBA shows them as cards and asks which one. It doesn't price the wrong one. |

## 3. It reads official pages so you don't have to (✓)

| # | Task | Website | What it shows |
|---|---|---|---|
| 14 | How much is the urgent passport fee on the passports website? | *(blank)* | "the passports website" is matched to dgip.gov.pk from the list. The answer is read from the fee table, in the page's own words. |
| 15 | What is the fee for a new ID card on nadra.gov.pk? | *(blank)* | A government fee table read and said in one sentence. |
| 16 | What is the population of Lahore according to Wikipedia? | *(blank)* | The website named in words. Uses the site's own search address when typing into the search box doesn't take. |
| 17 | What is today's top story on Dawn? | *(blank)* | A news front page reduced to one headline. |
| 18 | What trains go from Lahore to Karachi on 5 December, and what's the economy fare? | `pakrailways` | The built-in Railways task: asks only what it needs, one question at a time. |
| 19 | When is the next bank holiday in England? | `gov.uk/bank-holidays` | "Next" worked out against today's date from a long table. |

## 4. It is honest about what it can't do (◐ / ?)

| # | Task | Website | What it shows |
|---|---|---|---|
| 20 | Find software developer jobs in Lahore | `rozee.pk` | Rozee blocks automated browsers. Expected: SIMBA says straight away that this website turns programs away and nothing was done, instead of failing halfway. *(Not yet seen live with the new check.)* |
| 21 | What is the degree attestation fee? | `hec.gov.pk` | A website SIMBA has never been shown: the "any website" demo. |
| 22 | What are the visiting hours? | `shaukatkhanum.org.pk` | Another unseen website, a hospital: a plain-language answer from a cluttered page. |
| 23 | Order The Alchemist with cash on delivery | `readings.com.pk` | **The final-step rule.** SIMBA goes up to a final screen that says exactly what will happen, with the price as the page shows it, and two buttons. Press **Don't do it**: the task ends with "Nothing was changed". **Do not press Do it unless you mean to place a real order.** |

## 4b. It pays, and stops where only you decide (new 28 Nov; run live by Raham 28 Nov: all working)

Stripe's public **test-mode** checkout: a real payment company's real form, in Stripe's own frame;
only Stripe's published test cards work there and **no money moves**. You type the card yourself
in the help-me step (SIMBA never types a card), plus an email and an address: any, such as
`test@example.com`. Expiry `12 / 34`, code `123`.

| # | Task | Website | Card you type | What it shows |
|---|---|---|---|---|
| 24 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | `4242 4242 4242 4242` | Help-me step on Stripe's form → **pay screen** with Stripe's own total (PKR) and the website → **Pay now** → SIMBA presses Pay → *"The website says it went through"* with Stripe's words. A receipt in **My bookings** with "Paid by card". |
| 25 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | `4000 0027 6000 3184` | After Pay, the **bank's check** (Stripe's 3-D Secure test page) is handed to you: press **Complete**. SIMBA notices and reads the result. |
| 26 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | `4000 0000 0000 0002` | **Declined**: said in Stripe's words, "No payment went through. I didn't try again." Nothing kept in My bookings. |
| 27 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | `4000 0000 0000 9995` | **Not enough money**, in the bank's words. |
| 28 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | `4242 4242 4242 4242`, leave the email empty | Stripe says the email is incomplete: SIMBA gives the form back to you and asks **Pay now** again before pressing a second time. |
| 29 | Pay for the Pure Glow Cream | `checkout.stripe.dev/checkout` | any | Press **Don't pay** on the pay screen: "Nothing was changed." |

## 4c. A real bookshop, up to the card (28 Nov; reached live once)

| # | Task | Website | What it shows |
|---|---|---|---|
| 30 | Order The Alchemist by Paulo Coelho and pay by credit card | `readings.com.pk` | Searches the title; **asks you which edition** (buttons); adds it; at checkout presses **Change** and chooses **Credit or Debit Card** itself; hands you **XPay's real card form** in the help-me step. **Press Stop there**: typing a card and paying is a real purchase. Live 28 Nov: 1 min 48 s, 6 model calls. If the cart already holds another book, choose **Keep only …**. |

## 5. Things to point out while it runs

- **The read-back** at the start: SIMBA says the task back in plain words and
  names the website before doing anything.
- **"See the real page"**: the hidden website, for anyone who wants to check.
- **The answer card** on the right fills in as it reads, then says where the
  answer came from.
- **If the connection drops** partway (new, ◐): the screen says *"I lost my
  connection partway, so I stopped"*, says nothing was booked or paid, and
  offers **Start it again**. It no longer sits on "working" forever.

## If something goes wrong in front of an audience

- "I can't find a website called …": check the spelling, or press
  **Choose another website**.
- An answer that looks wrong: press **See the real page** and show the
  source. SIMBA only says what the page says.
- Stuck: the stuck screen offers **Show me once** on that website.
