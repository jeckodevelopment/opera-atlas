"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const root=path.join(__dirname,"..");
const registry=JSON.parse(fs.readFileSync(path.join(root,"public/catalog/work-posters.json"),"utf8"));
const script=fs.readFileSync(path.join(root,"site/image-client.js"),"utf8");
const crypto=require("node:crypto");
const local={schema_version:1,commons:{},external:{}};
for(const record of Object.values(registry.works)){
 if(!record.image_url)continue;
 const entry={path:"/atlas/assets/images/media/"+crypto.createHash("sha256").update(record.image_url).digest("hex")+".webp",source_url:record.source_url,credit:record.credit,license:record.license};
 local.external[record.image_url]=entry;
}
const context={
  URL,
  window:{},
  document:{querySelector(){return null}},
  console,
  fetch:async url=>({ok:true,json:async()=>url.includes('media-local-resolutions')?local:registry})
};
vm.runInNewContext(script,context);
(async()=>{
  const images=context.window.OperaAtlasImages;
  await images.load();
  for(const [id,title,composer,kind] of [
    ["oa-w-000097","I salvatori della mezzanotte","Daniele Furlati","official_civic_production_image"],
    ["oa-w-000098","Candide","Leonard Bernstein","verified_historical_theatre_poster"]
  ]){
    const expected=registry.works[id];
    assert.ok(expected, `Missing work poster ${id}`);
    assert.equal(expected.kind,kind);
    const selected=images.work({work_id:id,title,composer});
    assert.equal(selected.src,local.external[expected.image_url].path,`Image must render for ${title}`);
    assert.equal(selected.kind,kind);
    assert.equal(selected.sourceUrl,expected.source_url);
    assert.equal(selected.credit,expected.credit);
    assert.equal(images.work({work_id:"oa-w-999999",title}).kind,"unavailable",
      "Unknown canonical IDs must not reuse an image with the same title");
  }
  console.log("Verified historical and civic images resolve by canonical work ID");
})().catch(error=>{console.error(error);process.exitCode=1});
