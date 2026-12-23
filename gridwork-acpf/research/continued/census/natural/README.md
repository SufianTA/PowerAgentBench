# What happened on untouched networks selected from the census?

Five naturally exposed and two matched unexposed source files were selected by the registered size and family rule. All 21 prescribed engine attempts were made. **Neither the stock importer nor the generator-role patch produced a complete validated reference comparison on any of the seven held-out files.** The 26/66 source-exposure result alone gives no estimate of numerical failure frequency.

| Unmodified source | Exposure | Native MATPOWER | Stock / generator-role patch |
|---|---|---|---|
| EPIGRIDS 10,192 | Positive, one bus | Newton exceeded 50 iterations | Both exceeded 50 iterations |
| EPIGRIDS 7,336 | Matched negative | Converged | Both converged; source-branch service check failed at one-based row 804 |
| GOC 3,022 | Positive, five buses | Newton exceeded 50 iterations | Both exceeded 50 iterations |
| GOC 2,742 | Matched negative | Newton exceeded 50 iterations | Both exceeded 50 iterations |
| Poland 2,736sp | Positive, 22 buses | Converged | Both converged; source-branch service check failed at one-based row 209 |
| RTE 2,868 | Positive, one bus | Reference matrix indexing error | Both encountered an integer-dtype assignment error during conversion |
| SDET 4,661 | Positive, 46 buses | Newton exceeded 50 iterations | Both exceeded 50 iterations |

There was no unexposed same-family control for Poland, RTE or SDET in the eligible set. Two converged MATPOWER state artifacts contain finite voltages and oriented power at all terminals: 2,736 buses / 3,504 branches on Poland and 7,336 buses / 11,521 branches on EPIGRIDS. The registered projector stopped before issuing a complete pandapower state because the converted equipment service flag disagreed with the original source. Comparing an unverifiable branch report with the MATPOWER values would conflate physically different circuits.

[Registered selection and endpoints](PROTOCOL.md) · [Source and every numerical attempt](results.json) · [Pinned native workflow](https://github.com/SufianTA/PowerAgentBench/actions/runs/51449350096) · [Accounting verifier](verify.py)

## Reproduce

From the tagged project checkout, run `python gridwork-acpf/research/continued/census/natural/verify.py`. With the workflow's extracted `unchanged-network-engine-results` artifact, append `--artifact /path/to/extracted` for the optional native-array check. The native workflow records the fixed checkout and case-source revisions and executes the three independent engine paths with 180-second per-case limits.

## Follow-up on the two converged sources

The separately registered [branch-service investigation](PROJECTION_PROTOCOL.md) tests why the source-row projection was rejected on those two files. This is diagnostic analysis selected after the seven-file results. The zero complete comparisons above remains the endpoint of the original trial.

[Post hoc four-build follow-up on the two converged originals](PROJECTION.md)
