import contextvars
import json
import re
from contextlib import contextmanager
from functools import lru_cache

from pydantic import ValidationError

import practice
import settings


class BadReply(Exception):
    pass


class Usage:
    def __init__(self):
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def add(self, input_tokens, output_tokens):
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens

    @property
    def cost_usd(self):
        return cost_of(self.input_tokens, self.output_tokens)


_meter = contextvars.ContextVar("llm_meter", default=None)


def cost_of(input_tokens, output_tokens):
    config = settings.llm_settings()
    return (
        input_tokens / 1_000_000 * config["price_input_per_m"]
        + output_tokens / 1_000_000 * config["price_output_per_m"]
    )


@contextmanager
def meter():
    usage = Usage()
    token = _meter.set(usage)
    try:
        yield usage
    finally:
        _meter.reset(token)


def record(input_tokens, output_tokens):
    usage = _meter.get()
    if usage is not None:
        usage.add(input_tokens, output_tokens)
    print(
        f"[llm] {input_tokens} input + {output_tokens} output tokens = ${cost_of(input_tokens, output_tokens):.6f}",
        flush=True,
    )


@lru_cache(maxsize=1)
def get_llm():
    from langchain.chat_models import init_chat_model

    config = settings.llm_settings()
    return init_chat_model(config["model"], model_provider=config["provider"], api_key=config["api_key"])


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
    result = get_llm().invoke([("system", system), ("human", user)])
    usage = getattr(result, "usage_metadata", None) or {}
    record(int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)))
    return text_of(result.content)


def ask_json(system, user, shape, tries=2):
    fields = ", ".join(shape.model_fields)
    full_system = f"{system}\nReply with only a JSON object with the fields {fields}."
    for _ in range(tries):
        text = ask(full_system, user)
        found = re.search(r"\{.*\}", text or "", re.DOTALL)
        if not found:
            continue
        try:
            return shape.model_validate(json.loads(found.group(0)))
        except (json.JSONDecodeError, ValidationError):
            continue
    raise BadReply("The model did not give a usable answer.")
