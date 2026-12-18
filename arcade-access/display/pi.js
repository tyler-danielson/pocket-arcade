import { SYSTEM_META } from '../shared/marquee-data.js';
import { createControls } from './pi-controls.js';
import { drawMap, createTownMap, createFloorMap } from './pi-map.js';
import { createLibrary } from './pi-library.js';
import { createGameInfo, gameOverride, shareUrl, localUrl } from './pi-game-info.js';
import { createAttractMode, touchClick } from './pi-attract.js';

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
let arcadeState = null;
let arcadePosition = '';
let preferences = {};
let cabinetSince = 0, following = true;
const controls = createControls(() => preferences);
let showingDetails = false;
const info = createGameInfo($('game-info'), () => {
  showingDetails = true;
  render();
  $('info-return').focus();
}, controls);
const library = createLibrary({ done: showCurrent, config: () => overrides, controls });
const townMap = createTownMap();
const floorMap = createFloorMap();

function activeTarget() {
  return snapshot?.mode === 'game' ? snapshot.game : arcadeState?.active ? arcadeState.target : snapshot?.selected;
}

// A logo uses the artwork pane and its tap-to-reveal navigation.
function defaultView() {
  const view = preferredView();
  return view === 'marquee' ? 'artwork' : view;
}

function preferredView() {
  if (snapshot?.mode === 'game') return preferences.playing || 'information';
  if (!arcadeState?.active) return 'artwork';
  const nearby = preferences.nearby || 'artwork';
  if (arcadeState.target && nearby !== 'map' &&
      performance.now() - cabinetSince >= (preferences.art_delay_ms ?? 500)) return nearby;
  if ((preferences.browse === 'town' || arcadeState.area === 'street') &&
      arcadeState.layout?.town?.locations?.length) return 'town';
  return arcadeState.layout?.plans?.some(f => f.area === arcadeState.area) ? 'floor' : 'artwork';
}

function showCurrent() {
  floorMap.follow();
  setView(defaultView(), true);
}

const attract = createAttractMode({
  config: () => overrides,
  blocked: () => !online || snapshot?.mode === 'game' ||
    ['pending', 'walking'].includes(arcadeState?.walk?.status),
  home: showCurrent,
  explore: (id, version) => {
    library.preview(id, version);
    setView('library');
  },
});
attract.follow(null); // Wait for the first cabinet sample before choosing a slide.
window.addEventListener('arcade-panel-state', event => {
  const next = event.detail?.settings;
  if (next) {
    const timingChanged = next.bars_seconds !== preferences.bars_seconds;
    const displayChanged = next.nearby !== preferences.nearby || next.playing !== preferences.playing;
    preferences = next;
    if (timingChanged) {
      updateArtworkNavigation();
      restartNavigationTimer();
    }
    if (following && !floorMap.browsing && (displayChanged || currentView !== defaultView())) showCurrent();
  }
  attract.update(event.detail);
});
document.addEventListener('click', event => {
  if (preferences.sounds && event.target.closest?.('button:enabled')) touchClick();
}, true);

// Keep the small Pi panel's controls in place. The Fire app also runs at smaller widths.
const tabletSize = matchMedia('(min-width: 900px) and (min-height: 600px)');
const tabletApp = navigator.userAgent.includes('ArcadeCompanion/');
const artToggle = $('art-toggle');
let navigationTimer;
function updateArtworkNavigation() {
  const hidden = preferences.bars_seconds === 0 || !(tabletApp || tabletSize.matches) || currentView !== 'artwork'
    || !$('arcade-map').hidden || $('art').hidden;
  if (artToggle.hidden === hidden) return;
  artToggle.hidden = hidden;
  if (hidden) showNavigation(false);
}
function restartNavigationTimer() {
  clearTimeout(navigationTimer);
  if (artToggle.hidden || artToggle.getAttribute('aria-expanded') !== 'true') return;
  navigationTimer = setTimeout(() => {
    if (document.querySelector('#access-overlay:not([hidden]), dialog[open]')) {
      restartNavigationTimer();
      return;
    }
    showNavigation(false);
  }, (preferences.bars_seconds ?? 5) * 1000);
}
function showNavigation(visible) {
  artToggle.setAttribute('aria-expanded', String(visible));
  artToggle.setAttribute('aria-label', visible ? 'Hide navigation' : 'Show navigation');
  restartNavigationTimer();
}
// Let a held touch finish. Background map updates must never extend the timer.
document.addEventListener('pointerdown', () => clearTimeout(navigationTimer), true);
for (const event of ['pointerup', 'pointercancel', 'keydown']) {
  document.addEventListener(event, restartNavigationTimer, true);
}
tabletSize.addEventListener('change', updateArtworkNavigation);
artToggle.addEventListener('click', () => showNavigation(artToggle.getAttribute('aria-expanded') !== 'true'));

function showArt(candidates) {
  const urls = [...new Set(candidates.filter(Boolean).map(localUrl).filter(Boolean))];
  const key = JSON.stringify(urls);
  if (key === imageKey) return;
  imageKey = key;
  imageCandidates = urls;
  imageIndex = 0;
  $('art').hidden = true;
  updateArtworkNavigation();
  if (urls.length) $('art').src = urls[0];
  else $('art').removeAttribute('src');
}

$('art').addEventListener('load', () => {
  $('art').hidden = false;
  updateArtworkNavigation();
});
$('art').addEventListener('error', () => {
  $('art').hidden = true;
  updateArtworkNavigation();
  imageIndex += 1;
  if (imageIndex < imageCandidates.length) $('art').src = imageCandidates[imageIndex];
});

function render() {
  const arcadeActive=arcadeState?.active&&snapshot?.mode!=='game',mapVisible=arcadeActive&&!arcadeState.target;
  const plans=arcadeActive&&arcadeState.layout?.plans;
  const indoors=plans&&plans.some(f=>f.area===arcadeState.area);
  // Manual map browsing wins while planning a route. Otherwise follow the
  // live cabinet, including the configured dwell time before switching.
  if (following && !floorMap.browsing && currentView !== defaultView()) return showCurrent();
  const simple=mapVisible&&!indoors;
  $('arcade-map').hidden=!simple;document.querySelector('.art-box').classList.toggle('map-mode',!!simple);
  const idleInfo = currentView === 'information' && !activeTarget();
  const idleControls = currentView === 'controls' && snapshot?.mode !== 'game';
  const empty = idleInfo || idleControls;
  const prompt = $('panel-empty');
  if (prompt.hidden === empty) prompt.hidden = !empty;
  if (empty && prompt.dataset.view !== currentView) {
    prompt.dataset.view = currentView;
    $('empty-title').textContent = idleInfo ? 'Choose a game' : 'Controls unlock during play';
    $('empty-description').textContent = idleInfo
      ? 'Walk up to a cabinet or browse All Games to see artwork and how to play.'
      : 'Start a game to use its shortcuts and emulator controls here.';
  }
  $('art-button').querySelector('span').textContent=simple?(plans?.length?'Venue':'Floor map'):'Artwork';
  updateArtworkNavigation();
  $('town-button').hidden = !arcadeActive || !arcadeState.layout?.town?.locations?.length;
  $('floor-button').hidden = !plans?.length && currentView!=='floor';
  $('art-button').hidden = !!(indoors&&mapVisible) || (!$('town-button').hidden && arcadeState.area === 'street');
  if (currentView === 'floor') { floorMap.update(arcadeState); return; }
  if (currentView === 'town') { townMap.update(arcadeState); return; }
  if (idleInfo) info.clear();
  if (empty || currentView === 'library' || currentView === 'controls') return;
  if (mapVisible && currentView === 'artwork') {
    $('map-room').textContent = arcadeState.room;
    drawMap($('floor-map'), arcadeState);
    return;
  }
  const target = activeTarget();
  const system = target?.system || '';
  const systemName = SYSTEM_META[system]?.name || system || 'Your arcade';
  const custom = gameOverride(target, overrides);
  const details = { ...metadata, ...custom };
  const title = custom.title || metadata.name || target?.name || 'Choose a game on the main screen';
  const displayTitle = target && !target.rom ? systemName : title;
  const art = arcadeActive ? target?.art : metadata.art || (snapshot?.art?.kind === 'file' ? snapshot.art.url : '');
  const description = arcadeActive ? '' : snapshot?.desc;
  if (currentView === 'artwork') {
    $('art').alt = displayTitle;
    $('fallback-system').textContent = target?.rom ? systemName : 'BATOCERA';
    $('fallback-title').textContent = target ? displayTitle : 'Ready to play';
    const logos = following && preferredView() === 'marquee' && target?.rom
      ? [shareUrl(custom.logo), '/media/marquee/' + encodeURIComponent(system) + '/' + encodeURIComponent(target.rom)]
      : [];
    showArt([...logos, shareUrl(custom.art), shareUrl(custom.artSplit), art, shareUrl(custom.logo)]);
    return;
  }
  $('info-details').hidden = !!target?.rom && !showingDetails;
  if ($('info-details').hidden) {
    info.show(target, metadata, overrides, { art, description, playing: snapshot?.mode === 'game' });
    return;
  }
  if (!$('game-info').hidden) info.clear();
  $('info-return').hidden = !target?.rom;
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
  $('description').textContent = details.desc || description || (target?.rom ? 'No description has been scraped for this game yet.' : 'Choose a game to see its artwork and controls.');
}

function setView(view, follow = false) {
  following = follow;
  if (currentView === 'information' && view !== 'information') info.clear();
  showingDetails = false;
  currentView = view;
  if (view === 'artwork') showNavigation(false);
  for (const [section, button] of [['artwork', 'art-button'], ['floor','floor-button'], ['town','town-button'], ['information', 'info-button'], ['controls', 'controls-button'], ['library', 'all-games-button']]) {
    $(section).hidden = section !== view;
    $(button).setAttribute('aria-pressed', String(section === view));
  }
  $('quick-controls').hidden = snapshot?.mode !== 'game' || (view !== 'artwork' && view !== 'information');
  library.setVisible(view === 'library');
  controls.setVisible(true); // Arcade Menu stays available in every view.
  render();
}
$('empty-browse').addEventListener('click', () => setView('library'));
$('art-button').addEventListener('click', () => setView('artwork'));
$('floor-button').addEventListener('click', () => { floorMap.open(arcadeState); setView('floor'); });
$('floor-find').addEventListener('click', () => { following = true; });
$('town-button').addEventListener('click', () => setView('town'));
$('info-button').addEventListener('click', () => {
  if (!library.showInfo()) setView('information');
});
$('info-return').addEventListener('click', () => setView('information'));
$('controls-button').addEventListener('click', () => setView('controls'));
$('all-games-button').addEventListener('click', () => currentView === 'library' ? showCurrent() : setView('library'));

function onState(next) {
  if (!next || typeof next !== 'object' || !['game', 'browse', 'attract'].includes(next.mode)) return;
  const started = next.mode === 'game' && snapshot?.mode !== 'game';
  const ended = next.mode !== 'game' && snapshot?.mode === 'game';
  snapshot = next;
  controls.update(snapshot, online);
  const target = activeTarget();
  const key = target ? JSON.stringify([target.system, target.rom, target.art]) : '';
  const changed = key !== targetKey;
  if (started || ended || changed) cabinetSince = performance.now();
  if (started) attract.dismiss();
  if (changed) {
    targetKey = key;
    metadata = {};
    clearTimeout(fetchTimer);
    pendingMeta?.abort();
    $('description').scrollTop = 0;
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
  // The game and cabinet can have exactly the same ROM when launching or exiting.
  if (started || (ended && currentView !== 'library') ||
      (changed && !following && ['artwork', 'information'].includes(currentView))) {
    showCurrent();
  } else render();
}

function connection(connected) {
  online = connected;
  $('connection').textContent = connected ? 'Connected' : 'Reconnecting…';
  $('connection').className = connected ? 'online' : 'offline';
  controls.update(snapshot, online);
}

function applyConfig(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return;
  configVersion++;
  overrides = data;
  const accent = overrides.style?.accent;
  document.documentElement.style.setProperty('--accent', /^#[0-9a-f]{6}$/i.test(accent) ? accent : '#31c8e5');
  library.refreshInfo();
  render();
}

async function readOverrides() {
  const version = configVersion;
  try {
    const response = await fetch('/overrides', { signal: AbortSignal.timeout(6000) });
    if (!response.ok) return;
    const data = await response.json();
    if (version === configVersion) applyConfig(data);
  } catch { /* A later SSE connection will retry. */ }
}

const events = new EventSource('/events');
events.addEventListener('open', () => { connection(true); readOverrides(); });
events.addEventListener('state', event => {
  try { onState(JSON.parse(event.data)); } catch { /* Ignore malformed events. */ }
});
events.addEventListener('config', event => {
  try { applyConfig(JSON.parse(event.data)); } catch { /* Keep the previous settings. */ }
});
events.addEventListener('error', () => connection(false));
showCurrent();
async function pollArcade(){
  const touring = !!arcadeState?.tour;
  try{
    try{const response=await fetch('/api/panel/arcade-view',{cache:'no-store',signal:AbortSignal.timeout(2000)});if(!response.ok)throw new Error('Unavailable');arcadeState=await response.json();}
    catch{arcadeState=null;}
    library.updateFloor(arcadeState);
    const position=arcadeState?.active?JSON.stringify([arcadeState.player,arcadeState.player2,arcadeState.room,arcadeState.target?.rom]):'';
    // Automatic walking and P2 following are not player input. Wake even if
    // the stick hits a wall and the player coordinates stay unchanged.
    if(arcadeState?.active && !arcadeState.tour && (touring || (arcadePosition && position !== arcadePosition))){
      window.dispatchEvent(new Event('arcade-activity'));
    }
    attract.follow(arcadeState);
    arcadePosition=position;
    onState(snapshot||{mode:'browse'});
  }catch{
    // One failed map/artwork render must not strand the panel on an old game.
    // Retry with a fresh authoritative sample, never a queued stale response.
  }finally{setTimeout(pollArcade,250);}
}
pollArcade();
