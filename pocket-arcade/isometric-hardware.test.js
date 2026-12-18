const test=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInNewContext}=require('node:vm');
const {createHash}=require('node:crypto');

const window={ARCADE_DECOR:{},ArcadeTown:require('./isometric-town.js')};
runInNewContext(readFileSync(join(__dirname,'isometric-neighborhood.js'),'utf8'),{window});
const {model,closeup,create}=window.ArcadeNeighborhood;
const systems='c64 dice dreamcast fbneo gba mame megadrive mrboom naomi nes pcengine prboom pygame sdlpop snes steam switch n64 psx'.split(' ');
const base='isometric-assets/neighborhood/';

test('Each supported system has unique WebP station and close-up renders',()=>{
  const hashes=new Set();
  for(const id of systems){
    assert.equal(model({id}),'hardware/'+id);
    assert.equal(closeup(id),base+'hardware/'+id+'-close.webp');
    for(const src of [base+model({id})+'.webp',closeup(id)]){
      const bytes=readFileSync(join(__dirname,src));
      assert.equal(bytes.toString('ascii',8,12),'WEBP',src);
      const hash=createHash('sha256').update(bytes).digest('hex');
      assert.ok(!hashes.has(hash),'Duplicate render for '+src);
      hashes.add(hash);
    }
  }
});

test('Alternate system names reuse their own hardware and new imports get a fallback',()=>{
  for(const [id,key] of [['arcade','mame'],['genesis','megadrive'],['playstation','psx']]){
    assert.equal(model({id}),model({id:key}));
    assert.equal(closeup(id),closeup(key));
  }
  assert.equal(model({id:'gbc',name:'Game Boy Color'}),'cartridge');
  assert.equal(closeup('gbc'),'');
});

test('Rebuilding the home only requests new station art, deferring close-ups to approach',()=>{
  const home=(...ids)=>({stations:ids.map(systemId=>({systemId}))});
  const world={home:home('snes')},requests=[];
  const scene=create({world,systemFor:id=>({id}),load:path=>requests.push(path)});
  scene.preload();
  scene.preload();
  world.home=home('snes','n64');
  scene.preload();
  assert.deepEqual(requests.filter(src=>src.startsWith(base)),[base+'hardware/snes.webp',base+'hardware/n64.webp']);
});
