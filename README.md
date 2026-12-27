# LLM Scoring Lab

A small project that scores the answers of large language models (LLMs), and stops a change that makes them worse.
Everything runs on a laptop with free local models. The library, its rules and all the questions are made up.

## Why

Giving several models the same problem and picking the most consistent one is a good start.
But a model can be consistent and wrong. This project adds the missing part: a mark for every answer, a judge
that has been tested itself, and a gate that tells a real drop in quality from random noise.

## How it works

```mermaid
flowchart LR
  Q[24 questions<br/>and the rules] --> M[Model answers<br/>each one 3 times]
  M --> K[Code check:<br/>key fact there?]
  M --> J[Judge model:<br/>correct? grounded?]
  E[Judge exam:<br/>30 answers with known marks] -. tests .-> J
  K --> S[Pass rate and<br/>consistency]
  J --> S
  S --> G{Gate: worse than<br/>the baseline?}
  G -->|no, or noise| P[Change goes in]
  G -->|yes| X[Change is stopped]
```

| Score | Question it answers | Who decides |
| --- | --- | --- |
| Key fact | Is the right number, day or decision in the answer? | Code |
| Correct | Does it reach the same conclusion as the reference answer? | Judge model |
| Grounded | Do the rules support every statement in it? | Judge finds the rule for each statement, code decides |
| Consistent | Did all three tries get the same mark? | Code |

An answer passes when it gets the first three.

## Run it on a Mac

You need macOS 14 or newer, Python 3.9 or newer, and about 7 GB of free disk space for the three models.

1. Install [Ollama](https://ollama.com/download), which runs models on your own computer, and open it once.
2. In Terminal, download the judge and the smallest model:

   ```
   ollama pull qwen3.5:4b
   ollama pull llama3.2:1b
   ```

3. Go to the project folder and run the tests of the scoring code. They need no model:

   ```
   python3 -m pip install pytest
   python3 -m pytest -q
   ```

4. Score a model. The project itself uses only Python's standard library, so there is nothing else to install:

   ```
   python3 -m scoring run --model llama3.2:1b --name my-first-run
   ```

A full run is 72 answers plus the marking. It took about 27 minutes on 4 processor cores with no graphics chip,
so expect something similar on an Intel Mac and much less on an Apple silicon Mac.
Add `--repeats 1` for a quicker first look.

| Command | What it does |
| --- | --- |
| `python3 -m scoring exam` | Tests the judge on answers whose right mark is known |
| `python3 -m scoring run --model NAME` | Asks and scores one model, and saves every answer in `results/` |
| `python3 -m scoring table results/llama*.json` | Shows runs side by side |
| `python3 -m scoring review FILE` | Lists answers where the code check and the judge disagree, for a person to read |
| `python3 -m scoring compare OLD NEW` | The gate. Exits with an error when NEW is really worse |

## What the runs showed

These runs used the models as Ollama delivers them, on GitHub's servers.

**Can the judge be trusted?** `qwen3.5:4b` marked 30 answers whose right mark was already known:

| | Agrees | Kappa (0 is luck, 1 is perfect) | Bad answers it passed | Good answers it failed |
| --- | --- | --- | --- | --- |
| Correct | 93% | 0.87 | 7% | 7% |
| Grounded | 90% | 0.80 | 7% | 13% |

**Then the scores.** Each run is compared with the first row:

| Run | Passed | Consistent | Change (95% range) | Gate |
| --- | --- | --- | --- | --- |
| `llama3.2:3b` | 68% | 58% | baseline | |
| Same model and prompt again | 68% | 67% | 0 points (-7 to +7) | Noise, let through |
| Prompt that says "never say you are unsure" | 51% | 58% | -17 points (-31 to -4) | **Regression, stopped** |
| Swap to the smaller `llama3.2:1b` | 42% | 54% | -26 points (-43 to -11) | **Regression, stopped** |

- **Consistent is not the same as right.** The smaller model was nearly as consistent as the baseline and far less often right.
  It got 8 of the 24 questions wrong all three times.
- **Scores wobble by themselves.** Running the same thing twice moved three questions down, although the total stayed the same.
  A third run on another machine passed 61% (-15 to 0). The gate let it through, but only just.
- **Refusing to guess is hard.** The baseline passed all 18 simple lookups, but only 7 of 18 answers to questions the rules don't cover.
- **Code and judge catch different things.** To "What is the Wi-Fi password?" a model said "The library doesn't provide Wi-Fi."
  The code check passed it. The judge marked it as not grounded, because no rule says that.
- **The gate caught a mistake in this project.** The first baseline came from a different download of the same models. When GitHub
  ran Ollama's version, the pass rate fell by 11 points. The judge's download came with a setting that punishes repeated words,
  which hurts a judge that has to copy rules: on its exam, "grounded" was down to 83%.
  Now `scoring/ollama.py` spells out every setting, and it scores 90%.

## Choices worth knowing

- **Yes or no, not 1 to 10.** Small models give shaky grades but steady yes/no marks.
- **The judge must show its work.** Asked for one yes/no on "grounded", the small judges I tried
  either let invented extras through or failed good answers. Now the judge matches each statement to a rule, and code fails the answer if any statement has none.
- **The judge comes from a different model family** than the models it marks, because a judge can favor its own style.
- **A broken judge reply counts as a fail**, so a fault can never look like a pass.
- **The gate redraws questions, not answers.** Three tries at one question are not three separate facts.
  It resamples whole questions 10,000 times (a bootstrap) and keeps the middle 95% as the range.

## Limits

- The judge fails some good answers, mostly on "grounded", so the true pass rates are probably a little higher.
- 24 questions can only catch large drops. Small ones will be reported as noise.
- The questions and the judge exam were written for this project. Real use needs real questions, and people to mark real answers.
- The judge exam was also written with short, clear faults. Long or subtle answers would be harder to judge.
- "Noise" means "can't tell", not "nothing changed".

Built with AI assistance (Claude Code).
