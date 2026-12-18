import { SYSTEM_META } from '../shared/marquee-data.js';
import { createControls } from './pi-controls.js';

const $ = id => document.getElementById(id);
let snapshot = null;
let overrides = {};
let metadata = {};
let targetKey = '';
let fetchTimer;
let pendingMeta;
let configVersion = 0;
let imageCandidates = [];
let imageIndex = 0;
let imageKey = '';
let currentView = 'artwork';
let online = false;
const controls = createControls();

function activeTarget() {
  return snapshot?.mode === 'game' ? snapshot.game : snapshot?.selected;
}

function stem(rom) {
  return String(rom || '').split(/[\\/]/).pop().replace(/\.[^.]*$/, '').toLowerCase();
}

function shareUrl(path) {
  const clean = String(path || '').replace(/^\/+/, '').replace(/^marquees\//i, '');
  return clean ? '/marquee-art/' + clean.split('/').map(encodeURIComponent).join('/') : '';
}

function localUrl(value) {
  try {
    const u = new URL(value, location.origin);
    return u.origin === location.origin && /^\/(art|syslogo|media|marquee-art)\//.test(u.pathname) ? u.href : '';
  } catch { return ''; }
}

function showArt(candidates) {
  const urls = [...new Set(candidates.filter(Boolean).map(localUrl).filter(Boolean))];
  const key = JSON.stringify(urls);
  if (key === imageKey) return;
  imageKey = key;
  imageCandidates = urls;
  imageIndex = 0;
  $('art').hidden = true;
  if (urls.length) $('art').src = urls[0];
  else $('art').removeAttribute('src');
}

$('art').addEventListener('load', () => { $('art').hidden = false; });
$('art').addEventListener('error', () => {
  $('art').hidden = true;
  imageIndex += 1;
  if (imageIndex < imageCandidates.length) $('art').src = imageCandidates[imageIndex];
});

function render() {
  const target = activeTarget();
  const system = target?.system || '';
  const systemName = SYSTEM_META[system]?.name || system || 'Your arcade';
  const gameOverride = target?.rom ? overrides.games?.[stem(target.rom)] || {} : {};
  const details = { ...metadata, ...gameOverride };
  const title = gameOverride.title || metadata.name || target?.name || 'Choose a game on the main screen';
  const displayTitle = target && !target.rom ? systemName : title;
  const accent = overrides.style?.accent;
  if (typeof accent === 'string' && /^#[0-9a-f]{6}$/i.test(accent)) document.documentElement.style.setProperty('--accent', accent);
  $('art').alt = displayTitle;
  $('fallback-system').textContent = target?.rom ? systemName : 'BATOCERA';
  $('fallback-title').textContent = target ? displayTitle : 'Ready to play';
  const facts = [['Year', details.year], ['Players', details.players], ['Genre', details.genre], ['Publisher', details.publisher || details.developer]].filter(([, value]) => value != null && String(value).trim());
  $('info-system').textContent = systemName;
  $('info-title').textContent = displayTitle;
  $('facts').replaceChildren(...facts.map(([label, value]) => {
    const group = document.createElement('div');
    const term = document.createElement('dt');
    const definition = document.createElement('dd');
    term.textContent = label;
    definition.textContent = String(value);
    group.append(term, definition);
    return group;
  }));
  $('facts').hidden = !facts.length;
  $('description').textContent = details.desc || snapshot?.desc || (target?.rom ? 'No description has been scraped for this game yet. Artwork and details will appear here when they are available in Batocera.' : 'Select a game on the main screen to see its artwork, release details, and description.');
  const art = snapshot?.art;
  showArt([shareUrl(gameOverride.artSplit), shareUrl(gameOverride.art), art?.kind === 'file' ? art.url : '', shareUrl(gameOverride.logo)]);
}

function setView(view) {
  currentView = view;
  for (const [section, button] of [['artwork', 'art-button'], ['information', 'info-button'], ['controls', 'controls-button']]) {
    $(section).hidden = section !== view;
    $(button).setAttribute('aria-pressed', String(section === view));
  }
  $('quick-controls').hidden = view !== 'artwork';
  controls.setVisible(true); // Arcade Menu stays available in every view.
}
$('art-button').addEventListener('click', () => setView('artwork'));
$('info-button').addEventListener('click', () => setView('information'));
$('controls-button').addEventListener('click', () => setView('controls'));

function onState(next) {
  if (!next || typeof next !== 'object' || !['game', 'browse', 'attract'].includes(next.mode)) return;
  snapshot = next;
  controls.update(snapshot, online);
  const target = activeTarget();
  const key = target ? JSON.stringify([target.system, target.rom]) : '';
  if (key !== targetKey) {
    targetKey = key;
    metadata = {};
    clearTimeout(fetchTimer);
    pendingMeta?.abort();
    $('description').scrollTop = 0;
    if (currentView !== 'controls') setView('artwork');
    if (target?.rom) {
      fetchTimer = setTimeout(async () => {
        const controller = new AbortController();
        pendingMeta = controller;
        const timeout = setTimeout(() => controller.abort(), 6000);
        try {
          const response = await fetch(`/meta/${encodeURIComponent(target.system)}/${encodeURIComponent(target.rom)}`, { signal: controller.signal });
          if (!response.ok) throw new Error('Metadata unavailable');
          const data = await response.json();
          if (targetKey === key && data.ok) { metadata = data; render(); }
        } catch { /* Keep the event's title, artwork, and description. */ }
        finally { clearTimeout(timeout); }
      }, 180);
    }
  }
  render();
}

function connection(connected) {
  online = connected;
  $('connection').textContent = connected ? 'Connected' : 'Reconnecting…';
  $('connection').className = connected ? 'online' : 'offline';
  controls.update(snapshot, online);
}

async function readOverrides() {
  const version = configVersion;
  try {
    const response = await fetch('/overrides', { signal: AbortSignal.timeout(6000) });
    if (!response.ok) return;
    const data = await response.json();
    if (version === configVersion && data && typeof data === 'object' && !Array.isArray(data)) { overrides = data; render(); }
  } catch { /* A later SSE connection will retry. */ }
}

const events = new EventSource('/events');
events.addEventListener('open', () => { connection(true); readOverrides(); });
events.addEventListener('state', event => {
  try { onState(JSON.parse(event.data)); } catch { /* Ignore malformed events. */ }
});
events.addEventListener('config', event => {
  try {
    const data = JSON.parse(event.data);
    if (data && typeof data === 'object' && !Array.isArray(data)) { configVersion++; overrides = data; render(); }
  } catch { /* Keep the previous settings. */ }
});
events.addEventListener('error', () => connection(false));
setView('artwork');
render();
