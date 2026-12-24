# First two proposed drafts

These review texts accompany the [PR plan](APPROVAL.md). Each draft has a separate original base and contributor head.

## Power-Agent/PowerAgentBench

**Proposed title** — Add a paired AC contingency overload decision benchmark

**Base** — `Power-Agent/PowerAgentBench:main`  
**Head** — `SufianTA:feat/paired-contingency-decisions`

A benchmark participant receives a network, an operating point, two line outages, a monitored line and a rating. It must decide whether the larger terminal apparent power exceeds that rating. The released groups include a redispatch that can change the answer and a row permutation that must preserve the physical answer. The scorer reports missed overloads and false alarms, both sides of each redispatch pair, ordering controls, abstentions and missing observations.

The new task adds its own contract and catalog entry. The CLI can prepare a privately curated panel, run a two-turn participant under a fixed inspection budget, score its decisions, and replay each decision changed between two submissions. On case57 and case118, post-outage DC got 21/24 correct, and DC with eight evaluator AC calls got 24/24. These are public, deliberately selected examples. Evaluator and participant independence remain to be measured on fresh networks.

Reviewers can run the following inside `benchmarks/steady/contingency_overload_decision/` using a fresh Python 3.12 environment.

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python replay.py --check baseline_summary.json --out public-replay
```

From the repository root, run `python tools/validate_benchmarks.py`. All seven benchmark schemas pass. The new task passes 20 tests and 51 subtests on Linux under Python 3.11 and 3.12. An Octave/MATPOWER replay of all 48 cases reproduced every verdict and agreed on all four signed terminal power components within 10⁻⁴ MW or MVAr. [Fork diff](https://github.com/SufianTA/PowerAgentBench/compare/1118954a3816b73cda9c861f3f7f179af090c4fc...3a2ed6b162eaad4bdac1edd1f6849d731e13eb07) · [Test matrix](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548481471) · [Independent native run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548591276)

## Power-Agent/PowerMCP

**Proposed title** — Assess both ends of a named line after two outages

**Base** — `Power-Agent/PowerMCP:main`  
**Head** — `SufianTA:feat/line-mva-after-outages`

Add `assess_line_mva_after_outages` to the existing pandapower MCP server. A client supplies two in-service line IDs, the monitored line ID and an explicit MVA limit. The tool solves the simultaneous outage on a copy of the loaded network, then returns the two oriented P/Q readings, both MVA magnitudes, the margin and the overload decision. When the requested state cannot be assessed, the response preserves that outcome.

The example matters at ordinary thresholds. On the existing case39 fixture, outages of lines 0 and 2 put the ends of line 4 at 45.78 and 59.40 MVA. At a 50 MVA rating, a client looking only at the sending end would clear an overloaded line.

From the candidate root in a fresh Python 3.12 environment:

```sh
python -m pip install -e . pytest pytest-asyncio
python -m pytest -q tests/test_pandapower_line_mva.py
```

The full Linux source test run recorded 1,150 passed, 25 skipped and 1,806 passed subtests. A second replay through a wheel-installed server matched the signed readings and labels for all 24 assessable benchmark inputs. The other 24 lack source nominal bus voltages required by the converter. The tool uses the basic balanced AC profile with reactive-limit switching disabled. [Fork diff](https://github.com/SufianTA/PowerMCP/compare/56279001264d8c589d9ee57e422ed19e64b4a8b5...a5b863def281881e7d56cb22f41650ade10e06c5) · [Source suite](https://github.com/SufianTA/PowerAgentBench/actions/runs/51546800774) · [Wheel replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51548591302)
