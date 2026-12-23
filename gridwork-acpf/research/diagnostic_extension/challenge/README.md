# Which reported AC field should an adapter maintainer inspect?

On 18 single-field corruptions with an exact pre-error reference, copying one reported value and rechecking the original source equations recovered the field in **18/18** cases. The largest equation residual identified **11/18** fields. Simply listing every difference from the reference also recovered **18/18**. The more informative experiment supplied a valid reference at a *different AC solution* of the same source. The equation check isolated **8/8** planted sets on channels shared across the roots. Listing differences recovered **0/8** exact sets because it also selected four legitimate root differences each time. When the required replacement value was absent from the reference, the equation check produced **0/4** repairs.

These are two prospective, internally curated software experiments. They evaluate field-level evidence accompanying a source-physics decision. The generating history and the cause inside a solver or adapter are separate questions. An individual finding applies to its original case, equation profile, tolerance, submitted fields, reference and search budget.

## Primary trial

| Predeclared stratum | Cases | Source decision | Largest-residual exact planted set | All reference differences, exact set | Equation-checked substitution |
| --- | ---: | --- | ---: | ---: | --- |
| Matched, identifiable single field | 18 | 18 inconsistent | 11/18 | 18/18 | 18/18 exact, 18/18 sites |
| Matched, identifiable pair | 6 | 6 inconsistent | 0/6 | 6/6 | 6/6 exact |
| Matched, identifiable triple | 2 | 2 inconsistent | 0/2 | 2/2 | 0/2, two empty results |
| Clean or equivalent report | 6 | 6 accepted | — | — | 0 repair claims |
| Corrupted report, unusable reference | 6 | 6 inconsistent | — | — | 0 repair claims |
| Unsupported or malformed candidate/source | 3 | 3 indeterminate | — | — | 0 repair claims |
| Two histories, one observed input | 2 | 2 inconsistent | — | — | One sufficient repair per row, historically correct in one row |

The historical witness landed on the correct bus or oriented branch terminal in 16/18 single errors. Only 12/18 witnesses even named a directly comparable reported channel. Of those, 11/12 were fully correct. A scheduled-injection equation describes a network constraint and does not itself name the submitted phasor responsible for a mismatch. The released diagnosis retains that original witness. In the crossed-reference study it pointed to two planted fields that the substitution search could not repair.

On the 26 identifiable paired-network cases, complete field sets by topology were radial 7/7, meshed 8/9, islanded 6/7, and fork 3/3. The naive comparator achieved 26/26 when supplied the exact clean comparison state. It identified both triples that exceed the product's two-field substitution limit. Candidate bus reordering, reference bus reordering and wrapping selected voltage angles by a full turn preceded several comparisons.

## Identical source, different reference solution

| Supplemental stratum | Cases | Largest-residual exact set | All reference differences, exact set | Equation-checked substitution |
| --- | ---: | ---: | ---: | --- |
| One corrupt value on a channel shared by both roots | 6 | 4/6 | 0/6 | 6/6 exact |
| Two corrupt values on channels shared by both roots | 2 | 0/2 | 0/2 | 2/2 exact |
| Intended value absent from the comparison root | 4 | 2/4 | 0/4 | 0/4, four empty results |
| Clean alternative root | 2 | — | — | 2/2 accepted, 0 claims |

All 14 original decisions matched the oracle. In the eight shared-channel cases, taking every difference proposed 32 extra fields, four per case. The bounded search proposed zero extra fields. Direction was varied between high-root candidates with low-root references and low-root candidates with high-root references. The search evaluated 54 substitutions in total on the primary panel and 112 on the supplement. Each of the 34 returned repairs across the panels was also applied by the curator and compared on *every* aligned report channel against independently validated complete AC states.

The supplemental circuit has one slack and two independent PQ leaves. This construction makes it possible to change the root of one leaf while holding another branch fixed. It is one three-bus mechanism experiment. The low-voltage root is approximately 0.236 pu and falls below the case minimum of 0.5 pu. It satisfies the basic AC power-flow equations. The experiments do not certify operational limits, margins or dynamic stability.

## Why the same diagnosis can have two histories

Rows L29 and L38 are identical after removing the row identifier. Both contain the low-root voltage phasor at bus 873, the high-root sending-end reactive power on branch 1, and the corresponding high-root reactive generation at bus 35. The supplied reference is the high root in both rows.

* Restoring bus 873 voltage magnitude and angle reaches the complete high-root solution.
* Restoring branch 1 sending-end Q and bus 35 generator Q reaches the complete low-root solution. The clean sending-end reactive powers are 48 and 192 MVAr.

Both pairs repair the observation to an independently verified state. The supplied reference contains values for the first repair. The tool returned that pair for both rows. It matched the planted history in L29 and missed it in L38. Identical observations are one unit of empirical evidence even though the oracle enumerates two histories. Any interpretation of a unique working patch as a unique original defect would fail on this pair.

## Construction and independent reproduction

The primary panel contains four manufactured circuits of three to six buses with one or two connected components. Together they cover nonconsecutive IDs, branch reversal, a meshed circuit with parallel records, an inactive tie, line charging, shunts, off-nominal ratios, phase shifts and PV controls. Their load and generator schedules were reconstructed from chosen complex states. A separate program solved the original source equations in Cartesian coordinates using a dense admittance matrix and SciPy. Across four source circuits and five clean solutions, maximum complex discrepancies were 6.32e-11 pu for bus voltages, 6.02e-8 MVA for branch terminals and 8.55e-8 MVA for bus generation. The primary panel has 43 labeled rows and 42 unique observable envelopes. The supplement adds 14 rows on the same fork circuit.

The product investigator and the challenge curator were separate AI agents with shared infrastructure. The product implementation was immutable before either batch was supplied. Each panel and answer key was hashed before anonymous inputs were delivered. Both first-pass predictions were deposited before either answer key was disclosed. Cases are purposefully designed and share sources. There is no sampled deployment frequency or laboratory, human, or cross-organization validation in these trials.

* [Primary study protocol](PROTOCOL.md), [same-information baseline](MATCHED_BASELINE.md), [supplemental protocol](CROSS_ROOT_PROTOCOL.md)
* [Primary commitment](COMMITMENT.md), [supplemental commitment](CROSS_ROOT_COMMITMENT.md), [first-pass predictions](https://github.com/SufianTA/PowerAgentBench/tree/8b894f63bb6239233521f7cd06d2ecc5c45dd1bc/gridwork-acpf/research/lab_program/localization), [answer-key reveal](https://github.com/SufianTA/PowerAgentBench/commit/93d2900f8198377621bb527c32f5d5deca00a532)
* [Primary row scores](primary_scores.csv), [supplemental row scores](cross_root_scores.csv), [aggregate scores](score.json), [independent numerical check](reference.json), [Linux reproduction](https://github.com/SufianTA/PowerAgentBench/actions/runs/51409891024)

From this directory, install the numerical dependencies used for the independent solve, reconstruct the source states, replay the preserved product predictions and recompute the scores. The scorer verifies both panel and prediction hashes. Linux CI also regenerates each input and answer key and compares the resulting files byte for byte.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python generate.py reproduced
python cross_root.py reproduced
python verify.py reproduced/roots.json
python ../../lab_program/localization/verify_explanation.py
python score.py --output reproduced
```
