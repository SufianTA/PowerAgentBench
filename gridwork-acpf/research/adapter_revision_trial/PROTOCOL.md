# PowerGrid adapter revision trial

Frozen before the project lead ran the MATPOWER comparison, December 22, 2026. The service baseline is `2dc6b39608b7f18c47fadf83f1f0fa6696f9c941`. All tests exercise POST /api/regulation-audit. The study is internally designed. It makes no claim of independent selection by the PowerArena maintainers.

## Native software revisions

Run MATPOWER 7.1 (67975794a660ea4cf5c7e59204a336c7c1fcbb30) and 8.1 (1a828c7af590714499284e36ee9c81273388c594) with fixed Newton settings on identical case matrices exported once from 8.1. Test six basic-mode solves across case6ww, case30Q and case2869pegase. Also test four one-at-a-time reactive-limit solves on case6ww and case30Q. Predict convergence and acceptance in each matched profile. As a separate paired prediction, expect maximum bus voltage-magnitude differences below 1e-6 pu when both versions converge. No prediction about speed. Keep nonconvergence, incompatibilities and incorrect forecasts in the denominator. The separate pandapower suite selects 3.5.5 and 3.5.6.

## Adapter changes

A separate challenge author specifies the correct outcome of representation changes and defective exports before seeing the product internals. A separate control-edge suite examines the supported control contract. Each suite records its specific predictions before execution. Compare the service against those predictions, retain individual outcomes, and distinguish input errors from engineering decisions. A supported valid output should pass, a known physical violation should fail, and unsupported control claims should be explicitly disclosed. No judgement should silently substitute for missing evidence. Treat any false acceptance or false rejection as a defect requiring investigation. Never change the baseline verdict to improve the score.

## Revisions and replay

Classify disagreements as product defects, adapter problems, oracle errors or limits of the study using independently inspectable evidence. Preserve initial mismatches. Repeat tested corrections through the normal HTTP entry point. Report version comparisons, constructed scenarios, and evidence of prior-work regression separately. An agent-authored challenge is internal review. Further independent labs or maintainer-selected inputs would test a different claim.
