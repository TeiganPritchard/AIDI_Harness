# AIDI 1100 · Queens home-sales project

This course project designs a model that takes a Queens address and proposed sale date and estimates the chance of selling above the median of recent eligible sales in the same ZIP. The estimate helps a home seller decide whether to discuss an above-median asking price.

**This branch** · Assignment 3 research and design. See [A3.md](A3.md) for the write-up and [PROJECT.md](PROJECT.md) for the next action. The [A4 training branch](https://github.com/TeiganPritchard/AIDI_Harness/tree/a4-training) holds the pipeline, experiments, and fitted model.

## Assignments

| Assignment | Workflow |
| --- | --- |
| A3 · Research and design | [Harness, decision notes, source checks and selected features](workflows/A3.md) |
| A4 · Train and evaluate | [Training pipeline, experiments and model handoff](workflows/A4.md) |
| A5 · Serve the model | [Data import, FastAPI endpoint and feature parity tests](workflows/A5.md) |

## Using the harness

Open the repository root in Codex and ask “What should I do for Assignment 3?” or “Catch me up”. [AGENTS.md](AGENTS.md) points to the [assignment routes](CONTEXT.md#assignments), [ICM-style phases](workflows/CONTEXT.md), and [skill menu](CONTEXT.md#common-requests).

Run `python tools/check_harness.py` from the repo root to check the routes, phase links, and project skills. The [A3 workflow](workflows/A3.md#primary-data-for-the-supported-track) links to the official Queens workbooks and the PLUTO 24v2 archive.
