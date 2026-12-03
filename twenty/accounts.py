import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from . import db as database
from . import mailer, settings

SESSION_DAYS = 7
RESET_MINUTES = 30
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME = re.compile(r"^[A-Za-z0-9_]{3,20}$")


class AuthError(Exception):
    pass


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        _, n, r, p, salt, digest = stored.split("$")
        check = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
            dklen=len(bytes.fromhex(digest)),
        )
    except (ValueError, TypeError, AttributeError):
        return False
    return hmac.compare_digest(check.hex(), digest)


DUMMY_HASH = hash_password(secrets.token_hex(8))


def token_hash(token):
    return hashlib.sha256((token or "").encode()).hexdigest()


def clean_email(email):
    email = settings.clean_text(email).lower()
    if len(email) > 254 or not EMAIL.match(email):
        raise AuthError("Please enter a valid email address.")
    return email


def check_username(name):
    name = settings.clean_text(name)
    if not USERNAME.match(name):
        raise AuthError("Usernames are 3 to 20 letters, numbers or underscores.")
    return name


def check_password(password):
    if not isinstance(password, str) or len(password) < 8:
        raise AuthError("Passwords need at least 8 characters.")
    if len(password) > 128:
        raise AuthError("Passwords can be at most 128 characters.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AuthError("Passwords need at least one letter and one number.")
    return password


def new_in_game_id():
    return "TQ-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(6))


def public(user):
    created = user["created_at"]
    return {
        "email": user["email"],
        "username": user["username"],
        "in_game_id": user["in_game_id"],
        "created_at": created.isoformat() if hasattr(created, "isoformat") else created,
    }


def get_user(conn, user_id):
    return conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()


def username_taken(conn, username, except_id=None):
    row = conn.execute(
        "SELECT id FROM users WHERE lower(username) = lower(%s)",
        (username,),
    ).fetchone()
    return row is not None and row["id"] != except_id


def start_session(conn, user_id):
    token = secrets.token_urlsafe(32)
    moment = database.now()
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (%s, %s, %s, %s)",
        (token_hash(token), user_id, database.stamp(moment), database.stamp(moment + timedelta(days=SESSION_DAYS))),
    )
    return token


def register(db, email, username, password):
    email = clean_email(email)
    username = check_username(username)
    check_password(password)
    password_hash = hash_password(password)
    with db.connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone():
            raise AuthError("An account with this email already exists.")
        if username_taken(conn, username):
            raise AuthError("That username is taken. Try another one.")
        user = None
        for _ in range(20):
            try:
                with conn.savepoint():
                    user = conn.execute(
                        "INSERT INTO users (email, username, in_game_id, password_hash, created_at) "
                        "VALUES (%s, %s, %s, %s, %s) RETURNING *",
                        (email, username, new_in_game_id(), password_hash, database.stamp()),
                    ).fetchall()[0]
                break
            except Exception as problem:
                if not db.is_unique_error(problem):
                    raise
                if "in_game_id" in str(problem):
                    continue
                if "username" in str(problem):
                    raise AuthError("That username is taken. Try another one.")
                raise AuthError("An account with this email already exists.")
        if user is None:
            raise AuthError("Could not create a unique Game ID. Please try again.")
        return user, start_session(conn, user["id"])


def login(db, email, password):
    try:
        email = clean_email(email)
    except AuthError:
        email = ""
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
        stored = row["password_hash"] if row else DUMMY_HASH
        if not verify_password(password or "", stored) or row is None:
            raise AuthError("Email or password is incorrect.")
        conn.execute("DELETE FROM sessions WHERE expires_at < %s", (database.stamp(),))
        return row, start_session(conn, row["id"])


def user_for_token(db, token):
    if not token:
        return None
    with db.connect() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = %s AND s.expires_at > %s",
            (token_hash(token), database.stamp()),
        ).fetchone()
    if row is None:
        return None
    user = dict(row)
    user["token"] = token
    return user


def logout(db, token):
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash(token),))


def set_username(db, user_id, username):
    username = check_username(username)
    with db.connect() as conn:
        if username_taken(conn, username, except_id=user_id):
            raise AuthError("That username is taken. Try another one.")
        try:
            with conn.savepoint():
                conn.execute("UPDATE users SET username = %s WHERE id = %s", (username, user_id))
        except Exception as problem:
            if db.is_unique_error(problem):
                raise AuthError("That username is taken. Try another one.")
            raise
        return get_user(conn, user_id)


def change_password(db, user_id, current, new, keep_token=None):
    check_password(new)
    with db.connect() as conn:
        user = get_user(conn, user_id)
        if user is None or not verify_password(current or "", user["password_hash"]):
            raise AuthError("Your current password is incorrect.")
        if verify_password(new, user["password_hash"]):
            raise AuthError("Choose a password that is different from your current one.")
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(new), user_id))
        conn.execute(
            "DELETE FROM sessions WHERE user_id = %s AND token_hash <> %s",
            (user_id, token_hash(keep_token)),
        )


def forgot_password(db, email, link_base):
    email = clean_email(email)
    with db.connect() as conn:
        row = conn.execute("SELECT id, email FROM users WHERE email = %s", (email,)).fetchone()
        if row is None:
            return
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM password_resets WHERE user_id = %s", (row["id"],))
        conn.execute(
            "INSERT INTO password_resets (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
            (token_hash(token), row["id"], database.stamp(database.now() + timedelta(minutes=RESET_MINUTES))),
        )
    mailer.send_reset(row["email"], f"{link_base.rstrip('/')}/reset-password?token={token}")


def reset_password(db, token, new):
    check_password(new)
    with db.connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM password_resets WHERE token_hash = %s AND expires_at > %s",
            (token_hash(token), database.stamp()),
        ).fetchone()
        if row is None:
            raise AuthError("This reset link is invalid or has expired. Please ask for a new one.")
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(new), row["user_id"]))
        conn.execute("DELETE FROM password_resets WHERE user_id = %s", (row["user_id"],))
        conn.execute("DELETE FROM sessions WHERE user_id = %s", (row["user_id"],))
