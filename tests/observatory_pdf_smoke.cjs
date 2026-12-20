"use strict";
const assert=require("node:assert/strict");
const R=require("../observatory/report-pdf-manrope-v4.js");
const E=require("../observatory-explore/engine.js");
const rows=E.normalize([
 {id:"r1",staging_id:"s1",venue_id:"v1",venue:"Teatro A",municipality:"Jesi",region:"Marche",
  local_date:"2026-11-14",season:"2026-2027",work_id:"w1",title:"Opera A",composer:"Autore A"},
 {id:"r2",staging_id:"p1",venue_id:"v1",venue:"Teatro A",municipality:"Jesi",region:"Marche",
  local_date:"2026-11-15",season:"2026-2027",title:"Dittico",
  program_components:[{work_id:"w1",title:"Opera A",composer:"Autore A"},{work_id:"w2",title:"Opera B",composer:"Autore B"}]},
 {id:"r3",staging_id:"s2",venue_id:"v2",venue:"Teatro B",municipality:"Torino",region:"Piemonte",
  local_date:"2027-01-02",season:"2026-2027",work_id:"w2",title:"Opera B",composer:"Autore B"},
 {id:"r4",staging_id:"s3",venue_id:"v1",venue:"Teatro A",municipality:"Jesi",region:"Marche",
  local_date:"2025-03-01",season:"2024-2025",work_id:"w3",title:"Opera C",composer:"Autore C"}
],[]);
const venues=[{id:"d1",canonical_venue_id:"v1",name:"Teatro A",city:"Jesi",region:"Marche"},
 {id:"d2",canonical_venue_id:"v2",name:"Teatro B",city:"Torino",region:"Piemonte"},
 {id:"d3",name:"Sede non collegata",city:"Jesi",region:"Marche"}];
const editorials=new Map([["w1",{work:{title:"Opera A",composer:"Autore A"},history:{
 premiere_year:2026,premiere_date:"2026-11-14",premiere_venue:"Teatro A",premiere_city:"Jesi"}}]]);
const input={rows,allRows:rows,venues,editorials,year:"2026",season:"2026-2027",region:"Marche",reviewedOn:"2026-12-20"};
const s=R.summarize(input);
assert.deepEqual(s.counts,{recite:2,venues:1,works:2,stagings:2});
assert.equal(s.months.reduce((a,b)=>a+b,0),2);
assert.equal(s.circulation.find(w=>w.title==="Opera A").performances.size,2);
assert.equal(s.circulation.find(w=>w.title==="Opera B").venues.size,1);
assert.equal(s.premieres.length,1);
function pdf(params){
 const bytes=R.pdfBytes(params),src=Buffer.from(bytes).toString("latin1");
 assert.ok(src.startsWith("%PDF-1.4\n"));
 const xref=Number(src.match(/startxref\n(\d+)\n%%EOF$/)?.[1]);
 assert.equal(src.slice(xref,xref+5),"xref\n");
 for(const word of ["/BaseFont /Manrope-400","/FontFile2","/SMask"])assert.ok(src.includes(word),word);
 assert.ok(!src.includes("NaN"));return src;
}
const filtered=pdf(input);
for(const value of ["Regioni e teatri censiti","OPERE DISTINTE","Autore A","Autore B","Sede non collegata","Come ripetere la ricerca","Come si calcola la concentrazione","Su 2 recite rilevate"])
 assert.ok(filtered.includes(value),value);
assert.ok(!filtered.includes("(Teatro B)"),"Regional directory must be filtered");
const empty=R.summarize({...input,year:"2030"});
assert.equal(empty.counts.recite,0);assert.equal(empty.counts.works,0);
pdf({...input,year:"2030"});
const all=R.summarize({...input,year:"all",region:"all",season:"all",editorials:null});
assert.equal(all.counts.recite,4);assert.equal(all.premieres,null);
const allPdf=pdf({...input,year:"all",region:"all",season:"all",editorials:null});
assert.ok(allPdf.includes("Il confronto nel tempo"));
assert.ok(!allPdf.includes("(2025)"),"2025 excluded from annual comparison");
assert.equal(R.italianDate("2026-12-11"),"11/12/2026");
assert.equal(R.italianDate("2026-12-11",{premiere:true}),"2026, Dic 11");
const many=Array.from({length:95},(_,i)=>({...venues[0],id:"d"+i,name:"Teatro "+i}));
assert.ok((pdf({...input,venues:many}).match(/\/Type \/Page \/Parent/g)||[]).length>20);
const noDirectory=pdf({...input,venues:null});
assert.ok(noDirectory.includes("Directory delle sedi non disponibile"));
console.log("PDF smoke tests passed: filters, composite works, directory, pagination, missing data and PDF structure.");
