# When two current probes can distinguish branch operators

The two fitting probes recover a fixed, complex-linear current map on a *known* pair of terminals. Three limitations affect the interpretation. Finite current precision can move the fitted coefficients across a threshold, a parallel branch needs a trusted identity, and a third voltage can miss a nonlinear response. The controls below reproduce each limitation.

## Error budget and decision

For one terminal, write the underlying current as $I=aV_f+bV_t$. The inputs to the first two probes are $(1,1)$ and $(z_f,z_t)$. Suppose each reported complex current $m_j$ differs from its true value by absolute modulus at most $\epsilon$ per unit. The budget covers native arithmetic, quantization, transport, and any other observation error. The reviewer treats the source coefficients and applied phasors as the exact values represented by the protocol. Voltage uncertainty requires its own contribution to the current budget. These conclusions assume that the same linear operator and row mapping apply to all probes.

Let $D=z_f-z_t$. Linear inversion and the triangle inequality give

$$
\hat a=(m_1-z_t m_0)/D,\quad \hat b=(z_fm_0-m_1)/D,
$$

$$
|a-\hat a|\le r_a=\epsilon(1+|z_t|)/|D|,
\qquad |b-\hat b|\le r_b=\epsilon(1+|z_f|)/|D|.
$$

Each individual disk radius is attainable with independently directed errors in the two observations. For ideal unit phasors and adjacent colors on a $k$-color circle the common radius is $\epsilon/\sin(\pi/k)$. At minor angular separation $\theta$, the two-norm condition number of the fitting matrix is $\cot(\theta/4)$. It is 1 for two opposite colors and about 20.36 for adjacent colors out of 32.

For source coefficient $s$ and recovered coefficient $c$ with radius $r$, the possible discrepancy lies between $\max(0,|c-s|-r)$ and $|c-s|+r$. A row is forced different if any lower bound exceeds tolerance. It is conditionally within tolerance if every upper bound is at most tolerance. Other rows are indeterminate. These intervals may be conservative because they use the first two currents for the coefficient fit.

At the third input $(w_f,w_t)$, define $\beta=(w_f-w_t)/D$ and $\alpha=w_t-\beta z_t$. The fitted third current is $\alpha m_0+\beta m_1$. A residual exceeding $\epsilon(1+|\alpha|+|\beta|)$ rules out the combination of the assumed fixed local model, row mapping, voltages, and budget. This check has precedence over the coefficient decisions. A small residual supplies a consistency observation at one voltage.

The optional reviewer computes all center operations on exact rational representations of the parsed binary numbers, encloses each square root with integer arithmetic, and rounds displayed lower and upper endpoints outwards. For $|V|\le V_{\max}$ it reports a conditional terminal-power bound $S_\mathrm{base}V_{\max}^2(U_a+U_b)$, taking the maximum across terminals. The $U$ values are the respective coefficient-discrepancy upper bounds. The power field is null on a third-probe inconsistency. The coefficient endpoints in that case describe the first two samples only.

## Reproduced finite-precision controls

Complete graphs force the stated color counts. Each fixture uses a transformer stamp with resistance, charging, a magnitude tap, and a phase shift. In the first experiment, the native operator exactly equals the source. Two bounded current perturbations target the closest-spaced colors; other readings retain only evaluation rounding. Every sample is independently compared with the exact dot product of its generating binary64 coefficients and phasors. The largest audited current error was below $9.901\times10^{-7}$ pu. The supplied budget was $10^{-6}$ pu and the coefficient tolerance was $5\times10^{-6}$ pu.

| Colors | Closest separation | Observed peak coefficient error, pu | Guaranteed radius, pu (rounded for display) | Original decision | Budget-aware decision |
|---:|---:|---:|---:|---|---|
| 2 | 2.00000 | 9.900e-7 | 1.000e-6 | Within | Within |
| 3 | 1.73205 | 1.143e-6 | 1.155e-6 | Within | Within |
| 4 | 1.41421 | 1.400e-6 | 1.414e-6 | Within | Within |
| 8 | 0.76537 | 2.587e-6 | 2.613e-6 | Within | Indeterminate |
| 16 | 0.39018 | 5.075e-6 | 5.126e-6 | Different | Indeterminate |
| 32 | 0.19603 | 1.010e-5 | 1.020e-5 | Outside linear model | Indeterminate |

A second kernel rounds every real input, multiplication, addition and subtraction to IEEE binary32 when forming each complex dot product. With a $4\times10^{-6}$ pu observation budget and the same coefficient tolerance, the results were as follows.

| Colors | Audited peak current error, pu | Original peak coefficient error, pu | Original decision | Budget-aware decision |
|---:|---:|---:|---|---|
| 2 | 8.969e-7 | 3.741e-7 | Within | Within |
| 8 | 1.374e-6 | 1.083e-6 | Within | Indeterminate |
| 32 | 1.681e-6 | 3.694e-6 | Within | Indeterminate |

The reverse error also occurs. On the 32-color fixture, change the from-terminal coefficients on row $30\to31$ by opposite amounts of $3.2\times10^{-6}$ pu. Every one of the original current observations remains within $6.274\times10^{-7}$ pu of this changed model. At a coefficient tolerance of $3\times10^{-6}$ pu and current budget of $10^{-6}$ pu, the original reviewer says within tolerance and the bounded reviewer returns indeterminate. Both underlying operators can produce those observations within the budget. The fixtures establish existence and conditioning effects; their frequencies have no population interpretation.

## Two observational ambiguities

- **Parallel rows.** The two-branch fixture has the same terminal buses for both rows. Exchanging the physical stamps changes the largest coefficient by 5 pu. If a crosswalk exchanges the two labels as well, every current observation is identical to the original, at every voltage. Checking the row roster detects a missing or duplicate identifier. Establishing which device carries that identifier takes independent provenance.
- **Voltage dependence.** Add the smooth current $25\prod_{j=0}^{2}(V_t-V_t^{(j)})$ to one terminal. It vanishes at all three protocol voltages. Both reviewers accept the observations under the linear assumption. At $V_t=0.97e^{0.30i}$, the added current has modulus 1.90216 pu. Additional predetermined probes can serve as further falsification checks and still leave other voltages untested.

## Native matrix comparison

The pandapower provider in `native_operator.py` already has the assembled branch-current matrices and its source-to-native crosswalk. Reading the four entries for each mapped row and adding associated metered shunts gives the same coefficient comparison directly. The six existing compiled runs confirm the agreement.

| Case | Stock mismatched rows, direct / probes | Metered mismatched rows, direct / probes | Largest direct vs recovered gap across arms, pu |
|---|---:|---:|---:|
| case39 | 0 / 0 | 0 / 0 | 5.729e-14 |
| case300 | 16 / 16 | 0 / 0 | 2.344e-13 |
| case1888rte | 168 / 168 | 0 / 0 | 2.729e-12 |

These runs show parity for the fixed local stamps. Direct access also allows inspection of every matrix column for unexpected dependencies. The probe interface serves providers that can evaluate arbitrary bus-voltage inputs and return signed complex currents with reliable row IDs, including providers that do not expose their matrices. Two fitting vectors and one check vector are shared across the network. The pandapower runs do not establish a runtime or accuracy advantage for probing.

## Reproduction

Run from this directory with Python 3.10 or later. The reviewer and fixtures use the standard library.

```sh
python -m unittest discover -v
python test_uncertainty.py --stress
python uncertainty.py review source.json measurements.json --current-error-pu 1e-6 --coefficient-tolerance-pu 5e-6
```

Use a source case and its matching `ac-operator-observations/v1` packet for the third command. The Python entry point is `uncertainty.review(case, obs, *, current_error_pu, coefficient_tolerance_pu=1e-8, vmax=1.1)`. The CLI returns 0 for within tolerance under assumptions, 1 for a forced discrepancy, and 2 for an indeterminate, inconsistent or unavailable result. The caller supplies the current budget; the reviewer cannot infer its validity from the three observations.
