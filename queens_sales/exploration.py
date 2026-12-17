"""Nested, chronological A4 development experiments; never finalize a model."""

import argparse
import json
import platform
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, brier_score_loss,
                             confusion_matrix, f1_score, log_loss, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV
from threadpoolctl import threadpool_limits

from .experiments import (development_rows, estimator, feature_names, load_table,
                          training_table_sha256)
from .features import FEATURE_NAMES


def chronological_folds(table, months, window=None):
    dates = table.sale_date
    if dates.empty or not ((dates >= "2025-01-01") & (dates < "2025-07-01")).all():
        raise ValueError("Only January–June 2025 development rows are allowed.")
    folds = []
    for month in months:
        start = pd.Timestamp(2025, max(1, month - window) if window else 1, 1)
        boundary = pd.Timestamp(2025, month, 1)
        end = boundary + pd.offsets.MonthBegin(1)
        train = np.flatnonzero((dates >= start) & (dates < boundary))
        test = np.flatnonzero((dates >= boundary) & (dates < end))
        if any(table.iloc[index].label.nunique() != 2 for index in (train, test)):
            raise ValueError(f"Month {month} requires both labels in train and validation.")
        folds.append((train, test))
    return folds


def metrics(labels, probability, threshold=0.5):
    predicted = np.asarray(probability) >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    return {
        "brier": float(brier_score_loss(labels, probability)),
        "log_loss": float(log_loss(labels, probability, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(labels, probability)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def threshold_curve(labels, probability, thresholds):
    return [{"threshold": float(t), **metrics(labels, probability, t)} for t in thresholds]


def choose_threshold(labels, probability, thresholds):
    # Highest balanced accuracy; prefer the default when scores tie.
    return max(threshold_curve(labels, probability, thresholds),
               key=lambda row: (row["balanced_accuracy"], -abs(row["threshold"] - 0.5)))["threshold"]


def fold_identity(table, indices):
    rows = table.iloc[indices]
    return {"rows": len(rows), "first_date": str(rows.sale_date.min().date()),
            "last_date": str(rows.sale_date.max().date())}


def evaluate(config, table, thresholds, window=None):
    features = feature_names(config)
    output = {"config": config, "features": features, "folds": [], "predictions": []}
    grid = [{f"model__{key}": [value] for key, value in params.items()}
            for params in config["parameters"]]
    if config["model"] == "prior":
        grid = [{}]
    for month, (train, test) in zip((4, 5, 6), chronological_folds(table, (4, 5, 6), window)):
        training = table.iloc[train].reset_index(drop=True)
        first_inner_month = max(2, int(training.sale_date.dt.month.min()) + 1)
        inner = chronological_folds(training, range(first_inner_month, month), window)
        search = GridSearchCV(estimator(config), grid, scoring="neg_brier_score", cv=inner,
                              refit=True, error_score="raise", n_jobs=1)
        search.fit(training[features], training.label)
        inner_labels, inner_probabilities = [], []
        for inner_train, inner_test in inner:
            fitted = clone(search.best_estimator_).fit(training.iloc[inner_train][features],
                                                     training.iloc[inner_train].label)
            inner_labels.extend(training.iloc[inner_test].label.tolist())
            inner_probabilities.extend(fitted.predict_proba(training.iloc[inner_test][features])[:, 1].tolist())
        threshold = choose_threshold(inner_labels, inner_probabilities, thresholds)
        probability = search.best_estimator_.predict_proba(table.iloc[test][features])[:, 1]
        labels = table.iloc[test].label
        output["folds"].append({
            "month": month, "train": fold_identity(table, train), "test": fold_identity(table, test),
            "inner_folds": [{"train": fold_identity(training, a), "test": fold_identity(training, b)}
                            for a, b in inner],
            "best_parameters": search.best_params_, "inner_selected_threshold": threshold,
            "inner_search": [{"parameters": parameters, "mean_brier": float(-score),
                              "fold_brier": [float(-search.cv_results_[f"split{i}_test_score"][j])
                                             for i in range(len(inner))]}
                             for j, (parameters, score) in enumerate(zip(
                                 search.cv_results_["params"], search.cv_results_["mean_test_score"]))],
            "at_050": metrics(labels, probability),
            "at_inner_threshold": metrics(labels, probability, threshold),
        })
        for row, p in zip(table.iloc[test].itertuples(), probability):
            output["predictions"].append({"bbl": str(row.bbl), "sale_date": str(row.sale_date.date()),
                                          "label": int(row.label), "probability": float(p),
                                          "inner_selected_threshold": threshold})
    predictions = output["predictions"]
    y = [row["label"] for row in predictions]
    p = [row["probability"] for row in predictions]
    output["pooled_at_050"] = metrics(y, p)
    output["mean_brier"] = float(np.mean([fold["at_050"]["brier"] for fold in output["folds"]]))
    output["std_brier"] = float(np.std([fold["at_050"]["brier"] for fold in output["folds"]]))
    output["threshold_curve_descriptive_only"] = threshold_curve(y, p, thresholds)
    return output


def shortlist(results, tolerance):
    if tolerance < 0:
        raise ValueError("Brier tolerance must be nonnegative.")
    # The prior uses no property inputs and is reported but is not a feature-subset contender.
    contenders = [r for r in results if r["config"]["model"] != "prior"]
    best = min(contenders, key=lambda r: r["mean_brier"])
    eligible = [r for r in contenders if r["mean_brier"] <= best["mean_brier"] + tolerance + 1e-12]
    eligible.sort(key=lambda r: (len(r["features"]), r["mean_brier"], r["config"]["id"]))
    return {"raw_best": best["config"]["id"], "simplicity_recommendation": eligible[0]["config"]["id"],
            "eligible": [r["config"]["id"] for r in eligible], "tolerance": tolerance,
            "status": "development recommendation; student model selection pending"}


def default_plan():
    all_features = list(FEATURE_NAMES)
    subsets = {"all6": all_features}
    subsets.update({f"without-{name}": [f for f in all_features if f != name] for name in all_features})
    subsets.update({
        "size-type-zip": ["lotarea", "bldgarea", "zipcode", "bldgclass"],
        "floor-type-zip": ["bldgarea", "zipcode", "bldgclass"],
        "size-type": ["lotarea", "bldgarea", "bldgclass"],
        "floor-type": ["bldgarea", "bldgclass"],
        "type-zip": ["zipcode", "bldgclass"],
        "type-only": ["bldgclass"],
    })
    grids = {
        "logistic": [{"C": c} for c in (0.01, 0.1, 1, 10)],
        "tree": [{"max_depth": d, "min_samples_leaf": leaf}
                 for d in (3, 6) for leaf in (10, 40)],
        "forest": [{"n_estimators": 80, "max_depth": depth, "min_samples_leaf": leaf,
                    "max_features": fraction}
                   for depth, leaf, fraction in ((6, 5, 0.7), (12, 5, 1.0), (None, 10, 0.7), (12, 20, 1.0))],
        "extra_trees": [{"n_estimators": 80, "max_depth": depth, "min_samples_leaf": leaf,
                         "max_features": fraction}
                        for depth, leaf, fraction in ((6, 5, 0.7), (12, 5, 1.0), (None, 10, 0.7), (12, 20, 1.0))],
        "boosting": [{"n_estimators": n, "learning_rate": rate, "max_depth": depth,
                      "min_samples_leaf": 10}
                     for n, rate, depth in ((80, 0.05, 2), (120, 0.05, 2), (80, 0.1, 2), (80, 0.05, 3))],
    }
    candidates = [{"id": "prior", "model": "prior", "features": all_features, "parameters": [{}]}]
    for subset_name, features in subsets.items():
        for family, parameters in grids.items():
            candidates.append({"id": f"{family}--{subset_name}", "model": family,
                               "features": features, "parameters": parameters})
    for name in ("all6", "size-type-zip", "size-type"):
        candidates.append({"id": f"logistic-log--{name}", "model": "logistic",
                           "features": subsets[name], "log_lotarea": True,
                           "parameters": grids["logistic"]})
    # Reference the exact old forest setting under the new nested protocol.
    candidates.append({"id": "forest--original-fixed", "model": "forest", "features": all_features,
                       "parameters": [{"n_estimators": 160, "max_depth": 12, "min_samples_leaf": 5}]})
    return {"brier_tolerance": 0.005, "thresholds": [round(float(t), 3) for t in np.arange(0.25, 0.751, 0.025)],
            "outer_months": [4, 5, 6], "inner_validation": "expanding February through month before outer test",
            "seed": 42, "candidates": candidates}


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_summary(directory, results, selection):
    rows = []
    for result in results:
        row = {"candidate": result["config"]["id"], "source_features": len(result["features"]),
               "mean_brier": result["mean_brier"], "std_brier": result["std_brier"],
               **{f"pooled_{k}": v for k, v in result["pooled_at_050"].items()},
               "within_tolerance": result["config"]["id"] in selection["eligible"]}
        row.update({f"brier_{f['month']:02d}": f["at_050"]["brier"] for f in result["folds"]})
        rows.append(row)
    pd.DataFrame(rows).sort_values("mean_brier").to_csv(directory / "leaderboard.csv", index=False)
    lines = ["# A4 expanded development experiments", "", "Nested chronological CV; April–June outer predictions.",
             "Scores are development estimates, including selection across many candidates; not fresh holdout evidence.",
             "", f"Raw best: `{selection['raw_best']}`. Simplicity recommendation: `{selection['simplicity_recommendation']}`.",
             f"Tolerance: {selection['tolerance']:.3f} absolute mean Brier. Final model selection pending.", "",
             "| Candidate | Inputs | Mean Brier | Apr | May | Jun | AUC | F1 at 0.50 | Similar |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for row in sorted(rows, key=lambda r: r["mean_brier"]):
        lines.append(f"| {row['candidate']} | {row['source_features']} | {row['mean_brier']:.6f} | "
                     f"{row['brier_04']:.6f} | {row['brier_05']:.6f} | {row['brier_06']:.6f} | "
                     f"{row['pooled_roc_auc']:.4f} | {row['pooled_f1']:.4f} | {'yes' if row['within_tolerance'] else ''} |")
    lines.extend(["", "Threshold curves use pooled outer predictions and are descriptive, not threshold-selection proof.",
                  "Each outer fold's diagnostic threshold was selected using inner predictions only.",
                  "Hyperparameters and thresholds reuse inner folds, so inner scores are selection evidence, not unbiased estimates.",
                  "Source-feature counts are distinct raw inputs, not one-hot column counts; the prior consumes no property inputs.",
                  "Rolling-window checks are sensitivity analysis of the shortlisted candidates, not an independent test set."])
    (directory / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plots(directory, results, selection):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)
    families = sorted({r["config"]["model"] for r in results if r["config"]["model"] != "prior"})
    for family in families:
        group = [r for r in results if r["config"]["model"] == family]
        axes[0].scatter([len(r["features"]) for r in group], [r["mean_brier"] for r in group], label=family, alpha=0.7)
    best = min(r["mean_brier"] for r in results if r["config"]["model"] != "prior")
    axes[0].axhspan(best, best + selection["tolerance"], color="green", alpha=0.12, label="similar Brier band")
    axes[0].set(xlabel="Source inputs", ylabel="Mean outer-fold Brier (lower is better)", title="Performance versus fewer inputs")
    axes[0].legend(fontsize=8)
    selected = next(r for r in results if r["config"]["id"] == selection["simplicity_recommendation"])
    curve = selected["threshold_curve_descriptive_only"]
    for metric in ("accuracy", "balanced_accuracy", "precision", "recall", "f1"):
        axes[1].plot([r["threshold"] for r in curve], [r[metric] for r in curve], label=metric)
    axes[1].axvline(0.5, color="gray", linestyle="--")
    axes[1].set(xlabel="Classification threshold", ylabel="Pooled outer metric", title=f"{selected['config']['id']}\nDescriptive threshold trade-offs")
    axes[1].legend(fontsize=8)
    fig.savefig(directory / "comparison.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("experiments/expanded"))
    parser.add_argument("--data", type=Path, default=Path("data/processed/training.csv"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--only", help="Rerun one candidate ID into a separate output directory")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else default_plan()
    if plan["outer_months"] != [4, 5, 6] or plan["seed"] != 42:
        raise ValueError("This runner requires the documented April–June folds and seed 42.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    development = development_rows(load_table(args.data))
    source_digest = sha256(Path(__file__).read_bytes() + Path(__file__).with_name("experiments.py").read_bytes()).hexdigest()
    identity = {"training_table_sha256": training_table_sha256(args.data), "development_rows": len(development),
                "python": platform.python_version(), "sklearn": sklearn.__version__, "numpy": np.__version__,
                "pandas": pd.__version__, "source_sha256": source_digest,
                "development_sha256": sha256(development.to_csv(index=False, lineterminator="\n").encode()).hexdigest()}
    save_json(args.output_dir / "plan.json", plan)
    save_json(args.output_dir / "environment.json", identity)
    candidates = [c for c in plan["candidates"] if not args.only or c["id"] == args.only]
    if not candidates:
        raise ValueError("No matching candidate.")
    results = []
    with threadpool_limits(limits=1):
        for number, config in enumerate(candidates, 1):
            target = args.output_dir / f"{config['id']}.json"
            if args.resume and target.exists():
                result = json.loads(target.read_text(encoding="utf-8"))
                if result.get("identity") != identity or result["config"] != config or result.get("thresholds") != plan["thresholds"]:
                    raise ValueError(f"Cached result differs from current inputs: {target}")
            else:
                result = evaluate(config, development, plan["thresholds"])
                result.update({"identity": identity, "thresholds": plan["thresholds"]})
                save_json(target, result)
            results.append(result)
            print(f"{number}/{len(candidates)} {config['id']}: {result['mean_brier']:.6f}", flush=True)
        selection = shortlist(results, plan["brier_tolerance"]) if any(c["model"] != "prior" for c in candidates) else None
        if selection:
            save_json(args.output_dir / "selection.json", selection)
            write_summary(args.output_dir, results, selection)
            plots(args.output_dir, results, selection)
        if selection and not args.only:
            sensitivity = {}
            for candidate_id in dict.fromkeys([selection["raw_best"], selection["simplicity_recommendation"]]):
                config = next(c for c in candidates if c["id"] == candidate_id)
                sensitivity[candidate_id] = evaluate(config, development, plan["thresholds"], window=3)
            save_json(args.output_dir / "rolling-sensitivity.json", {"identity": identity, "window_months": 3, "results": sensitivity})
            print(json.dumps(selection), flush=True)


if __name__ == "__main__":
    main()
