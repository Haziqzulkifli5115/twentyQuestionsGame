import contextvars
from contextlib import contextmanager

from . import settings


class Usage:
    def __init__(self):
        self.calls = 0
        self.retries = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.call_seconds = []

    def add(self, input_tokens, output_tokens, seconds):
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.call_seconds.append(seconds)

    @property
    def seconds(self):
        return sum(self.call_seconds)

    @property
    def cost_usd(self):
        return cost_of(self.input_tokens, self.output_tokens)


_active = contextvars.ContextVar("twenty_meters", default=())


def cost_of(input_tokens, output_tokens):
    config = settings.llm_settings()
    return (
        input_tokens / 1_000_000 * config["price_input_per_m"]
        + output_tokens / 1_000_000 * config["price_output_per_m"]
    )


@contextmanager
def meter():
    usage = Usage()
    token = _active.set(_active.get() + (usage,))
    try:
        yield usage
    finally:
        _active.reset(token)


def record(input_tokens, output_tokens, seconds):
    for usage in _active.get():
        usage.add(input_tokens, output_tokens, seconds)
    print(
        f"[llm] {input_tokens} input + {output_tokens} output tokens, {seconds:.2f}s, "
        f"${cost_of(input_tokens, output_tokens):.6f}",
        flush=True,
    )


def retry():
    for usage in _active.get():
        usage.retries += 1
