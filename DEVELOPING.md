# Developing Twenty Questions

Players use the installer (see [README.md](README.md)). This page is for developers who continue the work or join as collaborators.

## Getting the code

- **Collaborator:** the owner adds you under **Settings → Collaborators**, and you accept the invitation. Then:
  ```
  git clone https://github.com/Haziqzulkifli5115/twentyQuestionsGame.git
  ```
- **Outside contributor:** fork the repository on GitHub, clone your fork, and open a pull request to the original.

## Run it from source

You need Python 3.12, Node.js 22 LTS (20 or newer works), and PostgreSQL only if you want to use it instead of the embedded SQLite file. Run every command inside the project folder. The game needs two terminal windows.

1. Copy the settings template and fill in your key. **Never share or commit this file.**

   | Windows (PowerShell) | Linux |
   | --- | --- |
   | `Copy-Item .env.example .env` | `cp .env.example .env` |

   Set `OPENAI_API_KEY=` and `OPENAI_MODEL=` (for example `gpt-6-luna`), plus the two prices for the cost report.

2. **Database.** Leave every `DB_` setting and `DATABASE_URL` empty to use the embedded SQLite file in your data folder (the same one the installed game uses). To use PostgreSQL instead, create an empty database called `twenty_questions` and fill in `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` (or one `DATABASE_URL`). The tables are created on start from `twenty/schema.sql` (PostgreSQL) or `twenty/schema_sqlite.sql` (SQLite).

3. Install the backend once:

   | Windows (PowerShell) | Linux |
   | --- | --- |
   | `py -3.12 -m venv .venv` | `python3.12 -m venv .venv` |
   | `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |

4. **Terminal 1:** start the backend (port 8401).

   | Windows (PowerShell) | Linux |
   | --- | --- |
   | `.\.venv\Scripts\python.exe -m twenty.api` | `.venv/bin/python -m twenty.api` |

5. **Terminal 2:** start the page (`npm install` the first time).
   ```
   cd frontend
   npm install
   npm run dev
   ```

6. Open **http://localhost:3010**.

Also available: the terminal version of the game, `python -m twenty.play`, and the desktop launcher used by the installer, `python -m twenty.launcher`.

### Settings: one loader for everyone

`twenty/settings.py` reads each setting in this order:

1. **Environment variables.** When running from source, `.env` in the project folder is loaded into the environment first.
2. **`settings.json`** in the data folder (`%APPDATA%\TwentyQuestions\` on Windows, `~/.config/twenty-questions/` on Linux). The first-run pop-up writes this file. It holds only the OpenAI and email settings, and it is readable only by its owner.

A setting in `.env` wins over the pop-up. If your `.env` has `OPENAI_API_KEY`, the pop-up shows "The key comes from your developer .env file". Set `TWENTY_DATA_DIR` to use a different data folder.

## Tests

| Windows (PowerShell) | Linux |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q` | `.venv/bin/python -m pytest -q` |

The tests use a stand-in model, so they cost nothing and make no OpenAI calls. They run against SQLite in a temporary folder. To also run every database test against PostgreSQL, set `TEST_DATABASE_URL` in your environment (each run uses a temporary schema and drops it). All tests must pass before you open a pull request.

## Build the installers

Each installer is built **on its own operating system**: PyInstaller does not cross-compile. The build steps live in `installer/`.

| Part | Tool | File |
| --- | --- | --- |
| Python runtime and all libraries | PyInstaller | `installer/twenty.spec` |
| Web page (static files) | `nuxt generate` | `frontend/.output/public`, bundled as `web/` |
| Windows installer | Inno Setup 6 | `installer/windows/TwentyQuestions.iss` |
| Linux AppImage and `.deb` | `appimagetool`, `dpkg-deb` | `installer/build_linux.sh`, `installer/linux/` |
| Launcher window | tkinter | `twenty/launcher.py`, entry `installer/launch.py` |

**By hand on Windows** (needs Python 3.12, Node.js and [Inno Setup 6](https://jrsoftware.org/isdl.php)):
```
.\installer\build_windows.ps1 -Version 1.0.0
```
Result: `dist\TwentyQuestions-Setup-1.0.0.exe`.

**By hand on Linux** (Ubuntu 22.04: `sudo apt install libtk8.6 desktop-file-utils`):
```
bash installer/build_linux.sh 1.0.0
```
Result: `dist/TwentyQuestions-1.0.0.AppImage` and `dist/twenty-questions_1.0.0_amd64.deb`.

Both scripts stop if the installer contains anything that looks like an API key. The installer contains no `.env`, no key, no tests, no `reports/` and no developer database. The PostgreSQL driver is left out, because the installed game always uses the embedded SQLite file.

**With GitHub Actions:** `.github/workflows/release.yml` runs the tests, builds on a Windows runner and an Ubuntu 22.04 runner, and attaches all three files to a GitHub Release. Start it by pushing a version tag:
```
git tag v1.0.0
git push origin v1.0.0
```

Test the result on a **clean machine** (no Python, Node.js or Docker) before you announce it. See section 7 of the submission guide.

## Cost and speed report

`python -m twenty.report --runs 20` plays 20 scripted games against your real model (18 questions, 1 hint and 1 correct guess: 19 paid calls per game). It asks before spending money (`--yes` skips the question). It writes `reports/cost_report_<date>_<time>.md` and `.csv`. Copy both into `submission/` as `cost_report.md` and `cost_report.csv`.

## Working rules

1. Never work on `main`: `git switch -c feature/<short-name>`, commit small, push the branch, open a pull request.
2. Never commit `.env`, `reports/`, `node_modules/`, `build/`, `dist/`, installer files or a key. Before you push, both of these must print nothing:
   ```
   git ls-files | Select-String -Pattern '(^|/)\.env$'
   git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
   ```
   (Linux: `git ls-files | grep -E '(^|/)\.env$'` and the same `git grep` line.)
3. A pull request says what changed and how you checked it. Another team member reviews it before it is merged.
4. New settings go in `.env.example` with an empty value. The real value stays in your own `.env`, or in the player's `settings.json` for the installed game.
5. If you change an endpoint, a port or the allow-list, update [ARCHITECTURE.md](ARCHITECTURE.md) in the same pull request.

## Where things live

| To change | Edit |
| --- | --- |
| The secrets, their facts, the 20-question and hint rules | `twenty/rules.py` |
| The host's prompts and the game flow (ask, guess, hint, out of questions) | `twenty/graph.py` |
| Which model is called, key errors, and how calls are timed and counted | `twenty/llm.py`, `twenty/meter.py` |
| Saving games, the leaderboard and points | `twenty/game.py` |
| Accounts, sessions, Game IDs, password reset | `twenty/accounts.py`, `twenty/mailer.py` |
| Database connection and tables | `twenty/db.py`, `twenty/schema_sqlite.sql`, `twenty/schema.sql` |
| The first-run pop-up and the settings file | `twenty/settings.py`, the `/api/setup/...` endpoints in `twenty/api.py`, `frontend/app/components/SetupDialog.vue` |
| A web endpoint | `twenty/api.py`, then allow its path in `frontend/server/api/[...path].ts` |
| The arena screen, the Victory and Defeat screens | `frontend/app/pages/play.vue`, `frontend/app/components/EndOverlay.vue` |
| Leaderboard, profile, tiers | `frontend/app/pages/leaderboard.vue`, `profile.vue`, `frontend/app/utils/tiers.ts` |
| The desktop launcher window | `twenty/launcher.py` |
| Installer scripts and the release workflow | `installer/`, `.github/workflows/release.yml` |
| Page styles | `frontend/app/assets/css/main.css` |
