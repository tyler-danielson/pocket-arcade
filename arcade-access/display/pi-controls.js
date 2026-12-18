const ACTIONS = [
  ['start', 'Start', 'Player 1', 'primary'],
  ['select', 'Select / Coin', 'Player 1', 'primary'],
  ['pause', 'Pause', 'Game playback'],
  ['save', 'Save state', 'Save to the current slot', 'primary'],
  ['load', 'Load state', 'Load the current slot'],
  ['menu', 'Emulator menu', 'Open / close quick menu'],
  ['slot_previous', 'Save slot −', 'Number appears on main screen'],
  ['slot_next', 'Save slot +', 'Number appears on main screen'],
  ['screenshot', 'Screenshot', 'Capture the game'],
  ['mute', 'Mute', 'Sound on / off'],
  ['reset', 'Restart game', 'Start over', 'caution'],
  ['exit', 'Arcade Menu', 'Exit to game selection', 'caution'],
];
const CONFIRMATIONS = {
  load: ['Load save state?', 'Replace your current progress with the save in the selected slot.', 'Load state'],
  reset: ['Restart this game?', 'Unsaved progress will be lost. The game will start over.', 'Restart game'],
  exit: ['Return to arcade menu?', 'Exit the current game and return to Batocera. Unsaved progress may be lost.', 'Exit to menu'],
  eject_disc: ['Change disc tray?', 'Open or close the virtual disc tray for this game.', 'Change tray'],
};
const QUICK_LABELS = { start: 'Start', pause: 'Pause', save: 'Save', load: 'Load', exit: 'Arcade Menu' };
// Saved marquee IDs describe actions. The original key captions can differ
// from the bindings of the emulator actually running on the cabinet.
const HOTKEYS = {
  exit: 'exit', menu: 'menu', save: 'save', load: 'load', slotdown: 'slot_previous', slotup: 'slot_next',
  shot: 'screenshot', rewind: 'rewind', ff: 'fast_forward', pause: 'pause', frame: 'frame_advance',
  eject: 'eject_disc', reset: 'reset', fps: 'fps', translate: 'translate', mute: 'mute',
  start: 'start', select: 'select',
};
const SYMBOLS = {
  start: 'M6 4 19 12 6 20Z',
  select: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 8v8M8 12h8',
  mute: 'M3 9h4l5-4v14l-5-4H3zM16 10l5 5m0-5-5 5',
  exit: 'M10 4H4v16h6 M9 12h12m-5-5 5 5-5 5',
  menu: 'M4 6h16M4 12h16M4 18h16',
  save: 'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
  load: 'M12 16V4m-5 5 5-5 5 5 M4 15v5h16v-5',
  slot_previous: 'M5 12h14', slot_next: 'M5 12h14M12 5v14',
  screenshot: 'M3 7h5l2-3h4l2 3h5v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  rewind: 'M11 5 2 12l9 7zM21 5l-9 7 9 7z',
  fast_forward: 'M3 5l9 7-9 7zM13 5l9 7-9 7z',
  pause: 'M8 5v14M16 5v14', resume: 'M6 4l13 8-13 8z',
  frame_advance: 'M5 5l10 7-10 7zM19 5v14',
  eject_disc: 'M4 14l8-10 8 10zM4 19h16',
  reset: 'M4 10a8 8 0 1 1 1 7M4 4v6h6',
};

export function createControls(settings = () => ({})) {
  const $ = id => document.getElementById(id);
  const buttons = new Map();
  const panels = new Map();
  let state = null;
  let connected = false;
  let visible = false;
  let status = null;
  let statusAt = 0;
  let generation = 0;
  let fetching = false;
  let sending = false;
  let confirmation = null;
  let message = '';
  let messageType = '';
  let messageUntil = 0;

  function gameKey(snapshot) {
    return snapshot?.mode === 'game' && snapshot.game ? JSON.stringify([snapshot.game.system, snapshot.game.rom]) : '';
  }
  function isPlaying(target) {
    return state?.mode === 'game' && !!state.game && !!target &&
      state.game.system === target.system && state.game.rom === target.rom;
  }
  function showMessage(text, type = '') {
    message = text; messageType = type; messageUntil = Date.now() + 5500;
    render();
  }
  function ready() {
    return connected && isPlaying(status?.game) && status.available && !!status.session && Date.now() - statusAt < 6000;
  }

  function setHotkeys(panel, target, items) {
    const list = panel.querySelector('.gi-keys');
    list.replaceChildren();
    panels.delete(panel);
    if (!target) return;
    const rows = items.filter(item => item?.key && item.label).map(item => {
      const button = document.createElement('button');
      button.type = 'button';
      button.disabled = true;
      const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      const path = document.createElementNS(icon.namespaceURI, 'path');
      icon.setAttribute('viewBox', '0 0 24 24');
      icon.setAttribute('aria-hidden', 'true');
      icon.append(path);
      const text = document.createElement('span');
      button.append(icon, text);
      button.onclick = () => {
        if (!button.disabled && isPlaying(target)) requestAction(button.dataset.action);
      };
      list.append(button);
      return { item, button, text, path };
    });
    list.scrollTop = 0;
    panels.set(panel, { target, rows, hint: panel.querySelector('.gi-hint') });
    render();
  }

  function renderHotkeys({ target, rows, hint }, available) {
    const playing = isPlaying(target);
    let usable = 0;
    for (const { item, button, text, path } of rows) {
      const key = String(item.key).trim().toLowerCase();
      const action = Object.hasOwn(HOTKEYS, item.id) ? HOTKEYS[item.id] :
        Object.hasOwn(status?.bindings || {}, key) ? status.bindings[key] : '';
      const supported = playing && available && status.actions.includes(action);
      if (supported) usable++;
      button.hidden = !!(playing && available && !supported);
      button.disabled = !supported || sending;
      const resume = action === 'pause' && playing && status?.paused;
      const label = resume ? 'Resume' : action === 'pause' && supported && status.paused == null ? 'Pause / resume' : item.label;
      if (text.textContent !== label || button.dataset.action !== (action || '')) {
        text.textContent = label;
        button.dataset.action = action || '';
        path.setAttribute('d', SYMBOLS[resume ? 'resume' : action] || 'M5 12h14m-6-6 6 6-6 6');
      }
    }
    const note = !rows.length ? 'No hotkeys assigned' : !playing ? 'Available during play' : !connected ? 'Reconnecting…' :
      !available ? 'Waiting for game…' : usable ? '' : 'No shortcuts for this game';
    if (hint.textContent !== note) hint.textContent = note;
    hint.hidden = !note;
  }

  function render() {
    const game = state?.mode === 'game' ? state.game : null;
    const available = ready();
    for (const panel of panels.values()) renderHotkeys(panel, available);
    $('controls-title').textContent = game?.name || 'Choose a game on the main screen';
    for (const [action, copies] of buttons) {
      for (const button of copies) {
        button.disabled = !available || sending || !status.actions.includes(action);
        if (action === 'pause') {
          const label = status?.paused ? 'Resume' : available && status.paused == null && !button.id ? 'Pause / resume' : 'Pause';
          button.querySelector('strong').textContent = label;
          button.querySelector('path').setAttribute('d', status?.paused ? SYMBOLS.resume : SYMBOLS.pause);
          button.setAttribute('aria-label', label);
        }
      }
    }
    const feedback = Date.now() < messageUntil;
    $('control-status').textContent = !connected ? 'Reconnecting — controls temporarily unavailable' : sending ? 'Sending…' : feedback ? message : status?.message || 'Checking emulator controls…';
    $('control-status').className = feedback ? messageType : '';
    $('controls-grid').setAttribute('aria-busy', String(sending));
    $('quick-controls').setAttribute('aria-busy', String(sending));
    $('quick-feedback').textContent = $('control-status').textContent;
    $('quick-feedback').className = feedback ? messageType : '';
    $('quick-feedback').hidden = !$('controls').hidden || (!sending && !feedback);
  }
  async function refresh() {
    if (!visible || !connected || fetching || sending) return;
    const atGeneration = generation;
    fetching = true;
    try {
      const response = await fetch('/touch-controls', { signal: AbortSignal.timeout(2500), cache: 'no-store' });
      const data = await response.json();
      if (!response.ok || !data.ok || !Array.isArray(data.actions)) throw new Error();
      if (atGeneration === generation) {
        if (confirmation && confirmation.session !== data.session) {
          confirmation = null;
          $('control-confirm').close();
        }
        status = data; statusAt = Date.now();
      }
    } catch {
      if (atGeneration === generation) status = { available: false, actions: [], message: 'Controls unavailable — trying again…' };
    } finally { fetching = false; render(); }
  }
  async function send(action, session, confirmed = false) {
    if (sending || !ready() || !status.actions.includes(action) || session !== status.session) return;
    const atGeneration = generation;
    sending = true;
    render();
    try {
      const response = await fetch('/touch-controls', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Arcade-Control': '1' },
        body: JSON.stringify({ action, session, confirmed }), signal: AbortSignal.timeout(4000),
      });
      const result = await response.json();
      if (atGeneration === generation) showMessage(result.message || 'Command unavailable', result.ok ? 'success' : 'error');
    } catch {
      if (atGeneration === generation) showMessage('No reply — check the main screen before trying again', 'error');
    } finally {
      // Never retry an action automatically: it may already have taken effect.
      await new Promise(resolve => setTimeout(resolve, 350));
      sending = false;
      render();
      refresh();
    }
  }
  function requestAction(action) {
    if (sending || !ready() || !status.actions.includes(action) || confirmation) return;
    const session = status.session;
    if (action === 'exit' && settings().confirm_exit === false) return send(action, session, true);
    if (!Object.hasOwn(CONFIRMATIONS, action)) return send(action, session);
    const [title, description, go] = CONFIRMATIONS[action];
    confirmation = { action, session };
    $('confirm-title').textContent = title;
    $('confirm-description').textContent = action === 'exit'
      ? `Exit ${state?.game?.name || 'the current game'} and return to Batocera. Unsaved progress may be lost.`
      : description;
    $('confirm-go').textContent = go;
    $('control-confirm').showModal();
    $('confirm-cancel').focus();
  }
  function addButton(action, label, hint, style, quick = false) {
    const button = document.createElement('button');
    button.type = 'button'; button.disabled = true;
    button.className = quick ? `quick-control ${style}` : `control-key ${style}`;
    button.dataset.action = action;
    const title = document.createElement('strong'); title.textContent = quick ? QUICK_LABELS[action] : label;
    const icon = document.createElementNS('http://www.w3.org/2000/svg','svg');
    icon.setAttribute('class','ui-icon');
    icon.setAttribute('viewBox','0 0 24 24');
    icon.setAttribute('aria-hidden','true');
    const path = document.createElementNS(icon.namespaceURI,'path');
    path.setAttribute('d', SYMBOLS[action]);
    icon.append(path);
    button.append(icon,title);
    if (quick) {
      button.id = `quick-${action}`;
      button.setAttribute('aria-label', action === 'start' ? 'Player 1 Start' : label);
      button.title = `${label} — ${hint}`;
    } else {
      const detail = document.createElement('small'); detail.textContent = hint;
      button.append(detail);
    }
    button.addEventListener('click', () => requestAction(action));
    if (!buttons.has(action)) buttons.set(action, []);
    buttons.get(action).push(button);
    $(quick ? (action === 'exit' ? 'menu-control' : 'quick-controls') : 'controls-grid').append(button);
  }
  for (const [action, label, hint, style = ''] of ACTIONS) {
    addButton(action, label, hint, style);
    if (Object.hasOwn(QUICK_LABELS, action)) addButton(action, label, hint, style, true);
  }
  $('confirm-cancel').addEventListener('click', () => { confirmation = null; $('control-confirm').close(); });
  $('control-confirm').addEventListener('cancel', () => { confirmation = null; });
  $('confirm-go').addEventListener('click', () => {
    const next = confirmation;
    confirmation = null;
    $('control-confirm').close();
    if (next) send(next.action, next.session, true);
  });
  setInterval(() => { if (visible) { render(); refresh(); } }, 1500);
  render();
  return {
    setHotkeys,
    update(next, online) {
      if (gameKey(next) !== gameKey(state) || online !== connected) {
        generation++; status = null; messageUntil = 0; confirmation = null;
        $('control-confirm').close();
      }
      state = next; connected = online;
      render(); refresh();
    },
    setVisible(value) { visible = value; render(); refresh(); },
  };
}
