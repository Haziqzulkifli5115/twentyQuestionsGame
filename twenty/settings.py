import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

APP_NAME = "TwentyQuestions"
APP_SLUG = "twenty-questions"
APP_TITLE = "Twenty Questions"
PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
FROZEN = bool(getattr(sys, "frozen", False))
DEFAULT_MODEL = "gpt-6-luna"
DEFAULT_FRONTEND_URL = "http://localhost:3010"

SAVABLE = (
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "SMTP_FROM",
)

SMTP_PROVIDERS = {
    "gmail": ("smtp.gmail.com", 587),
    "googlemail": ("smtp.gmail.com", 587),
    "outlook": ("smtp-mail.outlook.com", 587),
    "hotmail": ("smtp-mail.outlook.com", 587),
    "live": ("smtp-mail.outlook.com", 587),
    "msn": ("smtp-mail.outlook.com", 587),
    "yahoo": ("smtp.mail.yahoo.com", 587),
    "ymail": ("smtp.mail.yahoo.com", 587),
}


def _load_dotenv():
    if FROZEN:
        return
    env_file = PROJECT_DIR / ".env"
    if env_file.exists():
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)


_load_dotenv()


def data_dir():
    override = os.environ.get("TWENTY_DATA_DIR", "").strip()
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_SLUG


def settings_file():
    return data_dir() / "settings.json"


def load_saved():
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {name: str(value) for name, value in data.items() if name in SAVABLE and value is not None}


def save(values):
    current = load_saved()
    for name, value in values.items():
        if name not in SAVABLE:
            raise ValueError(f"{name} cannot be saved from the game.")
        if value is None or str(value).strip() == "":
            current.pop(name, None)
        else:
            current[name] = str(value).strip()
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, stat.S_IRWXU)
    handle, temp = tempfile.mkstemp(dir=folder, prefix=".settings-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(current, stream, indent=2)
        os.chmod(temp, stat.S_IRUSR | stat.S_IWUSR)
        os.replace(temp, settings_file())
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return current


def setting(name, default=""):
    value = os.environ.get(name)
    if value is not None and value.strip():
        return value.strip()
    value = load_saved().get(name)
    if value is not None and value.strip():
        return value.strip()
    return default


def source_of(name):
    value = os.environ.get(name)
    if value is not None and value.strip():
        return "environment"
    value = load_saved().get(name)
    if value is not None and value.strip():
        return "settings"
    return None


def number(name, default=0.0):
    try:
        return float(setting(name, str(default)))
    except ValueError:
        return default


def llm_settings():
    return {
        "model": setting("OPENAI_MODEL", DEFAULT_MODEL),
        "api_key": setting("OPENAI_API_KEY", ""),
        "price_input_per_m": number("OPENAI_PRICE_INPUT_PER_M", 0.0),
        "price_output_per_m": number("OPENAI_PRICE_OUTPUT_PER_M", 0.0),
    }


def prices_known():
    return bool(setting("OPENAI_PRICE_INPUT_PER_M") and setting("OPENAI_PRICE_OUTPUT_PER_M"))


def is_fake():
    return not llm_settings()["api_key"]


def database_url():
    url = setting("DATABASE_URL", "")
    if url:
        return url
    if setting("DB_HOST", ""):
        user = quote(setting("DB_USER", "postgres"), safe="")
        password = setting("DB_PASSWORD", "")
        login = f"{user}:{quote(password, safe='')}" if password else user
        host = setting("DB_HOST", "localhost")
        port = setting("DB_PORT", "5432")
        name = quote(setting("DB_NAME", "twenty_questions"), safe="")
        return f"postgresql://{login}@{host}:{port}/{name}"
    return f"sqlite:///{(data_dir() / 'twenty.db').as_posix()}"


def guess_smtp(address):
    domain = (address or "").rsplit("@", 1)[-1].lower()
    first = domain.split(".")[0] if domain else ""
    return SMTP_PROVIDERS.get(first, (None, None))


def build_smtp(user, password, host="", port="", sender=""):
    user = (user or "").strip()
    guessed_host, guessed_port = guess_smtp(user)
    host = (host or "").strip() or guessed_host
    try:
        port = int(str(port or "").strip() or guessed_port or 587)
    except ValueError:
        port = 587
    if not (user and password and host):
        return None
    return {"host": host, "port": port, "user": user, "password": password, "sender": (sender or "").strip() or user}


def smtp_config():
    return build_smtp(
        setting("SMTP_USER", ""),
        setting("SMTP_PASSWORD", ""),
        setting("SMTP_HOST", ""),
        setting("SMTP_PORT", ""),
        setting("SMTP_FROM", ""),
    )


def email_enabled():
    return smtp_config() is not None


def mask(secret):
    if not secret:
        return None
    return "••••" + secret[-4:]


def frontend_url():
    return setting("FRONTEND_URL", DEFAULT_FRONTEND_URL).rstrip("/")


def web_dir():
    candidates = []
    override = os.environ.get("TWENTY_WEB_DIR", "").strip()
    if override:
        candidates.append(Path(override))
    if FROZEN:
        candidates.append(Path(getattr(sys, "_MEIPASS", PACKAGE_DIR)) / "web")
    candidates.append(PROJECT_DIR / "frontend" / ".output" / "public")
    candidates.append(PACKAGE_DIR / "static")
    for folder in candidates:
        if (folder / "index.html").exists():
            return folder
    return PACKAGE_DIR / "static"


def clean_text(text):
    if text is None:
        return ""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    return re.sub(r"\s+", " ", text).strip()
