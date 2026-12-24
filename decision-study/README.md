# Paired AC overload decision study

[Measured results](RESULTS.md) · [Nine proposed upstream PRs](APPROVAL.md) · [Ownership and prior work](UPSTREAM_PLAN.md) · [Exact test jobs and digests](ci/qualification.json)

The benchmark asks whether redispatch changes a monitored line's overload status after two outages. Reproduce the public scores with Python 3.12 in a fresh environment:

```sh
git clone --branch feat/paired-contingency-decisions https://github.com/SufianTA/PowerAgentBench.git
cd PowerAgentBench
git checkout --detach 3a2ed6b162eaad4bdac1edd1f6849d731e13eb07
cd benchmarks/steady/contingency_overload_decision
python -m pip install -r requirements.txt
python -m pytest -q
python replay.py --check baseline_summary.json --out public-replay
```

The [benchmark guide](https://github.com/SufianTA/PowerAgentBench/blob/3a2ed6b162eaad4bdac1edd1f6849d731e13eb07/benchmarks/steady/contingency_overload_decision/README.md) documents participant execution, private curator inputs and comparison of two submitted revisions. The reference calculations also ran in native MATPOWER, and eligible cases ran through the wheel-installed PowerMCP tool. [Native measurements](native/native-summary.json) · [Linux installed-tool measurements](ci/linux-installed-tool.json) · [Windows installed-tool measurements](crossover/measurements.json)
