import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/raw/ai4i2020.csv"
EXPORTS = ROOT / "analytics/exports"

SEED = 42
TARGET = "Machine failure"

FEATURES = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

NUMERIC_FEATURES = FEATURES[1:]

EXCLUDED = [
    "UDI",
    "Product ID",
    "TWF",
    "HDF",
    "PWF",
    "OSF",
    "RNF",
]


def main():
    EXPORTS.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATASET)

    print("\n=== DATASET DIMENSIONS ===")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")

    print("\n=== COLUMN NAMES ===")
    print(df.columns.tolist())

    expected = set(FEATURES + EXCLUDED + [TARGET])

    if set(df.columns) != expected:
        raise ValueError(
            f"Unexpected schema. "
            f"Missing: {expected - set(df.columns)}; "
            f"Extra: {set(df.columns) - expected}"
        )

    print("\n=== DATA TYPES ===")
    print(df.dtypes.to_string())

    quality = pd.DataFrame({
        "column": df.columns,
        "dtype": df.dtypes.astype(str).values,
        "missing_count": df.isna().sum().values,
        "unique_count": df.nunique().values,
    })

    print("\n=== DATA QUALITY ===")
    print(quality.to_string(index=False))

    print("\n=== DUPLICATE CHECKS ===")

    duplicate_rows = int(df.duplicated().sum())
    duplicate_ids = int(df["UDI"].duplicated().sum())
    duplicate_features = int(df[FEATURES].duplicated().sum())

    print("Exact duplicate rows:", duplicate_rows)
    print("Duplicate identifiers:", duplicate_ids)
    print("Repeated feature rows:", duplicate_features)

    assert len(df) == 10000, "Unexpected row count"
    assert duplicate_ids == 0, "Duplicate identifiers"
    assert not df.isna().any().any(), "Missing data found"

    assert set(df[TARGET].unique()) == {0, 1}
    assert set(df["Type"].unique()) == {"L", "M", "H"}
    assert np.isfinite(df[NUMERIC_FEATURES].to_numpy()).all()

    X = df[FEATURES].copy()
    y = df[TARGET].copy()

    assert set(X.columns).isdisjoint(EXCLUDED)
    assert TARGET not in X.columns

    print("\n=== FEATURE SELECTION ===")
    print("Inputs:", X.columns.tolist())
    print("Excluded:", EXCLUDED)
    print("Target:", TARGET)

    train_idx, test_idx = train_test_split(
        df.index.to_numpy(),
        test_size=0.20,
        random_state=SEED,
        stratify=y,
    )

    assert not set(train_idx).intersection(test_idx)
    assert len(train_idx) + len(test_idx) == len(df)

    split = pd.DataFrame({
        "UDI": df["UDI"],
        "split": "test",
    })

    split.loc[train_idx, "split"] = "train"

    split.to_csv(
        ROOT / "data/split.csv",
        index=False,
    )

    train = df.loc[train_idx, FEATURES + [TARGET]].copy()

    print("\n=== STRATIFIED SPLIT ===")
    print("Development rows:", len(train_idx))
    print("Held-out rows:", len(test_idx))

    print("\n=== DEVELOPMENT CLASS DISTRIBUTION ===")

    class_distribution = (
        train[TARGET]
        .value_counts()
        .sort_index()
        .rename_axis("machine_failure")
        .reset_index(name="count")
    )

    class_distribution["percentage"] = (
        class_distribution["count"] / len(train) * 100
    )

    print(class_distribution.to_string(index=False))

    print("\n=== DEVELOPMENT NUMERICAL SUMMARY ===")

    summary = train[NUMERIC_FEATURES].describe().T
    print(summary.round(3).to_string())

    print("\n=== DEVELOPMENT CORRELATIONS ===")

    correlations = train[
        NUMERIC_FEATURES + [TARGET]
    ].corr()

    print(correlations.round(3).to_string())

    print("\n=== CLASS-CONDITIONAL FEATURE MEANS ===")

    conditional = (
        train.groupby(TARGET)[NUMERIC_FEATURES]
        .mean()
    )

    print(conditional.round(3).to_string())

    type_summary = (
        train.groupby("Type")[TARGET]
        .agg(
            observations="count",
            failures="sum",
            failure_rate="mean",
        )
        .reset_index()
    )

    print("\n=== FAILURE RATE BY PRODUCT TYPE ===")
    print(type_summary.round(4).to_string(index=False))

    quality.to_csv(
        EXPORTS / "data_quality.csv",
        index=False,
    )

    class_distribution.to_csv(
        EXPORTS / "training_class_distribution.csv",
        index=False,
    )

    summary.to_csv(
        EXPORTS / "training_feature_summary.csv",
        index_label="feature",
    )

    correlations.to_csv(
        EXPORTS / "training_correlations.csv",
        index_label="feature",
    )

    conditional.to_csv(
        EXPORTS / "training_class_feature_means.csv",
    )

    type_summary.to_csv(
        EXPORTS / "training_product_type_summary.csv",
        index=False,
    )

    train.to_csv(
        EXPORTS / "training_observations.csv",
        index=False,
    )

    metadata = {
        "dataset": "AI4I 2020 Predictive Maintenance Dataset",
        "source": "https://doi.org/10.24432/C5HS5C",
        "license": "CC BY 4.0",
        "sha256": hashlib.sha256(
            DATASET.read_bytes()
        ).hexdigest(),
        "rows": len(df),
        "columns": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": duplicate_rows,
        "duplicate_ids": duplicate_ids,
        "repeated_feature_rows": duplicate_features,
        "features": FEATURES,
        "excluded_columns": EXCLUDED,
        "target": TARGET,
        "random_seed": SEED,
        "training_rows": len(train_idx),
        "test_rows": len(test_idx),
        "split_method": "stratified random 80/20",
        "eda_scope": "development set",
    }

    (EXPORTS / "dataset_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )

    print("\n=== GENERATED EXPORTS ===")

    for path in sorted(EXPORTS.iterdir()):
        print(path.relative_to(ROOT))

    print("\nDataset inspection completed successfully.")


if __name__ == "__main__":
    main()
