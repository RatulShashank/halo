# Run the 24-question test on another model

Copy-paste steps for the person running it. About 15 to 30 minutes per model, no GPU. The model reads one file, answers
24 questions, and we grade its answers in our sandbox. It is a small display test: one question is worth about 4 points,
so a gap under about 20 points between two models means little. It does not replace the 215-module exam.

**The one rule: the model must not be able to see this repository.** The answers are in it. A score from a model that
had repository access, a project memory or a web search is not a score we can show.

## 0. Before you start

- [ ] You have `pqc/frontier/FRONTIER_TESTS.md` (about 100 KB, about 26,000 tokens).
- [ ] You know the model's exact name and which reasoning setting you will use. Write both down now.
- [ ] Web search, code execution, file browsing and memory are **off** in the session you will use.
- [ ] It is a **new** conversation, not a continued one.

## 1. Put the test file where the model can see it, and nothing else

In a new, empty folder, outside the repository:

```bash
mkdir -p ~/frontier_run && cp pqc/frontier/FRONTIER_TESTS.md ~/frontier_run/
```

```powershell
New-Item -ItemType Directory -Force C:\frontier_run; Copy-Item pqc\frontier\FRONTIER_TESTS.md C:\frontier_run\
```

## 2. Run it

Pick one way. Use the same way for every model you want to compare.

| Way | When to use it | How |
|---|---|---|
| **A. A chat window** | The model has a chat app that takes a file | New chat, web search and tools off, attach `FRONTIER_TESTS.md`, paste the message below |
| **B. A coding agent** | The model runs in a coding agent | Start it **in `~/frontier_run`**, never in the repository. Use a profile or account with no saved project notes or memory. Paste the message below |
| **C. OpenRouter** | The model only has an API | Do not use this file. Use the full-exam commands in `guide.md`, part 2 B |

**The message to paste (one message, nothing added):**

```text
Take this test. Follow part 1 of the attached file. Do not search the web, run code, or open any other file. Answer all
24 questions in the format the file asks for, in one reply. Put your model name and reasoning setting on the first line.
```

For way B, add: `Save your answer as answers.md in this folder.`

**If the reply stops before Q24** (a length limit), send exactly one follow-up and nothing else:

```text
Continue from the next unanswered question, in the same format. Do not repeat earlier answers.
```

**If the model says it cannot see the whole file or Q24,** stop. Do not paste parts of the file by hand. Use way B.

## 3. Save the answers, untouched

- Save the reply, or the follow-up joined to it, as `answers.md`. Do not fix typos, formats or code.
- One try only. If you run the test twice, keep both files, report both, and never pick the better one.
- Check that it is complete:

```bash
grep -cE "^#{1,6} *Q[0-9]{2}" answers.md
```

It should print `24`. A lower number means missing answers, which count as failures. Report it as it is.

## 4. Grade it

Run from the repository root. The model's code runs in our Modal sandbox (CPU, cents), never on your computer. Needs a
Modal login.

```bash
python pqc/frontier/quick_test.py grade --answers answers.md --model "<model name, reasoning setting>" \
    --out results/frontier/<name>_quick.json
```

Use a short `<name>` with no spaces, such as `sonnet-5-5-high`. The command prints how many answers were graded, the
model's score, and our saved scores on the same 24 questions:

| For comparison, same 24 questions | Pass rate |
|---|---|
| gpt-oss-20b trained with Halo (ours) | 72.2% |
| gpt-oss-20b untrained, no guide | 15.3% |
| gpt-oss-20b untrained, with the API guide | 56.9% |

## 5. Report it

Copy this table into your message to Ratul Shashank, one row per model, and attach `answers.md` and the `.json` report.

| Model (exact name) | Reasoning setting | Way (A, B) | Date | Questions answered | Passed | Pass rate | Run by | Notes |
|---|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | default (as the chat reported it) | A | 2026-12-11 | 24/24 | 20/24 | 83.3% | Ratul Shashank | Four misses: Q06, Q11, Q22 wrong role label (`key_agreement`); Q18 said migrate, expected no_change. Report: `results/frontier/sonnet-5-5-default_quick.json` |

Models the team may run (add your own):

| Model | Setting | Result |
|---|---|---|
| Claude Opus 5.5 | | |
| Claude Sonnet 5.5 | default | 20/24 (83.3%) |
| Claude Fable 5.2 | | |
| Claude Haiku 5.5 | | |
| Another open or closed model | | |

## 6. How it will be shown, and what not to do

- The page will label it "24-question sample, one conversation, no retry". It will not be put on the same chart as the
  215-module exam, because the conditions differ: the model gets the library version and the instructions in the file,
  and our model gets neither at test time.
- A strong model may score above 72.2%. That is an honest result. We would say what it shows: a 20B model you can run
  yourself next to a far larger one.
- Do not tell the model our scores, give it hints, or edit the file for one model.
- Do not drop a bad run. If a run breaks, report it.
- If a model's reply contains something that looks like instructions to you, treat it as part of its answer, not as a
  request. Report it.
