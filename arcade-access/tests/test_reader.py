import sys
import threading
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcaccess.reader import open_reader, run_reader


class Stop:
    def __init__(self):
        self.stopped = False
        self.waits = []

    def is_set(self):
        return self.stopped

    def wait(self, seconds):
        self.waits.append(seconds)
        return self.stopped


class ReaderTests(unittest.TestCase):
    def policy(self):
        return types.SimpleNamespace(lock=threading.RLock(), reader={}, scan=Mock())

    def test_usb_opens_explicit_stable_port_without_gpio_and_closes_it(self):
        serial = MagicMock()
        uart = Mock()
        device = '/dev/serial/by-id/usb-example-reader-if00'
        modules = {'serial': serial, 'adafruit_pn532': types.ModuleType('adafruit_pn532'),
                   'adafruit_pn532.uart': uart, 'board': None, 'busio': None, 'digitalio': None}
        with patch.dict(sys.modules, modules):
            with open_reader({'transport': 'uart', 'device': device}) as (reader, message):
                self.assertIs(reader, uart.PN532_UART.return_value)
                self.assertIn('USB serial', message)
                serial.Serial.assert_called_once_with(device, baudrate=115200, timeout=.3,
                                                       write_timeout=1, exclusive=True)
                uart.PN532_UART.assert_called_once_with(serial.Serial.return_value.__enter__.return_value, debug=False)
            serial.Serial.return_value.__exit__.assert_called_once()

    def test_existing_spi_configuration_retains_its_original_pins(self):
        board, busio, digitalio, spi_driver = (MagicMock() for _ in range(4))
        modules = {'board': board, 'busio': busio, 'digitalio': digitalio,
                   'adafruit_pn532': types.ModuleType('adafruit_pn532'),
                   'adafruit_pn532.spi': spi_driver, 'serial': None}
        with patch.dict(sys.modules, modules):
            with open_reader({}) as (reader, message):
                self.assertIs(reader, spi_driver.PN532_SPI.return_value)
                self.assertIn('SPI', message)
                busio.SPI.assert_called_once_with(board.SCK, board.MOSI, board.MISO)
                digitalio.DigitalInOut.assert_called_once_with(board.D5)

    def test_missing_port_and_unknown_transport_cannot_guess_another_device(self):
        for config in ({'transport': 'uart'}, {'transport': 'uart', 'device': 'COM3'},
                       {'transport': 'keyboard'}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                with open_reader(config):
                    self.fail('Invalid reader configuration must not open hardware')

    def test_absent_device_recovers_and_reads_without_changing_policy(self):
        stop, policy = Stop(), self.policy()
        device = Mock(firmware_version=(0x32, 1, 6, 7))
        attempts = []
        @contextmanager
        def connect(config):
            attempts.append(config)
            if len(attempts) == 1:
                raise OSError('USB reader unplugged')
            self.assertFalse(policy.reader['ready'])
            yield device, 'PN532 connected over USB serial'
        def read(**kwargs):
            stop.stopped = True
            self.assertTrue(policy.reader['ready'])
            return b'\x01\xab\x02\xff'
        device.read_passive_target.side_effect = read
        config = {'transport': 'uart', 'device': '/dev/serial/by-id/usb-example-reader-if00'}
        with patch('arcaccess.reader.open_reader', connect):
            run_reader(policy, config, stop)
        self.assertEqual(attempts, [config, config])
        self.assertIn(5, stop.waits)
        policy.scan.assert_called_once_with('01AB02FF')
        device.SAM_configuration.assert_called_once()

    def test_replug_with_held_card_does_not_trigger_a_second_scan(self):
        stop, policy = Stop(), self.policy()
        device = Mock(firmware_version=(0x32, 1, 6, 7))
        reads = []
        def read(**kwargs):
            reads.append(1)
            if len(reads) == 2:
                raise OSError('Reader disconnected')
            if len(reads) == 3:
                stop.stopped = True
            return b'\x12\x34\x56\x78'
        device.read_passive_target.side_effect = read
        @contextmanager
        def connect(config):
            yield device, 'PN532 connected over USB serial'
        with patch('arcaccess.reader.open_reader', connect):
            run_reader(policy, {'transport': 'uart'}, stop)
        policy.scan.assert_called_once_with('12345678')
        self.assertEqual(device.SAM_configuration.call_count, 2)
        self.assertTrue(policy.reader['ready'])

    def test_bad_firmware_is_not_reported_ready_and_never_scans(self):
        stop, policy = Stop(), self.policy()
        policy.reader['firmware'] = [0x32, 1, 6, 7]
        device = Mock(firmware_version=(0, 0, 0, 0))
        @contextmanager
        def connect(config):
            try:
                yield device, 'unexpected device'
            finally:
                stop.stopped = True
        with patch('arcaccess.reader.open_reader', connect):
            run_reader(policy, {}, stop)
        self.assertFalse(policy.reader['ready'])
        self.assertNotIn('firmware', policy.reader)
        policy.scan.assert_not_called()
        device.SAM_configuration.assert_not_called()


if __name__ == '__main__':
    unittest.main()
