# AIDI 1100 · Queens home-sales project

This course project designs a model that takes a Queens address and proposed sale date and estimates the chance of selling above the median of recent eligible sales in the same ZIP. The estimate helps a home seller decide whether to discuss an above-median asking price.

**Current stage** · Assignment 5 import, feature parity, and HTTP endpoints verified in Docker. The recorded walkthrough remains pending. See [A5.md](A5.md) for the contract and evidence, [A4.md](A4.md) for the selected model, and [PROJECT.md](PROJECT.md) for the next action.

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

## Run the A5 import and parity check

Use the Python environment from the A4 setup below. Keep `nyc_pluto_24v2_csv.zip` in `data/raw`, then run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m queens_sales.import_pluto
.\.venv\Scripts\python.exe -m queens_sales.serving_data --output artifacts/a5/import-parity.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The import writes `lots.csv`, `rejects.csv`, and `manifest.json` in ignored `data/serving`. Rerunning replaces the outputs deterministically. The serving-data check resolves the A4 example from the clean CSV, uses the unchanged shared feature module, and verifies feature order, probability, class, and SHAP reconstruction. [Recorded results](A5.md#import-and-feature-parity-verification--december-17)

To demonstrate a rejected negative lot area without changing the real imported dataset:

```powershell
.\.venv\Scripts\python.exe -m queens_sales.import_pluto tests/fixtures/pluto_serving.csv --output-dir data/serving-demo
Get-Content data/serving-demo/rejects.csv
```

The fixture includes the saved A4 property, fictional ambiguous-address lots, an identical duplicate, and one bad record. Inference reads only the clean CSV and its manifest; it does not need the raw archive, sales workbooks, training CSV, or rejects log. Run imports before starting a reader; an incomplete or mismatched data/manifest pair is rejected.

## Run the A5 API

Install the updated dependencies, run the import above, then start the extended A2 app:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn Assignment2:app --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/predict' -ContentType 'application/json' -Body '{"address":"19-48 81 STREET, Queens, NY 11370","sale_date":"2025-04-14"}'
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/add?num1=2&num2=3'
```

The prediction returns probability `0.183583`, class `0`, BBL, model/PLUTO versions, and per-home SHAP factors; addition returns `{"sum":5}`. [Exact response and error contract](A5.md#acceptance-examples--http-contract) · [Endpoint evidence](artifacts/a5/endpoint-verification.json). Interactive API documentation is available at `http://127.0.0.1:8000/docs` while running.

Data defaults to `data/serving` and the model to `artifacts/a4-boosting`, resolved from the repository root. Override with `QUEENS_A5_DATA_DIR` and `QUEENS_A5_ARTIFACT_DIR` before startup. Assets load once; restart after changing them. If prediction assets fail validation or are missing, `/predict` returns `503` and logs the startup cause, while `/add` remains available. Reimport if older generated files cannot be read by your normal Windows app process; the importer now stages files with inherited directory permissions.

## Build and run the Docker container

The [Dockerfile](Dockerfile) packages Python 3.13, pinned dependencies, app source, and the selected model/example/SHAP reference. [.dockerignore](.dockerignore) limits the build context to those files; generated data, raw inputs, training tables, Git history, notebooks, and experiments are excluded. Clean data is mounted read-only, so reimporting does not require rebuilding the image. Restart the container after replacing imported data.

**Status:** Docker Desktop's Linux engine built and ran this image successfully on December 18. The published localhost API passed the good, missing-address and invalid-date requests; fixture-backed ambiguity and all 28 tests also passed inside Docker. See the [container verification](A5.md#container-verification--december-18). Start Docker Desktop before running these commands.

From the repository root, after importing PLUTO:

```powershell
docker version
docker build --tag aidi-a5:local .
if ($LASTEXITCODE -ne 0) { throw 'Docker build failed.' }
$a5ServingPath = (Resolve-Path -LiteralPath 'data/serving').Path
docker run --detach --rm --name aidi-a5-check --publish 127.0.0.1:8000:8000 --mount "type=bind,source=$a5ServingPath,target=/data,readonly" aidi-a5:local
```

Wait for `docker logs aidi-a5-check` to show startup completion, then test the running container in PowerShell:

```powershell
$a5Sum = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/add?num1=2&num2=3'
if ($a5Sum.sum -ne 5) { throw 'Container /add check failed.' }
$a5Prediction = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/predict' -ContentType 'application/json' -Body '{"address":"19-48 81 STREET, Queens, NY 11370","sale_date":"2025-04-14"}'
if ($a5Prediction.probability_above_median -ne 0.183583 -or $a5Prediction.class -ne 0 -or $a5Prediction.bbl -ne '4009490034') { throw 'Container /predict parity check failed.' }
$a5Prediction | ConvertTo-Json -Depth 6
```

Use the [HTTP acceptance examples](A5.md#acceptance-examples--http-contract) to check missing and invalid requests, and repeat with the imported test fixture for the ambiguous-address response. Record the image ID (`docker image inspect aidi-a5:local --format '{{.Id}}'`), responses and results in A5. Stop this test container afterward with `docker stop aidi-a5-check`; `--rm` removes it automatically. Port 8000 must be free; change the host port and request URLs if another local server is using it. A working `/add` alone does not prove that the model/data loaded successfully—`/predict` must return `200`, not `503`.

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
