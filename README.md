# BudgetWise v2 — prototype

This folder is a **new version of BudgetWise, rebuilt from what we learned in our M4 user
testing**. It lives on the branch `prototype-v2`.

It is a separate experiment. **It does not change the M4 app at all.** Everything in the rest of
this repo (`app.py`, `agent.py`, `budgetwise/`, `frontend/`, and so on) is untouched, and the two
apps even run on different ports, so you can have both open at once.

| | M4 app | BudgetWise v2 |
|---|---|---|
| Where | the repo root | this folder (`prototype_v2/`) |
| Start it with | `uvicorn app:app --port 8000` | `python run.py` |
| Opens at | http://localhost:8000 | http://127.0.0.1:8020 |

---

## 1. How to run it

Open PowerShell and run these two lines:

```powershell
cd C:\Users\erfig\Desktop\ai_agent_studio\AI-Agent-Studio-Group-Project\TeamProject3_M4\prototype_v2
..\venv\Scripts\python.exe run.py
```

Your browser opens on its own. Press **Ctrl+C** in PowerShell to stop it.

It tells you what it found when it starts:

```
BudgetWise v2 is running at http://127.0.0.1:8020  (press Ctrl+C to stop)
Settings read from C:\...\TeamProject3_M4\.env
AI coach: on (gpt-oss)
```

Notes:
- It uses the **venv we already have** for M4, so there is nothing new to install.
- The web app is **already built** (`web/dist`), so you do not need Node to run it.
- **Settings come from `.env` files**: this folder first, then the folders above it, which is
  where the M4 project's `.env` with the NRP key lives. Every one found is read and the nearest
  wins, so a `.env` here can change one setting without hiding the key. They are only read,
  never written to.
- No key? The app still works. You get the calculated text instead of the AI's wording.

**To look around quickly**, click *Explore with a sample person* on the first screen. That loads
Maya, a student who delivers for DoorDash and tutors, so her pay arrives at random times.

**To try a statement upload**, go to the Spending tab and drop in any of the CSV files in
`samples/` or `tests/fixtures/` (several at once is fine). BudgetWise works out by itself which
is a bank account and which is a credit card, and says why.

---

## 2. The one big change

**M4 was a budget tracker that had goals in it. v2 is a savings-goal app.**

In v2 the person picks one goal, and a "goal fund" is the main number on the screen. They put
money into the fund whenever they can, in any amount. Everything else in the app exists to get
that fund to the target.

The second big change is **who does what**:

> **Code takes information in. The AI only explains it.**

In M4 the AI read what people typed and decided what to save. That is where most of our testing
problems came from. In v2 plain Python reads what people type, the person confirms it on a form,
and the AI never saves anything. The AI writes the daily message, answers questions, and writes
the spending review.

---

## 3. What our testers said, and what v2 does about it

Every row below is a real problem from the five M4 testing sessions.

| What happened in testing | What v2 does |
|---|---|
| Setup made people pick a pay schedule. That does not fit gig or odd-job work. | There is no pay schedule. Money in is logged whenever it arrives. |
| Setup asked for an exact bank balance, which people did not know. | Setup asks three things only: what you are saving for, how much and by when (the date is optional), and what you have saved so far. $0 is fine. |
| People wanted to put money in whenever they had it, not follow a plan. | "Add to fund" takes any amount on any day. The weekly plan is a target for the week, not a rule for each day. |
| T05: "December 25th" and "12/25/2026" were rejected. | The code reads both. Every date field also has Today / Yesterday / a calendar. |
| T02: "about 1900" was not understood. | Money boxes understand "about 1900", "$2,678" and "2.5k", and show you what they read. |
| Two purchases in one sentence lost one of them. | "$20 on lunch and $4 on snacks" becomes two rows for you to confirm. |
| The AI invented deadlines and amounts. | Every dollar amount the AI writes is checked against your real data. If it fails twice, you get the calculated text instead. |
| The credit-card question was asked over and over. | "Paid with" is remembered, and the daily check-in is asked at most once a day. |
| The AI went in circles and people got stuck. | The AI is not allowed to ask questions back, and the buttons under its answers are chosen by code. |
| AI timeouts blocked the whole app. | Nothing waits on the AI. If it is slow or off, the calculated text appears and everything keeps working. |
| People wanted their real spending from the bank, not typing. | Bank and credit-card CSV upload that reads almost any CSV, works out bank or card by itself, and never counts money twice (see "How statements are read" below). |

---

## 4. The screens

There are four tabs. Each one answers one question.

| Tab | The question it answers | What is on it |
|---|---|---|
| **Home** | "Am I on track?" | Your goal: saved so far, out of how much, a progress bar, and **On track** or **Behind** with the reason. This week: how much you have added out of this week's plan. Today's tip from the AI coach with one button. One box for typing anything, and your recent entries. |
| **Spending** | "Where does my money go?" | Pick a month. Totals, the AI review of that month (3 points), a category chart, a day-by-day chart, money in and out with what was left over, CSV upload (drop several files at once, remove any of them), and every entry with search, delete and undo. |
| **Coach** | "What should I do?" | Chat with an AI that knows your real numbers. Type "$12 lunch" and you get a form to check. "Can I afford a $60 dinner?" is answered with what it means for your goal. |
| **You** | "How do I change things?" | Edit or close your goal, your name, how you usually pay, load the sample person, delete your data. |

**Small grey lines under the key numbers show the maths**, so anyone can check them. For example:
_"Your weekly plan: $490.00 to go ÷ 13 weeks left, rounded up to the cent."_

The design uses the same colours, fonts and header as the M4 app. Dark mode and phone layouts work.

### Simplified for the expert panel

After our own testing we cut everything that was a guess or hard to explain. Gone: the
"you'll reach it on…" forecast, "days sooner", the what-if slider, weekday vs weekend, top
places, repeating charges, and income patterns. A forecast built from two or three deposits
was often wrong, and one wrong number makes people doubt the rest. What is left is all exact.

---

### The rules behind every number

These are the only rules. Every one is in `bw/engine.py` and has a test with the answer worked
out by hand.

| Number | Rule | Example |
|---|---|---|
| **Weekly plan** | What was still to go when this week started, ÷ the weeks left. Rounded up to the cent. Weeks start on the day you made the goal. | $490.00 to go ÷ 13 weeks = **$37.70 a week** |
| **Left this week** | Weekly plan − what you added this week. The plan does not change in the middle of a week. | $37.70 − $10.00 = **$27.70** |
| **On track / Behind** | By now you would want: goal × days in finished weeks ÷ days in the whole goal. If you have saved at least that, you are on track. In week 1 you are never behind. | $500 × 7 ÷ 91 = $38.46. You have $10.00, so **$28.46 behind** |
| **Spending a quarter less** | Only for everyday spending (food, shopping, gas…). Never for rent, bills, insurance, debt or school. | $360.56 ÷ 4 = **$90.14** |
| **Compared with last month** | Only when the month is over and the month before is fully covered by your data. | |
| **Left over** | Money in this month − spending this month. Only shown when some money in is logged, because without it the number would just be minus your spending. | $4,907.18 − $3,625.63 = **$1,281.55** |
| **Refunds** | A refund or return takes money off its category for that month, never below $0. It is not counted as a purchase. | Best Buy $89.99 bought, then returned: **$0.00** |
| **Goal date "3 months"** | The same day 3 calendar months later, or that month's last day if it is shorter. | Nov 30 + 3 months = **Feb 28** |

Money is rounded the normal way (half up) using exact decimals, so $0.125 becomes $0.13.

### How statements are read

Drop in any CSV: a bank's export, a card's export, or a list you made yourself. For each file:

| What's in it | What BudgetWise does |
|---|---|
| Bank account or credit card? | Worked out from the file: a Type column, "Payment Thank You" rows and interest charges mean a card; paychecks, a running balance and rent mean a bank. The result says why, and "Not right?" switches it. |
| Card purchases as positive or negative numbers | The card's payments are always the other sign, so they tell which is which. |
| Paying the card from your bank | A transfer, not spending. The card's own "Payment Thank You" is left out, so nothing is counted twice. |
| Moving money between checking and savings | A transfer, not income or spending. |
| A refund or return | Taken off spending in its category. |
| Interest earned | Money in. Interest charged on a card: a cost, under bank fees. |
| The same file twice | Nothing added, and it says so. Overlapping exports add only the new rows. |
| A wrong file (Excel, PDF, contacts list, empty) | Nothing added, and a plain message says what it is. |
| Rows it can't read | Skipped and counted, with the reason, while the rest of the file still goes in. |

Every uploaded file is listed under **Your files** with a remove button that takes back
everything it added.

---

## 5. How it is built

![BudgetWise v2 agent architecture](docs/architecture.png)

_Source: [`docs/architecture.html`](docs/architecture.html) — open it in a browser and take a
screenshot at 1520&times;950 to regenerate it._

> **Note:** the diagram in the repo root (`docs/architecture.png`) is the **M4** app's and does
> not describe v2. The five agents, the Bookkeeper's ten write tools, the MCP tool server and
> ChromaDB are all gone here.

| Job | Done by | Why |
|---|---|---|
| Reading amounts, dates and categories out of a typed sentence | Code (`bw/parse.py`) | Normal sentences broke the AI in testing |
| Saving anything to the database | Checked forms only (`bw/api.py` → `bw/ledger.py`) | You always see and confirm what gets saved |
| Every number on screen (weekly plan, on track, spending totals) | Code (`bw/engine.py`) | Numbers have to be right every time |
| The daily message, chat answers, the spending review | AI (`bw/ai.py`), read-only | This is where an AI actually helps |
| The buttons under an AI answer | Code | So the AI cannot lead you in circles |

### The three agents (OpenAI Agents SDK on NRP, same setup as M4)

- **Coach** writes the daily tip about one fact the code picked. It sees only the goal's name
  and that one fact, so it cannot borrow an unrelated number.
- **Advisor** answers questions in the chat. It reads a fact sheet the code builds (goal,
  this month and last month, what is inside each category, money left over, subscriptions,
  interest), a short list of **insights** the code found (best first), a guide to **how the app
  works** so it never invents a button, and the most relevant of our five budgeting guides
  (CFPB and Penn State Extension). The guide it used is shown under the answer, not in it.
- **Reviewer** turns the code's findings for one month into a short review: one summary line and
  three points. It is saved per month and rewritten if that month's numbers change.

### The safety nets around every AI call

1. An input guardrail runs before the model is called (`bw/guardrails.py`, copied unchanged from M4).
2. The answer has to come back in a fixed shape, which code checks.
3. Every dollar amount in the answer must exist in the data. One retry, then an answer worked
   out by code from the same facts (never a dead-end error).
4. There is a timeout. If the model is slow, the calculated text is shown.
5. A question at the end of an AI answer is removed, and all amounts are rewritten as $0.00 style.
6. Keyboard mashing ("eflbrifvqbifbavi") never reaches the model: code answers "I didn't catch
   that" with two example questions.

---

## 6. The daily message

Once a day, **code** decides which message you get:

- If nothing was logged for yesterday, it asks once: *"Did you spend anything yesterday?"* with
  buttons (Yes, log it / Nothing yesterday / Skip).
- Otherwise it shows today's coaching. The code picks the most important fact that has not been
  used in the last 3 days, and the AI writes it up. It is written once a day and kept, unless the
  fact stops being true (for example you make your first deposit), in which case it is rewritten.

---

## 7. Tests

```powershell
..\venv\Scripts\python.exe -m pytest -q tests
```

You should see **151 passed**. The tests cover:

- the exact sentences that failed in testing (`test_parse.py`)
- the money maths: weekly plan, on track / behind, month totals, rounding — every expected
  answer worked out by hand (`test_engine.py`)
- CSV import (`test_import.py`): the four statements from our 30 Nov test run in
  `tests/fixtures/` with every November number worked out by hand, a long list of messy and
  homemade files, files that aren't statements at all, and 400 randomly damaged files that must
  either import or give a plain message
- the API checks, the daily message, undo (`test_api.py`)
- the AI safety nets, using a fake model so no network is used (`test_ai.py`)
- the developer log: off by default, and prompts never leak into the app (`test_devlog.py`)
- saving a test run and starting fresh (`test_archive.py`)

---

## 8. Developer log (for working out why the AI said something)

Off unless you turn it on. When it is on, **every AI turn and everything you do** is written to
one file, so a whole test session can be read back afterwards.

Two ways to turn it on. Either add this line to a `.env` file (this folder's, or the M4 one in
the repo root), which stays on until you change it:

```
BUDGETWISE_DEVLOG=1
```

Or set it for a single run, which is gone as soon as you close the window:

```powershell
$env:BUDGETWISE_DEVLOG = "1"
..\venv\Scripts\python.exe run.py
```

Either way it prints `Developer log: on` when it starts, and writes `logs/dev_turns.jsonl`,
one line per turn:

| In the line | What it tells you |
|---|---|
| `you_typed` | exactly what you typed |
| `intent`, `code_read` | how plain code read it, before any AI was involved |
| `model_calls` | each call to the model: the **whole prompt sent**, the **raw reply**, and how long it took |
| `rejected` | the checks turned that reply down, and why (for example, an amount that is not in your data) |
| `accepted` | the reply that passed the checks |
| `you_saw` | the final text that appeared on screen |
| `buttons`, `source`, `seconds` | the buttons offered, where the answer came from, and the total time |

So when the coach says something odd, the line shows whether the model made it up, whether the
grounding check caught it, and what you were shown instead.

Chat turns that never reach the model (a typed purchase, "can I afford", a blocked message) are
logged too, with no `model_calls`.

Everything else you do is one line with `"kind": "action"`: creating or changing the goal,
what you typed in the What's new box **and what code understood**, saving, deleting, undo, every
upload (how the file was read and what was added or left out), removing a file, starting fresh,
and anything the app **refused** with the reason it gave (`"action": "refused"`).

To stop logging, set it back to `0` (or remove the line) if you put it in `.env`, or just close
that PowerShell window if you set it there. To clear the log, delete the `logs` folder.

The file holds your own numbers and the prompts built from them, so it is **git-ignored**. The
prompts are never sent to the browser and never stored in the database; they only go in this file.

---

## 9. Starting fresh between tests, and keeping every run

The app is tested over and over. Each time it is cleared, the run that just happened is worth
keeping: what was entered, what the AI said, and whether the checks accepted it. Saved side by
side, the runs show whether the app is getting better.

### One command

Stop the app, then:

```powershell
..\venv\Scripts\python.exe reset.py --note "panel test 1"
```

It saves the run, then empties the app, so the next `run.py` opens at the setup screens.

| Command | What it does |
|---|---|
| `python reset.py` | save this run, then empty the app |
| `python reset.py --note "panel test 1"` | the same, with a label on the saved folder |
| `python reset.py --keep` | save a copy but leave the app as it is |
| `python reset.py --list` | print every saved run, oldest first |

### Or from inside the app

Add this to your `.env` file:

```
BUDGETWISE_DEVTOOLS=1
```

A **Testing tools** card then appears at the bottom of the **You** tab, with a box for a label
and two buttons: *Save and start fresh*, and *Save a copy only*. It also lists the runs saved
so far with how the AI did in each. Without that line the card is not there and its endpoints
return 404, so the panel never sees it.

Nothing is ever lost by accident: **Delete all my data** saves a copy first too. A run with
nothing in it is not saved, so resetting an empty app leaves no empty folder behind.

### What is saved

```
testing/
  README.md                        one row per run, oldest first
  01_2026-11-30_0933_panel-test-1/
    budgetwise.db                  the database exactly as it was
    dev_turns.jsonl                every turn, with the prompts and replies
    summary.md                     the same numbers written out to read
    summary.json                   the same numbers for a program to read
```

To open an old run, point the app at its database instead of the live one:

```powershell
$env:BUDGETWISE_DB = "testing\01_2026-11-30_0933_panel-test-1\budgetwise.db"
..\venv\Scripts\python.exe run.py
```

### What to look at to see if it is getting better

`testing/README.md` has a row per run. Three columns matter:

| Column | What it means | Which way is better |
|---|---|---|
| **Fell back** | the AI was asked, but its answer was not used, so the calculated text was shown | lower |
| **Amounts turned down** | model calls rejected for writing a dollar amount that was not in the facts | lower |
| **Gave up** | turned down twice in a row | should be 0 |

A number above 0 in the first two columns does **not** mean a wrong number reached the screen.
It means the grounding check caught one before it did, which is the check doing its job. The
figures on screen come from `engine.py` either way.

The AI columns are only filled when the developer log was on for that run, so turn it on
(section 8) before a test you want to measure.

Saved runs hold your own numbers, so `testing/` is **git-ignored**.

---

## 10. Folder map

```
run.py              starts the app
bw/api.py           the web API and the daily-message rules
bw/engine.py        all the money maths: goal, weekly plan, on track, month totals
bw/ledger.py        every write to the database, including CSV import
bw/parse.py         reads typed sentences into pre-filled forms (no AI)
bw/ai.py            the Coach, Advisor and Reviewer agents and their safety nets
bw/db.py            the SQLite database
bw/sample.py        Maya, the sample person
bw/devlog.py        the developer log (off unless you turn it on)
bw/archive.py       saving a test run and starting fresh
reset.py            the one command that saves a run and empties the app
docs/               the architecture diagram and the HTML it is made from
bw/guardrails.py    copied unchanged from the M4 app
bw/importer.py      reads any CSV: finds the columns, dates, amounts and signs, row by row
bw/categories.py    categories and merchant rules from the M4 app, plus chat keywords
bw/knowledge.py     keyword search over the five budgeting guides in knowledge/
web/                the React app (same stack and design as M4)
web/dist/           the built app, committed so it runs without Node
samples/            a bank CSV and a credit-card CSV for trying uploads
tests/fixtures/     the four statements from the 30 Nov test run (checking, savings, two cards)
tests/              73 tests
data/               your own data, made on first run and never committed
logs/               the developer log, when it is on. Never committed
```

To change the web app:

```powershell
cd web
npm install
npm run build
```

---

## 11. Notes for the team

- **Your data never goes to git.** The app keeps everything in `data/budgetwise.db`, which is
  ignored. Nothing leaves your computer except the short summary the AI coach reads.
- **This folder has its own `.gitignore`.** It is there for one important reason: the repo's root
  `.gitignore` has a general `dist/` rule (meant for Python packaging), and that rule would have
  hidden `web/dist` — the built web app. Without it, anyone who cloned this branch would get a
  blank page unless they installed Node and built it themselves. The local rule puts `web/dist`
  back, and also ignores the database, `node_modules` and any real `.env`. The root `.gitignore`
  was not changed.
- **Not built yet:** real-time local prices and store suggestions, more than one active goal at a
  time (finished goals are kept as history), and reminders outside the app.
