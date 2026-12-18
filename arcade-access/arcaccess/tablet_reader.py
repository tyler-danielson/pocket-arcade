"""Optional paired reader. The web API never accepts a card UID or a profile choice."""
import hmac
import re
import secrets
import threading
import time

from .common import RateLimit


class TabletReader:
    def __init__(self, directory, clock=time.monotonic):
        self.key_file = directory / 'tablet-reader.key'
        self.clock = clock
        self.limit = RateLimit(count=30, clock=clock)
        self.lock = threading.Lock()
        self.pending = {}

    def _key(self):
        try:
            text = self.key_file.read_text('ascii').strip()
            if re.fullmatch('[a-fA-F0-9]{32}', text):
                return bytes.fromhex(text)
        except (OSError, UnicodeError):
            pass
        raise ValueError('Tablet reader is not paired.')

    @staticmethod
    def _mac(key, value):
        return hmac.digest(key, value.encode('ascii'), 'sha256').hex()

    def begin(self, session):
        self.limit.attempt('reader')
        key = self._key()
        nonce = secrets.token_hex(24)
        with self.lock:
            now = self.clock()
            self.pending = {s:v for s,v in self.pending.items() if v[1] > now}
            self.pending[session] = (nonce, now + 8)
        return {'nonce':nonce, 'server':self._mac(key, 'server/' + nonce)}

    def present(self, session, data, policy):
        with self.lock:
            pending = self.pending.pop(session, None)
        if (not pending or pending[1] <= self.clock() or set(data) != {'nonce','proof'}
                or data['nonce'] != pending[0] or not isinstance(data['proof'], str)
                or not re.fullmatch('[0-9a-f]{64}', data['proof'])):
            raise ValueError('Tap again to start a new read.')
        key = self._key()
        prefix = 'card/' + pending[0] + '/'
        with policy.lock:
            if (not policy.enabled() or not policy.connected or policy.closing
                    or (policy.enrollment and policy.enrollment['expires'] > policy.clock())):
                raise ValueError('Tablet scans are unavailable right now.')
            matched = None
            for card in policy.store.cards():
                value = self._mac(key, prefix + card['uid'])
                if hmac.compare_digest(value, data['proof']) and card['enabled']:
                    matched = card['uid']
            if matched is None:
                policy.store.audit('tablet_card_rejected')
                return False
            return policy.scan(matched, physical=False, session=session)
