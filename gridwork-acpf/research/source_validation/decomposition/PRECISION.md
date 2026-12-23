# Voltage and terminal export precision

Supply the full rounding increment for each run’s voltage magnitude in pu, voltage angle in degrees, active power in MW and reactive power in MVAr. The calculation assumes each saved value is within half that increment of its value before rounding. The caller supplies the increments from the export specification. A zero increment treats the corresponding field as exact. Source branch parameters and row identities are held fixed. The bounds require no statistical distribution.

For each source branch end, write the reconstructed power as

$$
S=A m^2+Dmn,\qquad
A=S_\mathrm{base}\overline{Y_{ss}},\quad
D=S_\mathrm{base}\overline{Y_{sr}}e^{i(\theta_s-\theta_r)} .
$$

Here $m,n$ are the two reported voltage magnitudes, and $s,r$ index the local and remote terminals. The admittances include the source transformer tap, phase shift and line charging. With magnitude half-step $h$, the squared local magnitude can change by at most $h(2m+h)$, and the magnitude product can change by at most $h(m+n+h)$. Its upper bound is $(m+h)(n+h)$.

Let $a$ be the maximum relative-angle error in radians. Two endpoint angles each rounded within half a step give one full angle step, capped at $\pi$. The relative-angle uncertainty of a self-loop is zero. For the coordinate of interest, let $p$ be the absolute value of that coordinate of $D$, and $q$ the absolute value of its perpendicular coordinate. Rotating $D$ by an angle of magnitude at most $a$ changes the coordinate by at most

$$
G=\min\{2p\sin^2(a/2)+q\sin(\min(a,\pi/2)),\; 2|D|\sin(a/2)\}.
$$

This follows by expanding the coordinate after rotation and by bounding the length of the rotation chord. Taking absolute values of each contribution gives the coordinate envelope

$$
E=|A_{\rm coord}|h(2m+h) + p h(m+n+h) +(m+h)(n+h)G + h_{\rm power},
$$

where $h_{\rm power}$ is the half-step in MW or MVAr for that coordinate. A separate numerical allowance of 64 floating-point spacings at the local arithmetic scale cushions evaluation of the AC equations in double precision. The receipt reports both quantities. Only the physical rounding envelope has the exact-arithmetic derivation above.

For signed residual $r=\text{export}-\text{reconstructed power}$, the reported lower bound on its absolute unexplained magnitude is $\max(0, |r|-E-\text{numeric allowance})$. A coordinate is resolved when its lower bound strictly exceeds the supplied threshold. Compatibility means that this test cannot distinguish the residual from the stated precision and tolerance. It gives no guarantee that a single voltage vector jointly attains all the coordinatewise intervals. A resolved result identifies a mismatch with the supplied source, voltage, export and precision assumptions. Its cause requires separate evidence.

## Frozen precision control

Run the control from this directory against the original nominal French ZIP in the transfer evidence.

```shell
python precision_control.py states-case2848rte-100.zip --output precision-control.json
```

The control uses the frozen MATPOWER basic export. Rounding only voltage magnitudes to six decimals and angles to three decimals leaves all exported powers intact. The largest apparent reconstruction discrepancy is **24.34671 MW** at the from end of branch 3747 (bus 1001 to bus 2540). All 15,104 component residuals lie inside the rounding and numerical allowances at zero comparison tolerance. Among coordinates with a raw discrepancy above 0.001 in their unit, the median rounding envelope is 3.28 times the absolute residual in MW and 4.60 times in MVAr. These ratios describe a single controlled case.

Adding a known 2.5 MW reporting offset to the already rounded case at branch 1, from end, identifies exactly that component. Its 2.60983 MW residual leaves a lower bound of 2.46032 MW after the allowances. Every input mutation and both state digests are recorded in the script or receipt.

## Independent census replay

```shell
python corroborate.py PATH/TO/archives --manifest PATH/TO/archive-manifest.json --output independent-census.json
```

For the released package with Polish inputs reconstructed separately, put the restored directory first, followed by the released archive directory. The independent script calculates line-side series current after the ideal transformer and adds charging at each end. It checks canonical source and state digests against the per-pair ledger, each per-pair component count at the diagnostic cutoff, and maximum absolute differences against the stored maxima. It also records how many input archives matched the original archive bytes. Repacking can change archive digests while preserving canonical case and state identity.
