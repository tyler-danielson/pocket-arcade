"""Loaded by the existing companion; preserve all loopback automation."""
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def canonical_event(query, root=Path('/userdata/system/arcade-access/active')):
    system=(query.get('system') or [''])[0]
    rom=(query.get('rom') or [''])[0]
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',system) or Path(rom).name != rom:
        return query
    link=root/system/rom
    if link.is_symlink():
        original=link.resolve()
        return {**query,'rom':[original.name]}
    return query


def guarded(base):
    class Guarded(base):
        def _event_start(self,query):
            return super()._event_start(canonical_event(query))

        def _event_select(self,query):
            return super()._event_select(canonical_event(query))

        def _access_denied(self):
            if self.client_address[0] in ('127.0.0.1','::1'):
                return False
            try:
                enabled = json.loads(Path('/userdata/system/arcade-access/config.json').read_text()).get('enabled',False)
            except (OSError,ValueError):
                enabled = True
            if enabled:
                self.close_connection = True
                self._json(403,{'ok':False,'message':'Use the Pi touchscreen or authenticated admin panel.'})
            return enabled

        def _route_get(self):
            if urlsplit(self.path).path.startswith('/event/') and self._access_denied():
                return
            return super()._route_get()

        def _route_post(self):
            if not self._access_denied():
                return super()._route_post()

        def do_PUT(self):
            if not self._access_denied():
                return super().do_PUT()

        def do_DELETE(self):
            if not self._access_denied():
                return super().do_DELETE()
    return Guarded
