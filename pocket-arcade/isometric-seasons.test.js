'use strict';
const assert=require('node:assert/strict'),test=require('node:test');
const {readFileSync}=require('node:fs'),path=require('node:path');
const {conditions,create,tree,models}=require('./isometric-seasons.js');

test('the kiosk date controls local season boundaries independently of lighting and browser date',()=>{
  const offline=new Date(2026,9,31);
  const seasons=['winter','winter','spring','spring','spring','summer','summer','summer','fall','fall','fall','winter'];
  seasons.forEach((season,i)=>{
    const local_date='2026-'+String(i+1).padStart(2,'0')+'-01';
    assert.equal(conditions({local_date,town_light:'night'},offline).season,season);
    assert.equal(conditions({},new Date(2026,i,1)).season,season);
  });
  assert.equal(conditions({town_season:'unknown'},offline).season,'fall');
  assert.equal(conditions({town_season:'winter',town_weather:'rain'},offline).weather,'rain');
});
test('automatic weather is reproducible, seasonal and holds for each quarter hour',()=>{
  for(const season of ['winter','spring','summer','fall']){
    const seen=new Set();
    for(let minute=0;minute<1440;minute+=15){
      const input={town_season:season,local_date:'2026-12-17',minute};
      const a=conditions(input);
      assert.deepEqual(a,conditions({...input,minute:minute+14}));
      seen.add(a.weather);
    }
    assert.deepEqual(seen,new Set(['clear','breeze',season==='winter'?'snow':'rain']));
  }
});
test('seasonal displays ship with all models and do not change the town obstacles',()=>{
  for(const key of Object.keys(models)){
    const b=readFileSync(path.join(__dirname,'isometric-assets','town',key+'.webp'));
    assert.equal(b.toString('ascii',8,12),'WEBP');
    assert.ok(b.length>1000);
  }
  const town=require('./isometric-town.js'),original=JSON.stringify(town.place.obstacles);
  const s=create({world:{area:'street'}});
  for(const [season,key] of [['winter','snowpal'],['summer','sunflowers'],['fall','harvest'],['spring','tulips']]){
    s.update({town_season:season});
    assert.equal(s.model('planter',1,1),key);
    assert.equal(s.winter,season==='winter');
    assert.equal(s.model('arcade',0,0),'arcade');
  }
  assert.equal(tree('linden',0,0,'fall'),'linden');
  assert.equal(tree('sakura',1,1,'summer'),'linden');
  assert.equal(JSON.stringify(town.place.obstacles),original);
});
test('reduced motion keeps weather shading but suppresses particles and tracks',()=>{
  let drops=0,shades=0;
  const g={canvas:{clientWidth:1280,clientHeight:720},save(){},restore(){},beginPath(){},fill(){},
    createLinearGradient:()=>({addColorStop(){}}),fillRect(){shades++},ellipse(){drops++}};
  const s=create({world:{area:'street'},getScale:()=>40,project:()=>[0,0],g});
  s.update({town_season:'spring',town_weather:'snow'});
  s.tick(4,true);s.finish();
  assert.equal(shades,1);assert.equal(drops,0);
  s.tick(5,false);s.finish();
  assert.ok(drops>20);
});
