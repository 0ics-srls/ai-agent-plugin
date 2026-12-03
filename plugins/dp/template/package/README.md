# dp-__PKG__

A data package for the Data Platform: it reads a public CSV file and serves its rows as Tools.

| Path | What |
|---|---|
| `dataplatform.json` | the manifest: sources, pipeline (detect → fetch), dataset, UI |
| `classes/detect`, `classes/fetch` | the pipeline classes (proc-protocol 1.1), built from this repo |
| `schema/migrations/` | the dataset tables (additive; a registered file never changes) |
| `serving/dataset.odcs.yaml` | the data contract (tables and columns) |
| `serving/tools/public/` | Tools for consumers (REST, MCP, OpenAPI) |
| `serving/tools/operator/` | Tools for operators (Console screens) |
| `tests/` | SQL tests, Tool tests, conformance input of the classes |
| `ui/dist/` | the operator screen (a plain custom element, committed as it is served) |

Tools: `records_page` (keyset paging), `records_changes` (changefeed); operator: `records_admin_list`, `record_set_note`.
On MCP each is `__PKG___<tool>`.

Release: raise `version` in `dataplatform.json`, commit, tag `v<version>`, push the tag, register the tag.
