"""The reconnect wait never overflows, however long a device stays away.

Elena Long (2026-12-20).  The right-pump flowmeter's IOC stopped reconnecting
for good after its Pi relay had been down for about 17 h: the wait,
2 s * 2 ** (failures - 1), overflowed a float after 1025 failures and raised
before every later attempt.
"""

import unittest
from unittest import mock

from genesis_common import base_device
from genesis_common.base_device import GenesisBaseDevice


class Harness(GenesisBaseDevice):
    """Only the reconnect bookkeeping; no SoftIOC, no hardware."""

    def __init__(self, reachable=False):          # noqa: D401 - skip BaseDevice
        self.device_name = "TEST:BACKOFF"
        self.settings = {"ip": "192.0.2.1"}
        self.t = None
        self._reconnect_fails = 0
        self._reconnect_due = 0.0
        self.reachable = reachable
        self.attempts = 0

    def _create_connection(self):                  # never used: connect() is replaced
        raise OSError("no hardware in this test")

    def _create_pvs(self):
        pass

    async def do_reads(self):
        return False

    def _close_connection(self):
        self.t = None

    def connect(self):
        self.attempts += 1
        if self.reachable:
            self._reconnect_fails = 0
            self._reconnect_due = 0.0
            return True
        return False


class ReconnectBackoffTest(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        patcher = mock.patch.object(base_device.time, "monotonic", lambda: self.now)
        patcher.start()
        self.addCleanup(patcher.stop)

    def attempt(self, device):
        """One reconnect attempt, made as soon as it is due."""
        self.now = max(self.now, device._reconnect_due)
        return device.reconnect()

    def test_wait_doubles_from_the_minimum_up_to_the_maximum(self):
        device = Harness()
        waits = []
        for _ in range(8):
            self.attempt(device)
            waits.append(device._reconnect_due - self.now)
        self.assertEqual(waits, [2.0, 4.0, 8.0, 16.0, 32.0, 60.0, 60.0, 60.0])

    def test_a_day_and_more_of_failures_never_raises(self):
        device = Harness()
        device._reconnect_fails = 1023              # just before the old overflow
        for _ in range(5000):                       # about 3.5 days at 60 s a try
            self.assertFalse(self.attempt(device))
        self.assertEqual(device._reconnect_due - self.now, base_device.RECONNECT_MAX_S)

    def test_reconnects_once_the_device_is_back_after_a_long_absence(self):
        device = Harness()
        device._reconnect_fails = 5000
        device.reachable = True
        self.assertTrue(self.attempt(device))
        self.assertEqual(device._reconnect_fails, 0)


if __name__ == "__main__":
    unittest.main()
