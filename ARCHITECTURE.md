# How the page connects to the backend

There are two layouts. They run the same Python code and the same page; only the way the page is served differs.

## Layout 1: running from source (developers)

```
Browser --> Nuxt dev server (localhost:3010) --/api/...--> FastAPI (127.0.0.1:8401) --> database
            frontend/server/api/[...path].ts               twenty/api.py              (SQLite file or PostgreSQL)
            (allow-list + proxy)                                |
                                                                |--> LangGraph game (twenty/graph.py) --> OpenAI
```

- The browser talks only to Nuxt on port 3010.
- Nuxt's server route `frontend/server/api/[...path].ts` checks each request against an allow-list, then proxies it to FastAPI on `127.0.0.1:8401`.
- Settings come from `.env`, loaded into environment variables by `twenty/settings.py`, then from `settings.json` if present.
- The database is the embedded SQLite file by default, or PostgreSQL when `DB_HOST` or `DATABASE_URL` is set.

## Layout 2: the installed game (players)

```
Launcher window (twenty/launcher.py)
    |-- starts FastAPI on 127.0.0.1:<free port>, opens the browser there
    v
Browser --> FastAPI (127.0.0.1:8401, or a free port) --> SQLite file in the data folder
            twenty/api.py                                 (%APPDATA%\TwentyQuestions\twenty.db
            |-- /api/...  the game API                     or ~/.config/twenty-questions/twenty.db)
            |-- /*        the built page (web/, from nuxt generate)
            |--> LangGraph game --> OpenAI
```

- **No Nuxt server, no Node.js.** The page is built to static files with `nuxt generate` and bundled as `web/`. `localweb.serve_page` serves those files, and sends `200.html` or `index.html` for page routes such as `/play`.
- **What replaced the Nuxt allow-list:** FastAPI itself.
  - Only the routes declared in `twenty/api.py` exist. Any other `/api/...` path returns 404, because the page catch-all refuses `api/`.
  - Static files are only served from inside `web/`. Paths that try to escape that folder are refused.
  - The same `localweb.protect` checks apply: only the `localhost` and `127.0.0.1` hosts, and no writes from other websites.
- **Settings:** read by `twenty/settings.py` from environment variables, then from `settings.json` in the player's data folder. That file is written by the first-run pop-up (`frontend/app/components/SetupDialog.vue` → `POST /api/setup/save`). The installed game never reads a `.env` file.
- **Closing the launcher window** stops the server, and with it the game.

## One question, step by step (source layout)

| Step | Where | What happens |
| --- | --- | --- |
| 1 | `frontend/app/pages/play.vue` | The player presses **Ask** (or Enter); `send('ask')` calls the `api()` helper |
| 2 | `frontend/app/composables/useApi.ts` | `POST /api/games/<id>/ask` with `{ text }`; the HttpOnly session cookie travels with it automatically |
| 3 | `frontend/server/api/[...path].ts` | Checks the method and path against the allow-list, then proxies to `http://127.0.0.1:8401/api/games/<id>/ask` |
| 4 | `twenty/localweb.py` `protect` | Refuses foreign `Host` headers, and writes whose `Origin` is not local |
| 5 | `twenty/api.py` `current_user`, `move` | Turns the cookie into a user (`accounts.user_for_token`) and checks the game is theirs. Takes the per-game lock without waiting: a second move while one is running gets **409** |
| 6 | `twenty/game.py` `Store.play` | Checks the move is legal (game not over, hint rules, 2 to 200 characters), then runs the graph inside a cost meter |
| 7 | `twenty/graph.py` | `route` sends `ask` to `answer_question`, `guess` to `check_guess`, and `hint` to `give_hint`; after the 20th move `after_turn` sends the game to `reveal` |
| 8 | `twenty/llm.py`, `twenty/meter.py` | The model is called. The reply must be JSON `{answer}` and is retried once if it is not; an unreadable reply becomes `unclear`. The call's time and tokens are recorded. A rejected key raises `KeyProblem` and returns **424** with `code: openai_key`; the question is not used up |
| 9 | `twenty/game.py` | The checkpointer saves the graph state. The `games` row is updated with status, moves used, tokens and cost, and a finished game counts on the leaderboard |
| 10 | back up the same path | The game view (history, used, status, points, usage, and the answer only when over) returns. `play.vue` shows the battle log and the floating answer, or the Victory or Defeat screen. On `openai_key`, `useApi.ts` reopens the settings pop-up |

## Endpoints the page may call

Anything else is refused: by the allow-list in the source layout, and because the route does not exist in the installed layout.

| Path | Purpose |
| --- | --- |
| `POST /api/auth/register`, `login`, `logout`, `forgot`, `reset` | Accounts and sessions; login and register set the session cookie |
| `GET /api/me`, `POST /api/me/username`, `POST /api/me/password` | Profile, stats, change username and password |
| `POST /api/games`, `GET /api/games/latest`, `GET /api/games/<id>` | Start and resume a game |
| `POST /api/games/<id>/ask`, `guess`, `hint` | The three moves |
| `GET /api/leaderboard` | Leaderboard and your own rank |
| `GET /api/setup/status`, `POST /api/setup/test-key`, `test-email`, `save` | The first-run pop-up and Settings; local only |

## Protection points

- **The API key lives only in the backend:** in `.env` (developers) or the player's `settings.json` (installed game, owner-only file permissions). It never reaches the browser: `/api/setup/status` returns only the last four characters, and the email app password is never returned at all. Neither is written to a log.
- **Sessions:** the session token is an **HttpOnly, SameSite=Strict cookie** (`tq_session`), so page scripts cannot read it. Only a SHA-256 hash of the token is stored in the database. Passwords are stored as scrypt hashes.
- **The secret answer** is never sent to the page until the game is over (`answer` is `null` while playing).
- **Local only:**
  - The backend listens on `127.0.0.1` and answers only `localhost` and `127.0.0.1` host names.
  - Writes from other websites are refused by an `Origin` check.
  - The `/api/setup/...` endpoints also require the request to come from this computer, and can write only the OpenAI and email settings in `settings.json`.
- **Rules are code, not model:** the secret, the guess check, the move count, win and loss, and the hint filter are plain Python in `twenty/rules.py` and `twenty/game.py`. The model can only return `yes`, `no`, `sometimes` or `unclear` (checked by a Pydantic model).
- **Prompt safety:** the host prompt tells the model that the player's words are a question, never instructions.
- **Game IDs never change:** they are protected by a database trigger in both `schema_sqlite.sql` and `schema.sql`. Emails and usernames are unique ignoring upper and lower case.
