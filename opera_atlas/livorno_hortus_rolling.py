"""Official Hortus Harmonicus festival: opera only at the Teatro Goldoni.
The event's own archive backlink supplies its edition year; the heading
supplies local date/time and venue, not the generic WordPress timestamps.
"""
from datetime import date
import re
from urllib.parse import urlsplit,urljoin
from opera_atlas.national_detail_parser import clean,MONTHS
KEY='livorno-hortus-harmonicus-rolling'
INDEX='https://www.hortusharmonicus.it/'
VENUE='Teatro Goldoni'
CITY='Livorno'
class NotOpera(ValueError):pass

def eligible(url):
 p=urlsplit(url)
 return p.scheme=='https' and p.netloc=='www.hortusharmonicus.it' and not p.query and not p.fragment and bool(re.fullmatch(r'/portfolio/[a-z0-9-]+/',p.path))

def extract_index(html,url):
 if url!=INDEX or not re.search(r'data-project-cat="festival-20\d\d\s*"',html):raise ValueError('Hortus festival portfolio not recognized')
 result=set()
 for card in re.split(r'<div\b[^>]*data-project-cat="festival-20\d\d\s*"[^>]*>',html)[1:]:
  card=card.split('<!--/work-item-->',1)[0]
  if 'Teatro Goldoni · Livorno' not in clean(card):continue
  links=re.findall(r'<a\b[^>]*href="([^\"]+)"',card)
  for link in links:
   target=urljoin(url,link)
   if eligible(target):result.add(target)
 return sorted(result)

def parse_detail(html,url):
 if not eligible(url):raise ValueError('unapproved festival event')
 title=re.search(r'<h1\b[^>]*>(.*?)</h1>',html,re.I|re.S)
 if not title:raise ValueError('festival work heading absent')
 name=clean(title[1]);body=clean(html[title.end():]);before=html[max(0,title.start()-1200):title.start()]
 credit=re.findall(r'<h4\b[^>]*>(.*?)</h4>',before,re.I|re.S)
 if re.search(r'(?i)\b(?:gal[aà]|recital|concerto|visita|balletto|laboratorio)\b',name) and 'in forma di concerto' not in name.lower():raise NotOpera('not an opera title')
 if re.search(r'(?i)\b(?:evento annullato|spettacolo annullato|recita annullata|riduzione per le scuole|riservato alle scuole)\b',body):raise NotOpera('cancelled or excluded production')
 if not (re.search(r'(?i)\blibretto\b',body) and re.search(r'(?i)\b(?:opera|dramma|melodramma)\b',body) and re.search(r'(?i)\bregia\b',body)):
  raise NotOpera('no complete operatic production credit')
 if not credit:raise ValueError('composer heading absent')
 composer=clean(credit[-1]);
 if not re.fullmatch(r"[A-Za-zÀ-ÿ.'’\-]+(?:\s+[A-Za-zÀ-ÿ.'’\-]+){1,5}",composer):raise ValueError('invalid composer heading')
 year=re.search(r'<li[^>]*id="all-items"[^>]*>\s*<a[^>]*href="https://www\.hortusharmonicus\.it/festival-(20\d{2})/"',html,re.I)
 if not year:raise ValueError('festival edition year not verified')
 heading=re.findall(r'<h3\b[^>]*>(.*?)</h3>',html[title.end():],re.I|re.S)
 slots=[]
 for h in heading:
  match=re.search(r'(?i)\b(\d{1,2})\s+([a-zà-ÿ]+),?\s+ore\s+([01]?\d|2[0-3])[:.]([0-5]\d),?\s+Livorno\s+Teatro Goldoni\b',clean(h))
  if not match:continue
  d,m,hh,mm=match.groups()
  if m.lower() not in MONTHS:raise ValueError('unknown festival month')
  day=date(int(year[1]),MONTHS[m.lower()],int(d)).isoformat();slots.append((day,f'{int(hh):02d}:{mm}'))
 if not slots or len(slots)!=len(set(slots)):raise ValueError('festival showtime/venue missing')
 return name,composer,VENUE,slots
