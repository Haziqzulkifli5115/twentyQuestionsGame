# Twenty Questions

A guessing game with a Python backend (FastAPI, LangGraph, PostgreSQL) and a Nuxt 4 frontend.

## What you need

- Python 3.12 or newer (your conda environment `game` works)
- Node.js 20 or newer (22 LTS recommended), from https://nodejs.org
- PostgreSQL 14 or newer, from https://www.postgresql.org/download/ (the Windows installer includes pgAdmin)

## 1. Create the database (first time only)

During the PostgreSQL install you choose a password for the `postgres` user. Remember it.

Then create an empty database called `twenty_questions`, either in pgAdmin (right-click **Databases → Create → Database…**) or in a terminal:

```
psql -U postgres -c "CREATE DATABASE twenty_questions;"
```

The game creates its own tables the first time it starts.

## 2. Make your .env (first time only)

Copy `.env.example` to `.env` and fill it in:

```dotenv
OPENAI_MODEL=gpt-6-luna
OPENAI_API_KEY=


# LLM Costing
OPENAI_PRICE_INPUT_PER_M=0.10
OPENAI_PRICE_OUTPUT_PER_M=0.50


# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=twenty_questions
DB_USER=postgres
DB_PASSWORD=
```

- Put your PostgreSQL password after `DB_PASSWORD=`. Special characters such as `@` or `#` are fine.
- If you prefer one line, `DATABASE_URL=postgresql://user:password@host:port/name` also works and takes priority over the `DB_` settings.
- Leave `OPENAI_API_KEY` empty to play in free practice mode (no AI, no cost).
- With a key, every AI call is priced with the two `PRICE` settings (US dollars per million tokens).
- Never share `.env` or commit it. It is already in `.gitignore`.

## 3. Run it

You need two terminals, both started in the `twenty_questions` folder.

**Terminal 1: backend**

```
conda activate game
python -m pip install -r requirements.txt
python main.py
```

Leave it running. The API listens on http://127.0.0.1:8401.

**Terminal 2: frontend**

```
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Create an account and play.

You only need `pip install` and `npm install` the first time.

## Tests and the terminal game

```
python -m pytest -q tests
python play.py
```

The tests need PostgreSQL running. Each test creates its own temporary schema in your database and drops it afterwards, so your real accounts and games are never touched.
To use a separate database for tests, add `TEST_DATABASE_URL=...` to `.env`.

## AI cost tracking

- Each AI call prints its tokens and cost in the backend terminal, for example `[llm] 412 input + 3 output tokens = $0.000043`.
- Each game saves its total input tokens, output tokens and cost in the `games` table.
- The game screen shows the cost of the current game, and the profile page shows your total.

## Forgot password without email

With no email server set up, the reset link is printed in the backend terminal (Terminal 1). Copy it into your browser.
To send real emails, fill in the optional `SMTP_` settings in `.env`.

## Database schema

`schema.sql` holds the game's tables. The backend runs it every time it starts (`db.py` reads it), so the tables are always up to date and you never have to run it yourself.

To create the tables by hand, for example to inspect them before the first start:

```
psql -U postgres -d twenty_questions -f schema.sql
```

LangGraph's own tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) are not in `schema.sql`. LangGraph creates and upgrades them itself when the backend starts.

## Where things are saved (PostgreSQL)

| Table | Holds |
| --- | --- |
| `users` | email, username, unique in-game ID, password hash |
| `sessions` | login sessions (hashed tokens, 7 days) |
| `password_resets` | reset links (hashed tokens, 30 minutes, single use) |
| `games` | owner, secret, status, questions used, tokens and cost |
| `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` | LangGraph state for every game: each question and answer |

Unfinished games carry on after a restart.

## How it fits together

| Part | Files |
| --- | --- |
| Game rules (plain Python) | `rules.py` |
| AI host, practice host, cost tracking | `llm.py`, `practice.py`, `models.py` |
| LangGraph game graph | `graph.py` |
| Saved games and leaderboard | `game.py` (PostgresSaver checkpointer + `games` table) |
| Accounts, passwords, sessions, in-game IDs | `auth.py`, `db.py`, `mailer.py` |
| Settings from `.env` | `settings.py` |
| Web API | `main.py`, `localweb.py` |
| Frontend | `frontend/app/` (pages, components, composables) |

The browser only talks to the Nuxt server. Nuxt forwards every `/api/...` request to the backend on port 8401.

## Scoring

A win is worth 21 minus the questions used: a first-try win scores 20, a win on the 20th question scores 1. A loss scores 0.
The leaderboard ranks by points, then wins, then best (fewest questions) solve.

## If something goes wrong

| Problem | Try this |
| --- | --- |
| `connection refused` or `password authentication failed` | Check PostgreSQL is running and `DB_PASSWORD` in `.env` is right. |
| `database "twenty_questions" does not exist` | Do step 1 again. |
| The page says it cannot reach the game server | Start `python main.py` in Terminal 1. |
| Odd AI answers | Empty `OPENAI_API_KEY` to switch back to practice mode and run the tests. |
