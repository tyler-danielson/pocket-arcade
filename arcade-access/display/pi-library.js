import { createGameInfo, gameOverride } from './pi-game-info.js';

const $ = id => document.getElementById(id);
const endpoint = '/api/panel/library';
const names = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

// Local line drawings also work when Batocera has no artwork for a system.
const icons = {
  cabinet: 'M5 21h14l-1-6 2-3-3-2 2-7H5l2 7-3 2 2 3z M6 6h12 M7 10h10 M5 13h14 M11 17h2',
  handheld: 'M7 2h10a2 2 0 0 1 2 2v14l-4 4H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z M8 5h8v6H8z M8 16h3 M9.5 14.5v3 M14 16h.2 M16 14h.2',
  desktop: 'M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2z M2 13h20 M12 17v4 M7 21h10',
  pad: 'M7 6h10q3 0 4 5l1 6q-1 5-5-1l-1-1H8l-1 1q-4 6-5 1l1-6q1-5 4-5z M6 10.5h4 M8 8.5v4 M15 11.5h.3 M17.5 9.5h.3',
  lock: 'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
  'saved-star': 'm12 2 3 6.4 7 1-5 5 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5-5 7-1z',
};
function icon(kind) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.classList.add(kind);
  path.setAttribute('d', icons[kind]);
  svg.append(path);
  return svg;
}

function systemIcon(system) {
  if (/^(mame|arcade|fbneo|naomi|dice|neogeo|atomiswave)$/.test(system)) return icon('cabinet');
  if (/^(gb|gba|gbc|nds|3ds|psp|psvita|gamegear|switch)$/.test(system)) return icon('handheld');
  if (/^(steam|c64|dos|windows|flatpak|ports|odcommander|pygame|amiga.*)$/.test(system)) return icon('desktop');
  return icon('pad');
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function systemLogo(group) {
  // Reuse the loaded image when returning from a game's console.
  if (group.logo) return group.logo;
  const image = element('img');
  image.alt = '';
  image.loading = 'lazy';
  image.decoding = 'async';
  image.draggable = false;
  image.dataset.system = group.id;
  image.onload = () => { group.logo = image; };
  image.onerror = () => image.replaceWith(systemIcon(group.id));
  image.src = '/syslogo/' + encodeURIComponent(group.id);
  return image;
}

function cover(game) {
  const frame = element('span', '', 'library-cover');
  const fallback = systemIcon(game.system);
  frame.append(fallback);
  if (game.cover) {
    const image = element('img');
    image.alt = '';
    image.loading = 'lazy';
    image.decoding = 'async';
    image.onload = () => fallback.remove();
    image.onerror = () => image.remove();
    image.src = endpoint + '/cover/' + encodeURIComponent(game.id);
    frame.append(image);
  }
  return frame;
}

function gamePath(game) {
  return encodeURIComponent(game.system) + '/' + encodeURIComponent(game.rom);
}

function loadDetailArt(frame, game, media) {
  // Keep the fast tile visible until the larger local artwork has decoded.
  const kind = ['boxart', 'thumbnail', 'image', 'marquee'].find(key => media?.[key]);
  if (!kind) return;
  const image = new Image();
  image.alt = '';
  image.decoding = 'async';
  image.onload = () => frame.replaceChildren(image);
  image.src = '/media/' + kind + '/' + gamePath(game);
}

function count(n) { return n + (n === 1 ? ' game' : ' games'); }

const unavailable = {
  offline: 'Waiting for the arcade to reconnect.',
  playing: 'Return to the arcade menu before starting another game.',
  setup: 'Game access is in setup mode.',
  choosing: 'Finish choosing a player to continue.',
  updating: 'Updating player access…',
  starting: 'A game is starting on the arcade.',
};

export function createLibrary({ done, config, controls }) {
  const grid = $('library-grid'), detail = $('library-detail'), message = $('library-message');
  const back = $('library-back'), heading = $('library-heading'), total = $('library-count');
  const launch = $('library-launch'), status = $('library-status');
  const walk = $('library-walk'), walkLabel = walk.querySelector('span'), launchLabel = launch.querySelector('span');
  let floor = null, trip = null;
  let visible = false, systems = new Map(), access, system, game;
  const lists = $('library-lists'), star = $('library-star');
  let games = [], recent = [], list = null, pendingList = null, featured = null;
  let saving = false;
  function listGroup() {
    if (!list) return systems.get(system);
    if (list === 'recent') return { name: 'Recently played', games: recent };
    return { name: 'Favorites', games: games.filter(item => item.favorite)
      .sort((a, b) => names.compare(a.name, b.name)) };
  }
  function updateLists() {
    for (const button of lists.children) {
      button.disabled = !['ready', 'locked'].includes(access?.status);
      button.title = access?.status === 'locked' ? 'Sign in to a player profile' : '';
    }
  }
  function openList(which) {
    consoleScroll = grid.scrollTop;
    if (access?.status === 'locked') {
      pendingList = which;
      document.dispatchEvent(new CustomEvent('arcade-library-pin', { detail: null }));
    } else if (access?.status === 'ready') {
      list = which;
      showGrid();
    }
  }
  $('library-favorites').onclick = () => openList('favorites');
  $('library-recent').onclick = () => openList('recent');

  function updateStar() {
    star.hidden = access?.status !== 'ready' || !game?.allowed;
    if (star.hidden) return;
    star.disabled = saving;
    star.setAttribute('aria-pressed', String(!!game.favorite));
    star.setAttribute('aria-label', game.favorite ? 'Remove from favorites' : 'Add to favorites');
    star.querySelector('span').textContent = game.favorite ? 'Favorited' : 'Favorite';
  }
  star.onclick = async () => {
    if (saving || access?.status !== 'ready' || !game?.allowed) return;
    const selected = game, version = access.version;
    saving = true;
    error = '';
    updateStar();
    try {
      const response = await fetch(endpoint + '/favorite', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Arcade-Control': '1' },
        body: JSON.stringify({ game: selected.id, version, favorite: !selected.favorite }),
        signal: AbortSignal.timeout(5000),
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.message || 'Couldn’t save favorite.');
      if (access?.version === version) {
        selected.favorite = result.favorite;
        access.collection = result.collection;
        if (!game) showGrid(grid.scrollTop);
      }
    } catch (failure) {
      if (game === selected) error = failure.name === 'Error' ? failure.message : 'Check the connection and try again.';
    } finally {
      saving = false;
      updateLaunch();
    }
  };
  let catalogRequest, detailRequest, sending = false, error = '';
  let consoleScroll = 0, gameScroll = 0;
  let cardTarget = null, headerPin = false;
  const infoButton = $('library-show-info');
  const info = createGameInfo($('library-info'), () => {
    showLayout = false;
    refreshInfo();
    infoButton.focus({ preventScroll: true });
  }, controls);
  let showLayout = null, gameMetadata = null;
  function showInfo() {
    if (!visible || !game?.rom) return false;
    showLayout = true;
    refreshInfo();
    back.focus({ preventScroll: true });
    return true;
  }
  infoButton.onclick = showInfo;

  async function sendCardTarget(target, action) {
    const response = await fetch(endpoint + '/card-target', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Arcade-Control': '1' },
      body: JSON.stringify({ action, key: target.key, game: target.id, version: target.version }),
      keepalive: action === 'clear', signal: AbortSignal.timeout(3500),
    });
    if (!response.ok) throw new Error('Card selection unavailable');
    return (await response.json()).active;
  }

  function clearCardTarget() {
    const previous = cardTarget;
    cardTarget = null;
    if (previous) sendCardTarget(previous, 'clear').catch(() => {});
  }

  // Only a visible game or its own PIN keypad can direct the next tap.
  // The panel heartbeat keeps this short-lived selection alive.
  async function syncCardTarget() {
    if (!visible || !game || document.hidden || headerPin || !['locked', 'ready'].includes(access?.status)) {
      clearCardTarget();
      return;
    }
    if (cardTarget && (cardTarget.id !== game.id || cardTarget.version !== access.version)) clearCardTarget();
    if (!cardTarget) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      const key = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
      cardTarget = { key, id: game.id, version: access.version };
    }
    const target = cardTarget;
    if (target.busy || target.replaced) return;
    target.busy = true;
    try {
      target.active = await sendCardTarget(target, target.sent ? 'renew' : 'select');
      target.sent = true;
      target.replaced = !target.active;
      if (target !== cardTarget && target.active) await sendCardTarget(target, 'clear');
    } catch {
      target.active = false;
    } finally {
      target.busy = false;
      if (target === cardTarget) updateLaunch();
    }
  }
  document.addEventListener('visibilitychange', syncCardTarget);
  window.addEventListener('pagehide', clearCardTarget);

  function showMessage(text, retry = false) {
    info.clear();
    infoButton.hidden = true;
    lists.hidden = star.hidden = true;
    grid.hidden = detail.hidden = back.hidden = true;
    heading.textContent = 'Choose a console';
    total.textContent = '';
    message.firstElementChild.textContent = text;
    $('library-retry').hidden = !retry;
    message.hidden = false;
  }

  async function requestWalk(body) {
    const response = await fetch(endpoint + '/walk', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Arcade-Control': '1' },
      body: JSON.stringify(body), keepalive: !!body.cancel, signal: AbortSignal.timeout(4000),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) throw new Error(data.message || 'Couldn’t reach the arcade floor.');
    return data.walk;
  }

  function leaveWalk() {
    const previous = trip;
    trip = null;
    if (previous?.id && previous.status !== 'arrived') requestWalk({ cancel: previous.id }).catch(() => {});
  }

  function updateFloor(next) {
    const ready = !!(next?.active && next.walkable);
    const changed = ready !== !!(floor?.active && floor.walkable);
    floor = next;
    if (!game) return;
    if (trip?.id && !ready) {
      leaveWalk();
      error = 'Lost contact with the arcade floor.';
    } else if (trip?.id && next.walk?.id === trip.id) {
      trip.seen = true;
      trip.status = next.walk.status;
      if (trip.status === 'failed') error = 'Couldn’t reach this cabinet. Try again or launch here.';
      if (['failed', 'cancelled'].includes(trip.status)) trip = null;
    } else if (trip?.id && (trip.seen || Date.now() - trip.sent > 3000)) {
      // The player walked away, or another selection replaced this one.
      trip = null;
    } else if (!changed) return;
    updateLaunch();
  }

  walk.onclick = async () => {
    if (walk.disabled || sending || !game) return;
    error = '';
    if (trip) {
      leaveWalk();
      updateLaunch();
      return;
    }
    const selected = trip = { status: 'sending' };
    updateLaunch();
    try {
      const order = await requestWalk({ game: game.id, version: access.version });
      if (!order?.id) throw new Error('The arcade floor is unavailable.');
      if (trip !== selected) {
        await requestWalk({ cancel: order.id });
        return;
      }
      Object.assign(trip, { id: order.id, status: order.status, sent: Date.now() });
    } catch (failure) {
      if (trip === selected) {
        trip = null;
        error = failure.name === 'Error' ? failure.message : 'Check the arcade floor before trying again.';
      }
    }
    updateLaunch();
  };

  function updateLaunch() {
    updateStar();
    if (!game) return;
    const locked = access.status === 'locked';
    const allowed = access.status === 'ready' && game.allowed;
    const declined = access.cardDeclined === game.id;
    launch.disabled = sending || (!locked && !allowed);
    const arrived = trip?.status === 'arrived';
    launchLabel.textContent = sending ? 'Launching…' : arrived ? 'Launch' : 'Launch Immediately';
    walk.disabled = sending || trip?.status === 'sending' || !floor?.active || !floor.walkable ||
      !['locked', 'ready'].includes(access.status);
    walk.hidden = arrived;
    walk.classList.toggle('stopping', !!trip);
    walkLabel.textContent = trip ? 'Stop Walking' : 'Walk to Game';
    status.textContent = error || (sending ? 'Starting on the arcade…' : declined ?
      'This card can’t play this game. Try another card or PIN.' : arrived && allowed ?
      'At the cabinet. Press Select on the arcade or tap Launch.' : arrived && locked ?
      'At the cabinet. Tap Launch to enter your PIN or scan a card.' : trip && !arrived ?
      'Player 1 is walking to the cabinet. Move the joystick to take over.' : cardTarget?.active && !locked && !allowed ?
      'Locked for this player. Tap an authorized card to play once.' : cardTarget?.active ?
      (locked ? 'Launch with your PIN or tap a card to play once.' : 'Tap a card to play once. The arcade locks again on exit.') : locked ?
      'Launch with your PIN. The arcade locks again when you exit.' :
      unavailable[access.status] || (allowed ? 'Plays on the arcade.' : 'Locked for this player.'));
    status.classList.toggle('error', Boolean(error || declined));
  }

  function refreshInfo() {
    if (!game || !visible || detail.hidden) return;
    const settings = config(), custom = gameOverride(game, settings);
    const configured = Object.keys(custom).length || settings.systems?.[game.system];
    // Games with saved settings open on their custom marquee. The full
    // catalog description stays available without losing the launch target.
    const useLayout = game.rom && (showLayout ?? configured);
    infoButton.hidden = !!useLayout || !game.rom;
    if (useLayout) {
      info.show(game, gameMetadata, settings, { cover: game.cover && endpoint + '/cover/' + encodeURIComponent(game.id) });
    } else info.clear();
    showFacts(gameMetadata, custom);
  }

  function showFacts(metadata, custom) {
    const info = { ...metadata, ...custom };
    $('library-title').textContent = info.title || info.name || game.name;
    const fields = [['Players', info.players], ['Genre', info.genre], ['Year', info.year],
      ['Publisher', info.publisher || info.developer], ['Rating', game.age !== 'Unrated' && game.age]];
    const facts = $('library-facts');
    facts.replaceChildren();
    for (const [key, value] of fields) {
      if (!value) continue;
      const item = element('div');
      item.append(element('dt', key), element('dd', String(value)));
      facts.append(item);
    }
    facts.hidden = !facts.childElementCount;
    $('library-description').textContent = info.desc || (metadata === null ? 'Loading details…' :
      facts.hidden ? 'No additional details are available for this game.' : '');
  }

  async function showGame(selected) {
    game = selected;
    lists.hidden = true;
    back.hidden = false;
    heading.textContent = selected.systemName;
    gameScroll = grid.scrollTop;
    grid.hidden = true;
    detail.hidden = false;
    total.textContent = '';
    const frame = cover(game);
    $('library-art').replaceChildren(frame);
    showLayout = gameMetadata = null;
    refreshInfo();
    syncCardTarget();
    updateLaunch();
    detail.querySelector('.library-copy').scrollTop = 0;
    back.focus({ preventScroll: true });
    const request = new AbortController();
    detailRequest = request;
    const timeout = setTimeout(() => request.abort(), 6500);
    let info = {};
    try {
      if (game.rom) {
        const response = await fetch('/meta/' + gamePath(game), { signal: request.signal });
        const data = response.ok && await response.json();
        if (data.ok) info = data;
      }
    } catch { /* An absent scrape or offline PC still leaves the catalog entry usable. */ }
    finally { clearTimeout(timeout); }
    if (request === detailRequest) {
      gameMetadata = info;
      refreshInfo();
      loadDetailArt(frame, selected, info.media);
    }
  }

  function showGrid(scroll = 0, focusId = null) {
    leaveWalk();
    info.clear();
    infoButton.hidden = true;
    clearCardTarget();
    detailRequest?.abort();
    detailRequest = game = null;
    error = '';
    detail.hidden = message.hidden = true;
    grid.hidden = false;
    const group = listGroup();
    back.hidden = !group;
    lists.hidden = !!group;
    star.hidden = true;
    grid.className = group ? 'library-games' + (list ? ' mixed' : '') : 'library-systems';
    heading.textContent = group ? group.name : 'Choose a console';
    const entries = group ? group.games : [...systems.values()];
    total.textContent = group ? count(entries.length) : entries.length + (entries.length === 1 ? ' system' : ' systems');
    updateLists();
    if (list && !entries.length) {
      message.firstElementChild.textContent = list === 'favorites'
        ? 'Open a game and tap Favorite to save it here.'
        : 'Your last 12 games will appear here as you play.';
      $('library-retry').hidden = true;
      grid.hidden = true;
      message.hidden = false;
      heading.focus({ preventScroll: true });
      return;
    }
    const buttons = document.createDocumentFragment();
    let focus;
    for (const item of entries) {
      const button = element('button');
      button.type = 'button';
      if (item.id === focusId) focus = button;
      const name = element('strong', item.name);
      if (group) {
        const art = cover(item);
        if (list) art.append(element('span', item.systemName, 'system-label'));
        button.append(art, name);
        if (item.favorite) button.append(icon('saved-star'));
        if (!item.allowed && access.status !== 'locked') {
          button.classList.add('restricted');
          button.append(icon('lock'));
          button.setAttribute('aria-label', item.name + ', locked');
        }
        button.onclick = () => showGame(item);
      } else {
        const label = element('span');
        const games = count(item.games.length);
        if (item.id === 'nes') name.textContent = 'Nintendo (NES)';
        if (item.id === 'snes') name.textContent = 'Super Nintendo';
        button.setAttribute('aria-label', item.name + ', ' + games);
        label.append(name, element('small', games));
        button.append(systemLogo(item), label);
        button.onclick = () => {
          consoleScroll = grid.scrollTop;
          system = item.id;
          showGrid();
        };
      }
      buttons.append(button);
    }
    grid.replaceChildren(buttons);
    grid.scrollTop = scroll;
    (focus || heading).focus({ preventScroll: true });
  }

  async function loadCatalog() {
    const request = new AbortController();
    catalogRequest = request;
    const timeout = setTimeout(() => request.abort(), 8000);
    if (!systems.size) showMessage('Loading games…');
    try {
      const response = await fetch(endpoint, { cache: 'no-store', signal: request.signal });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (catalogRequest !== request) return;
      access = data.access;
      systems = new Map();
      games = data.games;
      const lookup = new Map(games.map(item => [item.id, item]));
      recent = (data.recent || []).map(id => lookup.get(id)).filter(Boolean);
      if (access.status === 'ready' && pendingList) {
        list = pendingList;
        pendingList = null;
      }
      if (access.status !== 'ready') list = null;
      data.games.sort((a, b) => names.compare(a.systemName, b.systemName) ||
        Number(b.allowed) - Number(a.allowed) || names.compare(a.name, b.name));
      for (const entry of data.games) {
        if (!systems.has(entry.system)) {
          systems.set(entry.system, { id: entry.system, name: entry.systemName, games: [] });
        }
        systems.get(entry.system).games.push(entry);
      }
      if (!systems.has(system)) system = null;
      const selected = game && lookup.get(game.id);
      if (featured && featured.version === access.version && lookup.has(featured.id)
          && ['locked', 'ready'].includes(access.status)) {
        const item = lookup.get(featured.id);
        featured = null;
        system = item.system;
        showGrid();
        showGame(item);
      } else if (selected) {
        game = selected;
        error = '';
        syncCardTarget();
        updateLaunch();
      } else {
        showGrid(grid.scrollTop);
        if (!systems.size) showMessage(access.status === 'ready'
          ? 'No games to show for this player.' : 'No installed games found.');
      }
    } catch {
      if (catalogRequest !== request) return;
      leaveWalk();
      clearCardTarget();
      showMessage('Couldn’t load the game library.', true);
      systems.clear();
      game = system = null;
      games = recent = [];
      list = pendingList = featured = null;
      detailRequest?.abort();
      detailRequest = null;
    } finally {
      clearTimeout(timeout);
      if (catalogRequest === request) catalogRequest = null;
    }
  }

  // Reuse the panel's access heartbeat. Reload games only after a catalog or player change.
  window.addEventListener('arcade-library-access', event => {
    const next = event.detail;
    headerPin = !!next?.headerPin;
    if (!visible || !access) return;
    if (pendingList && !headerPin && next?.status === 'locked') pendingList = null;
    const changed = next && next.version !== access.version;
    const personal = next?.status === 'ready';
    const transition = personal !== (access.status === 'ready');
    if (changed || transition || (next && next.collection !== access.collection && !saving)) {
      // Drop the outgoing profile's tiles immediately, even if the new fetch stalls.
      if (changed || !personal) {
        clearCardTarget();
        list = null;
        games = recent = [];
        systems.clear();
        grid.replaceChildren();
        star.hidden = lists.hidden = true;
        if (changed || !next) {
          game = system = null;
          info.clear();
          detail.hidden = true;
          infoButton.hidden = true;
          detailRequest?.abort();
          leaveWalk();
        }
      }
      if (catalogRequest && !changed && next) return;
      access = next || { status: 'offline' };
      updateLaunch();
      if (next) loadCatalog();
      else {
        catalogRequest?.abort();
        catalogRequest = null;
        showMessage('Waiting for the arcade to reconnect.', true);
      }
    } else {
      access.status = next?.status || 'offline';
      access.cardDeclined = next?.cardDeclined;
      updateLists();
      syncCardTarget();
      updateLaunch();
    }
  });

  launch.onclick = async () => {
    if (sending || launch.disabled || !game) return;
    if (access.status === 'locked') {
      document.dispatchEvent(new CustomEvent('arcade-library-pin', {
        detail: { id: game.id, name: $('library-title').textContent, version: access.version },
      }));
      return;
    }
    sending = true;
    error = '';
    updateLaunch();
    const selected = game;
    try {
      const response = await fetch(endpoint + '/launch', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Arcade-Control': '1' },
        body: JSON.stringify({ game: game.id, version: access.version }), signal: AbortSignal.timeout(10000),
      });
      const data = await response.json();
      if (!response.ok || !data.ok) throw new Error(data.message || 'Couldn’t start the game.');
      if (visible && game === selected) done();
    } catch (failure) {
      if (game === selected) error = failure.name === 'Error' ? failure.message : 'Check the arcade before trying again.';
    } finally {
      sending = false;
      updateLaunch();
    }
  };
  back.onclick = () => {
    if (game) showGrid(gameScroll, game.id);
    else {
      const previous = system, previousList = list;
      system = list = null;
      showGrid(consoleScroll, previous);
      if (previousList) $('library-' + previousList).focus({ preventScroll: true });
    }
  };
  $('library-retry').onclick = loadCatalog;
  $('library-done').onclick = done;
  return {
    preview(id, version) { featured = { id, version }; },
    updateFloor,
    showInfo,
    refreshInfo,
    setVisible(value) {
      if (visible === value) return;
      visible = value;
      if (visible) {
        loadCatalog();
      } else {
        leaveWalk();
        info.clear();
        infoButton.hidden = true;
        clearCardTarget();
        catalogRequest?.abort();
        detailRequest?.abort();
        catalogRequest = detailRequest = access = game = system = null;
        error = '';
        games = recent = [];
        list = pendingList = featured = null;
        star.hidden = lists.hidden = true;
        systems.clear();
        grid.replaceChildren();
        $('library-art').replaceChildren();
      }
    },
  };
}
