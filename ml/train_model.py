import hashlib
import json
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from inspect_dataset import (
    ROOT, DATASET, EXPORTS, FEATURES,
    NUMERIC_FEATURES, TARGET, SEED, EXCLUDED,
)

ARTIFACTS = ROOT / "artifacts"


def make_pipeline(estimator, scale=False):
    preprocessing = ColumnTransformer([
        (
            "categorical",
            OneHotEncoder(handle_unknown="error"),
            ["Type"],
        ),
        (
            "numerical",
            StandardScaler() if scale else "passthrough",
            NUMERIC_FEATURES,
        ),
    ])

    return Pipeline([
        ("preprocessing", preprocessing),
        ("model", estimator),
    ])


def calculate_metrics(y, scores, threshold):
    predictions = (scores >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y, predictions, labels=[0, 1]
    ).ravel()

    return {
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y, predictions)),
        "precision": float(
            precision_score(y, predictions, zero_division=0)
        ),
        "recall": float(
            recall_score(y, predictions, zero_division=0)
        ),
        "f1": float(
            f1_score(y, predictions, zero_division=0)
        ),
        "average_precision": float(
            average_precision_score(y, scores)
        ),
        "roc_auc": float(roc_auc_score(y, scores)),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
    }


def choose_threshold(y, scores):
    precision, recall, thresholds = precision_recall_curve(
        y, scores
    )

    precision = precision[:-1]
    recall = recall[:-1]

    denominator = precision + recall

    f1 = np.divide(
        2 * precision * recall,
        denominator,
        out=np.zeros_like(denominator),
        where=denominator > 0,
    )

    best = int(np.argmax(f1))

    return float(thresholds[best])


def main():
    started = time.perf_counter()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    metadata = json.loads(
        (EXPORTS / "dataset_metadata.json").read_text()
    )

    dataset_hash = hashlib.sha256(
        DATASET.read_bytes()
    ).hexdigest()

    assert dataset_hash == metadata["sha256"]

    df = pd.read_csv(DATASET)
    split = pd.read_csv(ROOT / "data/split.csv")

    df = df.merge(
        split,
        on="UDI",
        how="left",
        validate="one_to_one",
    )

    assert len(df) == 10000
    assert set(df["split"]) == {"train", "test"}

    train = df[df["split"] == "train"].copy()
    test = df[df["split"] == "test"].copy()

    assert len(train) == 8000
    assert len(test) == 2000
    assert not set(train["UDI"]) & set(test["UDI"])

    X_train = train[FEATURES]
    y_train = train[TARGET]

    assert set(X_train.columns).isdisjoint(EXCLUDED)
    assert TARGET not in X_train.columns

    models = {
        "dummy_baseline": make_pipeline(
            DummyClassifier(strategy="most_frequent")
        ),
        "logistic_regression": make_pipeline(
            LogisticRegression(
                class_weight="balanced",
                max_iter=1000,
                random_state=SEED,
            ),
            scale=True,
        ),
        "random_forest": make_pipeline(
            RandomForestClassifier(
                n_estimators=150,
                min_samples_leaf=2,
                class_weight="balanced_subsample",
                random_state=SEED,
                n_jobs=4,
            )
        ),
    }

    cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=SEED,
    )

    cv_results = []
    fold_results = []
    thresholds = {}

    print("\n=== DEVELOPMENT CROSS-VALIDATION ===")

    for name, pipeline in models.items():
        print(f"\nEvaluating {name}...", flush=True)

        oof_scores = np.zeros(len(X_train))
        fold_ap = []

        for fold, (fit_idx, val_idx) in enumerate(
            cv.split(X_train, y_train), start=1
        ):
            fitted = clone(pipeline)

            fitted.fit(
                X_train.iloc[fit_idx],
                y_train.iloc[fit_idx],
            )

            scores = fitted.predict_proba(
                X_train.iloc[val_idx]
            )[:, 1]

            oof_scores[val_idx] = scores

            ap = average_precision_score(
                y_train.iloc[val_idx], scores
            )

            fold_ap.append(ap)

            fold_results.append({
                "model": name,
                "fold": fold,
                "average_precision": float(ap),
            })

            print(
                f"  Fold {fold}: AP={ap:.4f}",
                flush=True,
            )

        threshold = (
            0.5 if name == "dummy_baseline"
            else choose_threshold(y_train, oof_scores)
        )

        thresholds[name] = threshold

        cv_results.append({
            "model": name,
            "mean_cv_average_precision": float(
                np.mean(fold_ap)
            ),
            "std_cv_average_precision": float(
                np.std(fold_ap)
            ),
            "oof_f1": float(
                f1_score(
                    y_train,
                    oof_scores >= threshold,
                    zero_division=0,
                )
            ),
            "threshold": threshold,
        })

    cv_table = pd.DataFrame(cv_results).sort_values(
        "mean_cv_average_precision",
        ascending=False,
    )

    print("\n=== CROSS-VALIDATION RESULTS ===")
    print(cv_table.round(4).to_string(index=False))

    candidates = cv_table[
        cv_table["model"] != "dummy_baseline"
    ]

    selected_name = candidates.iloc[0]["model"]

    selected_threshold = thresholds[selected_name]

    print("\n=== MODEL SELECTION LOCKED ===")
    print("Selected model:", selected_name)
    print("Selected threshold:", selected_threshold)

    cv_table.to_csv(
        EXPORTS / "model_cv_results.csv",
        index=False,
    )

    pd.DataFrame(fold_results).to_csv(
        EXPORTS / "model_cv_folds.csv",
        index=False,
    )

    # Model and threshold selection are now complete.
    # Held-out data is used only for final evaluation.

    X_test = test[FEATURES]
    y_test = test[TARGET]

    test_results = []
    selected_pipeline = None
    selected_scores = None

    print("\n=== HELD-OUT EVALUATION ===")

    for name, pipeline in models.items():
        fit_started = time.perf_counter()

        pipeline.fit(X_train, y_train)

        fit_seconds = time.perf_counter() - fit_started

        scores = pipeline.predict_proba(X_test)[:, 1]

        metrics = calculate_metrics(
            y_test,
            scores,
            thresholds[name],
        )

        metrics.update({
            "model": name,
            "selected": name == selected_name,
            "test_observations": len(X_test),
            "fit_seconds": fit_seconds,
        })

        test_results.append(metrics)

        if name == selected_name:
            selected_pipeline = pipeline
            selected_scores = scores

    result_table = pd.DataFrame(test_results)

    print(result_table.round(4).to_string(index=False))

    result_table.to_csv(
        EXPORTS / "model_test_results.csv",
        index=False,
    )

    selected_predictions = (
        selected_scores >= selected_threshold
    ).astype(int)

    predictions = test[["UDI"] + FEATURES].copy()

    predictions["actual_failure"] = y_test.to_numpy()
    predictions["failure_score"] = selected_scores
    predictions["predicted_failure"] = selected_predictions

    predictions.to_csv(
        EXPORTS / "heldout_predictions.csv",
        index=False,
    )

    model_path = ARTIFACTS / "model.joblib"

    joblib.dump(
        selected_pipeline,
        model_path,
        compress=3,
    )

    artifact_hash = hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest()

    selected_metrics = calculate_metrics(
        y_test,
        selected_scores,
        selected_threshold,
    )

    model_metadata = {
        "model_version": (
            f"ai4i-v1-{artifact_hash[:12]}"
        ),
        "model_type": selected_name,
        "classification_threshold": selected_threshold,
        "features": FEATURES,
        "target": TARGET,
        "random_seed": SEED,
        "training_rows": len(train),
        "test_rows": len(test),
        "cv_folds": 5,
        "selection_metric": "mean_cv_average_precision",
        "threshold_selection": "development_oof_f1",
        "scikit_learn_version": sklearn.__version__,
        "dataset_sha256": dataset_hash,
        "model_sha256": artifact_hash,
        "trained_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "test_metrics": selected_metrics,
        "score_calibrated": False,
        "scope": "Synthetic benchmark classification",
    }

    (ARTIFACTS / "model_metadata.json").write_text(
        json.dumps(model_metadata, indent=2) + "\n"
    )

    # Verify trusted, locally generated artifact.
    reloaded = joblib.load(model_path)

    reloaded_scores = reloaded.predict_proba(
        X_test
    )[:, 1]

    np.testing.assert_allclose(
        selected_scores,
        reloaded_scores,
        rtol=0,
        atol=1e-12,
    )

    reloaded_predictions = (
        reloaded_scores >= selected_threshold
    ).astype(int)

    np.testing.assert_array_equal(
        selected_predictions,
        reloaded_predictions,
    )

    print("\n=== SELECTED MODEL METRICS ===")
    print(json.dumps(selected_metrics, indent=2))

    print("\n=== CONFUSION MATRIX ===")
    print(confusion_matrix(
        y_test,
        selected_predictions,
        labels=[0, 1],
    ))

    print("\n=== ARTIFACT VERIFICATION ===")
    print("Reloaded scores and predictions match: PASS")
    print("Model version:", model_metadata["model_version"])
    print("Artifact SHA256:", artifact_hash)
    print("Artifact bytes:", model_path.stat().st_size)
    print(
        "Total execution seconds:",
        round(time.perf_counter() - started, 3),
    )

    print("\nTRAINING COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
