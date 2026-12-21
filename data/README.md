# RailAI data policy

RailAI 7 uses different sources for the passenger tracker, archived journeys and the research lab. Check the label and date before interpreting a result.

| Source | How RailAI uses it | What the repository includes |
| --- | --- | --- |
| RailRadar | The server requests the selected train's report and route. Freshness and provider availability affect what the tracker can show. | [Provider adapter](../src/sentinelx/live.py) and [configuration instructions](../docs/TRACKER.md). Operators supply their own server credentials. |
| [Indian Railways runs](https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs) | The training pipeline checks dated stops and learns how a train's delay tends to change before the next scheduled station. | [92 source files listed by hash](../training/sources.json), [processing scripts](../training/), compressed summaries with recent stop records and [exported model](../src/sentinelx/bundle/). |
| Reference and test material | Station names help passengers search. The labelled opening journey demonstrates the interface. The separate research lab generates synthetic journeys. | A station lookup, [sample trip](../public/tracker/sample.json), test fixtures and lab code. |
| Passenger observations | Location powers the optional speedometer. A separate journal can record reports with consent. | The [journal code](../src/sentinelx/research.py) and validation tests. Passenger journals, GPS trails and device identifiers stay out of Git. |

## Reuse and privacy

The published history covers selected trains between January 2020 and September 2026. The upstream dataset lists GPL v3. Preserve the [attribution](../training/NOTICE.md) and [license](../training/GPL-3.txt) with the derived history. See [data quality, exclusions and rebuild instructions](../docs/DATASETS.md) before interpreting results. The raw private uploads and full SQLite database are excluded.

Never commit API keys, signing material, personal travel records, tickets or restricted archives. Use fictional inputs for issue reports. Read the [privacy guide](../docs/PRIVACY.md) for local storage and deletion controls and the [contribution guide](../docs/CONTRIBUTIONS.md) for opt-in sharing. Public research uploads are disabled on temporary storage.
