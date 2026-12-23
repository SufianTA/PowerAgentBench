# Fixed-dispatch common-target PV groups

## Assumptions

Every machine in a group is online, injects at the same electrical bus, regulates the same local voltage magnitude, and has fixed scheduled active power. Each independent reactive range is a finite closed interval [l_i,u_i]. The network is balanced and steady-state with unchanged taps and topology. The profile has no remote controls, coupled capability curves, costs or discrete machine decisions. Offline rows do not enter a group. A slack active-power allocation is an additional choice and is outside the default PV result.

## Aggregate feasibility

Let q denote required total generator reactive power including local demand, and let L=sum(l_i), U=sum(u_i). Every feasible unit vector obeys L <= q <= U by summation. Conversely, for any q in [L,U] with U>L, set

```math
t=\frac{q-L}{U-L},\qquad q_i=l_i+t(u_i-l_i).
```

Then 0 <= t <= 1, every q_i lies in its own interval, and their sum is exactly q. For U=L, each machine is fixed at l_i and the single feasible total is L. Thus [L,U] is the exact aggregate feasible interval under these assumptions. The construction is one explicitly defined allocation. Where two or more ranges have positive widths, other allocations are usually possible for interior q. The electrical balance does not identify plant-level control participation or metered output.

The branch equations depend on the complex bus voltages; the bus injection depends on the sum of machine P and Q. Retaining the sum of scheduled P, common target and aggregate interval therefore preserves the local network constraints. In the limited profile the interior condition fixes voltage magnitude at target. Below target the local regulating group can operate at its upper reactive bound, and above target at its lower bound, according to the declared complementarity model. With a common sharing fraction all positive-width machines reach the same endpoint together. Equality of the underlying local feasible constraints does not establish uniqueness of a nonlinear network solution, convergence of Newton iterations, or the switch sequence followed by a particular solver.

## What the direct importer can encode instead

When a single machine j becomes the sole regulating generator and all others are fixed reactive injections at their input values r_i, the available interval becomes

```math
\left[l_j+\sum_{i\ne j} r_i,\ u_j+\sum_{i\ne j} r_i\right].
```

Its width is just u_j-l_j. Changing which machine appears first can change the interval even if total scheduled P, total original capability, topology and voltage targets are identical. If the two intervals both contain the requested total, the constrained voltage can agree while unit-level Q allocation differs. If only one contains that total, the two representations can place the bus in different control modes. These alternatives are falsifiable using a known physical injection and the solved voltages.

## Exact switching test

For the tested two-bus network, V1=1, V2=a+jb, X=0.25 and base=100 MVA. Fixed P at bus 2 gives b=0.1. At common target 1.04 pu, a is the positive square root of 1.04 squared minus 0.1 squared. The terminal equations give Q2=400(a²+b²-a)=18.56754257 MVAr. Therefore the target-holding interval in *demand* is [L-18.56754257,U-18.56754257]. Testing just inside and outside all six proposed boundaries yielded 36 native observations. The signs of voltage departures and both oriented terminal powers were checked alongside the active limit and total reactive supply.

[Measured thresholds](boundaries/README.md) · [Native MATPOWER allocation and source](https://github.com/MATPOWER/matpower/blob/1a828c7af590714499284e36ee9c81273388c594/lib/pfsoln.m) · [MATPOWER AC power flow](https://matpower.app/manual/matpower/ACPowerFlow.html) · [Upstream multi-generator classification and prior discussion](https://github.com/e2nIEE/pandapower/issues/2685)
