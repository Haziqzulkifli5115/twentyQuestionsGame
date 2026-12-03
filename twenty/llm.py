import json
import re
import time
from functools import lru_cache

from pydantic import ValidationError

from . import meter, practice, settings


class BadReply(Exception):
    pass


class KeyProblem(Exception):
    pass


class ModelUnavailable(Exception):
    pass


@lru_cache(maxsize=4)
def _client(model, api_key):
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=model, api_key=api_key, max_retries=1, timeout=60)


def get_llm():
    config = settings.llm_settings()
    return _client(config["model"], config["api_key"])


def explain(error):
    try:
        import openai
    except ImportError:
        return None
    model = settings.llm_settings()["model"]
    if isinstance(error, openai.AuthenticationError):
        return KeyProblem("OpenAI rejected the API key. Check it in Settings.")
    if isinstance(error, openai.PermissionDeniedError):
        return KeyProblem(f"This API key may not use the model {model}. Check the key or the model in Settings.")
    if isinstance(error, openai.NotFoundError):
        return KeyProblem(f"The model {model} was not found for this key. Change the model in Settings.")
    if isinstance(error, openai.RateLimitError):
        if "insufficient_quota" in str(error):
            return KeyProblem("Your OpenAI account has no credit left. Add credit at platform.openai.com or use another key in Settings.")
        return ModelUnavailable("OpenAI is busy right now. Wait a moment and try again.")
    if isinstance(error, openai.APIConnectionError):
        return ModelUnavailable("Could not reach OpenAI. Check your internet connection and try again.")
    if isinstance(error, openai.APIStatusError):
        return ModelUnavailable(f"OpenAI returned an error ({error.status_code}). Try again.")
    return None


def test_key(api_key, model):
    if not (api_key or "").strip():
        raise KeyProblem("Paste your OpenAI API key first.")
    try:
        from openai import OpenAI

        OpenAI(api_key=api_key.strip(), timeout=20, max_retries=0).models.retrieve(model)
    except Exception as error:
        problem = explain(error)
        if isinstance(problem, KeyProblem) and "not found" in str(problem):
            problem = KeyProblem(f"The key works, but the model {model} was not found. Pick another model under Advanced.")
        if problem is not None:
            raise problem from error
        raise ModelUnavailable("Could not check the key. Try again.") from error
    return True


def text_of(content):
    if isinstance(content, str):
        return content
    parts = []
    for part in content or []:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text":
            parts.append(part.get("text", ""))
    return "".join(parts)


def ask(system, user):
    if settings.is_fake():
        return practice.reply(system, user)
    start = time.perf_counter()
    try:
        result = get_llm().invoke([("system", system), ("human", user)])
    except Exception as error:
        problem = explain(error)
        if problem is not None:
            raise problem from error
        raise
    seconds = time.perf_counter() - start
    usage = getattr(result, "usage_metadata", None) or {}
    meter.record(int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)), seconds)
    return text_of(result.content)


def ask_json(system, user, shape, tries=2):
    fields = ", ".join(shape.model_fields)
    full_system = f"{system}\nReply with only a JSON object with the fields {fields}."
    for attempt in range(tries):
        if attempt:
            meter.retry()
        text = ask(full_system, user)
        found = re.search(r"\{.*\}", text or "", re.DOTALL)
        if not found:
            continue
        try:
            return shape.model_validate(json.loads(found.group(0)))
        except (json.JSONDecodeError, ValidationError):
            continue
    raise BadReply("The model did not give a usable answer.")
