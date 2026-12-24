# Paired contingency decisions — evaluation protocol

## Question

Does a method identify a change in monitored-line overload after generator redispatch and preserve its decision under generator-row permutation? The unit of analysis is a pair of operating points on a published test network. The task concerns the specified line and double outage under a fixed AC power-flow profile.

## Frozen evaluation rules

- Supply the input matrices, two outaged lines, monitored line, and explicit MVA threshold. Predeclare which ratings are experimental. Inspect the apparent power at both ends of the monitored branch. Count an overload when the larger magnitude exceeds the stated threshold.
- Keep network topology, demand, monitored branch, outage and rating fixed within each redispatch pair. Verify pre-outage monitored-line loadings and convergence. Add a control by permuting generator rows of the changed case. Include both directions of change and controls with an unchanged decision. Report build failures and margins.
- Keep entire network identities together in any train/evaluation split. Shuffle case IDs independently of truth. Freeze predictions before opening pair labels. Public generated cases are a replay panel. An outside curator must supply a fresh private panel for an independent replication.
- The primary endpoint is the fraction of actual flips for which both decisions are right. Also report correct stable controls, false alarms, missed overloads, coverage and abstentions, with integer numerators and denominators. Missing answers cannot earn correct-pair credit. Zero eligible examples makes the corresponding rate undefined.
- Compare a fixed rule, a DC estimate, a numerical method using budgeted AC calls, and an AI participant on the same public inputs and declared quota. Log actual simulator queries. Scores from unmetered file predictions must identify that condition. No claim about a model population follows from one participant.
- Cross-check labels against native MATPOWER on the same case and profile. Report missing cases, convergence disagreements, margins, maximum terminal discrepancy and any threshold-crossing changes. A replay of a result by the implementation that generated it supplies a consistency check only.
- Run positive and negative tests through the fork's normal entry points. Keep public manifests and measured, versioned summaries. A difference between two predictions should yield a replayable input for the maintainer.
- Earlier upstream proposals remain separate. Approval is required before opening a new issue, pull request or external discussion on the strength of this work.

This is a protocol for an initial contributor-run experiment on public test systems. Future outside curators choose their own unpublished cases and keep their private scoring material locally.
