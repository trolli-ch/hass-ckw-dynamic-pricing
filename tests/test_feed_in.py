"""Tests for the feed-in prices (run: python -m unittest discover tests)."""
import asyncio
import types
import unittest
from datetime import datetime, time, timedelta
from unittest.mock import AsyncMock

from test_retry import _entries, _load_package


def api_entries(day, values, tz, unit="CHF/MWh"):
    """Quarter-hour entries as returned by the dynamisch/tariffs endpoint."""
    start = datetime.combine(day, time(0, 0), tzinfo=tz)
    return [
        {
            "start_timestamp": (start + timedelta(minutes=15 * i)).isoformat(timespec="minutes"),
            "end_timestamp": (start + timedelta(minutes=15 * (i + 1))).isoformat(timespec="minutes"),
            "feed_in": {"tariff_name": "feed_in", "energy": {"unit": unit, "value": value}},
        }
        for i, value in enumerate(values)
    ]


class Response:
    def __init__(self, status, payload):
        self.status = status
        self.payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class FeedInTest(unittest.TestCase):
    def setUp(self):
        self.pkg = _load_package()
        self.pkg.aiohttp.ClientTimeout = lambda total: None
        self.price = __import__("sys").modules["ckw_pkg.price"]
        self.tz = self.pkg.TIMEZONE
        self.today = datetime.now(self.tz).date()
        self.tomorrow = self.today + timedelta(days=1)
        self.coordinator = self.pkg.CKWPricingCoordinator(
            None, types.SimpleNamespace(data={}, options={})
        )

    def fetch(self, payload, status=200):
        session = types.SimpleNamespace(get=lambda *a, **k: Response(status, payload))
        return asyncio.run(
            self.coordinator._fetch_feed_in(session, self.today, self.tomorrow)
        )

    def test_converts_to_chf_per_kwh_and_merges_hours(self):
        slots = self.fetch({"prices": api_entries(self.today, [65.97] * 4 + [-12.5] * 4, self.tz)})
        self.assertEqual([s["feed_in_price"] for s in slots], [0.06597, -0.0125])
        self.assertEqual(self.price.day_stats(slots, 6)["min_price"], -0.0125)

    def test_differing_quarters_are_kept(self):
        slots = self.fetch({"prices": api_entries(self.today, [10, 20, 30, 40], self.tz)})
        now = datetime.combine(self.today, time(0, 35), tzinfo=self.tz)
        self.assertEqual(len(slots), 4)
        self.assertEqual(self.price.get_current_price(slots, now), 0.03)

    def test_missing_price_or_unknown_unit_is_skipped_not_zero(self):
        entries = api_entries(self.today, [10, None, 30], self.tz)
        entries += api_entries(self.tomorrow, [10], self.tz, unit="EUR/MWh")
        self.assertEqual([s["feed_in_price"] for s in self.fetch({"prices": entries})], [0.01, 0.03])

    def test_problems_keep_the_cache_and_never_raise(self):
        cached = self.fetch({"prices": api_entries(self.tomorrow, [50] * 4, self.tz)})
        self.coordinator.data = {"feed_in": cached}
        no_data = {"status": {"code": "GD_401"}, "body": None}
        for payload, status in (
            (no_data, 200), ({}, 500), (ValueError("no json"), 200), ([], 200), ({"prices": "x"}, 200),
        ):
            with self.subTest(payload=payload):
                self.assertEqual(self.fetch(payload, status), cached)

    def test_purchase_prices_survive_feed_in_outage(self):
        self.coordinator._fetch_day = AsyncMock(
            side_effect=[_entries(self.today, [0.2] * 24), []]
        )
        session = types.SimpleNamespace(get=lambda *a, **k: Response(503, {}))
        self.pkg.async_get_clientsession = lambda hass: session
        data = asyncio.run(self.coordinator._fetch_all())
        self.assertEqual(data["avg_price"], 0.2)
        self.assertEqual(data["feed_in"], [])

    def test_rollover_keeps_feed_in(self):
        feed_in = self.fetch({"prices": api_entries(self.today, [50] * 4, self.tz)})
        self.coordinator.data = {
            "day": self.today - timedelta(days=1),
            "prices": _entries(self.today, [0.1] * 24),
            "feed_in": feed_in,
        }
        asyncio.run(self.coordinator.async_new_slot(None))
        self.assertEqual(self.coordinator.data["day"], self.today)
        self.assertEqual(self.coordinator.data["feed_in"], feed_in)

    def test_refresh_interval_waits_for_feed_in_publication(self):
        def interval(hour, minute, feed_in):
            now = datetime(2027, 1, 1, hour, minute, tzinfo=self.tz)
            return self.price.next_refresh_interval(now, True, feed_in)

        self.assertEqual(interval(15, 0, False), timedelta(hours=2, minutes=15))
        self.assertEqual(interval(17, 15, False), timedelta(minutes=15))
        self.assertEqual(interval(18, 0, True), timedelta(hours=6))


if __name__ == "__main__":
    unittest.main()
