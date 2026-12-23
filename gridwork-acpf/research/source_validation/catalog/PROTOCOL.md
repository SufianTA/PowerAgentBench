# MATPOWER 8.1 source coverage — frozen protocol

## Cohort and endpoints

Use MATPOWER/matpower commit `1a828c7af590714499284e36ee9c81273388c594` (8.1), directory `data` tree `319f3af3b64acec8b527bf9b2501d1c3f0123e39`. Enumerate all 84 immediate tracked regular files ending in lowercase `.m`, ordered by the ASCII bytes of the filename. The 78 filenames beginning with `case` are the primary model-candidate denominator. The six contingency/scenario tables remain individually recorded as a helper stratum. No removal for size, grammar, convergence, load errors or model content. This is a release census, with no inference to other repositories or submissions.

Use the unchanged PowerArena bridge reader `literal.parse_source` (Git blob `acb7f3b58eb9cf815ada4978ad6eac70cc0f5fba`) and the release's actual `regulation_audit.check.inputs` (blob `cc7ada35bea218a21ed507d71b581a848c47f7b3`). The source checkout is SufianTA/PowerAgentBench at `79299dc83515f648f50d8337f259aba3980b1ae0`. Record SHA-256, Git blob ID, byte length, and exact first parser reason for every source. Inputs remain in the upstream checkout and transient native exports. Publish only receipts and code.

1. Run the released parser on the untouched bytes of all 84 files. Record model dimensions and accepted filenames. On an unsupported field, record the exact first rejected field if independently recoverable. Never infer all reasons from the first error.
2. Run the released reviewer's input gate on every parsed model with a structurally valid, finite unit-voltage placeholder of the required lengths, tolerance `1e-6`. This isolates source topology, regulator groups/targets/bounds and other eligibility gates. No fabricated state receives a physics verdict.
3. Use MATPOWER's native `loadcase` in Octave on every one of the 78 model candidates. Count native success/failure independently of literal acceptance. For each literal success compare version, baseMVA and every double of bus, gen and branch, with exact dimensions and preserved row order. Report number of unequal entries and maximum absolute difference. Record any independent loader mismatch and all release-reader refusals among native successes. Numeric OPF costs are discarded by the reader and excluded from equality. Extra fields are inventoried. A valid MATPOWER file can deliberately be outside the narrower source contract.
4. Among cases passing both source gates, order by bus count and then filename. Select smallest, lower median and largest (unique). Run native basic AC PF with Q-limit enforcement off. Audit each converged solution with the unchanged reviewer's full terminal physics method using original source order, both branch ends and generator totals by bus. Retain solver failures, indeterminate results and residuals. This probes the physics path. A real PowerArena upload/result ZIP, UID matches and manifest binding are additional conditions for a hosted grade.
5. If a single common, purely syntactic feature explains a material share of exclusions, a separately named candidate may be evaluated after unblinding. It must preserve every previously accepted result, strictly reject executable syntax or unsupported physical extensions and be compared with native results. Report all such changes as exploratory.

## Predictions made before running the census

- Fewer than half of the 78 model candidates will pass the released literal reader.
- At least one native-loadable original model will be refused by the released reader.
- No accepted matrix will differ in shape or exceed `1e-12 * max(1, abs(native))` elementwise from native loading.
- At least two of the three mechanically selected native PF trials will converge and pass the basic physics audit at `1e-6`.
