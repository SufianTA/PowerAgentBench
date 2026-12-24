# Test the paired-outage playbook through MCP

The candidate changes one existing engineering skill in [PowerSkills at 63610295](https://github.com/Power-Agent/PowerSkills/tree/636102954ff9522e7b161cbb2e3863746afa78cc). The worked example uses its tracked case39 fixture and the [companion PowerMCP candidate](https://github.com/SufianTA/PowerMCP/commit/a5b863def281881e7d56cb22f41650ade10e06c5). The skill requires an installed MCP server that advertises the new tool through discovery.

On Windows, the repository's quick validator accepted the patched playbook, its validator regression passed and compilation succeeded. The stdio replay initialized the real PowerMCP server, verified discovery, obtained an unavailable verdict for an empty network, loaded the original case39, solved its base case, checked line identity, applied both outages and compared both terminal apparent powers. The monitored line exceeded the 50 MVA exercise rating and stayed within the 65 MVA exercise rating. [Full signed readings and both margins](windows-stdio.json)

From this directory, use a Python 3.12 virtual environment, Git and a clean checkout. Each replay requires a fresh receipt path.

```sh
git clone https://github.com/Power-Agent/PowerSkills.git skills
git -C skills checkout --detach 636102954ff9522e7b161cbb2e3863746afa78cc
git -C skills apply ../thermal-paired-outage.patch
python -m pip install pytest PyYAML
python skills/skill-creator/scripts/quick_validate.py skills/powerskills-engineering/skills/thermal-overload-mitigation
python -m pytest -q skills/skill-creator/tests/test_quick_validate_encoding.py
python -m compileall -q skills/skill-creator/scripts skills/skill-creator/tests
git clone https://github.com/SufianTA/PowerMCP.git mcp-source
git -C mcp-source checkout --detach a5b863def281881e7d56cb22f41650ade10e06c5
python -m pip install ./mcp-source
python replay.py skills mcp-receipt.json
```

The demonstration identifies a single native line by its active pandapower row ID. The two ratings are explicit teaching assumptions. An operational rating and any additional limits would require the corresponding engineering inputs. The example becomes a candidate for the original PowerSkills repository once PowerMCP makes the tool available to the target audience.
