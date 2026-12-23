# Prospective observation commitment

Protocol 32a3b04034392b360b17883c7ecaddd90e1d47c0. The original anonymous batch, concealed generator and answer key have been frozen. The implementation was separately deposited at 79cd9ea64abeb40ef0389244552031b496bffc70 and will receive only the anonymous batch.

| File | SHA-256 |
| --- | --- |
| inputs.json | b23678415310a94e231e11ff80d6bd7967164f72d7222b11ccd6c2281860db29 |
| key.json | c52e2375a4594d8907fa280bec7caac24194bfa408ca53ec0d288c3565183e94 |
| generate.py | 9db7b5ffbfcbec5cde8145975e48314f0e3ee273f8697d0d2834adfc7b7249b8 |

The 43 labeled rows consist of 18 identifiable matched singles, 8 matched joint corruptions, 6 clean candidates, 6 corrupted candidates with unavailable/unbound/invalid references, 3 unsupported candidates and 2 observation-identical ambiguous-origin histories. There are 42 distinct observation envelopes after dropping the opaque ID. Four distinct manufactured source circuits and five physical roots are represented. A dense Cartesian root calculation independently verified each ground-truth state before release. Frozen bytes use ASCII JSON, sorted keys, compact separators, and one trailing LF. The .py digest is the frozen source bytes, including the single terminating LF.
