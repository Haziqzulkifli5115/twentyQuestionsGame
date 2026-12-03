import re
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auth
import db as database
import game
import llm
import mailer
import rules
import settings
from models import Hint, Reply

LOCAL = "http://127.0.0.1:8401"
PASSWORD = "secret123"
TEST_URL = settings.test_database_url()
SAMPLE_ENV = {
    "OPENAI_MODEL": "gpt-6-luna",
    "OPENAI_API_KEY": "",
    "OPENAI_PRICE_INPUT_PER_M": "0.10",
    "OPENAI_PRICE_OUTPUT_PER_M": "0.50",
}


@pytest.fixture(autouse=True)
def practice_mode(monkeypatch):
    monkeypatch.setattr(settings, "_values", dict(SAMPLE_ENV))


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_reset", lambda email, link: sent.append((email, link)))
    return sent


@pytest.fixture
def db():
    try:
        test_db = database.Database(TEST_URL, schema=f"test_{uuid.uuid4().hex[:12]}")
    except Exception as problem:
        where = re.sub(r"//[^@/]*@", "//", TEST_URL)
        pytest.fail(f"Cannot reach PostgreSQL at {where}: {problem}. Start PostgreSQL and check DATABASE_URL in .env.")
    yield test_db
    test_db.drop()


@pytest.fixture
def store(db):
    return game.Store(db)


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    import main

    main.db = db
    main.store = game.Store(db)
    with TestClient(main.app, base_url=LOCAL) as test_client:
        yield test_client, main
    main.db = None
    main.store = None


def ask(store, game_id, text="Is it blue?"):
    return store.play(game_id, {"action": "ask", "text": text})


def signup(test_client, email="sam@example.com", username="sam"):
    response = test_client.post("/api/auth/register", json={"email": email, "username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}, response.json()["user"]


def user_id(db, email):
    with db.connect() as conn:
        return conn.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()["id"]


def finish(store, user, guesses_before_win=0, win=True):
    game_id = store.create(user, "elephant")
    for _ in range(guesses_before_win):
        store.play(game_id, {"action": "guess", "text": "mouse"})
    if win:
        store.play(game_id, {"action": "guess", "text": "elephant"})
    else:
        while store.view(game_id)["status"] == "playing":
            ask(store, game_id)
    return game_id


def test_page_loads_and_foreign_requests_are_refused(client):
    test_client, _ = client
    page = test_client.get("/")
    assert page.status_code == 200
    assert "Twenty Questions" in page.text
    assert test_client.get("/api/leaderboard", headers={"host": "evil.example"}).status_code >= 400
    login = {"email": "a@b.co", "password": PASSWORD}
    assert test_client.post("/api/auth/login", json=login, headers={"origin": "http://evil.example"}).status_code == 403


def test_guess_matching():
    assert rules.is_correct("elephant", "an Elephant!")
    assert rules.is_correct("bicycle", "the bike")
    assert rules.is_correct("penguin", "Penguins")
    assert not rules.is_correct("elephant", "elephant seal")


def test_trunk_question_is_yes(store):
    game_id = store.create(secret_id="elephant")
    view = ask(store, game_id, "Does it have a trunk?")
    assert view["history"][-1] == {"kind": "ask", "text": "Does it have a trunk?", "reply": "yes"}


def test_secret_hidden_while_playing(client):
    test_client, main = client
    headers, _ = signup(test_client)
    game_id = main.store.create(user_id(main.db, "sam@example.com"), "elephant")
    responses = [
        test_client.get(f"/api/games/{game_id}", headers=headers),
        test_client.post(f"/api/games/{game_id}/ask", json={"text": "Does it have a trunk?"}, headers=headers),
        test_client.post(f"/api/games/{game_id}/guess", json={"text": "a mouse"}, headers=headers),
        test_client.get("/api/games/latest", headers=headers),
    ]
    for response in responses:
        assert response.status_code == 200
        assert "elephant" not in response.text.lower()
        assert response.json()["answer"] is None


def test_wrong_guess_costs_and_right_guess_wins(store):
    game_id = store.create(secret_id="elephant")
    view = store.play(game_id, {"action": "guess", "text": "a mouse"})
    assert view["used"] == 1
    assert view["status"] == "playing"
    assert view["history"][-1]["reply"] == "No, that is not it."
    view = store.play(game_id, {"action": "guess", "text": "an Elephant!"})
    assert view["used"] == 2
    assert view["status"] == "won"
    assert view["answer"] == "elephant"
    assert view["points"] == 19


def test_twenty_questions_loses(store, client):
    game_id = store.create(secret_id="elephant")
    for _ in range(rules.MAX_QUESTIONS):
        view = ask(store, game_id)
    assert view["status"] == "lost"
    assert view["answer"] == "elephant"
    assert view["history"][-1]["kind"] == "reveal"
    with pytest.raises(rules.BadMove):
        ask(store, game_id)

    test_client, main = client
    headers, _ = signup(test_client)
    web_id = main.store.create(user_id(main.db, "sam@example.com"), "pizza")
    for _ in range(rules.MAX_QUESTIONS):
        test_client.post(f"/api/games/{web_id}/ask", json={"text": "Is it blue?"}, headers=headers)
    final = test_client.get(f"/api/games/{web_id}", headers=headers).json()
    assert final["status"] == "lost"
    assert final["answer"] == "pizza"
    again = test_client.post(f"/api/games/{web_id}/ask", json={"text": "Is it blue?"}, headers=headers)
    assert again.status_code == 409


def test_hint_rules(store, monkeypatch):
    game_id = store.create(secret_id="elephant")
    with pytest.raises(rules.BadMove):
        store.play(game_id, {"action": "hint"})
    for _ in range(rules.HINT_AFTER):
        view = ask(store, game_id)
    assert view["hint_ready"]
    monkeypatch.setattr(llm, "ask_json", lambda system, user, shape, tries=2: Hint(hint="It is an elephant."))
    view = store.play(game_id, {"action": "hint"})
    hint = view["history"][-1]
    assert hint["kind"] == "hint"
    assert hint["reply"]
    assert not rules.mentions_secret("elephant", hint["reply"])
    assert view["used"] == rules.HINT_AFTER + 1
    assert not view["hint_ready"]
    with pytest.raises(rules.BadMove):
        store.play(game_id, {"action": "hint"})


def test_bad_model_reply_becomes_unclear(store, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda system, user: "I think maybe yes?")
    with pytest.raises(llm.BadReply):
        llm.ask_json("The secret is moon.", "Is it big?", Reply)
    game_id = store.create(secret_id="moon")
    view = ask(store, game_id, "Is it in space?")
    assert view["history"][-1]["reply"] == "unclear"
    assert view["used"] == 1


def test_line_length_is_checked(store, client):
    game_id = store.create(secret_id="moon")
    for text in ("a", "x" * 201):
        with pytest.raises(rules.BadMove):
            ask(store, game_id, text)
    assert store.view(game_id)["used"] == 0
    assert rules.clean_line("x" * 200) == "x" * 200

    test_client, main = client
    headers, _ = signup(test_client)
    web_id = main.store.create(user_id(main.db, "sam@example.com"), "moon")
    assert test_client.post(f"/api/games/{web_id}/ask", json={"text": "a"}, headers=headers).status_code == 409
    long_text = {"text": "x" * 201}
    assert test_client.post(f"/api/games/{web_id}/ask", json=long_text, headers=headers).status_code == 409


def test_register_gives_unique_in_game_ids(db, monkeypatch):
    ids = set()
    for number in range(25):
        user, token = auth.register(db, f"player{number}@example.com", f"player{number}", PASSWORD)
        assert token
        assert user["in_game_id"].startswith("TQ-") and len(user["in_game_id"]) == 9
        ids.add(user["in_game_id"])
    assert len(ids) == 25

    planned = iter(["TQ-AAAAAA", "TQ-AAAAAA", "TQ-BBBBBB"])
    monkeypatch.setattr(auth, "new_in_game_id", lambda: next(planned))
    first, _ = auth.register(db, "first@example.com", "first", PASSWORD)
    second, _ = auth.register(db, "second@example.com", "second", PASSWORD)
    assert first["in_game_id"] == "TQ-AAAAAA"
    assert second["in_game_id"] == "TQ-BBBBBB"


def test_registration_is_validated(db):
    auth.register(db, "sam@example.com", "sam", PASSWORD)
    with pytest.raises(auth.AuthError):
        auth.register(db, "SAM@example.com", "other", PASSWORD)
    for email, username, password in [
        ("not-an-email", "sam2", PASSWORD),
        ("ok@example.com", "x", PASSWORD),
        ("ok@example.com", "bad name!", PASSWORD),
        ("ok@example.com", "sam2", "short1"),
        ("ok@example.com", "sam2", "lettersonly"),
    ]:
        with pytest.raises(auth.AuthError):
            auth.register(db, email, username, password)
    twin, _ = auth.register(db, "twin@example.com", "sam", PASSWORD)
    assert twin["username"] == "sam"


def test_login_and_logout(db):
    auth.register(db, "sam@example.com", "sam", PASSWORD)
    with pytest.raises(auth.AuthError):
        auth.login(db, "sam@example.com", "wrong-pass1")
    with pytest.raises(auth.AuthError):
        auth.login(db, "nobody@example.com", PASSWORD)
    user, token = auth.login(db, " Sam@Example.com ", PASSWORD)
    assert auth.user_for_token(db, token)["email"] == "sam@example.com"
    auth.logout(db, token)
    assert auth.user_for_token(db, token) is None
    assert auth.user_for_token(db, "made-up-token") is None


def test_forgot_and_reset_password(db, outbox):
    _, old_token = auth.register(db, "sam@example.com", "sam", PASSWORD)
    auth.forgot_password(db, "nobody@example.com")
    assert outbox == []
    auth.forgot_password(db, "sam@example.com")
    email, link = outbox[-1]
    assert email == "sam@example.com"
    assert link.startswith(settings.frontend_url() + "/reset-password?token=")
    reset_token = link.split("token=")[1]
    with pytest.raises(auth.AuthError):
        auth.reset_password(db, reset_token, "short")
    auth.reset_password(db, reset_token, "newpass456")
    assert auth.user_for_token(db, old_token) is None
    with pytest.raises(auth.AuthError):
        auth.login(db, "sam@example.com", PASSWORD)
    auth.login(db, "sam@example.com", "newpass456")
    with pytest.raises(auth.AuthError):
        auth.reset_password(db, reset_token, "another789")
    with pytest.raises(auth.AuthError):
        auth.reset_password(db, "made-up-token", "another789")


def test_change_password_and_username(db):
    user, token = auth.register(db, "sam@example.com", "sam", PASSWORD)
    _, other_token = auth.login(db, "sam@example.com", PASSWORD)
    with pytest.raises(auth.AuthError):
        auth.change_password(db, user["id"], "wrong-pass1", "newpass456", keep_token=token)
    with pytest.raises(auth.AuthError):
        auth.change_password(db, user["id"], PASSWORD, PASSWORD, keep_token=token)
    auth.change_password(db, user["id"], PASSWORD, "newpass456", keep_token=token)
    assert auth.user_for_token(db, token) is not None
    assert auth.user_for_token(db, other_token) is None
    auth.login(db, "sam@example.com", "newpass456")

    renamed = auth.set_username(db, user["id"], "Sammy_2")
    assert renamed["username"] == "Sammy_2"
    assert renamed["in_game_id"] == user["in_game_id"]
    with pytest.raises(auth.AuthError):
        auth.set_username(db, user["id"], "no spaces")


def test_game_state_is_saved_in_database(db):
    first = game.Store(db)
    game_id = first.create(secret_id="elephant")
    ask(first, game_id, "Does it have a trunk?")
    first.play(game_id, {"action": "guess", "text": "mouse"})
    restarted = game.Store(db)
    view = restarted.view(game_id)
    assert view["used"] == 2
    assert [entry["kind"] for entry in view["history"]] == ["ask", "guess"]
    assert restarted.latest(None) == game_id
    view = restarted.play(game_id, {"action": "guess", "text": "elephant"})
    assert view["status"] == "won"
    with db.connect() as conn:
        row = conn.execute("SELECT status, used FROM games WHERE id = %s", (game_id,)).fetchone()
    assert (row["status"], row["used"]) == ("won", 3)


def test_leaderboard_order(db, store):
    ace, _ = auth.register(db, "ace@example.com", "ace", PASSWORD)
    bee, _ = auth.register(db, "bee@example.com", "bee", PASSWORD)
    cat, _ = auth.register(db, "cat@example.com", "cat", PASSWORD)
    auth.register(db, "new@example.com", "newbie", PASSWORD)
    finish(store, ace["id"])
    finish(store, bee["id"], guesses_before_win=4)
    finish(store, cat["id"], win=False)
    store.create(cat["id"])
    board = store.leaderboard(bee["id"])
    assert [entry["username"] for entry in board["entries"]] == ["ace", "bee", "cat"]
    assert [entry["points"] for entry in board["entries"]] == [20, 16, 0]
    assert board["entries"][0]["best"] == 1
    assert board["me"]["rank"] == 2 and board["me"]["is_me"]
    stats = store.stats(cat["id"])
    assert {key: stats[key] for key in ("rank", "points", "wins", "played", "best")} == {
        "rank": 3, "points": 0, "wins": 0, "played": 1, "best": None,
    }
    assert stats["usage"] == {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}


def test_account_api_flow(client, outbox):
    test_client, _ = client
    assert test_client.get("/api/me").status_code == 401
    headers, user = signup(test_client)
    me = test_client.get("/api/me", headers=headers).json()
    assert me["in_game_id"] == user["in_game_id"]
    assert me["stats"]["played"] == 0

    renamed = test_client.patch("/api/me/username", json={"username": "Sam_99"}, headers=headers)
    assert renamed.json()["username"] == "Sam_99"
    bad = test_client.post(
        "/api/me/password", json={"current_password": "wrong-pass1", "new_password": "newpass456"}, headers=headers
    )
    assert bad.status_code == 400
    good = test_client.post(
        "/api/me/password", json={"current_password": PASSWORD, "new_password": "newpass456"}, headers=headers
    )
    assert good.status_code == 200

    forgot = test_client.post("/api/auth/forgot", json={"email": "sam@example.com"})
    unknown = test_client.post("/api/auth/forgot", json={"email": "who@example.com"})
    assert forgot.json() == unknown.json()
    token = outbox[-1][1].split("token=")[1]
    assert test_client.post("/api/auth/reset", json={"token": token, "password": "reset789x"}).status_code == 200
    assert test_client.get("/api/me", headers=headers).status_code == 401
    login = test_client.post("/api/auth/login", json={"email": "sam@example.com", "password": "reset789x"})
    assert login.status_code == 200


def test_games_belong_to_their_player(client):
    test_client, _ = client
    sam, _ = signup(test_client)
    eve, _ = signup(test_client, "eve@example.com", "eve")
    game = test_client.post("/api/games", headers=sam).json()
    assert game["status"] == "playing" and game["answer"] is None
    assert test_client.get(f"/api/games/{game['id']}", headers=eve).status_code == 404
    assert test_client.post(f"/api/games/{game['id']}/ask", json={"text": "Is it big?"}, headers=eve).status_code == 404
    assert test_client.get("/api/games/latest", headers=eve).json() is None
    assert test_client.get("/api/games/latest", headers=sam).json()["id"] == game["id"]
    board = test_client.get("/api/leaderboard", headers=sam).json()
    assert board == {"entries": [], "me": None}


def test_settings_read_the_openai_env_format(monkeypatch):
    config = settings.llm_settings()
    assert config["model"] == "gpt-6-luna"
    assert config["price_input_per_m"] == 0.10
    assert config["price_output_per_m"] == 0.50
    assert settings.is_fake()
    monkeypatch.setitem(settings._values, "OPENAI_API_KEY", "sk-test")
    assert not settings.is_fake()
    monkeypatch.setitem(settings._values, "OPENAI_PRICE_INPUT_PER_M", "not-a-number")
    assert settings.llm_settings()["price_input_per_m"] == 0.0


def test_database_url_from_db_settings(monkeypatch):
    for name, value in {"DB_HOST": "localhost", "DB_PORT": "5432", "DB_NAME": "twenty_questions",
                        "DB_USER": "postgres", "DB_PASSWORD": "p@ss#word"}.items():
        monkeypatch.setitem(settings._values, name, value)
    assert settings.database_url() == "postgresql://postgres:p%40ss%23word@localhost:5432/twenty_questions"
    monkeypatch.setitem(settings._values, "DATABASE_URL", "postgresql://u:p@db:6543/other")
    assert settings.database_url() == "postgresql://u:p@db:6543/other"


def test_cost_formula():
    assert llm.cost_of(1_000_000, 0) == pytest.approx(0.10)
    assert llm.cost_of(0, 1_000_000) == pytest.approx(0.50)
    assert llm.cost_of(1200, 30) == pytest.approx(0.000135)
    with llm.meter() as usage:
        llm.record(1200, 30)
        llm.record(800, 20)
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (2, 2000, 50)
    assert usage.cost_usd == pytest.approx(0.000225)


def test_model_usage_and_cost_are_saved(store, monkeypatch):
    class FakeMessage:
        content = '{"answer": "yes"}'
        usage_metadata = {"input_tokens": 1200, "output_tokens": 30}

    class FakeModel:
        def invoke(self, messages):
            return FakeMessage()

    monkeypatch.setitem(settings._values, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "get_llm", lambda: FakeModel())
    game_id = store.create(secret_id="elephant")
    view = ask(store, game_id, "Does it have a trunk?")
    assert view["history"][-1]["reply"] == "yes"
    assert view["usage"]["input_tokens"] == 1200
    assert view["usage"]["output_tokens"] == 30
    assert view["usage"]["cost_usd"] == pytest.approx(0.000135)
    view = ask(store, game_id, "Is it grey?")
    assert view["usage"]["cost_usd"] == pytest.approx(0.00027)
    view = store.play(game_id, {"action": "guess", "text": "elephant"})
    assert view["usage"]["input_tokens"] == 2400
