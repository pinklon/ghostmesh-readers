#!/usr/bin/env python3
"""Publication gate: local static checks plus remote owner approval verification."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
from datetime import datetime,date,timezone
import hashlib,json,os,re,sys,xml.etree.ElementTree as ET
from generate_site import projections,CATEGORIES,validate_text,validate_link_only_source,validate_paper_source,validate_article_source,validate_repository_source,validate_media_source
from editorial_depth import validate_reader as validate_editorial_depth
from reader_canonical import errors as canonical_reader_errors
from check_social import png_size, Head as SocialHead
from scout_feed import validate_scout,validate_events
from scout_pages import validate_editions,review_url,edition_url
from scout_research import validate_research
ROOT=Path(__file__).resolve().parents[1];SITE=ROOT/'site'
VERDICTS={'Essential','Worth studying','Interesting, unproven','Mostly recycled','Misleading','Not worth your time'}
STATES={'corroborated','partially corroborated','contradicted','disputed','unverified'}
RELATIONS={'examines same claim','extends','challenges','responds to','shares entity','informs architecture','related topic','companion'}
# This static site publishes only reviewed text assets. New asset formats require
# an explicit policy change, so an unfamiliar capture container fails closed.
PUBLIC_TEXT_EXTENSIONS={'.html','.json','.jsonld','.js','.css','.svg','.xml','.webmanifest'}
PUBLIC_TEXT_PATHS={'robots.txt','_headers','llms.txt','social/previews/home.png','social/previews/the-inbox-was-a-boundary.png'}
# Tony approved publication of this exact standalone source asset on November 7.
# This admits its fixed path and bytes, not Python files generally or execution.
PUBLIC_PINNED_TEXT_ASSETS={
 'reader86/hero.jpg':'e57db844bc16accb9aa28429860c20dbef42aa3d65a30163fad918fa789bc403',
 'reader86/og.png':'27ba5046720c7987eaa1e140cf3faae2bffcff130ef203d58082ca3540a73495',
 'reader86/original.png':'9c8ba765dc58ae2840dfa5e821b71e4babc65a874dfc81703b459cebb2db1b74',
 'reader86/clone.png':'8e6c700af7c981326446d86b4806548023b13ee31482b88b62aeab8e3e3928bc',
 'reader86/delta.png':'8d0c0a88c1f1a4968f0c5cfa47f8737a4c4efa2608fc929d13301832a9f5e0af',
 'reader86/r85.jpg':'80f7f0a26c3e205a9c84216262b79681b2f22cac5b459f08204cf23c72e20951',
 'reader86/r83.jpg':'dcbae31b9c88f304ce7ce89a6292ec0b0045374033782ecd421e153be4471c2a',
 'reader86/w118.jpg':'23c8e08e4eac7d8979317f1e4aa35712098d66c6733aa454e53be6230ebd163b',
 'reader86/w119.jpg':'5da3420de59c98cc3d61e9bcbf12347a4d6d9057e08a41a08d056829c9e30343',
 'reader85/hero.png':'4c37ae15ee3fa9daf3b263478e16c84d96a2199c72cd7dced516cc7b8a32bdf9',
 'reader85/participant-transfer.png':'ed68a8cc9e2355cd3ac6d212989fe630ff193cc9768d40a8eb2ed1606901e4d2',
 'reader85/og.png':'3e7c22018dac59f3caea2e14e899859520fdff1dd74f9da6655082e5f2e2234e',
 'reader85/generation-retrieval.png':'86d5408298c70e140b4f7168093830d429e9d92b1223e9c97821df6f4143ba0d',
 'reader85/context-window.png':'a2927927a10333512faff1b9ec4764df2ba46b8810c1112b5365427856a71227',
 'reader84/og.png':'0935f08ce5fcb3a259a9c87369f8068c92097fc6cd5584c7e115032b2122522d',
 'reader83/og.png':'c84af70d65c1b9bcfe3ce60fce5f9ca20a6688c4e682c108163d96a9abbce3a4',
 'reader82/og.png':'5d7a3649d6f077d2c283ea548b2813570ed1bba1bb4d33059494e0d733fc7bfc',
 'reader81/og.png':'ad7372722414a3d0ae72ed310b4d94e1101a590df518698f2e1321e20cdb1a51',
 'reader80/og.png':'6c5038345628502902538af133ce6cbfde91acd1872ed362b31de6e22e4e9d2c',
 'reader79/og.png':'c44992220323ebdceecee9ef3367e2cad19789122b3fa983fd49b1397d059d0c',
 'reader78/og.png':'1d2706b66db5127b2ab2580ff013d3a18859b3cd9b28600808bf0e0f06709b64',
 'reader77/og.png':'28586646e34aeebe32e6e80e74562a3ff4f7e4b743af210ce8396a3a20b35ea0',
 'reader76/og.png':'d9239a0cd964fd0294f42c9ea20956fc6819f7e3c12b4aebd46c0ff956caf276',
 'reader71/hero.png':'c19e4cfca32dfbad31af4d87def7757d0d4fa181fbae9000612df35acbe83164',
 'reader71/square.png':'ebb29949c1f01cd8e8720cf5e72f028013812bc52f6169b78b975defeacc5db9',
 'reader71/og.png':'51becffbfceee3d071500923ebac4670958befb4231c447be389e5524e76ec7c',
 'assets/when-code-gets-cheap-verified-delivery-qwen.png':'444f77a9fc830efec614ed9325c82dcdf64c071ae91e1e751bfa7aebf6bb7054',
 'scout/essays/the-page-left-the-context/retention-probe.py':'1141bbf0efe11407c45455d412067f551fe1304df8ae92f15d5f13ef606010a6'
}
SOURCE_EXTENSIONS=set('.vtt .srt .sbv .ass .ssa .sub .ttml .dfxp .scc .sami .smi .lrc .srv1 .srv2 .srv3 .json3 .mkv .mka .mks .mp4 .m4a .m4v .mp3 .webm .wav .wave .mov .qt .ogg .ogv .oga .opus .flac .aac .aiff .aif .avi .wmv .wma .asf .flv .f4v .mpeg .mpg .mpe .m2v .ts .mts .m2ts .3gp .3g2 .vob .amr .ape .ac3 .aax'.split())
def chapter_label_errors(raw,published):
 """Forward-only navigation lint; do not retroactively rewrite historical Reader pages."""
 if published < '2026-11-01':return []
 chapter_labels=re.findall(r'class="chapter"[^>]*>.*?<h3>(.*?)</h3>',raw,re.S)
 if not chapter_labels:return []
 labels=[re.sub(r'<[^>]+>','',label).strip() for label in chapter_labels]
 errors=[]
 if len(labels)!=len(set(label.casefold() for label in labels)):errors.append('repeated video chapter labels')
 if not all(len(label)>=9 for label in labels):errors.append('chapter labels too generic')
 return errors

def capture_signature(data):
 return (data.startswith((b'\x1a\x45\xdf\xa3',b'OggS',b'fLaC',b'ID3',b'FLV',b'#!AMR',b'WEBVTT'))
         or data[:4] in (b'RIFF',b'FORM')
         or data[4:8] in (b'ftyp',b'moov',b'mdat')
         or data.startswith((b'\x00\x00\x01\xba',b'\x00\x00\x01\xb3')))
def new_reader_canonical_errors(reader, authored):
 """New-Reader-only guard: fail before publication, never rewrite history."""
 if reader['editorialOrder'] < 51:return []  # #51 is order 50 and remains immutable.
 slug=reader['slug'];errors=[]
 if not isinstance(reader.get('archiveCall'),dict):
  errors.append(f'{slug}: new Reader archiveCall must live in catalog, not a Python registry')
 if authored.count('<p class="gm-publication-status" data-gm-release-status="">')!=1:
  errors.append(f'{slug}: new Reader needs one projected publication-status marker before independent review')
 return errors

def forward_reader_artwork_errors(root, reader, html, host):
 """Use the existing article artwork and pinned asset policy, forward only."""
 if reader.get('editorialOrder',0)<75:return []
 slug=reader['slug']; number=reader['editorialOrder']+1; prefix=f'reader{number}'; errors=[]
 def need(ok,msg):
  if not ok:errors.append(f'{slug}: {msg}')
 head=SocialHead();head.feed(html)
 route=f'/{prefix}/og.png'; url=host+route
 for key,value in {'og:type':'article','og:title':reader['title'],'og:url':host+'/'+slug+'/',
                   'og:image':url,'og:image:width':'1200','og:image:height':'630',
                   'twitter:card':'summary_large_image','twitter:image':url}.items():
  need(head.meta.get(key)==[value],f'article-specific social metadata {key}')
 need(head.canonical==[host+'/'+slug+'/'],'social canonical identity')
 for key in ('og:description','og:image:alt'):
  vals=head.meta.get(key,[]);need(len(vals)==1 and len(vals[0].strip())>=20,f'meaningful {key}')
 image=root/'site'/route.lstrip('/'); payload=image.read_bytes() if image.is_file() else b''
 digest=hashlib.sha256(payload).hexdigest()
 need(bool(payload) and png_size(payload)==(1200,630),'decodable 1200x630 article share image')
 need(PUBLIC_PINNED_TEXT_ASSETS.get(route.lstrip('/'))==digest,'share image exact-byte asset allowlist admission')
 manifest=root/'content/reader-artwork'/f'{prefix}-art-manifest.json'
 try:
  m=json.loads(manifest.read_text()); og=m['published']['og']; masters=m['masters']
  need(m['reader']==reader['id'] and m['schemaVersion']==1,'artwork manifest Reader identity')
  need(og['url']==route and og['sha256']==digest and og['dimensions']==[1200,630],'artwork manifest share image binding')
  need(isinstance(masters,dict) and bool(masters),'original artwork master required')
  for name,entry in masters.items():
   if not re.fullmatch(r'[a-z][a-z0-9-]*',name):raise ValueError('invalid master name')
   master=root/'content/reader-artwork'/f'{prefix}-{name}-original.png'
   need(master.is_file() and hashlib.sha256(master.read_bytes()).hexdigest()==entry['sha256'],'artwork master hash binding')
 except (OSError,ValueError,KeyError,TypeError,AttributeError):
  need(False,'valid original artwork manifest required')
 return errors

def source_custody_errors(reader):
 """Check honest public receipt labels; private evidence itself stays outside Git."""
 slug=reader['slug'];receipt=reader.get('legacyReceipt') or {};custody=receipt.get('custody') or {}
 errors=[]
 if not custody.get('status') or not custody.get('note'):
  errors.append(f'{slug}: source custody status and limits required')
 source=receipt.get('source') or {}
 if source.get('url')!=reader['source'].get('url') or source.get('videoId')!=reader['source'].get('videoId'):
  errors.append(f'{slug}: receipt source identity mismatch')
 pack=receipt.get('reasonPack') or {}
 if custody.get('status')=='qualified-private-pack-verified':
  if pack.get('verification')!='pass' or not re.fullmatch(r'[0-9a-f]{64}',pack.get('manifestSha256','')):
   errors.append(f'{slug}: verified pack claim lacks a manifest digest')
 else:
  if pack.get('verification')=='pass':errors.append(f'{slug}: unverified custody claims pack verification')
  inspection=receipt.get('sourceInspection') or {}
  if not all(inspection.get(k) for k in ('method','caveat','publicationBoundary')):
   errors.append(f'{slug}: limited source inspection needs method, caveat and privacy boundary')
  if not any(re.fullmatch(r'[0-9a-f]{64}',v) for k,v in inspection.items() if k.lower().endswith('sha256') and isinstance(v,str)):
   errors.append(f'{slug}: limited source inspection needs a retained-source digest')
 return errors
class Page(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.ids=[];self.links=[];self.text=[];self.hide=0;self.tags=[];self.frames=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs);self.tags.append((t,a))
  if t in ('script','style'):self.hide+=1
  if a.get('id'):self.ids.append(a['id'])
  for k in ('href','src'):
   if a.get(k):self.links.append(a[k])
  if t=='iframe':self.frames.append(a)
  for k in ('content','alt','title','aria-label'):
   if a.get(k):self.text.append(a[k])
 def handle_endtag(self,t):
  if t in ('script','style'):self.hide-=1
 def handle_data(self,d):
  if not self.hide:self.text.append(d)
def check(root=ROOT, *, local_only=False):
 site=root/'site';errors=[]
 event_pr=None
 draft_pr=False
 if os.environ.get('GITHUB_EVENT_NAME')=='pull_request':
  try:
   event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
   event_pr=event['number']
   if not isinstance(event_pr,int) or isinstance(event_pr,bool) or event_pr<1:raise ValueError
   draft_pr=event['pull_request']['draft'] is True
  except (OSError,KeyError,ValueError,TypeError):
   return ['GitHub pull request identity unavailable for editorial gate']
 require_merged=os.environ.get('GITHUB_EVENT_NAME')=='push' and os.environ.get('GITHUB_REF')=='refs/heads/main'
 # Reject links before parsing any public file; never read through to a private target.
 links=[p for p in site.rglob('*') if p.is_symlink()]
 if links:return [f'Public symlink: {p.relative_to(site)}' for p in links]
 def require(ok,msg):
  if not ok:errors.append(msg)
 try:data=json.loads((root/'content/catalog.json').read_text());validate_text(data)
 except (ValueError,KeyError) as e:return ['Catalog: '+str(e)]
 try:
  scout=validate_scout(json.loads((root/'content/scout-public.json').read_text()))
  editions=validate_editions(json.loads((root/'content/scout-editions.json').read_text()),scout)['editions']
  research_source=json.loads((root/'content/scout-research.json').read_text())
  release_events=validate_events(json.loads((root/'content/public-release-events.json').read_text()),data,scout,research_source)
  research=validate_research(research_source,scout,release_events,root)
 except (ValueError,KeyError,TypeError,FileNotFoundError) as e:return ['Scout/feed source: '+str(e)]
 def timestamp(value, label):
  try:
   parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
   require(parsed.tzinfo is not None,label+': timezone required')
   if parsed.tzinfo:require(parsed<=datetime.now(timezone.utc),label+': future timestamp')
  except (ValueError,TypeError):errors.append(label+': invalid timestamp')
 readers=data['readers'];ids={r['id'] for r in readers};slugs={r['slug'] for r in readers}
 baseline=json.loads((root/'docs/baseline-audit.json').read_text())['readers']
 require({r['slug'] for r in baseline}<=slugs,'Existing permalink removed')
 require(len(ids)==len(readers)==len(slugs),'Duplicate Reader identity')
 require(data['schemaVersion']==1,'Unknown schema version')
 all_claims=[c['id'] for r in readers for c in r['claims']]
 require(len(all_claims)==len(set(all_claims)),'Duplicate global claim identity')
 pages={}
 for p in site.rglob('*.html'):
  raw=p.read_text();a=Page();a.feed(raw);pages[p]=a
  require(len(a.ids)==len(set(a.ids)),f'Duplicate HTML ID: {p.relative_to(site)}')
  require('—' not in ''.join(a.text),f'Em dash in rendered strings: {p.relative_to(site)}')
  if p.name=='index.html':require(any(t=='link' and x.get('rel')=='canonical' and x.get('href')==data['host']+'/'+str(p.parent.relative_to(site)).replace('.','').strip('/')+('/' if p.parent!=site else '') for t,x in a.tags),f'Canonical URL: {p.relative_to(site)}')
  for frame in a.frames:require(frame.get('src','') in ('','about:blank'),f'Player loads before opt-in: {p.relative_to(site)}')
 for p,a in pages.items():
  for href in a.links:
   u=urlsplit(href)
   if u.scheme or u.netloc:continue
   target=site/u.path.lstrip('/') if u.path.startswith('/') else p.parent/u.path
   if not u.path:target=p
   if target.is_dir():target=target/'index.html'
   require(target.is_file(),f'Broken local link {p.relative_to(site)}: {href}')
   if u.fragment and target in pages:require(unquote(u.fragment) in pages[target].ids,f'Broken fragment {p.relative_to(site)}: {href}')
 for old in baseline:
  p=site/old['slug']/'index.html';raw=p.read_text()
  require(set(old.get('anchorIds',[]))<=set(pages[p].ids),'Historical anchor removed: '+old['slug'])
  require(re.findall(r'data-start="(\d+)"',raw)==old.get('chapterStarts',[]),'Chapter timestamps drift: '+old['slug'])
 for r in readers:
  slug=r['slug'];p=site/slug/'index.html';raw=p.read_text();a=pages[p]
  annotated=(slug=='uncensored-private-or-sovereign' and 'data-layout-family="annotated-editorial"' in raw)
  errors.extend(canonical_reader_errors(r,raw))
  errors.extend(forward_reader_artwork_errors(root,r,raw,data['host']))
  require(raw.count('src="/assets/reader-search.js"')==1,
          f'{slug}: shared Search controller missing or duplicated')
  if r['editorialOrder'] >= 67:  # Reader #68 forward; historical metadata remains unchanged.
   descriptions=[attrs.get('content','').strip() for tag,attrs in a.tags
                 if tag=='meta' and attrs.get('name')=='description']
   require(len(descriptions)==1 and len(descriptions[0])>=40,
           f'{slug}: missing or generic page description')
   for other in readers:
    if other['slug']==slug:continue
    other_tags=pages[site/other['slug']/'index.html'].tags
    prior=[attrs.get('content','').strip() for tag,attrs in other_tags
           if tag=='meta' and attrs.get('name')=='description']
    require(not prior or descriptions[0]!=prior[0],
            f'{slug}: copied description from {other["slug"]}')
  authored=(root/'content/readers'/f'{slug}.html').read_text()
  errors.extend(new_reader_canonical_errors(r,authored))
  # A draft PR is the preview vehicle, before the owner can inspect and accept.
  # Only new Readers may defer editorial acceptance; ready PRs and main remain strict.
  if not (draft_pr and slug not in {old['slug'] for old in baseline}):
   errors.extend(validate_editorial_depth(root,r,event_pr=event_pr,require_merged=require_merged,
                                         verify_owner_remote=not local_only))
  timestamp(r['updated'],slug+' updated')
  try:date.fromisoformat(r['published'])
  except ValueError:errors.append(slug+': invalid publication date')
  require(r['published']<=r['updated'][:10],slug+': publication after revision')
  require(r['evidenceState']!='partially corroborated' or any(c['status'] in {'corroborated','partially corroborated'} for c in r['claims']),f'{slug}: aggregate evidence promotion')
  require(r['category'] in CATEGORIES and r['verdict'] in VERDICTS,f'Unknown classification {slug}')
  require(r['architectureImpact'] in {'none','watch','investigate','experiment recommended','change proposed'},f'Architecture impact {slug}')
  require(all(r.get(k) for k in ['overview','whyItMatters','ghostMeshTakeaway','published','updated','source','variant','claims','review']),f'Incomplete Reader {slug}')
  if r['source'].get('kind')=='paper':
   try:validate_paper_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: paper has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: paper has a fabricated media frame')
  elif r['source'].get('kind')=='article':
   try:validate_article_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: article has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: article has a fabricated media frame')
  elif r['source'].get('kind')=='repository':
   try:validate_repository_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: repository has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: repository has a fabricated media frame')
  else:
   try:validate_media_source(r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   if slug not in {old['slug'] for old in baseline}:errors.extend(source_custody_errors(r))
   aspect=r['source'].get('mediaAspect')
   require(aspect in {'16:9','9:16','1:1','unknown'},f'{slug}: source aspect missing or invalid')
   if annotated:
    require(raw.count('id="video-frame"')==1 and 'id="play-source"' in raw and 'class="source-film"' in raw,
            f'{slug}: annotated opt-in source player missing')
    require('class="source-chapters"' in raw, f'{slug}: annotated source chapters missing')
   elif aspect!='unknown' or r['source'].get('unknownAspectPlayerApproved'):
    require(raw.count('gm-media-frame')==1 and raw.count(f'data-gm-aspect="{aspect}"')==1,f'{slug}: shared source player or aspect missing')
    require('gm-source-layout' in raw or 'class="player gm-media-frame"' in raw or 'class="player-ratio gm-media-frame"' in raw,f'{slug}: source player layout missing')
   else:
    try:validate_link_only_source(raw,r['source']['url'])
    except ValueError as exc:errors.append(f'{slug}: {exc}')
  for problem in chapter_label_errors(raw,r['published']):require(False,f'{slug}: {problem}')
  for marker in (['source-film','independent-evidence','related-thinking'] if annotated else ['at-a-glance','external-evidence','related-thinking']):require(marker in a.ids,f'{slug}: missing {marker}')
  require('data-theme-toggle' in raw and (('id="theme-toggle"' in raw and '<script' in raw) if annotated else '/assets/theme.js' in raw),f'{slug}: theme missing')
  if annotated:
   require(raw.find('class="gm-brief"')<raw.find('id="source-film"'),f'{slug}: brief after source')
  else:
   require(raw.find('id="at-a-glance"')<min([pos for token in ['data-gm-aspect=','id="source"','class="theater"'] if (pos:=raw.find(token))>=0] or [len(raw)]),f'{slug}: brief after source')
  receipt=json.loads((site/slug/'receipt.json').read_text());require(receipt['normalization']['id']==r['id'],f'{slug}: receipt identity')
  refs={x['id']:x for x in r['references']};require(len(refs)==len(r['references']),f'{slug}: duplicate reference IDs')
  require(len({c['id'] for c in r['claims']})==len(r['claims']),f'{slug}: duplicate claim IDs')
  for ref in refs.values():
   require(all(ref.get(k) for k in ['title','author','publisher','url','publicationDate','location','sourceType','independence','evidenceFamily','checkedAt']),f'{slug}: incomplete reference {ref["id"]}')
   require(urlsplit(ref['url']).scheme=='https',f'{slug}: unsafe reference URL')
   timestamp(ref['checkedAt'],slug+' evidence checked')
   value=ref['publicationDate'];precision=ref.get('datePrecision')
   if value=='unknown':require(bool(ref.get('dateNote')),slug+': unknown date needs explanation')
   else:
    pattern={'year':r'\d{4}','month':r'\d{4}-\d{2}','day':r'\d{4}-\d{2}-\d{2}'}.get(precision,'^$')
    require(bool(re.fullmatch(pattern,value)),slug+': date precision mismatch')
    try:date.fromisoformat(value+('-01-01' if precision=='year' else '-01' if precision=='month' else ''))
    except ValueError:errors.append(slug+': invalid source date')
    require(value<=ref['checkedAt'][:len(value)],slug+': source date after check')
  for c in r['claims']:
   require(c['status'] in STATES and all(c.get(k) for k in ['id','proposition','kind','asOf','assessment','limits','sourceLocation']),f'{slug}: incomplete claim {c.get("id")}')
   require(set(c['references']+c['counterevidence'])<=set(refs),f'{slug}: dangling reference')
   require(c['status']=='unverified' or c['references'] or c['counterevidence'],f'{slug}: confirmation from empty evidence')
   try:date.fromisoformat(c['asOf'])
   except ValueError:errors.append(f'{slug}: invalid asOf')
   if c.get('independentSourceCount'):
    families={refs[i]['evidenceFamily'] for i in c['references']};require(c['independentSourceCount']<=len(families),f'{slug}: duplicate independence')
  for edge in r['relationships']:
   require(edge['target'] in ids and edge['target']!=r['id'] and edge['type'] in RELATIONS and bool(edge['reason']) and bool(edge['provenance']),f'{slug}: unqualified relation')
   for link in edge['provenance']:
    u=urlsplit(link);q=site/u.path.strip('/')/'index.html';require(q in pages and (not u.fragment or u.fragment in pages[q].ids),f'{slug}: broken relation provenance {link}')
  require(bool(r.get('relationshipDisposition','').strip()),f'{slug}: missing relation disposition')
  assessment=r.get('relationshipReview') or {}
  try:
   reviewed_value=assessment.get('reviewedAt','')
   if not isinstance(reviewed_value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',reviewed_value):
    raise ValueError('relationship review date must use YYYY-MM-DD')
   reviewed=date.fromisoformat(reviewed_value)
   require(reviewed<=datetime.now(timezone.utc).date(),f'{slug}: future relationship review')
  except (ValueError,TypeError):errors.append(f'{slug}: missing or invalid relationship review date')
  # Historical relationship reviews are snapshots. New catalog additions do not retroactively claim a reviewer inspected later works.
  count=assessment.get('reviewedCatalogSize')
  require(isinstance(count,int) and not isinstance(count,bool) and 1<=count<=len(readers),f'{slug}: impossible relationship review catalog size')
  targets=[edge['target'] for edge in r['relationships']]
  require(len(targets)==len(set(targets)),f'{slug}: duplicate relationship target')
  require(assessment.get('reviewedTargets')==targets,f'{slug}: relationship review targets differ from catalog edges')
  require(assessment.get('decision')==('linked' if targets else 'none'),f'{slug}: relationship review decision does not match edges')
  require(len(str(assessment.get('rationale','')).strip())>=80,f'{slug}: relationship review needs a substantive rationale, including justified none')
  # The 41st published Reader has editorialOrder 40 (zero-based); older snapshots remain valid.
  external=r.get('sharePlaneRelationships',[])
  ext_review=r.get('sharePlaneReview')
  if r['editorialOrder']>=40:
   require(isinstance(ext_review,dict),f'{slug}: missing separate SharePlane Work review')
  if ext_review is not None:
   require(isinstance(ext_review,dict),f'{slug}: invalid SharePlane review')
   if isinstance(ext_review,dict):
    require(ext_review.get('decision')==('linked' if external else 'none'),f'{slug}: SharePlane review mismatch')
    require(len(str(ext_review.get('rationale','')).strip())>=80,f'{slug}: SharePlane review rationale too short')
    try: require(date.fromisoformat(ext_review.get('reviewedAt',''))<=datetime.now(timezone.utc).date(),f'{slug}: SharePlane review date future')
    except (ValueError,TypeError):errors.append(f'{slug}: invalid SharePlane review date')
  seen_external=set()
  for ext in external:
   url=ext.get('url','')
   require((url.startswith('https://shareplane.malott.ai/artifacts/') and url.endswith('/')) or url == 'https://shareplane.malott.ai/tools/token-burn/',f'{slug}: invalid external Work URL')
   require(url not in seen_external,f'{slug}: duplicate external Work URL')
   seen_external.add(url)
   require(ext.get('type') in {'extends','challenges','informs architecture','related topic','foundation','counterpoint','companion'} and len(ext.get('reason',''))>=80,f'{slug}: unqualified external Work relationship')
 # Scan all public files, including unlinked assets and JSON, rather than only HTML.
 for p in root.rglob('*'):
  if '.git' in p.parts or '__pycache__' in p.parts:continue
  if p.is_relative_to(site) and p.is_symlink():
   errors.append(f'Public symlink: {p.relative_to(site)}');continue
  if not p.is_file():continue
  require(p.suffix.lower() not in SOURCE_EXTENSIONS,f'Private source media: {p.relative_to(root)}')
  require(not p.name.lower().startswith(('transcript','captions','subtitles')),f'Private source artifact: {p.relative_to(root)}')
  if p.is_relative_to(site):
   public_path=p.relative_to(site).as_posix()
   require(p.suffix.lower() in PUBLIC_TEXT_EXTENSIONS or public_path in PUBLIC_TEXT_PATHS or public_path in PUBLIC_PINNED_TEXT_ASSETS,f'Unapproved public file type: {p.relative_to(site)}')
   payload=p.read_bytes()
   if public_path in PUBLIC_PINNED_TEXT_ASSETS:
    require(hashlib.sha256(payload).hexdigest()==PUBLIC_PINNED_TEXT_ASSETS[public_path],f'Pinned public asset digest mismatch: {public_path}')
   require(not capture_signature(payload),f'Private source capture signature: {p.relative_to(site)}')
   if p.suffix.lower()=='.jpg' and public_path in PUBLIC_PINNED_TEXT_ASSETS:
    require(payload.startswith(bytes.fromhex('ffd8ff')) and payload.endswith(bytes.fromhex('ffd9')),f'Invalid pinned JPEG: {public_path}')
    continue
   if p.suffix.lower()=='.png':
    continue
   try:payload.decode('utf-8')
   except UnicodeDecodeError:
    errors.append(f'Non-text public asset: {p.relative_to(site)}');continue
   require(b'\x00' not in payload,f'Binary public asset: {p.relative_to(site)}')
  if p.is_relative_to(site) and (p.suffix in {'.html','.json','.jsonld','.js','.css','.xml'} or p.relative_to(site).as_posix() in PUBLIC_PINNED_TEXT_ASSETS):
   raw=p.read_text();require(not re.search(r'/Users/|/srv/ghostmesh/|/private/var/|gh[pousr]_[A-Za-z0-9]{20,}|(?:X-Amz-Signature|access_token|client_secret)=',raw),f'Private marker: {p.relative_to(site)}')
   if p.suffix in {'.json','.jsonld'}:
    try:validate_text(json.loads(raw))
    except ValueError:errors.append(f'Em dash JSON: {p.relative_to(site)}')
 home=(site/'index.html').read_text();require(len(re.findall(r'class="[^"]*\bgm-card\b[^"]*"',home))==7,'Homepage must have one feature and six cards')
 library=(site/'readers/index.html').read_text();require(len(re.findall(r'class="[^\"]*\bgm-card\b[^\"]*"',library))==len(readers),'Non-JS archive incomplete')
 sitemap=ET.parse(site/'sitemap.xml');urls=[x.text for x in sitemap.getroot().iter() if x.tag.endswith('loc')]
 try:ET.parse(site/'feed.xml')
 except ET.ParseError:errors.append('Invalid RSS XML')
 expected={data['host']+u for u in ['/','/readers/','/map/','/knowledge/','/scout/','/scout/archive/','/scout/research/','/scout/method/','/scout/essays/']}|{data['host']+record['url'] for record in research['records']}|{data['host']+edition_url(edition) for edition in editions}|{data['host']+'/'+s+'/' for s in slugs}|{data['host']+f'/readers/categories/{i}/' for i in range(6)}
 require(set(urls)==expected and len(urls)==len(expected),'Sitemap drift')
 if root==ROOT:
  for rel,content in projections().items():require((site/rel).read_text()==content,'Generated drift: '+rel)
 return errors
if __name__=='__main__':
 local_only=sys.argv[1:]==['--local']
 if sys.argv[1:] and not local_only:
  print('Usage: python3 scripts/check_site.py [--local]');sys.exit(2)
 if local_only and os.environ.get('GITHUB_ACTIONS')=='true':
  print('FAIL: --local cannot qualify a GitHub Actions release gate');sys.exit(2)
 errors=check(local_only=local_only)
 for e in errors:print('FAIL:',e)
 if errors:sys.exit(1)
 if local_only:
  print('PASS: LOCAL STATIC CHECK ONLY; NOT RELEASE QUALIFIED; remote owner attestations and exact-head merge were NOT verified')
 else:
  print('PASS: all Readers, projections, evidence mapping, relationships, URLs, sitemap, editorial text and public boundary')
