"""
Data Quality Profiler
---------------------
Profile any CSV or Excel file and get a single-page HTML report with:
  - row / column counts and duplicate rows
  - per-column type, null %, distinct count, sample values
  - numeric stats (min, max, mean, median) and IQR outliers
  - simple rule-based warnings (high nulls, constant columns, possible IDs,
    numbers stored as text, outliers)

Usage:
    python profiler.py data.csv
    python profiler.py data.xlsx --sheet Sales --out report.html
"""

from __future__ import annotations

import argparse
import html
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

NULL_WARN_PCT = 20.0  # warn when a column has more than this % of nulls


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    nulls: int
    null_pct: float
    distinct: int
    samples: list[str]
    stats: dict[str, float] = field(default_factory=dict)
    outliers: int = 0
    warnings: list[str] = field(default_factory=list)


def load_file(path: Path, sheet: str | None = None) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in (".xlsx", ".xls"):
        return pd.read_excel(path, sheet_name=sheet or 0)
    raise ValueError(f"Unsupported file type: {suffix} (use .csv or .xlsx)")


def looks_numeric(series: pd.Series) -> bool:
    """True when a text column is mostly numbers stored as text."""
    values = series.dropna().astype(str).str.replace(",", "", regex=False).str.strip()
    if values.empty:
        return False
    converted = pd.to_numeric(values, errors="coerce")
    return converted.notna().mean() >= 0.9


def profile_column(series: pd.Series, row_count: int) -> ColumnProfile:
    nulls = int(series.isna().sum())
    null_pct = round(100 * nulls / row_count, 1) if row_count else 0.0
    distinct = int(series.nunique(dropna=True))
    samples = [str(v) for v in series.dropna().unique()[:3]]

    col = ColumnProfile(
        name=str(series.name),
        dtype=str(series.dtype),
        nulls=nulls,
        null_pct=null_pct,
        distinct=distinct,
        samples=samples,
    )

    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        clean = series.dropna()
        if not clean.empty:
            q1, q3 = clean.quantile(0.25), clean.quantile(0.75)
            iqr = q3 - q1
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            col.stats = {
                "min": float(clean.min()),
                "max": float(clean.max()),
                "mean": round(float(clean.mean()), 2),
                "median": float(clean.median()),
            }
            col.outliers = int(((clean < low) | (clean > high)).sum())
            if (clean < 0).any():
                col.warnings.append("Contains negative values")
    elif (pd.api.types.is_string_dtype(series) or series.dtype == object) and looks_numeric(series):
        col.warnings.append("Numbers stored as text")

    if null_pct > NULL_WARN_PCT:
        col.warnings.append(f"High nulls ({null_pct}%)")
    if distinct == 1:
        col.warnings.append("Constant column (one value)")
    if row_count > 1 and distinct == row_count - nulls and nulls == 0:
        col.warnings.append("Unique per row (possible ID / key)")
    if col.outliers:
        col.warnings.append(f"{col.outliers} outlier(s) by IQR rule")
    return col


def profile_dataframe(df: pd.DataFrame) -> dict:
    row_count = len(df)
    columns = [profile_column(df[c], row_count) for c in df.columns]
    duplicates = int(df.duplicated().sum())
    total_cells = row_count * len(df.columns)
    filled = total_cells - int(df.isna().sum().sum())
    completeness = round(100 * filled / total_cells, 1) if total_cells else 100.0
    return {
        "rows": row_count,
        "columns": len(df.columns),
        "duplicates": duplicates,
        "completeness": completeness,
        "column_profiles": columns,
        "warning_count": sum(len(c.warnings) for c in columns) + (1 if duplicates else 0),
    }


def _fmt(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def render_html(summary: dict, source_name: str) -> str:
    esc = html.escape
    rows_html = []
    for c in summary["column_profiles"]:
        stats = " · ".join(f"{k}: {_fmt(v)}" for k, v in c.stats.items()) or "—"
        warns = "".join(f'<span class="warn">{esc(w)}</span>' for w in c.warnings) or '<span class="ok">OK</span>'
        bar = f'<div class="bar"><div style="width:{c.null_pct}%"></div></div>'
        rows_html.append(
            f"<tr><td><b>{esc(c.name)}</b></td><td>{esc(c.dtype)}</td>"
            f"<td>{c.null_pct}%{bar}</td><td>{c.distinct:,}</td>"
            f"<td>{esc(', '.join(c.samples))}</td><td>{esc(stats)}</td><td>{warns}</td></tr>"
        )

    dup_note = (
        f'<span class="warn">{summary["duplicates"]:,} duplicate row(s)</span>'
        if summary["duplicates"] else '<span class="ok">No duplicate rows</span>'
    )
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Data Quality Report – {esc(source_name)}</title>
<style>
 body {{ font-family: Segoe UI, Arial, sans-serif; margin: 32px; color: #1f2937; }}
 h1 {{ font-size: 22px; margin-bottom: 4px; }}
 .muted {{ color: #6b7280; font-size: 13px; }}
 .cards {{ display: flex; gap: 12px; margin: 20px 0; flex-wrap: wrap; }}
 .card {{ border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px 16px; min-width: 130px; }}
 .card b {{ display: block; font-size: 22px; }}
 table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
 th, td {{ border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; vertical-align: top; }}
 th {{ background: #f9fafb; }}
 .bar {{ background: #f3f4f6; height: 4px; border-radius: 2px; margin-top: 4px; width: 80px; }}
 .bar div {{ background: #f59e0b; height: 4px; border-radius: 2px; }}
 .warn {{ display: inline-block; background: #fef3c7; color: #92400e; border-radius: 4px; padding: 1px 6px; margin: 1px; }}
 .ok {{ color: #047857; }}
</style></head><body>
<h1>Data Quality Report</h1>
<div class="muted">{esc(source_name)} · generated {generated}</div>
<div class="cards">
 <div class="card">Rows<b>{summary["rows"]:,}</b></div>
 <div class="card">Columns<b>{summary["columns"]}</b></div>
 <div class="card">Completeness<b>{summary["completeness"]}%</b></div>
 <div class="card">Warnings<b>{summary["warning_count"]}</b></div>
</div>
<p>{dup_note}</p>
<table>
 <tr><th>Column</th><th>Type</th><th>Nulls</th><th>Distinct</th><th>Samples</th><th>Numeric stats</th><th>Checks</th></tr>
 {"".join(rows_html)}
</table>
</body></html>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profile a CSV/Excel file and write an HTML data quality report.")
    parser.add_argument("file", type=Path, help="Path to a .csv or .xlsx file")
    parser.add_argument("--sheet", help="Excel sheet name (default: first sheet)")
    parser.add_argument("--out", type=Path, help="Output HTML path (default: <file>_report.html)")
    args = parser.parse_args(argv)

    if not args.file.exists():
        print(f"File not found: {args.file}", file=sys.stderr)
        return 1

    df = load_file(args.file, args.sheet)
    summary = profile_dataframe(df)
    out = args.out or args.file.with_name(f"{args.file.stem}_report.html")
    out.write_text(render_html(summary, args.file.name), encoding="utf-8")

    print(f"{summary['rows']:,} rows · {summary['columns']} columns · "
          f"{summary['completeness']}% complete · {summary['warning_count']} warning(s)")
    print(f"Report written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
