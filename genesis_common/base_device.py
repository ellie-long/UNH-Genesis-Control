"""
Common Genesis extension of James Maxwell's BaseDevice.

James Maxwell's upstream BaseDevice foundation is vendored in
genesis_common.upstream_base_device; provenance is documented in NOTICE.md.

Genesis additions:
- reliable connection cleanup
- reconnect backoff
- standard COMM / ERROR PVs
- safe confirmed-value writeback with process=False
- one common write-permission check

Reconnect/writeback concepts adapted from Farooq's UNH DAQ IOC work.
"""

from __future__ import annotations

import logging
import time

from softioc import alarm, builder

from genesis_common.upstream_base_device import BaseDevice


log = logging.getLogger(__name__)

RECONNECT_MIN_S = 2.0
RECONNECT_MAX_S = 60.0


class GenesisBaseDevice(BaseDevice):
    """Common base class for Genesis-specific device IOCs."""

    def __init__(self, device_name, settings):
        # These must exist before BaseDevice initializes the child.
        self._reconnect_fails = 0
        self._reconnect_due = 0.0

        super().__init__(device_name, settings)

        # Standard Genesis device-health PVs.
        #
        # COMM:
        #   Current communication state.
        #
        # ERROR:
        #   Current active device/communication fault. Cleared when healthy.
        #
        # LAST_EVENT:
        #   Most recent diagnostic event. Retained after recovery.
        #
        # LAST_OK:
        #   Unix timestamp of the most recent successful hardware read.
        # WRITE_ENABLED:
        #   Static IOC configuration state. 0 means hardware writes are
        #   blocked by the Genesis write gate.

        self.pvs["COMM"] = builder.boolIn(
            "COMM",
            ZNAM="Disconnected",
            ONAM="Connected",
            ZSV="MAJOR",
            OSV="NO_ALARM",
        )

        self.pvs["ERROR"] = builder.stringIn("ERROR")
        self.pvs["LAST_EVENT"] = builder.stringIn("LAST_EVENT")

        self.pvs["LAST_OK"] = builder.aIn(
            "LAST_OK",
            PREC=3,
        )

        self.pvs["WRITE_ENABLED"] = builder.boolIn(
            "WRITE_ENABLED",
            ZNAM="Read-only",
            ONAM="Writes enabled",
        )

        self.pvs["WRITE_ENABLED"].set(
            1 if bool(self.settings.get("write_enabled", False)) else 0
        )

        self._set_comm(False)

    # ------------------------------------------------------------------
    # Connection state
    # ------------------------------------------------------------------

    def _set_comm(self, connected: bool, message: str = ""):
        """Update current communication state and active fault."""

        self.pvs["COMM"].set(1 if connected else 0)

        if connected:
            self.pvs["ERROR"].set("")
            return

        self.pvs["ERROR"].set(str(message)[:39])

    def record_event(self, message: str):
        """Record the most recent non-fault operational event."""

        message = str(message)[:39]

        if message:
            self.pvs["LAST_EVENT"].set(message)

    def _close_connection(self):
        connection = getattr(self, "t", None)

        if connection is not None:
            close = getattr(connection, "close", None)

            if callable(close):
                try:
                    close()
                except Exception:
                    log.exception(
                        "%s: error while closing device connection",
                        self.device_name,
                    )

        self.t = None

    def connect(self):
        """Open the device connection without modifying hardware state."""

        self._close_connection()

        try:
            self.t = self._create_connection()
            self._post_connect()

        except Exception as exc:
            self._close_connection()
            self._set_comm(False, str(exc))

            log.error(
                "%s: connection to %s failed: %s",
                self.device_name,
                self.settings.get("ip", "?"),
                exc,
            )
            return False

        self._reconnect_fails = 0
        self._reconnect_due = 0.0
        self._set_comm(True)

        return True

    def reconnect(self):
        """Reconnect using exponential backoff.

        The IOC remains alive while an instrument is unavailable.
        """

        self._close_connection()

        now = time.monotonic()

        if now < self._reconnect_due:
            return False

        log.warning(
            "%s: attempting reconnect to %s",
            self.device_name,
            self.settings.get("ip", "?"),
        )

        if self.connect():
            return True

        self._reconnect_fails += 1

        # Elena Long (2026-12-20): the doubling is capped before it is turned
        # into seconds.  2 ** (fails - 1) as a float overflows after 1025
        # failures (about 17 h of a device being away at 60 s a try); the
        # OverflowError then came before every later attempt, so the IOC never
        # reconnected, even once the device was back (the right-pump flowmeter,
        # 2026-12-19/20).
        doublings = min(self._reconnect_fails - 1, 30)
        wait = min(RECONNECT_MIN_S * (2 ** doublings), RECONNECT_MAX_S)

        self._reconnect_due = time.monotonic() + wait

        log.warning(
            "%s: reconnect failed; next attempt in %.1f s",
            self.device_name,
            wait,
        )

        return False

    # ------------------------------------------------------------------
    # Safe PV synchronization
    # ------------------------------------------------------------------

    def store(self, pv_name, value):
        """Store confirmed hardware state without reprocessing an OUT record."""

        pv_object = self.pvs.get(pv_name)

        if pv_object is None:
            return

        try:
            pv_object.set(value, process=False)

        except TypeError:
            # Input records do not need process=False.
            pv_object.set(value)

    # ------------------------------------------------------------------
    # Write authorization
    # ------------------------------------------------------------------

    def can_write(self, pv_name: str | None = None) -> bool:
        """Common Genesis gate for hardware writes.

        Later we can extend this method with runtime WRITE_ARMED /
        Expert Mode without changing every individual device driver.
        """

        if not bool(self.settings.get("write_enabled", False)):
            self.record_event(
                "Write blocked: read-only mode"
            )

            if pv_name in self.pvs:
                self.pvs[pv_name].set_alarm(
                    severity=alarm.MINOR_ALARM,
                    alarm=alarm.WRITE_ALARM,
                )

            return False

        if self.t is None:
            self._set_comm(
                False,
                "Disconnected; command not sent",
            )

            if pv_name in self.pvs:
                self.pvs[pv_name].set_alarm(
                    severity=alarm.MAJOR_ALARM,
                    alarm=alarm.WRITE_ALARM,
                )

            return False

        return True