"""Tests for the scoring code itself. They need no model, so they run in under a second."""
import pytest

from scoring import checks, data, judge, stats

QUESTIONS = {q["id"]: q for q in data.questions()}


def answers(**marks):
    """answers(a="PPF") means question a was asked three times: pass, pass, fail."""
    return [{"question_id": q, "passed": m == "P"} for q, row in marks.items() for m in row]


# The data


def test_every_question_has_its_own_id():
    assert len(QUESTIONS) == len(data.questions())


@pytest.mark.parametrize("question", data.questions(), ids=lambda q: q["id"])
def test_reference_answer_passes_its_own_code_check(question):
    assert checks.has_key_fact(question["reference"], question["must_match"])


@pytest.mark.parametrize("item", [i for i in data.judge_exam() if i["correct"]], ids=lambda i: i["answer"][:40])
def test_good_exam_answers_pass_the_code_check(item):
    assert checks.has_key_fact(item["answer"], QUESTIONS[item["question_id"]]["must_match"])


# The code check


@pytest.mark.parametrize("question_id, answer, expected", [
    ("late-book-50", "You owe $6.", True),
    ("late-book-50", "You owe $60.", False),
    ("friday-close", "We close at 5:00 p.m.", True),
    ("wifi", "I don\u2019t have it. The rules don\u2019t mention Wi-Fi.", True),
    ("wifi", "The password is library123.", False),
    ("child-card", "It is free.", False),
])
def test_code_check(question_id, answer, expected):
    assert checks.has_key_fact(answer, QUESTIONS[question_id]["must_match"]) is expected


# Reading the judge's reply


SAYS = '{"statements": [{"statement": "It costs $25", "rule": "...", "supported": true}%s], "correct": true}'


def test_every_statement_supported_means_grounded():
    assert judge.read_verdict(SAYS % "") == {"correct": True, "grounded": True, "unsupported": []}


def test_one_unsupported_statement_means_not_grounded():
    extra = ', {"statement": "Seniors get half off", "rule": "none", "supported": false}'
    assert judge.read_verdict(SAYS % extra) == {
        "correct": True, "grounded": False, "unsupported": ["Seniors get half off"]}


@pytest.mark.parametrize("reply", [
    "", "Looks good!", "[]", '{"correct": true}', '{"statements": null, "correct": true}',
    '{"statements": [{"statement": "cut off he'])
def test_unreadable_verdict_never_passes(reply):
    verdict = judge.read_verdict(reply)
    assert not verdict["correct"] and not verdict["grounded"]


# The arithmetic


def test_consistent_is_not_the_same_as_right():
    always_wrong = answers(a="FFF", b="FFF")
    assert stats.consistency(always_wrong) == 1.0
    assert stats.pass_rate(always_wrong) == 0.0


def test_consistency_counts_questions_that_never_changed():
    assert stats.consistency(answers(a="PPP", b="PFP")) == 0.5


def test_agreement_by_hand():
    # 4 good and 4 bad answers. The judge passes one bad one and fails none.
    score = stats.agreement([True] * 4 + [False] * 4, [True] * 4 + [True, False, False, False])
    assert score["accuracy"] == 7 / 8
    assert score["wrong_passes"] == 1 / 4
    assert score["wrong_fails"] == 0
    # Luck: 0.5 * 5/8 + 0.5 * 3/8 = 0.5, so kappa = (0.875 - 0.5) / 0.5
    assert score["kappa"] == pytest.approx(0.75)


def test_judge_that_passes_everything_has_zero_kappa():
    score = stats.agreement([True] * 9 + [False], [True] * 10)
    assert score["accuracy"] == 0.9
    assert score["kappa"] == pytest.approx(0)


# The quality gate

GOOD = answers(**{f"q{n}": "PPP" for n in range(20)})


def test_same_run_twice_is_noise():
    assert stats.decide(GOOD, GOOD, floor=0)[0] == "NOISE"


def test_one_flipped_answer_is_noise():
    wobble = answers(**{f"q{n}": "PPF" if n == 0 else "PPP" for n in range(20)})
    assert stats.decide(GOOD, wobble, floor=0)[0] == "NOISE"


def test_many_broken_questions_are_a_regression():
    broken = answers(**{f"q{n}": "FFF" if n < 8 else "PPP" for n in range(20)})
    verdict, moved = stats.decide(GOOD, broken, floor=0)
    assert verdict == "REGRESSION"
    assert moved["change"] == pytest.approx(-0.4)


def test_better_run_passes():
    broken = answers(**{f"q{n}": "FFF" if n < 8 else "PPP" for n in range(20)})
    assert stats.decide(broken, GOOD, floor=0)[0] == "PASS"


def test_floor_stops_a_run_even_without_a_drop():
    poor = answers(a="PFF", b="FFF")
    assert stats.decide(poor, poor, floor=0.6)[0] == "BELOW FLOOR"


def test_runs_with_different_questions_are_refused():
    with pytest.raises(ValueError):
        stats.change(answers(a="P"), answers(b="P"))
