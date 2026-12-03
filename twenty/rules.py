import re
import secrets

from . import settings

MAX_QUESTIONS = 20
HINT_AFTER = 10
MAX_LINE = 200
MIN_LINE = 2

SECRETS = [
    {"id": "elephant", "name": "elephant", "aliases": ["elephants"], "category": "animal",
     "facts": ["it is an animal", "it is very big", "it has a trunk", "it has four legs",
               "it is grey", "it has big ears", "it lives in Africa or Asia", "it eats plants"]},
    {"id": "penguin", "name": "penguin", "aliases": ["penguins"], "category": "animal",
     "facts": ["it is an animal", "it is a bird", "it cannot fly", "it swims very well",
               "it is black and white", "it lives where it is cold", "it eats fish", "it waddles"]},
    {"id": "pizza", "name": "pizza", "aliases": ["pizzas"], "category": "food",
     "facts": ["it is a food", "it is round and flat", "it has cheese on top", "it is baked in an oven",
               "it comes from Italy", "it is eaten in slices", "it often has tomato sauce"]},
    {"id": "banana", "name": "banana", "aliases": ["bananas"], "category": "food",
     "facts": ["it is a food", "it is a fruit", "it is yellow when ripe", "it is long and curved",
               "it has a peel", "it grows in bunches", "monkeys like to eat it"]},
    {"id": "bicycle", "name": "bicycle", "aliases": ["bicycles", "bike", "bikes"], "category": "object",
     "facts": ["it is an object", "it has two wheels", "it has pedals", "you ride it",
               "it has handlebars", "it has a chain", "it has no engine"]},
    {"id": "guitar", "name": "guitar", "aliases": ["guitars"], "category": "object",
     "facts": ["it is an object", "it is a musical instrument", "it has strings",
               "you play it with your fingers", "it is often made of wood", "it has a long neck",
               "it can be electric"]},
    {"id": "umbrella", "name": "umbrella", "aliases": ["umbrellas", "brolly"], "category": "object",
     "facts": ["it is an object", "it keeps you dry in the rain", "it folds up", "it has a handle",
               "it opens like a dome", "you carry it in your hand"]},
    {"id": "pyramid", "name": "pyramid", "aliases": ["pyramids"], "category": "place",
     "facts": ["it is a place", "it is very old", "it is made of stone", "it has four triangle sides",
               "it is in Egypt", "it was built as a tomb", "it is very tall", "it stands in the desert"]},
    {"id": "moon", "name": "moon", "aliases": ["moons"], "category": "place",
     "facts": ["it is a place", "it is in space", "it goes round the Earth", "it shines at night",
               "it has craters", "astronauts have walked on it", "its shape seems to change in the sky"]},
    {"id": "telescope", "name": "telescope", "aliases": ["telescopes"], "category": "object",
     "facts": ["it is an object", "it makes far things look closer", "it is used to look at stars",
               "it has lenses or mirrors", "it is shaped like a long tube", "you look through it"]},
]

BY_ID = {secret["id"]: secret for secret in SECRETS}

SMALL_WORDS = {
    "a", "an", "the", "is", "it", "its", "it's", "does", "do", "did", "have", "has", "had",
    "can", "could", "would", "will", "should", "be", "are", "was", "were", "of", "to", "in",
    "on", "at", "for", "with", "and", "or", "you", "your", "i", "me", "my", "this", "that",
    "what", "how", "when", "where", "who", "which", "very", "often", "made", "thing",
    "something", "use", "used", "usually", "like", "look", "there", "they", "them", "any",
    "some", "not", "no", "yes", "if", "as", "by", "from", "into", "than", "more", "most",
}

ARTICLES = ("a ", "an ", "the ")


class BadMove(Exception):
    pass


def get_secret(secret_id):
    if secret_id not in BY_ID:
        raise BadMove("Unknown secret.")
    return BY_ID[secret_id]


def pick_secret():
    return secrets.choice(SECRETS)["id"]


def clean_line(text):
    line = settings.clean_text(text)
    if len(line) < MIN_LINE:
        raise BadMove(f"Please type at least {MIN_LINE} characters.")
    if len(line) > MAX_LINE:
        raise BadMove(f"Please keep it to {MAX_LINE} characters or fewer.")
    return line


def normal(text):
    text = settings.clean_text(text).lower()
    text = re.sub(r"[^a-z0-9\s-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for article in ARTICLES:
        if text.startswith(article):
            text = text[len(article):]
            break
    return text


def names(secret_id):
    secret = get_secret(secret_id)
    return [secret["name"], *secret["aliases"]]


def is_correct(secret_id, guess):
    return normal(guess) in names(secret_id)


def mentions_secret(secret_id, text):
    for name in names(secret_id):
        if re.search(rf"\b{re.escape(name)}\b", text or "", re.IGNORECASE):
            return True
    return False


def fallback_hint(secret_id):
    secret = get_secret(secret_id)
    facts = [fact for fact in secret["facts"][1:] if not mentions_secret(secret_id, fact)]
    fact = secrets.choice(facts or secret["facts"])
    return fact[0].upper() + fact[1:] + "."


def words(text):
    found = set()
    for word in re.findall(r"[a-z']+", (text or "").lower()):
        if word in SMALL_WORDS:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        found.add(word)
    return found


def practice_answer(secret_id, question):
    secret = get_secret(secret_id)
    fact_words = set()
    for fact in secret["facts"]:
        fact_words |= words(fact)
    return "yes" if words(question) & fact_words else "no"
