"""Score 2: a second model reads the answer and marks it against a rubric.

The rubric has two yes/no points. A small model, like a person, marks yes/no
more steadily than a grade from 1 to 10.

  correct    the answer reaches the same conclusion as the reference answer
  grounded   the rules support every statement in the answer

For "grounded" the judge splits the answer into statements and finds the rule
behind each one. This code then makes the decision: one unsupported statement
fails the answer. Asked for a single yes/no, the small judges I tried either let
invented extras through or failed good answers.
"""
import json

from . import data, ollama

SCHEMA = {
    "type": "object",
    "properties": {
        "statements": {
            "type": "array",
            "minItems": 1,
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "statement": {"type": "string"},
                    "rule": {"type": "string"},
                    "supported": {"type": "boolean"},
                },
                "required": ["statement", "rule", "supported"],
            },
        },
        "correct": {"type": "boolean"},
    },
    "required": ["statements", "correct"],
}


def read_verdict(reply):
    """Turn the judge's JSON into {"correct", "grounded", "unsupported"}."""
    try:
        verdict = json.loads(reply)
        statements = verdict["statements"]
        unsupported = [s["statement"] for s in statements if s["supported"] is not True]
        return {
            "correct": verdict["correct"] is True,
            "grounded": bool(statements) and not unsupported,
            "unsupported": unsupported,
        }
    except (ValueError, KeyError, TypeError):
        return broken(reply)


def broken(detail):
    """An unreadable verdict counts as a fail, so a broken judge can never hand out passes."""
    return {"correct": False, "grounded": False, "unsupported": [f"unreadable verdict: {detail[:80]}"]}


def judge(model, question, answer):
    """Ask the judge model about one answer."""
    text = data.prompt("judge").format(
        policy=data.policy(), question=question["question"], reference=question["reference"], answer=answer
    )
    try:
        return read_verdict(ollama.ask(model, None, text, seed=1, temperature=0, schema=SCHEMA, longest=600))
    except ollama.ModelError as error:
        return broken(str(error))


def explain(verdict):
    """One line for a person to read."""
    if verdict["unsupported"]:
        return "not in the rules: " + "; ".join(verdict["unsupported"])
    return "every statement is in the rules"
