"""Broker adapter tests — test doubles and failure reporting only.

No real broker terminals are contacted. MT5Adapter and MT4BridgeAdapter
verify that unconnected/failing adapters report plainly rather than
fabricating connections or fills.
"""
import unittest
from datetime import datetime, timezone

from nexus_ai.brokers import (BrokerConfig, MT4BridgeAdapter, MT5Adapter,
                              FakeBrokerAdapter, get_adapter, BrokerNotConnected)
from nexus_ai.market_data import Quote

NOW = datetime(2025, 1, 1, tzinfo=timezone.utc)


def quote(bid=1.08, ask=1.0801, instrument_id="EURUSD.SPOT"):
    return Quote(instrument_id=instrument_id, bid=bid, ask=ask, ts=NOW, seq=1)


class FakeBrokerAdapterTests(unittest.TestCase):
    def test_connect_and_fill(self):
        adapter = FakeBrokerAdapter()
        status = adapter.connect(BrokerConfig(platform="FAKE"))
        self.assertTrue(status.connected)
        self.assertTrue(adapter.is_connected())
        from nexus_ai.risk import OrderIntent
        intent = OrderIntent(client_order_id="c1", account_id="paper",
                             instrument_id="EURUSD.SPOT", side="BUY", qty=100)
        fill = adapter.submit_order(intent, quote())
        self.assertEqual(fill["state"], "FILLED")
        self.assertEqual(len(adapter.orders), 1)

    def test_disconnect_blocks_ops(self):
        adapter = FakeBrokerAdapter()
        adapter.disconnect()
        self.assertFalse(adapter.is_connected())
        from nexus_ai.risk import OrderIntent
        intent = OrderIntent(client_order_id="c1", account_id="paper",
                             instrument_id="EURUSD.SPOT", side="BUY", qty=100)
        with self.assertRaises(BrokerNotConnected):
            adapter.submit_order(intent, quote())

    def test_account_info_connected(self):
        adapter = FakeBrokerAdapter()
        adapter.connect(BrokerConfig(platform="FAKE"))
        info = adapter.account_info()
        self.assertEqual(info["login"], "fake-1")
        self.assertEqual(info["currency"], "USD")


class MT5AdapterTests(unittest.TestCase):
    def test_not_installed_reports_plainly(self):
        adapter = MT5Adapter()
        status = adapter.connect(BrokerConfig(platform="MT5", login="123",
                                              password="pw", server="demo"))
        self.assertFalse(status.connected)
        self.assertIn("MT5_PACKAGE_NOT_INSTALLED", status.status)

    def test_not_connected_raises(self):
        adapter = MT5Adapter()
        with self.assertRaises(BrokerNotConnected):
            adapter.account_info()
        from nexus_ai.risk import OrderIntent
        intent = OrderIntent(client_order_id="c1", account_id="paper",
                             instrument_id="EURUSD.SPOT", side="BUY", qty=100)
        with self.assertRaises(BrokerNotConnected):
            adapter.submit_order(intent, quote())


class MT4BridgeAdapterTests(unittest.TestCase):
    def test_unreachable_bridge_reports_plainly(self):
        adapter = MT4BridgeAdapter(timeout_sec=0.5)
        status = adapter.connect(BrokerConfig(platform="MT4", host="127.0.0.1",
                                              port=19999))
        self.assertFalse(status.connected)
        self.assertIn("MT4_BRIDGE_UNREACHABLE", status.status)

    def test_not_connected_raises(self):
        adapter = MT4BridgeAdapter()
        with self.assertRaises(BrokerNotConnected):
            adapter.account_info()


class GetAdapterTests(unittest.TestCase):
    def test_supported_platforms(self):
        self.assertEqual(get_adapter("MT5").platform, "MT5")
        self.assertEqual(get_adapter("MT4").platform, "MT4")
        self.assertEqual(get_adapter("FAKE").platform, "FAKE_TEST_DOUBLE")

    def test_unsupported_platform_raises(self):
        with self.assertRaises(ValueError):
            get_adapter("BINANCE")
        with self.assertRaises(ValueError):
            get_adapter("")


if __name__ == "__main__":
    unittest.main()
