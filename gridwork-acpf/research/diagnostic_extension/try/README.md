# Try PowerGrid source review

[Open the public browser trial](https://powergrid-source-review.steve-d-engineering.chatgpt.site/) and select **Run source review**. With the +4 MVAr adjustment, the circuit predicts −1 MVAr and the export reports +3 MVAr at the sending end of the first branch. The page displays the original and adjusted receipts. Try zero to make both exports pass. The teaching case is generated locally in the browser. The initial run needs an internet connection to fetch the pinned Python runtime and reviewer. [Anonymous browser test on the deployed site](https://github.com/SufianTA/PowerAgentBench/actions/runs/51417211331).

| What you want to evaluate | Where to run it |
| --- | --- |
| The equations and the example in a notebook | [Open in Colab](https://colab.research.google.com/github/SufianTA/PowerAgentBench/blob/177f2ec1e0d468a30868b0dcede485004608df2d/gridwork-acpf/research/diagnostic_extension/try/powerarena_review.ipynb) or download [the notebook](powerarena_review.ipynb). Colab may require a Google account to start a runtime. |
| A second example with non-flat voltages | [Three-bus field example](../field_examples/radial3/README.md). The offline reviewer should accept the clean export and detect a 1.75 MVAr change at branch 2's receiving end. |
| Your own compatible PowerArena result | [Download the reviewer](https://github.com/SufianTA/PowerAgentBench/releases/download/powergrid-diagnostic-research-v1.0.0/PowerArena_Source_Review.zip), unpack it, and use the command below. Python 3.10 or newer is required. |
| A regression check in an adapter repository | [Private CI integration](../integrate/README.md). The example verifies the distributed kit and keeps your case and receipt on your runner. |

```sh
python review-export.py results.zip original.m --output receipt.json
```

Supply the original MATPOWER v2 file used for the custom run, including its exact bytes and line endings. The supported PowerArena v1 CSV exports use `pf-basic-v1` or `pf-qlim-v1`, PowerIO 0.12.5 and unchanged bus-type declarations. The tool retains both the hosted solver status and its own source decision. Use a new receipt filename on each run. [Input contract and historical measurements](../arena_bridge/README.md).

The [current CLI build](https://github.com/SufianTA/PowerAgentBench/raw/78aaf2a2fde73549c483cacd749bdf262d46b696/gridwork-acpf/research/diagnostic_extension/arena_bridge/PowerArena_Source_Review.zip) preserves an existing receipt and gives a short message with exit 1 for an unwritable output path. The browser, original research release and CI reproduction retain their original package digest. [Windows and Ubuntu check](https://github.com/SufianTA/PowerAgentBench/actions/runs/51418296362).

The public trial runs on the PowerGrid project's own site. Installing a solver or verifier in PowerArena's official runner follows the platform's maintainer process. [Project contribution record](../../../POWERARENA_CONTRIBUTION.md).

[Launch qualification and the seven PRs](QUALIFICATION.md) · [Measured scale trial](../scale_trial/README.md)
