import threading
import uuid

from langgraph.checkpoint.postgres import PostgresSaver

import graph
import llm
import rules

ACTIONS = ("ask", "guess", "hint")

LEADERBOARD_SQL = """
WITH totals AS (
    SELECT u.id AS user_id, u.username, u.in_game_id, u.created_at,
           COALESCE(SUM(CASE WHEN g.status = 'won' THEN %(top)s::int - g.used ELSE 0 END), 0)::int AS points,
           COUNT(*) FILTER (WHERE g.status = 'won')::int AS wins,
           COUNT(*) FILTER (WHERE g.status IN ('won', 'lost'))::int AS played,
           MIN(g.used) FILTER (WHERE g.status = 'won') AS best
    FROM users u
    JOIN games g ON g.user_id = u.id
    GROUP BY u.id
)
SELECT * FROM totals
WHERE played > 0
ORDER BY points DESC, wins DESC, best ASC NULLS LAST, created_at ASC
"""

USAGE_SQL = """
SELECT COALESCE(SUM(input_tokens), 0)::bigint AS input_tokens,
       COALESCE(SUM(output_tokens), 0)::bigint AS output_tokens,
       COALESCE(SUM(cost_usd), 0)::float AS cost_usd
FROM games WHERE user_id = %s
"""


def points_for(status, used):
    return rules.MAX_QUESTIONS + 1 - used if status == "won" else 0


def usage_of(row):
    return {
        "input_tokens": int(row["input_tokens"]),
        "output_tokens": int(row["output_tokens"]),
        "cost_usd": round(float(row["cost_usd"]), 6),
    }


class Store:
    def __init__(self, db):
        self.db = db
        saver = PostgresSaver(db.saver_pool)
        saver.setup()
        self.graph = graph.build_graph(saver)
        self.locks = {}
        self.guard = threading.Lock()

    def create(self, user_id=None, secret_id=None):
        secret_id = secret_id or rules.pick_secret()
        rules.get_secret(secret_id)
        game_id = uuid.uuid4().hex
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO games (id, user_id, secret_id) VALUES (%s, %s, %s)",
                (game_id, user_id, secret_id),
            )
        return game_id

    def row(self, game_id):
        with self.db.connect() as conn:
            found = conn.execute("SELECT * FROM games WHERE id = %s", (game_id,)).fetchone()
        if found is None:
            raise KeyError(game_id)
        return found

    def exists(self, game_id):
        try:
            self.row(game_id)
            return True
        except KeyError:
            return False

    def owner(self, game_id):
        return self.row(game_id)["user_id"]

    def latest(self, user_id=None):
        with self.db.connect() as conn:
            found = conn.execute(
                "SELECT id FROM games WHERE user_id IS NOT DISTINCT FROM %s::bigint ORDER BY seq DESC LIMIT 1",
                (user_id,),
            ).fetchone()
        return found["id"] if found else None

    def lock(self, game_id):
        with self.guard:
            return self.locks.setdefault(game_id, threading.RLock())

    def config(self, game_id):
        return {"configurable": {"thread_id": game_id}}

    def state(self, game_id):
        return self.graph.get_state(self.config(game_id)).values or {}

    def check(self, game_id, turn):
        self.row(game_id)
        values = self.state(game_id)
        action = (turn or {}).get("action")
        if values.get("status") in ("won", "lost"):
            raise rules.BadMove("The game is over. Start a new game.")
        if action not in ACTIONS:
            raise rules.BadMove("A move must be ask, guess or hint.")
        if action == "hint":
            if values.get("hinted"):
                raise rules.BadMove("You have already used your hint.")
            if values.get("used", 0) < rules.HINT_AFTER:
                raise rules.BadMove(f"The hint unlocks after {rules.HINT_AFTER} questions.")
            return {"action": "hint"}
        return {"action": action, "text": rules.clean_line(turn.get("text", ""))}

    def play(self, game_id, turn):
        with self.lock(game_id):
            turn = self.check(game_id, turn)
            with llm.meter() as usage:
                self.graph.invoke(
                    {"turn": turn, "secret_id": self.row(game_id)["secret_id"]},
                    self.config(game_id),
                )
            values = self.state(game_id)
            status = values.get("status", "playing")
            with self.db.connect() as conn:
                conn.execute(
                    """
                    UPDATE games
                    SET status = %s, used = %s,
                        finished_at = CASE WHEN %s::text = 'playing' THEN NULL ELSE now() END,
                        input_tokens = input_tokens + %s,
                        output_tokens = output_tokens + %s,
                        cost_usd = cost_usd + %s
                    WHERE id = %s
                    """,
                    (status, values.get("used", 0), status, usage.input_tokens, usage.output_tokens,
                     usage.cost_usd, game_id),
                )
            return self.view(game_id)

    def view(self, game_id):
        row = self.row(game_id)
        secret = rules.get_secret(row["secret_id"])
        values = self.state(game_id)
        used = values.get("used", 0)
        hinted = values.get("hinted", False)
        status = values.get("status", "playing")
        over = status in ("won", "lost")
        return {
            "id": game_id,
            "category": secret["category"],
            "history": list(values.get("history", [])),
            "used": used,
            "max": rules.MAX_QUESTIONS,
            "left": rules.MAX_QUESTIONS - used,
            "status": status,
            "hint_ready": not over and not hinted and used >= rules.HINT_AFTER,
            "hint_used": hinted,
            "points": points_for(status, used),
            "usage": usage_of(row),
            "answer": secret["name"] if over else None,
        }

    def leaderboard(self, user_id=None, limit=20):
        with self.db.connect() as conn:
            rows = conn.execute(LEADERBOARD_SQL, {"top": rules.MAX_QUESTIONS + 1}).fetchall()
        entries = []
        me = None
        for rank, row in enumerate(rows, start=1):
            entry = {
                "rank": rank,
                "username": row["username"],
                "in_game_id": row["in_game_id"],
                "points": row["points"],
                "wins": row["wins"],
                "played": row["played"],
                "best": row["best"],
                "is_me": row["user_id"] == user_id,
            }
            if entry["is_me"]:
                me = entry
            entries.append(entry)
        return {"entries": entries[:limit], "me": me}

    def stats(self, user_id):
        me = self.leaderboard(user_id)["me"]
        with self.db.connect() as conn:
            usage = usage_of(conn.execute(USAGE_SQL, (user_id,)).fetchone())
        if me is None:
            result = {"rank": None, "points": 0, "wins": 0, "played": 0, "best": None}
        else:
            result = {key: me[key] for key in ("rank", "points", "wins", "played", "best")}
        return {**result, "usage": usage}
