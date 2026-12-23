# Equal voltage targets and unequal reactive capability widths

A secondary source-data screen evaluated all 66 original root files in the frozen PGLib v23.07 roster. At a type-2 bus, keep only machines with positive service status. A bus qualifies if two such machines have voltage targets within 1e-9 pu, their individual reactive capability widths (QMAX minus QMIN) both exceed 1e-9 MVAr, and those widths differ by more than 1e-9 MVAr. A stricter count also requires all online voltage targets at that bus to agree within 1e-9 pu. All 66 source files were readable.

Both definitions selected **2,561 buses across 43 files**. The smallest included PJM-5, with a qualifying bus at 1. RTS-24 had four and RTS-73 had twelve. These are opportunities to evaluate a multi-regulator representation on public inputs. No generator-limit crossing or solver failure was required or measured by this screen.

The complete two sets of bus identifiers per source are in [widths.json](widths.json). Rebuild with `python width_screen.py /path/to/pinned/pglib-opf widths.json` from this directory. [Pinned source roster](roster.json) · [Executed screen and artifact](https://github.com/SufianTA/PowerAgentBench/actions/runs/51448770200)
