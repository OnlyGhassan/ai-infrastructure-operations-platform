# Dataset

AI4I 2020 Predictive Maintenance Dataset (2020).

Source: UCI Machine Learning Repository.
DOI: https://doi.org/10.24432/C5HS5C

License: Creative Commons Attribution 4.0 International
https://creativecommons.org/licenses/by/4.0/

Related publication:
Stephan Matzka, Explainable Artificial Intelligence
for Predictive Maintenance Applications (2020).

The original data is downloaded into data/raw/
and is not committed to this repository.

Derived analytical exports retain the dataset attribution.

The dataset contains synthetic industrial observations.
It does not represent real data-center equipment telemetry.

Preprocessing excludes identifiers and failure outcome
columns from model inputs.

The development/test allocation is recorded in
data/split.csv, using stratified sampling and seed 42.

Random splitting measures performance within this
synthetic benchmark. Temporal dependencies may limit
generalization to genuinely independent observations.
