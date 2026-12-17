# AIDI 1100 · Queens home-sales project

This course project designs a model that takes a Queens address and proposed sale date and estimates the chance of selling above the median of recent eligible sales in the same ZIP. The estimate helps a home seller decide whether to discuss an above-median asking price.

**Current stage** · Assignment 4 expanded development experiments and model review. See [A4.md](A4.md) for the spec and results, [A3.md](A3.md) for the design, and [PROJECT.md](PROJECT.md) for the next action.

## Assignments

| Assignment | Workflow |
| --- | --- |
| A3 · Research and design | [Harness, decision notes, source checks and selected features](workflows/A3.md) |
| A4 · Train and evaluate | [Training pipeline, experiments and model handoff](workflows/A4.md) |
| A5 · Serve the model | [Data import, FastAPI endpoint and feature parity tests](workflows/A5.md) |

## Using the harness

Open the repository root in Codex and name the assignment or say `Catch me up`. [AGENTS.md](AGENTS.md) points to [CONTEXT.md](CONTEXT.md) for assignment selection and to the [workflow phases](workflows/CONTEXT.md). Reusable skills live in [`.agents/skills/`](.agents/skills/). The route map follows the solo approach in the [ICM Software Workspace Template](https://github.com/bipin-a/icm-software-workspace-template).

Ask `Check the project docs` to review evidence against the current assignment. Run `python tools/check_harness.py` from the repo root to check assignment routes, phase links, and skill definitions.

After changes to entry instructions or routing, also run the [fresh-session walk test](A3.md#walk-test). For delivery checks, use the [verification record](workflows/04_validate/CONTEXT.md#verification-record); for an assembled A5 service, use the [integration review](.agents/skills/assignment-review/SKILL.md#a5-integration-review).

The [skill menu](CONTEXT.md#common-requests) shows what to ask for. In Codex you can say `Catch me up`, `Hand this off`, or `Use $grill-with-docs to review my A5 plan`.

The [A3 workflow](workflows/A3.md#primary-data-for-the-supported-track) links to the official Queens workbooks and PLUTO 24v2 download. Use `data/raw/` for downloaded inputs as the project moves into implementation.

## Run A4 locally

Use Python 3.13. Put `2024_queens.xlsx`, `2025_queens.xlsx` and `nyc_pluto_24v2_csv.zip` in `data/raw`, or pass their directory with `--raw-dir`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m queens_sales.build_training
```

The build creates `training.csv`, `build-report.json` and `example-input.json` in `data/processed`. Keep confirmed multi-lot exclusions in a separate CSV with `bbl`, `sale_date`, `sale_price` and `evidence` columns. Pass it to the build with `--confirmed-multi-lot` if applicable.

Rerun any development experiment by giving its `config.json` path. The result is written next to the config. Use `--output` to compare a rerun without replacing a saved result.

```powershell
.\.venv\Scripts\python.exe -m queens_sales.experiments experiments/00-benchmark/config.json
.\.venv\Scripts\python.exe -m queens_sales.experiments experiments/01-logistic/config.json
```

The selected three-feature boosting model and exact A5 example are in [`artifacts/a4-boosting`](artifacts/a4-boosting/). Its [evaluation record](artifacts/a4-boosting/evaluation.json) reports development results and no new holdout score. The original forest and its historical July–December result remain in [`artifacts/a4`](artifacts/a4/). Use [the selected A5 handoff](A4.md#part-5--handoff-to-a5).

### Expanded A4 development experiments

The [expanded specification](A4.md#expanded-development-experiment-specification--december-17) reopens model selection with nested chronological cross-validation, feature subsets, hyperparameter grids, and threshold diagnostics. Install the optional plotting dependency, then run the study:

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib==3.10.7
.\.venv\Scripts\python.exe -m queens_sales.exploration
```

Results go to `experiments/expanded`: the saved `plan.json`, environment/data/source checksums, per-candidate search scores and out-of-fold predictions, a leaderboard, a report, a comparison plot, and rolling-window sensitivity results. Resume unchanged inputs with `--resume`. To reproduce one candidate without replacing the study, use its ID from the report:

```powershell
.\.venv\Scripts\python.exe -m queens_sales.exploration --plan experiments/expanded/plan.json --only forest--all6 --output-dir experiments/reproduction
```

`--only` reproduces the candidate's nested evaluation; a one-candidate report is not the full study's selection. Keep the full saved plan for comparison.

The student selected the [report's three-input boosting model](experiments/expanded/REPORT.md) under the confirmed 0.005 absolute mean Brier gap. See the [A4 interpretation](A4.md#expanded-development-results--december-17) and [comparison plot](experiments/expanded/comparison.png). Threshold curves show class-metric trade-offs; they do not improve probability scores. The experiment command uses January–June development rows and does not replace fitted artifacts or rescore the holdout.

Preview the shortlisted model's feature parity and per-home SHAP explanation on the saved example, using a development-only refit:

```powershell
.\.venv\Scripts\python.exe -m queens_sales.candidate_preview
```

The [preview JSON](experiments/expanded/preview--boosting--size-type.json) records the earlier candidate preview. After student selection, export a new fitted bundle using `.\.venv\Scripts\python.exe -m queens_sales.select_model`. The default output `artifacts/a4-boosting` already contains the selected model, so reproducing the export requires a fresh `--out-dir`; existing bundles are protected against overwrite. This exporter does not rescore July–December. The notebook now displays the selected boosting model and its saved nested predictions.

### Try the saved model

From the repository root, run the recorded example using the same fitted pipeline and feature module as A4.

```powershell
.\.venv\Scripts\python.exe -m queens_sales.demo
```

The demo also shows the reference probability and each original feature's positive or negative contribution in percentage points. They explain the model's estimate rather than changes in the actual sale price. The saved reference sample contains 100 January–June rows. To regenerate the reference and saved explanation after rebuilding the training table, run:

```powershell
.\.venv\Scripts\python.exe -m queens_sales.explain
```

This loads the selected fitted model without training it or rescoring the holdout. Regenerating its reference requires the exact training-table checksum in the selected metadata. A rebuild or Git checkout can change CSV line endings; if that changes the checksum, rerun the selected development candidate on that table and export to a fresh directory. The saved demo and A5 inference use the bundled reference and do not need the training CSV.

To try a different Queens home, use its 10-digit borough, block and lot ID (BBL) with `--bbl` and set the proposed date with `--date YYYY-MM-DD`. This reads the lot from the archived PLUTO ZIP in `data/raw`. The shared builder retains building age for experiments, but the selected model uses only lot area, building floor area, and building class. The date remains part of the request contract.

The [A4 evaluation notebook](notebooks/a4-model-evaluation.ipynb) has saved outputs, including a sample prediction, confusion matrix, accuracy, precision, recall, F1, ROC AUC, and calibration. The charts use the April–June validation folds. To rerun the cells in VS Code or Jupyter, use the Python environment from the A4 setup and add the notebook dependencies.

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib==3.10.7 ipykernel==6.30.1
```
