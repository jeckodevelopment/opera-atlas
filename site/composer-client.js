"use strict";
window.OperaAtlasComposers=(()=>{
  let request;
  function load(){
    return request ||= (async()=>{
      let index;
      for(const url of [new URL("integrations/v1/entities.json",document.baseURI).href,"https://raw.githubusercontent.com/jeckodevelopment/opera-atlas/main/public/integrations/v1/entities.json"]){
        try{const response=await fetch(url);if(!response.ok)continue;const data=await response.json();if(data.schema_version===1&&Array.isArray(data.entities)){index=data;break;}}catch{}
      }
      if(!index)throw Error("Composer index unavailable");
      let registry={slugs:{},profiles:{}};
      try{const response=await fetch(new URL("composer-profiles.json",document.baseURI));if(response.ok){const data=await response.json();if(data.schema_version===1)registry=data;}}catch{}
      let local={};
      try{const response=await fetch(new URL("composer-local-media.json",document.baseURI));if(response.ok){const data=await response.json();if(data.schema_version===1)local=data.portraits||{};}}catch{}
      for(const entity of index.entities.filter(e=>e.type==="composer")){
        const slug=registry.slugs?.[entity.id];
        entity.slug=typeof slug==="string"&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)?slug:entity.id;
        entity.profile=registry.profiles?.[entity.id]||{};
        entity.image=local[entity.id]||entity.editorial_image||null;
      }
      return index;
    })();
  }
  function url(entity){return new URL("compositori/"+encodeURIComponent(entity.slug||entity.id)+"/",document.baseURI).pathname;}
  return {load,url};
})();
