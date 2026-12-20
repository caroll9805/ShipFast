"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .parsing import parse_datetime

EVENT_COLUMNS = ["event_id", "shipment_id", "type", "ts"]


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    rows, seen = [], set()
    stats = {"files": 0, "lines": 0, "bad_lines": 0, "duplicates": 0, "events": 0}
    for path in sorted(Path(folder).glob("*.jsonl")):
        stats["files"] += 1
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                stats["lines"] += 1
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict) or any(k not in item for k in EVENT_COLUMNS):
                        raise ValueError
                    if any(not isinstance(item[k], str) or not item[k].strip() for k in EVENT_COLUMNS):
                        raise ValueError
                    timestamp = parse_datetime(item["ts"])
                    if timestamp is None:
                        raise ValueError
                except (json.JSONDecodeError, ValueError, TypeError):
                    stats["bad_lines"] += 1
                    continue
                event_id = item["event_id"].strip()
                if event_id in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(event_id)
                rows.append({"event_id": event_id, "shipment_id": item["shipment_id"].strip(),
                             "type": item["type"].strip(), "ts": timestamp})
    events = pd.DataFrame(rows, columns=EVENT_COLUMNS)
    if not events.empty:
        events = events.sort_values(["ts", "event_id"], ignore_index=True)
    stats["events"] = len(events)
    return events, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    base = clean[["shipment_id", "created_at", "promised_date", "status"]].copy()
    delivered_at = pd.Series(pd.NaT, index=base.index, dtype="datetime64[us]")
    if not events.empty:
        # Join only delivered events to avoid checking each shipment one by one.
        delivered = events.loc[events["type"] == "delivered", ["shipment_id", "ts"]]
        candidates = delivered.merge(base[["shipment_id", "created_at", "status"]], on="shipment_id", how="inner")
        candidates = candidates[(candidates["ts"] >= candidates["created_at"]) & (candidates["status"] != "cancelled")]
        if not candidates.empty:
            first = candidates.groupby("shipment_id", sort=False)["ts"].min()
            delivered_at = base["shipment_id"].map(first)
    result = pd.DataFrame({"shipment_id": base["shipment_id"], "delivered_at": delivered_at})
    result["transit_hours"] = ((result["delivered_at"] - base["created_at"]).dt.total_seconds() / 3600).round(2)
    promised = pd.to_datetime(base["promised_date"], errors="coerce")
    on_time = []
    for delivered_at, promised_date in zip(result["delivered_at"], promised):
        if pd.isna(delivered_at) or pd.isna(promised_date):
            on_time.append(None)
        else:
            on_time.append(delivered_at.date() <= promised_date.date())
    result["on_time"] = pd.array(on_time, dtype="boolean")
    return result.sort_values("shipment_id", ignore_index=True)
