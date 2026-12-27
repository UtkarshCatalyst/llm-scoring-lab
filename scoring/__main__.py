"""Commands: python3 -m scoring exam | run | table | compare"""
import argparse
import json
import sys
import time
from pathlib import Path

from . import checks, data, judge, ollama, stats

RESULTS = data.ROOT / "results"
JUDGE = "qwen3.5:4b"


def percent(value):
    return f"{value * 100:.0f}%"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def exam(args):
    """Test the judge on answers whose right mark is already known."""
    asked = {q["id"]: q for q in data.questions()}
    items = [item for item in data.judge_exam() if item["split"] == args.split]
    verdicts = []
    for number, item in enumerate(items, 1):
        verdicts.append(judge.judge(args.judge, asked[item["question_id"]], item["answer"]))
        print(f"\rjudging {number}/{len(items)}", end="", file=sys.stderr)
    print(f"\nJudge {args.judge} on {len(items)} answers with known marks\n")
    print(f"{'':10}{'agrees':>8}{'kappa':>8}{'bad answers passed':>21}{'good answers failed':>21}")
    scores = {}
    for point in ("correct", "grounded"):
        score = stats.agreement([item[point] for item in items], [v[point] for v in verdicts])
        scores[point] = score
        print(f"{point:10}{percent(score['accuracy']):>8}{score['kappa']:>8.2f}"
              f"{percent(score['wrong_passes']):>21}{percent(score['wrong_fails']):>21}")
    print("\nWhere it was wrong:")
    for item, verdict in zip(items, verdicts):
        missed = [p for p in ("correct", "grounded") if item[p] != verdict[p]]
        if missed:
            print(f"- {item['answer']}\n  known fault: {item['fault']}. Judge got {' and '.join(missed)} wrong: {judge.explain(verdict)}")
    name = args.judge.replace(":", "-")
    save(RESULTS / f"judge-{args.split}-{name}.json",
         {"judge": args.judge, "split": args.split, "scores": scores,
          "items": [{**item, "verdict": v} for item, v in zip(items, verdicts)]})


def run(args):
    """Ask one model every question several times and mark each answer."""
    system = data.prompt(args.prompt).format(policy=data.policy())
    todo = data.questions()
    started = time.time()
    answers = []
    # All the answers first, then all the marking, so Ollama loads each model only once.
    for number, question in enumerate(todo, 1):
        for repeat in range(args.repeats):
            text = ollama.ask(args.model, system, question["question"], args.seed + repeat, 0.7)
            answers.append({"question_id": question["id"], "kind": question["kind"], "repeat": repeat, "answer": text})
        print(f"\ranswering {number}/{len(todo)}", end="", file=sys.stderr)
    lookup = {q["id"]: q for q in todo}
    marked = {}  # The judge repeats itself exactly, so an identical answer is only judged once.
    for number, answer in enumerate(answers, 1):
        question = lookup[answer["question_id"]]
        answer["key_fact"] = checks.has_key_fact(answer["answer"], question["must_match"])
        key = (question["id"], answer["answer"])
        if key not in marked:
            marked[key] = judge.judge(args.judge, question, answer["answer"])
        answer["judge"] = marked[key]
        answer["passed"] = answer["key_fact"] and answer["judge"]["correct"] and answer["judge"]["grounded"]
        print(f"\rmarking {number}/{len(answers)}   ", end="", file=sys.stderr)
    print(file=sys.stderr)
    name = args.name or f"{args.model.replace(':', '-')}_{args.prompt}"
    save(RESULTS / f"{name}.json",
         {"name": name, "model": args.model, "prompt": args.prompt, "judge": args.judge, "seed": args.seed,
          "repeats": args.repeats, "seconds": round(time.time() - started), "answers": answers})
    table([RESULTS / f"{name}.json"])


def table(paths):
    print(f"\n{'run':34}{'passed':>8}{'key fact':>10}{'correct':>9}{'grounded':>10}{'consistent':>12}{'to review':>11}")
    for path in paths:
        result = load(path)
        answers = result["answers"]
        print(f"{result['name']:34}{percent(stats.pass_rate(answers)):>8}"
              f"{percent(stats.mean(a['key_fact'] for a in answers)):>10}"
              f"{percent(stats.mean(a['judge']['correct'] for a in answers)):>9}"
              f"{percent(stats.mean(a['judge']['grounded'] for a in answers)):>10}"
              f"{percent(stats.consistency(answers)):>12}"
              f"{sum(a['key_fact'] != a['judge']['correct'] for a in answers):>11}")


def review(args):
    """Show the answers where the code check and the judge disagree. A person should read these."""
    asked = {q["id"]: q for q in data.questions()}
    for answer in load(args.run)["answers"]:
        if answer["key_fact"] != answer["judge"]["correct"]:
            print(f"\n{asked[answer['question_id']]['question']}\n  answer:     {answer['answer']}"
                  f"\n  right:      {asked[answer['question_id']]['reference']}"
                  f"\n  code check: {'pass' if answer['key_fact'] else 'fail'}"
                  f"\n  judge:      {'pass' if answer['judge']['correct'] else 'fail'}, {judge.explain(answer['judge'])}")


def compare(args):
    """The quality gate: did the new run really get worse, or is it noise?"""
    before, after = load(args.baseline), load(args.candidate)
    verdict, moved = stats.decide(before["answers"], after["answers"], args.floor)
    table([args.baseline, args.candidate])
    print(f"\nChange in pass rate: {moved['change'] * 100:+.0f} points "
          f"(95% range {moved['low'] * 100:+.0f} to {moved['high'] * 100:+.0f})")
    old, new = stats.by_question(before["answers"]), stats.by_question(after["answers"])
    for question in old:
        if stats.mean(new[question]) < stats.mean(old[question]):
            print(f"  worse: {question:18} {sum(old[question])}/{len(old[question])} to {sum(new[question])}/{len(new[question])}")
    meaning = {
        "PASS": "better than the baseline",
        "NOISE": "no change that this set of questions can tell apart from chance",
        "REGRESSION": "the whole range is below zero, so this is a real drop",
        "BELOW FLOOR": f"the pass rate is under the minimum of {percent(args.floor)}",
    }
    print(f"\n{verdict}: {meaning[verdict]}")
    return 0 if verdict in ("PASS", "NOISE") else 1


def main():
    parser = argparse.ArgumentParser(prog="python3 -m scoring", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    command = commands.add_parser("exam", help=exam.__doc__)
    command.add_argument("--judge", default=JUDGE)
    command.add_argument("--split", default="exam", choices=["practice", "exam"])

    command = commands.add_parser("run", help=run.__doc__)
    command.add_argument("--model", required=True)
    command.add_argument("--prompt", default="answer_v1")
    command.add_argument("--judge", default=JUDGE)
    command.add_argument("--repeats", type=int, default=3)
    command.add_argument("--seed", type=int, default=1)
    command.add_argument("--name", help="file name for the results")

    command = commands.add_parser("table", help="Show saved runs side by side.")
    command.add_argument("runs", nargs="+")

    command = commands.add_parser("review", help=review.__doc__)
    command.add_argument("run")

    command = commands.add_parser("compare", help=compare.__doc__)
    command.add_argument("baseline")
    command.add_argument("candidate")
    command.add_argument("--floor", type=float, default=0.0, help="lowest pass rate allowed, for example 0.6")

    args = parser.parse_args()
    if args.command == "table":
        return table(args.runs)
    return {"exam": exam, "run": run, "review": review, "compare": compare}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
