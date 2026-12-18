'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {World}=require('./isometric-world.js');
const town=require('./isometric-town.js');
const {mainLines,outerLine,advance}=require('./isometric-traffic.js');
const signals=require('./isometric-signals.js');
const {paths}=require('./isometric-attract.js');
function street(){
  const world=new World({systems:[],games:[]},'themed');
  world.area='street';
  return world;
}
test('ambient strolls never use traffic lanes as shortcuts',()=>{
  const w=street();
  for(const [x,y,u,v] of paths)for(let i=0;i<=240;i++){
    const a=x+(u-x)*i/240,b=y+(v-y)*i/240;
    assert.ok(w.canOccupy(a,b,.26)&&town.sidewalk(a,b),'sidewalk at '+a+','+b);
  }
});
test('walkers wait at both curbs and cross only on the live walk signal',()=>{
  const w=street();
  for(const r of [...mainLines(),signals.sideStreets(),outerLine(town.village,4,6,0),outerLine(town.village,-4,-4,0)]){
    r.people=signals.crossings(r,(x,y)=>w.canOccupy(x,y,.28),town.sidewalk);
    assert.ok(r.people.length>=4,r.name);
    const seen=new Map(r.people.map(p=>[p,new Set()]));
    for(let i=0;i<950;i++){
      const prev=r.people.map(p=>({...p}));
      advance(r,[.1,.05,.075,1/60][i%4],[]);
      for(const [j,p] of r.people.entries()){
        const l=p.light,before=prev[j];
        assert.ok(w.canOccupy(p.x,p.y,.26),r.name);
        if(p.crossing){
          assert.ok(l.walk&&l.aspect==='red');
          assert.ok(Math.abs((p.x-l.x)*l.dx+(p.y-l.y)*l.dy-.85)<.001);
          seen.get(p).add(p.dir);
        }else if(p.waiting){
          assert.ok(!p.moving&&p.x===before.x&&p.y===before.y);
          assert.ok(town.sidewalk(p.x,p.y));
          seen.get(p).add('wait');
        }
      }
    }
    for(const steps of seen.values())assert.deepEqual(steps,new Set([-1,1,'wait']),r.name);
  }
});
test('a late arrival stays put for the next full crossing window',()=>{
  const r=mainLines()[0],p=signals.crossings(r,()=>true,town.sidewalk)[0];
  Object.assign(p,p.stops[1],{next:2,dir:1});
  Object.assign(p.light,{walk:true,remaining:.8});
  signals.stepWalker(p,.05);
  assert.ok(p.waiting&&!p.moving&&!p.crossing);
  p.light.remaining=3.6;
  signals.stepWalker(p,.05);
  assert.ok(!p.waiting&&p.moving&&p.crossing);
});
