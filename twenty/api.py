from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import accounts, localweb, llm, mailer, rules, settings
from . import db as database
from .game import Store

PORT = 8401
COOKIE = "tq_session"

db = None
store = None


@asynccontextmanager
async def lifespan(app):
    global db, store
    owned_here = db is None
    if owned_here:
        db = database.Database(settings.database_url())
        store = Store(db)
    yield
    if owned_here:
        db.close()
        db = None
        store = None


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
localweb.protect(app)


class Credentials(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=200)


class Registration(Credentials):
    username: str = Field(max_length=100)


class EmailBody(BaseModel):
    email: str = Field(max_length=320)


class ResetBody(BaseModel):
    token: str = Field(max_length=300)
    password: str = Field(max_length=200)


class UsernameBody(BaseModel):
    username: str = Field(max_length=100)


class PasswordBody(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class Move(BaseModel):
    text: str = Field(default="", max_length=1000)


class KeyTest(BaseModel):
    api_key: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=100)


class EmailTest(BaseModel):
    email: str = Field(default="", max_length=320)
    app_password: str = Field(default="", max_length=200)
    smtp_host: str = Field(default="", max_length=200)
    smtp_port: str = Field(default="", max_length=6)


class SetupBody(KeyTest, EmailTest):
    skip_email: bool = False


@app.exception_handler(rules.BadMove)
async def bad_move(request: Request, problem: rules.BadMove):
    return JSONResponse({"detail": str(problem)}, status_code=409)


@app.exception_handler(accounts.AuthError)
async def auth_error(request: Request, problem: accounts.AuthError):
    return JSONResponse({"detail": str(problem)}, status_code=400)


@app.exception_handler(llm.KeyProblem)
async def key_problem(request: Request, problem: llm.KeyProblem):
    return JSONResponse({"detail": str(problem), "code": "openai_key"}, status_code=424)


@app.exception_handler(llm.ModelUnavailable)
async def model_unavailable(request: Request, problem: llm.ModelUnavailable):
    return JSONResponse({"detail": str(problem), "code": "openai_unavailable"}, status_code=503)


@app.exception_handler(mailer.MailProblem)
async def mail_problem(request: Request, problem: mailer.MailProblem):
    return JSONResponse({"detail": str(problem), "code": "email"}, status_code=502)


def current_user(request: Request):
    user = accounts.user_for_token(db, request.cookies.get(COOKIE, ""))
    if user is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


def local_client(request: Request):
    if not localweb.is_local_client(request):
        raise HTTPException(status_code=403, detail="Settings can only be changed on this computer.")


def set_session(response: Response, token):
    response.set_cookie(
        COOKIE, token, max_age=accounts.SESSION_DAYS * 86400, httponly=True, samesite="strict", path="/"
    )


def owned(game_id, user):
    if not store.exists(game_id) or store.owner(game_id) != user["id"]:
        raise HTTPException(status_code=404, detail="No game with that id.")


def move(game_id, user, turn):
    owned(game_id, user)
    lock = store.lock(game_id)
    if not lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="The Oracle is still answering. Wait a moment.")
    try:
        return store.play(game_id, turn)
    finally:
        lock.release()


def profile(user):
    return {**accounts.public(user), "stats": store.stats(user["id"])}


def setup_status():
    config = settings.llm_settings()
    smtp = settings.smtp_config()
    return {
        "configured": bool(config["api_key"]),
        "key_hint": settings.mask(config["api_key"]),
        "key_source": settings.source_of("OPENAI_API_KEY"),
        "model": config["model"],
        "email_enabled": smtp is not None,
        "email": settings.setting("SMTP_USER", "") or None,
        "smtp_host": settings.setting("SMTP_HOST", "") or None,
        "smtp_port": settings.setting("SMTP_PORT", "") or None,
        "settings_file": str(settings.settings_file()),
    }


@app.get("/api/setup/status", dependencies=[Depends(local_client)])
def get_setup_status():
    return setup_status()


@app.post("/api/setup/test-key", dependencies=[Depends(local_client)])
def test_key(body: KeyTest):
    key = body.api_key.strip() or settings.setting("OPENAI_API_KEY", "")
    model = body.model.strip() or settings.llm_settings()["model"]
    llm.test_key(key, model)
    return {"ok": True, "message": f"The key works with {model}."}


@app.post("/api/setup/test-email", dependencies=[Depends(local_client)])
def test_email(body: EmailTest):
    if not body.email.strip():
        raise HTTPException(status_code=400, detail="Type the email address first.")
    email = body.email.strip()
    same_address = email.lower() == settings.setting("SMTP_USER", "").lower()
    config = settings.build_smtp(
        email,
        body.app_password or (settings.setting("SMTP_PASSWORD", "") if same_address else ""),
        body.smtp_host or (settings.setting("SMTP_HOST", "") if same_address else ""),
        body.smtp_port or (settings.setting("SMTP_PORT", "") if same_address else ""),
        email,
    )
    if config is None:
        raise HTTPException(
            status_code=400,
            detail="Add the app password, and the server and port if your provider is not Gmail, Outlook or Yahoo.",
        )
    mailer.send_test(config)
    return {"ok": True, "message": f"Test email sent to {config['user']}."}


@app.post("/api/setup/save", dependencies=[Depends(local_client)])
def save_setup(body: SetupBody):
    model = body.model.strip() or settings.llm_settings()["model"]
    updates = {"OPENAI_MODEL": model}
    new_key = body.api_key.strip()
    if new_key:
        llm.test_key(new_key, model)
        updates["OPENAI_API_KEY"] = new_key
    elif not settings.setting("OPENAI_API_KEY", ""):
        raise HTTPException(status_code=400, detail="An OpenAI API key is required to play.")
    elif body.model.strip():
        llm.test_key(settings.setting("OPENAI_API_KEY", ""), model)
    if body.skip_email:
        updates.update({"SMTP_USER": "", "SMTP_PASSWORD": "", "SMTP_FROM": "", "SMTP_HOST": "", "SMTP_PORT": ""})
    elif body.email.strip():
        email = body.email.strip()
        same_address = email.lower() == settings.setting("SMTP_USER", "").lower()
        password = body.app_password or (settings.setting("SMTP_PASSWORD", "") if same_address else "")
        if not password:
            raise HTTPException(status_code=400, detail="Add the email app password, or press Skip email.")
        updates.update({"SMTP_USER": email, "SMTP_FROM": email, "SMTP_PASSWORD": password,
                        "SMTP_HOST": body.smtp_host.strip(), "SMTP_PORT": body.smtp_port.strip()})
    settings.save(updates)
    return setup_status()


@app.post("/api/auth/register")
def register(body: Registration, response: Response):
    user, token = accounts.register(db, body.email, body.username, body.password)
    set_session(response, token)
    return {"user": accounts.public(user)}


@app.post("/api/auth/login")
def login(body: Credentials, response: Response):
    user, token = accounts.login(db, body.email, body.password)
    set_session(response, token)
    return {"user": accounts.public(user)}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE, "")
    if token:
        accounts.logout(db, token)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.post("/api/auth/forgot")
def forgot(body: EmailBody, request: Request):
    if not settings.email_enabled():
        raise HTTPException(status_code=409, detail="Password reset is off. Add an email in Settings.")
    accounts.forgot_password(db, body.email, localweb.local_origin(request) or settings.frontend_url())
    return {
        "ok": True,
        "message": "If an account uses that email, a reset link is on its way. The link works for 30 minutes.",
    }


@app.post("/api/auth/reset")
def reset(body: ResetBody):
    accounts.reset_password(db, body.token, body.password)
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return profile(user)


@app.post("/api/me/username")
def rename(body: UsernameBody, user=Depends(current_user)):
    return profile(accounts.set_username(db, user["id"], body.username))


@app.post("/api/me/password")
def change_password(body: PasswordBody, user=Depends(current_user)):
    accounts.change_password(db, user["id"], body.current_password, body.new_password, keep_token=user["token"])
    return {"ok": True}


@app.get("/api/leaderboard")
def leaderboard(user=Depends(current_user)):
    return store.leaderboard(user["id"])


@app.post("/api/games")
def start_game(user=Depends(current_user)):
    return store.view(store.create(user["id"]))


@app.get("/api/games/latest")
def latest_game(user=Depends(current_user)):
    game_id = store.latest(user["id"])
    return store.view(game_id) if game_id else None


@app.get("/api/games/{game_id}")
def one_game(game_id: str, user=Depends(current_user)):
    owned(game_id, user)
    return store.view(game_id)


@app.post("/api/games/{game_id}/ask")
def ask(game_id: str, body: Move, user=Depends(current_user)):
    return move(game_id, user, {"action": "ask", "text": body.text})


@app.post("/api/games/{game_id}/guess")
def guess(game_id: str, body: Move, user=Depends(current_user)):
    return move(game_id, user, {"action": "guess", "text": body.text})


@app.post("/api/games/{game_id}/hint")
def hint(game_id: str, user=Depends(current_user)):
    return move(game_id, user, {"action": "hint"})


localweb.serve_page(app, settings.web_dir())

if __name__ == "__main__":
    localweb.run(app, PORT)
