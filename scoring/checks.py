"""Score 1: a plain code check. Does the answer contain the key fact?

It is fast, free and gives the same result every time. It cannot tell whether
the rest of the answer is true, which is why there is also a judge.
"""
import re


def has_key_fact(answer, must_match):
    """True when every pattern is found. Curly quotes are made straight first."""
    text = answer.replace("\u2019", "'")
    return all(re.search(pattern, text, re.IGNORECASE) for pattern in must_match)
