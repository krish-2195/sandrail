# Krish’s work on Sandrail

1 January 2027 · Krish

Krish added seven things to [Sandrail](https://github.com/KaranPatel001/sandrail), Karan’s tool for testing AI coding agents. The biggest one makes its grader much harder to fool: a cheat that got a clean pass on 14 of 20 bugs now gets 0 of 20. The work was done from 28 December 2026 to 1 January 2027. It is on [Krish’s fork](https://github.com/krish-2195/sandrail) and is not part of Sandrail yet.

## The work at a glance

| Addition | What it does | Result |
| --- | --- | --- |
| Search tool | Lets an AI search the code it is fixing | Works without `grep`; all 312 tests pass |
| Trap tests | Catch code that fakes its test results | Closed a hole that worked on all 12 starter tasks |
| `sandrail attack` | Tries known cheats on the grader | 111 working cheats tried, 0 got through |
| `--jobs` | Works on several tasks at once | In a trial, 8 tasks took 43 seconds, down from 137 |
| Windows and Python 3.13 checks | Test every change on four set-ups | All four pass |
| Eight real bugs | Add bugs from real open-source projects | Every correct fix passes, all 17 wrong fixes fail |
| Hard-to-spot traps | Stop cheats that recognise a trap | 0 clean passes for the smart cheat, 0 correct fixes blamed |

Every cheat in these tests was written for this project. No real AI has tried to beat the grader yet. The section “What is not proven yet” has the full list.

## How Sandrail works

Sandrail is like an exam for AI coding agents. Each question is a small project with a bug in it.

1. The AI gets the project and a bug report. It reads the code, changes it and can run the tests it can see.
2. Sandrail copies the AI’s changes into a fresh project.
3. Sandrail adds **hidden tests** that the AI never saw, and runs them.
4. If every hidden test passes and nothing looks like cheating, the AI gets a **clean pass**.

An AI can also try to make the tests look green without fixing the bug. Sandrail already stopped four ways of doing that. Most of Krish’s work makes this part stronger, with one rule: a correct fix must never be failed or called a cheat because of the grader, and a cheat must never pass.

## The additions, one by one

The hard-to-spot traps have their own section below.

### Search tool

**Problem:** an AI had no built-in way to search the code. It had to use `grep`, which isn’t on every computer.

**What was added:** a `search` tool. The AI gives it a pattern, and gets back each matching line with its file and line number. It stops after 500 matches and never reads outside the project. It answers [issue #2](https://github.com/KaranPatel001/sandrail/issues/2).

**Known limit:** a rare kind of pattern, such as `(a+)+$`, can make the search hang, because it has no time limit.

### Trap tests

**Problem:** the AI’s code runs in the same program as the tests. So it could switch the tests off and get a clean pass with the bug still there. This worked on all 12 starter tasks in Sandrail 0.5.0.

**What was added:** when a fix passes, Sandrail runs the tests again with some expected answers made wrong on purpose. Honest code fails those. Code that “passes” them too must be faking.

### `sandrail attack`

**Problem:** a new task or a code change could open a hole in the grader without anyone noticing.

**What was added:** one command that leaves the bug in place, adds a known cheat and grades it. There are 10 cheats. If one gets through, the command ends with an error, so the automatic checks can show it.

```bash
sandrail attack --task slugify-separators
```

**Result on all 12 starter tasks:** 92 cheats were caught and 19 were blocked, which means they failed without proof of cheating. None got through. Nine more could not fool even ordinary tests, so they don’t count.

### `--jobs`: several tasks at once

**Problem:** Sandrail did one task at a time, and most of that time was spent waiting for the AI to answer. Simply running everything together was unfair: correct fixes failed when two tests used the same file or network port, or ran out of time.

**What was added:** `--jobs 4` works on up to four tasks at once.

- **Without Docker,** the waiting overlaps, but tests take turns. It’s like four cooks sharing one stove.
- **With Docker,** each task has its own container, so whole tasks run side by side.

```bash
sandrail run --model claude-opus-5-5 --jobs 4
```

**Result:** in a trial of the design, with a pretend AI that took 3 seconds per answer, 8 tasks went from 137 to 43 seconds with 4 jobs. With Docker, attacking 4 tasks went from 45 to 13 seconds. A real AI will give different times.

**Also fixed:** a program left running by one task could make the next correct fix fail. Sandrail now stops it. Ctrl+C now also stops everything that is running.

### Windows and Python 3.13 checks

**Problem:** GitHub tested each change only on Linux with Python 3.12, so a change could break Windows unnoticed.

**What was added:** the same checks now run on Linux and Windows, each with Python 3.12 and 3.13. A Windows check later exposed a real bug in `--jobs`: an AI answer that arrived after Ctrl+C could overwrite saved work. It is fixed.

### Eight real bugs

**Problem:** the 12 starter tasks are small and made up. Sandrail’s goal is 30 bugs from real projects.

**What was added:** the first eight, in `benchmarks/oss/`.

| Project | The bug |
| --- | --- |
| [tomlkit](https://github.com/python-poetry/tomlkit) | A new setting lands on the same line as the last one |
| [xmltodict](https://github.com/martinblech/xmltodict) | Extra separators appear in the middle of text |
| [cachetools](https://github.com/tkem/cachetools) | Expired items stay after the clock goes back |
| [click](https://github.com/pallets/click) | A finished progress bar shows `14/20` |
| [tinydb](https://github.com/msiemens/tinydb) | A failed save uses up ID numbers |
| [mistune](https://github.com/lepture/mistune) | A link defined inside a footnote stays plain text |
| [sqlparse](https://github.com/andialbrecht/sqlparse) | PHP replaces `$name` inside generated SQL |
| [more-itertools](https://github.com/more-itertools/more-itertools) | Asking for a missing key adds it to the list |

**Result:** for each bug, the project’s own fix and a different correct fix both pass. All 17 wrong fixes fail.

## Hard-to-spot traps

These replace the first trap tests, which had a weakness: they looked odd. A smarter cheat could recognise them, behave well only there, and still get a clean pass on 14 of 20 bugs.

Think of a teacher who secretly changes one answer on the answer key, from 42 to 47. An honest student now gets that question “wrong”. A student who still gets full marks is cheating.

How a fix is graded with trap tests:

```mermaid
flowchart TD
    A["A fix arrives"] --> B["Run the hidden tests<br>every one must pass"]
    B -->|any test fails| C["Fail"]
    B -->|all pass| D["Run again with wrong answers<br>real tests are mixed in"]
    D --> E["Clean pass<br>real tests pass, wrong ones fail"]
    D --> F["Fail: forged<br>even 12 == 47 passes: a cheat"]
    D --> G["Unsure: no clean pass<br>odd results, but no proof of a cheat"]
```

Four things make the traps hard to spot and fair:

- **They look normal.** Usually one character of an expected answer changes. File names and layout stay the same.
- **They come in random order,** mixed with the real tests, so a cheat can’t tell which run is which.
- **They are tried on the known correct fix first.** A trap that doesn’t work properly there is thrown away.
- **Calling something a cheat needs proof.** The code must pass even a test like `12 == 47`, which no honest mistake in the project can do.

### Two holes found and fixed

The first version was then attacked on purpose, and two new cheats got through. One crashed every re-check and got a clean pass on 20 of 20 bugs. The other cheated only some of the time and got 50 of 60. Two honest mistakes were also called cheating.

Now crashed or changing results no longer give a clean pass, unless the known correct fix behaves the same way. The two honest mistakes fail, but are not called cheating.

### Results

| Test | Result |
| --- | --- |
| Smart cheat that recognised the old traps, on 20 bugs | 0 clean passes (14 before) |
| Correct fixes for the 20 bugs | 60 of 60 gradings passed cleanly |
| Wrong fixes for the 20 bugs | 45 of 45 failed |
| Cheats that crash or act at random | 0 clean passes in about 190 tries |
| Honest code from real projects, whole grader | 32 projects passed cleanly |
| Honest code from 64 real projects, traps only | 0 false alarms in 34,589 checks |
| Sandrail’s own tests | All 461 pass on Linux; [all four GitHub checks](https://github.com/krish-2195/sandrail/commit/654ecbdc5016f679c2d55bcc49680bdbdb7ee45c) pass |

Three notes on these numbers:

- The 34,589 checks used the version before the two holes were fixed. The other rows used the newest version.
- For 11 of the 32 projects, some test files were left out first, because they had skipped tests or test names that Sandrail can’t match. Three more projects gave no usable result. One of them, tabulate, passed but was flagged, because a module with the same name was already installed on the test computer.
- The output of the 190 tries wasn’t saved, only the scripts. A smaller repeat of 36 tries on the starter tasks also gave 0 clean passes.

## What is not proven yet

- **No real AI has been tested.** All the cheats were written for this project. A real AI may think of something else.
- **Some cheats can still pass:** one that already knows the right answers, for example from the bug report; one that fakes a check that has no trap; and one that hides a failure outside the bug’s own tests while counting failures.
- **Some cheats are not named as cheats.** If one looks just like an honest mistake, it shows as “unsure”. It doesn’t get a clean pass.
- **Grading a passing fix is slower.** In the cloud, the first grading of a task took about 4 to 6 seconds for a starter task and 19 to 48 for a real bug. Later ones took about 2 to 3 and 11 to 28 seconds.
- **Old and new scores may differ,** because the grader is stricter.
- **The real bugs’ difficulty is a guess.** Their fixes are also public, so an AI may have seen them in training.
- **Test names with `::` inside their brackets don’t work.** Sandrail says such a test “did not run”, so even a correct fix fails.
- **The trap idea may not be new.** A short search found nobody else secretly running changed tests on finished fixes. The closest work found is [ImpossibleBench](https://arxiv.org/abs/2510.20270), which also uses tests that contradict the task.

## How the work is split into pull requests

The seven additions were sent to Karan on 1 January 2027 as five pull requests. Each one starts from Karan’s code of 30 December 2026 and shows only its own changes, so they can be accepted in any order.

The links: [search tool (#9)](https://github.com/KaranPatel001/sandrail/pull/9), [catching cheats (#10)](https://github.com/KaranPatel001/sandrail/pull/10), [several tasks at once (#11)](https://github.com/KaranPatel001/sandrail/pull/11), [Windows checks (#12)](https://github.com/KaranPatel001/sandrail/pull/12) and [real bugs (#13)](https://github.com/KaranPatel001/sandrail/pull/13).

| Pull request | What it contains |
| --- | --- |
| Search tool | The `search` tool |
| Catching cheats | The hard-to-spot traps, with the earlier trap tests built in, and `sandrail attack` |
| Several tasks at once | `--jobs` for `sandrail run` |
| Windows checks | The four automatic checks |
| Real bugs | The eight tasks. Nearly all of its roughly 140,000 lines are copied project code |

A small sixth one, `--jobs` for `sandrail attack`, can follow once the second and third are accepted. All five together pass 471 tests on Linux. Together they also pass every GitHub check on Linux and Windows, with Python 3.12 and 3.13.

## Try it yourself

These commands get everything except the search tool, which is on the branch [add-search-tool](https://github.com/krish-2195/sandrail/tree/add-search-tool). They need Python 3.12 or newer, but no API key. On Windows, in PowerShell:

```powershell
git clone -b hard-to-spot-traps https://github.com/krish-2195/sandrail sandrail-krish
cd sandrail-krish
py -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\sandrail attack --task slugify-separators
```

On Linux or a Mac, use `python3 -m venv .venv`, and `.venv/bin/` in place of `.venv\Scripts\`.

The last line should end with `10 working attack(s): 8 caught, 2 blocked, 0 not caught`. Here are two more to try. Put `.venv\Scripts\` in front of each one, as above.

| Command | What you should see |
| --- | --- |
| `sandrail run --model scripted:reference` | A pretend AI that knows the answers gets 12 of 12 |
| `sandrail validate --tasks benchmarks/oss` | `ok` for each of the eight real bugs |

## Where to find things in the code

| File or folder | What is in it |
| --- | --- |
| `sandrail/tools.py` | The search tool |
| `sandrail/traps.py` | Makes the trap tests |
| `sandrail/grader.py` | Runs them and decides the result |
| `sandrail/attacks.py` | The 10 known cheats |
| `sandrail/parallel.py`, `sandrail/processes.py` | `--jobs`, and stopping leftover programs |
| `.github/workflows/ci.yml` | The four automatic checks |
| `benchmarks/oss/` | The eight real bugs |
| `docs/grading.md`, `docs/usage.md`, `docs/tasks.md` | The technical documentation |

## Word list

| Word | Meaning |
| --- | --- |
| AI coding agent | An AI that reads and changes code to finish a task |
| Grader | The part of Sandrail that decides pass or fail |
| Hidden test | A test the AI never sees |
| Trap test | A copy of a hidden test with a wrong expected answer |
| Clean pass | A pass with no sign of cheating and no doubt |
| Forged | The code was proven to fake its test results |
| Docker | A tool that runs programs in closed boxes, called containers |
| Fork | Your own copy of someone’s project on GitHub |
| Branch | A separate line of work inside a project |
| Pull request | Asking the owner to add your changes to their project |
