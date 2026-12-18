import * as marquee from '../shared/marquee-data.js';

export function gameOverride(game, config) {
  const file = String(game?.rom || '').split(/[\\/]/).pop();
  const dot = file.lastIndexOf('.');
  const id = (dot > 0 ? file.slice(0, dot) : file).toLowerCase();
  return config.games?.[id] || {};
}

export function shareUrl(path) {
  const clean = String(path || '').replace(/^\/+/, '').replace(/^marquees\//i, '');
  if (!clean || clean.split('/').some(part => part === '..' || part === '.')) return '';
  return '/marquee-art/' + clean.split('/').map(encodeURIComponent).join('/');
}

export function localUrl(value) {
  try {
    const u = new URL(value, location.origin);
    return u.origin === location.origin && /^\/(art|syslogo|media|marquee-art)\//.test(u.pathname) ? u.href : '';
  } catch { return ''; }
}

// The wide display's resolveGame looks up a ROM in its own full /library.
// Use the panel's current ROM directly, with the same presets and per-slot
// precedence. An empty slot deliberately clears its inherited assignment.
function layout(target, config) {
  const base = marquee.SYSTEM_DEFAULTS?.[target.system] || marquee.GENERIC_SYSTEM_DEFAULT || {};
  const system = config.systems?.[target.system] || {};
  const game = gameOverride(target, config);
  const controller = game.controller || system.controller || base.controller || 'arcade';
  const preset = marquee.CONTROLLERS?.[controller] || marquee.CONTROLLERS?.arcade;
  const map = { ...preset?.map, ...system.map, ...game.map };
  const buttons = { ...base.buttons, ...system.buttons, ...game.buttons };
  const stick = game.stick || system.stick || base.stick || '8-Way';
  const savedView = game.view || system.view;
  const view = savedView || base.view || 'marquee';
  const caps = marquee.resolveButtons?.({ controller, buttons, map }) || [];
  // A generic port with no assigned inputs has no control diagram to show.
  const hasControls = caps.some(cap => !cap.blank && (cap.glyph || cap.label.trim()));
  const split = view === 'split' && (savedView || hasControls || game.stick || system.stick || game.note);
  const mode = view === 'triple' ? 'triple' : split ? 'split' : 'marquee';
  return { game, mode, caps, stick, preset: preset?.name };
}

function makeCap(cap) {
  const cell = document.createElement('div');
  const face = document.createElement('strong');
  const label = document.createElement('span');
  const action = cap.label.trim();
  cell.dataset.slot = cap.key;
  cell.classList.toggle('unused', cap.blank || (!action && !cap.glyph));
  face.style.background = cap.fill;
  face.style.color = cap.fg;
  face.style.setProperty('--scale', cap.scale);
  face.textContent = cap.glyph || (action.length <= 3 ? action : '');
  label.textContent = action === face.textContent ? '' : action;
  cell.append(face, label);
  return cell;
}

export function createGameInfo(root, onDetails, controls) {
  root.append(document.getElementById('game-info-layout').content.cloneNode(true));
  const find = selector => root.querySelector('.gi-' + selector);
  const image = find('image'), logo = find('logo'), title = find('title');
  find('more').onclick = onDetails;
  let previous, video, access, expiry, selection, request;

  function stopVideo() {
    request?.abort();
    request = null;
    if (!video) return;
    video.pause();
    video.removeAttribute('src');
    video.load();
    video.remove();
    video = null;
  }

  // The floor target carries a ROM, not a grant. Resolve configured
  // videos against the current library, including custom video paths.
  async function updateVideo() {
    stopVideo();
    if (!selection || !access?.version) return;
    const { target, src, playing } = selection;
    if (playing) {
      if (access.status !== 'playing') return;
    } else {
      if (access.status !== 'ready') return;
      const job = request = new AbortController();
      try {
        const response = await fetch('/api/panel/library', { cache: 'no-store', signal: job.signal });
        if (!response.ok) return;
        const data = await response.json();
        if (request !== job || data.access.status !== 'ready' || data.access.version !== access.version ||
            data.access.collection !== access.collection) return;
        const match = data.games.find(g => g.system === target.system && g.rom === target.rom &&
          (!target.id || g.id === target.id));
        if (match?.allowed !== true) return;
      } catch { return; }
    }
    const clip = video = document.createElement('video');
    clip.muted = clip.loop = clip.playsInline = true;
    clip.onplaying = () => { if (video === clip) clip.hidden = false; };
    clip.hidden = true;
    clip.onerror = () => { if (video === clip) stopVideo(); };
    clip.src = src;
    find('media').append(clip);
    clip.play().catch(() => { if (video === clip) stopVideo(); });
  }

  window.addEventListener('arcade-library-access', ({ detail }) => {
    clearTimeout(expiry);
    if (detail) expiry = setTimeout(() => { access = null; stopVideo(); }, 5000);
    if (detail?.version === access?.version && detail?.status === access?.status &&
        detail?.collection === access?.collection) return;
    access = detail;
    updateVideo();
  });

  function clear() {
    if (!previous) return;
    root.hidden = true;
    controls.setHotkeys(find('hotkeys'), null);
    previous = selection = null;
    stopVideo();
    image.onerror = image.onload = logo.onerror = logo.onload = null;
    image.removeAttribute('src');
    logo.removeAttribute('src');
  }

  function setMedia(target, game, mode, art, cover, playing) {
    const path = encodeURIComponent(target.system) + '/' + encodeURIComponent(target.rom);
    const sources = [...new Set([
      mode !== 'marquee' && shareUrl(game.artSplit), shareUrl(game.art), localUrl(art),
      localUrl('/art/' + path), cover,
    ].filter(Boolean))];
    image.hidden = true;
    image.onload = () => { image.hidden = false; };
    image.onerror = () => { if (sources.length) image.src = sources.shift(); };
    image.src = sources.shift();
    title.hidden = false;
    logo.hidden = true;
    if (shareUrl(game.logo)) {
      logo.onload = () => { logo.hidden = false; title.hidden = true; };
      logo.onerror = () => { logo.hidden = true; title.hidden = false; };
      logo.src = shareUrl(game.logo);
    } else logo.removeAttribute('src');
    selection = game.showVideo ? { target, playing, src: shareUrl(game.video) || '/media/video/' + path } : null;
    updateVideo();
  }

  function show(target, metadata, config, { art, cover, description, playing = false } = {}) {
    // The floor sends fresh position objects four times a second. Only the
    // selected game and a configurator save should restart its media.
    const key = JSON.stringify([target.id, target.system, target.rom, art, cover, playing]);
    const changed = previous?.key !== key || previous.config !== config;
    if (!changed && previous.metadata === metadata && previous.description === description && previous.name === target.name) return;
    const { game, mode, caps, stick, preset } = layout(target, config);
    root.hidden = false;
    if (changed) {
      root.dataset.view = mode;
      const style = marquee.resolveStyle?.(config);
      if (style) {
        find('backdrop').style.background = style.artBg;
        find('backdrop').style.animation = style.drift;
        root.style.setProperty('--scan', style.scanOp);
        root.style.setProperty('--sweep', style.sweepOp);
        root.style.setProperty('--duration', style.sweepDur);
      }
      find('preset').textContent = preset || '';
      find('stick span').textContent = stick;
      find('buttons').replaceChildren(...caps.map(makeCap));
      find('note').textContent = game.note || '';
      const keys = Array.isArray(config.hotkeys) ? config.hotkeys : marquee.HOTKEYS || [];
      controls.setHotkeys(find('hotkeys'), mode === 'triple' ? target : null, keys);
      setMedia(target, game, mode, art, cover, playing);
    }
    const details = { ...metadata, ...game };
    const name = game.title || metadata?.name || target.name;
    find('system').textContent = marquee.SYSTEM_META[target.system]?.name || target.systemName || target.system;
    title.textContent = logo.alt = name;
    find('subtitle').textContent = game.subtitle || '';
    const players = details.players && (details.players + (String(details.players) === '1' ? ' player' : ' players'));
    find('facts').textContent = [details.year, details.publisher || details.developer, players, details.genre].filter(Boolean).join('  ·  ');
    find('desc').textContent = game.showDesc && mode !== 'triple' ? details.desc || description || '' : '';
    previous = { key, config, metadata, description, name: target.name };
  }
  return { show, clear };
}
