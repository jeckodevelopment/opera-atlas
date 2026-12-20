"use strict";
/*
 * Opera+ Observatory: dependency-free, client-side, A4 editorial PDF.
 * Uses only filtered, verified public catalogue data. No external PDF service.
 * PDF 1.4 / embedded Manrope TrueType fonts / vector charts.
 */
(function (root, factory) {
  const assets=typeof module==="object"&&module.exports?require("./pdf-assets-manrope-v2.js"):root.OperaPlusPdfAssets;
  const api=factory(assets);
  if (typeof module==="object" && module.exports)module.exports=api;
  if (root)root.OperaPlusPdfReport=api;
})(typeof window!=="undefined"?window:null,function(assets){
  const W=595.28,H=841.89,L=44,R=44,CW=W-L-R;
  const NAVY=[16,28,43], BURGUNDY=[142,31,69], GOLD=[186,147,85],
    INK=[39,41,52], MUTED=[100,104,115], IVORY=[250,248,245],
    PALE=[247,237,241], WHITE=[255,255,255], BORDER=[226,218,220];
  const MONTHS=["Gen","Feb","Mar","Apr","Mag","Giu","Lug","Ago","Set","Ott","Nov","Dic"];
  const DAYS=["Lun","Mar","Mer","Gio","Ven","Sab","Dom"];
  const num=n=>new Intl.NumberFormat("it-IT").format(n);
  function italianDate(value,{premiere=false,yearOnly=false}={}){
    const raw=String(value??"");
    const match=/^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
    if(!match)return raw;
    const [,year,month,day]=match;
    if(+month<1||+month>12||+day<1||+day>31)return year;
    if(premiere)return yearOnly?year:year+", "+MONTHS[+month-1]+" "+String(+day);
    return day+"/"+month+"/"+year;
  }
  const exactPremiere=h=>typeof h.premiere_date==="string" &&
    /^\d{4}-\d{2}-\d{2}$/.test(h.premiere_date) &&
    h.premiere_date.slice(0,4)===String(h.premiere_year) &&
    +h.premiere_date.slice(5,7)>=1 && +h.premiere_date.slice(5,7)<=12 &&
    +h.premiere_date.slice(8,10)>=1 && +h.premiere_date.slice(8,10)<=31;
  const unique=a=>new Set(a).size;
  const countBy=(items,fn)=>{
    const m=new Map();for(const x of items){const k=fn(x);if(k!==null&&k!==undefined&&k!=="")m.set(k,(m.get(k)||0)+1)}
    return [...m].sort((a,b)=>b[1]-a[1]||String(a[0]).localeCompare(String(b[0]),"it"));
  };
  function serializeText(s){
    let t=String(s??"").normalize("NFC");
    t=t.replace(/[\u2018\u2019\u02BC]/g,"'").replace(/[\u2013\u2014]/g,"-")
       .replace(/\u2026/g,"...").replace(/\u00a0/g," ").replace(/[\u2022\u25cf]/g,"-");
    return Array.from(t).map(ch=>{
      const cp=ch.codePointAt(0);
      // WinAnsi (Windows-1252) Type 1 fonts preserve Latin-1 Italian vowels.
      // Code points U+0080..U+009F are controls, not ordinary glyphs.
      if(cp>=32&&cp<=255&&(cp<127||cp>=160))return ch;
      if(ch==="\n")return " ";
      const decomp=ch.normalize("NFKD").replace(/[\u0300-\u036f]/g,"");
      const c=decomp.codePointAt(0);
      return c>=32&&c<=255?decomp:"?";
    }).join("");
  }
  const pdfText=s=>serializeText(s).replace(/\\/g,"\\\\").replace(/\(/g,"\\(").replace(/\)/g,"\\)");
  const rgb=c=>c.map(v=>(v/255).toFixed(3)).join(" ");
  const approx=(s,sz)=>Array.from(serializeText(s)).reduce((width,ch)=>{
    const code=ch.charCodeAt(0);
    return width+(assets.fonts["400"].widths[code-32]||500)*sz/1000;
  },0);
  function splitLines(value,width,size,limit=10){
    const words=serializeText(value).split(/\s+/),out=[];let line="";
    for(const word of words){
      const next=line?line+" "+word:word;
      if(approx(next,size)>width && line){out.push(line);line=word}
      else line=next;
    }
    if(line)out.push(line);
    if(out.length>limit){
      out.length=limit;
      let last=out[limit-1];
      while(approx(last+"...",size)>width&&last.length)last=last.slice(0,-1);
      out[limit-1]=last+"...";
    }
    return out;
  }
  class PdfDocument{
    constructor(){
      this.objects=[""];this.pages=[];this.pagesId=this.object("");
      this.fonts={};
      for(const [role,weight] of Object.entries({sans:400,serif:400,bold:700,display:800,medium:600})){
        if(weight===400&&role==="serif"){this.fonts[role]=this.fonts.sans;continue}
        const f=assets.fonts[String(weight)], data=atob(f.data);
        const file=this.object("<< /Length "+data.length+" /Length1 "+data.length+" >>\nstream\n"+data+"\nendstream");
        const descriptor=this.object("<< /Type /FontDescriptor /FontName /"+f.name+
          " /Flags 32 /FontBBox ["+f.bbox.join(" ")+"] /ItalicAngle 0 /Ascent "+f.ascent+
          " /Descent "+f.descent+" /CapHeight "+f.cap+" /StemV 80 /FontFile2 "+file+" 0 R >>");
        this.fonts[role]=this.object("<< /Type /Font /Subtype /TrueType /BaseFont /"+f.name+
          " /Encoding /WinAnsiEncoding /FirstChar 32 /LastChar 255 /Widths ["+f.widths.join(" ")+
          "] /FontDescriptor "+descriptor+" 0 R >>");
      }
      const logo=assets.logo;
      const alpha=atob(logo.alpha), rgbData=atob(logo.rgb);
      const mask=this.object("<< /Type /XObject /Subtype /Image /Width "+logo.width+" /Height "+logo.height+
        " /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length "+alpha.length+
        " >>\nstream\n"+alpha+"\nendstream");
      this.logoId=this.object("<< /Type /XObject /Subtype /Image /Width "+logo.width+" /Height "+logo.height+
        " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /SMask "+mask+
        " 0 R /Length "+rgbData.length+" >>\nstream\n"+rgbData+"\nendstream");
    }
    object(s){this.objects.push(s);return this.objects.length-1}
    addPage(ops,extra=""){
      if(this.logoId)extra+=" /XObject << /Logo "+this.logoId+" 0 R >>";
      const content=ops.join("\n");
      const dataId=this.object("<< /Length "+content.length+" >>\nstream\n"+content+"\nendstream");
      const ref=this.object("<< /Type /Page /Parent "+this.pagesId+" 0 R /MediaBox [0 0 "+W+" "+H+"] "+
        "/Resources << /Font << /F1 "+this.fonts.sans+" 0 R /F2 "+this.fonts.bold+" 0 R /F3 "+this.fonts.serif+" 0 R /F4 "+this.fonts.display+" 0 R /F5 "+this.fonts.medium+" 0 R >> "+extra+" >> "+
        "/Contents "+dataId+" 0 R >>");
      this.pages.push(ref);
    }
    binary(){
      this.objects[this.pagesId]="<< /Type /Pages /Count "+this.pages.length+" /Kids ["+
        this.pages.map(id=>id+" 0 R").join(" ")+"] >>";
      const catalog=this.object("<< /Type /Catalog /Pages "+this.pagesId+" 0 R >>");
      let out="%PDF-1.4\n%\xE2\xE3\xCF\xD3\n",positions=[0];
      for(let i=1;i<this.objects.length;i++){
        positions[i]=out.length;
        out+=i+" 0 obj\n"+this.objects[i]+"\nendobj\n";
      }
      const xref=out.length;
      out+="xref\n0 "+this.objects.length+"\n0000000000 65535 f \n";
      for(let i=1;i<this.objects.length;i++)out+=String(positions[i]).padStart(10,"0")+" 00000 n \n";
      out+="trailer\n<< /Size "+this.objects.length+" /Root "+catalog+" 0 R >>\nstartxref\n"+xref+"\n%%EOF";
      const bytes=new Uint8Array(out.length);
      for(let i=0;i<out.length;i++)bytes[i]=out.charCodeAt(i)&255;
      return bytes;
    }
  }
  class Page{
    constructor(label,index){
      this.ops=[];
      if(index===1)return;
      this.rect(0,0,W,9,NAVY);
      this.logo(L,19,49);
      this.text("OSSERVATORIO  /  "+serializeText(label).toUpperCase(),L+65,30,8,"bold",MUTED);
      this.line(L,60,W-R,60,BORDER,.7);
      this.line(L,H-50,W-R,H-50,BORDER,.7);
      this.text("Associazione Opera+  -  C.F. 97925160018",L,H-34,8,"sans",MUTED);
      this.text(String(index).padStart(2,"0"),W-R-18,H-34,9,"bold",BURGUNDY);
    }
    logo(x,y,w){const h=w*assets.logo.height/assets.logo.width;this.ops.push("q "+w+" 0 0 "+h.toFixed(2)+" "+x+" "+(H-y-h).toFixed(2)+" cm /Logo Do Q")}
    rect(x,y,w,h,color){this.ops.push(rgb(color)+" rg "+x.toFixed(2)+" "+(H-y-h).toFixed(2)+" "+w.toFixed(2)+" "+h.toFixed(2)+" re f")}
    line(x,y,x2,y2,color,width=1){this.ops.push(rgb(color)+" RG "+width+" w "+x+" "+(H-y)+" m "+x2+" "+(H-y2)+" l S")}
    text(value,x,y,size=11,font="sans",color=INK,tracking=0){
      this.ops.push(rgb(color)+" rg BT /F"+({sans:1,bold:2,serif:3,display:4,medium:5}[font]||1)+" "+size+" Tf "+tracking+" Tc "+
        x.toFixed(2)+" "+(H-y-size).toFixed(2)+" Td ("+pdfText(value)+") Tj ET");
    }
    paragraph(value,x,y,w,size=10,leading=15,color=INK,maxLines=12,font="sans"){
      const lines=splitLines(value,w,size,maxLines);
      for(let i=0;i<lines.length;i++)this.text(lines[i],x,y+i*leading,size,font,color);
      return y+lines.length*leading;
    }
    section(no,title,subtitle){
      this.text(no,L,82,9,"bold",BURGUNDY);
      this.text(title,L,101,27,"bold",NAVY);
      this.paragraph(subtitle,L,143,CW,10,15,MUTED,3);
    }
    pill(value,x,y,w){
      this.rect(x,y,w,32,IVORY);
      this.text(value,x+12,y+10,10,"bold",BURGUNDY);
    }
    bars(pairs,x,y,w,{limit=12,step=35,labelWidth=134,barColor=BURGUNDY,format=num}={}){
      const values=pairs.slice(0,limit),max=Math.max(1,...values.map(v=>v[1]));
      if(!values.length){this.paragraph("Nessun dato disponibile per la selezione.",x,y,w,11,15,MUTED);return}
      const barW=Math.max(35,w-labelWidth-65);
      values.forEach(([label,val],i)=>{
        const top=y+i*step;
        const labelString=splitLines(label,labelWidth-8,9.5,1)[0]||"";
        this.text(labelString,x,top+4,9.5,"sans",INK);
        this.rect(x+labelWidth,top+3,barW,15,PALE);
        if(val>0)this.rect(x+labelWidth,top+3,barW*val/max,15,barColor);
        this.text(format(val),x+labelWidth+barW+9,top+5,9.5,"bold",INK);
      });
    }
    numbers(entries,x,y,colW=160){
      for(let i=0;i<entries.length;i++){
        const col=i%2,row=Math.floor(i/2),xx=x+col*(colW+15),yy=y+row*94;
        this.rect(xx,yy,colW,79,IVORY);
        this.text(num(entries[i][1]),xx+13,yy+11,28,"display",BURGUNDY);
        this.paragraph(entries[i][0],xx+13,yy+51,colW-22,9,12,MUTED,2);
      }
    }
  }
  function summarize(input){
    const year=String(input.year||"all"),season=String(input.season||"all"),region=String(input.region||"all");
    const selected=(input.rows||[]).filter(r=>(year==="all"||String(r.year||r.date?.slice(0,4))===year)&&
      (season==="all"||r.season===season)&&(region==="all"||r.region===region));
    const all=input.allRows||selected;
    // One event per ticket; work and composer memberships are separate.
    const members=r=>Array.isArray(r.works)?r.works:r.workId?[{id:r.workId,title:r.work,composer:r.composer}]:[];
    const workRows=records=>records.flatMap(r=>members(r).map(w=>({...r,workId:w.id,work:w.title,composer:w.composer})));
    const componentRows=workRows(selected);
    const composerRows=selected.flatMap(r=>[...new Set(members(r).map(w=>w.composer).filter(c=>c&&c!=="Non indicato"))].map(composer=>({...r,composer})));
    const grouped=new Map();
    for(const r of componentRows){
      if(!grouped.has(r.workId))grouped.set(r.workId,{
        id:r.workId,title:r.work,composer:r.composer,performances:new Set(),venues:new Set(),cities:new Set(),regions:new Set()});
      const g=grouped.get(r.workId);
      g.performances.add(r.id);
      g.venues.add(r.venueId);
      if(r.city && r.city!=="Non indicata")g.cities.add(JSON.stringify([r.region,r.city]));
      if(r.region&&r.region!=="Non indicata")g.regions.add(r.region);
    }
    const circulation=[...grouped.values()].sort((a,b)=>
      b.venues.size-a.venues.size||b.cities.size-a.cities.size||a.title.localeCompare(b.title,"it"));
    const months=Array(12).fill(0),weekdays=Array(7).fill(0);
    for(const r of selected){
      const m=Number(r.date.slice(5,7));
      if(m>=1&&m<=12)months[m-1]++;
      const [y,mo,d]=r.date.split("-").map(Number);
      if(y&&mo&&d)weekdays[(new Date(Date.UTC(y,mo-1,d)).getUTCDay()+6)%7]++;
    }
    const regions=countBy(selected,r=>r.region);
    const cities=countBy(selected,r=>r.city&&r.city!=="Non indicata"?JSON.stringify([r.region,r.city]):null)
      .map(([k,v])=>[JSON.parse(k)[1]+"  ("+JSON.parse(k)[0]+")",v]);
    const venues=countBy(selected,r=>r.venueId).map(([key,value])=>
      [selected.find(r=>r.venueId===key)?.venue||"Sede non indicata",value]);
    const works=countBy(componentRows,r=>r.workId).map(([key,value])=>
      [componentRows.find(r=>r.workId===key)?.work||"Opera non indicata",value]);
    const composers=countBy(composerRows,r=>r.composer);
    const staging=countBy(selected,r=>r.stagingId).map(([key,value])=>
      [(selected.find(r=>r.stagingId===key)?.title||selected.find(r=>r.stagingId===key)?.work||"Allestimento")+" - "+
        (selected.find(r=>r.stagingId===key)?.venue||""),value]);
    const rare=works.filter(w=>w[1]<=3);
    const diversity=new Map();
    for(const r of componentRows){
      if(!diversity.has(r.region))diversity.set(r.region,new Set());
      diversity.get(r.region).add(r.workId);
    }
    const varied=[...diversity].map(([k,v])=>[k,v.size])
      .sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],"it"));
    const filterRows=all.filter(r=>(season==="all"||r.season===season)&&(region==="all"||r.region===region));
    const allowed=new Set(workRows(filterRows).map(r=>r.workId));
    const editorials=input.editorials;
    const premieres=year!=="all" && editorials instanceof Map?
      [...editorials].filter(([id,x])=>allowed.has(id)&&Number(x.history?.premiere_year)===Number(year))
      .map(([,x])=>x).sort((a,b)=>a.work.title.localeCompare(b.work.title,"it")):null;
    return {selected,months,weekdays,regions,cities,venues,works,composers,staging,rare,varied,circulation,premieres,
      counts:{recite:selected.length,venues:unique(selected.map(r=>r.venueId)),
        works:unique(componentRows.map(r=>r.workId)),stagings:unique(selected.map(r=>r.stagingId))},
      year,season,region,reviewedOn:String(input.reviewedOn||"non indicata"),
      directory:Array.isArray(input.venues)?input.venues:null,
      directoryReviewedOn:String(input.venuesReviewedOn||"non indicata")};
  }
  function page(doc,label,index,fn){
    const p=new Page(label,doc.pages.length+1);fn(p);doc.addPage(p.ops);
  }
  function listPairs(p,pairs,y,{title,subtitle,limit=10}={}){
    if(title)p.text(title,L,y,16,"display",NAVY);
    if(subtitle)p.paragraph(subtitle,L,y+27,CW,10,15,MUTED,2);
    let top=y+(subtitle?65:40);
    for(const [name,val] of pairs.slice(0,limit)){
      p.line(L,top+27,W-R,top+27,BORDER,.55);
      p.text(splitLines(name,CW-120,10,1)[0]||"",L,top+6,10,"sans",INK);
      p.text(num(val),W-R-31,top+6,11,"bold",BURGUNDY);
      top+=32;
    }
    if(!pairs.length)p.text("Nessuna voce nel campione.",L,top+7,10,"sans",MUTED);
  }
  function pdfBytes(input){
    const s=summarize(input),doc=new PdfDocument();

    // 01 - Cover
    page(doc,"Copertina",1,p=>{
      const PAPER=[250,248,243], PANEL=[80,27,50], DARK=[22,36,49],
        SUB=[83,91,98], RULE=[220,212,199], ACCENT=[142,31,69];
      // Coordinates match the approved A4 cover. The PDF coordinate system
      // starts at the bottom, while Page methods start at the top.
      const ct=(value,x,baseline,size,font,col,tracking=0)=>
        p.text(value,x,H-baseline-size,size,font,col,tracking);
      p.rect(0,0,W,H,PAPER);
      p.rect(377,0,W-377,H,PANEL);
      p.ops.push("q 377 0 "+(W-377).toFixed(2)+" "+H+" re W n");
      for(let i=0;i<17;i++){
        const radius=62+i*10.4,cx=509,spring=448-i*1.6,top=spring+radius*1.28;
        const n=v=>v.toFixed(2);
        const point=(x,y)=>n(x)+" "+n(y);
        const strong=[0,5,10,16].includes(i);
        const col=strong?[200,156,96]:[149,96,78];
        p.ops.push(rgb(col)+" RG "+(strong?1.05:.55)+" w "+
          point(cx-radius,-15)+" m "+point(cx-radius,spring)+" l "+
          point(cx-radius,spring+(top-spring)*.57)+" "+point(cx-radius*.55,top)+" "+point(cx,top)+" c "+
          point(cx+radius*.55,top)+" "+point(cx+radius,spring+(top-spring)*.57)+" "+point(cx+radius,spring)+" c "+
          point(cx+radius,-15)+" l S");
      }
      p.ops.push("Q");
      const logoH=110*assets.logo.height/assets.logo.width;
      p.logo(48,H-736-logoH,110);
      p.line(48,H-697,328,H-697,RULE,.8);
      ct("OSSERVATORIO",48,660,11,"bold",ACCENT,2.2);
      ct("L'opera",45,564,56,"display",DARK);
      ct("in Italia",45,499,56,"display",DARK);
      p.rect(48,H-467,52,2,[178,139,80]);
      ct("Rapporto sull'attività operistica",48,429,14,"sans",SUB);
      ct("rilevata da Opera+ Atlas.",48,408,14,"sans",SUB);
      ct("ANNO SOLARE",48,295,9,"bold",ACCENT,1.5);
      ct(splitLines(s.year==="all"?"Tutti gli anni":s.year,280,38,1)[0],46,247,s.year==="all"?27:38,"display",DARK);
      p.line(48,H-219,328,H-219,RULE,.8);
      ct("Territorio",48,193,10,"medium",SUB);
      ct(splitLines(s.region==="all"?"Tutta Italia":s.region,280,12,1)[0],48,175,12,"bold",DARK);
      ct("Stagione",48,155,9,"medium",SUB);
      ct(splitLines(s.season==="all"?"Tutte le stagioni":s.season,280,11,1)[0],48,140,11,"bold",DARK);
      ct("Dati aggiornati al "+italianDate(s.reviewedOn),48,110,9,"sans",SUB);
      p.line(48,H-90,328,H-90,RULE,.8);
      ct("Associazione Opera+",48,66,9,"medium",SUB);
      ct("C.F. 97925160018",48,51,8,"sans",SUB);
    });
    // All report sections below use the same filtered selection as the overview.
    const add=(label,fn)=>page(doc,label,doc.pages.length+1,fn);
    const members=r=>Array.isArray(r.works)?r.works:r.workId?[{id:r.workId,title:r.work,composer:r.composer}]:[];
    const byVenue=new Map(),byRegion=new Map(),stageInfo=new Map(),stageCounts=new Map();
    const get=(map,id,make)=>{if(!map.has(id))map.set(id,make());return map.get(id)};
    for(const r of s.selected){
      const v=get(byVenue,r.venueId,()=>({name:r.venue,city:r.city,n:0,works:new Set()}));v.n++;
      const g=get(byRegion,r.region||"Non indicata",()=>({n:0,venues:new Set(),works:new Set()}));
      g.n++;if(r.venueId)g.venues.add(r.venueId);
      for(const w of members(r)){
        if(!w.id)continue;
        v.works.add(w.id);g.works.add(w.id);
      }
      if(r.stagingId){
        stageInfo.set(r.stagingId,(r.title||r.work||"Programma")+" · "+(r.venue||""));
        stageCounts.set(r.stagingId,(stageCounts.get(r.stagingId)||0)+1);
      }
    }
    const venues=[...byVenue.values()].sort((a,b)=>b.n-a.n||String(a.name).localeCompare(String(b.name),"it"));
    const regions=[...byRegion].sort((a,b)=>b[1].n-a[1].n||a[0].localeCompare(b[0],"it"));
    const works=s.circulation.map(w=>({...w,n:w.performances.size}))
      .sort((a,b)=>b.n-a.n||a.title.localeCompare(b.title,"it"));
    const reach=s.circulation;
    // Use canonical IDs to avoid conflating homonymous works.
    const topWorkIds=new Set(works.slice(0,10).map(w=>w.id));
    const topN=s.selected.filter(r=>members(r).some(w=>topWorkIds.has(w.id))).length;
    const percent=n=>n.toLocaleString("it-IT",{maximumFractionDigits:1})+"%";
    const selectionLabel=[s.year==="all"?"Tutti gli anni":s.year,
      s.season==="all"?"Tutte le stagioni":s.season,s.region==="all"?"Tutta Italia":s.region].join(" · ");
    add("Sintesi",p=>{
      p.section("SINTESI / RISULTATI","I risultati in breve",selectionLabel);
      p.numbers([["Recite rilevate",s.counts.recite],["Sedi con recite",s.counts.venues],
        ["Opere distinte",s.counts.works],["Allestimenti e programmi",s.counts.stagings]],L,196,236);
      p.text("EVIDENZE DELLA SELEZIONE",L,435,11,"bold",BURGUNDY);
      const facts=[];
      if(regions.length)facts.push(regions[0][0]+" registra "+num(regions[0][1].n)+" recite rilevate.");
      if(works.length)facts.push(works[0].title+" è l'opera con più recite rilevate: "+num(works[0].n)+".");
      if(s.counts.recite&&works.length)facts.push("Su "+num(s.counts.recite)+" recite rilevate, "+num(topN)+
        " presentano almeno una delle "+num(Math.min(10,works.length))+" opere con più recite nella selezione.");
      if(s.premieres!==null)facts.push(num(s.premieres.length)+" opere della selezione hanno una prima assoluta attribuita al "+s.year+".");
      if(!facts.length)facts.push("Nessuna recita disponibile per i filtri selezionati.");
      let y=465;
      for(const f of facts){p.rect(L,y+5,5,5,GOLD);y=p.paragraph(f,L+15,y,CW-15,11,17,INK,3)+15;}
      p.rect(L,700,CW,65,PALE);
      p.paragraph("I risultati descrivono il catalogo Atlas alla data di aggiornamento. La copertura può variare tra territori e periodi.",
        L+13,712,CW-26,10,15,INK,3);
    });
    function chart(label,tag,title,sub,values,unit,foot=""){
      add(label,p=>{
        p.section(tag,title,sub);p.text(unit,L,195,11,"bold",BURGUNDY);
        if(values.length && values[0].length>2){
          const visible=values.slice(0,12),max=Math.max(1,...visible.map(v=>v[1])),barW=CW-282;
          const step=Math.min(40,460/visible.length);
          visible.forEach(([label,n,detail],i)=>{
            const y=224+i*step;
            p.text(splitLines(label,210,10,1)[0]||"",L,y,10,"bold",INK);
            if(detail)p.text(splitLines(detail,210,8.5,1)[0]||"",L,y+14,8.5,"sans",MUTED);
            p.rect(L+216,y+5,barW,15,PALE);
            if(n)p.rect(L+216,y+5,barW*n/max,15,GOLD);
            p.text(num(n),L+225+barW,y+6,10,"bold",INK);
          });
        }else p.bars(values,L,225,CW,{limit:12,step:Math.min(37,440/Math.max(1,Math.min(12,values.length))),labelWidth:216,barColor:GOLD});
        if(foot)p.paragraph(foot,L,704,CW,10,15,MUTED,5);
      });
    }
    chart("Calendario","01 / TEMPO","L'attività mese per mese",selectionLabel,
      MONTHS.map((m,i)=>[m,s.months[i]]),"RECITE PER MESE",
      s.year==="all"?"I mesi sono sommati su tutte le annualità selezionate.":"I mesi derivano dalle date locali delle recite selezionate.");
    chart("Giorni","02 / TEMPO","La settimana dell'opera",selectionLabel,
      DAYS.map((d,i)=>[d,s.weekdays[i]]),"RECITE PER GIORNO");
    chart("Regioni","03 / GEOGRAFIA","Le regioni dell'opera",selectionLabel,
      regions.map(([r,g])=>[r,g.n]),"RECITE PER REGIONE","Tutte le regioni rilevate sono riportate nell'appendice B1.");
    chart("Città","04 / GEOGRAFIA","Le città più attive",selectionLabel,s.cities,"RECITE PER CITTÀ");
    chart("Teatri","05 / GEOGRAFIA","Le sedi più attive",selectionLabel,
      venues.map(v=>[v.name||"Sede non indicata",v.n,v.city||""]),"RECITE PER SEDE","La directory completa è nell'appendice B.");
    chart("Opere","06 / REPERTORIO","Le opere più rappresentate",selectionLabel,
      works.map(w=>[w.title,w.n,w.composer||""]),"RECITE PER OPERA",
      "Un dittico conta come una recita complessiva e compare nel conteggio di entrambe le opere.");
    chart("Compositori","07 / REPERTORIO","I compositori più presenti",selectionLabel,
      s.composers,"RECITE PER COMPOSITORE");
    chart("Circolazione","08 / CIRCOLAZIONE","Le opere più diffuse",selectionLabel,
      reach.map(w=>[w.title,w.venues.size,w.composer||""]),"SEDI DISTINTE PER OPERA",
      "I valori completi di recite, sedi, città e regioni sono nell'appendice A.");
    add("Diversità regionale",p=>{
      p.section("09 / REPERTORIO","Il repertorio per regione",selectionLabel);
      p.rect(L,195,CW,30,NAVY);
      for(const [label,x] of [["REGIONE",9],["OPERE DISTINTE",230],["RECITE",380]])p.text(label,L+x,204,9,"bold",WHITE);
      regions.forEach(([r,g],i)=>{
        const y=225+i*24;if(i%2===0)p.rect(L,y,CW,24,IVORY);
        p.text(r,L+9,y+6,10,"bold",INK);p.text(num(g.works.size),L+230,y+6,10,"bold",BURGUNDY);
        p.text(num(g.n),L+380,y+6,10,"bold",BURGUNDY);
      });
      if(!regions.length)p.text("Nessuna regione nella selezione.",L,240,10,"sans",MUTED);
    });
    add("Diversità",p=>{
      p.section("10 / REPERTORIO","Diversità e concentrazione",selectionLabel);
      p.text(s.counts.recite?percent(100*topN/s.counts.recite):"-",L,204,36,"display",BURGUNDY);
      p.paragraph(s.counts.recite&&works.length
        ? "Delle "+num(s.counts.recite)+" recite rilevate, "+num(topN)+
          " presentano almeno una delle "+num(Math.min(10,works.length))+
          " opere con più recite nella selezione. Le altre "+num(s.counts.recite-topN)+
          " non ne presentano nessuna."
        : "Nessuna recita con opere identificate nella selezione.",L,257,CW,12,18,INK,4);
      p.text("OPERE CON POCHE RECITE",L,340,11,"bold",BURGUNDY);
      p.bars([["1 recita",works.filter(w=>w.n===1).length],["2 recite",works.filter(w=>w.n===2).length],
        ["3 recite",works.filter(w=>w.n===3).length],["4 o più",works.filter(w=>w.n>=4).length]],
        L,372,CW,{limit:4,step:42,labelWidth:145});
      p.paragraph("Ogni opera è contata una volta nella classe corrispondente al numero di recite.",L,605,CW,10,16,MUTED,5);
    });
    chart("Allestimenti","11 / PRODUZIONI","Gli allestimenti più presenti",selectionLabel,
      [...stageCounts].map(([id,n])=>[stageInfo.get(id)||id,n]).sort((a,b)=>b[1]-a[1]),
      "RECITE PER ALLESTIMENTO");
    chart("Titoli meno frequenti","12 / REPERTORIO","I titoli meno frequenti",selectionLabel,
      works.filter(w=>w.n<=3).sort((a,b)=>a.n-b.n||a.title.localeCompare(b.title,"it"))
        .map(w=>[w.title,w.n,w.composer||""]),"RECITE PER OPERA",
      "La frequenza si riferisce ai filtri del rapporto.");
    const premierePages=Math.max(1,Math.ceil((s.premieres?.length||0)/10));
    for(let part=0;part<premierePages;part++)add("Prime assolute",p=>{
      p.section("13 / PRIME ASSOLUTE","Le prime assolute","Anno storico di debutto dalle schede editoriali Atlas.");
      if(s.premieres===null){
        p.text(s.year==="all"?"Seleziona un singolo anno solare":"Dati editoriali non disponibili",L,221,22,"display",BURGUNDY);return;
      }
      p.text(num(s.premieres.length),L,195,38,"display",BURGUNDY);
      p.text("OPERE CON PRIMA ASSOLUTA NEL "+s.year,L+65,217,10,"bold",BURGUNDY);
      const yearOnly=s.premieres.some(e=>!exactPremiere(e.history));
      s.premieres.slice(part*10,part*10+10).forEach((e,i)=>{
        const h=e.history,y=280+i*45;
        p.text(splitLines(e.work.title,260,10,1)[0]||"",L,y,10,"bold",INK);
        p.text(splitLines(e.work.composer,260,8,1)[0]||"",L,y+13,8,"sans",MUTED);
        p.text(splitLines([h.premiere_venue,h.premiere_city].filter(Boolean).join(" - "),CW-20,8,1)[0]||"",L,y+24,8,"sans",MUTED);
        p.text(yearOnly?String(h.premiere_year):italianDate(h.premiere_date,{premiere:true}),W-R-93,y+3,10,"bold",BURGUNDY);
        p.line(L,y+39,W-R,y+39,BORDER,.6);
      });
      p.paragraph("Stagione e territorio selezionano la presenza dell'opera nel catalogo, senza attribuire la prima a quel territorio.",L,748,CW,9,14,MUTED,3);
    });
    // Compare only years in the selected sample, excluding the incomplete 2025 series.
    const annual=countBy(s.selected.filter(r=>Number(r.year||r.date?.slice(0,4))>=2026),
      r=>String(r.year||r.date?.slice(0,4))).sort((a,b)=>a[0].localeCompare(b[0]));
    if(s.year==="all" && annual.length>1){
      chart("Confronto storico","14 / EVOLUZIONE","Il confronto nel tempo",selectionLabel,
        annual,"RECITE PER ANNO","Il confronto risente della copertura del catalogo e dei nuovi annunci. Il 2025 è escluso per insufficienza dei dati.");
    }
    add("Metodo",p=>{
      p.section("METODO / 1","Metodo e perimetro",selectionLabel);
      let y=195;
      for(const [h,b] of [
        ["Fonte","Catalogo pubblico Opera+ Atlas, revisione "+italianDate(s.reviewedOn)+"."],
        ["Unità di analisi","Ogni ID recita è contato una volta. Sono escluse le recite annullate o rinviate."],
        ["Opere e compositori","Le opere sono distinte per ID canonico. Un programma composto contribuisce a ciascuna opera collegata. Un compositore è contato una volta per recita."],
        ["Territorio","Sedi per ID, città per coppia regione/comune. Si usa la localizzazione pubblicata per la recita."],
        ["Prime assolute","L'anno storico proviene dalla scheda editoriale dell'opera."],
        ["Copertura","Il censimento delle sedi e la programmazione acquisita hanno perimetri distinti. Zero indica nessuna recita rilevata nei filtri."]
      ]){p.text(h,L,y,12,"bold",BURGUNDY);y=p.paragraph(b,L,y+21,CW,10,15,INK,5)+18;}
    });
    add("Riproducibilità",p=>{
      p.section("METODO / 2","Come ripetere la ricerca",selectionLabel);
      let y=195;
      for(const [h,b] of [
        ["Aprire Esplora","https://opera.plus/osservatorio/esplora/"],
        ["Impostare i filtri","Anno solare: "+(s.year==="all"?"tutti":s.year)+". Stagione: "+(s.season==="all"?"tutte":s.season)+
          ". Territorio: "+(s.region==="all"?"tutta Italia":s.region)+"."],
        ["Riprodurre le analisi","Scegliere il raggruppamento per mese, regione, città, teatro, opera o compositore. Per la circolazione confrontare il numero di sedi distinte per opera."],
        ["Prime assolute","Nella panoramica selezionare un singolo anno solare. L'anno storico proviene dalla scheda editoriale dell'opera."],
        ["Data del rapporto","Catalogo revisionato il "+italianDate(s.reviewedOn)+". Esplora interroga il catalogo aggiornato e i risultati possono cambiare."],
        ["Come si calcola la concentrazione","Si individuano le 10 opere con più recite nella selezione (o tutte, se sono meno di 10). Si divide il numero di recite che presentano almeno una di queste opere per il totale delle recite selezionate e si moltiplica per 100. Una recita con due di queste opere conta una sola volta."]
      ]){p.text(h,L,y,12,"bold",BURGUNDY);y=p.paragraph(b,L,y+21,CW,10,15,INK,6)+19;}
    });
    function table(label,tag,title,sub,headers,data,draw,step=32,per=16){
      for(let off=0;off<data.length;off+=per)add(label,p=>{
        p.section(tag,title,sub);p.rect(L,202,CW,30,NAVY);
        for(const [name,x] of headers)p.text(name,L+x,211,8.5,"bold",WHITE);
        data.slice(off,off+per).forEach((v,i)=>{
          const y=232+i*step;if(i%2===0)p.rect(L,y,CW,step,IVORY);draw(p,v,y);
        });
        p.text("Righe "+num(off+1)+"-"+num(Math.min(off+per,data.length))+" di "+num(data.length),L,756,9,"sans",MUTED);
      });
    }
    table("Appendice opere","APPENDICE A","Le opere nel dettaglio","Tutte le opere della selezione, ordinate per recite.",
      [["OPERA / COMPOSITORE",9],["RECITE",235],["SEDI",300],["CITTÀ",355],["REGIONI",420]],
      works,(p,w,y)=>{
        p.text(splitLines(w.title,215,9.5,1)[0]||"",L+9,y+3,9.5,"bold",INK);
        p.text(splitLines(w.composer||"Non indicato",215,8,1)[0]||"",L+9,y+17,8,"sans",MUTED);
        [w.n,w.venues.size,w.cities.size,w.regions.size].forEach((v,i)=>p.text(num(v),L+[235,300,355,420][i],y+9,10,"bold",BURGUNDY));
      });
    table("Appendice regioni","APPENDICE B1","Tutte le regioni rilevate","Recite, opere distinte e teatri con recite per regione.",
      [["REGIONE",9],["RECITE",235],["OPERE",320],["TEATRI",410]],regions,(p,[r,g],y)=>{
        p.text(r,L+9,y+8,10,"bold",INK);
        [g.n,g.works.size,g.venues.size].forEach((v,i)=>p.text(num(v),L+[235,320,410][i],y+8,10,"bold",BURGUNDY));
      },30,17);
    const directory=s.directory?.filter(v=>v&&v.id&&v.name&&(s.region==="all"||v.region===s.region))
      .sort((a,b)=>String(a.region||"").localeCompare(String(b.region||""),"it")||
        String(a.city||"").localeCompare(String(b.city||""),"it")||a.name.localeCompare(b.name,"it"));
    if(directory?.length){
      const pages=[];let entries=[],used=0;
      for(const v of directory){
        const lines=splitLines(v.name,315,9.5,2),height=lines.length>1?38:27;
        if(used+height>500&&entries.length){pages.push(entries);entries=[];used=0;}
        entries.push({v,lines,height});used+=height;
      }
      if(entries.length)pages.push(entries);
      let offset=0;
      for(const items of pages){
        add("Appendice territorio",p=>{
          p.section("APPENDICE B","Regioni e teatri censiti","Recite e opere distinte per teatro, secondo i filtri del rapporto.");
          p.rect(L,202,CW,30,NAVY);
          for(const [name,x] of [["TEATRO / LOCALITÀ",9],["RECITE",335],["OPERE DISTINTE",398]])p.text(name,L+x,211,8.5,"bold",WHITE);
          let y=232;
          items.forEach(({v,lines,height},i)=>{
            if(i%2===0)p.rect(L,y,CW,height,IVORY);
            lines.forEach((line,j)=>p.text(line,L+9,y+3+j*11,9.5,"bold",INK));
            p.text(splitLines([v.city,v.region].filter(Boolean).join(" - "),315,8,1)[0]||"",L+9,y+3+lines.length*11,8,"sans",MUTED);
            const linked=Boolean(v.canonical_venue_id),info=byVenue.get(v.canonical_venue_id);
            p.text(linked?num(info?.n||0):"-",L+335,y+6,10,"bold",BURGUNDY);
            p.text(linked?num(info?.works.size||0):"-",L+398,y+6,10,"bold",BURGUNDY);y+=height;
          });
          p.text("Righe "+num(offset+1)+"-"+num(offset+items.length)+" di "+num(directory.length),L,756,9,"sans",MUTED);
        });offset+=items.length;
      }
    }else add("Appendice territorio",p=>{
      p.section("APPENDICE B","Regioni e teatri censiti",s.directory===null?
        "Directory delle sedi non disponibile.":"Nessuna sede nella directory per il territorio selezionato.");
    });
    const yearOnlyPremieres=s.premieres?.some(e=>!exactPremiere(e.history));
    if(s.premieres!==null)table("Appendice prime","APPENDICE C","Prime assolute documentate",
      "Dati storici dalle schede editoriali Atlas.",
      [["OPERA / COMPOSITORE",9],["PRIMA / LUOGO",260]],s.premieres,(p,e,y)=>{
        const h=e.history;
        p.text(splitLines(e.work.title,245,9.5,1)[0]||"",L+9,y+3,9.5,"bold",INK);
        p.text(splitLines(e.work.composer||"Non indicato",245,8,1)[0]||"",L+9,y+17,8,"sans",MUTED);
        p.text(!yearOnlyPremieres&&exactPremiere(h)?italianDate(h.premiere_date,{premiere:true}):String(h.premiere_year),L+260,y+3,9.5,"bold",BURGUNDY);
        p.text(splitLines([h.premiere_venue,h.premiere_city].filter(Boolean).join(" - ")||"Luogo non indicato",225,8,1)[0]||"",L+260,y+17,8,"sans",MUTED);
      });
    return doc.binary();
  }
  async function create(input){
    // Load the independent venue directory only when exporting the PDF.
    // A directory outage must never prevent viewing the Observatory.
    if(!Array.isArray(input.venues) && typeof window!=="undefined"){
      const urls=[
        "https://raw.githubusercontent.com/jeckodevelopment/opera-atlas/main/public/catalog/venue-directory.json",
        "https://cdn.jsdelivr.net/gh/jeckodevelopment/opera-atlas@main/public/catalog/venue-directory.json"
      ];
      for(const url of urls){
        try{
          const response=await fetch(url,{cache:"no-store",signal:AbortSignal.timeout(10000)});
          if(!response.ok)continue;
          const doc=await response.json();
          if(doc.schema_version!==1||!Array.isArray(doc.venues)||!doc.venues.length||
             doc.venues.some(v=>!v||!v.id||!v.name)||
             new Set(doc.venues.map(v=>v.id)).size!==doc.venues.length)continue;
          input={...input,venues:doc.venues,venuesReviewedOn:doc.reviewed_on};
          break;
        }catch(_error){}
      }
    }
    return new Blob([pdfBytes(input)],{type:"application/pdf"});
  }
  return {version:"manrope-4",create,pdfBytes,summarize,italianDate,exactPremiere};
});

