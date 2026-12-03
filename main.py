from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import auth
import db as database
import localweb
import rules
import settings
from game import Store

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


@app.exception_handler(rules.BadMove)
async def bad_move(request: Request, problem: rules.BadMove):
    return JSONResponse({"detail": str(problem)}, status_code=409)


@app.exception_handler(auth.AuthError)
async def auth_error(request: Request, problem: auth.AuthError):
    return JSONResponse({"detail": str(problem)}, status_code=400)


def current_user(authorization: str | None = Header(default=None)):
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    user = auth.user_for_token(db, token)
    if user is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


def owned(game_id, user):
    if not store.exists(game_id) or store.owner(game_id) != user["id"]:
        raise HTTPException(status_code=404, detail="No game with that id.")


def move(game_id, user, turn):
    owned(game_id, user)
    with store.lock(game_id):
        return store.play(game_id, turn)


def profile(user):
    return {**auth.public(user), "stats": store.stats(user["id"])}


@app.post("/api/auth/register")
def register(body: Registration):
    user, token = auth.register(db, body.email, body.username, body.password)
    return {"token": token, "user": auth.public(user)}


@app.post("/api/auth/login")
def login(body: Credentials):
    user, token = auth.login(db, body.email, body.password)
    return {"token": token, "user": auth.public(user)}


@app.post("/api/auth/logout")
def logout(user=Depends(current_user)):
    auth.logout(db, user["token"])
    return {"ok": True}


@app.post("/api/auth/forgot")
def forgot(body: EmailBody):
    auth.forgot_password(db, body.email)
    return {
        "ok": True,
        "message": "If an account uses that email, a reset link is on its way. The link works for 30 minutes.",
    }


@app.post("/api/auth/reset")
def reset(body: ResetBody):
    auth.reset_password(db, body.token, body.password)
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return profile(user)


@app.patch("/api/me/username")
def rename(body: UsernameBody, user=Depends(current_user)):
    return profile(auth.set_username(db, user["id"], body.username))


@app.post("/api/me/password")
def change_password(body: PasswordBody, user=Depends(current_user)):
    auth.change_password(db, user["id"], body.current_password, body.new_password, keep_token=user["token"])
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


localweb.serve_page(app)

if __name__ == "__main__":
    localweb.run(app, 8401)
