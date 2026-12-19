/* Optional Batocera connection. Local-file previews remain self-contained. */
window.ArcadeLive={async connect(){
  if(location.protocol!=='http:'||location.port!=='8100')return null;
  async function request(path,data){
    const response=await fetch('/api/'+path,{cache:'no-store',signal:AbortSignal.timeout(5000),...(data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Arcade-Control':'1'},body:JSON.stringify(data)})});
    const result=await response.json();if(!response.ok||result.ok===false)throw new Error(result.message||'Arcade connection unavailable');return result;
  }
  const initial=await request('bootstrap');
  let signature=initial.signature,settingsKey=JSON.stringify(initial.settings),stateBusy=false,lastRooms=null,lastPlans=null,saveTimer,pollBusy=false;
  let tourSettings=initial.tourSettings;
  let permissionsCurrent=true;
  const readControls=initial.cabinetPads?
    ArcadePlayers.cabinetInput(new EventSource('/api/home-pads')):null;
  return {initial,readControls,
    get permissionsCurrent(){return permissionsCurrent;},
    save(settings){clearTimeout(saveTimer);saveTimer=setTimeout(()=>request('settings',settings).then(result=>{settingsKey=JSON.stringify(result.settings);}).catch(()=>{}),150);},
    launch(game){return request('launch',{game:game.id});},
    start({world,near,walk,tour,getRide,onTour,onWalk,onSettings,onAccess,onUnavailable,onDownload}){
      setInterval(async()=>{
        if(stateBusy||document.hidden||!document.hasFocus())return;
        stateBusy=true;
        try{
          const place=world.place,deck=world.arcadeFloor,rooms=place||deck.rooms;
          const chart=world.area==='street'?world.streetChart:null;
          const local=chart?.floors[0]?.id==='village'?chart.floors[0]:null;
          const point=p=>({x:p.x-(chart?.x||0),y:p.y-(chart?.y||0)});
          const companion=world.together?point(world.player2):null;
          const plans=world.floorPlans;
          const layout=lastRooms===(chart||rooms)&&lastPlans===plans?undefined:{
            town:world.townPlan,plans,
            rooms:(place?[local||place]:deck.rooms).map(({id,name,x,y,w,h,color})=>({id,name,x,y,w,h,color})),
            floors:place?chart?.floors||[]:world.floors.filter(f=>f.type!=='room').map(({id,x,y,w,h})=>({id,x,y,w,h})),
            cabinets:(place?place.stations||[]:deck.cabinets).map(({x,y})=>({x,y}))
          };
          const room=world.houseRoom||world.getRoomAt(world.player.x,world.player.y);
          // Keep sending the route while walking, but expose a cabinet to
          // the marquee only once the tour has reached its interaction point.
          const nearby=tour.active
            ? (tour.walk.request.status==='arrived'?tour.game:null)
            : near()?.game.id||null;
          const state=await request('state',{layout,area:world.area,location:world.townLocation,roomId:world.currentRoomId,
            player:point(world.player),player2:companion&&Math.max(Math.abs(companion.x),Math.abs(companion.y))<100000?companion:null,
            room:world.inStairHall?world.stairFloor.code+' · '+world.stairFloor.stairHall.name:
              world.houseFloor?place.code+' · '+(room?.name||place.name):
              local?.name||place?.name||(world.themed?deck.code+' · '+(room?.name||deck.name):room?.name||'Concourse'),
            nearby,walk:walk.request,signature,tour:tour.destination,
            route:tour.active?undefined:walk.mapRoute?.(chart,getRide?.()),
            tourRoute:tour.active?tour.walk.mapRoute(chart,getRide?.()):undefined});
          lastRooms=chart||rooms;lastPlans=plans;
          if(state.walk||document.hidden||!document.hasFocus())tour.stop();
          else onTour(state.tourSeconds,tourSettings);
          if(walk.accept(state.walk)){
            if(document.hidden||!document.hasFocus()||rooms!==(world.place||world.arcadeFloor.rooms))walk.cancel();
            else onWalk();
          }
        }catch{lastRooms=null;tour.stop();walk.cancel();}finally{stateBusy=false;}
      },250);
      setInterval(async()=>{
        if(pollBusy)return;pollBusy=true;
        try{
          const session=await request('session');
          tourSettings=session.tourSettings;
          if(session.download)onDownload?.(session.download);
          if(JSON.stringify(session.settings)!==settingsKey){settingsKey=JSON.stringify(session.settings);onSettings(session.settings);}
          if(session.signature!==signature){
            permissionsCurrent=false;
            tour.stop();
            const next=await request('bootstrap');
            signature=next.signature;
            onAccess(next);
            permissionsCurrent=true;
          }
        }catch{permissionsCurrent=false;signature=null;tour.stop();onUnavailable?.();}finally{pollBusy=false;}
      },1500);
    }
  };
}};
