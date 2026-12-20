from __future__ import annotations
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]

def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    metric_lookup = metrics.set_index("shipment_id") if not metrics.empty else pd.DataFrame()
    rows = []
    for carrier in carriers:
        code = str(carrier["code"]).strip().upper()
        shipments = clean[(clean["carrier_code"] == code) & (clean["status"] != "cancelled")]
        delivered, applicable, transit = 0, [], []
        revenue = Decimal("0")
        for _, item in shipments.iterrows():
            metric = metric_lookup.loc[item["shipment_id"]]
            if metric["delivered_at"] is not None and not pd.isna(metric["delivered_at"]):
                delivered += 1
                transit.append(float(metric["transit_hours"]))
            if metric["on_time"] is not None and not pd.isna(metric["on_time"]):
                applicable.append(bool(metric["on_time"]))
            rate = Decimal(str(get_rate(item["created_at"].date(), item["currency"])))
            revenue += Decimal(item["cost"]) / rate
        rows.append({"carrier_code": code, "carrier_name": carrier["name"], "shipments": len(shipments),
            "delivered": delivered,
            "on_time_rate": round(sum(applicable) / len(applicable), 4) if applicable else None,
            "avg_transit_hours": round(sum(transit) / len(transit), 2) if transit else None,
            "revenue_usd": float(revenue.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) if len(shipments) else 0.0})
    return pd.DataFrame(rows, columns=REPORT_COLUMNS).sort_values("carrier_code", ignore_index=True)
