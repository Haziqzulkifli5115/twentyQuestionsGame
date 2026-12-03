import json
import re

from . import rules


def reply(system, user):
    found = re.search(r"The secret is ([a-z]+)\.", system or "")
    if not found or found.group(1) not in rules.BY_ID:
        return "I do not know the secret."
    secret_id = found.group(1)
    if "one-sentence hint" in system.lower():
        return json.dumps({"hint": rules.fallback_hint(secret_id)})
    return json.dumps({"answer": rules.practice_answer(secret_id, user)})
