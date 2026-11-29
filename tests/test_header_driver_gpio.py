"""Driver ownership tests using real GPIO v2 descriptors on the QEMU gpio-sim bank."""
import errno
from pathlib import Path
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

from modules.nfc import pn532_driver as pn
from modules.nrf24 import nrf24_driver as nrf
from modules.subghz import cc1101_driver as cc


def is_fixture():
    tree = Path("/proc/device-tree")
    return ((tree / "model").is_file()
            and (tree / "model").read_bytes() == b"WiringPi Zero 2W gpio-sim fixture\0"
            and b"linux,dummy-virt" in (tree / "compatible").read_bytes().split(b"\0"))


def cc_registers(cmd):
    if cmd == [cc.CC1101Registers.VERSION, 0]:
        return [0, 20]
    if cmd in ([cc.CC1101Registers.SRES], [cc.CC1101Registers.SIDLE]):
        return [0]
    if len(cmd) == 2 and (0 <= cmd[0] <= 0x2e or cmd[0] == cc.CC1101Registers.PATABLE):
        return [0, 0]
    raise AssertionError(f"Unexpected CC1101 initialization transfer {cmd!r}")


@unittest.skipUnless(is_fixture(), "requires the Zero 2W QEMU gpio-sim fixture")
class DriverLines(unittest.TestCase):
    def setUp(self):
        import wiringpi_zero2w
        self.gpio = wiringpi_zero2w
        self.assertEqual(Path(self.gpio.__file__).resolve(), Path("/usr/lib/python3/dist-packages/wiringpi_zero2w.py"))
        self.gpio.line_info(29)
        self.assertIn("/usr/lib/wiringpi-orange/libwiringPi.so", Path("/proc/self/maps").read_text())
        self.bank, = Path("/sys/devices/platform").glob("gpio-sim*/gpiochip*")
        self.cc_spi = self.spi(cc)
        self.cc_spi.xfer2.side_effect = cc_registers
        self.nrf_spi = self.spi(nrf)
        self.pn_spi = self.spi(pn)
        self.smbus = Mock()
        self.enterContext(patch.dict(sys.modules, {"smbus2": Mock(SMBus=self.smbus)}))

    def spi(self, module):
        bus = Mock()
        self.enterContext(patch.object(module, "spidev", Mock(SpiDev=lambda: bus), create=True))
        if hasattr(module, "SPI_AVAILABLE"):
            self.enterContext(patch.object(module, "SPI_AVAILABLE", True))
        return bus

    def reclaim(self, *pins):
        for pin in pins:
            self.assertFalse(self.gpio.line_info(pin).used, pin)
            with self.gpio.request_input(pin):
                self.assertTrue(self.gpio.line_info(pin).used)

    def output_at(self, offset, level):
        self.assertEqual(int((self.bank / f"sim_gpio{offset}/value").read_text()), level)

    def test_busy_and_partial_requests(self):
        # Fail on CC1101's *second* input, then retry the very same object.
        radio = cc.CC1101(gdo0_pin=29, gdo2_pin=37)
        self.addCleanup(radio.close)
        with self.gpio.request_output(37, initial=1) as owner:
            self.assertFalse(radio.initialize())
            self.cc_spi.open.assert_not_called()
            self.reclaim(29)
            self.assertEqual(owner.read(), 1)

        for pin, acquire, bus in ((18, lambda: nrf.NRF24Spectrum(ce_pin=18), self.nrf_spi),
                                  (16, lambda: pn.PN532(reset_pin=16), self.pn_spi)):
            with self.subTest(pin=pin), self.gpio.request_output(pin, initial=1) as owner:
                with self.assertRaises(OSError) as busy:
                    acquire()
                self.assertEqual(busy.exception.errno, errno.EBUSY)
                self.assertEqual(owner.read(), 1)
                bus.open.assert_not_called()
            self.reclaim(pin)

        self.assertTrue(radio.initialize())
        radio.close()
        self.reclaim(29, 37)

    def test_success_and_cross_process_contention(self):
        regs = {}
        def rx_registers(cmd):
            if len(cmd) == 2 and cmd[0] in (0x20, 0x21, 0x25, 0x26):
                regs[cmd[0]-0x20] = cmd[1]
            elif len(cmd) == 2 and cmd[0] in (0, 1, 6, 9):
                return [0, regs.get(cmd[0], 0)]
            elif cmd not in ([0xe1], [0xe2]):
                raise AssertionError(cmd)
            return [0]*len(cmd)
        self.nrf_spi.xfer2.side_effect = rx_registers
        self.nrf_spi.open.side_effect = lambda *_: self.output_at(10, 0)  # 18/PH4
        self.pn_spi.open.side_effect = lambda *_: self.output_at(9, 1)  # 16/PI14

        # Neither physical chip select is userspace GPIO, even during setup/close.
        with self.gpio.request_output(24, initial=1) as cs0, self.gpio.request_output(26, initial=1) as cs1:
            radio = cc.CC1101(cs_pin=26, gdo0_pin=29, gdo2_pin=37)
            self.addCleanup(radio.close)
            self.assertTrue(radio.initialize())
            self.assertTrue(radio.initialize())
            self.cc_spi.open.assert_called_once()
            for offset, pull in ((19, "pull-up"), (25, "pull-down")):
                (self.bank/f"sim_gpio{offset}/pull").write_text(pull)
            self.assertEqual(radio.gdo_levels(), {"GDO0":1, "GDO2":0})

            scanner = nrf.NRF24Spectrum(ce_pin=18)
            self.addCleanup(scanner.close)
            reader = pn.PN532(cs_pin=24, reset_pin=16)
            self.addCleanup(reader.close)
            # Observe both levels of the real RESET request during initialize().
            def reset_sleep(seconds):
                if seconds == .1:
                    self.output_at(9, 0)
                elif seconds == .5:
                    self.output_at(9, 1)
            with patch.object(pn.time, "sleep", side_effect=reset_sleep), \
                 patch.object(reader, "get_firmware_version", return_value=(0x32,1,6,7)), \
                 patch.object(reader, "SAM_configuration", return_value=True), \
                 patch.object(reader, "set_passive_activation_retries", return_value=True):
                self.assertTrue(reader.initialize())
            self.pn_spi.xfer2.assert_called_once_with([0]*10)
            scanner.ce_high()
            self.output_at(10, 1)
            scanner.ce_low()
            self.output_at(10, 0)
            regs[0] = 0  # Not in RX. CE must remain inactive.
            with self.assertRaises(RuntimeError):
                scanner.ce_high()
            self.output_at(10, 0)

            for pin, direction in ((29,"input"), (37,"input"), (18,"output"), (16,"output")):
                self.assertEqual(self.gpio.line_info(pin).direction, direction)
            competitor = subprocess.run([sys.executable, "-I", "-c", """
import errno
import wiringpi_zero2w as gpio
for pin in (29,37,18,16):
    try:
        with gpio.request_input(pin): pass
    except OSError as e:
        if e.errno != errno.EBUSY: raise
    else:
        raise AssertionError(pin)
"""], timeout=12)
            self.assertEqual(competitor.returncode, 0)
            for device, pins, spi in ((reader,(16,),self.pn_spi),(scanner,(18,),self.nrf_spi),
                                      (radio,(29,37),self.cc_spi)):
                device.close()
                self.reclaim(*pins)
                with self.gpio.request_output(pins[0], initial=1) as successor:
                    device.close()
                    self.assertEqual(successor.read(), 1)
                spi.close.assert_called_once_with()
            self.assertEqual((cs0.read(),cs1.read()), (1,1))

    def test_same_cc1101_parallel_initialization(self):
        device = cc.CC1101(gdo0_pin=29, gdo2_pin=37)
        self.addCleanup(device.close)
        opened, release, second = Event(), Event(), Event()
        def pause_open(*args):
            opened.set()
            self.assertTrue(release.wait(5))
        def second_init():
            second.set()
            return device.initialize()
        self.cc_spi.open.side_effect = pause_open
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(device.initialize)
            self.assertTrue(opened.wait(5))
            later = pool.submit(second_init)
            try:
                self.assertTrue(second.wait(5))
                self.assertTrue(self.gpio.line_info(29).used and self.gpio.line_info(37).used)
            finally:
                release.set()
            self.assertTrue(first.result(5))
            self.assertTrue(later.result(5))
        self.cc_spi.open.assert_called_once()
        device.close()
        self.reclaim(29,37)

    def test_cleanup_with_disconnected_transport_and_interrupted_reset(self):
        self.nrf_spi.open.side_effect = OSError("open failed")
        self.nrf_spi.close.side_effect = OSError("SPI removed")
        with self.assertLogs(level="ERROR"):
            scanner = nrf.NRF24Spectrum(ce_pin=18)
        self.assertFalse(scanner.enabled)
        self.reclaim(18)
        scanner.close()
        self.nrf_spi.close.assert_called_once_with()

        reader = pn.PN532(reset_pin=16)
        def interrupt(seconds):
            self.output_at(9, 0)
            raise KeyboardInterrupt
        def unplug():
            self.output_at(9, 1)  # RESET deasserted even on interruption.
            raise OSError("SPI removed")
        self.pn_spi.close.side_effect = unplug
        with patch.object(pn.time,"sleep",side_effect=interrupt), self.assertLogs(level="ERROR"):
            with self.assertRaises(KeyboardInterrupt):
                reader.initialize()
        self.reclaim(16)
        reader.close()
        self.pn_spi.close.assert_called_once_with()

    def test_failed_bus_or_chip_initialization(self):
        # Exercise both False-return and exceptional paths after GPIO acquisition.
        self.cc_spi.xfer2.side_effect = lambda cmd: [0xff]*len(cmd)
        self.nrf_spi.xfer2.side_effect = lambda cmd: [0xff]*len(cmd)
        before = len(os.listdir("/proc/self/fd"))
        for _ in range(3):
            radio = cc.CC1101(gdo0_pin=29, gdo2_pin=37)
            self.assertFalse(radio.initialize())
            self.reclaim(29,37)
            # Keep a reference to the partial object until the line is reclaimed.
            scanner = nrf.NRF24Spectrum.__new__(nrf.NRF24Spectrum)
            with self.assertRaises(OSError):
                scanner.__init__(ce_pin=18)
            self.reclaim(18)
            self.smbus.side_effect = OSError("unavailable I2C adapter")
            reader = pn.PN532(interface="i2c", reset_pin=16)
            self.assertFalse(reader.initialize())
            self.reclaim(16)
        self.assertEqual(len(os.listdir("/proc/self/fd")), before)
        self.assertEqual(self.cc_spi.close.call_count, 3)
        self.assertEqual(self.nrf_spi.close.call_count, 3)

        for interface in ("spi","i2c"):
            self.smbus.side_effect = None
            reader = pn.PN532(interface=interface, reset_pin=16)
            with patch.object(reader, "_wakeup"), patch.object(reader, "get_firmware_version", return_value=(50,1,6,7)), \
                 patch.object(reader, "SAM_configuration", return_value=True), \
                 patch.object(reader, "set_passive_activation_retries", return_value=False):
                self.assertFalse(reader.initialize())
            self.reclaim(16)
            reader.close()
        self.smbus.return_value.close.assert_called_once_with()
        self.pn_spi.close.assert_called_once_with()
