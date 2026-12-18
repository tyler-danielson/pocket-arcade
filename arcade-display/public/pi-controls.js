const ACTIONS = [
  ['start', 'Start', 'Player 1', 'primary'],
  ['select', 'Select / Coin', 'Player 1', 'primary'],
  ['pause', 'Pause', 'Pause / resume'],
  ['save', 'Save state', 'Create a save state', 'primary'],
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
};
const QUICK_LABELS = { start: 'Start', pause: 'Pause', save: 'Save', load: 'Load', exit: 'Arcade Menu' };

export function createControls() {
  const $ = id => document.getElementById(id);
  const buttons = new Map();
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
  function showMessage(text, type = '') {
    message = text; messageType = type; messageUntil = Date.now() + 5500;
    render();
  }
  function render() {
    const game = state?.mode === 'game' ? state.game : null;
    const sameGame = !!game && game.system === status?.game?.system && game.rom === status?.game?.rom;
    const ready = connected && sameGame && status?.available && Date.now() - statusAt < 6000 && !sending;
    $('controls-title').textContent = game?.name || 'Choose a game on the main screen';
    for (const [action, copies] of buttons) {
      for (const button of copies) {
        button.disabled = !ready || !status.actions.includes(action);
        if (action === 'pause') {
          const label = status?.paused ? 'Resume' : 'Pause';
          button.querySelector('strong').textContent = label;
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
    if (sending || !connected || session !== status?.session) return;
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
  function addButton(action, label, hint, style, quick = false) {
    const button = document.createElement('button');
    button.type = 'button'; button.disabled = true;
    button.className = quick ? `quick-control ${style}` : `control-key ${style}`;
    button.dataset.action = action;
    const title = document.createElement('strong'); title.textContent = quick ? QUICK_LABELS[action] : label;
    button.append(title);
    if (quick) {
      button.id = `quick-${action}`;
      button.setAttribute('aria-label', action === 'start' ? 'Player 1 Start' : label);
      button.title = `${label} — ${hint}`;
    } else {
      const detail = document.createElement('small'); detail.textContent = hint;
      button.append(detail);
    }
    button.addEventListener('click', () => {
      if (button.disabled || !status?.session) return;
      const session = status.session;
      if (CONFIRMATIONS[action]) {
        const [title, description, go] = CONFIRMATIONS[action];
        confirmation = { action, session };
        $('confirm-title').textContent = title;
        $('confirm-description').textContent = action === 'exit'
          ? `Exit ${state?.game?.name || 'the current game'} and return to Batocera. Unsaved progress may be lost.`
          : description;
        $('confirm-go').textContent = go;
        $('control-confirm').showModal();
        $('confirm-cancel').focus();
      } else send(action, session);
    });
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
