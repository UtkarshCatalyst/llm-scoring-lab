"""The arithmetic: pass rates, consistency, judge agreement, and real change versus noise."""
import random


def mean(values):
    """The average. True counts as 1 and False as 0, so this also gives a pass rate."""
    values = list(values)
    if not values:
        return 0.0
    return sum(values) / len(values)


def by_question(answers):
    """Group the marks: {"wifi": [True, False, True], ...}, one entry per repeat."""
    grouped = {}
    for answer in answers:
        question = answer["question_id"]
        if question not in grouped:
            grouped[question] = []
        grouped[question].append(answer["passed"])
    return grouped


def pass_rate(answers):
    """Share of answers that passed."""
    return mean(answer["passed"] for answer in answers)


def consistency(answers):
    """Share of questions where every repeat got the same mark, right or wrong."""
    steady = 0
    groups = by_question(answers)
    for marks in groups.values():
        if all(marks) or not any(marks):
            steady += 1
    return steady / len(groups)


def agreement(known, judged):
    """Compare the judge's marks with the known marks. Both are lists of True and False.

    wrong_passes matters most: it is the share of bad answers the judge let through.
    kappa is agreement after removing what two markers would agree on by luck.
    0 means no better than luck and 1 means perfect.
    """
    good = known.count(True)
    bad = known.count(False)
    same = wrong_passes = wrong_fails = 0
    for truth, mark in zip(known, judged):
        if truth == mark:
            same += 1
        elif mark:
            wrong_passes += 1
        else:
            wrong_fails += 1
    accuracy = same / len(known)

    # Luck: both say pass by chance, or both say fail by chance.
    both_pass = mean(known) * mean(judged)
    both_fail = (1 - mean(known)) * (1 - mean(judged))
    luck = both_pass + both_fail
    return {
        "accuracy": accuracy,
        "wrong_passes": wrong_passes / bad if bad else 0.0,
        "wrong_fails": wrong_fails / good if good else 0.0,
        "kappa": (accuracy - luck) / (1 - luck) if luck < 1 else 1.0,
    }


def change(baseline, candidate, rounds=10000, seed=7):
    """How much the pass rate moved, with a 95% range.

    Both runs answered the same questions, so each question is compared with
    itself. Then we ask: with a slightly different set of questions, would the
    result hold? We redraw the questions at random many times (a bootstrap) and
    keep the middle 95% of the results. Whole questions are redrawn, not single
    answers, because three repeats of one question are not three separate facts.
    """
    before, after = by_question(baseline), by_question(candidate)
    if set(before) != set(after):
        raise ValueError("The two runs did not answer the same questions.")
    moves = []
    for question in sorted(before):
        moves.append(mean(after[question]) - mean(before[question]))

    dice = random.Random(seed)
    draws = []
    for _ in range(rounds):
        redrawn = dice.choices(moves, k=len(moves))  # same number of questions, some twice, some missing
        draws.append(mean(redrawn))
    draws.sort()
    return {
        "change": mean(moves),
        "low": draws[int(0.025 * rounds)],
        "high": draws[int(0.975 * rounds) - 1],
    }


def decide(baseline, candidate, floor):
    """The quality gate. Returns (verdict, detail). Only "PASS" and "NOISE" let a change through."""
    moved = change(baseline, candidate)
    if pass_rate(candidate) < floor:
        return "BELOW FLOOR", moved
    if moved["high"] < 0:
        return "REGRESSION", moved
    if moved["low"] <= 0 <= moved["high"]:
        return "NOISE", moved
    return "PASS", moved
