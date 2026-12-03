from . import db as database
from . import rules, settings
from .game import Store


def to_turn(line):
    line = line.strip()
    low = line.lower()
    if low == "hint":
        return {"action": "hint"}
    if low == "guess" or low.startswith("guess "):
        return {"action": "guess", "text": line[5:].strip()}
    return {"action": "ask", "text": line}


def describe(entry):
    if entry["kind"] == "ask":
        return f"  You asked: {entry['text']}\n  Host: {entry['reply']}"
    if entry["kind"] == "guess":
        return f"  You guessed: {entry['text']}\n  Host: {entry['reply']}"
    if entry["kind"] == "hint":
        return f"  Hint: {entry['reply']}"
    return f"  {entry['reply']}"


def prompt_for(view):
    extra = " (hint ready)" if view["hint_ready"] else ""
    return f"[{view['used']}/{view['max']} used{extra}] > "


def play_one(store):
    game_id = store.create()
    view = store.view(game_id)
    print()
    print(f"I am thinking of something. Its category is: {view['category']}.")
    print(f"You have {view['max']} questions. Type a yes/no question, 'guess <thing>',")
    print(f"or 'hint' once you have used {rules.HINT_AFTER} questions.")
    seen = 0
    while view["status"] == "playing":
        line = input(prompt_for(view))
        if not line.strip():
            continue
        try:
            view = store.play(game_id, to_turn(line))
        except rules.BadMove as problem:
            print(f"  {problem}")
            continue
        for entry in view["history"][seen:]:
            print(describe(entry))
        seen = len(view["history"])
    if view["status"] == "won":
        print(f"You won with {view['used']} of {view['max']} questions! It was the {view['answer']}.")
    else:
        print(f"You lost. The secret was the {view['answer']}.")


def main():
    db = database.Database(settings.database_url())
    store = Store(db)
    try:
        while True:
            play_one(store)
            again = input("Play again? (y/n) ").strip().lower()
            if not again.startswith("y"):
                break
    except (KeyboardInterrupt, EOFError):
        print()
    db.close()
    print("Thanks for playing. Goodbye!")


if __name__ == "__main__":
    main()
