# Review a private PowerArena export in CI

Copy [review-private.py](review-private.py) into your repository as `ci/review-private.py`. The fetch step below uses Bash and curl. The reviewer itself needs Python 3.10+ and the standard library. Run it in a trusted job. Stage the custom result ZIP and the exact original uploaded MATPOWER v2 file on your runner. Set `PRIVATE_RESULTS_ZIP` and `PRIVATE_ORIGINAL_M` to their local paths, and `PRIVATE_RECEIPT` to a fresh filename in an existing private directory.

```bash
set -eu
umask 077
kit_dir=$(mktemp -d)
trap 'rm -rf -- "$kit_dir"' EXIT
curl --fail --silent --show-error --location \
  'https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-diagnostic-research-v1.0.0/PowerArena_Source_Review.zip' \
  --output "$kit_dir/kit.zip"
python -I ci/review-private.py "$kit_dir/kit.zip" \
  "${PRIVATE_RESULTS_ZIP:?}" "${PRIVATE_ORIGINAL_M:?}" "${PRIVATE_RECEIPT:?}"
```

The script checks the release's pinned SHA-256 before unpacking or executing the reviewer. For an offline job, stage the same public kit ahead of time and use the final command with that local path. The reviewer reads both inputs locally and writes its JSON with `--output`. Keep the input files and receipt in the private job workspace, outside artifact and cache globs. The receipt contains file hashes and may include solver labels and numerical witnesses.

| Exit | CI interpretation |
| --- | --- |
| 0 | Every listed solver passed the source review. |
| 2 | At least one solver was inconsistent and all solvers could be graded. Inspect its witness privately. |
| 3 | The archive or at least one solver could not be graded. Other solvers may still have findings in the receipt. |
| Other nonzero | The recipe or tool failed, for example a kit digest mismatch or an unwritable receipt. |

The unmodified final command fails the job for every nonzero exit. The grader supports PowerIO 0.12.5 custom CSV exports for `pf-basic-v1` and `pf-qlim-v1`. The [format guide](../arena_bridge/README.md) describes source binding, units and coverage. The [fixture test](test_recipe.py) checks all three review outcomes plus rejection of a changed kit.
