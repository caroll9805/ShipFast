from __future__ import annotations

import pandas as pd
import psycopg  # noqa: F401

DDL = """
CREATE SCHEMA IF NOT EXISTS shipfast;
CREATE TABLE IF NOT EXISTS shipfast.shipments (
    shipment_id    text PRIMARY KEY,
    customer_phone text,
    carrier_code   text NOT NULL,
    origin_city    text NOT NULL,
    dest_city      text NOT NULL,
    created_at     timestamp NOT NULL,
    promised_date  date,
    weight_kg      numeric(10,3) NOT NULL,
    cost           numeric(14,2) NOT NULL,
    currency       char(3) NOT NULL,
    status         text NOT NULL,
    updated_at     timestamp NOT NULL
);
"""


def load_shipments(clean, dsn: str) -> None:
    columns = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
               "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]
    sql = """
        INSERT INTO shipfast.shipments (shipment_id, customer_phone, carrier_code, origin_city, dest_city,
          created_at, promised_date, weight_kg, cost, currency, status, updated_at)
        VALUES (%(shipment_id)s, %(customer_phone)s, %(carrier_code)s, %(origin_city)s, %(dest_city)s,
          %(created_at)s, %(promised_date)s, %(weight_kg)s, %(cost)s, %(currency)s, %(status)s, %(updated_at)s)
        ON CONFLICT (shipment_id) DO UPDATE SET
          customer_phone = EXCLUDED.customer_phone, carrier_code = EXCLUDED.carrier_code,
          origin_city = EXCLUDED.origin_city, dest_city = EXCLUDED.dest_city, created_at = EXCLUDED.created_at,
          promised_date = EXCLUDED.promised_date, weight_kg = EXCLUDED.weight_kg, cost = EXCLUDED.cost,
          currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at
        WHERE EXCLUDED.updated_at > shipfast.shipments.updated_at
    """
    # psycopg expects Python None for missing values, not pandas NaN/NaT/NA.
    records = [{key: (None if pd.isna(value) else value) for key, value in row.items()}
               for row in clean[columns].to_dict("records")]
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(DDL)
            if records:
                cur.executemany(sql, records)
