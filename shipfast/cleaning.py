"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    valid_carriers = {str(c["code"]).strip().upper() for c in carriers}
    city_lookup = {}
    for canonical, aliases in cities.items():
        city_lookup[str(canonical).strip().casefold()] = canonical
        for alias in aliases:
            city_lookup[str(alias).strip().casefold()] = canonical
    rejects, latest = [], {}
    for position, (_, row) in enumerate(raw.iterrows(), start=1):
        shipment_id = str(row.get("shipment_id", "")).strip()
        if not shipment_id:
            rejects.append({"row": position, "shipment_id": "", "reason": "MISSING_ID"})
            continue
        updated = parse_datetime(row["updated_at"])
        old = latest.get(shipment_id)
        if old is None or updated >= old[0]:
            latest[shipment_id] = (updated, position, row)
    clean_rows = []
    for shipment_id, (updated_at, row_num, row) in latest.items():
        def bad(reason):
            rejects.append({"row": row_num, "shipment_id": shipment_id, "reason": reason})

        try:
            created_at = parse_datetime(row["created_at"])
            promised_date = parse_date(row["promised_date"])
            if created_at is None:
                raise ValueError
        except ValueError:
            bad("BAD_DATE")
            continue

        try:
            weight = parse_weight(row["weight_kg"])
            if weight is None or weight <= 0:
                raise ValueError
        except ValueError:
            bad("BAD_WEIGHT")
            continue

        try:
            cost = parse_amount(row["cost"])
            if cost is None or cost <= 0:
                raise ValueError
        except ValueError:
            bad("BAD_COST")
            continue

        carrier = str(row["carrier_code"]).strip().upper()
        if carrier not in valid_carriers:
            bad("UNKNOWN_CARRIER")
            continue

        origin = city_lookup.get(str(row["origin_city"]).strip().casefold())
        dest = city_lookup.get(str(row["dest_city"]).strip().casefold())
        if origin is None or dest is None:
            bad("UNKNOWN_CITY")
            continue

        status = str(row["status"]).strip().lower().replace("-", "_").replace(" ", "_")
        if status == "canceled":
            status = "cancelled"
        if status not in {"created", "in_transit", "delivered", "cancelled", "lost"}:
            bad("BAD_STATUS")
            continue

        clean_rows.append({
            "shipment_id": shipment_id,
            "customer_phone": normalize_phone(row["customer_phone"]),
            "carrier_code": carrier,
            "origin_city": origin,
            "dest_city": dest,
            "created_at": created_at,
            "promised_date": promised_date,
            "weight_kg": weight,
            "cost": cost,
            "currency": str(row["currency"]).strip().upper(),
            "status": status,
            "updated_at": updated_at,
        })
    clean = pd.DataFrame(clean_rows, columns=CLEAN_COLUMNS).sort_values("shipment_id", ignore_index=True)
    rejects_df = pd.DataFrame(rejects, columns=["row", "shipment_id", "reason"]).sort_values("row", ignore_index=True)
    return clean, rejects_df
