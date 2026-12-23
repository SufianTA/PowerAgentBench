# Gridwork AC power-flow solver

This folder contains an independent balanced, steady-state AC power-flow solver and the tools to check a run. The numerical solver uses NumPy and SciPy. PYPOWER supplies the independent reference in the benchmark. Cases are public research networks.

[Run the public two-bus browser trial](https://powergrid-source-review.steve-d-engineering.chatgpt.site/) · [Use the offline reviewer on your own export](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-diagnostic-research-v1.0.0/PowerArena_Source_Review.zip)

## Reproduce the 73-bus dispatch study

The [portable study and measurements](research/continued/POST_RELEASE.md) include the original benchmark, a verified AC-feasible redispatch, both generator orderings and a one-command offline replay. A cold-start test and an exact single-bus allocation calculation distinguish electrical correctness from a particular generator-sharing policy.

## Generator and transformer conversion tests

The [reactive capability release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-reactive-capability-v1.2.0) contains the native AC driver, four-patch converter repair kit, eight downloadable input cases, scientific report and full numerical receipts. In an original 2,736-bus Polish case, the combined generator and equipment-status corrections matched native MATPOWER terminal powers to 5.64e-12 pu. [Run the worked example](research/continued/aggregate/README.md) · [Inspect the original-source comparison](research/continued/census/natural/PROJECTION.md) · [Test cases on PowerArena](research/continued/TRY_CASES.md)

The preceding [offline-generator representation release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-conversion-generalization-v1.1.0) provides the original minimal regression, prospective larger-network tests, and two live hosted PV submissions. [Hosted input and result verification](research/generalization/arena_hosted/README.md)

## Reviewing two adapter revisions

The [versioned standalone reviewer](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-adapter-review-v1.0.0) compares two AC outputs against the source network and reports the failing component, terminal, quantity and units. The [official research program and seven-page note](research/lab_program/README.md) include the concealed 24-case score, six additional networks and the measured reference-bus switches on the 2,848-bus French case.

The [research release](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-diagnostic-research-v1.0.0) includes the offline PowerArena importer, operator-study kit, technical addendum and 19.8 MB native evidence archive. The [diagnostic extension](research/diagnostic_extension/README.md) evaluates which reported fields explain a failed source check, repeats the native comparison at perturbed loads, and packages the operator crossover study. The [v1.1.0 standalone reviewer](https://github.com/SufianTA/PowerAgentBench/releases/tag/powergrid-adapter-review-v1.1.0) adds optional, source-checked field substitution. The version used for the original study remains available.

## Research on generator voltage control

The [prospective control-policy study](research/regulator_transfer/README.md) tests when fixed and reversible reactive limits disagree. It includes an exact counterexample, independent root calculations, a native-capability replication, all failed attempts, and an [auditor](regulation_audit/README.md) for externally supplied AC states.

The [AC adapter revision trial](research/adapter_revision_trial/) compares the shipped PowerGrid solver and HTTP checker against pinned native MATPOWER and pandapower releases. It includes before-and-after results for a source model that declares DC transmission and independently derived tests of tolerance near a voltage-collapse point.

## Review and use the system

[PowerArena contribution and evidence](POWERARENA_CONTRIBUTION.md) maps the public projects to this implementation and links the seven existing upstream draft PRs. The [PowerGrid study workspace](system/README.md) runs locally and offline. The [solver-neutral fixtures and grader](conformance/README.md) and [two-bus converter comparison](conformance/forensics/README.md) can be used with another adapter.

## Run

Use Python 3.12. From this directory:

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python run.py two_bus.json > basic-result.json
python run.py two_bus.json --profile qlim > qlim-result.json
python -m unittest discover -v
```

Pass a JSON object with `baseMVA`, `bus`, `gen` and `branch` matrices in MATPOWER v2 column order. Bus IDs need not be contiguous. The example has an analytic receiving-end voltage of 0.98 pu at −0.06 radians. A run returns the ordered bus phasors, complex power entering both ends of each branch in MW/MVAr pairs, solver status, input and implementation digests, and an independent scalar check. The process returns 0 for a verified solution, 2 for failure to converge or verify, and 1 for an input or execution error.

The CLI requests a maximum mismatch of 1e−8 pu and sets the solver iteration parameter to 50. The basic profile holds PV voltage. The qlim profile requests reactive-limit enforcement. See the solver and run evidence for initialization and iteration accounting. The audit reconstructs both terminal currents from the pi circuit, transformer magnitude and phase, line charging, and bus shunts. It checks specified injections, controlled voltages, slack angles and PV reactive-limit complementarity at 1e−6. Generator totals in the audit are reconstructed at each bus. Thermal ratings, operational voltage bounds and dispatch optimization are separate engineering questions.

## Run as a container

```sh
docker build -t gridwork-acpf:review .
docker run --rm -i --network none --read-only gridwork-acpf:review < two_bus.json
```

The container takes the case on standard input and writes one JSON receipt to standard output. To enable reactive limits, append `- --profile qlim` after the image name. CI provides a loadable Linux image, its example receipt and a standalone source ZIP.

## Use PowerIO networks

The bridge reads balanced network files through PowerIO 0.12.5 and emits a conversion receipt with source identity, row mappings and diagnostics. It also accepts serialized PowerIO IR with `--ir`. Review any conversion warnings before accepting them. This bridge is for electrical case data; platform registration goes through the PowerArena maintainers.

```sh
python -m pip install powerio==0.12.5
python powerio_input.py case.raw --receipt conversion.json > case.json
python run.py case.json --profile qlim > solution.json
```

## Reproduce the tests

```sh
python -m pip install PYPOWER==5.1.19
python benchmark.py --large --fetch --repeats 3 --output benchmark_results.json
python profile_study.py
```

The first study uses 14 public networks, three scenarios per network, and a PYPOWER comparison with Q limits off. The scenarios use the supplied case, flat input voltages, and flat input voltages at 110% of published load. With flat inputs the Gridwork benchmark asks for a DC angle estimate, while PYPOWER starts from the supplied flat angles. The engines receive identical networks and may take different first AC iterates. The CLI and eight-run profile study use case initialization. The four large cases are MATPOWER 8.1 PEGASE fixtures with pinned digests. The harness records failures, voltage errors, angle errors, both-end terminal flow errors, an independent balance check and per-repetition timing. An explicitly labeled alternate-start comparison tests whether a converged solution agrees with a reference that needed a different start.

The second study checks the basic and reactive-limit profiles on the MATPOWER 8.1 versions of case9, case14, case118 and synthetic ACTIVSg2000. It records the exact input Git blobs. These eight runs use our local checker. Official arena fixtures, commercial references, integration and ranking are controlled by PowerArena. For ACTIVSg2000 see A. B. Birchfield et al., *Grid Structural Characteristics as Validation Criteria for Synthetic Networks*, IEEE Transactions on Power Systems (2017), [DOI](https://doi.org/10.1109/TPWRS.2016.2616385).

To compare two accepted receipts for exactly the same input bytes and profile:

```sh
python compare.py case.json first-result.json second-result.json
```

The report covers voltage magnitude, wrapped angle in radians, terminal P/Q on system base and generator P/Q aggregated by bus. Matching power balance alone cannot identify which nonlinear root was reached.

## Evidence

[Continuous validation](https://github.com/SufianTA/PowerAgentBench/actions/workflows/gridwork-acpf.yml?query=branch%3Agridwork-acpf-solver-v1) records the checkout and publishes the generated JSON files for each completed run. The [Windows record](evidence/windows-summary.json) preserves measured results for the earlier solver digest printed in that file. For current results, use the CI run for the code revision you are reviewing.

[PowerArena methodology](https://powerarena.dev/about/) · [MATPOWER 8.1 public cases](https://github.com/MATPOWER/matpower/tree/8.1/data)
