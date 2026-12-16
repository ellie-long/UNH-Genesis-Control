# Vaunix LMS shim and IOC

## Current Genesis RF-control contract

See [deliberate RF operation](../../docs/microwave/MICROWAVE_RF_OPERATION.md) for the
current command/readback model and physical acceptance requirements. The
Genesis physical IOC acquires `CONTROL ACQUIRE`, renews `CONTROL HEARTBEAT`,
and monitors `CONTROL?`. Mutating commands require the exclusive connection
lease. Default `--lease-timeout` is 6 seconds; expiry or owner disconnect attempts
independent sweep stop and verified RF OFF. Diagnostic queries do not renew
ownership. Reacquisition starts OFF. This is ownership, not authentication or
a guarantee against vendor/USB/hardware failure.

The current IOC lives in `microwave_ioc/vaunix_lms/toolkit_device.py`. Genesis
has an explicit in-process local simulation profile requiring no vendor library
or network; it is distinct from the ARM library vendor test mode described
below. The canonical physical profile sets `shim.start_with_ioc: false`, so the
IOC does not SSH/start the service implicitly. The retained IOC-side
service-start hook is therefore not part of normal physical startup.

The ARM-only Vaunix library runs on the Raspberry Pi and the EPICS IOC runs on
the Genesis control computer. The Raspberry Pi hosts `vaunix_shim.py` and
`liblmshid.so`; the local `microwave_ioc.vaunix_lms` IOC communicates with that
service over TCP.

## Current deployment and startup policy

The earlier laptop-side deployment helper has been retired from the current
repository because its configuration schema no longer matches the canonical
Genesis Vaunix profile. Its implementation remains available in Git history.

Installation or replacement of the Raspberry Pi shim/service is a separate
commissioning/administrative operation. Normal Genesis physical startup does not
rebuild or redeploy the vendor library.

The current physical configuration is
`configs/commissioning/microwave_physical/vaunix_lms/settings.yaml`.

Normal physical operation uses the explicit Genesis Microwave workflow:
`genesis mw-start`, `genesis mw-status`, `genesis mw-rf-ready`, and
`genesis mw-stop`.

The physical launcher expects the deployed Raspberry Pi service to remain
available at the configured endpoint and verifies its hardware mode and RF-OFF
state before starting the local Vaunix IOC.

## Ownership

- canonical Vaunix profile: TCP endpoint, IOC timing, safety limits and shim metadata.
- `vaunix_shim.py`: ctypes signatures, device selection, API errors, 10 Hz /
  0.25 dBm conversion, and serialized access.
- `microwave_ioc/vaunix_lms/toolkit_device.py`: Genesis TCP/EPICS IOC; no ARM vendor library.

## Wire protocol

Every request and response is one ASCII line. Units are Hz and dBm.

```
USB?        -> 1 for an open physical USB session, 0 in test mode, or ERR if offline
*IDN?       -> VAUNIX,<model>,<serial>,<library-version>,TEST|HARDWARE
LIMITS?     -> <minimum-Hz> <maximum-Hz> <minimum-dBm> <maximum-dBm>
READ?       -> <Hz> <dBm> <rf-0|1> <internal-reference-0|1> <lock-0|1>
FREQ <Hz>   -> OK <achieved-Hz>
POW <dBm>   -> OK <achieved-dBm>
RF <0|1>    -> OK <0|1>
REF <0|1>   -> OK <0|1>
TEST_MODE? / TEST_MODE <0|1>
SWEEP?      -> <start-Hz> <end-Hz> <step-Hz> <time-ms> <up> <repeat> <bidir> <trigger> <active>
SWEEP_START <Hz> | SWEEP_END <Hz> | SWEEP_STEP <Hz> | SWEEP_TIME <ms>
SWEEP_DIRECTION <0|1> | SWEEP_REPEAT <0|1> | SWEEP_BIDIRECTIONAL <0|1>
SWEEP_EXTERNAL_TRIGGER <0|1> | SWEEP_RUN <0|1>
SAVE        -> OK
```

Failures return `ERR <message>` without corrupting the connection.

The IOC exposes sweep start/end/step/time command and readback records, plus
direction, repeat, bidirectional, external-trigger, run and active records.
`MW_Connected` reports successful device communication and control ownership.
`MW_TestMode` shows whether the vendor library is in test mode. Select vendor
test mode at process launch with `--test-mode`. The physical service rejects
runtime mode changes so it cannot bypass USB monitoring.

The vendor LMS-123 test device does not implement stepped-sweep readback, so
`MW_SweepStepI` is 0 in test mode and step writes return its vendor error.
Start/end/time and the sweep mode/run commands still use the real C library.

## Fixed frequency safety range

The Pi shim—not the GUI—is authoritative. Microwave output is restricted to
138–142 GHz. With the configured ×12 multiplier, this corresponds to the LMS
synthesizer range 11.5–11.833333333 GHz. Carrier and sweep endpoint
writes outside that range are rejected. RF and sweep start commands are also
rejected unless their frequency values are in range. There is no override.

## Troubleshooting

The Pi service is `vaunix-shim.service`. Inspect its log from the Genesis control
computer with:

```bash
ssh unhpoltarg@mmWaveRobot.local \
  'journalctl --user -u vaunix-shim.service -n 100 --no-pager'
```

If linking fails, install libusb development files on the Pi. If hardware mode
finds no devices, check USB permissions and ensure no other process owns the
Lab Brick. The deployed `vaunix-shim.service` selects physical serial `15033`
with `--serial 15033` and matches its Linux USB descriptor with
`--usb-serial SN:15033`; physical device selection is not configured by a
`shim.serial` key in the Genesis YAML. If the physical Lab Brick is replaced,
update both serial arguments in the Pi service unit, reload/restart the user service,
and revalidate `USB? = 1`, `HARDWARE` identity, and RF OFF before operation.

The physical shim matches the Linux USB serial descriptor against `--serial`.
If the descriptor differs from the Vaunix SDK serial, pass the descriptor
reported by Linux as `--usb-serial` while keeping the SDK serial in `--serial`.
For example, inspect device descriptors on the Pi with:

```bash
for device in /sys/bus/usb/devices/*; do
    [ -r "$device/serial" ] || continue
    printf '%s %s %s\n' "$device" "$(cat "$device/product" 2>/dev/null)" "$(cat "$device/serial")"
done
```

Removing the Lab Brick invalidates its control lease. The TCP listener stays
up and reports device loss until the correct USB device returns. The shim
reopens it, stops sweeps, and checks RF OFF through the vendor API before a
client can acquire control again. A new operator RF ON request is required.
USB monitoring detects removal even if the SDK keeps returning cached values.
RF readback is still the vendor SDK's report and USB presence alone cannot
detect a device that stays enumerated while the SDK returns plausible stale values.

Vendor test mode is separate from the canonical physical service. Launch
`vaunix_shim.py` with `--test-mode` and, when needed, `--test-serial` to select
a vendor test device.

Normal physical startup restarts the Pi service directly as
`unhpoltarg@mmWaveRobot.local`. The `shim.ssh_user` and `shim.ssh_host` fields
belong to the optional IOC-side auto-start path, which is disabled by
`shim.start_with_ioc: false` in the canonical physical profile. For
password-free startup, install the Genesis control computer SSH public key with
`ssh-copy-id unhpoltarg@mmWaveRobot.local`.

This code uses names exported by the supplied Linux ARM object:
`liblmshid.so`, `fnLMS_GetLibVersion`, and `fnLMS_GetPowerLevel`. The prior
shim required Windows-only names and could not bind to this library.
