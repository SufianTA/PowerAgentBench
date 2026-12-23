# A three-bus family with an exact reactive-limit release boundary

Two networks can have identical initial voltages, generator outputs and reactive-limit violations while requiring opposite decisions about restoring voltage control. The parameter varied here is the link between two generators. The family supplies an analytical oracle, a deliberately constructed failure region for a first-order test, and portable MATPOWER inputs.

## Circuit and exact boundary

Use three lossless series branches with zero charging, net active injections of zero, zero phase angles, and voltage setpoints of 1 pu. Let the positive magnitudes of the series susceptances be $h$ between the slack and A, $d$ between the slack and B, and $c$ between A and B. With all buses regulating, every voltage is one and both net reactive injections are zero. Set the upper net reactive limit at A to $-a$ and the lower one at B to $+b$, where $a,b>0$. With bus voltage magnitudes $t$ and $u$, respectively, the fixed-limit AC equations are

$$-a = t[h(t-1)+c(t-u)], \qquad b = u[d(u-1)+c(u-t)].$$

At the transition, A is simultaneously at its upper bound and at its setpoint. Substituting $t=1$ into the first equation gives $u=1+a/c$. The second equation then gives

$$ b_* = a(1+d/c)(1+a/c). $$

The same boundary follows from the other side. With A regulating, write $u=1+y$ and choose the positive high-voltage solution of $(d+c)y(1+y)=b$. A must supply $q_A=-cy$. As $y$ increases with $b$, this branch satisfies its upper limit precisely when $b\geq b_*$. At equality both masks give the same voltages and injections. A program that scores mask disagreement alone can label this equality as an error.

The direction of the frozen voltage crossing also has an explicit check. Eliminating B at fixed $b>0$ gives

$$u(t,b)=\frac{d+ct+\sqrt{(d+ct)^2+4(d+c)b}}{2(d+c)}.$$

Set $F(t,b)=t[h(t-1)+c(t-u(t,b))]+a$. At a root of $F$, $F_t=-a/t+t[h+c(1-u_t)]$. Differentiating B's equation gives $u_t=c/(d+c+b/u^2)<1$ and $u_b>0$. Hence $F_t>0$ whenever $t>\sqrt{a/h}$ and $F_b=-ctu_b<0$. Along a connected solution branch in that interval, $dt/db=-F_b/F_t>0$. The frozen A voltage exceeds 1 above the crossing and is below 1 beneath it. The tests check that B remains above its setpoint, both opposite bounds are inactive, and the voltages remain between 0.9 and 1.1 pu throughout the scored examples. The statement concerns that high-voltage, zero-angle branch. Other AC roots and dynamic stability are outside its scope.

## What the linear prediction misses

Dropping products of voltage deviations gives the first-order crossing $b_{\rm lin}=a(1+d/c)$. For strict $b_{\rm lin}<b<b_*$, it predicts a release that the nonlinear equations do not require. The absolute threshold error is $a^2(1+d/c)/c$. The normalized error $(b_*-b_{\rm lin})/b_{\rm lin}$ equals $a/c$. This is an exact test of the finite-perturbation error on this circuit. The expression is specific to this family.

At $h=d=10$, $a=0.1$ and $b=0.25$ on a 100 MVA base, both circuits start with the same 10 MVAr upper-limit violation at A and 25 MVAr lower-limit violation at B.

| A-B susceptance | Exact crossing | Frozen A voltage | Admissible A voltage | Result |
| ---: | ---: | ---: | ---: | --- |
| 4 pu | 0.35875 pu | 0.99766730 pu | 0.99766730 pu | Remains at upper Q limit |
| 20 pu | 0.15075 pu | 1.00391602 pu | 1.00000000 pu | Resumes voltage control |

The generated case files supply ordinary finite generator limits on a 100 MVA base. The fixed reactive demands are signed, +100 MVAr at A and -100 MVAr at B. Physical generator Q equals net injection plus this demand. Local generation equals local active demand so net P remains zero. The challenge is intentionally manufactured and makes no claim about operating frequencies.

## Compare against the production decision threshold

PowerGrid requires a wrong-direction displacement above $\tau=10^{-4}$ pu. With $D=hd+hc+dc$, the tangent gives $\Delta t=[cb-(d+c)a]/D$. Its guarded crossing is $b_{\rm lin}+\tau D/c$. The exact crossing for the same voltage displacement follows by substituting $t=1+\tau$, $u=[(h+c)t-h+a/t]/c$ and $b=u[d(u-1)+c(u-t)]$ in the nonlinear equations. This compares like voltage tolerances. It is distinct from the threshold for the mathematical act of release.

At $h=d=10$, $c=4$, $a=0.1$, the guarded linear threshold is 0.3545 and the first physical release occurs at 0.35875 pu. Taking $b=0.357$ places the case strictly between them: the production screen flags A, while the frozen A voltage is below target and is physically admissible. The cross-check executes the actual sparse screen on these parameters and checks its individual bus IDs and predicted displacements against the closed-form tangent.

## Independent numerical check

The standard-library runner uses complex terminal currents, a finite-difference Newton solve and explicit enumeration of all four local control masks. It also bisects over $b$ to locate the frozen voltage crossing without using the analytical formula. A second check supplies identical MATPOWER inputs to PYPOWER's AC solver with the masks specified externally, and asks Gridwork to select the eligible controls itself.

Three choices apiece for $h,d,c,a$ give 81 parameter groups. For each group the five operating points are $0.9b_{\rm lin}$, $b_{\rm lin}$, the midpoint of the two boundaries, $b_*$ and $1.1b_*$. The 81 points at exact equality are recorded separately. The 81 midpoint false positives were deliberately selected. Their frequency is a consequence of the sampling design.

From this directory:

```sh
python -m unittest -v test_three_bus
python three_bus.py --output sweep.json --cases fixtures
python -m pip install numpy==2.2.6 scipy==1.15.3 PYPOWER==5.1.19
python reference.py
```

The [workflow](../../../../.github/workflows/gridwork-analytic-release.yml) reproduces the numerical check and exports the full 405-row evidence, the matched input pair and the third-party voltage comparison. The [small receipt](receipt.json) contains the scored counts and largest discrepancies. The [cross-engine receipt](reference-results.json) includes the actual production predictions and [verified run](https://github.com/SufianTA/PowerAgentBench/actions/runs/51270534146). The [two example networks](fixtures) can also be used directly.

The underlying PV/PQ switching problem and its Q-V complementarity conditions are established. Zeng and colleagues document incorrect converged solutions and load margins under logical switching, and Pirnia and colleagues formulate voltage recovery as a complementarity problem. This worked family is a verification instrument for case-level screening and comparison. [Zeng et al. (2023)](https://doi.org/10.1016/j.ijepes.2022.108905) � [Pirnia et al. (2013)](https://doi.org/10.1049/iet-gtd.2012.0592)
