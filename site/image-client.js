"use strict";
/* Photo selections are historical/illustrative, never photos of the current production.
   Commons file pages and license/attribution sources are listed in credits.html.
   Venue photos and opera artwork are selected independently; historical cover documents are preferred. Missing archival items remain visibly editorial, never represented as historical posters. */
window.OperaAtlasImages=Object.freeze((()=>{
  const FILES={
    "torino":"Teatro Regio - foto aerea.jpg",
    "como":"Teatro Sociale di Como.jpg",
    "pavia":"Teatro Fraschini - Pavia.jpg",
    "brescia":"Teatro Grande (Sala).jpg",
    "cremona":"Teatro Ponchielli in Cremona (1).jpg",
    "milano":"Teatro alla Scala interior Milan.jpg",
    "verona":"Arena di Verona esterno.jpg",
    "venezia":"Teatro-la-fenice-sala.jpg",
    "palermo":"Interior of Teatro Massimo (Palermo) SAM 0420.JPG",
    "parma":"Interior of Teatro Regio, Parma, Italy.JPG",
    "novara":"Teatro Coccia Novara.jpg",
    "bergamo":"Teatro Donizetti Bergamo - Esterno.jpg",
    "reggio emilia":"Teatro Valli Reggio Emilia.JPG",
    "ravenna":"Teatro Dante Alighieri Ravenna.jpg",
    "pesaro":"TeatroRossiniPesaro.jpg"
  };
  // Legacy homepage cards without a venue-directory record: exact identities only.
  const VENUE_NAMES={
    "torino":["Teatro Regio"],"como":["Teatro Sociale"],"pavia":["Teatro Fraschini"],
    "brescia":["Teatro Grande"],"cremona":["Teatro Ponchielli"],
    "milano":["Teatro alla Scala"],"verona":["Arena di Verona"],
    "venezia":["Teatro La Fenice"],"palermo":["Teatro Massimo"],
    "parma":["Teatro Regio di Parma"],"novara":["Teatro Coccia"],
    "bergamo":["Teatro Donizetti"],"reggio emilia":["Teatro Valli"],
    "ravenna":["Teatro Dante Alighieri"],"pesaro":["Teatro Rossini"]
  };
  const WORKS={
    "la-traviata":"Traviata.jpg",
    "carmen":"1875 Carmen poster.jpg",
    "tosca":"Puccini Tosca.jpg",
    "rigoletto":"Rigoletto premiere poster.jpg",
    "aida":"Giuseppe Verdi - Hippodrome Opera Company - Aida poster.jpg",
    "la-boheme":"La Boheme poster by Hohenstein.PNG",
    "turandot":"Poster Turandot.jpg",
    "salome":"Max Tilke- Poster-of-opera-salome-richard-strauss.jpg",
    "nabucco":"Nabucco - 1852 cover.jpg",
    "otello":"Poster Otello by Giuseppe Verdi.jpg",
    "madama-butterfly":"Hohenstein Madama Butterfly.jpg",
    "don-giovanni":"Theatre Poster for Don Giovanni.jpg",
    "iris":"Iris, opera by Pietro Mascagni, poster by Adolf Hohenstein.jpg",
    "cavalleria-rusticana":"Cavalleria rusticana poster.jpg",
    "pagliacci":"Pagliacci Original Score Cover.jpg",
    "italiana-in-algeri":"1930-Italiana-in-Algeri.jpg",
    "jenufa":"Jenufa.jpg",
    "evgenij-onegin":"\"Eugene Onegin\" opera poster,1937, Yerevan Opera Theatre.jpg",
    "un-ballo-in-maschera":"Giuseppe Verdi, Un Ballo in maschera, Vocal score frontispiece - restoration.jpg",
    "macbeth":"Locandina macbeth a firenze, 1847.jpg",
    "samson-et-dalila":"Samson et Dalila. Opéra de C. Saint-Saens affiche, Georges Antoine Rochegrosse.jpg",
    "lucia-di-lammermoor":"Mdlle. Jenny Lind, as 'Lucia di Lammermoor,' at Her Majesty's Theatre. (BM 1901,1022.1647).jpg",
    "edgar":"Romilda Pantaleoni as Tigrana in Puccini's Edgar - Milan 1889.png",
    "fedora":"Ida Aalberg i titelrollen i operan Fedora av Umberto Giordano - 1900 SLSA 1270 34 foto 29.jpg",
    "death-in-venice":"Pears death in venice.jpg",
    "nixon-in-china":"Dortmund Kampstr Nixon in China IMG 20230315 1145.jpg"
  };
  // Identity-pinned historical works: never allow a cached older feed to
  // restore temporary staging photos of these six operas. ID + composer is
  // mandatory, so homonymous compositions cannot share a poster.
  const HISTORIC_POSTER_PINS=Object.freeze({
    "oa-w-000001":{composer:"Giuseppe Verdi",file:"Traviata.jpg"},
    "oa-w-000002":{composer:"Gioachino Rossini",file:"1930-Italiana-in-Algeri.jpg"},
    "oa-w-000006":{composer:"Ruggero Leoncavallo",file:"Pagliacci Original Score Cover.jpg"},
    "oa-w-000010":{composer:"Pëtr Il'ič Čajkovskij",file:'"Eugene Onegin" opera poster,1937, Yerevan Opera Theatre.jpg'},
    "oa-w-000011":{composer:"Giacomo Puccini",file:"Poster Turandot.jpg"},
    "oa-w-000025":{composer:"Giuseppe Verdi",file:"Nabucco - 1852 cover.jpg"}
  });
  // Published by the catalog workflow, not by an FTPS site rebuild.
  // A static site update is needed once to enable this feed; subsequent
  // newly catalogued operas automatically gain an image reference.
  const POSTER_FEED="https://raw.githubusercontent.com/jeckodevelopment/opera-atlas/main/public/catalog/work-posters.json";
  let local={commons:{},external:{}};
  let posters={};
  let posterSchema=0;
  let pending=null;
  function load(){
    if(pending)return pending;
    pending=(async()=>{
      try{
        const response=await fetch("/atlas/media-local-resolutions.json",{cache:"no-store"});
        if(response.ok){
          const body=await response.json();
          if(body.schema_version===1 && body.commons && body.external)local=body;
        }
      }catch(error){console.warn("Atlas local media unavailable",error);}
      try{
        const response=await fetch(POSTER_FEED,{cache:"no-store"});
        if(!response.ok)throw new Error("poster registry unavailable");
        const body=await response.json();
        if(![1,2].includes(body.schema_version) || !body.works ||
           Array.isArray(body.works))
          throw new Error("invalid poster registry");
        posterSchema=body.schema_version;
        posters=body.works;
      }catch(error){
        // The original generated cover remains available even when the
        // feed or a third-party image provider is inaccessible.
        console.warn("Atlas poster registry unavailable",error);
      }
    })();
    return pending;
  }
  const normalize=value=>String(value||"").normalize("NFKD").replace(/[\u0300-\u036f]/g,"")
    .replace(/^l['’]/i,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
  const commune=value=>String(value||"").toLowerCase().trim();
  const esc=value=>String(value||"").replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  function commons(file){
    return "https://commons.wikimedia.org/wiki/Special:Redirect/file/"+
      encodeURIComponent(file.replaceAll(" ","_"))+"?width=720";
  }
  function poster(title,kind="work"){
    // Every title has its own locally generated art direction, not a generic placeholder.
    const value=String(title||"Opera");
    const seed=[...value].reduce((a,c)=>(Math.imul(a,33)+c.charCodeAt(0))>>>0,5381);
    const palettes=[["#101c2b","#b48b52","#d8bf94"],["#28332a","#bd9d68","#efe1b4"],
      ["#3d2330","#c09770","#f3d7bb"],["#242d38","#9c9c9b","#eed9a6"],
      ["#3d2b20","#ad916d","#e9bf83"],["#1e343e","#c8a36b","#d2e2df"],
      ["#332539","#d0ab71","#f3ddd2"],["#253b36","#b4a06a","#cfe1cd"]];
    const colors=palettes[seed%palettes.length];
    const icon=seed%5;
    const motifs=[
      '<path d="M225 550Q375 150 525 550M255 550Q375 230 495 550" fill="none" stroke="ACCENT" stroke-width="17"/>',
      '<path d="M195 480Q375 180 555 480Q375 625 195 480Z" fill="none" stroke="ACCENT" stroke-width="17"/><circle cx="375" cy="464" r="62" fill="ACCENT" opacity=".45"/>',
      '<path d="M220 550L310 290L375 420L445 255L530 550Z" fill="none" stroke="ACCENT" stroke-width="14"/><circle cx="375" cy="235" r="50" fill="ACCENT" opacity=".38"/>',
      '<circle cx="375" cy="390" r="145" fill="none" stroke="ACCENT" stroke-width="14"/><path d="M310 260Q450 325 310 530" fill="none" stroke="ACCENT" stroke-width="17"/>',
      '<path d="M200 545Q250 265 375 345Q500 265 550 545M225 505L525 505" fill="none" stroke="ACCENT" stroke-width="17"/>'
    ];
    const motif=motifs[icon].replaceAll("ACCENT",colors[1]);
    const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 750 920">'+
      '<rect width="750" height="920" fill="'+colors[0]+'"/>'+
      '<g opacity=".16" fill="none" stroke="'+colors[2]+'">'+
      '<path d="M30 0V920M110 0V920M640 0V920M720 0V920"/>'+
      '<path d="M0 105H750M0 785H750"/></g>'+
      '<path d="M90 100Q375 185 660 100" fill="none" stroke="'+colors[1]+'" stroke-width="7"/>'+
      '<g opacity=".88">'+motif+'</g>'+
      '<path d="M100 645H650" stroke="'+colors[1]+'" stroke-width="3"/>'+
      '<text x="375" y="695" text-anchor="middle" fill="'+colors[2]+'" font-family="Georgia,serif" font-size="25" letter-spacing="5">OPERA+ ATLAS</text>'+
      '<text x="375" y="760" text-anchor="middle" fill="'+colors[2]+'" font-family="Georgia,serif" font-size="35" textLength="570" lengthAdjust="spacingAndGlyphs">'+esc(value)+'</text>'+
      '<text x="375" y="845" text-anchor="middle" fill="'+colors[1]+'" font-family="Georgia,serif" font-size="19" letter-spacing="5">IL TEATRO D’OPERA IN ITALIA</text>'+
      '</svg>';
    return "data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);
  }
  const ORFEO_ART=Object.freeze({src:"/atlas/assets/images/media/d95a6270cfb61bd714233e9b8d35da555a6493068d2935ee5de52087b814f0ec.webp",alt:"Interno del Teatro Orfeo di Taranto: palcoscenico, orchestra, platea e palchi",
    sourceUrl:"https://www.tarantoperafestival.it/",credit:"Taranto Opera Festival, fotografia pubblicata sul sito ufficiale",kind:"verified_festival_venue"});
  function localize(item,title){
    const src=item.src||"";
    // Permit only the reviewed Rho photograph with its exact attribution.
    if(src==="https://wp.bracco.gamma.promemoriagroup.com/wp-content/uploads/2023/02/PAL3329.jpg" &&
       item.kind==="verified_official_venue" &&
       item.sourceUrl==="https://www.archiviostoricobracco.com/it/bracco-stories/cultura/dallindustria-dei-profumi-al-profumo-del-palcoscenico" &&
       item.credit)return item;
    if(item.kind==="verified_official_venue" && item.credit && (
       (src==="https://www.teatrorosminirovereto.it/wp-content/uploads/2025/01/Teatro-Rosmini-1.jpeg" && item.sourceUrl==="https://www.teatrorosminirovereto.it/") ||
       (src==="https://visitcittasantangelo.it/wp-content/uploads/2021/07/Teatro_Comunale_Citta_Sant_Angelo.jpg" && item.sourceUrl==="https://visitcittasantangelo.it/luoghi/teatro-comunale/")))return item;
    if(src==="https://www.arteinvitapinerolo.it/images/home-gruppo.webp" &&
       item.kind==="verified_official_venue" && item.sourceUrl==="https://www.arteinvitapinerolo.it/")return item;
    const reviewedFiles=["473AscoliPTeatroVentidioBasso.JPG","Fermo - Teatro dell'Aquila.JPG",
      "Teatro della Fortuna (78581).jpg","1930-Serva-padrona.jpg"];
    if(reviewedFiles.some(file=>src===commons(file)))return item;
    if(src===ORFEO_ART.src || /^\/atlas\/assets\/images\/(?:media\/[0-9a-f]{64}\.(?:webp|jpg|png)|venues\/(?:sanbapolis-platea|aosta-teatro-splendor|cesena-teatro-alessandro-bonci|massa-teatro-guglielmi|carpi-teatro-comunale)\.jpg|venues\/oa-vd-000(?:071|08[4-9]|09[0-9]|10[0-4])\.webp)$/.test(src) || src.startsWith("data:image/svg+xml;charset=utf-8,"))return item;
    let record=local.external[src];
    if(!record){
      try{
        const url=new URL(src);
        if(url.hostname==="commons.wikimedia.org" && url.pathname.startsWith("/wiki/Special:Redirect/file/")){
          const name=decodeURIComponent(url.pathname.slice("/wiki/Special:Redirect/file/".length)).replaceAll("_"," ");
          record=local.commons[name];
        }
      }catch{}
    }
    if(record && /^\/atlas\/assets\/images\/media\/[0-9a-f]{64}\.(webp|jpg|png)$/.test(record.path)){
      return {src:record.path,alt:record.alt||item.alt,kind:record.kind||item.kind,
        sourceUrl:record.source_url,credit:record.credit,license:record.license,
        fallbackSrc:poster(title),modifications:record.modifications,licenseUrl:record.license_url};
    }
    if(item.fallbackArtwork)return localize(item.fallbackArtwork,title);
    return {src:poster(title),alt:"Illustrazione editoriale — "+title,kind:"unavailable"};
  }
  function photo(file,alt,key){
    return {src:commons(file),alt,fallbackSrc:poster(key||alt)};
  }
  function work(event){
    const title=event?.title||"Opera";
    const slug=event?.work_slug||normalize(title);
    const pinned=event?.work_id && HISTORIC_POSTER_PINS[event.work_id];
    if(pinned && event?.composer===pinned.composer){
      return {src:commons(pinned.file),
        alt:"Manifesto o documento d’archivio di "+title+" — "+pinned.composer,
        fallbackSrc:null,
        sourceUrl:"https://commons.wikimedia.org/wiki/File:"+
          encodeURIComponent(pinned.file.replaceAll(" ","_")),
        credit:"Documento storico · Wikimedia Commons",
        kind:"archival_work_image"};
    }

    // Prefer a work-ID binding staged alongside these exact local bytes.
    // The independently cached GitHub poster feed may lag behind a release.
    const released=local.works?.[event?.work_id];
    if(released && released.work_id===event?.work_id &&
       /^\/atlas\/assets\/images\/media\/[0-9a-f]{64}\.(?:webp|jpg|png)$/.test(released.path)){
      return {src:released.path,alt:released.alt||"Immagine autentica dell’opera "+title,
        kind:released.kind,sourceUrl:released.source_url,credit:released.credit,
        license:released.license,licenseUrl:released.license_url,
        modifications:released.modifications,fallbackSrc:poster(title)};
    }

    // V2 is keyed by permanent work ID, not by title; e.g. Puccini and
    // Leoncavallo both have an opera called La bohème.
    // Legacy title-keyed artwork is not authoritative for a canonical work.
    // Only work-ID keyed evidence may select a published poster.
    const chosen=(posterSchema===2 && event?.work_id ? posters[event?.work_id] : null);
    // TicketOne artwork is explicitly approved for this one canonical work.
    // Never accept arbitrary ticketing artwork by title or for a different work.
    const approvedTicketingArt=event?.work_id==="oa-w-000074" &&
      event?.composer==="Nicola Sani" && title==="Code: Unknown" &&
      chosen?.kind==="ticketing_event_artwork" &&
      chosen?.image_url==="https://www.ticketone.it/obj/media/IT-eventim/teaser/evo/artwork/2027/code-unknow-biglietti.jpg";
    if(chosen && (chosen.kind==="official_production_image" ||
                  chosen.kind==="archival_work_image" ||
                  chosen.kind==="official_coproduction_poster" ||
                  chosen.kind==="official_original_work_artwork" ||
                  chosen.kind==="official_civic_production_image" ||
                  chosen.kind==="verified_historical_theatre_poster" || approvedTicketingArt) &&
       typeof chosen.image_url==="string" && chosen.image_url.startsWith("https://")){
      return {src:chosen.image_url,
        alt:chosen.alt||"Immagine autentica dell’opera "+title,
        fallbackSrc:null,
        sourceUrl:chosen.source_url,credit:chosen.credit,
        license:chosen.license||"",kind:chosen.kind};
    }
    // Legacy static snapshot: use only exact, historically sourced imagery.
    // A missing source must never be replaced with fabricated editorial art.
    const distinctRoute=event?.work_route_slug && event.work_route_slug!==slug;
    const file=distinctRoute ? null : WORKS[slug];
    return file
      ? {src:commons(file),alt:"Documento d’archivio legato a "+title,
         fallbackSrc:null,kind:"archival_work_image"}
      : {src:"",alt:"Immagine autentica non disponibile",kind:"unavailable"};
  }
  function program(event){
    // Only verified component identities can supply a repertoire fallback.
    const alternatives=(event?.program_components||[]).filter(c=>c.work_id)
      .map(c=>localize(work({...c,work_slug:normalize(c.title),work_route_slug:c.work_route_slug}),c.title))
      .filter(a=>a.src && a.sourceUrl && a.kind!=="unavailable");
    const fallback=alternatives[0];
    const art=event?.program_artwork;
    if(art?.kind==="official_program_image" && art.credit && art.source_url &&
       event?.sources?.includes(art.source_url) && /^https:\/\//.test(art.image_url) &&
       /^https:\/\//.test(art.source_url)){
      return {src:art.image_url,alt:art.alt||"Grafica ufficiale del programma",
        fallbackSrc:fallback?.src||null,sourceUrl:art.source_url,credit:art.credit,
        license:art.license||"",kind:art.kind,fallbackArtwork:fallback};
    }
    return fallback ? {...fallback,alt:"Immagine di una delle opere del programma: "+fallback.alt,
      kind:"program_component_image"} : {src:"",alt:"Immagine autentica del programma non disponibile",kind:"unavailable"};
  }
  function venue(event){
    const city=commune(event?.municipality||event?.city);
    const title=event?.venue||event?.name||("Teatro di "+(event?.municipality||event?.city||"Italia"));
    // A city may have several opera theatres: do not show an Arena photo
    // as if it were a photograph of Teatro Filarmonico.
    // Use each theatre's verified file, never a photo of another venue
    // in the same city. Unknown images retain a visibly editorial fallback.
    // The homepage may render a staging before the separate venue directory
    // has finished loading. Use only a venue-specific, sourced photo here,
    // never assume all theatres in one city share the same building.
    // Reviewed venue photographs are served from the Atlas release.
    const storedVenuePhotos={"milano|Teatro Gregorianum":{"id":"oa-vd-000088","sourceUrl":"https://www.gregorianum.com/la-storia","credit":"Sala Gregorianum, fotografia pubblicata sul sito ufficiale","license":"Diritti non specificati; sito ufficiale","alt":"Platea e palcoscenico della Sala Gregorianum a Milano"},"milano|Teatro PIME":{"id":"oa-vd-000089","sourceUrl":"https://centropime.org/affitto-sale/","credit":"Centro PIME, fotografia della sala teatrale","license":"Diritti non specificati; sito ufficiale","alt":"Platea e palcoscenico del Teatro PIME a Milano"},"milano|Teatro Lirico Giorgio Gaber":{"id":"oa-vd-000090","sourceUrl":"https://commons.wikimedia.org/wiki/File:Teatro_Lirico_01.jpg","credit":"Alberto Panzani / Wikimedia Commons","license":"CC BY-SA 4.0","alt":"Facciata del Teatro Lirico Giorgio Gaber su via Larga a Milano"},"rho|Teatro Civico Roberto de Silva":{"id":"oa-vd-000071","sourceUrl":"https://www.archiviostoricobracco.com/it/bracco-stories/cultura/dallindustria-dei-profumi-al-profumo-del-palcoscenico","credit":"Archivio Storico Bracco, vista esterna del teatro (2022)","license":"Diritti non specificati; immagine servita dall’Archivio Storico Bracco","alt":"Facciata vetrata del Teatro Civico Roberto de Silva a Rho"},"fidenza|Teatro Girolamo Magnani":{"id":"oa-vd-000084","sourceUrl":"https://commons.wikimedia.org/wiki/File:Teatro_Girolamo_Magnani_(Fidenza)_-_facciata_1_2019-10-02.jpg","credit":"Parma1983 / Wikimedia Commons","license":"CC BY-SA 4.0","alt":"Facciata del Teatro Girolamo Magnani a Fidenza"},"rovereto|Teatro Zandonai":{"id":"oa-vd-000085","sourceUrl":"https://commons.wikimedia.org/wiki/File:Teatro_comunale_Zandonai_04.jpg","credit":"Lungoleno / Wikimedia Commons","license":"CC BY-SA 4.0","alt":"Facciata del Teatro Zandonai su corso Bettini a Rovereto"},"rovereto|Teatro Rosmini":{"id":"oa-vd-000086","sourceUrl":"https://www.teatrorosminirovereto.it/","credit":"Teatro Rosmini, fotografia pubblicata sul sito ufficiale","license":"Diritti non specificati; immagine servita dal sito ufficiale","alt":"Ingresso e facciata del Teatro Rosmini a Rovereto"},"città sant’angelo|Teatro Comunale":{"id":"oa-vd-000087","sourceUrl":"https://commons.wikimedia.org/wiki/File:CittaSantAngeloTeatroComunale1.jpg","credit":"LigaDue / Wikimedia Commons","license":"CC BY-SA 4.0","alt":"Teatro Comunale di Città Sant’Angelo"}};
    Object.assign(storedVenuePhotos,{
      "camogli|Teatro Sociale di Camogli":{id:"oa-vd-000091",sourceUrl:"https://commons.wikimedia.org/wiki/File:Camogli-teatro_sociale-complesso_(2026).jpg",credit:"Dapa19 / Wikimedia Commons",license:"CC BY-SA 4.0",alt:"Teatro Sociale di Camogli"},
      "pordenone|Teatro comunale Giuseppe Verdi":{id:"oa-vd-000094",sourceUrl:"https://commons.wikimedia.org/wiki/File:Pordenone_silent_film_festival.jpg",credit:"Luke McKernan / Wikimedia Commons",license:"CC BY-SA 2.0",alt:"Platea del Teatro Verdi di Pordenone durante le Giornate del Cinema Muto"},
      "roma|Terme di Caracalla":{id:"oa-vd-000093",sourceUrl:"https://commons.wikimedia.org/wiki/File:Terme_di_Caracalla.jpg",credit:"СССР / Wikimedia Commons",license:"CC BY-SA 2.5 Canada",alt:"Complesso archeologico delle Terme di Caracalla"},
      "parma|Teatro Farnese":{id:"oa-vd-000092",sourceUrl:"https://commons.wikimedia.org/wiki/File:Teatro_Farnese_Parma_01.jpg",credit:"FrDr / Wikimedia Commons",license:"CC BY-SA 4.0",alt:"Interno del Teatro Farnese a Parma"}
    });
    Object.assign(storedVenuePhotos,{"spoleto|Teatro Caio Melisso":{"id":"oa-vd-000095","sourceUrl":"https://teatrostabile.umbria.it/teatro/caio-melisso-spazio-carla-fendi/","credit":"Teatro Stabile dell’Umbria","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro Caio Melisso a Spoleto"},"assisi|Teatro Lyrick":{"id":"oa-vd-000096","sourceUrl":"https://teatrolyrick.com/","credit":"Teatro Lyrick","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro Lyrick a Assisi"},"perugia|Teatro Morlacchi":{"id":"oa-vd-000097","sourceUrl":"https://teatrostabile.umbria.it/teatro/morlacchi/","credit":"Teatro Stabile dell’Umbria","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro Morlacchi a Perugia"},"città di castello|Teatro degli Illuminati":{"id":"oa-vd-000098","sourceUrl":"https://teatrostabile.umbria.it/teatro/teatro-degli-illuminati/","credit":"Teatro Stabile dell’Umbria, foto Pier Nicola Bruno","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro degli Illuminati a Città di Castello"},"todi|Teatro Comunale":{"id":"oa-vd-000099","sourceUrl":"https://teatrostabile.umbria.it/teatro/teatro-comunale/","credit":"Teatro Stabile dell’Umbria, foto Pier Nicola Bruno","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro Comunale a Todi"},"reggio calabria|Teatro Francesco Cilea":{"id":"oa-vd-000100","sourceUrl":"https://turismo.reggiocal.it/cultura/teatro/teatro-cilea","credit":"Turismo Reggio Calabria","license":"Diritti non specificati; immagine dal sito istituzionale","alt":"Teatro Francesco Cilea a Reggio Calabria"}});
    Object.assign(storedVenuePhotos,{
      "arezzo|Casa della Musica":{id:"oa-vd-000104",sourceUrl:"https://commons.wikimedia.org/wiki/File:Palazzo_della_Fraternita_dei_Laici,_Arezzo.jpg",credit:"Fabio Meliciani / Wikimedia Commons",license:"CC BY-SA 4.0",alt:"Palazzo della Fraternita dei Laici, sede della Casa della Musica ad Arezzo"},
      "matera|Cineteatro Comunale Gerardo Guerrieri":{id:"oa-vd-000102",sourceUrl:"https://commons.wikimedia.org/wiki/File:Palazzo_dell%27Annunziata_(Matera).jpg",credit:"Miricasi / Wikimedia Commons",license:"CC BY-SA 4.0",alt:"Palazzo dell’Annunziata, sede del Cineteatro Guerrieri a Matera"},
      "arezzo|Teatro Petrarca":{id:"oa-vd-000101",sourceUrl:"https://commons.wikimedia.org/wiki/File:Teatro_Petrarca_Arezzo.jpg",credit:"Photo2023 / Wikimedia Commons",license:"CC BY 4.0",alt:"Teatro Petrarca ad Arezzo"},
      "luni|Anfiteatro Romano di Luni":{id:"oa-vd-000103",sourceUrl:"https://commons.wikimedia.org/wiki/File:Anfiteatro_romano_di_Luni.jpg",credit:"Angela Tanania / Wikimedia Commons",license:"CC BY-SA 4.0",alt:"Anfiteatro romano di Luni"}
    });
    const storedPhoto=storedVenuePhotos[city+"|"+title];
    if(storedPhoto) return {src:"/atlas/assets/images/venues/"+storedPhoto.id+".webp",
      alt:storedPhoto.alt,sourceUrl:storedPhoto.sourceUrl,credit:storedPhoto.credit,
      license:storedPhoto.license,licenseUrl:storedPhoto.license.startsWith("Diritti non specificati")?"":storedPhoto.license==="CC BY-SA 2.5 Canada"?"https://creativecommons.org/licenses/by-sa/2.5/ca/":storedPhoto.license==="CC BY-SA 2.0"?"https://creativecommons.org/licenses/by-sa/2.0/":"https://creativecommons.org/licenses/by-sa/4.0/",
      modifications:"Ridimensionamento e conversione WebP",kind:"verified_local_venue"};
    const knownVenueFile=city==="genova" && title==="Teatro Carlo Felice"
      ? "Genova - Teatro Carlo Felice.jpg" : null;
    // An explicitly sourced and credited venue photograph may be hosted outside Commons.
    const external=event?.photo_url;
    const regionalPhoto={
      "rovereto|Teatro Rosmini":["https://www.teatrorosminirovereto.it/wp-content/uploads/2025/01/Teatro-Rosmini-1.jpeg","https://www.teatrorosminirovereto.it/"],
      "città sant’angelo|Teatro Comunale":["https://visitcittasantangelo.it/wp-content/uploads/2021/07/Teatro_Comunale_Citta_Sant_Angelo.jpg","https://visitcittasantangelo.it/luoghi/teatro-comunale/"]
    }[city+"|"+title];
    if(regionalPhoto && external===regionalPhoto[0] && event.photo_source_url===regionalPhoto[1] && event.photo_credit){
      return {src:external,alt:event.photo_alt||title,fallbackSrc:null,sourceUrl:event.photo_source_url,
        credit:event.photo_credit,license:event.photo_license||"",kind:"verified_official_venue"};
    }
    if(city==="rho" && title==="Teatro Civico Roberto de Silva" &&
       external==="https://wp.bracco.gamma.promemoriagroup.com/wp-content/uploads/2023/02/PAL3329.jpg" &&
       event?.photo_source_url==="https://www.archiviostoricobracco.com/it/bracco-stories/cultura/dallindustria-dei-profumi-al-profumo-del-palcoscenico"){
      return {src:external,alt:"Facciata vetrata del Teatro Civico Roberto de Silva a Rho",
        fallbackSrc:null,sourceUrl:event.photo_source_url,credit:event.photo_credit,license:event.photo_license,
        kind:"verified_official_venue"};
    }
    if(city==="taranto" && title==="Teatro Orfeo" && external==="https://opera.plus/atlas/assets/images/media/d95a6270cfb61bd714233e9b8d35da555a6493068d2935ee5de52087b814f0ec.webp"
       && event?.photo_source_url===ORFEO_ART.sourceUrl && event?.photo_credit===ORFEO_ART.credit) return ORFEO_ART;
    // Explicitly pin the municipal photograph to this Rome venue: no city-wide
    // fallback or attribution to the separate Teatro Costanzi.
    if(title==="Teatro Nazionale" && city==="roma" &&
       external==="https://www.comune.roma.it/web-resources/cms/images/teatro_nazionale_d0.jpg" &&
       event?.photo_source_url==="https://www.turismoroma.it/it/luoghi/teatro-nazionale" && event?.photo_credit){
      return {src:external,alt:"Fotografia del Teatro Nazionale a Roma",
        fallbackSrc:poster(title),sourceUrl:event.photo_source_url,
        credit:event.photo_credit,license:event.photo_license||""};
    }
    if(city==="trapani" && title==="Teatro M° Tonino Pardo" &&
       external==="https://comune.trapani.it/wp-content/uploads/2024/12/Teatro-Pardo.jpg" && event?.photo_credit && event?.photo_source_url){
      return {src:external,alt:"Immagine istituzionale del Teatro M° Tonino Pardo a Trapani",
        fallbackSrc:null,sourceUrl:event.photo_source_url,
        credit:event.photo_credit,license:event.photo_license||""};
    }
    if(typeof external==="string" && /^https:\/\/salentosagreeventi\.it\/media\/places\/[a-zA-Z0-9/_-]+\.webp$/.test(external)
       && event?.photo_source_url && event?.photo_credit){
      return {src:external,alt:"Fotografia del "+title+" a "+(event?.municipality||event?.city),
        fallbackSrc:poster(title),sourceUrl:event.photo_source_url,
        credit:event.photo_credit,license:event.photo_license||""};
    }
    // Reviewed CC BY photograph is served by Atlas itself, independent of
    // a stale directory feed or the browser's cross-origin image policy.
    if(city==="trento" && ["sanbapolis","teatro-sanbapolis"].includes(normalize(title))){
      return {src:"/atlas/assets/images/venues/sanbapolis-platea.jpg",alt:"Platea del Teatro Sanbàpolis a Trento",
        fallbackSrc:null,sourceUrl:"https://www.comune.trento.it/Vivere-il-Comune/Luoghi/Teatro-Sanbapolis",
        credit:"Archivio Comune di Trento",license:"CC BY 4.0",kind:"verified_local_venue"};
    }
    if(city==="pinerolo" && title==="Teatro Incontro" &&
       external==="https://www.arteinvitapinerolo.it/images/home-gruppo.webp" &&
       event?.photo_source_url==="https://www.arteinvitapinerolo.it/" && event?.photo_credit){
      return {src:external,alt:"Platea e sala del Teatro Incontro di Pinerolo con pubblico",
        fallbackSrc:null,sourceUrl:event.photo_source_url,credit:event.photo_credit,license:event.photo_license||"",kind:"verified_official_venue"};
    }
    if(city==="udine" && title==="Teatro Nuovo Giovanni da Udine" &&
       external==="https://s3-eu-west-1.amazonaws.com/static.opencity.opencontent.it/var/udine/storage/images/media/images/teatro-nuovo-giovanni-da-udine/13452-5-ita-IT/Teatro-Nuovo-Giovanni-Da-Udine_large.jpg" &&
       event?.photo_source_url==="https://www.comune.udine.it/Vivere-il-comune/Luoghi/Teatro-Nuovo-Giovanni-da-Udine"){
      return {src:"/atlas/assets/images/media/eb6b1e38c664d0daba9d0eeabd2bc571acac0df8f29d0700e5c048b9f8a20084.jpg",
        alt:"Teatro Nuovo Giovanni da Udine", sourceUrl:event.photo_source_url,
        credit:event.photo_credit,license:"CC BY 4.0",kind:"verified_local_venue"};
    }
    const verified=event?.photo_file || knownVenueFile;
    // Never infer a photographed building from its city. A city can host
    // multiple theatres, including distinct historic and temporary venues.
    if(city==="voghera" && title==="Teatro Valentino Garavani" &&
       verified==="Teatro Voghera.JPG" &&
       event?.photo_source_url==="https://commons.wikimedia.org/wiki/File:Teatro_Voghera.JPG" &&
       event?.photo_credit){
      return {src:"/atlas/assets/images/media/cd51b7bd5eb3ea681568bf96fe3f0611fe1611413b431fa6b32d02793b1500b4.webp",
        alt:event.photo_alt||"Facciata del Teatro Valentino Garavani a Voghera",
        sourceUrl:event.photo_source_url,credit:event.photo_credit,license:event.photo_license||"CC BY-SA 4.0",
        kind:"verified_local_venue"};
    }
    if(city==="aosta" && title==="Teatro Splendor"){
      return {src:"/atlas/assets/images/venues/aosta-teatro-splendor.jpg",
        alt:"Esterno del Teatro Splendor di Aosta",
        sourceUrl:"https://www.comune.aosta.it/it/page/cinema-teatri",
        credit:"Comune di Aosta — CC BY 4.0",license:"CC BY 4.0",licenseUrl:"https://creativecommons.org/licenses/by/4.0/",kind:"verified_local_venue"};
    }
    const civicPhoto={"cesena|Teatro Alessandro Bonci":{"src":"/atlas/assets/images/venues/cesena-teatro-alessandro-bonci.jpg","alt":"Facciata del Teatro Alessandro Bonci di Cesena","sourceUrl":"https://commons.wikimedia.org/wiki/File:Cesena_Teatro_A.Bonci.jpg","credit":"Otelmar — Wikimedia Commons — CC BY-SA 4.0","license":"CC BY-SA 4.0","licenseUrl":"https://creativecommons.org/licenses/by-sa/4.0/","kind":"verified_local_venue"},"massa|Teatro Guglielmi":{"src":"/atlas/assets/images/venues/massa-teatro-guglielmi.jpg","alt":"Facciata del Teatro Guglielmi di Massa","sourceUrl":"https://commons.wikimedia.org/wiki/File:Massa_-_Teatro_Guglielmi_-_2023-09-04_16-38-29_002.jpg","credit":"Sgado walter — Wikimedia Commons — CC BY-SA 4.0","license":"CC BY-SA 4.0","licenseUrl":"https://creativecommons.org/licenses/by-sa/4.0/","kind":"verified_local_venue"},"carpi|Teatro Comunale":{"src":"/atlas/assets/images/venues/carpi-teatro-comunale.jpg","alt":"Facciata del Teatro Comunale di Carpi","sourceUrl":"https://commons.wikimedia.org/wiki/File:Teatro_comunale_di_Carpi.jpg","credit":"Prelvini — Wikimedia Commons — CC BY-SA 4.0","license":"CC BY-SA 4.0","licenseUrl":"https://creativecommons.org/licenses/by-sa/4.0/","kind":"verified_local_venue"}}[city+"|"+title];
    if(civicPhoto)return civicPhoto;
    if(city==="reggio calabria" && title==="Sagrato Chiesa San Filippo di Pellaro" && verified==="ChiesaSanFilippoPellaro.jpg" && event?.photo_source_url==="https://commons.wikimedia.org/wiki/File:ChiesaSanFilippoPellaro.jpg"){
      return {src:"/atlas/assets/images/media/4bd92d031361871440c9312478ba191d3ccd71cb0a3d4382326ddc5e20522fb2.jpg",alt:"Chiesa di San Filippo di Pellaro, presso il sagrato",sourceUrl:event.photo_source_url,credit:"Miko1987 — Wikimedia Commons — pubblico dominio",license:"Public Domain",kind:"verified_local_venue"};
    }
    const reviewedCommons={
      "roma|Auditorium Parco della Musica Ennio Morricone": ["Parco della Musica di Roma 4.jpg", "6b37dacdecfbbd59231c3d41e54e0e59d3f0656c5f0a3aff2135eb4a82ea65e9"],
      "ascoli piceno|Teatro Ventidio Basso": ["473AscoliPTeatroVentidioBasso.JPG", "eb9d5614d257f7d1c50464a5e3fca0ccd533656b4d1d10ca110d7720f6556302"],
      "fermo|Teatro dell’Aquila": ["Fermo - Teatro dell'Aquila.JPG", "acdf14c4cdbed6f039ca7bd0dd2edd8527179f6ebe13e986cfd10013f82be8cc"],
      "fano|Teatro della Fortuna": ["Teatro della Fortuna (78581).jpg", "db2497dbafbcd957c0f338fa294d23be763c53d110006a8ecaff5d88b29490eb"],
    }[city+"|"+title];
    if(reviewedCommons && verified===reviewedCommons[0] &&
       event?.photo_source_url && event?.photo_credit){
      return {src:"/atlas/assets/images/media/"+reviewedCommons[1]+".jpg",
        alt:"Fotografia del "+title+" a "+(event?.municipality||event?.city),
        sourceUrl:event.photo_source_url,credit:event.photo_credit,license:event.photo_license||"",
        kind:"verified_local_venue"};
    }
    const file=typeof verified==="string" && /^[^/\\]+\.(jpe?g|png|webp)$/i.test(verified)
      ? verified : (VENUE_NAMES[city]?.includes(title) ? FILES[city] : null);
    if(!file)return {src:poster(title,"venue"),alt:"Illustrazione editoriale del "+title};
    const result=photo(file,"Fotografia del "+title+" a "+(event?.municipality||event?.city),title);
    if(verified && event.photo_source_url)result.sourceUrl=event.photo_source_url;
    return result;
  }
  function festival(event){
    if(event?.name==="Taranto Opera Festival" && commune(event.city)==="taranto"
       && event.photo_url==="https://opera.plus/atlas/assets/images/media/d95a6270cfb61bd714233e9b8d35da555a6493068d2935ee5de52087b814f0ec.webp" && event.photo_source_url===ORFEO_ART.sourceUrl
       && event.photo_credit===ORFEO_ART.credit) return ORFEO_ART;
    // Festival photos are identity-specific, not chosen by city: a single
    // municipality may host several unrelated venues or festivals.
    if(typeof event?.photo_file==="string" && event.photo_file &&
       typeof event?.photo_source_url==="string" &&
       event.photo_source_url.startsWith("https://commons.wikimedia.org/wiki/File:")){
      return {src:commons(event.photo_file),
        alt:event.photo_alt||"Sede del festival "+(event.name||""),
        fallbackSrc:null,sourceUrl:event.photo_source_url,
        credit:event.photo_credit||"Wikimedia Commons",kind:"verified_festival_venue"};
    }
    return {src:"",alt:"Fotografia verificata non disponibile",kind:"unavailable"};
  }
  function element(item,cls="card-image"){
    item=localize(item,item.alt||"Opera");
    const picture=document.createElement("img");
    picture.className=cls;
    if(item.src===ORFEO_ART.src)picture.dataset.orfeoCover="interior";
    picture.alt=item.alt;
    picture.loading="lazy";
    picture.decoding="async";
    picture.referrerPolicy="no-referrer";
    picture.addEventListener("error",()=>{
      if(item.fallbackSrc && picture.src!==item.fallbackSrc){
        picture.src=localize({src:item.fallbackSrc},item.alt||"Opera").src;
        if(item.fallbackArtwork){
          const a=item.fallbackArtwork;
          picture.alt="Immagine di una delle opere del programma: "+a.alt;
        }else{
          picture.alt="Illustrazione editoriale — "+item.alt;
          picture.removeAttribute("title");
        }
      }
      else {picture.hidden=true;picture.removeAttribute("src");}
    },{once:true});
    if(item.src)picture.src=item.src;
    else picture.hidden=true;
    return picture;
  }
  function bindHero(){
    const hero=document.querySelector(".hero-image");
    if(!hero)return;
    hero.addEventListener("error",()=>{hero.src=poster("Il teatro d'opera");},{once:true});
  }
  bindHero();
  const wrapped=(fn)=>event=>localize(fn(event),event?.title||event?.venue||event?.name||"Opera");
  return {work:wrapped(work),program:wrapped(program),venue:wrapped(venue),festival:wrapped(festival),element,poster,load,FILES,WORKS};
})());
