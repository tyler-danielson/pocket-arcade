'use strict';
const $ = id => document.getElementById(id);
let csrf = '', snapshot = null, setup = false, editingGames = new Set(), enrollmentToken = '', busy = false, passwordRequired = true;
let pickerLimit = 120, pickerSignature = '';
function node(tag, text, className) { const e=document.createElement(tag); if(text!==undefined)e.textContent=text; if(className)e.className=className; return e; }
function notice(message, error=false) { $('notice').textContent=message; $('notice').className=error?'error':''; $('notice').hidden=false; clearTimeout(notice.timer); notice.timer=setTimeout(()=>$('notice').hidden=true,6500); }
async function api(path, data, retry=true) {
  const response=await fetch(path,{cache:'no-store',...(data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Arcade-Control':'1','X-CSRF-Token':csrf},body:JSON.stringify(data)})});
  const result=await response.json();
  if(!passwordRequired && retry && path!=='/api/public' && [401,403].includes(response.status) && ['Sign in to manage the arcade.','Sign in again to continue.'].includes(result.message)) {
    const state=await api('/api/public',undefined,false);
    if(state.authenticated){csrf=state.csrf;return api(path,data,false);}
  }
  if(!response.ok||result.ok===false)throw new Error(result.message||'Request failed'); return result;
}
function formValues(form) { const value=Object.fromEntries(new FormData(form)); for(const input of form.querySelectorAll('input[type=checkbox]'))if(input.name)value[input.name]=input.checked; return value; }
async function run(fn) { if(busy)return; busy=true; try{await fn();}catch(e){notice(e.message,true);}finally{busy=false;} }
function confirmAction(title,text) { $('confirm-title').textContent=title; $('confirm-text').textContent=text; const d=$('confirm-dialog');d.showModal();$('confirm-no').focus();return new Promise(resolve=>{const finish=value=>{d.close();resolve(value);};$('confirm-no').onclick=()=>finish(false);$('confirm-yes').onclick=()=>finish(true);d.oncancel=event=>{event.preventDefault();finish(false);};}); }
async function initialize() {
  const state=await api('/api/public');setup=state.setup;csrf=state.csrf||'';passwordRequired=state.password_required!==false;
  $('login').hidden=state.authenticated;$('workspace').hidden=!state.authenticated;$('signout').hidden=!state.authenticated||!passwordRequired;
  $('password-form').hidden=!passwordRequired;
  $('admin-nav').hidden=$('menu-toggle').hidden=!state.authenticated;
  document.querySelectorAll('.setup-only').forEach(e=>e.hidden=!setup);
  $('login-title').textContent=setup?'Set up your arcade':'Welcome back';
  $('login-description').textContent=setup?'Enter the code shown on the Pi touchscreen, then choose your private password and recovery PIN.':'Sign in to manage profiles, cards, and game access.';
  $('login-submit').textContent=setup?'Create admin access':'Sign in';
  $('login-form').elements.password.autocomplete=setup?'new-password':'current-password';
  if(state.authenticated){
    await refresh();
    showPage();
  }else { gameLibrary.setVisible(false); connection('Admin sign-in'); }
}
$('login-form').onsubmit=event=>{event.preventDefault();run(async()=>{const result=await api(setup?'/api/setup':'/api/login',formValues(event.target));csrf=result.csrf;event.target.reset();await initialize();});};
$('signout').onclick=()=>run(async()=>{await api('/api/logout',{});snapshot=null;await initialize();});
const gameLibrary=window.createGameLibrary(data=>api('/api/admin/game-library',data),refresh);
const tabs = [...document.querySelectorAll('[data-tab]')];
function menu(open) {
  $('menu-toggle').setAttribute('aria-expanded',String(open));
}
$('menu-toggle').onclick=()=>menu($('menu-toggle').getAttribute('aria-expanded')!=='true');
$('admin-nav').onkeydown=event=>{
  if(event.key==='Escape' && $('menu-toggle').getAttribute('aria-expanded')==='true'){
    menu(false);
    $('menu-toggle').focus();
  }
};
function showPage(focus=false) {
  if ($('workspace').hidden) return;
  const current=tabs.find(button=>button.dataset.tab===location.hash.slice(1)) || tabs[0];
  for(const button of tabs) {
    button.classList.toggle('selected',button===current);
    if(button===current) button.setAttribute('aria-current','page');
    else button.removeAttribute('aria-current');
  }
  const page=current.dataset.tab;
  for(const section of document.querySelectorAll('[data-page]')){
    section.hidden=section.dataset.page!==page;
    if(focus && !section.hidden){
      const title=section.querySelector('h1');
      title.tabIndex=-1;
      title.focus({preventScroll:true});
    }
  }
  menu(false);
  gameLibrary.setVisible(page==='library');
  if(page==='settings' && $('save-arcade-display').disabled) loadDisplay(false);
  if(focus) window.scrollTo(0,0);
}
for(const button of tabs) button.onclick=()=>{
  const hash='#'+button.dataset.tab;
  if(location.hash===hash) showPage(true);
  else location.hash=hash;
};
window.addEventListener('hashchange',()=>showPage(true));
function option(select,value,label) {const o=node('option',label);o.value=value;select.append(o);}
function gameName(id) {return snapshot.games.find(g=>g.id===id)?.name||'Missing game — reassign this card';}
function icon(name) {
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('class','icon');
  svg.setAttribute('aria-hidden','true');
  const use=document.createElementNS(svg.namespaceURI,'use');
  use.setAttribute('href','#'+name);
  svg.append(use);
  return svg;
}

function connection(text,online=false) {
  const status=$('connection');
  if(status.textContent!==text)status.textContent=text;
  status.dataset.online=String(online);
}

function checks(id,items) {
  $(id).replaceChildren(...items.map(([ready,label])=>{
    const li=node('li',undefined,ready?'done':'pending');
    li.append(icon(ready?'check':'idle'),node('span',label));
    return li;
  }));
}

function renderSummary() {
  const s=snapshot, activeCards=s.cards.filter(c=>c.enabled).length;
  connection(s.connected?'Arcade connected':'Arcade offline',s.connected);
  const playing=s.playing, player=s.context?.name;
  $('mode-title').textContent=!s.connected?'Arcade offline':playing?playing.name:
    player?'Unlocked for '+player:s.enabled?'Arcade locked':'Setup mode';
  $('session-info').textContent=!s.connected?'Waiting for the arcade PC to reconnect.':
    playing?'Playing now · '+(player||'previous session'):
    s.download?.message || (player?(s.updating?'Updating the main menu…':'Ready to play') :
    s.enabled?'Waiting for a card or PIN.':'Games remain available while you finish setup.');
  $('profile-count').textContent=String(s.profiles.length);
  $('card-count').textContent=activeCards+' enabled';
  $('agent-error').textContent=s.agent.error||'';
  $('lock-now').hidden=$('lock-now').disabled=!s.enabled||!s.context||!s.connected;
  $('lock-hint').hidden=!playing||$('lock-now').hidden;
  checks('readiness',[
    [s.enabled,s.enabled?'PIN locking enabled':'PIN locking off'],
    [passwordRequired,passwordRequired?'Admin web password created':'Local network access without a password'],
    [s.settings.recovery_verified,s.settings.recovery_verified?'Recovery PIN verified':'Verify your recovery PIN in Settings'],
    [s.connected && s.agent.preflight?.ready,s.connected && s.agent.preflight?.ready?'Batocera startup checks passed':'Batocera startup checks pending']
  ]);
  checks('nfc-readiness',[
    [s.reader.ready,s.reader.ready?'Reader connected':'Reader disconnected'],
    [s.reader.sample_verified,s.reader.sample_verified?'Card scan verified':'Waiting for a card scan'],
    [activeCards,activeCards?'Enabled cards enrolled':'No enabled cards']
  ]);
  $('setup-hint').hidden=!!s.enabled;
  $('reader-hint').hidden=!!s.reader.ready && activeCards>0;
  $('reader-status').textContent=s.reader.message;$('enforcement-description').textContent=s.enabled?'Enter a profile PIN to choose who is playing or launch an allowed game. Enrolled NFC cards also work when a reader is connected.':'Verify your Admin recovery PIN, then enable locking. An NFC reader is optional.';
  $('enforcement-toggle').textContent=s.enabled?'Disable locking':'Enable locking';
  renderTouchSettings(s);
  if(enrollmentToken){const e=s.enrollment;$('scan-status').textContent=e?.uid?`Card scanned · ${e.uid}. Name it and choose what it unlocks.`:e?'Hold a card near the reader…':'Enrollment expired. Start a new scan.';$('save-card').disabled=!e?.uid;}
}
function record(title,info,note,action,edit,mark) {
  const item=node('div',undefined,'record'), name=node('div',undefined,'record-name');
  name.append(node('strong',title), node('span',info,'hint'));
  const button=node('button',action);
  button.setAttribute('aria-label',action+' · '+title);
  button.onclick=edit;
  item.append(mark,name,node('span',note,'record-note'),button);
  return item;
}

function renderProfiles() {
  $('profile-list').replaceChildren(...snapshot.profiles.map(p=>{
    const avatar=node('span',Array.from(p.name)[0]?.toUpperCase()||'','avatar');
    avatar.setAttribute('aria-hidden','true');
    const info=(p.enabled?'Enabled':'Disabled')+' · '+(p.all_games?'All installed games':p.games.length+' selected games');
    return record(p.name,info,p.has_pin?'PIN configured':'No PIN yet','Edit profile',()=>editProfile(p),avatar);
  }));
}
function editProfile(profile=null) {
  const f=$('profile-form');f.reset();f.elements.id.value=profile?.id||'';f.elements.name.value=profile?.name||'';f.elements.enabled.checked=profile?.enabled??true;f.elements.all_games.checked=!!profile?.all_games;f.elements.login_destination.value=profile?.login_destination==='systems'?'systems':'all_games';editingGames=new Set(profile?.games||[]);$('profile-search').value='';
  $('profile-pin-label').textContent=profile?.has_pin?'New PIN (leave blank to keep current PIN)':'PIN (optional)';
  pickerLimit=120;pickerSignature='';$('profile-title').textContent=profile?'Edit '+profile.name:'New profile';f.hidden=false;refreshPickerCatalog();f.scrollIntoView({behavior:'auto',block:'start'});f.elements.name.focus();
}
function pickerGames() {
  const games=[...snapshot.games],known=new Set(games.map(g=>g.id));
  for(const id of editingGames)if(!known.has(id))games.push({id,name:`Missing game · ${id}`,system:'__missing__',system_name:'Missing games',present:false,age_min:null,age_label:'Unrated',cover_url:''});
  return games;
}
function matchingPickerGames() {
  const term=$('profile-search').value.trim().toLocaleLowerCase(),system=$('profile-system').value,age=$('profile-age').value,selection=$('profile-selection').value,sort=$('profile-sort').value;
  const games=pickerGames().filter(g=>{
    const rated=Number.isInteger(g.age_min)&&g.age_min>=0,selected=editingGames.has(g.id);
    return (!term||`${g.name} ${g.system_name} ${g.system}`.toLocaleLowerCase().includes(term))&&(!system||g.system===system)&&(age===''||(age==='unrated'?!rated:rated&&g.age_min<=Number(age)))&&(selection===''||(selection==='selected'?selected:!selected));
  });
  const compare=(a,b)=>String(a||'').localeCompare(String(b||''),undefined,{numeric:true,sensitivity:'base'});
  return games.sort((a,b)=>{
    let order=0;
    if(sort==='selected')order=Number(editingGames.has(b.id))-Number(editingGames.has(a.id));
    if(sort==='system')order=compare(a.system_name,b.system_name);
    if(sort==='age')order=(Number.isInteger(a.age_min)&&a.age_min>=0?a.age_min:Infinity)-(Number.isInteger(b.age_min)&&b.age_min>=0?b.age_min:Infinity);
    return order||compare(a.name,b.name)||compare(a.system_name,b.system_name)||compare(a.id,b.id);
  });
}
function refreshPickerCatalog() {
  if($('profile-form').hidden)return;
  const signature=JSON.stringify(snapshot.games);
  if(signature===pickerSignature)return;
  pickerSignature=signature;
  const select=$('profile-system'),previous=select.value,systems=new Map(pickerGames().map(g=>[g.system,g.system_name||g.system]));
  select.replaceChildren();option(select,'','All systems');
  [...systems].sort((a,b)=>a[1].localeCompare(b[1])).forEach(([id,label])=>option(select,id,label));
  if(previous&&!systems.has(previous))option(select,previous,previous);
  select.value=previous;renderPicker(true);
}
function renderPicker(preservePosition=false) {
  $('allowlist').hidden=$('profile-form').elements.all_games.checked;
  const container=$('profile-games'),scroll=container.scrollTop,focused=container.contains(document.activeElement)?document.activeElement.dataset.gameId:null,games=matchingPickerGames(),selected=games.filter(g=>editingGames.has(g.id)).length;
  const matches=n=>n===1?'1 match':n+' matches';
  $('selected-count').textContent=`${editingGames.size} selected in total · ${selected} of ${matches(games.length)} selected`;
  $('select-matching').disabled=games.length===selected;$('clear-matching').disabled=selected===0;
  $('select-matching').textContent=games.length===1?'Select 1 match':'Select all '+matches(games.length);
  $('clear-matching').textContent='Clear '+matches(selected);
  $('picker-visible').textContent=games.length?`Showing ${Math.min(pickerLimit,games.length)} of ${games.length} matches`:'';
  $('profile-more').hidden=games.length<=pickerLimit;
  container.replaceChildren(...games.slice(0,pickerLimit).map(g=>{
    const isSelected=editingGames.has(g.id),rating=g.age_label||'Unrated',row=node('label',undefined,'profile-game-card'+(isSelected?' is-selected':'')+(!g.present?' missing':''));
    row.title=`${g.name}\n${g.system_name||g.system} · ${rating}${g.present?'':' · Missing — will not be shown'}`;
    const cover=node('span',undefined,'profile-game-cover'),fallback=node('span',undefined,'cover-placeholder');cover.setAttribute('aria-hidden','true');fallback.append(icon('games'),node('small','No cover'));cover.append(fallback);
    if(g.cover_url&&g.cover_url.startsWith('/api/admin/cover/')){const image=node('img');image.src=g.cover_url;image.alt='';image.loading='lazy';image.decoding='async';image.onerror=()=>image.remove();cover.append(image);}
    const details=node('span',undefined,'profile-game-details'),title=node('span',g.name,'profile-game-title'),systemLabel=node('span',g.system_name||g.system,'profile-game-system'),badges=node('span',undefined,'profile-game-badges'),age=node('span',rating,'age-badge');
    if(g.age_source)age.title=g.age_source;
    badges.append(age);if(!g.present)badges.append(node('span','Missing','missing-badge'));
    details.append(title,systemLabel,badges);
    const check=node('input');check.type='checkbox';check.checked=isSelected;check.dataset.gameId=g.id;check.setAttribute('aria-label',`Allow ${g.name} · ${g.system_name||g.system} · ${rating}${g.present?'':' · Missing game'}`);
    check.onchange=()=>{check.checked?editingGames.add(g.id):editingGames.delete(g.id);renderPicker(true);};
    row.append(cover,details,check);return row;
  }));
  if(!games.length)container.append(node('p','No games match these filters. Try another search or reset the filters.','picker-empty'));
  container.scrollTop=preservePosition?scroll:0;
  if(focused){const target=[...container.querySelectorAll('input')].find(input=>input.dataset.gameId===focused);(target||container).focus({preventScroll:true});}
}
$('new-profile').onclick=()=>editProfile();$('cancel-profile').onclick=()=>$('profile-form').hidden=true;
function filterPicker(){pickerLimit=120;renderPicker();}
$('profile-search').oninput=filterPicker;
for(const id of ['profile-system','profile-age','profile-selection','profile-sort'])$(id).onchange=filterPicker;
$('profile-form').elements.all_games.onchange=()=>renderPicker(true);
$('reset-picker').onclick=()=>{$('profile-search').value='';for(const id of ['profile-system','profile-age','profile-selection'])$(id).value='';$('profile-sort').value='title';filterPicker();};
$('select-matching').onclick=()=>{const games=matchingPickerGames();games.forEach(g=>editingGames.add(g.id));renderPicker(true);};
$('clear-matching').onclick=()=>{const games=matchingPickerGames();games.forEach(g=>editingGames.delete(g.id));renderPicker(true);};
$('profile-more').onclick=()=>{pickerLimit+=120;renderPicker(true);};
$('profile-form').onsubmit=e=>{e.preventDefault();return run(async()=>{const data=formValues(e.target);data.games=[...editingGames];if(!data.id)delete data.id;await api('/api/admin/profiles',data);e.target.hidden=true;e.target.reset();notice('Profile saved');await refresh();});};
function renderCards() {
  $('card-list').replaceChildren(...snapshot.cards.map(c=>{
    const target=c.kind==='profile'?(snapshot.profiles.find(p=>p.id===c.target)?.name||'Missing profile'):gameName(c.target);
    const mark=node('span',undefined,'avatar');
    mark.append(icon('card'));
    return record(c.label,(c.kind==='profile'?'Profile card':'Game card')+' · '+target,
      c.enabled?'Enabled':'Disabled','Edit card',()=>editCard(c),mark);
  }));
  if(!snapshot.cards.length)$('card-list').append(node('p','No cards enrolled yet. Connect the reader, then scan your first card.','empty'));
}
function cardTargets(selected) {const f=$('card-form'),select=f.elements.target;select.replaceChildren();option(select,'','Choose a profile or game');if(f.elements.kind.value==='profile')snapshot.profiles.forEach(p=>option(select,p.id,p.name));else snapshot.games.filter(g=>g.present).sort((a,b)=>a.name.localeCompare(b.name)).forEach(g=>option(select,g.id,`${g.name} · ${g.system_name}`));if(selected)select.value=selected;}
function editCard(card) {const f=$('card-form');f.reset();enrollmentToken='';f.elements.id.value=card.id;f.elements.label.value=card.label;f.elements.kind.value=card.kind;f.elements.enabled.checked=!!card.enabled;cardTargets(card.target);$('card-title').textContent='Edit '+card.label;$('scan-status').textContent='Card identity · '+card.uid;$('save-card').disabled=false;f.hidden=false;f.scrollIntoView({behavior:'auto'});}
$('enroll-card').onclick=()=>run(async()=>{const result=await api('/api/admin/enroll',{});enrollmentToken=result.token;const f=$('card-form');f.reset();f.elements.id.value='';cardTargets();$('card-title').textContent='New card';$('scan-status').textContent='Hold a card near the reader…';$('save-card').disabled=true;f.hidden=false;f.scrollIntoView({behavior:'auto'});});
$('card-form').elements.kind.onchange=()=>cardTargets();
$('cancel-card').onclick=()=>run(async()=>{if(enrollmentToken)await api('/api/admin/cancel-enroll',{});enrollmentToken='';$('card-form').hidden=true;});
$('card-form').onsubmit=e=>{e.preventDefault();run(async()=>{const data=formValues(e.target);if(!data.id){delete data.id;data.enrollment=enrollmentToken;}await api('/api/admin/cards',data);enrollmentToken='';e.target.hidden=true;notice('Card saved');await refresh();});};
function renderGames(){
  const term=$('game-search').value.trim().toLowerCase();
  const games=snapshot.games.filter(g=>[g.name,g.system,g.system_name,g.relative].join(' ').toLowerCase().includes(term));
  const rows=games.slice(0,300).map(g=>{
    const row=node('div',undefined,'game-row'+(!g.present?' missing':''));
    const info=node('div');
    info.append(node('strong',g.name),node('small',g.relative));
    const status=!g.present?'Hidden or missing':g.storage==='nas'?'NAS':g.storage==='demand'?'On demand':'Local';
    row.append(info,node('span',g.system_name||g.system,'system-name'),node('span',status,'source-label'));
    return row;
  });
  $('game-count').textContent=games.length>300?'First 300 of '+games.length+' matches':games.length+' '+(games.length===1?'entry':'entries');
  if(!games.length)rows.push(node('p',term?'No matches. Try another title, system or filename.':'Refresh the game list to check Batocera for games.','empty'));
  if(games.length>300)rows.push(node('p','Search to narrow the list.','empty'));
  $('game-list').replaceChildren(...rows);
}
$('game-search').oninput=renderGames;$('refresh-games').onclick=()=>run(async()=>{const r=await api('/api/admin/catalog',{});notice(`${r.count} installed games found`);await refresh();});
const touchForm = $('touchpanel-form');
function routeLabel(ratio) {
  const [town, games] = ratio.split(':').map(Number);
  if (!games) return 'Town only';
  if (!town) return 'Cabinets only';
  if (games > 1) return games + ' cabinets per town stop';
  return town === 1 ? 'Alternate town and cabinet' : town + ' town stops per cabinet';
}
const pauseLabel = ms => ms / 1000 + ' seconds';
const clockLabel = hour => (hour % 12 || 12) + (hour < 12 ? ' AM' : ' PM');
const scenes = {clock:'Follow local clock', morning:'Morning', day:'Afternoon', sunset:'Sunset', night:'Night', original:'Original lighting'};
const touchFields = {
  town_light: ['light', 'Time of day', scenes],
  sunrise: ['light', 'Sunrise', clockLabel],
  sunset: ['light', 'Sunset', clockLabel],
  town_season: ['light', 'Season', {calendar:'Follow local calendar', spring:'Spring', summer:'Summer', fall:'Fall', winter:'Winter'}],
  town_weather: ['light', 'Weather', {auto:'Automatic', clear:'Clear', breeze:'Breezy', rain:'Rain', snow:'Snow'}],
  daily_game: ['daily', 'Featured game', {rotate:'Rotate daily', off:'Off'}],
  daily_poster: ['daily', 'Town posters', {true:'Show at arcades', false:'Hide posters'}],
  daily_every: ['daily', 'Extra tour visits', n => n ? 'Every ' + n + ' cabinet stops' : 'Normal rotation'],
  attract_seconds: ['tour', 'Start when idle', s => !s ? 'Off' : s === 30 ? 'After 30 seconds' : s === 60 ? 'After 1 minute' : 'After ' + s/60 + ' minutes'],
  tour_route: ['tour', 'Tour route', routeLabel],
  brightness: ['tour', 'Idle marquee brightness', n => n + '%'],
  sight_ms: ['tour', 'Outdoor pause', pauseLabel],
  shop_ms: ['tour', 'Shop pause', pauseLabel],
  cabinet_ms: ['tour', 'Cabinet pause', pauseLabel],
  attract_media: ['idle', 'Idle cabinet display', {previews:'Art and muted previews', artwork:'Artwork only', marquee:'Marquee logos'}],
  slide_seconds: ['idle', 'Time per slide', s => s + ' seconds'],
  match_cabinet: ['idle', 'During cabinet visits', {true:'Show the matching game', false:'Keep rotating games'}],
  browse: ['display', 'While browsing', {floor:'Floor map', town:'Town map'}],
  nearby: ['display', 'At a cabinet', {artwork:'Full-screen artwork', marquee:'Marquee logo', information:'Game Info', map:'Stay on map'}],
  playing: ['display', 'In game', {information:'Game Info', controls:'Controls', artwork:'Full-screen artwork', marquee:'Marquee logo'}],
  sounds: ['display', 'Touch sounds', {true:'Soft arcade clicks', false:'Off'}],
  art_delay_ms: ['display', 'Cabinet delay', ms => ms === 1000 ? '1 second' : ms ? ms/1000 + ' seconds' : 'Immediately'],
  bars_seconds: ['display', 'Hide artwork bars', s => s ? 'After ' + s + ' seconds' : 'Keep visible'],
  confirm_exit: ['session', 'Confirm game exit', {true:'Ask before exit', false:'Exit on tap'}],
  show_locked: ['session', 'Restricted games', {true:'Show with locks', false:'Hide for player'}],
};
// Rebuild the pin menu only when the inventory changes, never on every poll.
let dayPlan, dayGames = new Map(), dayMenuKey = '';
function setupDay(s) {
  dayPlan = s.settings.day;
  const eligible = new Set(dayPlan.ids);
  const games = s.games.filter(g => eligible.has(g.id));
  const key = JSON.stringify([s.touchpanel.daily_game, games.map(g => [g.id,g.name,g.system_name,g.cover_url])]);
  if (dayMenuKey === key) return;
  dayMenuKey = key;
  dayGames = new Map(games.map(g => [g.id, g]));
  const menu = touchForm.elements.daily_game;
  menu.querySelector('optgroup')?.remove();
  const pins = node('optgroup');
  pins.label = 'Pin until changed';
  const pin = s.touchpanel.daily_game;
  if (!['rotate','off'].includes(pin) && !dayGames.has(pin)) option(pins, JSON.stringify(pin), 'Missing game · rotating');
  for (const game of games.sort((a,b) => a.name.localeCompare(b.name))) {
    option(pins, JSON.stringify(game.id), game.name + ' · ' + (game.system_name || game.system));
  }
  if (pins.children.length) menu.append(pins);
}
function previewDay(fields, tourOff, cabinets) {
  const read = name => JSON.parse(fields[name].value);
  const scene = read('town_light'), clock = scene === 'clock', minutes = dayPlan.minute;
  fields.sunrise.disabled = fields.sunset.disabled = !clock;
  const sky = $('day-sky');
  sky.style.setProperty('--dawn', read('sunrise') / 24 * 100 + '%');
  sky.style.setProperty('--dusk', read('sunset') / 24 * 100 + '%');
  sky.style.setProperty('--clock', minutes / 1440 * 100 + '%');
  sky.dataset.scene = scene;
  const hour = Math.floor(minutes / 60);
  $('day-clock').textContent = clock ? (hour%12 || 12) + ':' + String(minutes%60).padStart(2, '0') +
    (hour < 12 ? ' AM' : ' PM') + ' at the arcade' : scenes[scene];
  const pick = read('daily_game'), off = pick === 'off';
  fields.daily_poster.disabled = off;
  fields.daily_every.disabled = off || tourOff || !cabinets;
  const pinned = dayGames.get(pick), game = pinned || dayGames.get(dayPlan.rotation);
  $('day-feature').hidden = off;
  if (off) return;
  const cover = $('day-cover');
  const coverKey = game?.cover_url || 'placeholder';
  if (cover.dataset.src !== coverKey) {
    cover.dataset.src = coverKey;
    cover.replaceChildren(icon('games'));
    if (coverKey.startsWith('/api/admin/cover/')) {
      const image = node('img');
      image.alt = '';
      image.onload = () => { if (cover.dataset.src === coverKey) cover.replaceChildren(image); };
      image.src = coverKey;
    }
  }
  $('day-title').textContent = game?.name || 'No games available';
  $('day-caption').textContent = game ? (game.system_name || game.system) +
    (pinned ? ' · Pinned until changed' : ' · Next pick at midnight') : 'Add games in Game Library to start the rotation.';
}
function fillTouch(values, seconds) {
  for (const [key, value] of Object.entries(values)) touchForm.elements[key].value = JSON.stringify(value);
  touchForm.elements.minutes.value = seconds/60;
  updateTouchInputs();
}
function updateTouchInputs() {
  const fields = touchForm.elements;
  const off = fields.attract_seconds.value === '0';
  const [town, games] = JSON.parse(fields.tour_route.value).split(':').map(Number);
  const match = games && fields.match_cabinet.value === 'true';
  previewDay(fields, off, games);
  fields.art_delay_ms.disabled = fields.nearby.value === '"map"';
  fields.tour_route.disabled = fields.brightness.disabled = fields.attract_media.disabled = off;
  fields.sight_ms.disabled = fields.shop_ms.disabled = off || !town;
  fields.cabinet_ms.disabled = fields.match_cabinet.disabled = off || !games;
  fields.slide_seconds.disabled = off || !games || match;
  $('touch-tour-hint').textContent = off ? 'Attract mode is off on the arcade, tablet and Pi.' :
    !games ? 'The tablet and Pi follow the tour on the map.' :
    match ? 'The map follows the walk. The matching game appears when the players reach its cabinet.' :
    'The map follows the walk. Slides rotate only while the players stop at a cabinet.';
}
function renderTouchSettings(s) {
  if (!s.settings.touch_choices || touchForm.dataset.editing) return;
  if (!touchForm.dataset.built) {
    for (const [key, [section, label, names]] of Object.entries(touchFields)) {
      const field = node('label', label), select = node('select');
      select.name = key;
      const choices = [...s.settings.touch_choices[key]];
      if (typeof choices[0] === 'number') choices.sort((a, b) => a - b);
      if (key === 'tour_route') choices.sort((a, b) => {
        const ratio = route => { const [town, games] = route.split(':'); return town / games; };
        return ratio(b) - ratio(a);
      });
      for (const v of choices) {
        option(select, JSON.stringify(v), typeof names === 'function' ? names(v) : names[v]);
      }
      field.append(select);
      $('touch-' + section).append(field);
    }
    touchForm.dataset.built = 'true';
  }
  setupDay(s);
  fillTouch(s.touchpanel, s.settings.idle_seconds);
  $('touch-save').disabled = true;
}
function editTouch() {
  touchForm.dataset.editing = 'true';
  updateTouchInputs();
  $('touch-save').disabled = false;
  $('touch-status').textContent = 'Unsaved changes';
}
touchForm.oninput = editTouch;
$('touch-reset').onclick = () => {
  fillTouch(snapshot.settings.touch_defaults, 300);
  editTouch();
};
touchForm.onsubmit = event => {
  event.preventDefault();
  run(async () => {
    const fields = touchForm.elements;
    const touchpanel = Object.fromEntries(Object.keys(touchFields).map(k => [k, JSON.parse(fields[k].value)]));
    const idle_seconds = Math.round(Number(fields.minutes.value) * 60);
    await api('/api/admin/touchpanel', {touchpanel, idle_seconds});
    delete touchForm.dataset.editing;
    $('touch-status').textContent = '';
    notice('Arcade settings saved');
    await refresh();
  });
};
$('recovery-form').onsubmit=e=>{e.preventDefault();run(async()=>{await api('/api/admin/recovery-check',formValues(e.target));e.target.reset();notice('Recovery PIN verified');await refresh();});};
$('password-form').onsubmit=e=>{e.preventDefault();run(async()=>{await api('/api/admin/password',formValues(e.target));e.target.reset();notice('Password changed. Sign in again.');await initialize();});};
$('enforcement-toggle').onclick=()=>run(async()=>{const enabled=!snapshot.enabled;if(!await confirmAction(enabled?'Enable arcade locking?':'Disable arcade locking?',enabled?'The arcade will return to a locked menu. Enter a profile PIN, then choose a player or game. NFC cards can be added later.':'All installed games will be available while access control is off.'))return;await api('/api/admin/enforcement',{enabled});notice(enabled?'Locking enabled':'Locking disabled');await refresh();});
$('restore-backup').onclick=()=>run(async()=>{const file=$('restore-file').files[0];if(!file)throw new Error('Choose a backup file first.');if(file.size>4_000_000)throw new Error('Backup is too large.');const data=JSON.parse(await file.text());if(!await confirmAction('Restore arcade settings?','This replaces profiles, favorites, cards, allowlists, touchpanel settings and the idle timeout. The current web password stays the same. A backup of the previous settings is kept on the Pi.'))return;await api('/api/admin/restore',data);$('restore-file').value='';notice('Backup restored. Verify your recovery PIN again.');await refresh();});
$('lock-now').onclick=()=>run(async()=>{await api('/api/panel/lock',{});notice('Confirm on the touchscreen to lock the arcade.');await refresh();});
const shortDate = new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric'});
const shortTime = new Intl.DateTimeFormat(undefined,{hour:'numeric',minute:'2-digit'});
function duration(seconds) {
  const hours=Math.floor(seconds/3600),minutes=Math.floor(seconds%3600/60);
  return (hours?hours+'h ':'')+(hours||minutes?minutes+'m ':'')+seconds%60+'s';
}
function renderRecent(names) {
  const seen=new Set(), games=new Map(snapshot.games.map(g=>[g.id,g])), rows=[];
  for(const h of snapshot.history){
    const d=h.data;
    if(h.event!=='game_ended'||!d.name||seen.has(d.game||d.name)) continue;
    seen.add(d.game||d.name);
    const game=games.get(d.game), date=new Date(h.time*1000);
    const row=node('div',undefined,'recent-row'),cover=node('span',undefined,'recent-cover');
    cover.append(icon('games'));
    if(game?.cover_url?.startsWith('/api/admin/cover/')){
      const image=node('img');
      image.alt='';
      image.onload=()=>cover.replaceChildren(image);
      image.src=game.cover_url;
    }
    const info=node('div',undefined,'recent-info'),when=node('div',undefined,'recent-time');
    info.append(node('strong',d.name),node('span',[game?.system_name || game?.system,names.get(d.profile)].filter(Boolean).join(' · '),'hint'));
    const stamp=node('time',shortDate.format(date)+' · '+shortTime.format(date),'hint');
    stamp.dateTime=date.toISOString();
    when.append(node('span',d.seconds!==undefined?duration(d.seconds):''),stamp);
    row.append(cover,info,when);
    rows.push(row);
    if(rows.length===5)break;
  }
  if(!rows.length)rows.push(node('p','Games appear here after a play session ends.','empty'));
  $('recent-games').replaceChildren(...rows);
}

function renderHistory() {
  const names=new Map(snapshot.profiles.map(p=>[p.id,p.name]));
  renderRecent(names);
  const rows=snapshot.history.map(h=>{
    const row=node('div',undefined,'history-row'),date=new Date(h.time*1000);
    const when=node('time',date.toLocaleDateString()+' · '+shortTime.format(date));
    when.dateTime=date.toISOString();
    when.title=date.toLocaleString();
    const d=h.data;
    const label=h.event.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
    const detail=[d.name,names.get(d.profile)||d.profile,d.context?.name,d.reason].filter(Boolean).join(' · ');
    row.append(when,node('strong',label),node('span',detail),node('span',d.seconds!==undefined?duration(d.seconds):'','play-time'));
    return row;
  });
  if(!rows.length)rows.push(node('p','Card scans, game sessions and settings changes will appear here.','empty'));
  $('history-list').replaceChildren(...rows);
}

async function refresh(){
  const old=snapshot;
  snapshot=await api('/api/admin');
  const changed=key=>!old||JSON.stringify(old[key])!==JSON.stringify(snapshot[key]);
  const profiles=changed('profiles'), games=changed('games');
  renderSummary();
  if(profiles)renderProfiles();
  if(profiles||games||changed('cards'))renderCards();
  if(games)renderGames();
  if(profiles||games||changed('history'))renderHistory();
  refreshPickerCatalog();
}
const displayChoices={marqueeSize:['Marquee lettering',[['maximum','Maximum'],['larger','Larger'],['large','Large']]],marqueeScroll:['Scrolling titles',[[true,'On'],[false,'Off']]],marqueeSpeed:['Scroll speed',[['slow','Slow'],['normal','Normal'],['fast','Fast']]],screenArtwork:['Screen artwork',[[true,'On'],[false,'Off']]],floorNames:['Floor game names',[[false,'Off'],[true,'On']]],floorOpacity:['Floor name opacity',[[.3,'30%'],[.45,'45%'],[.6,'60%'],[.75,'75%'],[1,'100%']]],defaultZoom:['Default zoom',[[.75,'75%'],[1,'100%'],[1.25,'125%'],[1.5,'150%'],[1.65,'165%']]]};
for(const [key,[label,choices]] of Object.entries(displayChoices)){const field=node('label',label),select=node('select');select.name=key;select.disabled=true;for(const [value,text] of choices)option(select,JSON.stringify(value),text);field.append(select);$('arcade-display-fields').append(field);}
async function loadDisplay(feedback){
  const load=$('load-arcade-display');
  if(load.disabled)return;
  load.disabled=true;
  $('display-error').textContent='';
  load.textContent='Loading…';
  try{
    const result=await api('/api/admin/arcade-display');
    for(const [key,value] of Object.entries(result.settings)){
      const field=$('arcade-display-form').elements[key];
      if(field){field.value=JSON.stringify(value);field.disabled=false;}
    }
    $('save-arcade-display').disabled=false;
    if(feedback)notice('Arcade display settings loaded');
  }catch(e){
    $('display-error').textContent='Could not load display settings. '+e.message;
  }finally{
    load.disabled=false;
    load.textContent=$('save-arcade-display').disabled?'Load display settings':'Reload settings';
  }
}
$('load-arcade-display').onclick=()=>loadDisplay(true);
$('arcade-display-form').onsubmit=e=>{e.preventDefault();run(async()=>{const settings=Object.fromEntries(Object.entries(formValues(e.target)).map(([key,value])=>[key,JSON.parse(value)]));await api('/api/admin/arcade-display',settings);notice('Display settings saved on the arcade');});};
initialize().catch(e=>notice(e.message,true));setInterval(()=>{if(snapshot&&!busy&&!document.hidden)refresh().catch(()=>{connection('Reconnecting…');});},4000);
