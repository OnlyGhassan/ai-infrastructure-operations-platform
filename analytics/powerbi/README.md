# Power BI Analytics

## Report pages

1. Infrastructure Operations
2. Predictive Maintenance & Model Quality

## Reproduce the report

- Install Power BI Desktop on Windows.
- Copy the CSV snapshots from analytics/exports to a local folder.
- Open the PBIX report.
- Open Transform data and update the DataFolder parameter.
- Apply changes and refresh when required.
- Clear report slicers and selections for overall validation.
- Execute validate_measures.dax in DAX Query View.
- Compare against dax_validation.csv.

The original validation used the December 2026 exported snapshots.
Refreshed datasets may produce different operational results.

The LoadCsv Power Query function and DAX measures are embedded
in the PBIX report.

## Evidence

- dax_validation.csv
- validate_measures.dax
- screenshots/
- ../../docs/evidence/phase-g-powerbi-validation.json

## Limitations

The report uses exported historical data, not a continuous live
connection. Operational traffic is synthetic. Held-out observations
are used separately for model-quality evaluation.
