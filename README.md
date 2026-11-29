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

**To try a statement upload**, go to Insights and use the two files in `samples/`:
`sample_bank_checking.csv` (choose *Bank account*) and `sample_credit_card.csv` (choose
*Credit card*).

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
| Setup made people pick a pay schedule. That does not fit gig or odd-job work. | There is no pay schedule. Money in is logged when it arrives, and the code works out the pattern by itself (weekly, every 2 weeks, monthly, or "whenever you get work"). |
| Setup asked for an exact bank balance, which people did not know. | Setup asks three things only: what you are saving for, how much and by when (the date is optional), and what you have saved so far. $0 is fine. |
| People wanted to put money in whenever they had it, not follow a plan. | "Add to fund" takes any amount on any day. The suggestions ("$8.13 a day", "$56.88 a week", "30% of every payment") are only suggestions. |
| T05: "December 25th" and "12/25/2026" were rejected. | The code reads both. Every date field also has Today / Yesterday / a calendar. |
| T02: "about 1900" was not understood. | Money boxes understand "about 1900", "$2,678" and "2.5k", and show you what they read. |
| Two purchases in one sentence lost one of them. | "$20 on lunch and $4 on snacks" becomes two rows for you to confirm. |
| The AI invented deadlines and amounts. | Every dollar amount the AI writes is checked against your real data. If it fails twice, you get the calculated text instead. |
| The credit-card question was asked over and over. | "Paid with" is remembered, and the daily check-in is asked at most once a day. |
| The AI went in circles and people got stuck. | The AI is not allowed to ask questions back, and the buttons under its answers are chosen by code. |
| AI timeouts blocked the whole app. | Nothing waits on the AI. If it is slow or off, the calculated text appears and everything keeps working. |
| People wanted their real spending from the bank, not typing. | Bank and credit-card CSV upload. Re-uploading the same file adds nothing, card payments are not counted twice, and purchases you already typed are matched instead of duplicated. |

---

## 4. The screens

| Screen | What it does |
|---|---|
| **Home** | The goal card: saved so far, progress, your goal date, and the date you will actually reach it at your current pace. Then today's coaching, ways to get there, one box for typing anything, this week, what stands out, and recent entries. |
| **Activity** | Everything you logged, with search, filters, delete and undo. |
| **Insights** | The AI spending review, where your money went, "What if I cut back?" (shows how many days sooner you reach the goal), a day-by-day chart, top places, repeating charges, your money-in pattern, and CSV upload. |
| **Coach** | Chat. If you type spending, income or a deposit, you get a card to confirm. "Can I afford…" is answered by code, with the effect on your goal. Real questions go to the AI. |
| **You** | Edit or close your goal, see the patterns the app learned, change settings, and delete your data. |

The design uses the same colours, fonts and header as the M4 app. Dark mode and phone layouts work.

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
| Every number on screen (pace, goal date, options, insights) | Code (`bw/engine.py`) | Numbers have to be right every time |
| The daily message, chat answers, the spending review | AI (`bw/ai.py`), read-only | This is where an AI actually helps |
| The buttons under an AI answer | Code | So the AI cannot lead you in circles |

### The three agents (OpenAI Agents SDK on NRP, same setup as M4)

- **Coach** writes the daily message about one fact the code picked.
- **Advisor** answers questions in the chat, using your numbers plus our five budgeting guides.
- **Reviewer** turns the findings from an uploaded statement into a short review.

### The safety nets around every AI call

1. An input guardrail runs before the model is called (`bw/guardrails.py`, copied unchanged from M4).
2. The answer has to come back in a fixed shape, which code checks.
3. Every dollar amount in the answer must exist in the data. One retry, then the calculated text.
4. There is a timeout. If the model is slow, the calculated text is shown.
5. A question at the end of an AI answer is removed, and all amounts are rewritten as $0.00 style.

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

You should see **61 passed**. The tests cover:

- the exact sentences that failed in testing (`test_parse.py`)
- the money maths: pace, forecast, options, what-if (`test_engine.py`)
- CSV import: duplicates, card payments, matching what you typed (`test_import.py`)
- the API checks, the daily message, undo (`test_api.py`)
- the AI safety nets, using a fake model so no network is used (`test_ai.py`)
- the developer log: off by default, and prompts never leak into the app (`test_devlog.py`)

---

## 8. Developer log (for working out why the AI said something)

Off unless you turn it on. When it is on, **every turn is written to one file**, so a whole
test session can be read back afterwards.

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

To stop logging, set it back to `0` (or remove the line) if you put it in `.env`, or just close
that PowerShell window if you set it there. To clear the log, delete the `logs` folder.

The file holds your own numbers and the prompts built from them, so it is **git-ignored**. The
prompts are never sent to the browser and never stored in the database; they only go in this file.

---

## 9. Folder map

```
run.py              starts the app
bw/api.py           the web API and the daily-message rules
bw/engine.py        all the money maths and the insights
bw/ledger.py        every write to the database, including CSV import
bw/parse.py         reads typed sentences into pre-filled forms (no AI)
bw/ai.py            the Coach, Advisor and Reviewer agents and their safety nets
bw/db.py            the SQLite database
bw/sample.py        Maya, the sample person
bw/devlog.py        the developer log (off unless you turn it on)
docs/               the architecture diagram and the HTML it is made from
bw/guardrails.py    copied unchanged from the M4 app
bw/importer.py      the bank CSV reader, from the M4 app
bw/categories.py    categories and merchant rules from the M4 app, plus chat keywords
bw/knowledge.py     keyword search over the five budgeting guides in knowledge/
web/                the React app (same stack and design as M4)
web/dist/           the built app, committed so it runs without Node
samples/            a bank CSV and a credit-card CSV for trying uploads
tests/              61 tests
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

## 10. Notes for the team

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
