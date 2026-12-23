# Reproduce the conversion study

The numerical evidence archive is self-contained for the checks below. Unpack it into a clean directory and run the commands from that directory with Python 3.10 or later.

```sh
python related/verify_comparison.py
python roles/verify_evidence.py roles
python thresholds.py
python analytic/trial.py verify analytic/evidence.json
python arena_hosted/verify.py
python -m unittest discover -s operators -v
```

The first command checks the 88 prior-art comparisons, including the matched revisions, negative controls and their original input identities. The second rebuilds the role-change endpoint table from four native result ledgers. Its output can be parsed as JSON and compared with `roles/endpoints.json`. The third derives `thresholds.csv` from the five-case prospective study. Its missing-data count includes every originally selected case lacking a native reference. The fourth recomputes the intended and alternative closed-form two-bus solutions and checks the native voltages and four terminal powers. The fifth rebuilds both order comparisons and both inter-solver comparisons from sanitized hosted rows. The sixth exercises the independent branch-current checker on controlled cases.

For a fresh native reproduction of the two upstream regressions, extract **PowerGrid_Converter_Regression_Kit.zip** from the same release and follow its README. This path installs a pinned pandapower checkout and verifies the expected behavior before and after applying the two code changes. The separate fixture correction is only needed for the complete upstream import test module. **PowerGrid_Branch_Operator_Kit.zip** has its own standalone example and native-evaluator instructions.

To recompute the large studies, check out the tagged full repository and use the native workflow recipes in `.github/workflows`. These runs also need the external case sources and the specified native solvers. Each workflow fixes the source revisions it consumes. The archived numerical ledgers let a reader inspect the conclusions without first installing Octave, MATPOWER or pandapower. The methods apply to the balanced fixed-control AC profile described in the respective protocols.

[Full tagged source](https://github.com/SufianTA/PowerAgentBench/tree/powergrid-conversion-generalization-v1.1.0) · [Tagged native workflow recipes](https://github.com/SufianTA/PowerAgentBench/tree/powergrid-conversion-generalization-v1.1.0/.github/workflows)
