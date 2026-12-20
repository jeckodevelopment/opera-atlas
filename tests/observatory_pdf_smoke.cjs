"use strict";
const assert=require("node:assert/strict");
const {pdfBytes,summarize}=require("../observatory/report-pdf-manrope-v4.js");
const row=(id,day,workId,work,composer,venueId,venue,city,region,stagingId)=>({
  id,date:day,year:day.slice(0,4),season:"2026-2027",region,city,venueId,venue,workId,work,composer,stagingId
});
const rows=[
 row("a","2026-11-14","w1","L'esecuzione","Salvatore Passantino","v1","Teatro Pergolesi","Jesi","Marche","s1"),
 row("b","2026-11-15","w1","L'esecuzione","Salvatore Passantino","v1","Teatro Pergolesi","Jesi","Marche","s1"),
 row("c","2026-11-20","w1","L'esecuzione","Salvatore Passantino","v2","Teatro di Prova","Torino","Piemonte","s2"),
 row("d","2026-12-21","w2","La traviata","Giuseppe Verdi","v2","Teatro di Prova","Torino","Piemonte","s3"),
];
const input={rows,allRows:rows,year:"2026",season:"all",region:"all",reviewedOn:"2026-11-23",
 editorials:new Map([["w1",{work:{title:"L'esecuzione",composer:"Salvatore Passantino"},history:{
   premiere_year:2026,premiere_date:"2026-11-14",sources:["https://example.org/official"]}}]])};
const summary=summarize(input);
assert.equal(summary.counts.recite,4);
assert.equal(summary.counts.venues,2);
assert.equal(summary.counts.works,2);
assert.equal(summary.counts.stagings,3);
assert.equal(summary.months.reduce((a,b)=>a+b,0),4);
assert.equal(summary.weekdays.reduce((a,b)=>a+b,0),4);
assert.equal(summary.circulation.find(w=>w.title==="L'esecuzione").performances.size,3);
assert.equal(summary.circulation.find(w=>w.title==="L'esecuzione").venues.size,2);
assert.equal(summary.circulation.find(w=>w.title==="L'esecuzione").regions.size,2);
assert.equal(summary.premieres.length,1);
function validatePdf(params){
 const bytes=pdfBytes(params);
 const source=Buffer.from(bytes).toString("latin1");
 assert.ok(source.startsWith("%PDF-1.4\n"));
 assert.equal((source.match(/\/Type \/Page \/Parent/g)||[]).length,12);
 const xref=Number(source.match(/startxref\n(\d+)\n%%EOF$/)?.[1]);
 assert.equal(source.slice(xref,xref+5),"xref\n");
 assert.match(source,/\/BaseFont \/Manrope-400/);
 assert.match(source,/\/BaseFont \/Manrope-700/);
 assert.match(source,/\/BaseFont \/Manrope-800/);
 assert.match(source,/\/FontFile2 \d+ 0 R/);
 assert.match(source,/\/SMask \d+ 0 R/);
 assert.match(source,/\/Filter \/FlateDecode/);
 assert.ok(!source.includes("/DCTDecode"),"Logo must remain lossless");
 assert.match(source,/Associazione Opera/);
 assert.match(source,/METODOLOGIA/);
 assert.match(source,/La traviata/);
 assert.ok(!source.includes("NaN"),"PDF must contain no NaN coordinates");
 assert.ok(bytes.length>15000);
 return source;
}
const accentedRows=[{...rows[0],work:"Città e libertà",composer:"André Chénier",venue:"Teatro dell'Università",city:"Forlì",region:"Emilia-Romagna"},...rows.slice(1)];
const accentedPdf=validatePdf({...input,rows:accentedRows,allRows:accentedRows,region:"Emilia-Romagna"});
// WinAnsi strings in PDF content streams must retain the literal accented
// bytes instead of replacing them with unaccented approximations.
for(const word of ["attività","città","è","più","varietà","libertà","Forlì","Università","André"]){
 assert.ok(accentedPdf.toLocaleLowerCase("it-IT").includes(word.toLocaleLowerCase("it-IT")),"Missing accented glyph in PDF: "+word);
}
assert.ok(!accentedPdf.includes("L'attivita mese per mese"));
validatePdf(input);
const missing=validatePdf({...input,editorials:null});
assert.match(missing,/Dati editoriali non disponibili/);
const noYear=validatePdf({...input,year:"all"});
assert.match(noYear,/Seleziona un singolo anno solare/);
const zero=pdfBytes({...input,rows:[],allRows:[],editorials:new Map()});
assert.equal((Buffer.from(zero).toString("latin1").match(/\/Type \/Page \/Parent/g)||[]).length,12);
console.log("PDF smoke tests passed: 12 pages without directory, xref, filtering, missing data, empty selection.");

const E=require("../observatory-explore/engine.js");
const normalized=E.normalize([
 {id:"a",staging_id:"s1",venue_id:"v1",venue:"Teatro",municipality:"Jesi",region:"Marche",local_date:"2026-01-01",work_id:"w1",title:"Opera A",composer:"Autore"},
 {id:"b",staging_id:"p1",venue_id:"v1",venue:"Teatro",municipality:"Jesi",region:"Marche",local_date:"2026-01-02",title:"Trittico",program_components:[{work_id:"w1",title:"Opera A",composer:"Autore"},{work_id:"w2",title:"Opera B",composer:"Autore"},{work_id:"w3",title:"Opera C",composer:"Altro"}]},
 {id:"c",staging_id:"p2",venue_id:"v1",venue:"Teatro",municipality:"Jesi",region:"Marche",local_date:"2026-01-03",title:"Programma senza ID",program_components:[{title:"Opera D",composer:"Autore"}]}
],[]);
const result=summarize({rows:normalized,allRows:normalized,year:"2026"});
const expected=E.summary(normalized);
assert.deepEqual(result.counts,{recite:expected.performances,venues:expected.venues,works:expected.works,stagings:expected.productions});
assert.equal(result.months.reduce((a,b)=>a+b,0),expected.performances);
assert.equal(result.composers.find(x=>x[0]==="Autore")[1],2);
assert.equal(result.works.find(x=>x[0]==="Opera A")[1],2);
assert.equal(result.varied.find(x=>x[0]==="Marche")[1],3);
assert.equal(result.staging.find(x=>x[0].startsWith("Trittico"))[1],1);
console.log("Composite program parity with Explore passed");

// Cover filters are taken from the same selection as the report.
const coverSource=Buffer.from(pdfBytes({...input,year:"2027",season:"2026-2027",region:"Marche",reviewedOn:"2026-12-19"})).toString("latin1");
for(const value of ["2027","2026-2027","Marche","19/12/2026","Dati aggiornati al"])assert.ok(coverSource.includes(value),value);
const allCover=Buffer.from(pdfBytes({...input,year:"all",season:"all",region:"all"})).toString("latin1");
for(const value of ["Tutti gli anni","Tutte le stagioni","Tutta Italia"])assert.ok(allCover.includes(value),value);

assert.equal(result.circulation.find(w=>w.title==="Opera A").performances.size,2);
assert.equal(result.circulation.find(w=>w.title==="Opera B").performances.size,1);
assert.equal(result.circulation.find(w=>w.title==="Opera C").performances.size,1);
assert.ok(validatePdf(input).includes("(RECITE)"));


const {italianDate,exactPremiere}=require("../observatory/report-pdf-manrope-v4.js");
assert.equal(italianDate("2026-12-11"),"11/12/2026");
assert.equal(italianDate("2026-12-11",{premiere:true}),"2026, Dic 11");
assert.equal(exactPremiere({premiere_year:2026,premiere_date:"2025-12-11"}),false);
const venueList=[
 {id:"vd1",canonical_venue_id:"v1",name:"Teatro Pergolesi",city:"Jesi",region:"Marche"},
 {id:"vd2",canonical_venue_id:"v2",name:"Sede directory Piemonte",city:"Torino",region:"Piemonte"},
 {id:"vd3",name:"Sede censita",city:"Jesi",region:"Marche"}
];
const directoryPdf=Buffer.from(pdfBytes({...input,venues:venueList,venuesReviewedOn:"2026-12-19"})).toString("latin1");
assert.match(directoryPdf,/Teatri censiti/);
assert.match(directoryPdf,/Sede censita/);
assert.match(directoryPdf,/19\/12\/2026/);
const filteredPdf=Buffer.from(pdfBytes({...input,region:"Marche",venues:venueList})).toString("latin1");
assert.ok(!filteredPdf.includes("Sede directory Piemonte"));
const historyMap=new Map(input.editorials);
historyMap.set("w2",{work:{title:"La traviata",composer:"Verdi"},history:{premiere_year:2026,premiere_venue:"Teatro La Fenice",premiere_city:"Venezia"}});
const mixed=Buffer.from(pdfBytes({...input,editorials:historyMap})).toString("latin1");
assert.ok(mixed.includes("Teatro La Fenice - Venezia"));
assert.ok(!mixed.includes("2026, Nov 14"));
assert.ok(validatePdf(input).includes("2026, Nov 14"));
const many=new Map();
const manyRows=[];
for(let i=0;i<24;i++){
 const id="w"+i;
 manyRows.push({...rows[0],id:"r"+i,workId:id});
 many.set(id,{work:{title:"Opera "+i,composer:"Autore"},history:{premiere_year:2026}});
}
const manyPdf=Buffer.from(pdfBytes({...input,rows:manyRows,allRows:manyRows,editorials:many})).toString("latin1");
assert.equal((manyPdf.match(/\/Type \/Page \/Parent/g)||[]).length,14);
console.log("Date italiane, luoghi, censimento e paginazione verificati.");
