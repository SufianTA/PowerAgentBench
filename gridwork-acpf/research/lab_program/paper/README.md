# Diagnosing disagreement in AC power-flow exports

[Seven-page report](PowerGrid_Research_Note.pdf). This is a project technical note with AI-assisted experiments and drafting. Its claims concern the tested versions, models and operating points. The linked research records include the original misses, the unsuccessful export attempt, scope abstentions and the independently inspected components.

## Rebuild

From the program's paper directory, using Python 3.12:

```bash
python -m pip install reportlab==4.4.10
python build.py PowerGrid_Research_Note.pdf
```

The builder reads the challenge score, native panel ledger, native intervention ledger and public sanitized RTS-24 measurements. It generates the chart and tables in the PDF. The [blinded-case figure](../challenge/first_pass.svg) and [six-network voltage figure](../panel/panel-voltage.svg) have separate regeneration scripts. For numerical reproduction on the registered versions, see the [program execution record](../README.md). Instrumentation timings belong to the original run and should not be expected to repeat bit-for-bit.
