"""Python client for FORTE motor control firmware."""

from __future__ import annotations

import struct
import threading
import time
from typing import Optional

import serial
from serial.tools import list_ports


NUM_STEPPERS = 6
NUM_SERVOS = 2
BROADCAST = 0xF

# Command IDs (lower 4 bits of command byte)
CMD_STATUS = 0x00
CMD_RESET = 0x01
CMD_SET_SPEED = 0x02
CMD_SET_ENABLED = 0x03
CMD_SET_POSITION = 0x04
CMD_SET_SERVO = 0x05
CMD_GET_POSITION = 0x06

# Response codes
RESP_OK = 0x00
RESP_CMD_NOT_FOUND = 0x01
RESP_INVALID_ADDRESS = 0x02

_RESP_NAMES = {
    RESP_CMD_NOT_FOUND: "command not found",
    RESP_INVALID_ADDRESS: "invalid address",
}


class ForteError(RuntimeError):
    """Raised when firmware returns a non-OK response or protocol breaks."""


def _pack_cmd(address: int, command: int) -> bytes:
    if not (0 <= address <= 0xF):
        raise ValueError(f"address {address} out of range 0..15")
    if not (0 <= command <= 0xF):
        raise ValueError(f"command {command} out of range 0..15")
    return bytes([(address << 4) | command])


class Stepper:
    """Proxy for one stepper. Property access maps to firmware commands."""

    def __init__(self, forte: "Forte", index: int):
        self._forte = forte
        self._index = index

    @property
    def index(self) -> int:
        return self._index

    @property
    def position(self) -> int:
        return self._forte.get_position(self._index)

    @position.setter
    def position(self, target: int) -> None:
        self._forte.set_position(self._index, target)

    def reset(self) -> None:
        self._forte.reset(self._index)

    def set_speed(self, steps_per_second: int) -> None:
        self._forte.set_speed(self._index, steps_per_second)

    def set_enabled(self, enabled: bool) -> None:
        self._forte.set_enabled(self._index, enabled)

    def enable(self) -> None:
        self.set_enabled(True)

    def disable(self) -> None:
        self.set_enabled(False)

    def __repr__(self) -> str:
        return f"Stepper(index={self._index})"


class Servo:
    """Proxy for one servo."""

    def __init__(self, forte: "Forte", index: int):
        self._forte = forte
        self._index = index

    @property
    def index(self) -> int:
        return self._index

    def set_pulse_width(self, ms: float) -> None:
        self._forte.set_servo(self._index, ms)

    # Alias as property setter for symmetry
    pulse_width = property(fset=lambda self, ms: self.set_pulse_width(ms))

    def __repr__(self) -> str:
        return f"Servo(index={self._index})"


class Forte:
    """Client for the FORTE motor-control firmware over a USB CDC serial link.

    The firmware exposes 6 steppers and 2 servos on a Raspberry Pi Pico. Each
    request is one command byte (`(address << 4) | command`) followed by an
    optional binary payload; the firmware replies with a 1-byte status (0x00 =
    OK) plus any return data.

    Two ways to drive motors:

    * **Per-motor** via the proxy objects in :pyattr:`steppers` / :pyattr:`servos`,
      e.g. ``forte.steppers[0].position = 1600``.
    * **Direct** via the methods on this class. Pass ``index=None`` to broadcast
      to every motor of that type in a single round-trip
      (e.g. ``forte.set_position(None, 0)`` zeroes every stepper).

    All transport calls are serialized by an internal lock, so a single
    :class:`Forte` instance is safe to share across threads. Do **not** open
    two instances on the same serial port.

    Example::

        from forte import Forte

        with Forte("/dev/ttyACM0") as f:
            assert f.status() == "FORTE"
            f.set_speed(None, 400)            # 400 steps/sec on every stepper
            f.set_enabled(None, True)
            f.steppers[0].position = 1600     # move stepper 0
            print(f.get_all_positions())
            f.servos[0].set_pulse_width(1.5)  # ms
    """

    def __init__(
        self,
        port: str,
        baudrate: int = 115200,
        timeout: float = 1.0,
        settle: float = 0.5,
    ):
        """Open the serial port and connect to the firmware.

        :param port: serial device, e.g. ``"/dev/ttyACM0"`` or ``"COM5"``.
        :param baudrate: ignored by USB CDC but pyserial requires a value.
        :param timeout: per-read timeout in seconds. Reads that don't complete
            within this window raise :class:`ForteError`.
        :param settle: seconds to wait after opening the port before draining
            the input buffer. Gives the Pico time to print its boot banner so
            it doesn't get mistaken for a protocol response. Set to ``0`` if
            you know the Pico has been up for a while.
        :raises serial.SerialException: if the port can't be opened (busy,
            missing, or no permission).

        DTR/RTS handshaking is disabled to avoid resetting the Pico on open.
        """
        self._serial = serial.Serial(
            port,
            baudrate=baudrate,
            timeout=timeout,
            dsrdtr=False,
            rtscts=False,
        )
        if settle > 0:
            time.sleep(settle)
        self._serial.reset_input_buffer()
        self._serial.reset_output_buffer()

        self._lock = threading.Lock()
        #: Tuple of :class:`Stepper` proxies, one per stepper (0..NUM_STEPPERS-1).
        self.steppers = tuple(Stepper(self, i) for i in range(NUM_STEPPERS))
        #: Tuple of :class:`Servo` proxies, one per servo (0..NUM_SERVOS-1).
        self.servos = tuple(Servo(self, i) for i in range(NUM_SERVOS))

    # ---- context manager ----
    def __enter__(self) -> "Forte":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying serial port. Safe to call more than once."""
        if self._serial.is_open:
            self._serial.close()

    # ---- discovery ----
    @classmethod
    def find_ports(cls) -> list[str]:
        """Return serial ports that look like a Raspberry Pi Pico.

        Match is best-effort: any port whose description contains "pico", whose
        manufacturer contains "raspberry", or whose USB VID is ``0x2E8A`` (the
        Raspberry Pi vendor ID). The firmware is *not* probed — connect and
        call :meth:`status` to confirm you found the right device.
        """
        candidates = []
        for p in list_ports.comports():
            desc = (p.description or "").lower()
            mfg = (p.manufacturer or "").lower()
            if "pico" in desc or "raspberry" in mfg or p.vid == 0x2E8A:
                candidates.append(p.device)
        return candidates

    @classmethod
    def autoconnect(cls, **kwargs) -> "Forte":
        """Find a single Pico-like port and connect to it.

        :param kwargs: forwarded to :class:`Forte` (e.g. ``timeout=2.0``).
        :raises ForteError: if zero or more than one candidate port is found.
            In the multi-port case pass ``port=`` explicitly to disambiguate.
        """
        ports = cls.find_ports()
        if not ports:
            raise ForteError("no FORTE device found on any serial port")
        if len(ports) > 1:
            raise ForteError(f"multiple candidate ports: {ports}; pass port= explicitly")
        return cls(ports[0], **kwargs)

    # ---- low-level transport ----
    def _read_exact(self, n: int) -> bytes:
        buf = self._serial.read(n)
        if len(buf) != n:
            raise ForteError(f"short read: wanted {n}, got {len(buf)}")
        return buf

    def _check_resp(self) -> None:
        code = self._read_exact(1)[0]
        if code != RESP_OK:
            raise ForteError(f"firmware error: {_RESP_NAMES.get(code, hex(code))}")

    def _txn(self, address: int, command: int, payload: bytes = b"") -> None:
        """Send command and verify OK response. Caller reads any extra payload after."""
        with self._lock:
            self._serial.write(_pack_cmd(address, command) + payload)
            self._serial.flush()
            self._check_resp()

    # ---- high-level API ----
    def status(self) -> str:
        """Round-trip a status request and return the firmware magic string.

        :returns: ``"FORTE"`` for a healthy board.
        :raises ForteError: on timeout or non-OK response. A short read here
            usually means another process holds the port, the Pico isn't
            running FORTE, or the firmware was built without binary CRLF
            handling.
        """
        with self._lock:
            self._serial.write(_pack_cmd(0, CMD_STATUS))
            self._serial.flush()
            self._check_resp()
            return self._read_exact(5).decode("ascii", errors="replace")

    def reset(self, index: Optional[int] = None) -> None:
        """Reset a stepper's position counter and pin state to zero.

        :param index: stepper index (0..NUM_STEPPERS-1). ``None`` broadcasts
            to every stepper in a single round-trip.

        Does *not* physically move the motor — it only zeroes the firmware's
        idea of where the motor is. Call after homing, or use it as a fast way
        to clear any pending target.
        """
        addr = BROADCAST if index is None else self._check_stepper(index)
        self._txn(addr, CMD_RESET)

    def set_speed(self, index: Optional[int], steps_per_second: int) -> None:
        """Set the maximum step rate.

        :param index: stepper index, or ``None`` to broadcast.
        :param steps_per_second: positive integer. The firmware converts this
            to a per-edge microsecond delay; very high rates may stall the
            motor depending on load and driver.
        :raises ValueError: if ``steps_per_second <= 0``.
        """
        addr = BROADCAST if index is None else self._check_stepper(index)
        if steps_per_second <= 0:
            raise ValueError("steps_per_second must be > 0")
        self._txn(addr, CMD_SET_SPEED, struct.pack("<I", steps_per_second))

    def set_enabled(self, index: Optional[int], enabled: bool) -> None:
        """Drive the stepper driver's enable line.

        :param index: stepper index, or ``None`` to broadcast.
        :param enabled: ``True`` asserts the enable pin (active-low on the
            built-in drivers — external drivers may be wired the opposite way,
            so verify on bench).

        Disabled steppers ignore position changes; their target/current
        counters keep updating but no step pulses are emitted.
        """
        addr = BROADCAST if index is None else self._check_stepper(index)
        self._txn(addr, CMD_SET_ENABLED, struct.pack("<B", 1 if enabled else 0))

    def set_position(self, index: Optional[int], target: int) -> None:
        """Set the absolute target position in steps.

        :param index: stepper index, or ``None`` to broadcast the same target
            to every stepper.
        :param target: signed 32-bit step count. Positive vs negative is
            interpreted as direction relative to the current position.

        Returns immediately; the move runs asynchronously on the firmware's
        second core. Poll :meth:`get_position` to wait for completion.
        """
        addr = BROADCAST if index is None else self._check_stepper(index)
        self._txn(addr, CMD_SET_POSITION, struct.pack("<i", target))

    def get_position(self, index: int) -> int:
        """Read the current step count for one stepper.

        :param index: stepper index (0..NUM_STEPPERS-1). Broadcast not
            supported — use :meth:`get_all_positions` for every stepper.
        :returns: signed 32-bit current position.
        """
        self._check_stepper(index)
        with self._lock:
            self._serial.write(_pack_cmd(index, CMD_GET_POSITION))
            self._serial.flush()
            self._check_resp()
            return struct.unpack("<i", self._read_exact(4))[0]

    def get_all_positions(self) -> tuple[int, ...]:
        """Read every stepper's current position in a single round-trip.

        :returns: tuple of NUM_STEPPERS ints, in stepper-index order.

        Cheaper than calling :meth:`get_position` per stepper when you need
        the full state — one command/response instead of N.
        """
        with self._lock:
            self._serial.write(_pack_cmd(BROADCAST, CMD_GET_POSITION))
            self._serial.flush()
            self._check_resp()
            raw = self._read_exact(4 * NUM_STEPPERS)
            return struct.unpack(f"<{NUM_STEPPERS}i", raw)

    def set_servo(self, index: Optional[int], pulse_width_ms: float) -> None:
        """Set a servo's pulse width.

        :param index: servo index (0..NUM_SERVOS-1), or ``None`` to broadcast.
        :param pulse_width_ms: pulse width in milliseconds. Typical hobby
            servos accept 1.0..2.0 ms (1.5 ms = neutral); some accept the full
            0.5..2.5 ms range. Out-of-range values are passed through to the
            firmware unchanged — the firmware does not clip.
        """
        if index is None:
            addr = BROADCAST
        else:
            self._check_servo(index)
            addr = index
        self._txn(addr, CMD_SET_SERVO, struct.pack("<f", float(pulse_width_ms)))

    # ---- validators ----
    @staticmethod
    def _check_stepper(index: int) -> int:
        if not (0 <= index < NUM_STEPPERS):
            raise ValueError(f"stepper index {index} out of range 0..{NUM_STEPPERS - 1}")
        return index

    @staticmethod
    def _check_servo(index: int) -> int:
        if not (0 <= index < NUM_SERVOS):
            raise ValueError(f"servo index {index} out of range 0..{NUM_SERVOS - 1}")
        return index
