# What caused the disagreement in the French Q-limit run?

**Finding.** The Q-limit implementations diverge because of their treatment of the original balancing generator's reactive limits. MATPOWER's Q-limit routine is allowed to change the reference bus. PowerGrid holds the original reference’s angle and voltage, allowing its balancing generator unrestricted P and Q. Both choices were declared in the frozen protocol. A suite comparing these outputs needs this distinction before it grades either engine.

The selected pair was `case2848rte` under reactive limits. On a 100 MVA system base, the largest native voltage difference was 0.000834646 pu at bus 19. The largest terminal-component difference was 2.78779 MVAr at the receiving terminal of the line from 1710 to 3. The original AC audit abstained on both candidates because the source marked 25 buses as regulated PV with zero online generators. The first such bus is 172. We did not silently repair the source in the registered comparison.

## One change at a time

| Counterfactual | Max voltage difference, pu | Max terminal component difference, pu | Interpretation |
| --- | ---: | ---: | --- |
| Original Q-limit pair | 8.34646e-4 | 2.78779e-2 | Both solvers converged. Full-case admission was indeterminate. |
| Original basic pair | 1.94450e-10 | 5.57608e-9 | Agreement returns with nominal PV controls. |
| Change the 25 orphan PV labels to PQ | 8.34646e-4 | 2.78779e-2 | Within each solver the entire state comparison gave exactly zero movement. The shared audit can now evaluate the declared fixed-reference model: MATPOWER's state is inconsistent with that policy and PowerGrid's is accepted. |
| On the original source, widen **only** the 548th generator's Q interval at fixed reference bus 1759 from [−1, +1] to [−10⁷, +10⁷] MVAr | 2.81974e-9 | 6.38819e-9 | The single-row intervention removes the material disagreement in both metrics. The 25 original PV declarations remain untouched. |
| Widen Q at all online non-reference PV generators only | 2.73139e-5 | 1.16440e-3 | The terminal component is still above the registered 1e-3 threshold. |
| Widen both sets of limits | 1.94446e-10 | 5.57610e-9 | Both solutions return to the basic regime. |

## Actual reference trajectory

Native MATPOWER's own verbose output records two reference changes. The raw internal indices are 21 and 74, which map through its original case ordering to source buses **19** and **2578**. The external output confirms that 2578 was the final reference. The sequence was **1759 → 19 → 2578**. Bus 19 served as the intermediate balancing generator, then finished as PQ at its lower Q limit with 10.72836796348 MW. The original 1759 generator ended as PQ. Widening only the original generator's Q interval produced zero reference changes, retained 1759 as reference, and restored bus 19 to exactly 12.0 MW. The temporary role at bus 19 accounts for its changed active generation. This is an observed distinction between two control policies.

[Native trace and counterfactual](reference_trace.json) · [Executed native instrumentation](https://github.com/SufianTA/PowerAgentBench/actions/runs/51388420144)

## A two-bus diagnostic

Bus 19 has one incident branch (source row 43) and one online generator with P scheduled at 12 MW and Q in [0.9, 1.0] MVAr. Both solutions use its lower reactive bound. The native MATPOWER result implies approximately 10.728368 MW; PowerGrid implies 12.000000 MW. The 1.271632 MW deviation distinguishes a source scheduled-injection issue from a local Q-sign violation.

The reduction takes the original two-port current equation of the target bus, fixes the measured neighbor phasors, retains its shunt and charging, and writes it as `I = Yself × (V − Vexternal)` with `Vexternal = −Ioffset/Yself`. One equivalent line of impedance `1/Yself` to a fixed reference voltage preserves this local relation at that boundary. Each engine has its own measured neighbor voltage. This is a separate local witness for each engine, not a two-bus surrogate for arbitrary changes to the whole French grid.

| Point used to derive boundary | Q difference between full and reduced calculation | Frozen candidate on actual HTTP auditor |
| --- | ---: | --- |
| MATPOWER native | 1.13e-11 MVAr | Inconsistent, scheduled active injection. |
| PowerGrid native | 1.80e-12 MVAr | Accepted. |

Both one-branch inputs and both frozen candidates are contained in [interventions.json](interventions.json), field `two_bus_fixed_boundary`. The archive also records fresh native solves of each two-bus case, source generator rows affected by each interval widening, and per-factor materiality measurements. [Successful end-to-end replay](https://github.com/SufianTA/PowerAgentBench/actions/runs/51387720290)

The first attempt at the follow-up reduced the system correctly but Octave's JSON serialization flattened its one-row terminal matrix. The grader stopped at that shape error. Emitting explicit lists of native terminal pairs recovered the declared schema and left every source electrical value unchanged. [Initial interrupted reduction](https://github.com/SufianTA/PowerAgentBench/actions/runs/51387138821)

## Replay the reduced inputs directly

With the PowerGrid HTTP service already running, post [reduced_matpower.json](reduced_matpower.json) and [reduced_powergrid.json](reduced_powergrid.json) to `/api/regulation-audit`. From this folder:

```sh
for engine in matpower powergrid; do
  curl -sS -H 'Content-Type: application/json' --data-binary "@reduced_${engine}.json" http://127.0.0.1:8765/api/regulation-audit
done
```

Both transport requests should return HTTP 200. The engineering verdict is inside each JSON response. Run `python test_reduction.py` for an additional independent current-equation test covering incoming and outgoing non-unity taps, phase shifts, line charging and a local shunt.
