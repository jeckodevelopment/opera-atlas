"use strict";

/* The only external input is a generated, operator-reviewed JSON export.
   Render via DOM text nodes, not innerHTML; never invent missing times. */
/* Data are loaded from the canonical GitHub feed, not the SFTP copy. */
const PAGE_SIZE = 12;
let viewMode = "staging";
const controls = {
  query: document.getElementById("search"),
  location: document.getElementById("location"),
  radius: document.getElementById("radius"),
  period: document.getElementById("period"),
  sort: document.getElementById("sort"),
  city: document.getElementById("city"),
  region: document.getElementById("region"),
  from: document.getElementById("from"),
  to: document.getElementById("to"),
  time: document.getElementById("time-filter"),
};
const list = document.getElementById("events");
const message = document.getElementById("message");
const count = document.getElementById("count");
const pageLabel = document.getElementById("page-label");
const pager = document.querySelector(".pagination");
const prev = document.getElementById("previous");
const next = document.getElementById("next");
let catalog = [];
let page = 0;
let monthOffset = 0;
let automaticPeriod = true; // Only the initial or explicitly reset search can expand.
let automaticPeriodNotice = "";

function safeSource(uri) {
  try {
    const parsed = new URL(uri);
    return parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

function validEvent(event) {
  return event && typeof event.title === "string" && event.title.trim()
    && typeof event.venue === "string" && event.venue.trim()
    && typeof event.municipality === "string" && event.municipality.trim()
    && typeof event.local_date === "string"
    && /^\d{4}-\d{2}-\d{2}$/.test(event.local_date)
    && typeof event.time_known === "boolean"
    && (event.time_known
      ? typeof event.starts_at === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(event.starts_at)
      : event.starts_at === null)
    && Array.isArray(event.sources)
    && event.sources.some(safeSource);
}

function normalized(value) {
  return String(value || "").normalize("NFKC").toLocaleLowerCase("it").trim();
}

// Approximate municipal centers, not theatre geocodes. Values used solely for
// Indicative straight-line distance between cities for geographic filters.
const CITY_CENTERS = Object.freeze({
  "torino":[45.0703,7.6869],"genova":[44.4056,8.9463],"milano":[45.4642,9.1900],"como":[45.8081,9.0852],
  "pavia":[45.1847,9.1582],"brescia":[45.5416,10.2118],"cremona":[45.1332,10.0227],
  "verona":[45.4384,10.9916],"venezia":[45.4408,12.3155],
  "palermo":[38.1157,13.3615],"parma":[44.8015,10.3279],
  "novara":[45.445,8.622],"bergamo":[45.695,9.670],
  "reggio emilia":[44.698,10.631],"ravenna":[44.418,12.204]
});
function haversine(a,b) {
  const rad = Math.PI/180;
  const dLat=(b[0]-a[0])*rad, dLon=(b[1]-a[1])*rad;
  const h=Math.sin(dLat/2)**2+Math.cos(a[0]*rad)*Math.cos(b[0]*rad)*Math.sin(dLon/2)**2;
  return 6371*2*Math.atan2(Math.sqrt(h),Math.sqrt(1-h));
}
function distanceFor(event) {
  const start=CITY_CENTERS[normalized(controls.location.value)];
  const end=CITY_CENTERS[normalized(event.actual_location?.municipality||event.municipality)];
  return start && end ? Math.round(haversine(start,end)) : null;
}
function matches(event) {
  const phrase=normalized(controls.query.value);
  if (phrase && !normalized([event.title,event.composer,event.venue,event.municipality,event.region,event.project_name,event.actual_location?.venue,event.actual_location?.municipality,event.actual_location?.region].join(" ")).includes(phrase)) return false;
  if (controls.city.value && (event.actual_location?.municipality||event.municipality) !== controls.city.value) return false;
  if (controls.region.value && (event.actual_location?.region||event.region||"") !== controls.region.value) return false;
  if (controls.from.value && event.local_date < controls.from.value) return false;
  if (controls.to.value && event.local_date > controls.to.value) return false;
  if (controls.time.value==="known" && !event.time_known) return false;
  if (controls.time.value==="unknown" && event.time_known) return false;
  if (controls.radius.value!=="all" && controls.location.value!=="") {
    const distance=distanceFor(event);
    if (distance===null || distance>Number(controls.radius.value)) return false;
  }
  return true;
}

function node(tag, cls, text) {
  const element = document.createElement(tag);
  if (cls) element.className = cls;
  if (text !== undefined) element.textContent = text;
  return element;
}

function dateLabel(iso) {
  const d = new Date(iso + "T12:00:00Z");
  return new Intl.DateTimeFormat("it-IT", {day:"numeric",month:"long",year:"numeric",timeZone:"UTC"}).format(d);
}

function editorialImage(type,event,cls) {
  // Photographic assets are optional: they must never prevent catalog rendering.
  const images=window.OperaAtlasImages;
  if(images && typeof images.element==="function" && typeof images[type]==="function") {
    try{return images.element(images[type](event),cls);}catch(error){console.warn("Atlas image fallback",error);}
  }
  const placeholder=node("div",cls+" image-placeholder");
  placeholder.setAttribute("role","img");
  placeholder.setAttribute("aria-label","Illustrazione non disponibile");
  return placeholder;
}

function createCard(event) {
  const article = node("article","event");
  article.append(editorialImage(event.program_id?"program":"work",event,"event-image"));
  const main = node("div","event-main");
  main.append(node("div","event-meta",(event.project_name|| (event.program_id?"Programma composto":"Opera lirica"))+" · "+(event.actual_location?.municipality||event.municipality)));
  const heading = node("h3");
  const title = node("a",null,event.title);
  title.href = event.program_id?window.OperaAtlasCatalog.urls(event).staging:window.OperaAtlasCatalog.urls(event).work;
  heading.append(title);
  main.append(heading);
  if (event.composer) main.append(node("p","composer",event.composer));
  const details = node("div","event-details");
  const venue = node("div","venue");
  const venueLink = node("a",null,event.venue);
  venueLink.href = window.OperaAtlasCatalog.urls(event).venue;
  venue.append(venueLink);
  details.append(venue);
  if(event.actual_location)details.append(node("div","venue",event.actual_location.venue));
  details.append(node("div","city",[event.actual_location?.municipality||event.municipality,event.actual_location?.region||event.region].filter(Boolean).join(" · ")));
  details.append(node("div","time"+(event.time_known?"":" unknown"),
    event.time_known ? "Ore "+event.starts_at.slice(11,16) : "Orario da confermare"));
  main.append(details);
  const detail = node("a","detail-link","Dettagli e date");
  detail.href = window.OperaAtlasCatalog.urls(event).staging;
  main.append(detail);
  article.append(main);
  const side = node("div","event-side");
  const calendar = node("div","calendar");
  const parts = event.local_date.split("-");
  const month = new Intl.DateTimeFormat("it-IT",{month:"short",timeZone:"UTC"})
    .format(new Date(event.local_date+"T12:00:00Z"));
  calendar.append(node("span","calendar-month",month));
  calendar.append(node("span","calendar-day",String(Number(parts[2]))));
  calendar.append(node("span","calendar-year",parts[0]));
  side.append(calendar);
  article.append(side);
  return article;
}

function fillOptions(select, values) {
  for (const value of [...new Set(values.filter(Boolean))].sort((a,b)=>a.localeCompare(b,"it"))) {
    const option = node("option",null,value);
    option.value = value;
    select.append(option);
  }
}

function compactDate(event) {
  const date=new Date(event.local_date+"T12:00:00Z");
  const tile=node("span","home-calendar");
  const month=new Intl.DateTimeFormat("it-IT",{month:"short",timeZone:"UTC"}).format(date).replace(".","").toUpperCase();
  const day=new Intl.DateTimeFormat("it-IT",{weekday:"short",timeZone:"UTC"}).format(date).replace(".","");
  tile.append(node("span","home-calendar-month",month));
  tile.append(node("span","home-calendar-day",String(date.getUTCDate())));
  tile.append(node("span","home-calendar-weekday",day));
  return tile;
}
function createStagingCard(events) {
  const first = events[0];
  const article = node("article","event");
  article.append(editorialImage(first.program_id?"program":"work",first,"event-image"));
  const main = node("div","event-main");
  main.append(node("div","event-meta",first.municipality+" · "+events.length+" repliche"));
  const heading = node("h3");
  const title = node("a",null,first.title);
  title.href = window.OperaAtlasCatalog.urls(first).production;
  heading.append(title);
  main.append(heading);
  if (first.composer) main.append(node("p","composer",first.composer));
  const uniqueVenues=[...new Set(events.map(e=>e.venue+" · "+e.municipality))];
  const theatre=node("p","composer",uniqueVenues.length===1?uniqueVenues[0]:uniqueVenues.length+" teatri · "+uniqueVenues.slice(0,2).join(" · ")+(uniqueVenues.length>2?" e altre sedi":""));
  main.append(theatre);
  const km=distanceFor(first);
  if(km!==null && controls.location.value)main.append(node("p","distance-label","A circa "+km+" km da "+controls.location.value));
  const dates=node("div","home-calendar-list");
  dates.setAttribute("aria-label","Prossime date delle rappresentazioni");
  for(const recita of events.slice(0,3)){
    const dateLink=node("a","home-calendar-link");
    dateLink.href=window.OperaAtlasCatalog.urls(recita).production;
    dateLink.setAttribute("aria-label","Vai alle date: "+dateLabel(recita.local_date));
    dateLink.append(compactDate(recita));
    dates.append(dateLink);
  }
  if(events.length>3)dates.append(node("span","home-calendar-more","+"+(events.length-3)+" altre"));
  main.append(dates);
  const link = node("a","detail-link","Dettagli e rappresentazioni");
  link.href = window.OperaAtlasCatalog.urls(first).production;
  main.append(link);
  article.append(main);
  return article;
}

function groupByStaging(events) {
  const groups = new Map();
  for (const e of events) {
    const key = e.production_group_id || e.staging_id || window.OperaAtlasCatalog.urls(e).staging;
    if (!groups.has(key)) groups.set(key,[]);
    groups.get(key).push(e);
  }
  return [...groups.values()].map(group=>group.sort((a,b)=>a.local_date.localeCompare(b.local_date))).sort((a,b)=>a[0].local_date.localeCompare(b[0].local_date));
}

let workDescriptions={};
async function loadWorkDescriptions(){
  const sources=["./work-synopses.json","https://raw.githubusercontent.com/jeckodevelopment/opera-atlas/main/site/work-synopses.json"];
  for(const uri of sources){
    try{
      const response=await fetch(uri,{cache:"no-store"});
      if(!response.ok)continue;
      const data=await response.json();
      if(data.schema_version===1 && data.synopses && Object.keys(data.synopses).length>=20){
        workDescriptions={...data.synopses,...(data.synopses_by_id||{})};return;
      }
    }catch(error){console.warn("Opera summaries unavailable from",uri,error);}
  }
}
const DISCOVERY_ICONS={calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>',pin:'<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="2.5"/>',book:'<path d="M12 6c-3-3-6-3-10-2v15c4-1 7-1 10 2 3-3 6-3 10-2V4c-4-1-7-1-10 2zm0 0v15"/>',building:'<path d="m2 8 10-6 10 6H2zm2 13h16M6 9v10m6-10v10m6-10v10"/>'};
function discoveryLine(kind,text){
  const row=node("small","discovery-meta");
  if(DISCOVERY_ICONS[kind]){
    const icon=document.createElementNS("http://www.w3.org/2000/svg","svg");
    icon.setAttribute("viewBox","0 0 24 24");icon.setAttribute("aria-hidden","true");
    icon.setAttribute("fill","none");icon.setAttribute("stroke","currentColor");
    icon.setAttribute("stroke-width","1.7");icon.setAttribute("stroke-linecap","round");icon.setAttribute("stroke-linejoin","round");
    // Only static, trusted icon paths from the constant above, never catalog text.
    icon.innerHTML=DISCOVERY_ICONS[kind];row.append(icon);
  }
  row.append(document.createTextNode(text));return row;
}
function imageTile(url,title,subtitle,image,description="",lines=[]){
  const a=node("a","discovery-card");
  a.href=url;
  a.append(image);
  const inside=node("span","discovery-card-body");
  inside.append(node("strong",null,title));
  if(subtitle)inside.append(discoveryLine(null,subtitle));
  for(const [kind,value] of lines){if(value)inside.append(discoveryLine(kind,value));}
  if(description)inside.append(node("span","discovery-description",description));
  a.append(inside);
  const arrow=node("span","discovery-chevron","›");arrow.setAttribute("aria-hidden","true");a.append(arrow);
  return a;
}
// Curated editorial selection (not alphabetical, and not tied to feed ordering).
const HOME_REPERTOIRE_IDS=Object.freeze([
  "oa-w-000026", // Rigoletto — Verdi
  "oa-w-000038", // Il barbiere di Siviglia — Rossini
  "oa-w-000023", // Don Giovanni — Mozart
  "oa-w-000031", // Norma — Bellini
  "oa-w-000022", // Tosca — Puccini
  "oa-w-000021"  // Lucia di Lammermoor — Donizetti
]);
// Images belong to the venue registry, not to a particular performance.
const HOME_THEATRE_ROUTES=Object.freeze([
  "torino/teatro-regio",
  "verona/arena-di-verona",
  "milano/teatro-alla-scala",
  "genova/teatro-carlo-felice",
  "venezia/teatro-la-fenice",
  "napoli/teatro-di-san-carlo"
]);
const homeVenueProfiles=new Map();
async function loadHomeVenueProfiles() {
  const entries=await window.OperaAtlasCatalog.venues();
  homeVenueProfiles.clear();
  for(const venue of entries){
    if(!venue?.city_slug || !venue?.slug)continue;
    homeVenueProfiles.set(venue.city_slug+"/"+venue.slug,venue);
  }
  renderDiscoveries();
}
// Rotate the existing approved editorial pools once per Italian calendar day.
function dailyDiscovery(items,today){
  if(!items.length)return null;
  const day=Math.floor(Date.parse(today+"T00:00:00Z")/86400000);
  return items[((day%items.length)+items.length)%items.length];
}
function renderDiscoveries() {
  const works=new Map(),venues=new Map();
  for(const event of catalog){
    const urls=window.OperaAtlasCatalog.urls(event);
    if(!event.program_id&&!works.has(urls.work))works.set(urls.work,event);
    if(!venues.has(urls.venue))venues.set(urls.venue,event);
  }
  const workBox=document.getElementById("discover-works");
  const venueBox=document.getElementById("discover-venues");
  workBox.replaceChildren();
  venueBox.replaceChildren();
  const workById=new Map([...works].map(([url,event])=>[event.work_id,{url,event}]));
  const workChoices=[],venueChoices=[];
  for(const id of HOME_REPERTOIRE_IDS){
    const selected=workById.get(id);
    if(!selected)continue;
    const {url,event}=selected;
    workChoices.push({url,event});
  }
  // Six intentionally curated destinations, not the first six alphabetical
  // performance venues. San Carlo must appear even before its programme
  // has been ingested into the separate performance feed.
  for(const path of HOME_THEATRE_ROUTES){
    const profile=homeVenueProfiles.get(path);
    const matching=[...venues].find(([url])=>url.endsWith("/"+path+"/"));
    const event=matching?.[1] || (profile ? {
      venue:profile.name,municipality:profile.city,region:profile.region,
      city_slug:profile.city_slug,venue_slug:profile.slug
    } : null);
    if(!event)continue;
    const url=matching?.[0] || window.OperaAtlasCatalog.urls(event).venue;
    const illustrated={...event,
      photo_file:profile?.photo_file,
      photo_source_url:profile?.photo_source_url,
      no_city_fallback:!!profile
    };
    venueChoices.push({url,profile,event,illustrated});
  }
  const work=dailyDiscovery(workChoices,todayInItaly());
  if(work){
    const {url,event}=work;
    workBox.append(imageTile(url,event.title,event.composer,editorialImage("work",event,"discovery-image"),workDescriptions[event.work_id]||(event.work_slug==="la-boheme"?"":workDescriptions[event.work_slug]||""),[["book","Scheda opera"]]));
  }else workBox.append(node("p",null,"Consulta il repertorio completo."));
  const venue=dailyDiscovery(venueChoices,todayInItaly());
  if(venue){
    const {url,profile,event,illustrated}=venue;
    venueBox.append(imageTile(url,profile?.name||event.venue,"",editorialImage("venue",illustrated,"discovery-image"),"",[["pin",event.municipality],["building","Scheda teatro"]]));
  }else venueBox.append(node("p",null,"Consulta la directory dei teatri."));
}
function nextFestival(festivals,events,today){
  const choices=[];
  for(const festival of festivals){
    const dates=[...new Set(events.filter(e=>festival.staging_ids.includes(e.staging_id)&&e.local_date>=today&&["announced","confirmed"].includes(e.status)).map(e=>e.local_date))].sort();
    if(dates.length)choices.push({festival,dates});
  }
  return choices.sort((a,b)=>a.dates[0].localeCompare(b.dates[0])||a.festival.name.localeCompare(b.festival.name,"it"))[0]||null;
}
function festivalDateRange(dates){
  const format=new Intl.DateTimeFormat("it-IT",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
  const label=value=>format.format(new Date(value+"T12:00:00Z"));
  return label(dates[0])+(dates.length>1?" – "+label(dates[dates.length-1]):"");
}
async function renderFestivals(){
  const target=document.getElementById("discover-festivals");
  if(!target)return;
  target.replaceChildren(node("p",null,"Verifica dei programmi festivalieri…"));
  try{
    const festivals=await window.OperaAtlasFestivals.load();
    target.replaceChildren();
    const selected=nextFestival(festivals,catalog,todayInItaly());
    if(!selected){target.append(node("p",null,"Nessun festival con recite future pubblicate."));return;}
    const {festival,dates}=selected;
    const url="./directory.html?section=festival&id="+encodeURIComponent(festival.id);
    target.append(imageTile(url,festival.name,"",editorialImage("festival",festival,"discovery-image"),"",[["calendar",festivalDateRange(dates)],["pin",festival.city]]));
  }catch{
    target.replaceChildren(node("p",null,"I festival torneranno presto disponibili."));
  }
}
function todayInItaly() {
  const parts = new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Rome",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
  const part = key => parts.find(p=>p.type===key).value;
  return part("year")+"-"+part("month")+"-"+part("day");
}
// National inventory, independent of the visitor's geographic and date filters.
// Published announced and confirmed performances count; cancelled/postponed dates do not.
function futureCatalogCounts(events, today, urls) {
  const productions=new Set(), performances=new Set(), works=new Set(), venues=new Set(), cities=new Set();
  const canonical=value=>String(value||"").normalize("NFKC").toLocaleLowerCase("it").trim();
  for(const e of events){
    if(e.local_date<today || !["announced","confirmed"].includes(e.status))continue;
    const routes=urls(e);
    const performance=e.id||JSON.stringify([e.staging_id||routes.staging,e.local_date,e.starts_at||null]);
    if(performances.has(performance))continue;
    performances.add(performance);
    productions.add(e.production_group_id||e.staging_id||routes.staging);
    addCatalogWorkKeys(works,e,routes.work);
    const location=e.actual_location;
    if(location?.venue && location?.municipality){
      venues.add("location:"+canonical(location.municipality)+"|"+canonical(location.venue));
    }else{
      venues.add(e.venue_id||routes.venue);
    }
    cities.add(canonical(location?.municipality||e.municipality));
  }
  return {productions:productions.size,performances:performances.size,works:works.size,venues:venues.size,cities:cities.size};
}

function addCatalogWorkKeys(works,event,workRoute){
  if(event.program_id){
    const canonical=value=>String(value||"").normalize("NFKC").toLocaleLowerCase("it").trim();
    for(const component of event.program_components||[]){
      const key=component.work_id||((component.title&&component.composer)
        ? canonical(component.title)+"|"+canonical(component.composer) : "");
      if(key)works.add(key);
    }
  }else if(event.work_id||workRoute){
    works.add(event.work_id||workRoute);
  }
}

function filteredResultsLabel(events,urls){
  const works=new Set();
  for(const event of events){
    const fallbackRoute=event.work_id||event.program_id ? null : urls(event).work;
    addCatalogWorkKeys(works,event,fallbackRoute);
  }
  const number=new Intl.NumberFormat("it-IT");
  return number.format(works.size)+(works.size===1?" opera":" opere")+" in scena · "
    +number.format(events.length)+(events.length===1?" rappresentazione":" rappresentazioni");
}

function renderFutureCatalogCounts(){
  const counts=futureCatalogCounts(catalog,todayInItaly(),window.OperaAtlasCatalog.urls);
  for(const [key,value] of Object.entries(counts)){
    const element=document.querySelector('[data-atlas-count="'+key+'"]');
    if(element)element.textContent=new Intl.NumberFormat("it-IT").format(value);
  }
}

function defaultPeriod() {
  const today = todayInItaly();
  const end = new Date(today+"T12:00:00Z");
  end.setUTCDate(end.getUTCDate()+29);
  controls.from.value = today;
  controls.to.value = end.toISOString().slice(0,10);
}
function orderedEvents() {
  const filtered=catalog.filter(matches);
  if(controls.sort.value==="title") filtered.sort((a,b)=>a.title.localeCompare(b.title,"it")||a.local_date.localeCompare(b.local_date));
  else if(controls.sort.value==="distance")filtered.sort((a,b)=>(distanceFor(a)??Infinity)-(distanceFor(b)??Infinity)||a.local_date.localeCompare(b.local_date));
  return filtered;
}
function calendarMonth(events) {
  const panel=document.getElementById("calendar-view");
  panel.replaceChildren();
  const current=new Date(todayInItaly()+"T12:00:00Z");
  const month=new Date(Date.UTC(current.getUTCFullYear(),current.getUTCMonth()+monthOffset,1,12));
  const year=month.getUTCFullYear(),m=month.getUTCMonth();
  const header=node("div","month-header");
  const back=node("button",null,"‹ Mese precedente"), nextMonth=node("button",null,"Mese successivo ›");
  back.type=nextMonth.type="button";
  back.addEventListener("click",()=>{monthOffset--;calendarMonth(events);});
  nextMonth.addEventListener("click",()=>{monthOffset++;calendarMonth(events);});
  header.append(back,node("h3",null,new Intl.DateTimeFormat("it-IT",{month:"long",year:"numeric",timeZone:"UTC"}).format(month)),nextMonth);
  panel.append(header);
  const grid=node("div","calendar-grid");
  for(const name of ["Lun","Mar","Mer","Gio","Ven","Sab","Dom"])grid.append(node("div","weekday",name));
  const first=(month.getUTCDay()+6)%7;
  for(let i=0;i<first;i++)grid.append(node("div","calendar-blank"));
  const total=new Date(Date.UTC(year,m+1,0)).getUTCDate();
  for(let day=1;day<=total;day++){
    const iso=year+"-"+String(m+1).padStart(2,"0")+"-"+String(day).padStart(2,"0");
    const cell=node("div","calendar-cell");
    cell.append(node("strong",null,String(day)));
    for(const e of events.filter(x=>x.local_date===iso)){
      const link=node("a","calendar-event",e.title+" · "+e.municipality+(e.time_known?" · "+e.starts_at.slice(11,16):""));
      link.href=window.OperaAtlasCatalog.urls(e).production;
      cell.append(link);
    }
    grid.append(cell);
  }
  panel.append(grid);
}
function expandInitialPeriodIfEmpty() {
  if (!automaticPeriod) return "";
  const original = controls.period.value;
  // The initial 30-day window is preferred whenever it contains even one performance.
  if (orderedEvents().length) return "";
  if (controls.period.value === "30") {
    controls.period.value = "90";
    syncPeriod();
  }
  if (!orderedEvents().length && controls.period.value === "90") {
    controls.period.value = "all";
    syncPeriod();
  }
  if (controls.period.value === original) return "";
  return controls.period.value === "90"
    ? "Nessuno spettacolo nei prossimi 30 giorni: mostriamo quelli dei prossimi 3 mesi."
    : "Nessuno spettacolo nei prossimi 30 giorni o 3 mesi: mostriamo tutte le date future.";
}
function render() {
  if (automaticPeriod) automaticPeriodNotice = expandInitialPeriodIfEmpty() || automaticPeriodNotice;
  else automaticPeriodNotice = "";
  const notice = document.getElementById("automatic-period-note");
  notice.textContent = automaticPeriodNotice;
  notice.hidden = !automaticPeriodNotice;
  const filtered=orderedEvents();
  const entries=viewMode==="staging"?groupByStaging(filtered):filtered;
  const pages=Math.ceil(entries.length/PAGE_SIZE);
  page=Math.max(0,Math.min(page,Math.max(0,pages-1)));
  list.replaceChildren();
  const isCalendar=viewMode==="calendar";
  list.hidden=isCalendar;
  document.getElementById("calendar-view").hidden=!isCalendar;
  pager.hidden=isCalendar||pages<=1;
  if(isCalendar)calendarMonth(filtered);
  else{
    const visible=entries.slice(page*PAGE_SIZE,(page+1)*PAGE_SIZE);
    if(viewMode==="staging")visible.forEach(group=>list.append(createStagingCard(group)));
    else visible.forEach(event=>list.append(createCard(event)));
    if(!filtered.length){
      const empty=node("div","empty");
      empty.append(node("strong",null,catalog.length?"Nessuno spettacolo per questa ricerca.":"Nessuna recita pubblicata."));
      empty.append(node("p",null,"Non ci sono spettacoli per i filtri selezionati."));
      if (controls.radius.value !== "all") {
        const wider=node("button","reset","Amplia la distanza");
        wider.type="button";
        wider.addEventListener("click",()=>{
          automaticPeriod=false;
          controls.radius.value=controls.radius.value==="200"?"all":"200";
          page=0;render();
        });
        empty.append(wider);
      }
      list.append(empty);
    }
  }
  count.textContent=filteredResultsLabel(filtered,window.OperaAtlasCatalog.urls);
  prev.disabled=page===0;next.disabled=page>=pages-1;
  pageLabel.textContent=pages?"Pagina "+(page+1)+" di "+pages:"";
}
function syncPeriod(){
  const today=todayInItaly();
  controls.from.value=today;
  if(controls.period.value==="all")controls.to.value="";
  else{
    const end=new Date(today+"T12:00:00Z");
    end.setUTCDate(end.getUTCDate()+Number(controls.period.value)-1);
    controls.to.value=end.toISOString().slice(0,10);
  }
}
function populateLocations(){
  const cities=[...new Set(catalog.map(x=>x.municipality))].sort((a,b)=>a.localeCompare(b,"it"));
  controls.location.replaceChildren(node("option",null,"Tutta Italia"));
  controls.location.firstChild.value="";
  for(const city of cities){const opt=node("option",null,city);opt.value=city;controls.location.append(opt);}
  controls.location.value=cities.includes("Torino")?"Torino":"";
}

async function initialize() {
  try {
    const documentData = await window.OperaAtlasCatalog.load();
    await window.OperaAtlasImages?.load?.();

    if (documentData.warning) message.textContent = documentData.warning;

    if (!documentData || documentData.schema_version !== 1 || !Array.isArray(documentData.performances)) {
      throw new Error("schema non supportato");
    }
    const raw = documentData.performances;
    catalog = raw.filter(validEvent).sort((a,b)=>a.local_date.localeCompare(b.local_date) ||
      (a.starts_at || "").localeCompare(b.starts_at || ""));
    if (raw.length !== catalog.length) {
      message.textContent = "Alcuni spettacoli non sono disponibili.";
    }

    renderFutureCatalogCounts();
    fillOptions(controls.city,catalog.map(x=>x.actual_location?.municipality||x.municipality));
    populateLocations();
    renderDiscoveries();
    loadHomeVenueProfiles().catch(error=>console.warn("Home theatre photos unavailable",error));
    loadWorkDescriptions().then(renderDiscoveries).catch(error=>console.warn("Opera descriptions unavailable",error));
    renderFestivals();
    fillOptions(controls.region,catalog.map(x=>x.actual_location?.region||x.region));
    render();
  } catch (error) {
    console.error("Opera Atlas catalog initialization failed",error);
    count.textContent = "Dati non disponibili";
    document.querySelectorAll("[data-atlas-count]").forEach(el=>{el.textContent="—";});
    list.replaceChildren(node("p","empty","Non è stato possibile caricare il catalogo verificato. Riprova più tardi."));
    pager.hidden = true;
  }
}

document.getElementById("filters").addEventListener("submit",event=>{event.preventDefault();automaticPeriod=false;page=0;render();document.getElementById("results-title").scrollIntoView({behavior:"smooth"});});
document.querySelectorAll("[data-catalog-view]").forEach(button=>{
  button.addEventListener("click",()=>{
    viewMode=button.dataset.catalogView;
    document.querySelectorAll("[data-catalog-view]").forEach(item=>{
      const active=item===button;item.classList.toggle("active",active);
      item.setAttribute("aria-pressed",active?"true":"false");
    });
    page=0;render();
  });
});
for(const [name,control] of Object.entries(controls)){
  control.addEventListener("change",()=>{
    automaticPeriod=false;
    if(name==="period")syncPeriod();
    page=0;render();
  });
  if(name==="query")control.addEventListener("input",()=>{automaticPeriod=false;page=0;render();});
}
document.getElementById("locate-me").addEventListener("click",()=>{
  if(!navigator.geolocation){message.textContent="Posizione non disponibile in questo browser.";return;}
  navigator.geolocation.getCurrentPosition(position=>{
    const coords=[position.coords.latitude,position.coords.longitude];
    const candidates=[...controls.location.options].filter(option=>option.value&&CITY_CENTERS[normalized(option.value)])
      .map(option=>({city:option.value,distance:Math.round(haversine(coords,CITY_CENTERS[normalized(option.value)]))}))
      .sort((a,b)=>a.distance-b.distance);
    if(!candidates.length||candidates[0].distance>80){
      message.textContent="Nessuna città censita sufficientemente vicina. Scegli una località manualmente.";
      return;
    }
    automaticPeriod=false;controls.location.value=candidates[0].city;page=0;render();
    message.textContent="Località impostata sulla città censita più vicina ("+candidates[0].city+"). La posizione esatta non viene conservata.";
  },()=>{message.textContent="Localizzazione non autorizzata o non disponibile. Puoi scegliere una città manualmente.";},
  {enableHighAccuracy:false,timeout:9000,maximumAge:0});
});
document.getElementById("reset").addEventListener("click",()=>{
  controls.query.value=controls.city.value=controls.region.value=controls.time.value="";
  controls.location.value="Torino";controls.radius.value="100";controls.period.value="30";controls.sort.value="date";
  automaticPeriod=true;automaticPeriodNotice="";syncPeriod();page=0;render();
});
prev.addEventListener("click",()=>{page--;render();});
next.addEventListener("click",()=>{page++;render();});
syncPeriod();
initialize();