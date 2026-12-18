import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import threading
import time
import urllib.request


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "wb") as handle:
        handle.write(encode(value))
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def game_id(system, relative):
    return hashlib.sha256((system + "\0" + relative).encode()).hexdigest()[:32]


def hash_secret(value):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(value.encode(), salt=salt, n=16384, r=8, p=1)
    return "scrypt$" + salt.hex() + "$" + digest.hex()


def check_secret(value, stored):
    try:
        kind, salt, digest = stored.split("$")
        return kind == "scrypt" and hmac.compare_digest(
            hashlib.scrypt(str(value).encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex(), digest)
    except (ValueError, TypeError):
        return False


class RateLimit:
    def __init__(self, count=5, window=60, clock=time.monotonic):
        self.count, self.window, self.clock = count, window, clock
        self.entries = {}
        self.lock = threading.Lock()

    def attempt(self, key):
        with self.lock:
            now = self.clock()
            self.entries = {k: [t for t in v if t > now-self.window]
                            for k, v in self.entries.items() if v and v[-1] > now-self.window}
            values = self.entries.setdefault(key, [])
            if len(values) >= self.count:
                raise ValueError("Too many attempts. Wait a minute and try again.")
            values.append(now)


class Signer:
    """Authenticate requests, bound their age, and reject captured-request replays."""
    def __init__(self, key, clock=time.time):
        self.key, self.clock = bytes.fromhex(key), clock
        self.seen = {}
        self.lock = threading.Lock()

    def signature(self, method, path, stamp, nonce, body):
        message = "\n".join((method, path, stamp, nonce, hashlib.sha256(body).hexdigest()))
        return hmac.new(self.key, message.encode(), hashlib.sha256).hexdigest()

    def headers(self, method, path, body):
        stamp, nonce = str(int(self.clock())), secrets.token_hex(16)
        return {"X-Arcade-Time": stamp, "X-Arcade-Nonce": nonce,
                "X-Arcade-Signature": self.signature(method, path, stamp, nonce, body)}

    def verify(self, method, path, body, headers):
        stamp, nonce = headers.get("X-Arcade-Time", ""), headers.get("X-Arcade-Nonce", "")
        try:
            if abs(self.clock()-int(stamp)) > 30 or len(nonce) != 32:
                return False
        except ValueError:
            return False
        if not hmac.compare_digest(self.signature(method, path, stamp, nonce, body),
                                   headers.get("X-Arcade-Signature", "")):
            return False
        with self.lock:
            self.seen = {n:t for n,t in self.seen.items() if t > self.clock()-60}
            if nonce in self.seen:
                return False
            self.seen[nonce] = self.clock()
        return True


class RPC:
    def __init__(self, url, key):
        self.url, self.signer = url.rstrip("/"), Signer(key)

    def call(self, path, data=None, timeout=8):
        body = encode(data if data is not None else {})
        headers = self.signer.headers("POST", path, body)
        headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.url + path, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                result = json.load(reply)
        except urllib.error.HTTPError as error:
            try:
                message = json.load(error).get("message", "Arcade request rejected")
            except (ValueError, OSError):
                message = "Arcade request rejected"
            raise ValueError(message) from None
        if result.get("ok") is False:
            raise ValueError(result.get("message", "Arcade request rejected"))
        return result
