from __future__ import annotations
import datetime as dt
import time
import requests  # noqa: F401

class ApiError(Exception):
    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self._rates_cache = {}

    def get_json(self, path, params=None):
        last_status = None
        for attempt in range(self.max_retries + 1):
            response = None
            try:
                response = requests.get(self.base_url + path, headers={"X-API-Key": self.api_key},
                    params=params, timeout=self.timeout)
                last_status = response.status_code
                if response.status_code == 200:
                    return response.json()
                if response.status_code not in {429, 500, 502, 503, 504}:
                    raise ApiError(response.status_code)
            except (requests.Timeout, requests.ConnectionError):
                last_status = None
            if attempt == self.max_retries:
                raise ApiError(last_status)
            wait = self.backoff * (2 ** attempt)
            if response is not None and response.headers.get("Retry-After") is not None:
                try:
                    wait = float(response.headers["Retry-After"])
                except (TypeError, ValueError):
                    pass
            self.sleep(wait)
        raise ApiError(last_status)

    def get_rates(self, day: dt.date) -> dict:
        if day in self._rates_cache:
            return self._rates_cache[day]
        for offset in range(8):
            candidate = day - dt.timedelta(days=offset)
            try:
                payload = self.get_json("/rates", {"date": candidate.isoformat()})
            except ApiError as exc:
                if exc.status == 404:
                    continue
                raise
            rates = payload.get("rates")
            if not isinstance(rates, dict):
                raise ApiError(None, "invalid rates response")
            self._rates_cache[day] = rates
            return rates
        raise ApiError(404)

    def get_rate(self, day: dt.date, currency: str) -> float:
        currency = str(currency).strip().upper()
        if currency == "USD":
            return 1.0
        rates = self.get_rates(day)
        try:
            return float(rates[currency])
        except (KeyError, TypeError, ValueError) as exc:
            raise ApiError(None, "currency not found") from exc

    def get_all_customers(self) -> list:
        customers, page = [], 1
        while page is not None:
            payload = self.get_json("/customers", {"page": page})
            customers.extend(payload.get("items", []))
            page = payload.get("next_page")
        return customers
