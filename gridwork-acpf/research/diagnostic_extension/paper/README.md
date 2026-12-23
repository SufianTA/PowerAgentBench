# Reproduce the research addendum

[Read the three-page report](restoration-study.pdf). It compares the largest equation residual, the set of all significant reference differences and minimum reference substitutions that pass a full source audit. The final page uses native solver experiments to show how terminal and reference-bus evidence can discriminate between competing explanations.

From this directory in the repository checkout, using Python 3.10 or later, run

```sh
python -m pip install reportlab==4.4.9
python build.py
```

The build reads the [unmasked scores](../challenge/score.json), [RTE and PEGASE ledger](../transfer/ledger.json), [Polish ledger](../transfer/polish-ledger.json) and [exploratory intervention](../transfer/polish-intervention.json) locally. It uses ReportLab's invariant PDF mode. The input and output paths can be overridden with the command-line options in `python build.py --help`.

Exact recovery scores use a fixed denominator within each designed stratum. Each source bus field or oriented branch-terminal field counts separately. Historical generating operations, sufficient substitutions, native convergence and source-audit admission are separate recorded outcomes. The [full study](../challenge/README.md) provides the sealed case construction, stronger comparator, denominator definitions and case-level grading.
