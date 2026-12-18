/* One system at a time. Build only the current page, even for large libraries. */
(function(root){
  'use strict';
  function create({world,systemFor,showGame,gameCover,close}){
    const $=id=>document.getElementById(id);
    const dialog=$('console-dialog'),list=$('console-games'),size=6;
    let systemId,games=[],index=0;
    const page=()=>Math.floor(index/size);
    const pages=()=>Math.ceil(games.length/size);
    function select(i){
      index=i;
      const game=games[i];
      gameCover('console-art',game);
      $('console-selection').textContent=[game.name,game.year].filter(Boolean).join(' · ');
      for(const button of list.children)button.classList.toggle('selected',button.dataset.game===game.id);
    }
    function render(focus=true){
      const start=page()*size;
      list.replaceChildren();
      for(let i=start;i<Math.min(games.length,start+size);i++){
        const game=games[i],button=document.createElement('button');
        button.dataset.game=game.id;
        const title=document.createElement('span'),status=document.createElement('small');
        title.textContent=game.name;
        status.textContent=game.unlocked===false?'Locked':game.synthetic?'Sample':'▶';
        button.append(title,status);
        button.onfocus=()=>select(i);
        button.onclick=()=>{select(i);showGame(game);};
        list.append(button);
      }
      $('console-page').textContent=(page()+1)+' / '+pages();
      $('console-pages').hidden=pages()===1;
      if(focus)list.children[index-start].focus();
      else select(index);
    }
    function refresh(){
      if(!dialog.open)return;
      const oldId=games[index]?.id;
      games=world.games.filter(g=>g.systemId===systemId).sort((a,b)=>
        Number(!!a.synthetic)-Number(!!b.synthetic)||a.name.localeCompare(b.name,undefined,{numeric:true}));
      if(!games.length||world.nearbyStation()?.systemId!==systemId){close(dialog.id);return;}
      index=Math.max(0,games.findIndex(g=>g.id===oldId));
      const system=systemFor(systemId);
      dialog.style.setProperty('--accent',system.color||'#75e9e0');
      $('console-title').textContent=system.name;
      $('console-count').textContent=games.length+(games.length===1?' game':' games');
      render(!$('game-dialog').open);
    }
    function open(station){
      systemId=station.systemId;games=[];index=0;
      // showModal can focus an old row synchronously before the catalog refresh.
      list.replaceChildren();
      dialog.showModal();refresh();
    }
    function turn(delta){
      if(pages()===1)return;
      index=((page()+delta+pages())%pages())*size;
      render();
    }
    function move(direction){
      if(direction==='left'||direction==='right'){turn(direction==='left'?-1:1);return;}
      const down=direction==='down',back=$('console-back');
      const next=document.activeElement===back?(down?0:games.length-1):index+(down?1:-1);
      if(next<0||next>=games.length){back.focus();return;}
      if(Math.floor(next/size)!==page()){index=next;render();}
      else list.children[next%size].focus();
    }
    $('console-prev').onclick=()=>turn(-1);
    $('console-next').onclick=()=>turn(1);
    $('console-back').onclick=()=>close(dialog.id);
    return {open,refresh,move,restore(){if(dialog.open)list.children[index%size]?.focus();}};
  }
  root.ArcadeConsole={create};
})(window);
