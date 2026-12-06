# Data Quality Profiler 🔍

A small Python tool that checks any **CSV or Excel file** and writes a one-page **HTML data quality report**.
Run it before loading data into Power BI, a warehouse or a model, so problems are found early.

## What it checks

| Check | What you get |
|-------|--------------|
| Overview | Rows, columns, overall completeness %, duplicate rows |
| Per column | Data type, null %, distinct values, sample values |
| Numeric columns | Min, max, mean, median and outliers (IQR rule) |
| Warnings | High nulls (> 20%), constant columns, possible ID/key columns, numbers stored as text, negative values, outliers |

## Quick start

```bash
pip install -r requirements.txt

python profiler.py sample_data/orders_sample.csv
# 13 rows · 9 columns · 95.7% complete · 6 warning(s)
# Report written to sample_data/orders_sample_report.html
```

Excel files work too:

```bash
python profiler.py sales.xlsx --sheet Sales --out sales_report.html
```

## Use it from Python

```python
import pandas as pd
from profiler import profile_dataframe, render_html

df = pd.read_csv("orders.csv")
summary = profile_dataframe(df)

for col in summary["column_profiles"]:
    if col.warnings:
        print(col.name, "→", ", ".join(col.warnings))

open("report.html", "w", encoding="utf-8").write(render_html(summary, "orders.csv"))
```

## Sample data

`sample_data/orders_sample.csv` is a small made-up orders file with problems put in on purpose:
a duplicate order, missing customer and region values, a negative quantity, an unusually large order
and blank discounts. The profiler flags each of them.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Project structure

```
profiler.py               # the profiler (CLI + functions)
requirements.txt
sample_data/
  orders_sample.csv       # made-up data with known issues
tests/
  test_profiler.py        # unit tests (standard-library unittest)
```

## Ideas to extend

- Export the summary as JSON for use in pipelines
- Add custom rules from a YAML file (allowed values, date ranges, regex patterns)
- Compare two files (yesterday vs today) to catch schema drift

---

Built by [Jayaprakash Trivedi](https://github.com/jayrtrivedi07) · Power BI & Python
