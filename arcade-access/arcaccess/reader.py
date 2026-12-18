import threading
import time
from contextlib import contextmanager


class Debounce:
    """A held card fires once. Removal must last at least 700 ms."""
    def __init__(self, callback, clock=time.monotonic):
        self.callback, self.clock = callback, clock
        self.held = None
        self.last_seen = 0

    def feed(self, uid):
        now = self.clock()
        if uid is None:
            if now-self.last_seen >= .7:
                self.held = None
            return
        self.last_seen = now
        if uid != self.held:
            self.held = uid
            self.callback(uid)


@contextmanager
def open_reader(config):
    """Open only the configured NFC transport; UART never initializes GPIO/SPI."""
    transport = config.get('transport', 'spi')
    if transport == 'uart':
        device = config.get('device')
        if not isinstance(device, str) or not device.startswith('/dev/'):
            raise ValueError('USB NFC requires a configured /dev/serial/by-id/ device')
        import serial
        from adafruit_pn532.uart import PN532_UART
        with serial.Serial(device, baudrate=115200, timeout=.3,
                           write_timeout=1, exclusive=True) as port:
            yield PN532_UART(port, debug=False), 'PN532 connected over USB serial'
    elif transport == 'spi':
        import board
        import busio
        import digitalio
        from adafruit_pn532.spi import PN532_SPI
        with busio.SPI(board.SCK, board.MOSI, board.MISO) as spi, digitalio.DigitalInOut(board.D5) as cs:
            yield PN532_SPI(spi, cs, debug=False), 'PN532 connected over SPI'
    else:
        raise ValueError('Unsupported NFC transport; choose uart or spi')


def run_reader(policy, config=None, stop=None):
    stop = stop or threading.Event()
    debounce = Debounce(policy.scan)
    while not stop.is_set():
        try:
            with open_reader(config or {}) as (pn532, message):
                firmware = tuple(pn532.firmware_version)
                if len(firmware) != 4 or firmware[0] != 0x32:
                    raise ValueError('The configured device did not identify as a PN532')
                pn532.SAM_configuration()
                with policy.lock:
                    policy.reader.update(ready=True, message=message, firmware=list(firmware))
                while not stop.is_set():
                    uid = pn532.read_passive_target(timeout=.2)
                    debounce.feed(bytes(uid).hex().upper() if uid is not None else None)
                    stop.wait(.05)
        except Exception as error:
            with policy.lock:
                policy.reader.update(ready=False, message='Reader not connected: ' + str(error)[:160])
                policy.reader.pop('firmware', None)
            # Keep held-card state across reconnects so a cable replug cannot
            # turn a still-present profile card into a second (locking) scan.
            stop.wait(5)


def start_reader(policy, config=None):
    thread = threading.Thread(target=run_reader, args=(policy, config), name='pn532', daemon=True)
    thread.start()
    return thread
