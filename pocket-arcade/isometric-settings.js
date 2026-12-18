/* Display preferences are local to this arcade screen. */
(function(root){
  'use strict';
  const KEY='pocket-arcade.display.v1';
  const definitions={
    marqueeSize:{label:'Marquee lettering',choices:[['large','Large'],['larger','Larger'],['maximum','Maximum']],default:'maximum'},
    marqueeScroll:{label:'Scrolling titles',choices:[[true,'On'],[false,'Off']],default:true},
    marqueeSpeed:{label:'Scroll speed',choices:[['slow','Slow'],['normal','Normal'],['fast','Fast']],default:'normal'},
    screenArtwork:{label:'Screen artwork',choices:[[true,'On'],[false,'Off']],default:true},
    floorNames:{label:'Floor game names',choices:[[false,'Off'],[true,'On']],default:false},
    floorOpacity:{label:'Floor name opacity',choices:[[.3,'30%'],[.45,'45%'],[.6,'60%'],[.75,'75%'],[1,'100%']],default:.6},
    defaultZoom:{label:'Default zoom',choices:[[.75,'75%'],[1,'100%'],[1.25,'125%'],[1.5,'150%'],[1.65,'165%']],default:1.65}
  };
  function create({storage,reducedMotion=false}={}){
    if(storage===undefined)try{storage=root.localStorage;}catch{storage=null;}
    const defaults=Object.fromEntries(Object.entries(definitions).map(([key,item])=>[key,key==='marqueeScroll'&&reducedMotion?false:item.default]));
    const values={...defaults};let saved=false;
    const valid=(key,value)=>definitions[key]?.choices.some(choice=>choice[0]===value);
    try{const stored=JSON.parse(storage?.getItem(KEY)||'null');if(stored&&typeof stored==='object')for(const key of Object.keys(definitions))if(valid(key,stored[key]))values[key]=stored[key];}catch{}
    function save(){try{if(!storage)throw new Error('No local storage');storage.setItem(KEY,JSON.stringify(values));saved=true;}catch{saved=false;}}
    function set(key,value){if(!valid(key,value))return false;values[key]=value;save();return true;}
    function cycle(key,direction=1){const item=definitions[key];if(!item)return false;const index=item.choices.findIndex(choice=>choice[0]===values[key]);return set(key,item.choices[(index+direction+item.choices.length)%item.choices.length][0]);}
    return{values,definitions,set,cycle,reset(){Object.assign(values,defaults);save();},get saved(){return saved;}};
  }
  root.ArcadeSettings={create};
})(typeof window!=='undefined'?window:globalThis);
