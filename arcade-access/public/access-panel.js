'use strict';
(() => {
  const $=id=>document.getElementById(id);let state=null,pin='',dismissed=false,pendingToken='',csrf='',sending=false,lastActivity=0,errorUntil=0,errorMessage='',informationOpen=false,available=false,focusCancel=false;
  let selectionToken='',selectionView='choose',selectionSignature='',selectionLimit=60,selectionNeedsFocus=false,searchKeyboardOpen=false;
  let pinEntryActive=false,pinHelpOpen=false,pinRequested=false,pinGame=null;
  const releaseInputMessage='Release the sticks and buttons to continue.';
  function controllerIndicator(id){const item=document.createElement('span');item.id=id;item.className='controller-status';item.dataset.state='unavailable';item.textContent='Checking controls…';item.setAttribute('role','status');item.setAttribute('aria-live','polite');item.setAttribute('aria-atomic','true');return item;}
  const controllerStatus=controllerIndicator('access-controller-status'),pinControllerStatus=controllerIndicator('access-pin-controller-status');pinControllerStatus.hidden=true;document.body.dataset.controllerStatus='true';
  const badge=document.createElement('button');badge.id='access-badge';badge.textContent='ENTER PIN';
  function requestPin(game = null) {
    if (sending || badge.disabled || pinRequested) return;
    dismissed = false;
    errorUntil = 0;
    pinRequested = true;
    pinGame = game;
    render();
    notifyLibrary();
  }
  function clearPinRequest() {
    pinGame = null;
    pinRequested = false;
    pin = '';
    $('access-pin').value = '';
  }
  badge.onclick = () => requestPin();
  document.addEventListener('arcade-library-pin', event => requestPin(event.detail));
  const lock=document.createElement('button');lock.id='access-lock';lock.type='button';lock.textContent='Lock Arcade';lock.disabled=true;
  lock.onclick=()=>{if(lock.disabled||!state)return;if(!state.enabled){informationOpen=true;render();return;}return act('/api/panel/lock',{});};
  document.querySelector('header').append(controllerStatus,badge,lock);
  const overlay=document.createElement('div');overlay.id='access-overlay';overlay.hidden=true;
  overlay.innerHTML='<div id="access-setup"><h1>Make this arcade yours</h1><p>Open <strong>http://ArcadeCompanion.local:8088/admin</strong> on your phone or computer.</p><p>Use this setup code to create your admin password:</p><strong id="access-code"></strong><p>Set up profiles and verify your recovery PIN before turning on locking. NFC cards are optional.</p><button id="access-continue" class="primary">Continue using arcade</button></div><div class="unlock" id="access-unlock" role="dialog" aria-modal="true" aria-labelledby="access-heading"><div class="pin-entry"><h1 id="access-heading" tabindex="-1">Enter PIN</h1><input id="access-pin" type="password" readonly aria-label="PIN" placeholder="••••••"><div id="access-keypad"></div><p id="access-message" role="status" aria-live="polite" hidden></p></div><button id="access-pin-help" type="button" aria-label="Help with PIN entry" aria-expanded="false" aria-controls="access-pin-help-popover">?</button><div id="access-pin-help-popover" role="region" aria-label="PIN help" hidden><p>Enter your profile PIN, then choose a player or game. Cards also work when a reader is connected.</p><p>Need a PIN? Ask the arcade admin.</p><button id="access-pin-help-close" type="button">Got it</button></div></div><section id="access-selection" hidden aria-labelledby="access-selection-title"><div class="selection-heading"><div><h1 id="access-selection-title" tabindex="-1">Choose how to play</h1><p id="access-selection-profile"></p></div><div class="selection-navigation"><button id="access-selection-back" type="button" hidden>Back</button><button id="access-selection-cancel" type="button">Cancel</button></div></div><p id="access-selection-help"></p><div id="access-selection-options"><button id="access-choose-profile" type="button"><svg class="ui-icon" aria-hidden="true"><use href="#tp-people"/></svg><strong>Who’s playing?</strong><small>Open a player’s game list</small></button><button id="access-choose-game" type="button"><svg class="ui-icon" aria-hidden="true"><use href="#tp-games"/></svg><strong>Choose a game</strong><small>Play one game, then lock again</small></button></div><div id="access-selection-profiles" hidden><div id="access-profile-list"></div></div><div id="access-selection-games" hidden><div class="selection-search"><label for="access-game-search">Find a game</label><input id="access-game-search" type="search" placeholder="Title or system" autocomplete="off"><span id="access-game-count" role="status" aria-live="polite"></span></div><div id="access-game-list" tabindex="-1" aria-label="Available games"></div><button id="access-games-more" type="button" hidden>Show more games</button></div></section>';
  document.body.append(overlay);
  $('access-unlock').append(pinControllerStatus);
  const pinBack=document.createElement('button');pinBack.id='access-pin-back';pinBack.type='button';
  pinBack.onclick=()=>{if(sending)return;clearPinRequest();errorUntil=0;render();notifyLibrary();};
  $('access-unlock').append(pinBack);
  const dialog=document.createElement('dialog');dialog.id='access-confirm';dialog.setAttribute('aria-labelledby','access-confirm-title');dialog.setAttribute('aria-describedby','access-confirm-description');dialog.innerHTML='<h2 id="access-confirm-title"></h2><p id="access-confirm-description"></p><p id="access-confirm-message" role="alert" hidden></p><div class="actions"><button id="access-cancel" type="button">Cancel</button><button id="access-go" type="button" class="primary">Confirm</button></div>';document.body.append(dialog);
  const notice=document.createElement('div');notice.id='access-notice';notice.setAttribute('role','status');notice.setAttribute('aria-live','polite');notice.hidden=true;document.body.append(notice);
  const pinBackground=[document.querySelector('header'),document.querySelector('main'),document.querySelector('footer'),$('control-confirm')].filter(Boolean).map(item=>({item,wasInert:false}));
  function renderPinHelp(){const show=pinEntryActive&&pinHelpOpen;$('access-pin-help-popover').hidden=!show;$('access-pin-help').setAttribute('aria-expanded',String(show));}
  function dismissPinHelp(){pinHelpOpen=false;renderPinHelp();if(pinEntryActive)$('access-pin-help').focus({preventScroll:true});}
  $('access-pin-help').onclick=()=>{if(!pinEntryActive)return;pinHelpOpen=!pinHelpOpen;renderPinHelp();};$('access-pin-help-close').onclick=dismissPinHelp;
  document.addEventListener('keydown',event=>{if(pinEntryActive&&pinHelpOpen&&event.key==='Escape'){event.preventDefault();dismissPinHelp();}});
  function renderPinMode(active){
    const entering=active&&!pinEntryActive;
    if(active!==pinEntryActive){for(const background of pinBackground){if(active){background.wasInert=!!background.item.inert;background.item.inert=true;if(background.item.tagName==='DIALOG'&&background.item.open)background.item.close();}else background.item.inert=background.wasInert;}pinEntryActive=active;}
    if(!active)pinHelpOpen=false;
    document.body.dataset.pinEntry=String(active);overlay.dataset.mode=active?'pin':'';renderPinHelp();
    controllerStatus.hidden=active;pinControllerStatus.hidden=!active;
    if(active)notice.hidden=true;
    if(entering&&!dialog.open)$('access-heading').focus({preventScroll:true});
  }
  const nativeFetch=window.fetch.bind(window);
  // Admin preview uses the same CSRF protection as the admin application.
  window.fetch=(input,options={})=>{if(options.method==='POST'&&new URL(typeof input==='string'?input:input.url,location.origin).origin===location.origin){options={...options,headers:{...options.headers,'X-CSRF-Token':csrf}};}return nativeFetch(input,options);};
  nativeFetch('/api/public').then(r=>r.json()).then(d=>{csrf=d.csrf||'';}).catch(()=>{});
  async function post(path,data){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Arcade-Control':'1'},body:JSON.stringify(data)});const d=await r.json();if(!r.ok||d.ok===false)throw new Error(d.message||'Please try again');return d;}
  async function act(path,data){if(sending)return;sending=true;errorUntil=0;render();try{await post(path,data);pin='';$('access-pin').value='';await refresh();}catch(e){errorMessage=e.message;errorUntil=Date.now()+5000;pin='';$('access-pin').value='';}finally{sending=false;render();}}
  function submitPin() {
    if (pinGame) {
      return act('/api/panel/library/launch', { game: pinGame.id, version: pinGame.version, pin });
    }
    return act('/api/panel/pin', { pin });
  }
  for(const key of ['1','2','3','4','5','6','7','8','9','Clear','0','⌫','Continue']){const button=document.createElement('button');button.textContent=key;button.type='button';if(key==='⌫')button.setAttribute('aria-label','Backspace');if(key==='Continue'){button.className='primary';button.id='access-pin-continue';}button.onclick=()=>{if(button.disabled)return;if(key==='Continue')return submitPin();pin=key==='Clear'?'':key==='⌫'?pin.slice(0,-1):pin.length<12?pin+key:pin;$('access-pin').value=pin;render();};$('access-keypad').append(button);}
  $('access-continue').onclick=()=>{dismissed=true;render();};
  const element=(tag,text,className)=>{const item=document.createElement(tag);if(text!==undefined)item.textContent=text;if(className)item.className=className;return item;};
  const searchInput=$('access-game-search'),searchKeyboard=element('div');searchKeyboard.id='access-search-keyboard';searchKeyboard.hidden=true;searchKeyboard.setAttribute('role','group');searchKeyboard.setAttribute('aria-label','Game search keyboard');$('access-selection-games').append(searchKeyboard);
  searchInput.inputMode='none';searchInput.setAttribute('aria-controls','access-search-keyboard');searchInput.setAttribute('aria-expanded','false');
  for(const keys of ['1234567890'.split(''),'qwertyuiop'.split(''),'asdfghjkl'.split(''),[...'zxcvbnm','Backspace'],['Clear','Space','Done']]){
    const row=element('div',undefined,'search-keyboard-row');
    for(const key of keys){const button=element('button',key==='Backspace'?'⌫':key.length===1?key.toUpperCase():key,'search-key');button.type='button';button.dataset.key=key;button.setAttribute('aria-label',key==='Space'?'Space':key==='Backspace'?'Backspace':key==='Done'?'Done typing':key==='Clear'?'Clear search':key.toUpperCase());button.onpointerdown=event=>event.preventDefault();button.onclick=()=>typeSearchKey(key);row.append(button);}
    searchKeyboard.append(row);
  }
  function openSearchKeyboard(){if(sending||selectionView!=='games'||!selectionToken||searchKeyboardOpen)return;searchKeyboardOpen=true;renderSelection();}
  function hideSearchKeyboard(){searchKeyboardOpen=false;renderSelection();$('access-game-list').focus({preventScroll:true});}
  searchInput.onclick=openSearchKeyboard;searchInput.onfocus=openSearchKeyboard;
  searchInput.onkeydown=event=>{if(event.key==='Escape'||event.key==='Enter'){event.preventDefault();hideSearchKeyboard();}};
  function typeSearchKey(key){
    if(sending||!searchKeyboardOpen||selectionView!=='games'||!selectionToken||state?.selection?.token!==selectionToken)return;
    if(key==='Done'){hideSearchKeyboard();return;}
    const value=searchInput.value,start=searchInput.selectionStart??value.length,end=searchInput.selectionEnd??start;
    let next,caret;
    if(key==='Clear'){next='';caret=0;}
    else if(key==='Backspace'){const from=start===end?Math.max(0,start-1):start;next=value.slice(0,from)+value.slice(end);caret=from;}
    else{const text=key==='Space'?' ':key;next=value.slice(0,start)+text+value.slice(end);caret=start+text.length;}
    searchInput.value=next;searchInput.focus({preventScroll:true});searchInput.setSelectionRange(caret,caret);selectionLimit=60;renderSelection(true);
  }
  function renderSearchKeyboard(){const show=searchKeyboardOpen&&selectionView==='games'&&!!selectionToken;searchKeyboard.hidden=!show;$('access-selection').dataset.keyboard=show?'open':'closed';searchInput.setAttribute('aria-expanded',String(show));searchKeyboard.querySelectorAll('button').forEach(button=>button.disabled=sending);}
  function selectionScreen(view){if(sending||!state?.selection)return;searchKeyboardOpen=false;selectionView=view;selectionSignature='';renderSelection(true);$('access-selection-title').focus();}
  $('access-choose-profile').onclick=()=>selectionScreen('profiles');$('access-choose-game').onclick=()=>selectionScreen('games');$('access-selection-back').onclick=()=>selectionScreen('choose');
  $('access-selection-cancel').onclick=()=>{if(!sending&&available&&selectionToken){searchKeyboardOpen=false;return act('/api/panel/selection-cancel',{token:selectionToken});}};
  $('access-game-search').oninput=()=>{selectionLimit=60;renderSelection(true);};
  $('access-games-more').onclick=()=>{selectionLimit+=60;renderSelection();};
  function selectChoice(kind,target,token){
    const selection=state?.selection,items=kind==='profile'?selection?.profiles:selection?.games;
    if(sending||!available||!state?.enabled||!state.connected||state.closing||!selection||token!==selectionToken||token!==selection.token||!Array.isArray(items)||!items.some(item=>item.id===target))return;
    searchKeyboardOpen=false;return act('/api/panel/select',{token,kind,target});
  }
  function renderSelection(resetScroll=false){
    const selection=state.enabled?state.selection:null;
    if(!selection){if(selectionToken){selectionToken='';selectionView='choose';selectionSignature='';selectionLimit=60;selectionNeedsFocus=false;$('access-game-search').value='';$('access-profile-list').replaceChildren();$('access-game-list').replaceChildren();}searchKeyboardOpen=false;renderSearchKeyboard();return;}
    if(selection.token!==selectionToken){selectionToken=selection.token;selectionView='choose';selectionSignature='';selectionLimit=60;selectionNeedsFocus=true;searchKeyboardOpen=false;$('access-game-search').value='';pin='';$('access-pin').value='';}
    const token=selectionToken,disabled=sending||!available||!state.connected||state.closing;
    $('access-selection-profile').textContent=selection.profile_name;$('access-selection-profile').title=selection.profile_name;
    $('access-selection-title').textContent=selectionView==='profiles'?'Who’s playing?':selectionView==='games'?'Choose a game':'Choose how to play';
    $('access-selection-help').textContent=selectionView==='profiles'?'Choose whose games appear on the main arcade.':selectionView==='games'?'Tap a game to start. The arcade locks again when you exit.':'The main arcade stays locked until you choose.';
    $('access-selection-options').hidden=selectionView!=='choose';$('access-selection-profiles').hidden=selectionView!=='profiles';$('access-selection-games').hidden=selectionView!=='games';$('access-selection-back').hidden=selectionView==='choose';
    $('access-selection-back').disabled=sending;$('access-selection-cancel').disabled=sending||!available;$('access-choose-profile').disabled=sending;$('access-choose-game').disabled=sending;
    const term=$('access-game-search').value.trim().toLocaleLowerCase(),signature=JSON.stringify([selection,selectionView,term,selectionLimit]);
    if(signature!==selectionSignature){
      selectionSignature=signature;
      const compare=(a,b)=>String(a||'').localeCompare(String(b||''),undefined,{numeric:true,sensitivity:'base'});
      const profileList=$('access-profile-list'),gameList=$('access-game-list'),profileScroll=profileList.scrollTop,gameScroll=gameList.scrollTop;
      if(selectionView==='profiles'){
        profileList.replaceChildren(...[...selection.profiles].sort((a,b)=>compare(a.name,b.name)).map(profile=>{
          const button=element('button',undefined,'selection-profile-card');button.type='button';button.title=profile.name;button.dataset.choiceId=profile.id;
          button.setAttribute('aria-label',`${profile.name} · ${profile.game_count} games`);button.append(element('strong',profile.name),element('small',`${profile.game_count} ${profile.game_count===1?'game':'games'}`));
          button.onclick=()=>selectChoice('profile',profile.id,token);return button;
        }));
        if(!selection.profiles.length)profileList.append(element('p','No player profiles are available.','selection-empty'));
      }
      if(selectionView==='games'){
        const games=selection.games.filter(game=>`${game.name} ${game.system_name} ${game.system}`.toLocaleLowerCase().includes(term)).sort((a,b)=>compare(a.name,b.name)||compare(a.system_name,b.system_name)||compare(a.id,b.id));
        $('access-game-count').textContent=`${games.length} ${games.length===1?'game':'games'}`;
        $('access-games-more').hidden=games.length<=selectionLimit;
        gameList.replaceChildren(...games.slice(0,selectionLimit).map(game=>{
          const button=element('button',undefined,'selection-game-card');button.type='button';button.title=`${game.name} · ${game.system_name||game.system}`;button.dataset.choiceId=game.id;button.setAttribute('aria-label',`Play ${button.title}`);
          const cover=element('span',undefined,'selection-game-cover');cover.setAttribute('aria-hidden','true');cover.innerHTML='<svg class="ui-icon" aria-hidden="true"><use href="#tp-games"/></svg>';
          if(game.cover_url&&game.cover_url.startsWith('/api/panel/cover/')){const image=element('img');image.src=game.cover_url;image.alt='';image.loading='lazy';image.decoding='async';image.onerror=()=>image.remove();cover.append(image);}
          const title=element('span',undefined,'selection-game-details');title.append(element('strong',game.name),element('small',game.system_name||game.system));button.append(cover,title);
          button.onclick=()=>selectChoice('game',game.id,token);return button;
        }));
        if(!games.length)gameList.append(element('p',term?'No games match your search.':'No games are available for this PIN.','selection-empty'));
      }
      profileList.scrollTop=resetScroll?0:profileScroll;gameList.scrollTop=resetScroll?0:gameScroll;
    }
    for(const id of ['access-profile-list','access-game-list'])$(id).querySelectorAll('button').forEach(button=>button.disabled=disabled);
    $('access-games-more').disabled=sending;$('access-game-search').disabled=sending;
    renderSearchKeyboard();
    if(selectionNeedsFocus&&!sending){$('access-selection-title').focus();selectionNeedsFocus=false;}
  }
  function cancelConfirmation(){if(sending)return;if(informationOpen){informationOpen=false;render();return;}if(pendingToken)return act('/api/panel/cancel',{token:pendingToken});}
  $('access-cancel').onclick=cancelConfirmation;$('access-go').onclick=()=>{if(!$('access-go').disabled&&pendingToken&&!informationOpen)return act('/api/panel/confirm',{token:pendingToken});};dialog.oncancel=e=>{e.preventDefault();return cancelConfirmation();};
  function renderConfirmation(){
    const pending=state.pending,cancel=$('access-cancel'),go=$('access-go');
    if(pending){
      const changed=pending.token!==pendingToken;pendingToken=pending.token;informationOpen=false;
      const locking=pending.action==='lock',playing=!!pending.playing,game=pending.game_name||'The current game';
      $('access-confirm-title').textContent=locking?(playing?'Close game and lock arcade?':'Lock arcade?'):(playing?'Close game and switch to '+pending.name+'?':'Switch to '+pending.name+'?');
      $('access-confirm-description').textContent=locking?(playing?`${game} will close. Unsaved progress may be lost. A profile PIN or card is required to play again.`:'The arcade will return to its locked menu. A profile PIN or card is required to play again.'):(playing?`${game} will close. Unsaved progress may be lost. Cancel to keep playing.`:`Continue with ${pending.name}.`);
      cancel.textContent='Cancel';go.hidden=false;go.textContent=locking?(playing?'Close game and lock':'Lock Arcade'):'Close and continue';go.disabled=sending||!available||!state.connected||state.closing;
      if(!dialog.open)dialog.showModal();if(changed)focusCancel=true;
    }else{
      pendingToken='';if(state.enabled)informationOpen=false;
      if(informationOpen){
        $('access-confirm-title').textContent='Locking is off';
        $('access-confirm-description').textContent='The arcade is open to play because access control is turned off. Open http://ArcadeCompanion.local:8088/admin on your phone or computer to finish setup and enable arcade locking.';
        cancel.textContent='Close';go.hidden=true;
        if(!dialog.open){dialog.showModal();focusCancel=true;}
      }else if(dialog.open)dialog.close();
    }
    cancel.disabled=sending;
    if(!dialog.open)focusCancel=false;
    else if(focusCancel&&!cancel.disabled){cancel.focus();focusCancel=false;}
  }
  function render(){
    renderControllerStatus();
    const download=available&&state?.connected&&state.download;
    const error=Date.now()<errorUntil?errorMessage:download?.error||'';
    const readiness=available&&state?.enabled&&state.connected&&state.updating&&state.input_message===releaseInputMessage?releaseInputMessage:'';
    const message=error||readiness||download?.message||'';if(notice.textContent!==message)notice.textContent=message;notice.hidden=!message;notice.dataset.kind=error?'error':'readiness';$('access-confirm-message').textContent=error;$('access-confirm-message').hidden=!error;
    if(!state)return;
    const locked=state.enabled&&!state.context&&!state.playing;
    badge.textContent=!available?'Reconnecting…':!state.enabled?'Setup mode':state.selection?'Choose player or game':state.context?.name||'ENTER PIN';badge.title=state.context?'Enter PIN to change player':badge.textContent;badge.setAttribute('aria-label',badge.title);
    lock.textContent='End session';lock.hidden=locked;lock.disabled=!available||sending||state.closing||!!state.pending||(state.enabled&&(!state.connected||locked));
    lock.title=!available?'Access service unavailable':state.closing?'Waiting for the game to close':locked?'Arcade is already locked':state.enabled&&!state.connected?'Arcade is offline':!state.enabled?'Learn how to turn on arcade locking':'Lock the arcade with confirmation';
    badge.disabled=!state.enabled||!!state.context||!!state.playing||!!state.selection;
    if(pinRequested && (state.selection || state.playing || state.context || !state.enabled)) clearPinRequest();
    const showSetup=state.setup&&!dismissed,showSelection=state.enabled&&!!state.selection&&!showSetup,showUnlock=state.enabled&&pinRequested&&!showSelection;
    overlay.hidden=!(showSetup||showUnlock||showSelection);$('access-setup').hidden=!showSetup;$('access-unlock').hidden=!showUnlock||showSetup;$('access-selection').hidden=!showSelection;$('access-code').textContent=state.pair_code||'See physical touchscreen';
    $('access-heading').textContent = pinGame ? 'Enter PIN for ' + pinGame.name : 'Enter PIN';
    $('access-pin-continue').textContent = pinGame ? 'Play game' : 'Continue';
    pinBack.textContent = pinGame ? 'Back to game' : 'Back to arcade';
    pinBack.disabled = sending;
    const help = $('access-pin-help-popover').querySelectorAll('p')[0];
    if (help) help.textContent = pinGame ? 'Enter your PIN or tap an authorized card to play this game. The arcade locks again when you exit.' :
      'Enter your profile PIN, then choose a player or game. Cards also work when a reader is connected.';
    const cardError = pinGame && state.library?.cardDeclined === pinGame.id ? 'This card can’t play this game. Try another card or PIN.' : '';
    const pinFeedback=error||(!available?'Reconnecting…':!state.connected?'Arcade is offline. Reconnecting…':state.closing?'Please wait…':cardError);$('access-message').textContent=pinFeedback;$('access-message').hidden=!pinFeedback;
    $('access-keypad').querySelectorAll('button').forEach(b=>b.disabled=sending||!available||!state.connected||state.closing||(b.id==='access-pin-continue'&&!pin));
    renderSelection();
    renderConfirmation();
    renderPinMode(showUnlock&&!showSetup);
  }
  function renderControllerStatus(){
    const controls=available?state?.controllers:null;
    const counts=controls&&Number.isInteger(controls.total)&&controls.total>0&&Number.isInteger(controls.connected)&&controls.connected>=0&&controls.connected<=controls.total;
    const status=controls?.state==='connected'&&counts&&controls.connected===controls.total?'connected':controls?.state==='connecting'?'connecting':'unavailable';
    const text=status==='connected'?'Controls connected':status==='connecting'?`Connecting controls${counts?' ('+controls.connected+'/'+controls.total+')':''}…`:'Checking controls…';
    for(const item of [controllerStatus,pinControllerStatus]){item.dataset.state=status;if(item.textContent!==text)item.textContent=text;}
  }
  function notifyLibrary() {
    const detail = available ? { ...state.library, headerPin: pinRequested && !pinGame } : null;
    window.dispatchEvent?.(new CustomEvent('arcade-library-access', {detail}));
    window.dispatchEvent?.(new CustomEvent('arcade-panel-state', {detail: available ? {
      settings: state.touchpanel, idle: state.idle, access: state.library,
      busy: !!(state.playing || state.setup || state.closing || state.download?.message || state.pending || state.selection || pinRequested)
    } : null}));
  }
  async function refresh(){const response=await nativeFetch('/api/panel',{cache:'no-store'});if(!response.ok)throw new Error('Unavailable');const next=await response.json();if(state?.closing&&!next.closing&&next.playing){errorMessage=next.message||'The game is still running. Please try again.';errorUntil=Date.now()+5000;}state=next;available=true;render();notifyLibrary();}
  function unavailable(){available=false;errorMessage='Access service unavailable. Reconnecting…';errorUntil=Date.now()+5000;badge.textContent='Reconnecting…';lock.disabled=true;render();notifyLibrary();}
  for(const event of ['pointerdown','keydown'])document.addEventListener(event,()=>{if(Date.now()-lastActivity>1500){lastActivity=Date.now();post('/api/panel/activity',{}).catch(()=>{});}},{passive:true});
  refresh().catch(unavailable);setInterval(()=>refresh().catch(unavailable),1500);
})();
