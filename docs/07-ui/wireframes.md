# Wireframes

## Dashboard

```text
+ Sidebar + Project Health ------------------+
| Projects | Quality Trend | Recent Failures |
| Docs     | Run Volume    | Alerts          |
| Eval     | Cost/Latency  | Top Validators  |
+----------+----------------------------------+
```

## Document Viewer

```text
+ Pages + Canvas ----------------+ Inspector +
| 1     | page image + overlays   | Field     |
| 2     | selected evidence box   | Text      |
| 3     | validation highlights   | Comments  |
+-------+-------------------------+-----------+
```

## OCR Compare

```text
+ Run A Controls + Run B Controls +
| Page A + overlays | Page B + overlays |
| Field Diff Table  | Metric Diff       |
+-------------------+-------------------+
```

## Evaluation

```text
+ Evaluation Header -------------------------+
| Dataset Version | Ground Truth | Experiment |
| Version Matrix  | Metric Cards | Regressions |
| Document Table with linked failures + replay |
+--------------------------------------------+
```

## Metrics

```text
+ Filters -----------------------------------+
| Quality Trend | Error Categories | Cost     |
| Latency       | Validator Fails  | Drift    |
+--------------------------------------------+
```

## AI Assistant

```text
+ Investigation Context + Assistant --------+
| Failed run summary | cited explanation     |
| Evidence list      | next investigations   |
+--------------------+-----------------------+
```

## Reports

```text
+ Report List + Report Preview --------------+
| Filters     | sections, metrics, evidence  |
| Status      | export controls              |
+-------------+------------------------------+
```
