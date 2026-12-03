import csv
import os
import stat
import uuid

import pytest

from twenty import accounts, game, llm, mailer, meter, report, rules, settings
from twenty import db as database
from twenty.models import Hint, Reply

LOCAL = "http://127.0.0.1:8401"
PASSWORD = "secret123"
POSTGRES_URL = os.environ.get("TEST_DATABASE_URL", "")
CLEARED = (
    "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_PRICE_INPUT_PER_M", "OPENAI_PRICE_OUTPUT_PER_M",
    "DATABASE_URL", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD", "FRONTEND_URL",
    "SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "TWENTY_WEB_DIR",
)


class FakeMessage:
    def __init__(self, content, input_tokens=1200, output_tokens=30):
        self.content = content
        self.usage_metadata = {"input_tokens": input_tokens, "output_tokens": output_tokens}


class FakeModel:
    def __init__(self):
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        system = messages[0][1]
        if "one-sentence hint" in system:
            return FakeMessage('{"hint": "It is something you might know well."}')
        return FakeMessage('{"answer": "yes"}')


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in CLEARED:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TWENTY_DATA_DIR", str(tmp_path / "data"))


@pytest.fixture
def paid(monkeypatch):
    model = FakeModel()
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-1234")
    monkeypatch.setenv("OPENAI_PRICE_INPUT_PER_M", "0.10")
    monkeypatch.setenv("OPENAI_PRICE_OUTPUT_PER_M", "0.50")
    monkeypatch.setattr(llm, "get_llm", lambda: model)
    return model


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_reset", lambda email, link: sent.append((email, link)))
    return sent


@pytest.fixture(params=["sqlite"] + (["postgres"] if POSTGRES_URL else []))
def db(request, tmp_path):
    if request.param == "sqlite":
        test_db = database.Database(f"sqlite:///{(tmp_path / 'game.db').as_posix()}")
    else:
        test_db = database.Database(POSTGRES_URL, schema=f"test_{uuid.uuid4().hex[:12]}")
    yield test_db
    test_db.drop()


@pytest.fixture
def store(db):
    return game.Store(db)


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from twenty import api

    api.db = db
    api.store = game.Store(db)
    with TestClient(api.app, base_url=LOCAL, client=("127.0.0.1", 50000)) as test_client:
        yield test_client, api
    api.db = None
    api.store = None


def ask(store, game_id, text="Is it blue?"):
    return store.play(game_id, {"action": "ask", "text": text})


def signup(test_client, email="sam@example.com", username="sam"):
    response = test_client.post("/api/auth/register", json={"email": email, "username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()["user"]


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
    assert test_client.get("/play").status_code == 200
    assert test_client.get("/api/nothing-here").status_code == 404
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
    test_client, api = client
    signup(test_client)
    game_id = api.store.create(user_id(api.db, "sam@example.com"), "elephant")
    responses = [
        test_client.get(f"/api/games/{game_id}"),
        test_client.post(f"/api/games/{game_id}/ask", json={"text": "Does it have a trunk?"}),
        test_client.post(f"/api/games/{game_id}/guess", json={"text": "a mouse"}),
        test_client.get("/api/games/latest"),
    ]
    for response in responses:
        assert response.status_code == 200
        assert "elephant" not in response.text.lower()
        assert response.json()["answer"] is None


def test_wrong_guess_costs_and_right_guess_wins(store):
    game_id = store.create(secret_id="elephant")
    view = store.play(game_id, {"action": "guess", "text": "a mouse"})
    assert (view["used"], view["status"]) == (1, "playing")
    assert view["history"][-1]["reply"] == "No, that is not it."
    view = store.play(game_id, {"action": "guess", "text": "an Elephant!"})
    assert (view["used"], view["status"], view["answer"], view["points"]) == (2, "won", "elephant", 19)


def test_twenty_questions_loses(store, client):
    game_id = store.create(secret_id="elephant")
    for _ in range(rules.MAX_QUESTIONS):
        view = ask(store, game_id)
    assert (view["status"], view["answer"], view["history"][-1]["kind"]) == ("lost", "elephant", "reveal")
    with pytest.raises(rules.BadMove):
        ask(store, game_id)

    test_client, api = client
    signup(test_client)
    web_id = api.store.create(user_id(api.db, "sam@example.com"), "pizza")
    for _ in range(rules.MAX_QUESTIONS):
        test_client.post(f"/api/games/{web_id}/ask", json={"text": "Is it blue?"})
    final = test_client.get(f"/api/games/{web_id}").json()
    assert (final["status"], final["answer"]) == ("lost", "pizza")
    assert test_client.post(f"/api/games/{web_id}/ask", json={"text": "Is it blue?"}).status_code == 409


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
    assert hint["kind"] == "hint" and hint["reply"]
    assert not rules.mentions_secret("elephant", hint["reply"])
    assert view["used"] == rules.HINT_AFTER + 1 and not view["hint_ready"]
    with pytest.raises(rules.BadMove):
        store.play(game_id, {"action": "hint"})


def test_bad_model_reply_becomes_unclear(store, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda system, user: "I think maybe yes?")
    with pytest.raises(llm.BadReply):
        llm.ask_json("The secret is moon.", "Is it big?", Reply)
    game_id = store.create(secret_id="moon")
    view = ask(store, game_id, "Is it in space?")
    assert view["history"][-1]["reply"] == "unclear" and view["used"] == 1


def test_line_length_is_checked(store, client):
    game_id = store.create(secret_id="moon")
    for text in ("a", "x" * 201):
        with pytest.raises(rules.BadMove):
            ask(store, game_id, text)
    assert store.view(game_id)["used"] == 0
    assert rules.clean_line("x" * 200) == "x" * 200

    test_client, api = client
    signup(test_client)
    web_id = api.store.create(user_id(api.db, "sam@example.com"), "moon")
    assert test_client.post(f"/api/games/{web_id}/ask", json={"text": "a"}).status_code == 409
    assert test_client.post(f"/api/games/{web_id}/ask", json={"text": "x" * 201}).status_code == 409


def test_register_gives_unique_game_ids(db, monkeypatch):
    ids = set()
    for number in range(25):
        user, token = accounts.register(db, f"player{number}@example.com", f"player{number}", PASSWORD)
        assert token and user["in_game_id"].startswith("TQ-") and len(user["in_game_id"]) == 9
        ids.add(user["in_game_id"])
    assert len(ids) == 25
    planned = iter(["TQ-AAAAAA", "TQ-AAAAAA", "TQ-BBBBBB"])
    monkeypatch.setattr(accounts, "new_in_game_id", lambda: next(planned))
    first, _ = accounts.register(db, "first@example.com", "first", PASSWORD)
    second, _ = accounts.register(db, "second@example.com", "second", PASSWORD)
    assert (first["in_game_id"], second["in_game_id"]) == ("TQ-AAAAAA", "TQ-BBBBBB")


def test_email_and_username_are_unique_ignoring_case(db):
    accounts.register(db, "sam@example.com", "Sam", PASSWORD)
    with pytest.raises(accounts.AuthError, match="email"):
        accounts.register(db, "SAM@Example.com", "other", PASSWORD)
    with pytest.raises(accounts.AuthError, match="username"):
        accounts.register(db, "new@example.com", "sAM", PASSWORD)
    for email, username, password in [
        ("not-an-email", "sam2", PASSWORD),
        ("ok@example.com", "x", PASSWORD),
        ("ok@example.com", "bad name!", PASSWORD),
        ("ok@example.com", "sam2", "short1"),
        ("ok@example.com", "sam2", "lettersonly"),
    ]:
        with pytest.raises(accounts.AuthError):
            accounts.register(db, email, username, password)


def test_game_id_can_never_change(db):
    user, _ = accounts.register(db, "sam@example.com", "sam", PASSWORD)
    with pytest.raises(Exception, match="cannot change"):
        with db.connect() as conn:
            conn.execute("UPDATE users SET in_game_id = %s WHERE id = %s", ("TQ-HACKED", user["id"]))
    with db.connect() as conn:
        assert conn.execute("SELECT in_game_id FROM users WHERE id = %s", (user["id"],)).fetchone()["in_game_id"] == user["in_game_id"]


def test_login_and_logout(db):
    accounts.register(db, "sam@example.com", "sam", PASSWORD)
    with pytest.raises(accounts.AuthError):
        accounts.login(db, "sam@example.com", "wrong-pass1")
    with pytest.raises(accounts.AuthError):
        accounts.login(db, "nobody@example.com", PASSWORD)
    _, token = accounts.login(db, " Sam@Example.com ", PASSWORD)
    assert accounts.user_for_token(db, token)["email"] == "sam@example.com"
    accounts.logout(db, token)
    assert accounts.user_for_token(db, token) is None
    assert accounts.user_for_token(db, "made-up-token") is None


def test_forgot_and_reset_password(db, outbox):
    _, old_token = accounts.register(db, "sam@example.com", "sam", PASSWORD)
    accounts.forgot_password(db, "nobody@example.com", "http://127.0.0.1:8401")
    assert outbox == []
    accounts.forgot_password(db, "sam@example.com", "http://127.0.0.1:8401")
    email, link = outbox[-1]
    assert email == "sam@example.com" and link.startswith("http://127.0.0.1:8401/reset-password?token=")
    reset_token = link.split("token=")[1]
    with pytest.raises(accounts.AuthError):
        accounts.reset_password(db, reset_token, "short")
    accounts.reset_password(db, reset_token, "newpass456")
    assert accounts.user_for_token(db, old_token) is None
    with pytest.raises(accounts.AuthError):
        accounts.login(db, "sam@example.com", PASSWORD)
    accounts.login(db, "sam@example.com", "newpass456")
    with pytest.raises(accounts.AuthError):
        accounts.reset_password(db, reset_token, "another789")


def test_change_password_and_username(db):
    user, token = accounts.register(db, "sam@example.com", "sam", PASSWORD)
    accounts.register(db, "eve@example.com", "eve", PASSWORD)
    _, other_token = accounts.login(db, "sam@example.com", PASSWORD)
    with pytest.raises(accounts.AuthError):
        accounts.change_password(db, user["id"], "wrong-pass1", "newpass456", keep_token=token)
    with pytest.raises(accounts.AuthError):
        accounts.change_password(db, user["id"], PASSWORD, PASSWORD, keep_token=token)
    accounts.change_password(db, user["id"], PASSWORD, "newpass456", keep_token=token)
    assert accounts.user_for_token(db, token) is not None
    assert accounts.user_for_token(db, other_token) is None
    renamed = accounts.set_username(db, user["id"], "Sammy_2")
    assert renamed["username"] == "Sammy_2" and renamed["in_game_id"] == user["in_game_id"]
    assert accounts.set_username(db, user["id"], "SAMMY_2")["username"] == "SAMMY_2"
    with pytest.raises(accounts.AuthError, match="taken"):
        accounts.set_username(db, user["id"], "EVE")
    with pytest.raises(accounts.AuthError):
        accounts.set_username(db, user["id"], "no spaces")


def test_game_state_is_saved_in_database(db):
    first = game.Store(db)
    game_id = first.create(secret_id="elephant")
    ask(first, game_id, "Does it have a trunk?")
    first.play(game_id, {"action": "guess", "text": "mouse"})
    restarted = game.Store(db)
    view = restarted.view(game_id)
    assert view["used"] == 2 and [entry["kind"] for entry in view["history"]] == ["ask", "guess"]
    assert restarted.latest(None) == game_id
    assert restarted.play(game_id, {"action": "guess", "text": "elephant"})["status"] == "won"
    with db.connect() as conn:
        row = conn.execute("SELECT status, used FROM games WHERE id = %s", (game_id,)).fetchone()
    assert (row["status"], row["used"]) == ("won", 3)


def test_leaderboard_order(db, store):
    ace, _ = accounts.register(db, "ace@example.com", "ace", PASSWORD)
    bee, _ = accounts.register(db, "bee@example.com", "bee", PASSWORD)
    cat, _ = accounts.register(db, "cat@example.com", "cat", PASSWORD)
    accounts.register(db, "new@example.com", "newbie", PASSWORD)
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


def test_account_api_uses_httponly_cookie(client, outbox, monkeypatch):
    test_client, _ = client
    monkeypatch.setenv("SMTP_USER", "game@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    assert test_client.get("/api/me").status_code == 401
    response = test_client.post("/api/auth/register", json={"email": "sam@example.com", "username": "sam", "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "tq_session=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert "token" not in response.json()
    me = test_client.get("/api/me").json()
    assert me["stats"]["played"] == 0
    assert test_client.post("/api/me/username", json={"username": "Sam_99"}).json()["username"] == "Sam_99"
    bad = test_client.post("/api/me/password", json={"current_password": "wrong-pass1", "new_password": "newpass456"})
    assert bad.status_code == 400
    forgot = test_client.post("/api/auth/forgot", json={"email": "sam@example.com"}, headers={"origin": "http://127.0.0.1:8401"})
    unknown = test_client.post("/api/auth/forgot", json={"email": "who@example.com"})
    assert forgot.json() == unknown.json()
    assert outbox[-1][1].startswith("http://127.0.0.1:8401/reset-password?token=")
    token = outbox[-1][1].split("token=")[1]
    assert test_client.post("/api/auth/reset", json={"token": token, "password": "reset789x"}).status_code == 200
    assert test_client.get("/api/me").status_code == 401
    assert test_client.post("/api/auth/login", json={"email": "sam@example.com", "password": "reset789x"}).status_code == 200
    assert test_client.post("/api/auth/logout").status_code == 200
    assert test_client.get("/api/me").status_code == 401


def test_games_belong_to_their_player(client):
    from fastapi.testclient import TestClient

    test_client, api = client
    signup(test_client)
    game_view = test_client.post("/api/games").json()
    assert game_view["status"] == "playing" and game_view["answer"] is None
    with TestClient(api.app, base_url=LOCAL, client=("127.0.0.1", 50001)) as eve:
        signup(eve, "eve@example.com", "eve")
        assert eve.get(f"/api/games/{game_view['id']}").status_code == 404
        assert eve.post(f"/api/games/{game_view['id']}/ask", json={"text": "Is it big?"}).status_code == 404
        assert eve.get("/api/games/latest").json() is None
    assert test_client.get("/api/games/latest").json()["id"] == game_view["id"]
    assert test_client.get("/api/leaderboard").json() == {"entries": [], "me": None}


def test_settings_read_environment_then_settings_file(monkeypatch):
    settings.save({"OPENAI_API_KEY": "sk-from-file-9999", "OPENAI_MODEL": "file-model"})
    assert settings.setting("OPENAI_API_KEY") == "sk-from-file-9999"
    assert settings.source_of("OPENAI_API_KEY") == "settings"
    monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env-1111")
    assert settings.setting("OPENAI_API_KEY") == "sk-from-env-1111"
    assert settings.source_of("OPENAI_API_KEY") == "environment"
    assert settings.llm_settings()["model"] == "file-model"
    assert settings.mask("sk-from-env-1111") == "••••1111"


def test_settings_file_is_private_and_limited():
    settings.save({"OPENAI_API_KEY": "sk-abc", "SMTP_USER": "me@gmail.com"})
    path = settings.settings_file()
    assert path.parent == settings.data_dir()
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with pytest.raises(ValueError):
        settings.save({"DATABASE_URL": "postgresql://x"})
    settings.save({"SMTP_USER": ""})
    assert "SMTP_USER" not in settings.load_saved()


def test_database_url_choices(monkeypatch):
    assert settings.database_url().startswith("sqlite:///")
    assert settings.database_url().endswith("/twenty.db")
    for name, value in {"DB_HOST": "localhost", "DB_PORT": "5432", "DB_NAME": "twenty_questions",
                        "DB_USER": "postgres", "DB_PASSWORD": "p@ss#word"}.items():
        monkeypatch.setenv(name, value)
    assert settings.database_url() == "postgresql://postgres:p%40ss%23word@localhost:5432/twenty_questions"
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:6543/other")
    assert settings.database_url() == "postgresql://u:p@db:6543/other"


def test_smtp_server_is_guessed_from_address():
    assert settings.guess_smtp("me@gmail.com") == ("smtp.gmail.com", 587)
    assert settings.guess_smtp("me@outlook.com") == ("smtp-mail.outlook.com", 587)
    assert settings.guess_smtp("me@yahoo.com.sg") == ("smtp.mail.yahoo.com", 587)
    assert settings.guess_smtp("me@school.edu") == (None, None)
    assert settings.build_smtp("me@school.edu", "pw") is None
    assert settings.build_smtp("me@school.edu", "pw", "mail.school.edu", "465")["port"] == 465


def test_cost_formula_and_nested_meters(monkeypatch):
    monkeypatch.setenv("OPENAI_PRICE_INPUT_PER_M", "0.10")
    monkeypatch.setenv("OPENAI_PRICE_OUTPUT_PER_M", "0.50")
    assert meter.cost_of(1_000_000, 0) == pytest.approx(0.10)
    assert meter.cost_of(1200, 30) == pytest.approx(0.000135)
    with meter.meter() as outer:
        meter.record(1200, 30, 0.5)
        with meter.meter() as inner:
            meter.record(800, 20, 0.25)
            meter.retry()
    assert (outer.calls, outer.input_tokens, outer.retries) == (2, 2000, 1)
    assert (inner.calls, inner.output_tokens) == (1, 20)
    assert outer.seconds == pytest.approx(0.75)


def test_model_usage_and_cost_are_saved(store, paid):
    game_id = store.create(secret_id="elephant")
    view = ask(store, game_id, "Does it have a trunk?")
    assert view["history"][-1]["reply"] == "yes"
    assert view["usage"]["input_tokens"] == 1200 and view["usage"]["output_tokens"] == 30
    assert view["usage"]["cost_usd"] == pytest.approx(0.000135)
    view = store.play(game_id, {"action": "guess", "text": "elephant"})
    assert view["usage"]["input_tokens"] == 1200


def test_setup_status_never_returns_secrets(client, monkeypatch):
    test_client, _ = client
    status = test_client.get("/api/setup/status").json()
    assert status["configured"] is False and status["email_enabled"] is False
    settings.save({"OPENAI_API_KEY": "sk-secret-value-7777", "SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "app-pass-word"})
    response = test_client.get("/api/setup/status")
    body = response.json()
    assert body["configured"] is True and body["key_hint"] == "••••7777" and body["email_enabled"] is True
    assert "sk-secret-value-7777" not in response.text and "app-pass-word" not in response.text


def test_setup_save_needs_a_working_key(client, monkeypatch):
    test_client, _ = client

    def fake_test(key, model):
        if key != "sk-good-key-0001":
            raise llm.KeyProblem("OpenAI rejected the API key. Check it in Settings.")
        return True

    monkeypatch.setattr(llm, "test_key", fake_test)
    assert test_client.post("/api/setup/save", json={"skip_email": True}).status_code == 400
    bad = test_client.post("/api/setup/test-key", json={"api_key": "sk-bad"})
    assert bad.status_code == 424 and bad.json()["code"] == "openai_key"
    assert test_client.post("/api/setup/save", json={"api_key": "sk-bad", "skip_email": True}).status_code == 424
    assert settings.setting("OPENAI_API_KEY") == ""
    assert test_client.post("/api/setup/test-key", json={"api_key": "sk-good-key-0001"}).json()["ok"] is True
    saved = test_client.post("/api/setup/save", json={"api_key": "sk-good-key-0001", "model": "gpt-test", "skip_email": True})
    assert saved.status_code == 200 and saved.json()["configured"] is True and saved.json()["model"] == "gpt-test"
    assert "sk-good-key-0001" not in saved.text
    assert settings.load_saved()["OPENAI_API_KEY"] == "sk-good-key-0001"


def test_setup_is_local_only(client):
    from fastapi.testclient import TestClient

    _, api = client
    with TestClient(api.app, base_url=LOCAL, client=("203.0.113.9", 50000)) as stranger:
        assert stranger.get("/api/setup/status").status_code == 403
        assert stranger.post("/api/setup/save", json={"api_key": "sk-x"}).status_code == 403


def test_skip_email_turns_password_reset_off(client, monkeypatch):
    test_client, _ = client
    monkeypatch.setattr(llm, "test_key", lambda key, model: True)
    settings.save({"SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "app-pass"})
    status = test_client.post("/api/setup/save", json={"api_key": "sk-good-key-0001", "skip_email": True}).json()
    assert status["email_enabled"] is False and status["email"] is None
    signup(test_client)
    off = test_client.post("/api/auth/forgot", json={"email": "sam@example.com"})
    assert off.status_code == 409 and "Password reset is off" in off.json()["detail"]


def test_email_settings_and_test_email(client, monkeypatch):
    test_client, _ = client
    sent = []
    monkeypatch.setattr(llm, "test_key", lambda key, model: True)
    monkeypatch.setattr(mailer, "send_test", lambda config: sent.append(config))
    missing = test_client.post("/api/setup/test-email", json={"email": "me@school.edu", "app_password": "pw"})
    assert missing.status_code == 400
    ok = test_client.post("/api/setup/test-email", json={"email": "me@gmail.com", "app_password": "abcd efgh"})
    assert ok.status_code == 200 and sent[-1]["host"] == "smtp.gmail.com" and sent[-1]["user"] == "me@gmail.com"
    saved = test_client.post("/api/setup/save", json={"api_key": "sk-good-key-0001", "email": "me@gmail.com", "app_password": "abcd efgh"})
    assert saved.json()["email_enabled"] is True and "abcd efgh" not in saved.text
    again = test_client.post("/api/setup/test-email", json={"email": "me@gmail.com"})
    assert again.status_code == 200 and sent[-1]["password"] == "abcd efgh"


def test_rejected_key_mid_game_asks_for_settings(client, monkeypatch):
    test_client, api = client
    monkeypatch.setenv("OPENAI_API_KEY", "sk-revoked-0000")

    def rejected(system, user):
        raise llm.KeyProblem("OpenAI rejected the API key. Check it in Settings.")

    monkeypatch.setattr(llm, "ask", rejected)
    signup(test_client)
    game_id = api.store.create(user_id(api.db, "sam@example.com"), "moon")
    response = test_client.post(f"/api/games/{game_id}/ask", json={"text": "Is it in space?"})
    assert response.status_code == 424 and response.json()["code"] == "openai_key"
    assert test_client.get(f"/api/games/{game_id}").json()["used"] == 0


def test_report_plays_scripted_games(tmp_path, paid):
    md_path, csv_path = report.run(runs=2, yes=True, out_dir=tmp_path / "reports", say=lambda *args: None)
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    assert len(rows) == 2
    assert all(row["status"] == "won" and row["moves"] == "20" and row["calls"] == "19" for row in rows)
    assert paid.calls == 38
    text = md_path.read_text(encoding="utf-8")
    for heading in ("Game (20 moves)", "Model move", "Model call", "Tokens and calls", "Cost: one game"):
        assert heading in text
    assert "n/a" not in text
    assert md_path.name.startswith("cost_report_") and md_path.suffix == ".md"


def test_report_without_prices_says_na(tmp_path, paid, monkeypatch):
    monkeypatch.delenv("OPENAI_PRICE_INPUT_PER_M")
    md_path, _ = report.run(runs=1, yes=True, out_dir=tmp_path, say=lambda *args: None)
    assert "n/a" in md_path.read_text(encoding="utf-8")
