"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const root=path.join(__dirname,"..");
const source=fs.readFileSync(path.join(root,"site/image-client.js"),"utf8");
const photos=[];
const hero={addEventListener(type,handler){this[type]=handler},src:"broken",classList:{add(){}}};
const doc={
  querySelector(sel){return sel===".hero-image"?hero:null},
  createElement(tag){
    assert.equal(tag,"img");
    const img={handlers:{},classList:{add(){}},addEventListener(type,handler){this.handlers[type]=handler},removeAttribute(name){if(name==="src")this.src=""}};
    photos.push(img);return img;
  }
};
const crypto=require("node:crypto");
const asset=(name)=>({path:"/atlas/assets/images/media/"+crypto.createHash("sha256").update(name).digest("hex")+".webp",source_url:"https://commons.wikimedia.org/wiki/File:"+encodeURIComponent(name.replaceAll(" ","_")),credit:"Fixture author",license:"CC BY 4.0"});
const programFeed=JSON.parse(fs.readFileSync(path.join(root,"public/catalog/programs.json"),"utf8")).programs;
const programArt=programFeed.find(p=>p.id==="oa-p-f017f07675f24fa5").artwork;
const manifest={schema_version:1,commons:{},external:{[programArt.image_url]:asset(programArt.image_url)}};
const anna=asset("Anna Akhmatova local fixture");
manifest.works={"oa-w-000149":{...anna,work_id:"oa-w-000149",kind:"archival_work_image",alt:"Anna Achmatova"}};
const posterFeed=JSON.parse(fs.readFileSync(path.join(root,"public/catalog/work-posters.json"),"utf8"));
const context={window:{},document:doc,console,URL,fetch:async url=>({ok:true,json:async()=>url.includes("media-local-resolutions")?manifest:{schema_version:2,works:{...posterFeed.works,"oa-w-000149":{work_id:"oa-w-000149",kind:"official_production_image",image_url:"https://example.org/stale-haydn.jpg"}}}})};
vm.runInNewContext(source,context);
const lib=context.window.OperaAtlasImages;
assert.ok(lib,"image library must initialize");
for(const [city,venue,id] of [
  ["Camogli","Teatro Sociale di Camogli","091"],
  ["Parma","Teatro Farnese","092"],
  ["Roma","Terme di Caracalla","093"],
  ["Pordenone","Teatro comunale Giuseppe Verdi","094"]
]){
  const item=lib.venue({municipality:city,venue});
  assert.equal(item.src,"/atlas/assets/images/venues/oa-vd-000"+id+".webp",city);
  assert.equal(item.kind,"verified_local_venue",city);
  const bytes=fs.readFileSync(path.join(root,"site",item.src.replace("/atlas/","")));
  assert.equal(bytes.toString("ascii",0,4),"RIFF",city);
  assert.equal(bytes.toString("ascii",8,12),"WEBP",city);
}

// Each stored venue must survive both image selection and element localization.
for(const [city,venue,id] of [
  ["Spoleto","Teatro Caio Melisso","095"],
  ["Assisi","Teatro Lyrick","096"],
  ["Perugia","Teatro Morlacchi","097"],
  ["Città di Castello","Teatro degli Illuminati","098"],
  ["Todi","Teatro Comunale","099"],
  ["Reggio Calabria","Teatro Francesco Cilea","100"],
  ["Matera","Cineteatro Comunale Gerardo Guerrieri","102"],
  ["Arezzo","Casa della Musica","104"]
]){
  const expected="/atlas/assets/images/venues/oa-vd-000"+id+".webp";
  const item=lib.venue({municipality:city,venue});
  assert.equal(item.src,expected,venue);
  assert.equal(lib.element(item).src,expected,venue);
  const bytes=fs.readFileSync(path.join(root,"site",expected.replace("/atlas/","")));
  assert.equal(bytes.toString("ascii",0,4),"RIFF",venue);
  assert.equal(bytes.toString("ascii",8,12),"WEBP",venue);
}

for(const name of [...Object.values(lib.FILES),...Object.values(lib.WORKS)])manifest.commons[name]=asset(name);
(async()=>{
await lib.load();
const annaWork=lib.work({title:"Anna A.",composer:"Silvia Colasanti",work_id:"oa-w-000149"});
assert.equal(annaWork.src,anna.path,"staged work art wins over stale remote feed");
assert.equal(annaWork.alt,"Anna Achmatova");
assert.equal(lib.element(annaWork).src,anna.path);
assert.equal(lib.work({title:"Anna A.",work_id:"oa-w-000150"}).kind,"unavailable","no title-only inheritance");
assert.equal(Object.keys(lib.FILES).length,15,"one theatre photo per city and a separate festival venue");
assert.ok(Object.keys(lib.WORKS).length>=12,"opera-specific historic posters");
const venues=[
  ["Torino","Teatro Regio"],["Como","Teatro Sociale"],["Pavia","Teatro Fraschini"],
  ["Brescia","Teatro Grande"],["Cremona","Teatro Ponchielli"],["Milano","Teatro alla Scala"],
  ["Verona","Arena di Verona"],["Venezia","Teatro La Fenice"],["Palermo","Teatro Massimo"],
  ["Parma","Teatro Regio di Parma"],["Novara","Teatro Coccia"],["Bergamo","Teatro Donizetti"],
  ["Reggio Emilia","Teatro Valli"],["Ravenna","Teatro Dante Alighieri"]
];
const ids=new Set(venues.map(([city,name])=>lib.venue({municipality:city,venue:name}).src));
assert.equal(ids.size,venues.length,"each theatre needs a different image");
for(const [city,name] of venues){
  const item=lib.venue({municipality:city,venue:name});
  assert.ok(item.src.startsWith("/atlas/assets/images/media/"),city);
  const img=lib.element(item,"directory-image");
  assert.ok(img.handlers.error,city);
  img.handlers.error();
  assert.ok(img.src.startsWith("data:image/svg+xml"),"theatre fallback is self-contained");
}
const posterWorks=[
 "La traviata","L'italiana in Algeri","Edgar","Salome","Cavalleria rusticana",
 "Pagliacci","La bohème","Iris","Carmen","Evgenij Onegin","Turandot",
 "Un ballo in maschera","Death in Venice","Otello","Aida","Fedora",
 "Samson et Dalila","Macbeth","Madama Butterfly","Jenůfa","Lucia di Lammermoor",
 "Tosca","Don Giovanni","Nabucco","Rigoletto"];
const images=posterWorks.map(title=>lib.work({title}));
assert.ok(Object.keys(lib.WORKS).length>=25,"legacy operas must map to authentic sources");
for(const title of posterWorks){
  const item=lib.work({title});
  assert.ok(item.src.startsWith("/atlas/assets/images/media/"),
    title+" must use archival material, never a fictional primary poster");
}
assert.match(lib.WORKS["cavalleria-rusticana"],/Cavalleria rusticana poster/);
assert.match(lib.WORKS["pagliacci"],/Pagliacci Original Score Cover/);
assert.match(lib.WORKS["un-ballo-in-maschera"],/Vocal score frontispiece/);
assert.ok(lib.work({title:"Nixon in China",work_id:"oa-w-000034"}).src===asset(lib.WORKS["nixon-in-china"]).path);
assert.ok(lib.work({title:"Jenůfa",work_id:"oa-w-000020"}).src===asset("Jenufa.jpg").path);

const restored=[
  ["oa-w-000001","Giuseppe Verdi","Traviata.jpg"],
  ["oa-w-000002","Gioachino Rossini","1930-Italiana-in-Algeri.jpg"],
  ["oa-w-000006","Ruggero Leoncavallo","Pagliacci_Original_Score_Cover.jpg"],
  ["oa-w-000010","Pëtr Il'ič Čajkovskij","Yerevan_Opera_Theatre.jpg"],
  ["oa-w-000011","Giacomo Puccini","Poster_Turandot.jpg"],
  ["oa-w-000025","Giuseppe Verdi","Nabucco_-_1852_cover.jpg"]
];
for(const [work_id,composer,file] of restored){
  const item=lib.work({title:"opera",work_id,composer});
  assert.equal(item.kind,"archival_work_image",work_id);
  assert.ok(item.src===asset(file.replaceAll("_"," ")).path || item.sourceUrl.endsWith(encodeURIComponent(file)) || decodeURIComponent(item.sourceUrl).endsWith(file),work_id+" must not use cached staging photo");
  assert.ok(item.sourceUrl.startsWith("https://commons.wikimedia.org/wiki/File:"),work_id);
}
assert.equal(new Set(images.map(x=>x.src)).size,images.length,"every opera needs a distinct image");
for(const item of images){
  if(item.src.startsWith("/atlas/")){
    const img=lib.element(item,"event-image");
    img.handlers.error();
    assert.ok(img.src.startsWith("data:image/svg+xml"),"broken image uses local editorial fallback");
  }else assert.equal(item.kind,"unavailable");
}
hero.error();
assert.ok(hero.src.startsWith("data:image/svg+xml"),"hero should not be an empty image");
console.log("theatre photos: 14 distinct; opera art: authentic sourced only; no fictitious covers");

const programs=JSON.parse(fs.readFileSync(path.join(root,"public/catalog/programs.json"),"utf8")).programs;
const novara=programs.find(p=>p.id==="oa-p-f017f07675f24fa5");
const official=lib.program({program_components:novara.components,program_artwork:novara.artwork,sources:[novara.source_url]});
assert.equal(official.src,manifest.external[novara.artwork.image_url].path);
assert.equal(official.kind,"official_program_image");
const fallback=lib.program({program_components:[{title:"Unknown",composer:"Unknown"},{title:"Pagliacci",composer:"Ruggero Leoncavallo",work_id:"oa-w-000006"}]});
assert.equal(fallback.kind,"program_component_image");
assert.equal(fallback.src,asset("Pagliacci Original Score Cover.jpg").path);
assert.equal(lib.program({program_components:[{title:"Pagliacci"}]}).kind,"unavailable");
assert.equal(lib.program({program_components:[],program_artwork:novara.artwork,sources:["https://example.org/other"]}).kind,"unavailable");

// Verify the actual published record is accepted by the runtime photo resolver.
const theatreFeed=JSON.parse(fs.readFileSync(path.join(root,"public/catalog/venue-directory.json"),"utf8"));
for(const [id,file] of [["oa-vd-000114","cesena-teatro-alessandro-bonci"],["oa-vd-000115","massa-teatro-guglielmi"],["oa-vd-000116","carpi-teatro-comunale"]]){
  const v=theatreFeed.venues.find(row=>row.id===id);
  const photo=lib.venue({...v,venue:v.name,municipality:v.city});
  assert.equal(photo.src,"/atlas/assets/images/venues/"+file+".jpg");
  assert.equal(photo.credit,v.photo_credit);
  assert.notEqual(lib.venue({...v,venue:"Altro teatro",municipality:v.city}).src,photo.src);
}
const splendor=theatreFeed.venues.find(v=>v.id==="oa-vd-000113");
const splendorImage=lib.venue({...splendor,venue:splendor.name,municipality:splendor.city});
assert.equal(splendorImage.src,"/atlas/assets/images/venues/aosta-teatro-splendor.jpg");
assert.equal(splendorImage.sourceUrl,splendor.photo_source_url);
assert.equal(splendorImage.credit,splendor.photo_credit);
assert.notEqual(lib.venue({...splendor,venue:"Altro teatro",municipality:"Aosta"}).src,splendorImage.src);
const sanbapolis=theatreFeed.venues.find(v=>v.id==="oa-v-000072");
assert.equal(sanbapolis.photo_license,"CC BY 4.0");
const sanbapolisPhoto=lib.venue({...sanbapolis,venue:sanbapolis.name,municipality:sanbapolis.city});
assert.equal(sanbapolisPhoto.src,"/atlas/assets/images/venues/sanbapolis-platea.jpg");
assert.equal(sanbapolisPhoto.sourceUrl,sanbapolis.photo_source_url);
assert.equal(sanbapolisPhoto.credit,"Archivio Comune di Trento");
assert.equal(lib.venue({venue:"Sanbàpolis",municipality:"Trento"}).src,sanbapolisPhoto.src);
assert.equal(lib.venue({venue:"Teatro Sanbàpolis",municipality:"Trento"}).src,sanbapolisPhoto.src);
assert.equal(sanbapolisPhoto.kind,"verified_local_venue");
assert.equal(lib.venue({...sanbapolis,venue:"Teatro Sociale",municipality:"Trento"}).src===sanbapolisPhoto.src,false);

const serva=lib.work({title:"La serva padrona",composer:"Giovanni Battista Pergolesi",work_id:"oa-w-000161"});
assert.ok(serva.src.includes("1930-Serva-padrona.jpg"));
assert.equal(serva.kind,"archival_work_image");
for(const id of ["oa-v-000077","oa-v-000078","oa-v-000080","oa-v-000081","oa-v-000082","oa-v-000083"]){
  const venue=theatreFeed.venues.find(v=>v.id===id);
  const image=lib.venue({...venue,venue:venue.name,municipality:venue.city});
  assert.ok(image.src.startsWith("https://") || /^\/atlas\/assets\/images\/media\/[0-9a-f]{64}\.jpg$/.test(image.src),id+" must have a real image");
  assert.equal(image.sourceUrl,venue.photo_source_url,id);
  assert.ok(image.credit,id+" must have attribution");
}

assert.equal(lib.work({title:"Unknown work"}).kind,"unavailable");
assert.ok(lib.work({title:"Unknown work"}).src.startsWith("data:image/svg+xml"));
})().catch(error=>{console.error(error);process.exitCode=1});
