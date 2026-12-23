# PowerGrid study workspace

PowerGrid lets an engineer change a network, run a paired AC power-flow study, and inspect the bus or circuit behind an apparent limit. It also lets an adapter author trace differences between public PowerArena results. The numerical solver and conformance tests run independently of the hosted platform.

## Open the application

Download the offline workspace artifact from the [verified desktop build](https://github.com/SufianTA/PowerAgentBench/actions/runs/51264771407), extract the ZIP, then run `Start-PowerGrid.cmd` on Windows or `python launch_offline.py` from the extracted application directory. The launcher requires Python 3 and a browser. It serves the application on the local machine. The archive includes the numerical runtime and dependencies. The build tests the extracted package with external requests blocked. GitHub may require sign-in for build artifacts and limits their retention. To rebuild from source, run the documented commands in the [offline distribution workflow](../../.github/workflows/gridwork-offline-app.yml) or select a newer successful build.

For a persistent local service, use the [Python or Docker startup instructions](API.md). That version stores jobs and results in SQLite and resumes interrupted studies. The portable browser build computes inside the browser worker. Export JSON for a portable numerical record.

## Run a study

1. Choose the WSCC 9-bus case. Select both the basic profile and generator reactive-limit enforcement.
2. Include a demand multiplier of 1.2. Choose bus 9 and add a 10 MVAr fixed shunt. Its nominal rating is specified at 1 pu, and its actual injection scales with voltage squared.
3. Run the study. Inspect the paired rows for the same load and control profile. Open the lowest-voltage bus and the most heavily loaded circuit. In the tested 1.2× case, the minimum voltage rose by approximately 0.0091 pu and peak branch loading fell by about 0.15 percentage points.
4. Export JSON to retain the input, applied settings and results. Vary the load grid to check sensitivity. The first sampled violation records a tested point. Exact limiting load requires a separate search.

The workspace also accepts a supported MATPOWER v2 case in JSON matrix format. Result rows report numerical convergence and constraint violations separately. The scope is steady-state research on the specified network, controls and ratings.

## Check a published result

Open the evidence explorer from the app. Filter by case, solver, profile or comparison result. Inspect the IDs, numerical difference and link to the publisher's run summary. The pinned snapshot includes four case inputs, 84 published runs and eight MATPOWER reference runs. See the [contributor guide](../POWERARENA_CONTRIBUTION.md) for reproductions and what an adapter maintainer can verify.

[Local API](API.md) · [Solver and command-line interface](../README.md) · [Independent benchmark and fixtures](../conformance/README.md)
