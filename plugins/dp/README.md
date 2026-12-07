# dp — a plugin of the ai-agent catalogue

**v2.32.13** — Data packages for the Data Platform (dp-*): scaffold, change, validate locally with the Host's own checks, register; with a local Data Platform in docker.

Start with `/dp:dp-help`. A data package is a git repo that teaches the data-type-neutral Data Platform Host one kind of data: its tables, how it is fetched, and the Tools that serve it on REST and MCP. It needs docker and bash (Git Bash on Windows), and the Data Platform images: no public release of them exists yet.

Install: `claude plugin marketplace add 0ics-srls/ai-agent-plugin`, then `claude plugin install dp@ai-agent`. How it
works, with the diagrams of which command comes when: https://github.com/0ics-srls/ai-agent-plugin/blob/master/FLOW.md —
how to update, what the plugin writes in a project and the other plugins of the catalogue are in the
repository's README: https://github.com/0ics-srls/ai-agent-plugin

Copyright (c) 2026 0ics srl. Mozilla Public License 2.0, see LICENSE.
