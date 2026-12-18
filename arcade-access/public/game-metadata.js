'use strict';

// The existing game dialog changes views. Its storage form stays untouched.
window.createMetadataEditor = function createMetadataEditor(request, onSaved) {
  const ui = name => document.getElementById('gl-meta-' + name);
  const dialog = document.getElementById('gl-edit');
  const storage = document.getElementById('gl-form');
  const sections = [...ui('tabs').querySelectorAll('button')];
  const types = {
    boxart: ['Front cover', 'Shown on library tiles and the tablet.'],
    image: ['Screenshot', 'Shown on the cabinet screen. A cover fills in when there’s no screenshot.'],
    marquee: ['Marquee logo', 'Shown in marquee mode. A wide logo with a transparent background works best.'],
    fanart: ['Fan art', 'A background for Batocera themes.'],
    thumbnail: ['Thumbnail', 'An alternate cover for Batocera and the library.'],
    titleshot: ['Title screen', 'The game’s opening screen.'],
    boxback: ['Back cover', 'The reverse of the game box.'],
    cartridge: ['Cartridge', 'A photo of the cartridge or disc.'],
    wheel: ['Wheel logo', 'A logo for the game selection wheel.'],
    mix: ['Composite image', 'A combined screenshot, logo and cover.'],
    map: ['Map', 'An in-game or world map.'],
    bezel: ['Bezel', 'A border for the game screen.']
  };
  const inputs = new Map();
  let game, model, originalCover, saving = false, decoding = false, session = 0;
  let pictures = {}, previewId = 0;

  let attachments = {}, localVideo = '', uploadStopped = false;
  const slots = ['video', 'manual'];
  const fileUrl = kind => '/api/admin/game-library/file/' + encodeURIComponent(game.key) + '/' + kind;
  function clearPlayer() {
    const player = ui('player');
    player.onerror = null;
    player.pause();
    player.removeAttribute('src');
    player.load();
    if (localVideo) URL.revokeObjectURL(localVideo);
    localVideo = '';
  }
  function renderFiles() {
    clearPlayer();
    for (const kind of slots) {
      const change = attachments[kind];
      const chosen = change instanceof File;
      const restoring = change === null;
      const current = restoring ? model.originalFiles[kind] : model.files[kind];
      const present = chosen || (change !== '' && !!current);
      const remove = ui(kind + '-remove'), undo = ui(kind + '-undo');
      remove.hidden = !present;
      undo.hidden = !(kind in attachments) && !custom(kind);
      undo.textContent = kind in attachments ? 'Undo' : 'Restore original';
      undo.setAttribute('aria-label', undo.textContent + ' ' + kind);
      remove.setAttribute('aria-label', 'Remove ' + kind);
      ui(kind + '-choose').textContent = (present ? 'Replace ' : 'Choose ') + (kind === 'video' ? 'video' : 'PDF');
      ui(kind + '-name').textContent = chosen ? change.name + ' · ' + (change.size / 1048576).toFixed(1) + ' MB' :
        restoring ? (current ? 'Restoring original' : 'Removing upload') : change === '' ? 'Removing on save' :
        !current ? '' : custom(kind) ? 'Saved on arcade PC' : current;
      if (kind === 'manual') {
        ui('download').hidden = !present || kind in attachments;
        if (!ui('download').hidden) ui('download').href = fileUrl(kind);
      } else {
        const player = ui('player'), hint = ui('empty-video');
        player.hidden = !present || restoring;
        hint.hidden = !player.hidden;
        hint.textContent = restoring ? 'Save to refresh the preview' : 'No video yet';
        if (!player.hidden) {
          player.onerror = () => {
            player.hidden = true;
            hint.hidden = false;
            hint.textContent = chosen ? 'This browser can’t preview the file. The arcade will check it on save.' :
              'Preview unavailable. Try replacing this video.';
          };
          if (chosen) localVideo = URL.createObjectURL(change);
          player.src = localVideo || fileUrl(kind);
        }
      }
    }
  }
  for (const kind of slots) {
    ui(kind + '-choose').onclick = () => ui(kind).click();
    ui(kind).onchange = () => {
      const file = ui(kind).files[0];
      ui(kind).value = '';
      if (!file) return;
      const video = kind === 'video', limit = video ? 256 : 64;
      if (!file.size || file.size > limit * 1048576) return showError('Choose a nonempty file up to ' + limit + ' MB.');
      if (video ? !/\.(mp4|mov|webm)$/i.test(file.name) : !/\.pdf$/i.test(file.name)) {
        return showError(video ? 'Choose an MP4, MOV or WebM video.' : 'Choose a PDF manual.');
      }
      attachments[kind] = file;
      showError();
      renderFiles();
      update();
    };
    ui(kind + '-remove').onclick = () => {
      if (model.files[kind]) attachments[kind] = '';
      else delete attachments[kind];
      showError();
      renderFiles();
      update();
    };
    ui(kind + '-undo').onclick = () => {
      if (kind in attachments) delete attachments[kind];
      else attachments[kind] = null;
      showError();
      renderFiles();
      update();
    };
  }

  ui('stop').onclick = () => {
    uploadStopped = true;
    ui('stop').disabled = true;
    ui('transfer-label').textContent = 'Stopping upload…';
  };
  function checkTransfer() {
    if (uploadStopped) throw new Error('Upload stopped. No changes were saved.');
  }
  function encodeChunk(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error('Couldn’t read the file. Choose it again.'));
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.readAsDataURL(blob);
    });
  }
  async function uploadFiles(files) {
    for (const [kind, file] of Object.entries(attachments)) {
      if (!(file instanceof File)) { files[kind] = file; continue; }
      const base = {key:game.key, version:model.version, kind};
      const progress = ui('progress');
      ui('transfer').hidden = false;
      progress.max = file.size;
      progress.value = 0;
      for (let offset = 0; offset < file.size;) {
        checkTransfer();
        const end = Math.min(offset + 1048576, file.size);
        ui('transfer-label').textContent = 'Uploading ' + kind + ' · ' + Math.floor(offset*100/file.size) + '%';
        const chunk = await encodeChunk(file.slice(offset,end));
        checkTransfer();
        const result = await request({...base, action:'upload-media', token:files[kind], offset, total:file.size, chunk});
        files[kind] = result.token;
        if (result.offset !== end) throw new Error('Transfer interrupted. Try saving again.');
        progress.value = offset = end;
      }
      progress.removeAttribute('value');
      ui('transfer-label').textContent = kind === 'video' ? 'Preparing the marquee preview…' : 'Checking the PDF…';
      for (;;) {
        checkTransfer();
        const info = await request({...base, action:'media-status', token:files[kind]});
        if (info.status === 'ready') break;
        await new Promise(resolve => setTimeout(resolve, 650));
      }
    }
    checkTransfer();
    ui('transfer').hidden = true;
  }

  function showError(message = '') {
    ui('error').hidden = !message;
    ui('error').textContent = message;
  }
  function section(name) {
    for (const button of sections) {
      const active = button.dataset.section === name;
      button.setAttribute('aria-pressed', String(active));
      ui(button.dataset.section).hidden = !active;
    }
    ui('body').scrollTop = 0;
    if (name === 'artwork') showImage();
    if (name === 'media') renderFiles();
    else clearPlayer();
  }
  sections.forEach(button => { button.onclick = () => section(button.dataset.section); });
  ui('change').onclick = () => {
    ui('kind').value = 'boxart';
    section('artwork');
    ui('kind').focus();
  };

  function display(key, value) {
    if (key === 'rating' && value && Number.isFinite(Number(value))) {
      return String(Number((Number(value) * 5).toFixed(3)));
    }
    return value || '';
  }
  function custom(key) { return model.edited.includes(key); }
  function changes() {
    const fields = {};
    for (const [key, {input}] of inputs) {
      const value = input.value;
      if (input.dataset.restore) { fields[key] = null; continue; }
      if (value === input.defaultValue && !input.validity.badInput) continue;
      if (value === display(key, model.original[key]) && custom(key)) fields[key] = null;
      else fields[key] = key === 'rating' && value ? String(Number((Number(value) / 5).toFixed(6))) : value;
    }
    return fields;
  }
  function dirty() {
    return model && (Object.keys(changes()).length || Object.keys(pictures).length || Object.keys(attachments).length);
  }
  function update() {
    ui('save').disabled = saving || decoding || !dirty();
    ui('save').textContent = saving ? 'Saving…' : 'Save metadata';
    ui('cancel').disabled = ui('close').disabled = saving;
    ui('reset').hidden = !model || !model.edited.length;
    ui('reset').disabled = saving || decoding;
    ui('body').inert = saving;
    ui('tabs').inert = saving;
    ui('upload').disabled = ui('kind').disabled = decoding;
    if (!model) return;
    for (const [key, {undo, input}] of inputs) {
      const changed = input.dataset.restore || input.value !== input.defaultValue || input.validity.badInput;
      undo.hidden = !changed && !custom(key);
      undo.textContent = changed ? 'Undo' : 'Restore';
      undo.setAttribute('aria-label', undo.textContent + ' ' + input.labels[0].textContent.toLowerCase());
    }
  }

  function addField(group, key, name, hint, type = 'text') {
    const block = document.createElement('div');
    const label = document.createElement('label');
    const input = document.createElement(key === 'desc' ? 'textarea' : 'input');
    input.id = 'gl-meta-' + key;
    input.name = key;
    label.htmlFor = input.id;
    label.textContent = name;
    if (key === 'desc') input.rows = 4;
    else input.type = type;
    if (type === 'number') Object.assign(input, {min:0, max:5, step:'any'});
    if (hint) input.placeholder = hint;
    input.maxLength = key === 'desc' ? 8000 : 256;
    input.required = key === 'name';
    input.oninput = () => { delete input.dataset.restore; showError(); update(); };
    const undo = document.createElement('button');
    undo.type = 'button';
    undo.className = 'gl-meta-undo';
    undo.onclick = () => {
      if (input.dataset.restore || input.value !== input.defaultValue || input.validity.badInput) {
        input.value = input.defaultValue;
        delete input.dataset.restore;
      } else {
        input.value = display(key, model.original[key]);
        input.dataset.restore = 'true';
      }
      input.focus();
      update();
    };
    block.append(label, undo, input);
    ui(group).append(block);
    inputs.set(key, {input, undo, section:group === 'extra' ? 'catalog' : 'details'});
  }
  addField('main','name','Title');
  addField('main','desc','Description','What’s this game about?');
  addField('main','genre','Genre','Action, Adventure');
  addField('main','players','Players','1–4');
  addField('release','developer','Developer');
  addField('release','publisher','Publisher');
  addField('release','releasedate','Release date','','date');
  addField('release','rating','Review score out of 5','0–5','number');
  addField('extra','sortname','Sort title','Title used for sorting');
  addField('extra','family','Series or family');
  addField('extra','lang','Languages','en, fr');
  addField('extra','region','Region','US');
  addField('extra','tags','Tags','Co-op, puzzle');
  addField('extra','arcadesystemname','Arcade system','Hardware platform');
  for (const [key, [label]] of Object.entries(types)) ui('kind').add(new Option(label, key));

  function imageAt(key) {
    if (!(key in pictures)) return model.images[key];
    return pictures[key] === null ? model.originalImages[key] : pictures[key];
  }
  function showCover() {
    const front = ui('front');
    if (!('boxart' in pictures)) {
      front.replaceChildren(originalCover);
    } else if (pictures.boxart) {
      const image = new Image();
      image.src = pictures.boxart;
      image.alt = 'New front cover';
      front.replaceChildren(image);
    } else {
      front.textContent = pictures.boxart === null ? 'Original cover' : 'Cover removed';
    }
  }
  async function showImage() {
    const key = ui('kind').value;
    const id = ++previewId;
    const [label, caption] = types[key];
    for (const option of ui('kind').options) {
      const slot = option.value;
      const suffix = slot in pictures ? ' · Changed' : custom(slot) ? ' · Edited' : imageAt(slot) ? ' · Available' : '';
      option.textContent = types[slot][0] + suffix;
    }
    const frame = ui('preview');
    const hasImage = !!imageAt(key);
    ui('use').textContent = caption;
    ui('upload').textContent = hasImage ? 'Replace image' : 'Choose image';
    ui('remove').hidden = !hasImage;
    ui('revert').hidden = !(key in pictures) && !custom(key);
    ui('revert').textContent = key in pictures ? 'Undo change' : 'Restore original';
    if (!hasImage) {
      frame.textContent = pictures[key] === '' ? 'Image removed' : 'No ' + label.toLowerCase() + ' yet';
      return;
    }
    frame.textContent = 'Loading preview…';
    try {
      let src = pictures[key];
      if (!src) {
        const response = await request({action:'metadata-preview', key:game.key, kind:key, original:src === null});
        if (id !== previewId) return;
        if (!response.image) throw new Error();
        src = 'data:image/jpeg;base64,' + response.image;
      }
      const image = new Image();
      image.alt = label;
      image.src = src;
      await image.decode();
      if (id === previewId) frame.replaceChildren(image);
    } catch {
      if (id === previewId) frame.textContent = 'Preview unavailable';
    }
  }
  ui('kind').onchange = () => { showError(); showImage(); };
  function setPicture(value) {
    const key = ui('kind').value;
    if (value === undefined || (value === '' && !model.images[key])) delete pictures[key];
    else pictures[key] = value;
    showError();
    showImage();
    showCover();
    update();
  }
  ui('remove').onclick = () => setPicture('');
  ui('revert').onclick = () => setPicture(ui('kind').value in pictures ? undefined : null);
  ui('upload').onclick = () => ui('file').click();
  ui('file').onchange = async () => {
    const file = ui('file').files[0];
    if (!file) return;
    ui('file').value = '';
    const id = session;
    decoding = true;
    update();
    try {
      if (!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size > 20000000) {
        throw new Error('Choose a PNG, JPEG or WebP up to 20 MB.');
      }
      const image = await createImageBitmap(file);
      try {
        if (id !== session) return;
        const canvas = document.createElement('canvas');
        const scale = Math.min(1, 1920 / Math.max(image.width, image.height));
        canvas.width = Math.max(1, Math.round(image.width * scale));
        canvas.height = Math.max(1, Math.round(image.height * scale));
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        const src = canvas.toDataURL('image/webp', .94);
        if (src.length > 3600000) throw new Error('Choose a smaller image.');
        setPicture(src);
      } finally { image.close(); }
    } catch (error) {
      if (id === session) showError(error.name === 'Error' ? error.message : 'Couldn’t open that image. Try another file.');
    } finally {
      if (id === session) { decoding = false; update(); }
    }
  };
  ui('reset').onclick = () => {
    for (const [key, {input}] of inputs) {
      input.value = custom(key) ? display(key, model.original[key]) : input.defaultValue;
      if (custom(key)) input.dataset.restore = 'true';
    }
    pictures = {};
    for (const key of model.edited) if (key in types) pictures[key] = null;
    attachments = {};
    for (const kind of slots) if (custom(kind)) attachments[kind] = null;
    if (!ui('media').hidden) renderFiles();
    showCover();
    if (!ui('artwork').hidden) showImage();
    showError();
    update();
  };

  function leave() {
    session++;
    previewId++;
    clearPlayer();
    attachments = {};
    model = null;
    pictures = {};
    originalCover = null;
    ui('front').replaceChildren();
    ui('preview').replaceChildren();
    ui('form').hidden = true;
    storage.hidden = false;
    dialog.setAttribute('aria-labelledby', 'gl-title');
  }
  async function cancel() {
    if (saving) return;
    if (dirty() && !await confirmAction('Discard metadata changes?', 'Your saved details and media will stay as they are.')) return;
    leave();
    ui('open').focus();
  }
  ui('cancel').onclick = ui('close').onclick = cancel;
  dialog.addEventListener('cancel', event => {
    if (ui('form').hidden) return;
    event.preventDefault();
    cancel();
  });
  ui('form').onsubmit = async event => {
    event.preventDefault();
    if (ui('save').disabled) return;
    for (const {input, section:name} of inputs.values()) {
      if (!input.checkValidity() || (input.required && !input.value.trim())) {
        section(name);
        input.focus();
        if (!input.reportValidity()) return;
        showError('Enter a game title.');
        return;
      }
    }
    const images = {};
    let size = 0;
    for (const [key, src] of Object.entries(pictures)) {
      images[key] = src ? src.split(',')[1] : src;
      size += images[key]?.length || 0;
    }
    if (size > 3600000) {
      showError('Too much artwork for one save. Undo an image change and add it after saving.');
      return;
    }
    saving = true;
    showError();
    update();
    const files = {};
    uploadStopped = false;
    ui('stop').disabled = false;
    ui('player').pause();
    let result;
    try {
      await uploadFiles(files);
      result = await request({action:'save-metadata', key:game.key, version:model.version, fields:changes(), images, files});
    } catch (error) {
      for (const [kind, token] of Object.entries(files)) {
        if (token) request({action:'cancel-media',key:game.key,kind,token}).catch(() => {});
      }
      showError(error.message);
      return;
    } finally { saving = false; ui('transfer').hidden = true; update(); }
    leave();
    await onSaved(result);
  };

  return async (row, system, cover) => {
    const id = ++session;
    game = row;
    model = null;
    decoding = false;
    pictures = {};
    attachments = {};
    ui('game').textContent = system + ' · ' + row.name;
    ui('form').hidden = false;
    storage.hidden = true;
    dialog.setAttribute('aria-labelledby', 'gl-meta-title');
    dialog.scrollTop = 0;
    ui('title').focus();
    ui('load').hidden = false;
    ui('tabs').hidden = true;
    sections.forEach(button => { ui(button.dataset.section).hidden = true; });
    showError();
    update();
    try {
      const result = await request({action:'metadata',key:row.key});
      if (id !== session) return;
      model = result;
      for (const [key,{input}] of inputs) {
        input.value = display(key, result.fields[key]);
        input.defaultValue = input.value;
        delete input.dataset.restore;
      }
      originalCover = cover();
      showCover();
      ui('kind').value = 'boxart';
      ui('tabs').hidden = false;
      section('details');
      update();
    } catch (error) {
      if (id === session) showError(error.message);
    } finally { if (id === session) ui('load').hidden = true; }
  };
};
