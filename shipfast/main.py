from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import pandas as pd
from .api import ApiClient
from .cleaning import CLEAN_COLUMNS, clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .load import load_shipments
from .report import REPORT_COLUMNS, carrier_report


def _write_csv(frame, path, formatters):
    output = frame.copy()
    for column, formatter in formatters.items():
        if column in output:
            output[column] = output[column].map(lambda x: "" if x is None or pd.isna(x) else formatter(x))
    output.to_csv(path, index=False, na_rep="")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data_dir, out_dir = Path(a.data), Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    carriers, cities = load_reference(data_dir)
    raw = read_shipments(data_dir / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    events, event_stats = read_events(data_dir / "events")
    metrics = delivery_metrics(clean, events)
    client = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, client.get_rate)
    customers = client.get_all_customers()
    if a.dsn:
        load_shipments(clean, a.dsn)
    _write_csv(clean[CLEAN_COLUMNS], out_dir / "clean_shipments.csv", {
        "created_at": lambda x: x.strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": lambda x: x.strftime("%Y-%m-%d %H:%M:%S"),
        "promised_date": lambda x: x.strftime("%Y-%m-%d"),
        "weight_kg": lambda x: f"{x:.3f}", "cost": lambda x: f"{x:.2f}",
    })
    rejects.to_csv(out_dir / "rejects.csv", index=False)
    _write_csv(metrics, out_dir / "delivery_metrics.csv", {
        "delivered_at": lambda x: x.strftime("%Y-%m-%d %H:%M:%S"),
        "transit_hours": lambda x: f"{x:.2f}",
        "on_time": lambda x: str(bool(x)).lower(),
    })
    _write_csv(report[REPORT_COLUMNS], out_dir / "carrier_report.csv", {
        "on_time_rate": lambda x: f"{x:.4f}", "avg_transit_hours": lambda x: f"{x:.2f}",
        "revenue_usd": lambda x: f"{x:.2f}",
    })
    reasons = rejects["reason"].value_counts().sort_index().to_dict()
    summary = {"rows_read": len(raw), "clean": len(clean), "rejected": len(rejects),
               "rejects_by_reason": reasons, "events": event_stats, "customers": len(customers)}
    (out_dir / "summary.json").write_text(json.dumps(summary, separators=(",", ":")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
