"""Train and evaluate the P5 rule-imitation model using held-out families."""

import hashlib
import json
import logging
import os
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from app.config import get_settings
from app.research.dataset import VERSION, dataset
from app.research.science import (
    CONDITIONS,
    FEATURE_NAMES,
    RANK,
    TOLERANCE,
    features,
    inheritance,
    screening,
)

SEED = 20261117


def active_version():
    if get_settings().research_release == "P10":
        from app.research.p10_dataset import VERSION as p10_version

        return p10_version
    return VERSION


def feature_names():
    return (
        FEATURE_NAMES[:8] + ["offspring_coi"]
        if get_settings().research_release == "P10"
        else FEATURE_NAMES
    )


def model_row(f, doses):
    row = features(f, doses)
    return row[:8] + [f] if row and get_settings().research_release == "P10" else row


def folder():
    return Path(get_settings().storage_dir) / "research-models" / active_version()


def training_arrays(data):
    xs, ys, groups = [], [], []
    for r in data.benchmark.values():
        s, d = r["Sire_ID"], r["Dam_ID"]
        if any(data.sim[p]["Family_ID"] != r["Family_ID"] for p in (s, d)):
            raise ValueError(f"Family mismatch at {r['Scenario_ID']}")
        calc = data.prospective(s, d)
        f = calc["coi"]
        if f is None or abs(f - r["Offspring_COI"]) > TOLERANCE:
            raise ValueError(f"COI reference mismatch at {r['Scenario_ID']}")
        doses = {c: [data.sim[p][c + "_Dose"] for p in (s, d)] for c in CONDITIONS}
        for code, pair in doses.items():
            if (
                pair != [r["Sire_" + code], r["Dam_" + code]]
                or inheritance(*pair)["affected"] != r["P_" + code]
            ):
                raise ValueError(f"Genotype reference mismatch at {r['Scenario_ID']}")
        if screening(f, doses) != r["Combined_Demo_Risk"]:
            raise ValueError(f"Screening policy mismatch at {r['Scenario_ID']}")
        xs.append(model_row(f, doses))
        ys.append(r["Combined_Demo_Risk"])
        groups.append(r["Family_ID"])
    return np.array(xs), np.array(ys), np.array(groups)


def metrics(y, p):
    report = classification_report(y, p, labels=RANK, output_dict=True, zero_division=0)
    return {
        "accuracy": accuracy_score(y, p),
        "balanced_accuracy": balanced_accuracy_score(y, p),
        "macro_f1": report["macro avg"]["f1-score"],
        "high_recall": report["HIGH"]["recall"],
        "classes": {k: report[k] for k in RANK},
        "confusion_matrix": confusion_matrix(y, p, labels=RANK).tolist(),
    }


def tuned_forest(x, y, g):
    pipeline = Pipeline(
        [
            (
                "forest",
                RandomForestClassifier(n_estimators=120, random_state=SEED, n_jobs=2),
            )
        ]
    )
    fit = GridSearchCV(
        pipeline,
        {"forest__max_depth": [6, None]},
        cv=GroupKFold(3),
        scoring="f1_macro",
        refit=True,
        error_score="raise",
    )
    return fit.fit(x, y, groups=g)


def train(data):
    x, y, g = training_arrays(data)
    oof = {k: np.empty_like(y) for k in ("Random Forest", "Decision Tree")}
    baseline = np.array(
        [
            screening(
                row[-1],
                {
                    code: tuple(int(v) for v in row[i * 2 : i * 2 + 2])
                    for i, code in enumerate(CONDITIONS)
                },
            )
            for row in x
        ]
    )
    rows = list(data.benchmark.values())
    if len({(r["Sire_ID"], r["Dam_ID"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate benchmark mating pair")
    folds = []
    for n, (tr, va) in enumerate(GroupKFold(5).split(x, y, g), 1):
        train_groups, valid_groups = set(g[tr]), set(g[va])
        if train_groups & valid_groups:
            raise ValueError("Family leakage")

        def parents(indices):
            return {rows[i][k] for i in indices for k in ("Sire_ID", "Dam_ID")}

        if parents(tr) & parents(va):
            raise ValueError("Parent leakage")
        rf = tuned_forest(x[tr], y[tr], g[tr])
        dt = DecisionTreeClassifier(random_state=SEED).fit(x[tr], y[tr])
        fold = {
            "fold": n,
            "train": len(tr),
            "validation": len(va),
            "train_groups": sorted(train_groups),
            "validation_groups": sorted(valid_groups),
            "family_overlap": 0,
            "parent_overlap": 0,
            "selected": rf.best_params_,
        }
        for name, model in (("Decision Tree", dt), ("Random Forest", rf)):
            predicted = model.predict(x[va])
            oof[name][va] = predicted
            fold[name] = metrics(y[va], predicted)
        folds.append(fold)
    final = tuned_forest(x, y, g)
    directory = folder()
    directory.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=directory, delete=False) as stream:
        joblib.dump(final.best_estimator_, stream, compress=3)
        filename = Path(stream.name)
    digest = hashlib.sha256(filename.read_bytes()).hexdigest()
    os.replace(filename, directory / (digest + ".joblib"))
    report = {
        "dataset_sha256": active_version(),
        "model_sha256": digest,
        "features": feature_names(),
        "seed": SEED,
        "trained_utc": datetime.now(UTC).isoformat(),
        "sklearn": sklearn.__version__,
        "samples": len(y),
        "families": len(set(g)),
        "labels": list(RANK),
        "class_counts": dict(Counter(y)),
        "selected": final.best_params_,
        "parameters": final.best_estimator_["forest"].get_params(),
        "validation": "Outer GroupKFold(5); inner GroupKFold(3) selects RF depth by macro F1.",
        "folds": folds,
        "metrics": {k: metrics(y, v) for k, v in oof.items()},
        "feature_importance": dict(
            zip(feature_names(), final.best_estimator_["forest"].feature_importances_)
        ),
        "rule_baseline": metrics(y, baseline),
        "scope": "Synthetic rule reproduction only",
    }
    with NamedTemporaryFile(
        mode="w", dir=directory, delete=False, encoding="utf-8"
    ) as stream:
        json.dump(report, stream, indent=2)
        manifest = stream.name
    os.replace(manifest, directory / "evaluation.json")
    return report


def evaluation():
    manifest = folder() / "evaluation.json"
    if not manifest.is_file():
        return None
    report = json.loads(manifest.read_text(encoding="utf-8"))
    if (
        report["dataset_sha256"] != active_version()
        or report["features"] != feature_names()
        or report["sklearn"] != sklearn.__version__
    ):
        raise ValueError(
            "Trained model version differs from this release. Retrain the model."
        )
    return report


def _predict(f, doses):
    row = model_row(f, doses)
    if row is None:
        return {
            "status": "ABSTAIN",
            "reason": "A calculated COI and eight known simulated dosages are required.",
        }
    report = evaluation()
    if report is None:
        return {
            "status": "ABSTAIN",
            "reason": "Train the release model before requesting a demonstration.",
        }
    if not re.fullmatch(r"[a-f0-9]{64}", report["model_sha256"]):
        raise ValueError("Invalid artifact digest")
    path = folder() / (report["model_sha256"] + ".joblib")
    if hashlib.sha256(path.read_bytes()).hexdigest() != report["model_sha256"]:
        raise ValueError("Model artifact integrity check failed")
    fitted = joblib.load(path)
    prediction = str(fitted.predict([row])[0])
    forest = fitted["forest"]
    target = list(forest.classes_).index(prediction)
    contributions = np.zeros(len(row))
    bias = 0.0
    for tree in forest.estimators_:
        t = tree.tree_

        def probability(node):
            values = t.value[node, 0]
            return values[target] / values.sum()

        node = 0
        bias += probability(node)
        while t.children_left[node] != t.children_right[node]:
            feature = t.feature[node]
            child = (
                t.children_left[node]
                if np.float32(row[feature]) <= t.threshold[node]
                else t.children_right[node]
            )
            contributions[feature] += probability(child) - probability(node)
            node = child
    bias /= len(forest.estimators_)
    contributions /= len(forest.estimators_)
    probability_value = forest.predict_proba([row])[0, target]
    if not np.isclose(bias + sum(contributions), probability_value):
        raise ValueError("Tree explanation does not reconstruct prediction")
    return {
        "explanation": {
            "method": "Mean tree path probability changes",
            "class": prediction,
            "baseline": bias,
            "probability": probability_value,
            "contributions": dict(
                sorted(
                    zip(feature_names(), contributions), key=lambda item: -abs(item[1])
                )
            ),
            "scope": "Model behavior on synthetic training samples",
        },
        "status": "SYNTHETIC",
        "label": prediction,
        "inputs": dict(zip(feature_names(), row)),
        "agreement": prediction == screening(f, doses),
        "version": report["model_sha256"],
    }


def infer(f, doses):
    try:
        return _predict(f, doses)
    except (OSError, ValueError, KeyError, EOFError) as exc:
        logging.getLogger(__name__).error(
            "Research model unavailable: %s", type(exc).__name__
        )
        return {
            "status": "UNAVAILABLE",
            "reason": "The release model could not be verified or read. Restore the matching artifact or retrain.",
        }


if __name__ == "__main__":
    result = train(dataset())
    print(json.dumps(result["metrics"], indent=2))
