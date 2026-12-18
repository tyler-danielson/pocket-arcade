const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const window={};
for(const file of ['isometric-assets/machines/manifest.js','isometric-machines.js']){
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,file),'utf8'),{window});
}
const {specs,styleFor,create}=window.ArcadeMachines;

test('Cabinet panels have a dedicated local WebP for every machine',()=>{
  for(const [id,spec] of Object.entries(specs)){
    assert.equal(spec.marqueeSrc,'isometric-assets/marquees/'+id.slice(8)+'.webp');
    const data=fs.readFileSync(path.join(__dirname,spec.marqueeSrc));
    assert.equal(data.toString('ascii',8,12),'WEBP',id);
    assert.equal(data.readUInt32LE(4)+8,data.length,id);
  }
});

test('Each cabinet has two rendered angles and screen and marquee coordinates inside the casing',()=>{
  const paths=new Set();
  for(const [id,spec] of Object.entries(specs)){
    assert.ok(!paths.has(spec.src),id);
    paths.add(spec.src);
    const data=fs.readFileSync(path.join(__dirname,spec.src));
    assert.equal(data.toString('ascii',8,16),'WEBPVP8X',id);
    assert.equal(data.readUIntLE(24,3)+1,960,id);
    assert.equal(data.readUIntLE(27,3)+1,768,id);
    for(const quad of [spec.marquee,spec.screen]){
      assert.equal(quad.length,4);
      for(const [x,y] of quad)assert.ok(x>0&&x<spec.width&&y>0&&y<spec.height,id);
    }
    const aliases=window.ARCADE_MACHINES[id.slice(8)].names;
    for(const alias of aliases){
      const parts=alias.split(':');
      assert.equal(styleFor({systemId:parts.length>1?parts[0]:'mame',name:parts.at(-1)}),id);
    }
  }
  assert.ok(paths.size>=46);
});

test('ROM names, board metadata and ports select the intended controls',()=>{
  const model=(name,systemId='mame')=>styleFor({name,systemId});
  assert.equal(model('nbajam'),'machine-jam');
  assert.equal(model('Ms. Pac-Man'),'machine-ms');
  assert.equal(model('MSPACMAN','dice'),'machine-msmini');
  assert.equal(model('Street Fighter III 3rd Strike - Fight for the Future (US) [CP3000U0G]'),'machine-strike');
  assert.equal(model('Power Stone 2 (JPN, USA, EUR, ASI, AUS)','naomi'),'machine-stone');
  assert.equal(model('Power Stone 2','dreamcast'),'machine-stonehome');
  assert.equal(model('Puzzle Bobble / Bust-A-Move (Neo-Geo)'),'machine-bubble');
  assert.equal(model('A different game'),null);
  for(const game of require('./isometric-catalog.js').games)assert.ok(styleFor(game),game.name);
  assert.equal(specs[model('Pong')].layout,'paddles');
  assert.equal(specs[model('NBA Jam')].layout,'four3');
  assert.equal(specs[model("Cruis'n World")].layout,'wheel');
});

test('Multiple copies share one load, and a missing render falls back without retrying every frame',async()=>{
  const images=new Map(),requests=[],updates=[];
  const machine=create({images,load:async src=>{requests.push(src);await Promise.resolve();images.set(src,null);},refresh:()=>updates.push(1)});
  for(let n=0;n<10;n++)assert.equal(machine.get({name:'Pong'}),null);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(machine.get({name:'Pong'}),null);
  assert.equal(machine.get({name:'Imported title'}),null);
  assert.equal(requests.length,1);
  assert.equal(updates.length,1);
});
