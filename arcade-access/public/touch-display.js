/* Physical Pi panel only: sleep its backlight, then consume the waking gesture. */
(() => {
  if (!['127.0.0.1', 'localhost', '[::1]', '::1'].includes(location.hostname)) return;
  const IDLE = 30000, HEARTBEAT = 1000, CLICK_GUARD = 250;
  const shield = document.createElement('div');
  shield.id = 'touch-display-shield';
  shield.hidden = true;
  shield.setAttribute('popover', 'manual');
  shield.setAttribute('aria-hidden', 'true');
  document.body.append(shield);

  let enabled = false, desiredAwake = true, asleep = false, waking = false;
  let lastTouch = Date.now(), guardUntil = 0, sending = false, nextRequest = 0, leaving = false;
  const contacts = new Set();
  const pointerEvents = 'PointerEvent' in window;
  // With attract mode enabled the panel dims itself and needs a live backlight.
  // Keep the physical display's original sleep and wake guard when disabled.
  let slideshow = false;
  window.addEventListener('arcade-panel-state', event => {
    const next = !!event.detail?.settings?.attract_seconds;
    if (next && !slideshow && asleep) {
      asleep = false;
      desiredAwake = true;
      paint();
      void send(true);
    }
    slideshow = next;
  });
  // Main-screen movement wakes the companion without synthesizing a touchscreen click.
  window.addEventListener('arcade-activity', () => {
    lastTouch = Date.now();
    desiredAwake = true;
    asleep = false;
    if (!contacts.size) { waking = false; guardUntil = 0; }
    paint();
    void send(true);
  });

  function paint() {
    const shown = asleep || waking;
    document.documentElement.dataset.touchDisplayAsleep = String(asleep);
    shield.dataset.waking = String(!asleep);
    if (shown && shield.hidden) {
      shield.hidden = false;
      // A manual popover covers existing modal dialogs without taking focus.
      // Capture listeners and the CSS fallback still protect older browsers.
      try { shield.showPopover?.(); } catch {}
    } else if (!shown && !shield.hidden) {
      try { shield.hidePopover?.(); } catch {}
      shield.hidden = true;
    }
  }

  function failAwake() {
    enabled = false;
    desiredAwake = true;
    asleep = false;
    lastTouch = Date.now();
    paint();
  }

  async function send(force = false) {
    if (leaving || sending || (!force && Date.now() < nextRequest)) return;
    const command = desiredAwake;
    sending = true;
    try {
      const response = await fetch('/api/panel/display', {
        method: 'POST', cache: 'no-store',
        headers: {'Content-Type': 'application/json', 'X-Arcade-Control': '1'},
        body: JSON.stringify({awake: command}), signal: AbortSignal.timeout(2000),
      });
      const data = await response.json();
      if (!response.ok || !data.ok || typeof data.available !== 'boolean' || typeof data.awake !== 'boolean') {
        throw new Error('Display control unavailable');
      }
      if (!data.available) {
        failAwake();
        nextRequest = Date.now() + IDLE;
      } else {
        if (data.awake !== command) throw new Error('Display state was not applied');
        if (!enabled) lastTouch = Date.now();
        enabled = true;
        nextRequest = Date.now() + HEARTBEAT;
      }
    } catch {
      // The server independently restores brightness if these heartbeats stop.
      failAwake();
      nextRequest = Date.now() + HEARTBEAT;
    } finally {
      sending = false;
      // Serialize requests: an old "off" response cannot win over a new wake.
      if (!leaving && command !== desiredAwake) void send(true);
    }
  }

  function swallow(event) {
    if (event.cancelable !== false) event.preventDefault();
    event.stopImmediatePropagation();
  }

  function contact(event, phase, id) {
    const wasBlocked = asleep || waking;
    const now = Date.now();
    if (phase === 'down') {
      contacts.add(id);
      lastTouch = now;
      if (asleep) {
        asleep = false;
        desiredAwake = true;
        waking = true;
        guardUntil = Infinity;
        paint();
        void send(true);
      }
    } else if (phase === 'up') {
      contacts.delete(id);
      lastTouch = now;
      if (waking && !contacts.size) guardUntil = now + CLICK_GUARD;
    } else if (contacts.has(id)) {
      lastTouch = now;
    }
    if (wasBlocked || asleep || waking) swallow(event);
  }

  const capture = {capture: true, passive: false};
  if (pointerEvents) {
    window.addEventListener('pointerdown', event => contact(event, 'down', event.pointerId), capture);
    window.addEventListener('pointermove', event => contact(event, 'move', event.pointerId), capture);
    for (const type of ['pointerup', 'pointercancel']) {
      window.addEventListener(type, event => contact(event, 'up', event.pointerId), capture);
    }
  } else {
    for (const [type, phase] of [['touchstart', 'down'], ['touchmove', 'move'], ['touchend', 'up'], ['touchcancel', 'up']]) {
      window.addEventListener(type, event => {
        for (const touch of event.changedTouches || []) contact(event, phase, touch.identifier);
      }, capture);
    }
    window.addEventListener('mousedown', event => contact(event, 'down', 'mouse'), capture);
    window.addEventListener('mouseup', event => contact(event, 'up', 'mouse'), capture);
  }
  // Pointer cancellation alone does not suppress every compatibility click.
  for (const type of ['click', 'auxclick', 'dblclick', 'contextmenu', 'mousedown', 'mouseup',
                      'touchstart', 'touchmove', 'touchend', 'touchcancel', 'keydown', 'keyup', 'keypress']) {
    window.addEventListener(type, event => { if (asleep || waking) swallow(event); }, capture);
  }

  function tick() {
    if (leaving) return;
    const now = Date.now();
    if (waking && !contacts.size && now >= guardUntil) {
      waking = false;
      paint();
    }
    if (!slideshow && enabled && !asleep && !waking && !contacts.size && now - lastTouch >= IDLE) {
      asleep = true;
      desiredAwake = false;
      paint(); // Install the black input shield before requesting backlight off.
      void send(true);
    } else {
      void send();
    }
  }
  window.addEventListener('pagehide', () => {
    leaving = true;
    desiredAwake = true;
    // Best effort; the independent five-second server watchdog is the fallback.
    void fetch('/api/panel/display', {method: 'POST', keepalive: true,
      headers: {'Content-Type': 'application/json', 'X-Arcade-Control': '1'},
      body: JSON.stringify({awake: true})}).catch(() => {});
  });
  setInterval(tick, 100);
  void send(true);
})();
