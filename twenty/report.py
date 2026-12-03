import argparse
import csv
import statistics
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from . import db as database
from . import meter, rules, settings
from .game import Store

QUESTIONS_BEFORE_HINT = [
    "Is it alive?",
    "Is it an animal?",
    "Can you eat it?",
    "Is it bigger than a car?",
    "Is it made by people?",
    "Can you hold it in your hand?",
    "Is it found outdoors?",
    "Does it have legs?",
    "Is it used every day?",
    "Is it in space?",
]
QUESTIONS_AFTER_HINT = [
    "Is it yellow?",
    "Is it very old?",
    "Does it make a sound?",
    "Is it soft?",
    "Does it have wheels?",
    "Is it round?",
    "Does it need electricity?",
    "Is it found in Asia?",
]
PAID_CALLS_PER_GAME = len(QUESTIONS_BEFORE_HINT) + 1 + len(QUESTIONS_AFTER_HINT)


def percentile(values, share):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(share * (len(ordered) - 1))))
    return ordered[index]


def summary(values):
    if not values:
        return {"average": 0.0, "median": 0.0, "p95": 0.0, "max": 0.0}
    return {
        "average": statistics.fmean(values),
        "median": statistics.median(values),
        "p95": percentile(values, 0.95),
        "max": max(values),
    }


def script_for(secret_id):
    moves = [{"action": "ask", "text": text} for text in QUESTIONS_BEFORE_HINT]
    moves.append({"action": "hint"})
    moves += [{"action": "ask", "text": text} for text in QUESTIONS_AFTER_HINT]
    moves.append({"action": "guess", "text": rules.get_secret(secret_id)["name"]})
    return moves


def play_one(store, number):
    secret_id = rules.SECRETS[number % len(rules.SECRETS)]["id"]
    game_id = store.create(secret_id=secret_id)
    move_seconds = []
    with meter.meter() as usage:
        started = time.perf_counter()
        for turn in script_for(secret_id):
            before = time.perf_counter()
            view = store.play(game_id, turn)
            if turn["action"] != "guess":
                move_seconds.append(time.perf_counter() - before)
        total = time.perf_counter() - started
    return {
        "game": number + 1,
        "secret": secret_id,
        "status": view["status"],
        "moves": view["used"],
        "calls": usage.calls,
        "retries": usage.retries,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": usage.cost_usd,
        "game_seconds": total,
        "move_seconds": move_seconds,
        "call_seconds": list(usage.call_seconds),
    }


def money(value, known):
    return f"${value:.6f}" if known else "n/a"


def seconds(value):
    return f"{value:.2f} s"


def write_reports(results, out_dir, model, known, started_at):
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"cost_report_{started_at:%Y%m%d_%H%M%S}"
    csv_path = out_dir / f"{name}.csv"
    md_path = out_dir / f"{name}.md"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["game", "secret", "status", "moves", "calls", "retries", "input_tokens", "output_tokens",
                         "cost_usd", "game_seconds", "average_move_seconds"])
        for row in results:
            writer.writerow([
                row["game"], row["secret"], row["status"], row["moves"], row["calls"], row["retries"],
                row["input_tokens"], row["output_tokens"], f"{row['cost_usd']:.6f}" if known else "n/a",
                f"{row['game_seconds']:.3f}", f"{statistics.fmean(row['move_seconds']):.3f}" if row["move_seconds"] else "0",
            ])
    games = summary([row["game_seconds"] for row in results])
    moves = summary([value for row in results for value in row["move_seconds"]])
    calls = summary([value for row in results for value in row["call_seconds"]])
    cost = summary([row["cost_usd"] for row in results])
    config = settings.llm_settings()
    prices = (
        f"${config['price_input_per_m']} input / ${config['price_output_per_m']} output per million tokens"
        if known else "not set (add OPENAI_PRICE_INPUT_PER_M and OPENAI_PRICE_OUTPUT_PER_M to .env)"
    )
    lines = [
        "# Cost and speed report",
        "",
        f"- Model: `{model}`",
        f"- Date: {started_at:%Y-%m-%d %H:%M}",
        f"- Games: {len(results)} (each: {len(QUESTIONS_BEFORE_HINT) + len(QUESTIONS_AFTER_HINT)} questions, 1 hint, 1 correct guess)",
        f"- Prices: {prices}",
        "",
        "## Latency",
        "",
        "| Measure | Average | Median | 95th percentile | Max |",
        "| --- | --- | --- | --- | --- |",
        f"| Game (20 moves) | {seconds(games['average'])} | {seconds(games['median'])} | {seconds(games['p95'])} | {seconds(games['max'])} |",
        f"| Model move | {seconds(moves['average'])} | {seconds(moves['median'])} | {seconds(moves['p95'])} | {seconds(moves['max'])} |",
        f"| Model call | {seconds(calls['average'])} | {seconds(calls['median'])} | {seconds(calls['p95'])} | {seconds(calls['max'])} |",
        "",
        "## Tokens and calls (per game)",
        "",
        "| Measure | Average |",
        "| --- | --- |",
        f"| Model calls | {statistics.fmean(row['calls'] for row in results):.1f} |",
        f"| Input tokens | {statistics.fmean(row['input_tokens'] for row in results):.0f} |",
        f"| Output tokens | {statistics.fmean(row['output_tokens'] for row in results):.0f} |",
        f"| Retries | {statistics.fmean(row['retries'] for row in results):.2f} (total {sum(row['retries'] for row in results)}) |",
        "",
        "## Cost: one game",
        "",
        "| Average | Median | 95th percentile | Most expensive |",
        "| --- | --- | --- | --- |",
        f"| {money(cost['average'], known)} | {money(cost['median'], known)} | {money(cost['p95'], known)} | {money(cost['max'], known)} |",
        "",
        f"100 games: {money(cost['average'] * 100, known)}. 1,000 games: {money(cost['average'] * 1000, known)}.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path, csv_path


def run(runs=20, yes=False, out_dir=None, ask=input, say=print):
    if not 1 <= runs <= 100:
        raise SystemExit("--runs must be between 1 and 100.")
    config = settings.llm_settings()
    if settings.is_fake():
        raise SystemExit("Set OPENAI_API_KEY in .env first. The report plays against your real model.")
    known = settings.prices_known()
    calls = runs * PAID_CALLS_PER_GAME
    say(f"Model: {config['model']}. About to play {runs} games = about {calls} paid model calls.")
    if not known:
        say("Prices are not set, so the cost table will say n/a.")
    if not yes and ask("Continue? (y/n) ").strip().lower() not in ("y", "yes"):
        say("Cancelled.")
        return None
    started_at = datetime.now()
    results = []
    with tempfile.TemporaryDirectory(prefix="twenty-report-") as folder:
        db = database.Database(f"sqlite:///{Path(folder, 'report.db').as_posix()}")
        try:
            store = Store(db)
            for number in range(runs):
                row = play_one(store, number)
                results.append(row)
                say(f"Game {number + 1}/{runs}: {row['calls']} calls, {row['game_seconds']:.1f} s, "
                    f"{money(row['cost_usd'], known)}")
        finally:
            db.close()
    md_path, csv_path = write_reports(results, Path(out_dir or Path.cwd() / "reports"), config["model"], known, started_at)
    say(f"Saved {md_path} and {csv_path}")
    return md_path, csv_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Play scripted games against the real model and report cost and speed.")
    parser.add_argument("--runs", type=int, default=20, help="number of games, 1 to 100 (default 20)")
    parser.add_argument("--yes", action="store_true", help="do not ask before spending money")
    args = parser.parse_args(argv)
    run(args.runs, args.yes)


if __name__ == "__main__":
    main(sys.argv[1:])
