/* The Pi reads the card. Only observe the public reader status for this panel session. */
(() => {
  if (location.pathname !== '/marquee/pi.html' || document.getElementById('tablet-reader')) return;
  const anchor = document.getElementById('access-badge');
  if (!anchor) return;
  const status = document.createElement('span');
  status.id = 'tablet-reader';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-atomic', 'true');
  anchor.before(status);
  const pin = document.getElementById('access-unlock');
  const hint = status.cloneNode(false);
  hint.id = 'tablet-pin-reader';
  if (pin) pin.append(hint);
  let lastScan, until = 0, feedback = '', busy = false, local = '', current;
  const sources = {
    native: 'Tap card on tablet', usb: 'Tap card on reader', waiting: 'Connect USB reader',
    permission: 'Allow USB reader', disabled: 'Turn on NFC', retry: 'Check USB reader',
    multiple: 'Use one reader'
  };
  window.arcadeReaderState = state => {
    if (!Object.prototype.hasOwnProperty.call(sources,state) || local === state) return;
    local = state;
    if (current) update(current);
  };
  function show(state, text) {
    for (const item of [status, hint]) {
      if (item.dataset.state !== state) item.dataset.state = state;
      if (item.textContent !== text) item.textContent = text;
    }
  }
  function update(panel) {
    current = panel;
    const reader = panel && panel.reader;
    if (local && panel && panel.connected && panel.enabled) {
      show(local === 'native' || local === 'usb' ? 'ready' : 'offline', sources[local]);
      return;
    }
    if (!reader || !panel.connected || !panel.enabled || !reader.ready) {
      lastScan = undefined;
      until = 0;
      show('offline', panel && !panel.enabled ? 'Cards off' :
        panel && panel.connected && reader ? 'Reader offline' : 'Cards offline');
      return;
    }
    const stamp = reader.last_scan || 0;
    if (lastScan !== undefined && stamp > lastScan) {
      feedback = /^Card not recognized|^This (profile|game) is disabled/.test(panel.message)
        ? 'Card declined' : 'Card read';
      until = Date.now() + 2600;
    }
    lastScan = stamp;
    if (Date.now() < until) show(feedback === 'Card read' ? 'read' : 'declined', feedback);
    else show('ready', panel.context || panel.playing ? 'Cards ready' : 'Tap card on reader');
  }
  async function refresh() {
    if (document.hidden || busy) return;
    busy = true;
    const request = new AbortController();
    const timeout = setTimeout(() => request.abort(), 4000);
    try {
      const response = await fetch('/api/panel', {
        credentials: 'same-origin', cache: 'no-store', signal: request.signal
      });
      update(response.ok ? await response.json() : null);
    } catch (_) {
      update(null);
    } finally {
      clearTimeout(timeout);
      busy = false;
    }
  }
  document.addEventListener('visibilitychange', () => {
    lastScan = undefined;
    until = 0;
    refresh();
  });
  show('checking', 'Checking cards…');
  refresh();
  setInterval(refresh, 1500);
})();
