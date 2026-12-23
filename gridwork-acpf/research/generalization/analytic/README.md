# A closed-form check for an offline-first PV generator

A lossless two-bus case isolates the effect of generator order. Bus 1 fixes the voltage at 1 pu and zero degrees. Bus 2 injects 40 MW at a 1.04 pu setpoint on a 100 MVA base, through a 0.25 pu series reactance. An offline generator at bus 2 carries a deliberately different 1.18 pu setpoint. The two source tables differ only in the order of these co-located generator rows. A 60 MW, 15 Mvar load at the slack bus keeps the slack generator supplying positive active power.

## Reference equations

Write the bus 2 voltage as `a + jb`. The active injection fixes `b = X P / baseMVA = 0.1`. For the specified PV condition, the positive-real voltage solution has `a = sqrt(1.04² − b²)`. Bus 2 voltage magnitude is `hypot(a,b)` and its angle is `atan2(b,a)`.

Define terminal power as flowing **from the indicated bus into the line**. From bus 1, active and reactive power are `−b` and `1 − a`, multiplied by `baseMVA / X`. From bus 2 they are `b` and `a² + b² − a`, with the same factor. These expressions follow from `S = V conj(I)` with a single series reactance and zero shunt.

If the converter demotes the only online PV generator to a static generator with its source reactive reading of zero, the bus instead satisfies `a² + b² − a = 0`. Its high-voltage root is `a = (1 + sqrt(1 − 4b²))/2`. This second solution gives a numerical prediction for the wrong bus role, including a plausible converged voltage.

## Reproduce

The native workflow solves both orders on pandapower revision `9860f086ccfa9b3a578b5a7c5c6a536e832fa183`, applies only the online-representative production patch and repeats. Each run starts flat with reactive limits disabled. The independent reference and saved-receipt check use only Python's standard library.

```sh
python gridwork-acpf/research/generalization/analytic/trial.py verify gridwork-acpf/research/generalization/analytic/evidence.json
```

The absolute comparison tolerances are 1e-9 pu, 1e-7 degrees and 1e-6 MW or Mvar. This single synthetic circuit tests generator-role semantics and oriented terminal powers under one operating condition. The four runs represent two row orders on two converter implementations.
