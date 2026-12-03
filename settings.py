import re
from pathlib import Path
from urllib.parse import quote

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"

_values = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}


def setting(name, default=""):
    value = _values.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def number(name, default=0.0):
    try:
        return float(setting(name, str(default)))
    except ValueError:
        return default


def llm_settings():
    return {
        "provider": "openai",
        "model": setting("OPENAI_MODEL", "gpt-6-luna"),
        "api_key": setting("OPENAI_API_KEY", ""),
        "price_input_per_m": number("OPENAI_PRICE_INPUT_PER_M", 0.0),
        "price_output_per_m": number("OPENAI_PRICE_OUTPUT_PER_M", 0.0),
    }


def is_fake():
    return not llm_settings()["api_key"]


def database_url():
    url = setting("DATABASE_URL", "")
    if url:
        return url
    user = quote(setting("DB_USER", "postgres"), safe="")
    password = setting("DB_PASSWORD", "")
    login = f"{user}:{quote(password, safe='')}" if password else user
    host = setting("DB_HOST", "localhost")
    port = setting("DB_PORT", "5432")
    name = quote(setting("DB_NAME", "twenty_questions"), safe="")
    return f"postgresql://{login}@{host}:{port}/{name}"


def test_database_url():
    return setting("TEST_DATABASE_URL", "") or database_url()


def frontend_url():
    return setting("FRONTEND_URL", "http://localhost:3000").rstrip("/")


def clean_text(text):
    if text is None:
        return ""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    return re.sub(r"\s+", " ", text).strip()
