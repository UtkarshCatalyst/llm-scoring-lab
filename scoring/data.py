"""Loads the rules, the questions, the prompts and the judge exam."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def policy():
    return (ROOT / "data" / "policy.md").read_text(encoding="utf-8")


def questions():
    return json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))


def judge_exam():
    return json.loads((ROOT / "data" / "judge_exam.json").read_text(encoding="utf-8"))


def prompt(name):
    return (ROOT / "prompts" / f"{name}.txt").read_text(encoding="utf-8")
