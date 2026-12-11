# AIDI 1100 · Queens home-sales project

This course project designs a model that takes a Queens address and proposed sale date and estimates the chance of selling above the median of recent eligible sales in the same ZIP. The estimate helps a home seller decide whether to discuss an above-median asking price.

**Current stage** · Assignment 3 research and design. See [A3.md](A3.md) for the working submission and [PROJECT.md](PROJECT.md) for the next decision.

## Assignments

| Assignment | Workflow |
| --- | --- |
| A3 · Research and design | [Harness, decision notes, source checks and candidate features](stages/A3.md) |
| A4 · Train and evaluate | [Training pipeline, experiments and model handoff](stages/A4.md) |
| A5 · Serve the model | [Data import, FastAPI endpoint and feature parity tests](stages/A5.md) |

## Using the harness

Open the repository root in Codex and ask “What should I do for Assignment 3?” or “Catch me up” for a read-only status summary. The agent starts with [AGENTS.md](AGENTS.md), reads the [project glossary](GLOSSARY.md), and uses the [decision skill](.agents/skills/assignment-decision/SKILL.md) to research choices and record the student's reasoning. The [lecture map](PROJECT.md#course-lecture-map) links the course material used to design the workflow.

The [A3 workflow](stages/A3.md#primary-data-for-the-supported-track) links to the official Queens workbooks and PLUTO 24v2 download. Use `data/raw/` for downloaded inputs as the project moves into implementation.
