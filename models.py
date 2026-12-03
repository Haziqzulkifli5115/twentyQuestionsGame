from typing import Literal

from pydantic import BaseModel, Field


class Reply(BaseModel):
    answer: Literal["yes", "no", "sometimes", "unclear"]


class Hint(BaseModel):
    hint: str = Field(max_length=200)
