# PowerGrid offline crossover study

**Can a power-systems engineer reach the correct, physically supported disposition faster with the source reviewer?** This kit implements the [registered 12-person crossover](https://github.com/SufianTA/PowerAgentBench/blob/3c84b713d75e2ce9d26051ec734935650a6cf119/gridwork-acpf/research/lab_program/examination/FOLLOW_ON.md). There are six tasks per participant. The included circuits and scripted responses are public rehearsal material. The measurement of human performance is prospective.

## Run the complete rehearsal

Unpack `PowerGrid_Operator_Study.zip` in an empty directory. Python 3.10 or newer and its standard library suffice. From that directory run the following command. The shipped reviewer is pinned to v1.0.0, commit `b27c26009c7ef967d09884f8e284fdc57d389ea0`, the version specified for measuring terminal-aware review. The separate v1.1 diagnostic experiment evaluates another feature.

```sh
python rehearse.py reviewer/adapter_review/review.py --output rehearsal-receipt.json
```

The command creates a temporary cohort, runs the real reviewer on each of six electrical fixtures, exercises all four assignment sequences, blinds and locks grades, and recalculates the paired estimator. Review the JSON for one simulated timeout, one assisted submission, one incorrect answer, 71 submitted responses and 12 complete pairs. All elapsed times come from a virtual clock. Choose a new output filename for each run.

## Try the participant interface

```sh
python pilot.py init demo.sqlite --rehearsal --seed 7421 --reviewer reviewer/adapter_review/review.py
python pilot.py enroll demo.sqlite P01 --experience "Protocol rehearsal"
python pilot.py serve demo.sqlite P01 --reviewer reviewer/adapter_review/review.py
```

Open the printed loopback address on that computer. Everyone receives the same practice case. During a trial the browser exposes only the current source, candidate and reference. The reviewer link appears only in the treatment condition. Submit a disposition and a rationale citing the original source component, physical quantity and units where applicable. The first submitted answer is final. Time accrues during source inspection, reviewer computation and writing. The two blocks have a fixed two-minute break. No correctness feedback is shown.

## Run a supervised private study

1. An independent curator prepares six previously unseen fixtures and a common orientation case. Use a separate administrator, scorer and participant pool. Obtain the applicable institutional determination and participant agreement before collecting research data. The study administrator controls the private workstation and case material. Give participants a restricted browser session and their normal offline review tools. They must have no access to the study database, answer keys, source directories, browser history from other sessions, or developer console files. Separate downloads between participants. Give each arm identical hardware, case files, reference manual and permitted tools. Close other browser sessions.
2. Seal the private form file before assigning participants. Use the shapes in `rehearsal-cases.json` and the independent construction in `rehearsal_forms.py`. The top-level object has `purpose: "private-human-study"`, a six-element `tasks` list and an `orientation` object. Each task has unique `id`, `pack` (A/B), `kind` (valid/fault/scope), `profile` (basic/qlim), original MATPOWER `source`, normalized candidate `solution`, independently calculated normalized `reference`, and `key` with `decision` and `criterion`. Orientation has the same three electrical objects, a profile and a shared written explanation. Each pack needs one example of each kind. Seal admissible evidence and units, document case matching and the independent reference calculation, and retain a private copy with its digest. Public rehearsal case sources are rejected in human mode.
3. Run `python pilot.py init cohort.sqlite --private-forms hidden.json --reviewer reviewer/adapter_review/review.py`. Omit the seed for fresh randomized assignment. Keep the database, initialization receipt and private files under the administrator's control. Record the version of usual tools. The kit allocates P01–P12, with three per sequence, and rotates task type by position. Enroll in chronological order before inspecting assignments.
4. For each person run `python pilot.py enroll cohort.sqlite P01 --experience "AC experience, adapter-review experience, prior reviewer exposure"` using their actual answers. For someone screened out before assignment, use a separate code, for example `python pilot.py enroll cohort.sqlite E01 --ineligible --experience "Previously saw the cases"`. Exclusions do not consume any of the 12 randomized slots. Eligible participants take P01 through P12 in chronological order. Withdrawals after assignment stay in the cohort record. Launch `serve` as in the demo. Stop that participant server after completion. For voluntary withdrawal during a timed trial, open the withdrawal control on the participant page and confirm, then stop the server. Between trials the administrator can also run `python pilot.py withdraw cohort.sqlite P01`. Locked submissions survive. A live deadline at or beyond 720 seconds is a timeout even if the browser never refreshed. For an interrupted server, use `serve ... --recover` only after the previous server has stopped. Interrupted tasks remain missing when the process crashed and elapsed time cannot be established. Keep a separate log of environmental failures.
5. Close collection with an explicit note. Export a randomly ordered sheet to the independent scorer. They enter 0 or 1 in `evidence_met` for every row using the precommitted criterion. The sheet contains the answer and rationale but omits participant, condition, time and sequence. Rationale text could reveal the condition. Ask respondents to describe the physical evidence without naming the tool, and record accidental disclosure. Import validates all identifiers and original text and permanently locks scores in the study interface.

```sh
python pilot.py close cohort.sqlite --note "Collection complete"
python pilot.py scoring-export cohort.sqlite scoring.csv
python pilot.py score-lock cohort.sqlite scoring.csv
python pilot.py analyze cohort.sqlite results.json
```

## Read the results

The preregistered score is elapsed seconds for a correct, unassisted answer with the required evidence. Incorrect, assisted and timed-out trials receive 720 seconds. Interruptions and withdrawals remain missing. Each complete person contributes the mean of three reviewer scores minus the mean of three usual scores. Report the individual differences and their median, correctness by arm/pack/period, assistance, dropouts, first-period-only results and all incomplete pairs. A negative median with at least as many correct unassisted answers under treatment motivates a larger study. Twelve volunteers and six purposively chosen cases limit inference about engineers and grids elsewhere.

## Source and reproduction

The ZIP includes the upstream MIT license and the three Python files needed to execute the pinned reviewer. `CONTENTS.sha256` lists the files. In a checkout of the [project](https://github.com/SufianTA/PowerAgentBench/tree/gridwork-acpf-solver-v1/gridwork-acpf/research/diagnostic_extension/pilot), `build_kit.py` rebuilds the ZIP from the frozen checkout and verifies each reviewer source digest. The repository also has the Windows rehearsal receipt and CI checks on both operating systems.
