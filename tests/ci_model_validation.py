import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[1]

metadata = json.loads(
    (ROOT / "artifacts/model_metadata.json").read_text()
)

model_path = ROOT / "artifacts/model.joblib"

assert model_path.is_file()

assert hashlib.sha256(
    model_path.read_bytes()
).hexdigest() == metadata["model_sha256"]

assert metadata["dataset_sha256"] == (
    "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"
)

assert metadata["scikit_learn_version"] == sklearn.__version__
assert metadata["model_type"] == "random_forest"
assert metadata["training_rows"] == 8000
assert metadata["test_rows"] == 2000

assert 0 < metadata["classification_threshold"] < 1

metrics = metadata["test_metrics"]

assert metrics["accuracy"] >= 0.97
assert metrics["precision"] >= 0.65
assert metrics["recall"] >= 0.65
assert metrics["f1"] >= 0.67
assert metrics["average_precision"] >= 0.70

model = joblib.load(model_path)

sample = pd.DataFrame([{
    "Type": "M",
    "Air temperature [K]": 300.0,
    "Process temperature [K]": 310.0,
    "Rotational speed [rpm]": 1500,
    "Torque [Nm]": 40.0,
    "Tool wear [min]": 100,
}])

score = float(model.predict_proba(sample)[0, 1])

assert 0 <= score <= 1
assert score < metadata["classification_threshold"]

print("Model integrity: PASS")
print("Dataset identity: PASS")
print("Model compatibility: PASS")
print("Regression thresholds: PASS")
print("Sample inference: PASS")

print(json.dumps({
    "model_version": metadata["model_version"],
    "sample_score": score,
    "test_metrics": metrics,
}, indent=2))
