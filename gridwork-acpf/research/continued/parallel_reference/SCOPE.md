# Fixed-dispatch allocation for one reference bus

This optional adapter is a wrapper around the frozen PV equivalent. It accepts one energized reference bus and local PV controls under balanced fixed-dispatch AC power flow. Every online machine at the reference must have the same finite positive voltage target and finite ordered Q bounds. The wrapper sums compatible reference units into one internal regulating source. The original equivalent validates the remaining inputs and handles PV/source-row mappings. Inputs with unsupported curves, dispatchable loads, extra control fields or ambiguous targets remain outside the profile.

Let the ordered online reference rows be 1 to n, with scheduled powers p_i. At solved total reference power P, the adapter sets P_i to p_i for i>1 and P_1 to P minus the sum of the other schedules. Reversing the reference unit ordering can change the identity of the residual recipient. Reversing another bus's rows leaves this convention untouched. No active-power dispatch optimization or checking of individual economic capability is implied.

For solved total Q, aggregate lower L and total finite width W, unit i receives l_i + (Q−L)(u_i−l_i)/(W+eps), as in MATPOWER 8.1 pfsoln. A group whose width is below 10 machine epsilons instead receives equal increments relative to its unit minima. Offline source rows have zero P/Q and keep their positions. Machine-level Q is computed by convention; original AC bus equations alone do not identify that split. [MATPOWER 8.1 pfsoln](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/pfsoln.m#L49-L116)

In a limits-disabled solve, a reference may exceed a nominal reactive bound. In the limits-enabled profile, every native outer control stage must supply aggregate reference Q, and the last stage must match the reported original-source reading. Any Q at, beyond or too near the aggregate limits is refused, as is a missing trace or a changed reference bus. The margin is the larger of 1e-7 Mvar and one part in 1e12 of the largest absolute aggregate bound. The native runner observes the trusted original pandapower Q reconstruction after every Newton control stage. It executes the original function once per call and passes its outputs through. Tracking works only for the pinned native solver, basic options and a uniquely identified aggregate reference. This extension abstains at reference reassignment rather than approximating another engine's policy.

Use from a full repository checkout with gridwork-acpf/research/continued/parallel_reference on the Python module search path:

```python
from parallel_reference import prepare_parallel

model = prepare_parallel(source_case, enforce_q_limits=False)
# Solve model.case with unchanged topology and reference, retaining its generator row order.
source_pq = model.source_results(native_generator_pq, solved_reference_bus=ref_bus_id)
```

With limits enabled, supply `reference_q_stages` from the complete trusted native active-set trace. Constructed controls exercise an intermediate violation with an admissible final Q, a changed reference, unequal targets, zero ranges, single-reference parity and residual-recipient order. No additional case support is claimed for an OPF, unbalanced network, economic reallocation, changing topology, or multi-island reference selection.
