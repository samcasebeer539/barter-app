"""Filtering objectionable text before it's posted (App Store guideline 1.2:
apps with user content need "a method for filtering objectionable
material from being posted"). Runs on everything people write that others
see: names, profiles, posts, questions, answers, reviews, saved locations.
Not on reports, which may need to quote what was said.

Deliberately short: slurs, the strongest profanity, explicit sexual terms
and self-harm taunts. Mild swearing ("hell of a deal", "damn good") and
words with ordinary meanings ("screw driver", "pussy willow", "cock" for a
rooster) are allowed, and so are identity words ("gay", "lesbian", "trans"),
which naive filters wrongly block. Reports and blocking handle the rest.

Spellings that dodge plain matching are caught too: f*ck, fvck, fuuuck,
f.u.c.k, sh1t, and the like.
"""
import re
import unicodedata

# Matched at the start of a word, so endings are covered too
# (fuck -> fucking, fucker). Only roots that never begin an innocent word.
_STEMS = [
    "fuck", "fck", "motherfuck", "cunt", "faggot", "tranny", "wetback", "raghead", "towelhead",
    "whore", "cocksuck", "dickhead", "asshole", "dildo", "rapist", "pedophil", "paedophil",
    "blowjob", "handjob",
]
# Matched only as whole words, endings listed: as stems they'd hit
# innocent words (shiitake, spice, chinking, retardant, Pornchai, Fukuoka).
_WORDS = [
    "fuk", "fuking", "fuker", "shit", "shits", "shitty", "shitting", "shithead", "bullshit",
    "nigger", "niggers", "nigga", "niggas", "niggaz", "fag", "fags", "retard", "retards", "retarded",
    "kike", "kikes", "spic", "spics", "chink", "chinks", "gook", "gooks", "beaner", "beaners",
    "bitch", "bitches", "bitchy", "slut", "sluts", "slutty", "porn", "porno", "pornography", "pornographic",
    "rape", "raped", "raping", "nazi", "nazis", "kys", "jizz", "twat", "twats", "wank", "wanker", "wankers",
]
# Whole phrases.
_PHRASES = ["kill yourself", "kill urself", "go die", "neck yourself"]

# Look-alike characters people swap in.
_LOOKALIKES = str.maketrans({"0": "o", "1": "i", "!": "i", "|": "i", "3": "e", "4": "a", "@": "a",
                             "5": "s", "$": "s", "7": "t", "+": "t", "8": "b", "9": "g", "v": "u"})


def _squash(word):
    """Collapse repeated letters (fuuuck -> fuck, faggot -> fagot)."""
    return re.sub(r"(.)\1+", r"\1", word)


_STEM_FORMS = {_squash(s.translate(_LOOKALIKES)) for s in _STEMS}
_WORD_FORMS = {_squash(w.translate(_LOOKALIKES)) for w in _WORDS}
_PHRASE_FORMS = [" ".join(_squash(w.translate(_LOOKALIKES)) for w in p.split()) for p in _PHRASES]


def _words(text):
    # Accents off (fück -> fuck), lower case, look-alikes swapped.
    plain = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in plain if not unicodedata.combining(c) and unicodedata.category(c) not in ("Mn", "Me", "Cf")).lower()
    plain = plain.translate(_LOOKALIKES)
    # Letters split by symbols or spaces one at a time (f*ck, f.u.c.k, f u c k):
    # join single letters and drop symbols inside words.
    plain = re.sub(r"(?<=\w)[*._\-'`]+(?=\w)", "", plain)
    tokens = re.findall(r"[a-z]+", plain)
    joined, run = [], []
    for t in tokens + [""]:
        if len(t) == 1:
            run.append(t)
            continue
        if len(run) >= 3:
            joined.append("".join(run))
        else:
            joined.extend(run)
        run = []
        if t:
            joined.append(t)
    return [_squash(t) for t in joined]


def is_objectionable(text):
    if not isinstance(text, str) or not text.strip():
        return False
    words = _words(text)
    for w in words:
        if w in _WORD_FORMS or any(w.startswith(s) for s in _STEM_FORMS):
            return True
    sentence = " ".join(words)
    return any(re.search(rf"\b{re.escape(p)}\b", sentence) for p in _PHRASE_FORMS)
