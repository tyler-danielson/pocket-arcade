'use strict';

window.createGameLibrary = function createGameLibrary(request, refreshAdmin) {
  const el = name => document.getElementById('gl-' + name);
  if (new URLSearchParams(location.search).get('system') === 'steam') el('system').value = 'steam';
  const count = n => n.toLocaleString();
  const size = value => {
    if (!value) return '—';
    const unit = Math.min(3, Math.floor(Math.log(value) / Math.log(1024)));
    return Number((value / 1024 ** unit).toFixed(unit < 2 ? 0 : 1)) + ' ' + ['B', 'KB', 'MB', 'GB'][unit];
  };
  const tag = (name, text, className) => {
    const item = document.createElement(name);
    if (text !== undefined) item.textContent = text;
    if (className) item.className = className;
    return item;
  };
  const selected = new Map();
  let data, page = 0, generation = 0, active = false, timer, debounce, running = false;
  let editing = [], version, multiple = false;
  const storage = { nas: 'Play from NAS', demand: 'Download on Demand', local: 'Install locally', hide: 'Hide from arcade', retry: 'Retry artwork and info' };
  const scrapeStatus = {
    ready: 'Artwork and details saved',
    unmatched: 'No unique match found. The original title is still available.',
    unavailable: 'Game information unavailable. You can retry without reinstalling.',
    pending: 'Artwork and details have not been fetched.',
    partial: 'Game details saved. Some artwork is missing.',
    text: 'Game details saved. Artwork is unavailable.'
  };
  const systemName = id => data.systems.find(s => s.id === id)?.name || id;
  // Keep the count in view on phones. Rows and game details retain the full platform name.
  const shortNames = {
    snes:'SNES', nes:'NES', n64:'N64', gba:'GBA', gbc:'Game Boy Color', gb:'Game Boy',
    nds:'DS', '3ds':'3DS', switch:'Switch', megadrive:'Mega Drive', mastersystem:'Master System',
    dreamcast:'Dreamcast', neogeo:'Neo Geo', psx:'PlayStation', ps2:'PS2', mame:'MAME'
  };
  const canCopy = row => !row.native && !row.cached && !row.steamId;
  const needsInstall = row => row.steamStatus === 'download' || row.steamStatus === 'incomplete';
  function label(row) {
    if (!row.visible) return 'Hidden';
    if (row.steamId) return 'In arcade';
    if (row.storage === 'demand' && !row.cached) return 'On demand';
    return row.storage === 'nas' ? 'NAS' : 'Local';
  }
  const steamStatus = row => ({installed:'Installed', download:'Needs download',
    incomplete:'Install incomplete', unknown:'Check Steam'}[row.steamStatus]);
  function steamView(current, systems) {
    const steam = data.steam || {};
    const open = current === 'steam';
    const url = new URL(location.href);
    if (open) url.searchParams.set('system','steam');
    else if (url.searchParams.get('system') === 'steam') url.searchParams.delete('system');
    if (url.href !== location.href) history.replaceState(null, '', url);
    el('steam').setAttribute('aria-pressed', String(open));
    el('steam-count').textContent = steam.count ? count(steam.count) : '';
    el('steam-info').hidden = !open;
    el('rows').classList.toggle('steam-covers',open);
    el('refresh-steam').disabled = running;
    el('query').placeholder = open ? 'Title or Steam ID' : 'Title or filename';
    const options = el('filter').options;
    for (const option of options) {
      if (['nas','demand'].includes(option.value)) option.hidden = open;
      if (option.value === 'download') option.hidden = !open;
      if (option.value === 'local') option.textContent = open ? 'Installed' : 'On arcade PC';
    }
    if (!open) return;
    el('steam-stats').textContent = count(steam.count || 0) + ' Steam games  ·  ' +
      count(steam.installed || 0) + ' installed  ·  ' + count(steam.shown || 0) + ' in arcade';
    el('steam-note').textContent = steam.warning || (systems.some(s => s.id === 'steam') ?
      'Adding a game installs it on the arcade PC. Refresh after Steam syncs new purchases.' :
      'Open Steam on the arcade PC and sign in, then refresh the library.');
  }
  function layout(mode) {
    const cards = mode !== 'list';
    document.getElementById('game-library').classList.toggle('gl-cards', cards);
    el('covers').setAttribute('aria-pressed', String(cards));
    el('list').setAttribute('aria-pressed', String(!cards));
    el('first-column').textContent = cards ? 'Select this page' : 'Game';
    try { localStorage.setItem('arcade.library.view', mode); } catch {}
  }
  let preferred = 'covers';
  try { preferred = localStorage.getItem('arcade.library.view') || preferred; } catch {}
  layout(preferred);
  for (const mode of ['covers','list']) el(mode).onclick = () => layout(mode);

  // Prioritize visible titles, even if the user scrolls past a long page of games.
  const waiting = new Set();
  let loading = 0;
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) waiting.add(entry.target);
      else waiting.delete(entry.target);
    }
    loadVisible();
  }, {rootMargin:'120px 0px'});
  function loadVisible() {
    while (active && loading < 3 && waiting.size) {
      const frame = waiting.values().next().value;
      waiting.delete(frame);
      if (!frame.isConnected) continue;
      observer.unobserve(frame);
      const image = frame.querySelector('img');
      if (image.hasAttribute('src')) continue;
      loading++;
      image.onload = image.onerror = () => {
        image.hidden = !image.naturalWidth;
        image.onload = image.onerror = null;
        loading--;
        loadVisible();
      };
      image.src = image.dataset.url;
    }
  }
  function cover(row, large=false) {
    const frame = tag('span',undefined,'gl-cover');
    frame.setAttribute('aria-hidden','true');
    const fallback = tag('span',shortNames[row.system] || row.system.toUpperCase(),'gl-placeholder');
    const image = tag('img');
    image.alt = '';
    image.decoding = 'async';
    image.hidden = true;
    frame.append(fallback,image);
    const url = '/api/admin/game-library/cover/' + encodeURIComponent(row.key) + (row.artVersion ? '?v='+encodeURIComponent(row.artVersion) : '');
    if (large) {
      image.onload = () => { image.hidden=false; };
      image.src = url;
    } else {
      image.dataset.url = url;
      observer.observe(frame);
    }
    return frame;
  }
  function message(text, error = false) {
    el('alert').textContent = text || '';
    el('alert').hidden = !text;
    el('alert').classList.toggle('error', error);
  }
  function updateSelection() {
    const chosen = data.games.filter(row => selected.has(row.key)).length;
    el('select').checked = !!chosen && chosen === data.games.length;
    el('select').indeterminate = !!chosen && chosen < data.games.length;
    el('select').disabled = !data.games.length;
    el('selection').hidden = !selected.size;
    el('chosen').textContent = count(selected.size) + ' selected';
    el('review').disabled = running;
    for (const box of el('rows').querySelectorAll('input')) box.checked = selected.has(box.value);
  }
  function select(row, on) {
    if (!on) selected.delete(row.key);
    else if (selected.size < 100) selected.set(row.key, row);
    else message('Review up to 100 games at a time.', true);
  }
  function render() {
    const {counts, free, systems, games, total, scanned} = data;
    el('stats').textContent = count(counts.visible) + ' in arcade  ·  ' + count(counts.nas) + ' on NAS  ·  ' + size(free) + ' free on PC';
    el('network').textContent = data.online ? 'NAS connected' : 'NAS offline';
    el('network').classList.toggle('online',data.online);
    el('scan-time').textContent = scanned ? 'Last NAS scan ' + new Date(scanned * 1000).toLocaleString() +
      '. Scanning leaves your arcade selection unchanged.' : 'Scan the NAS to find more games.';
    const current = el('system').value;
    steamView(current, systems);
    const filtered = el('filter').value !== 'all' || el('query').value.trim() !== '';
    // A filtered page only knows the match count for its selected system.
    function caption(name, id, overall) {
      if (filtered && id !== current) return name;
      return name + ' (' + count(filtered ? total : overall) + ')';
    }
    el('system').replaceChildren(new Option(caption('All systems', '', counts.all), ''));
    for (const item of systems) {
      const option = new Option(caption(shortNames[item.id] || item.name, item.id, item.count), item.id);
      option.title = item.name;
      el('system').add(option);
    }
    if (!systems.some(s => s.id === 'steam')) el('system').add(new Option('Steam','steam'));
    el('system').title = current ? systemName(current) : 'All systems';
    if (current === 'steam' || systems.some(s => s.id === current)) el('system').value = current;
    observer.disconnect();
    waiting.clear();
    const list = document.createDocumentFragment();
    for (const row of games) {
      const line = tag('div',undefined,'gl-row');
      if (row.steamId) line.classList.add('gl-steam-row');
      const box = tag('input');
      box.type = 'checkbox';
      box.value = row.key;
      box.setAttribute('aria-label','Select ' + row.name);
      box.onchange = () => { select(row,box.checked); updateSelection(); };
      const open = tag('button',undefined,'gl-details');
      const main = tag('span',undefined,'gl-main');
      const text = tag('span',undefined,'gl-title');
      text.append(tag('strong',row.name),tag('small',row.steamId ? 'Steam · ' + row.steamId : systemName(row.system) +
        (row.missing ? ' · Missing on NAS' : row.source && (row.native || row.cached) ? ' · Local copy available' : '')));
      text.append(tag('small',row.steamId ? ['Steam',row.year,row.genre].filter(Boolean).join(' · ') :
        (shortNames[row.system] || systemName(row.system)) + ' · ' +
        (row.missing ? 'Missing on NAS' : size(row.size)), 'gl-card-meta'));
      main.append(cover(row),text);
      open.title = row.name;
      const recommendation = tag('span',row.steamId ? steamStatus(row) : row.recommended === 'nas' ? 'NAS' :
        row.cached || row.native ? 'Local' : 'Install locally','gl-rec');
      recommendation.title = row.reason;
      const visibility = tag('span',label(row),'gl-visibility' + (row.visible ? ' visible' : ''));
      const chevron=document.createElementNS('http://www.w3.org/2000/svg','svg');
      chevron.setAttribute('class','icon gl-chevron');
      chevron.setAttribute('aria-hidden','true');
      const arrow=document.createElementNS(chevron.namespaceURI,'use');
      arrow.setAttribute('href','#next');
      chevron.append(arrow);
      open.append(main,tag('span',size(row.size),'gl-size'),recommendation,visibility,chevron);
      open.onclick = () => edit([row],false);
      line.append(box,open);
      list.append(line);
    }
    el('rows').replaceChildren(list);
    el('empty').hidden = !!games.length;
    el('range').textContent = total ? count(page*40+1)+'–'+count(page*40+games.length)+' of '+count(total) : '0 results';
    el('page-info').textContent=el('range').textContent;
    el('prev').disabled = page === 0;
    el('next').disabled = (page+1)*40 >= total;
    updateSelection();
  }
  function mediaSummary(scan) {
    if (scan.message) return scan.message;
    if (scan.checked === undefined) return 'New games get previews and manuals automatically when available.';
    if (!scan.checked) return 'All available media is in place. Files you removed stay hidden.';
    const amount = (n, word) => count(n) + ' ' + word + (n === 1 ? '' : 's');
    return 'Last search added ' + amount(scan.video, 'preview') + ' and ' + amount(scan.manual, 'manual') +
      ' across ' + amount(scan.checked, 'game') + '.' +
      (scan.failed ? ' ' + amount(scan.failed, 'file') + ' will be retried.' : '');
  }
  function watch(result) {
    clearTimeout(timer);
    const job = result.job || {};
    running = !!(job.running || result.pending);
    const media = result.mediaJob || {};
    el('find-media').disabled = running || !!media.running;
    el('media-summary').textContent = mediaSummary(media);
    el('scan').disabled = running;
    el('refresh-steam').disabled = running;
    el('review').disabled = running;
    el('job').hidden = !running;
    el('cancel').hidden = !job.running;
    el('description').textContent = job.running ? job.message + (job.total ? ' · ' + (job.done ? size(job.done) : '0 B') + ' of ' + size(job.total) :
      job.done ? ' · ' + count(job.done) + ' games' : '') : 'Waiting for the arcade menu to refresh…';
    if (job.total) {
      el('progress').max = job.total;
      el('progress').value = job.done;
    } else el('progress').removeAttribute('value');
    if (active && (running || media.running)) timer = setTimeout(checkJob, running ? 950 : 2500);
  }
  async function checkJob() {
    try {
      const result = await request({action:'status'});
      if (!active) return;
      const wasRunning = running;
      watch(result);
      if (!running && (wasRunning || (!result.mediaJob?.running && !selected.size && !el('edit').open))) {
        const job = result.job || {};
        await browse();
        message(job.error || job.message, !!job.error);
        await refreshAdmin();
      }
    } catch (error) {
      message(error.message, true);
      if (active) timer = setTimeout(checkJob,3000);
    }
  }
  async function browse(reset = false, refreshSteam = false) {
    if (!active) return;
    const id = ++generation;
    if (reset) page = 0;
    el('rows').setAttribute('aria-busy','true');
    try {
      const next = await request({action:'browse',system:el('system').value,filter:el('filter').value,query:el('query').value,page,refreshSteam});
      if (id !== generation) return;
      if (next.version !== data?.version) selected.clear();
      data = next;
      page = data.page;
      render();
      const warning = next.job?.error || (el('system').value === 'steam' ? '' : data.warning);
      message(warning, !!warning);
      watch(next);
    } catch (error) {
      if (id === generation) message(error.message, true);
    } finally {
      if (id === generation) el('rows').removeAttribute('aria-busy');
    }
  }
  async function start(action) {
    el('scan').disabled = true;
    try {
      const result = await request({action});
      message('');
      watch(result);
      if (!running) await browse();
    } catch (error) {
      message(error.message,true);
      el('scan').disabled = running;
    }
  }
  function changePage(direction) {
    page += direction;
    browse();
    document.getElementById('game-library').scrollIntoView({block:'start'});
  }
  el('prev').onclick = () => changePage(-1);
  el('next').onclick = () => changePage(1);
  el('system').onchange = () => {
    if (el('filter').value === 'download' || (el('system').value === 'steam' && ['nas','demand'].includes(el('filter').value))) {
      el('filter').value = 'all';
    }
    browse(true);
  };
  el('filter').onchange = () => browse(true);
  el('steam').onclick = () => {
    clearTimeout(debounce);
    el('system').value = el('system').value === 'steam' ? '' : 'steam';
    el('query').value = '';
    el('filter').value = 'all';
    browse(true);
  };
  el('refresh-steam').onclick = async () => {
    el('refresh-steam').disabled = true;
    await browse(false, true);
    el('refresh-steam').disabled = running;
  };
  el('query').oninput = () => {
    clearTimeout(debounce);
    debounce = setTimeout(() => browse(true),180);
  };
  el('select').onchange = () => {
    for (const row of data.games) select(row,el('select').checked);
    updateSelection();
  };
  el('clear').onclick = () => {selected.clear(); updateSelection();};
  el('review').onclick = () => edit([...selected.values()],true);
  el('scan').onclick = () => start('scan');
  el('find-media').onclick = async () => {
    el('find-media').disabled = true;
    try {
      const result = await request({action:'find-media'});
      if (active) watch(result);
    } catch (error) {
      el('find-media').disabled = running;
      message(error.message, true);
    }
  };
  el('cancel').onclick = () => start('cancel');

  const editMetadata = window.createMetadataEditor(request, async result => {
    el('edit').close();
    watch(result);
    await browse();
    message(result.job.message);
    if (!result.pending) await refreshAdmin();
  });
  function edit(games, batch) {
    if (running) { message('Wait for this library operation to finish.'); return; }
    editing = games;
    version = data.version;
    multiple = batch && games.length > 1;
    const row = games[0];
    el('meta-open').hidden = multiple;
    el('meta-open').onclick = () => editMetadata(row, systemName(row.system), () => cover(row,true));
    el('preview').hidden = multiple;
    el('preview').replaceChildren(...(multiple ? [] : [cover(row,true)]));
    el('error').hidden = true;
    el('title').textContent = multiple ? count(games.length)+' games selected' : row.name;
    el('system-name').textContent = multiple ? 'Review selection' : systemName(row.system) + ' · ' + label(row);
    el('file').textContent = multiple ? 'Review each recommendation before applying the selection.' :
      row.steamId ? [row.developer,row.year,'Steam app '+row.steamId,row.size && size(row.size)].filter(Boolean).join(' · ') :
      [size(row.size),row.source ? 'NAS / '+row.source : row.localName].join(' · ');
    el('advice').replaceChildren();
    if (multiple) {
      for (const game of games) {
        const item = tag('details');
        item.append(tag('summary', game.name+' · '+(game.steamId ? 'Steam · '+steamStatus(game) : game.recommended==='nas'?'NAS':'Local')),
          tag('small',[systemName(game.system),game.size && size(game.size),game.reason].filter(Boolean).join(' · ')));
        el('advice').append(item);
      }
    } else if (row.steamId) {
      const controller = { full:'Full controller support', partial:'Partial controller support' }[row.controller];
      el('advice').append(tag('strong','Steam · '+steamStatus(row)), tag('p',row.reason),
        tag('p',[row.linux ? 'Linux version' : 'May require Proton',controller || 'Controller support unconfirmed'].join(' · ')));
    } else {
      const suggested = row.recommended === 'nas' ? 'Play from NAS' : canCopy(row) ? 'Install locally' : 'Play locally';
      el('advice').append(tag('strong','Recommended · '+suggested),tag('p',row.reason));
      if (row.infoStatus) {
        const title = row.matchedTitle && row.matchedTitle !== row.name ? row.matchedTitle+' · ' : '';
        el('advice').append(tag('p',title+scrapeStatus[row.infoStatus]));
      } else if (row.source && !row.native) {
        el('advice').append(tag('p','Adding this game saves its artwork and details on the arcade PC.'));
      }
    }
    const options = el('modes');
    const steamOnly = games.every(game => game.steamId);
    const install = games.some(needsInstall);
    options.replaceChildren(tag('legend',steamOnly ? 'Arcade visibility' : 'Arcade visibility and storage'));
    const choices = steamOnly ? ['steam','hide'] : [...(multiple ? ['recommended'] : []),'nas','demand','local','hide'];
    if (!multiple && row.infoStatus && row.infoStatus!=='ready') choices.push('retry');
    const recommended = steamOnly ? 'steam' : multiple ? 'recommended' : row.storage || row.recommended;
    for (const mode of choices) {
      if (mode==='nas' && !games.every(game=>game.source)) continue;
      if (mode==='demand' && !games.every(game=>game.source && !game.steamId && !game.native)) continue;
      if (mode==='local' && games.some(game=>game.steamId)) continue;
      if (mode==='hide' && games.every(game=>!game.visible)) continue;
      const label = tag('label');
      const radio = tag('input');
      radio.type='radio'; radio.name='mode'; radio.value=mode;
      radio.checked = mode === recommended;
      radio.onchange = estimate;
      const local = mode==='local' && games.every(game=>!canCopy(game));
      const title = mode==='steam' ? (install ? 'Install on arcade PC' : 'Show in arcade') : mode==='recommended' ? 'Use recommendations' : local ? 'Use local copy' : storage[mode];
      const hint = mode==='steam' ? (install ? 'New games appear on the floor and touchscreen after installation. You can close this page.' :
        'Add to the arcade floor and touchscreen. Steam checks game access.') :
        mode==='recommended' ? 'Show all selected games using the choices above.' :
        mode==='retry' ? 'Check for missing artwork and details. Keep storage and visibility unchanged.' :
        mode==='nas' ? 'Reads the game over your network. The NAS must be online.' :
        mode==='demand' ? (games.every(game=>game.cached) ?
          'Already downloaded. The arcade will reuse the local copy, even offline.' :
          'Show in the arcade now. Download and start on first play, then play offline.') :
        mode==='hide' ? 'Keep installed files, saves and profile assignments.' :
        local ? 'Play from the arcade PC, even when the NAS is offline.' : 'Copy and verify the game on the arcade PC for offline play.';
      const words = tag('span');
      words.append(tag('strong',title), tag('small',hint));
      label.append(radio,words);
      options.append(label);
    }
    estimate();
    el('edit').showModal();
    el('edit').scrollTop = 0;
  }
  function plan() {
    const mode=el('form').elements.mode.value;
    return editing.map(game => [game, mode==='recommended' ? game.recommended : mode]);
  }
  function estimate() {
    const choices = plan();
    const changes = choices.filter(([row,mode]) => mode==='hide' ? row.visible : !row.visible || mode!==row.storage ||
      (mode==='steam' && needsInstall(row)));
    const bytes = changes.reduce((n,[row,mode])=>n + (mode==='local' && canCopy(row) ? row.size : 0),0);
    const deferred = changes.reduce((n,[row,mode])=>n + (mode==='demand' && canCopy(row) ? row.size : 0),0);
    const needShare = changes.some(([row,mode]) => (mode==='nas' || (['local','demand'].includes(mode) && canCopy(row))) && (!data.online || row.missing));
    const hide = choices.every(([,mode])=>mode==='hide');
    const downloads = changes.filter(([row, mode]) => mode==='steam' && needsInstall(row));
    const estimate = bytes + downloads.reduce((n,[row])=>n + (row.installSize || 0),0);
    const error = needShare ? 'NAS source unavailable. Check the connection and scan again.' :
      changes.some(([row,mode])=>mode==='steam' && row.steamStatus==='unknown') ? 'Refresh Steam to check access to this game.' :
      (estimate || downloads.length) && estimate + 2*1024**3 > data.free ? 'Insufficient space. Reserve 2 GB on the arcade PC.' : '';
    const storageNote = downloads.length ? (downloads.some(([row])=>!row.installSize) ?
      'Steam will check disk space' : 'About '+size(estimate)+' to install') : bytes ? size(bytes)+' to copy' : '';
    el('note').textContent = choices[0][1]==='retry' ? 'Your game files and saves stay in place.' :
      (deferred ? (multiple ? size(deferred)+' if all are played. ' : size(deferred)+' on first play. ') +
        (deferred + 2*1024**3 > data.free ? 'You may need to free space before playing. ' : '') : '') +
      (multiple && downloads.length ? 'Steam will install '+downloads.length+' '+(downloads.length===1?'game':'games')+'. ' : '') +
      (storageNote ? storageNote+' · '+size(data.free)+' available. ' : '') +
      (hide ? 'Removes the cabinet from the floor and touchscreen.' : 'Restricted profiles still need permission under Profiles.');
    el('error').hidden = !error;
    el('error').textContent = error;
    el('save').disabled = !!error || !changes.length;
    el('save').textContent = !changes.length ? 'No changes' : multiple ? 'Apply to '+changes.length+' games' :
      choices[0][1]==='retry' ? 'Retry artwork and info' : hide ? 'Hide from arcade' :
      downloads.length ? (changes[0][0].visible ? 'Install game' : 'Install and add') :
      choices[0][1]==='steam' ? 'Add to arcade' : bytes ? 'Install and show' : changes[0][0].visible ? 'Change storage' : 'Show in arcade';
    return Object.fromEntries(changes.map(([row,mode])=>[row.key,mode]));
  }
  el('close').onclick = el('dismiss').onclick = () => el('edit').close();
  el('form').onsubmit = async event => {
    event.preventDefault();
    if (el('save').disabled) return;
    const changes = estimate();
    el('save').disabled = true;
    try {
      const result = await request({action:'apply',changes,version});
      selected.clear();
      el('edit').close();
      updateSelection();
      message('');
      watch(result);
      if (!running) await browse();
    } catch(error) {
      el('error').hidden=false;
      el('error').textContent=error.message;
      el('save').disabled=false;
    }
  };
  return {
    setVisible(value) {
      active = value;
      clearTimeout(timer);
      if (active) browse();
      else {generation++; clearTimeout(debounce); selected.clear(); observer.disconnect(); waiting.clear();}
    }
  };
};

