import { gameOverride, shareUrl } from './pi-game-info.js';

const $ = id => document.getElementById(id);
const endpoint = '/api/panel/library';
let audio;

export function touchClick() {
  // Only create a sound context inside a user gesture. Never change OS volume.
  if (!window.AudioContext) return;
  try {
    audio ??= new AudioContext();
    if (audio.state === 'suspended') audio.resume().catch(() => {});
    const tone = audio.createOscillator(), volume = audio.createGain(), now = audio.currentTime;
    tone.frequency.setValueAtTime(880, now);
    tone.frequency.exponentialRampToValueAtTime(440, now + .045);
    volume.gain.setValueAtTime(.035, now);
    volume.gain.exponentialRampToValueAtTime(.0001, now + .055);
    tone.connect(volume).connect(audio.destination);
    tone.start(now);
    tone.stop(now + .06);
  } catch { /* The panel remains usable when audio is unavailable. */ }
}

// The signed-out rotation can show covers. Clips require an explicit game grant.
export function rotation(data, previous) {
  const items = data.games.filter(game => data.access.status === 'locked' || game.allowed === true);
  for (let n = items.length - 1; n > 0; n--) {
    const i = Math.floor(Math.random() * (n + 1));
    [items[n], items[i]] = [items[i], items[n]];
  }
  if (items.length > 1 && items[0].id === previous) items.push(items.shift());
  return items;
}

export function createAttractMode({ config, blocked, home, explore }) {
  const dialog = $('attract'), media = $('featured-media');
  let state, lastTouch = -Infinity, lastPoll = 0, retryAt = 0;
  let request, slide, timer, previewTimer, expiry, video, current, deck = [], catalog;
  let held = false;
  let firstSlide = true;
  // Standalone panels rotate freely. A linked tour stays on the map
  // until the floor reports a cabinet target alongside its destination.
  const map = Symbol('map');
  let destination, showingMap = false;

  function stopMedia() {
    clearTimeout(previewTimer);
    slide?.abort();
    if (video) {
      video.pause();
      video.removeAttribute('src');
      video.load();
      video = null;
    }
    media.replaceChildren();
  }

  function dismiss() {
    if (showingMap) document.body.style.removeProperty('--map-dim');
    showingMap = false;
    clearTimeout(timer);
    request?.abort();
    request = null;
    stopMedia();
    catalog = current = null;
    deck = [];
    if (dialog.open) dialog.close();
    firstSlide = true;
  }

  function eligible() {
    const seconds = state?.settings?.attract_seconds;
    return destination !== null && seconds > 0 && state.idle >= seconds && !document.hidden &&
      (dialog.open || (!held && performance.now() - lastTouch >= seconds * 1000)) &&
      performance.now() - lastPoll < 5000 &&
      ['locked', 'ready'].includes(state.access?.status) && !state.busy && !blocked() &&
      !document.querySelector('#access-overlay:not([hidden]), dialog[open]:not(#attract)');
  }

  function canPreview(game) {
    return eligible() && current === game && state.access.status === 'ready' &&
      catalog?.access.status === 'ready' && catalog.access.version === state.access.version &&
      catalog.access.collection === state.access.collection && game.allowed === true;
  }

  async function preview(game, custom, path, signal) {
    if (!canPreview(game) || !game.rom || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    // An explicit Game Library clip takes priority during attract mode only.
    let clip = game.previewVideo ? '/media/video/' + path : shareUrl(custom.video);
    let screenshot = '';
    if (!clip) {
      try {
        const response = await fetch('/meta/' + path, { signal });
        if (!response.ok) return;
        const { media } = await response.json();
        if (media?.video || custom.showVideo) clip = '/media/video/' + path;
        if (media?.image && (media.boxart || game.cover)) screenshot = '/media/image/' + path;
      } catch { return; }
    }
    if (signal.aborted || !canPreview(game) || (!clip && !screenshot)) return;
    previewTimer = setTimeout(() => {
      if (signal.aborted || !canPreview(game)) return;
      function still() {
        if (!screenshot || signal.aborted) return;
        const image = new Image();
        image.alt = '';
        image.onload = () => { if (!signal.aborted) media.append(image); };
        image.src = screenshot;
      }
      if (!clip) return still();
      const player = video = document.createElement('video');
      player.muted = player.playsInline = player.hidden = true;
      player.loop = !!game.previewVideo;
      player.onplaying = () => {
        if (!signal.aborted && canPreview(game)) player.hidden = false;
        else player.pause();
      };
      player.onerror = () => { player.hidden = true; };
      player.onended = () => { player.hidden = true; };
      player.src = clip;
      media.append(player);
      player.play().catch(still);
    }, game.previewVideo ? 1000 : 4000);
  }

  function advance() {
    if (!eligible() || !catalog) return dismiss();
    if (held) { timer = setTimeout(advance, 500); return; }
    clearTimeout(timer);
    timer = null;
    let game;
    if (destination) {
      game = catalog.games.find(item => item.id === destination &&
        (catalog.access.status === 'locked' || item.allowed === true));
    } else {
      if (!deck.length) deck = rotation(catalog, current?.id);
      if (firstSlide) {
        // The cabinet always takes priority. Lead the first free rotation
        // with today's eligible game without adding a second copy.
        firstSlide = false;
        const index = deck.findIndex(item => item.id === state.settings.daily_game);
        if (index > 0 && deck[index].id !== current?.id) deck.unshift(...deck.splice(index, 1));
      }
      game = deck.shift();
    }
    if (!game) {
      retryAt = performance.now() + (destination ? 3000 : 30000);
      return dismiss();
    }
    stopMedia();
    slide = new AbortController();
    current = game;
    const custom = gameOverride(game, config());
    const path = encodeURIComponent(game.system) + '/' + encodeURIComponent(game.rom);
    $('featured-title').textContent = custom.title || game.name;
    $('featured-system').textContent = (game.id === state.settings.daily_game ? 'Game of the day · ' : '') + game.systemName;
    const mode = state.settings.attract_media || 'previews';
    const logos = mode === 'marquee' ? [shareUrl(custom.logo), game.rom && '/media/marquee/' + path] : [];
    const sources = [...logos, shareUrl(custom.art), shareUrl(custom.artSplit),
      game.rom && '/art/' + path, game.cover && endpoint + '/cover/' + encodeURIComponent(game.id),
      !logos.length && shareUrl(custom.logo), '/syslogo/' + encodeURIComponent(game.system)].filter(Boolean);
    const image = new Image();
    image.alt = '';
    image.onerror = () => {
      if (!sources.length || !media.contains(image)) return image.remove();
      if (sources.length === 1) image.className = 'logo';
      image.src = sources.shift();
    };
    image.src = sources.shift();
    media.append(image);
    if (!dialog.open) {
      // Leave any previously open library detail (and release its NFC target).
      // A passive slide must never create a card selection or launch a game.
      home();
      dialog.showModal();
    }
    if (mode === 'previews') preview(game, custom, path, slide.signal);
    if (!destination) timer = setTimeout(advance, (state.settings.slide_seconds ?? 12) * 1000);
  }

  async function start() {
    const job = request = new AbortController();
    const timeout = setTimeout(() => job.abort(), 8000);
    try {
      const response = await fetch(endpoint, { signal: job.signal, cache: 'no-store' });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (job !== request || !eligible() || data.access.version !== state.access.version ||
          data.access.status !== state.access.status || data.access.collection !== state.access.collection) return;
      catalog = data;
      advance();
    } catch {
      if (job === request) {
        dismiss();
        retryAt = performance.now() + 15000;
      }
    } finally {
      clearTimeout(timeout);
      if (job === request) request = null;
    }
  }

  function update(next) {
    const previous = state?.settings;
    state = next;
    lastPoll = performance.now();
    clearTimeout(expiry);
    if (!state) return dismiss();
    // A stalled heartbeat must also stop an already playing, pinned clip.
    if (state.access?.status === 'ready') expiry = setTimeout(dismiss, 5000);
    // Changing media or slide time must stop the old video and its timers,
    // including when a settings update arrives during a pinned visit.
    if (previous && (previous.attract_media !== next.settings?.attract_media ||
        previous.daily_game !== next.settings?.daily_game ||
        previous.slide_seconds !== next.settings?.slide_seconds)) dismiss();
    setDestination();
    refresh();
  }

  let floorState;
  function follow(floor) {
    if (!floor) floorState = null;
    else if (!floor.active) floorState = undefined;
    else if (!floor.tour) floorState = null;
    else floorState = typeof floor.tour === 'string' && floor.target ? floor.tour : map;
    if (setDestination() && state) refresh();
  }

  function setDestination() {
    const rotate = typeof floorState === 'string' && state?.settings?.match_cabinet === false;
    const id = rotate ? undefined : floorState;
    if (id === destination) return;
    destination = id;
    if (showingMap) dismiss();
    clearTimeout(timer);
    timer = null;
    retryAt = 0;
    return true;
  }

  function refresh() {
    if (!eligible()) {
      if (showingMap || dialog.open || request) dismiss();
      return;
    }
    // Convert the target light level to an sRGB channel multiplier.
    const dim = String(1 - Math.pow(state.settings.brightness / 100, 1 / 2.2));
    if (destination === map) {
      if (!showingMap) {
        dismiss();
        home();
        showingMap = true;
      }
      document.body.style.setProperty('--map-dim', dim);
      return;
    }
    if (catalog && (catalog.access.version !== state.access.version ||
        catalog.access.status !== state.access.status || catalog.access.collection !== state.access.collection)) {
      if (dialog.open || request) dismiss();
      return;
    }
    dialog.style.setProperty('--dim', dim);
    if (dialog.open && !held && (destination ? current?.id !== destination : !timer)) advance();
    else if (!dialog.open && !request && performance.now() >= retryAt) start();
  }

  function wake() {
    lastTouch = performance.now();
    if (showingMap || dialog.open || request) dismiss();
  }
  $('featured-open').onclick = () => {
    const game = current, version = catalog?.access.version;
    wake();
    if (game && version && version === state?.access?.version && !blocked()) explore(game.id, version);
  };
  $('featured-close').onclick = wake;
  dialog.oncancel = wake;
  document.addEventListener('pointerdown', () => {
    held = true;
    if (dialog.open) return;
    wake();
  }, true);
  for (const type of ['pointerup', 'pointercancel']) {
    document.addEventListener(type, () => {
      held = false;
      if (!dialog.open) lastTouch = performance.now();
    }, true);
  }
  document.addEventListener('keydown', event => {
    if (showingMap || dialog.open && !['Enter', ' ', 'Tab'].includes(event.key)) wake();
    else lastTouch = performance.now();
  });
  window.addEventListener('arcade-activity', wake);
  document.addEventListener('visibilitychange', () => { held = false; wake(); });
  return { update, follow, dismiss };
}
