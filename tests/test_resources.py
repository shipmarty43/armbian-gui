from types import SimpleNamespace
from unittest.mock import Mock
import importlib
import sys
import pytest


def test_cc1101_spi_initialize_failure_closes_partial_driver(monkeypatch):
    from modules.subghz import cc1101_driver as module
    spi = Mock()
    spi.open.side_effect = OSError('device removed')
    gpio = Mock()
    monkeypatch.setattr(module, 'SPI_AVAILABLE', True)
    monkeypatch.setattr(module, 'spidev', SimpleNamespace(SpiDev=lambda: spi), raising=False)
    monkeypatch.setitem(sys.modules, 'wiringpi_zero2w', gpio)
    device = module.CC1101(gdo0_pin=29)
    assert not device.initialize()
    spi.close.assert_called_once()
    assert device.spi is None
    gpio.request_input.return_value.close.assert_called_once_with()
    device.close()
    spi.close.assert_called_once()


def test_cc1101_standby_failure_still_closes_spi():
    from modules.subghz.cc1101_driver import CC1101
    device = CC1101()
    spi = device.spi = Mock()
    device.enabled = True
    device.enter_idle = Mock(side_effect=OSError('unplugged'))
    device.close()
    spi.close.assert_called_once()
    assert not device.enabled and device.spi is None


def test_pn532_closes_i2c_even_if_spi_close_fails(monkeypatch):
    from modules.nfc.pn532_driver import PN532
    bus = Mock()
    monkeypatch.setitem(sys.modules, 'smbus2', SimpleNamespace(SMBus=lambda _: bus))
    device = PN532(interface='i2c')
    device.spi = Mock()
    device.spi.close.side_effect = OSError('unplugged')
    device.close()
    bus.close.assert_called_once()
    device.close()
    bus.close.assert_called_once()


def test_pn532_failed_constructor_releases_reset_pin(monkeypatch):
    from modules.nfc import pn532_driver as module
    gpio = Mock()
    spi = Mock()
    spi.open.side_effect = OSError('missing SPI')
    monkeypatch.setitem(sys.modules, 'wiringpi_zero2w', gpio)
    monkeypatch.setattr(module, 'SPI_AVAILABLE', True)
    monkeypatch.setattr(module, 'spidev', SimpleNamespace(SpiDev=lambda: spi), raising=False)
    device = module.PN532(reset_pin=18)
    device._hardware_reset = Mock(side_effect=AssertionError("released reset pin"))
    assert not device.initialize()
    device._hardware_reset.assert_not_called()
    spi.close.assert_called_once()
    gpio.request_output.return_value.close.assert_called_once_with()
    device.close()
    gpio.request_output.assert_called_once_with(18, initial=1)


def test_nrf_constructor_radio_failure_cleans_spi_and_ce(monkeypatch):
    spi = Mock()
    monkeypatch.setitem(sys.modules, 'spidev', SimpleNamespace(SpiDev=lambda: spi))
    module = importlib.import_module('modules.nrf24.nrf24_driver')
    monkeypatch.setattr(module, 'spidev', SimpleNamespace(SpiDev=lambda: spi))
    gpio = Mock()
    monkeypatch.setitem(sys.modules, 'wiringpi_zero2w', gpio)
    monkeypatch.setattr(module.NRF24Spectrum, 'init_radio', Mock(side_effect=OSError('no radio')))
    with pytest.raises(OSError):
        module.NRF24Spectrum(ce_pin=18)
    spi.close.assert_called_once()
    gpio.request_output.return_value.close.assert_called_once_with()
    gpio.request_output.assert_called_once_with(18, initial=0)


@pytest.mark.parametrize('failure', ['activate', 'read'])
def test_sdr_stream_closed_after_failure(failure):
    from core.resources import sdr_stream
    device = Mock()
    if failure == 'activate':
        device.activateStream.side_effect = OSError('activation')
    else:
        device.deactivateStream.side_effect = OSError('device removed')
    with pytest.raises(OSError):
        with sdr_stream(device, 0, 'CF32'):
            raise OSError('read')
    device.closeStream.assert_called_once_with(device.setupStream.return_value)


def test_gadget_cleanup_does_not_touch_preexisting_gadget(monkeypatch):
    from modules.badusb.usb_gadget import USBGadgetController
    device = USBGadgetController()
    rmdir = Mock()
    monkeypatch.setattr('os.rmdir', rmdir)
    assert device.cleanup()
    rmdir.assert_not_called()


def test_gadget_cleanup_removes_configfs_dirs_not_attribute_files(monkeypatch):
    from modules.badusb.usb_gadget import USBGadgetController
    device = USBGadgetController()
    device._owned = True
    device.enabled = True
    device._write_file = Mock()
    monkeypatch.setattr('os.path.exists', lambda _: True)
    monkeypatch.setattr('os.path.islink', lambda _: True)
    unlink, rmdir = Mock(), Mock()
    monkeypatch.setattr('os.unlink', unlink)
    monkeypatch.setattr('os.rmdir', rmdir)
    assert device.cleanup()
    device._write_file.assert_called_once_with(device.gadget_path + '/UDC', '')
    unlink.assert_called_once_with(device.gadget_path + '/configs/c.1/hid.usb0')
    assert rmdir.call_count == 5
    assert not device.enabled and not device._owned
    assert device.cleanup()  # no repeated deletion
    assert rmdir.call_count == 5


def test_failed_gadget_setup_attempts_owned_cleanup(monkeypatch):
    from modules.badusb.usb_gadget import USBGadgetController
    device = USBGadgetController()
    monkeypatch.setattr('os.path.exists', lambda _: True)
    monkeypatch.setattr('os.makedirs', Mock())
    device._write_file = Mock(side_effect=OSError('configfs write failed'))
    device.cleanup = Mock(return_value=True)
    assert not device.setup_gadget()
    assert device._owned
    device.cleanup.assert_called_once()


def test_gadget_setup_refuses_existing_directory(monkeypatch):
    from modules.badusb.usb_gadget import USBGadgetController
    device = USBGadgetController()
    monkeypatch.setattr('os.path.exists', lambda _: True)
    monkeypatch.setattr('os.makedirs', Mock(side_effect=FileExistsError))
    device._write_file = Mock()
    assert not device.setup_gadget()
    assert not device._owned
    device._write_file.assert_not_called()


@pytest.mark.parametrize('kind,cs,requested,expected', [
    ('nfc', 2, 4_000_000, 4_000_000),
    ('subghz', 0, 8_000_000, 6_500_000),
    ('nrf24', 1, 2_000_000, 2_000_000),
])
def test_spi_clients_set_device_clock_on_open(monkeypatch, tmp_path, kind, cs, requested, expected):
    from functools import partial
    from core.spi_clock import device_clock

    node = tmp_path / f'class/spidev/spidev7.{cs}/device/of_node'
    node.mkdir(parents=True)
    for key in ('spi-max-frequency', 'armbian,spi-clock-request-hz'):
        (node / key).write_bytes(requested.to_bytes(4, 'big'))
    spi = Mock()
    spidev = SimpleNamespace(SpiDev=lambda: spi)
    monkeypatch.setitem(sys.modules, 'spidev', spidev)
    filename = {'nfc': 'pn532_driver', 'subghz': 'cc1101_driver', 'nrf24': 'nrf24_driver'}[kind]
    module = importlib.import_module(f'modules.{kind}.{filename}')
    monkeypatch.setattr(module, 'spidev', spidev, raising=False)
    monkeypatch.setattr(module, 'SPI_AVAILABLE', True, raising=False)
    monkeypatch.setitem(sys.modules, 'wiringpi_zero2w', Mock())
    monkeypatch.setattr(module, 'device_clock', partial(device_clock, sysfs=tmp_path))
    if kind == 'nfc':
        device = module.PN532(spi_bus=7, spi_device=cs)
    elif kind == 'nrf24':
        monkeypatch.setattr(module.NRF24Spectrum, 'init_radio', lambda self: None)
        device = module.NRF24Spectrum(spi_bus=7, spi_device=cs)
    else:
        device = module.CC1101(spi_bus=7, spi_device=cs)
        monkeypatch.setattr(device, 'reset', Mock(side_effect=OSError('stop after SPI setup')))
        assert not device.initialize()
    try:
        spi.open.assert_called_once_with(7, cs)
        assert spi.max_speed_hz == expected
        spi.xfer2.assert_not_called()
    finally:
        device.close()


def test_unconfigured_header_lines_need_no_gpio_backend(monkeypatch):
    from modules.nfc import pn532_driver as pn
    from modules.subghz import cc1101_driver as cc

    monkeypatch.setitem(sys.modules, 'wiringpi_zero2w', None)
    spi = Mock()
    for module in (cc, pn):
        monkeypatch.setattr(module, 'spidev', SimpleNamespace(SpiDev=lambda: spi), raising=False)
        monkeypatch.setattr(module, 'SPI_AVAILABLE', True)
    radio = cc.CC1101()
    spi.xfer2.side_effect = lambda cmd: [0, 20] if cmd == [0xf1, 0] else [0]*len(cmd)
    assert radio.initialize() and radio.gdo_levels() == {}
    radio.close()
    reader = pn.PN532()
    assert reader.spi is spi
    reader.close()
    assert spi.close.call_count == 2


@pytest.mark.parametrize("kind", ["subghz", "nrf24", "nfc"])
def test_missing_binding_with_configured_pin_fails_before_spi(monkeypatch, kind):
    from modules.nfc import pn532_driver as pn
    from modules.nrf24 import nrf24_driver as nrf
    from modules.subghz import cc1101_driver as cc

    monkeypatch.setitem(sys.modules, "wiringpi_zero2w", None)
    transport = Mock()
    for module in (cc, pn, nrf):
        monkeypatch.setattr(module, "spidev", transport, raising=False)
        if hasattr(module, "SPI_AVAILABLE"):
            monkeypatch.setattr(module, "SPI_AVAILABLE", True)
    if kind == "subghz":
        assert not cc.CC1101(gdo0_pin=29).initialize()
    else:
        with pytest.raises(RuntimeError, match="wiringpi-zero2w"):
            if kind == "nrf24":
                nrf.NRF24Spectrum(ce_pin=18)
            else:
                pn.PN532(reset_pin=16)
    transport.SpiDev.assert_not_called()
