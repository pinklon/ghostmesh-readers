#!/usr/bin/env python3
"""Deterministic static projections. Standard library only; no hosting build required."""
from pathlib import Path
from html import escape
from html.parser import HTMLParser
from datetime import date
import json,re,sys,hashlib
from scout_feed import validate_scout,validate_events,feed_xml
from scout_pages import validate_editions,home as scout_home,review_page,edition_page,archive_page,method_page,review_url,edition_url
from scout_research import validate_research, research_page, research_graph
from social_cards import approval as social_approval, specs as social_specs, inject as inject_social
ROOT=Path(__file__).resolve().parents[1]; SITE=ROOT/'site'
CATEGORIES=['AI & Technology','Society & Politics','Science','Business','Ethics & Culture','Other']
READER_COUNT=0
MEDIA_SOURCE_FIELDS={'url','platform','mediaAspect','videoId','shortcode','channel','creator','creatorChapters','captionTrack','captionType','durationSeconds','title','uploadDate','publicationDate','dateNote','unknownAspectPlayerApproved'}
def esc(x):return escape(str(x),quote=True)
def dump(x):return json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
def ensure_reader_description(raw,reader):
 # Preserve existing authored metadata; fill only the missing description from the accepted catalog.
 head=re.search(r'<head\b[^>]*>.*?</head>',raw,re.I|re.S)
 if not head:raise ValueError('Missing Reader head: '+reader['slug'])
 if re.search(r"""<meta\b[^>]*\bname\s*=\s*["']description["']""",head.group(),re.I):return raw
 description=reader['overview'].strip()
 if not description:raise ValueError('Missing catalog overview: '+reader['slug'])
 end=head.end()-len('</head>')
 return raw[:end]+'<meta name="description" content="'+esc(description)+'">'+raw[end:]
def validate_text(value):
 if isinstance(value,str) and '\u2014' in value:raise ValueError('Em dash in catalog editorial string')
 if isinstance(value,dict):
  for v in value.values():validate_text(v)
 if isinstance(value,list):
  for v in value:validate_text(v)
class PublicArticleText(HTMLParser):
 """Only visible text from the generated public Reader article is searchable."""
 def __init__(self):super().__init__(convert_charrefs=True);self.main=0;self.skip=0;self.parts=[]
 def handle_starttag(self,tag,attrs):
  if tag=='main':self.main+=1
  if self.main and tag in {'script','style','noscript','nav','button'}:self.skip+=1
 def handle_endtag(self,tag):
  if self.main and tag in {'script','style','noscript','nav','button'}:self.skip-=1
  if tag=='main':self.main-=1
 def handle_data(self,data):
  if self.main and not self.skip and data.strip():self.parts.append(data.strip())
 def text(self):return re.sub(r'\s+',' ',' '.join(self.parts)).strip()
def controls():return ('<header class="gm-site-header"><div class="gm-site-header-inner">'
 '<a class="gm-site-brand" href="/" aria-label="GhostMesh Readers home"><img src="/brand/ghostmesh-mark.svg" width="45" height="34" alt=""><strong>GHOST<em>MESH</em></strong><span>READERS</span></a>'
 '<p class="gm-site-tagline">Context endures. Possibility evolves.</p>'
 '<nav class="gm-site-nav" aria-label="Main navigation"><a href="/">Home</a><a href="/readers/">Readers</a><a href="/map/">Map</a><a href="/knowledge/">Knowledge</a><a href="/scout/">Scout</a><a href="/#about">About</a></nav>'
 '<div class="gm-header-actions"><a class="gm-search-control" href="/readers/#search" aria-label="Search Reader articles; without JavaScript, browse the Reader archive" data-reader-search-open title="Search Reader articles">'
 '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/></svg></a>'
 '<button class="gm-theme-control" id="theme-toggle" data-theme-toggle type="button" aria-label="Light appearance" aria-pressed="false" hidden>'
 '<svg class="gm-theme-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/></svg>'
 '<svg class="gm-theme-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 15.9A8.7 8.7 0 0 1 8.1 3.8 8.7 8.7 0 1 0 20.2 15.9Z"/></svg>'
 '<span class="gm-theme-label gm-visually-hidden">Appearance</span></button></div>'
 '</div><dialog class="gm-reader-search" data-reader-search aria-labelledby="gm-search-title"><div class="gm-reader-search-head"><div><p>GHOSTMESH / READER SEARCH</p><h2 id="gm-search-title">Search the published readings.</h2></div><button type="button" data-reader-search-close aria-label="Close Reader search">×</button></div>'
 f'<label for="gm-search-input">Search article text from all public Readers</label><input id="gm-search-input" type="search" autocomplete="off" placeholder="A claim, source or phrase">'
 '<p class="gm-reader-search-scope">Results are limited to the public Reader articles on this site. <a href="/readers/">Browse all Readers</a>.</p>'
 '<p data-reader-search-status role="status" aria-live="polite">Type to search the public Reader articles.</p><div data-reader-search-results></div></dialog></header>')
def footer(include_email=True):return ('<footer aria-label="GhostMesh destinations" class="gm-reader-footer gm-site-footer"><div class="gm-reader-footer-inner">'
 '<div><a class="gm-footer-brand" href="/"><img alt="" class="gm-logo-mark" height="34" src="/brand/ghostmesh-mark.svg" width="45"><strong>GHOST<em>MESH</em></strong></a>'
 '<p class="gm-reader-footer-note">Read the source. Examine the evidence. Challenge the interpretation.<br>GhostMesh editorial · © 2026 GhostMesh / Tony Malott.</p></div>'
 '<nav aria-label="Reader footer navigation" class="gm-footer-links"><a href="/">Readers home</a><a href="/readers/">All Readers</a><a href="/map/">Relationship map</a><a href="/knowledge/">Public knowledge</a><a href="/scout/">Scout</a><a href="/feed.xml">Subscribe via RSS</a>'
 '<a href="https://ghostmesh.ai/">GhostMesh.ai ↗</a><a href="https://shareplane.malott.ai/">SharePlane ↗</a><a href="https://malott.ai/">Tony Malott ↗</a>'
 +('<a href="mailto:ghostmesh@malott.ai?subject=GhostMesh%20Reader%20feedback">Contact GhostMesh ✉</a>' if include_email else '')+'</nav></div></footer>')
SITE_SHELL_STYLESHEET = '<link rel="stylesheet" href="/assets/knowledge.css">'
def head():return '<link rel="alternate" type="application/rss+xml" title="GhostMesh Readers and Scout" href="/feed.xml"><script src="/assets/theme.js"></script><script src="/assets/reader-search.js" defer></script><link rel="stylesheet" href="/assets/reader-chrome.css">'+SITE_SHELL_STYLESHEET+'<link rel="stylesheet" href="/assets/reader-refresh.css">'
def presentation_only_match(receipt, authored_html):
 """Check CSS-only equivalence without requiring a sibling module in isolated builds."""
 pinned=receipt.get('presentationMarkupSha256')
 if not isinstance(pinned,str) or re.fullmatch(r'[0-9a-f]{64}',pinned) is None:return False
 styles=list(re.finditer(rb'<style(?:\s[^>]*)?>[\s\S]*?</style>',authored_html,re.I))
 if len(styles)!=1:return False
 neutral=authored_html[:styles[0].start()]+b'<style></style>'+authored_html[styles[0].end():]
 return hashlib.sha256(neutral).hexdigest()==pinned

def projected_publication_status(raw, reader, depth=None):
 """Project mutable release status without changing exact-byte reviewed prose.

 New Reader manuscripts opt in by adding data-gm-release-status to their
 publication-status paragraph before independent review. Historical pages are
 unchanged. A rendered preview never claims production deployment.
 """
 marker=re.compile(r'(<p class="gm-publication-status" data-gm-release-status="">)(.*?)(</p>)',re.S)
 matches=list(marker.finditer(raw))
 if not matches:return raw
 if len(matches)!=1:raise ValueError(f'{reader["slug"]}: duplicate publication-status marker')
 bound=(isinstance(depth,dict) and depth.get('decision')=='accept'
        and (depth.get('articleSha256')==hashlib.sha256(raw.encode()).hexdigest()
             or presentation_only_match(depth,raw.encode())))
 approval=depth.get('ownerDecision') if bound else None
 authorized=(isinstance(approval,dict)
             and ((approval.get('kind')=='conversation' and approval.get('owner')=='Tony Malott'
                   and isinstance(approval.get('approval'),str) and len(approval['approval'].strip())>=35
                   and re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(approval.get('approvalDate','')))
                   and approval.get('articleSha256')==depth['articleSha256']
                   and approval.get('evidenceRevision')==depth.get('evidenceRevision'))
                  or (isinstance(approval.get('commentId'),int) and approval['commentId']>0)))
 verified_path=ROOT/'content/production-verifications.json'
 verified=json.loads(verified_path.read_text()).get(reader['slug']) if verified_path.exists() else None
 verified_ok=(isinstance(verified,dict)
              and re.fullmatch(r'[0-9a-f]{40}',str(verified.get('mergeCommit','')))
              and verified.get('url') in {origin+'/'+reader['slug']+'/' for origin in ('https://youtube.shareplane.malott.ai','https://readers.ghostmesh.ai')}
              and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',str(verified.get('verifiedAt','')))
              and {'article-http-200','receipt-http-200','catalog-http-200','sitemap-http-200','claim-register-http-200'}<=set(verified.get('checks',[])))
 if authorized:
  status='Owner-approved for release, subject to protected merge and production verification. This page does not attest deployment.'
  if verified_ok:
   published=date.fromisoformat(reader.get('published',verified['verifiedAt'][:10])).strftime('%B %d, %Y').replace(' 0',' ')
   status=f'Published {published}. Production release verified.'
 elif verified_ok:
  # A public release is a fact, not evidence of independent editorial acceptance.
  published=date.fromisoformat(reader.get('published',verified['verifiedAt'][:10])).strftime('%B %d, %Y').replace(' 0',' ')
  status=f'Published {published}. Production release verified; independent editorial review remains pending.'
 elif bound:
  status='Independent editorial review accepted for owner consideration. Publication has not been authorized.'
 else:
  status='Editorial draft. Independent acceptance and owner publication authorization are pending.'
 match=matches[0]
 projected=raw[:match.start(2)]+'<strong>Publication status:</strong> '+esc(status)+raw[match.end(2):]
 # Keep the authored draft private while making the authorized output indexable.
 # The Cloudflare preview has its own noindex response header.
 if authorized:
  projected=projected.replace('<meta name="robots" content="noindex,nofollow">\n','',1)
 return projected

def brief(r):
 first={'paper':'What the paper studied','article':'What the article argues','repository':'What the repository contains'}.get(r['source'].get('kind'),'What the video is about')
 return '<section class="gm-brief" id="at-a-glance" aria-labelledby="brief-title"><div class="gm-brief-heading"><p class="gm-kicker">The reading / in three moves</p><h2 id="brief-title">Start with the distinction.</h2></div>'+''.join('<div class="gm-brief-point"><span class="gm-brief-index">0'+str(i)+'</span><div><h3>'+h+'</h3><p>'+esc(r[k])+'</p></div></div>' for i,(k,h) in enumerate([('overview',first),('whyItMatters','Why you should care'),('ghostMeshTakeaway','What GhostMesh takes away')],1))+f'<p class="gm-verdict"><strong>GhostMesh verdict: {esc(r["verdict"])}</strong>. Editorial recommendation, not factual verification. Architecture impact: {esc(r["architectureImpact"])}. Proposed only; no adoption implied.</p></section>'
def evidence(r):
 refs={x['id']:x for x in r['references']}
 def links(ids):return ', '.join(f'<a href="#ref-{esc(i)}">{esc(refs[i]["publisher"])}: {esc(refs[i]["title"])}</a>' for i in ids) or 'None qualified'
 historical_note=(' Historical ledger wording below remains attributed to the original edition. This register does not retroactively certify it.'
                  if any(c['kind']=='historical-ledger-entry' for c in r['claims']) else '')
 out=f'<section class="gm-evidence" id="external-evidence"><div class="gm-evidence-intro"><p class="gm-kicker">Claim register / revision {esc(r["updated"][:10])}</p><h2>Corroboration &amp; counterevidence</h2><p>{esc(r["freshness"])}</p><p>Custody proves what was retained, not that a claim is true.{historical_note} Source assertions, vendor documentation, independent measurements and GhostMesh proposals have different evidentiary reach.</p><p><strong>What would change the call?</strong> {esc(r["falsification"])}</p><p><a href="/{r["slug"]}/receipt.json">Public sanitized evidence receipt</a>. Review: {esc(r["review"]["status"])}.</p></div><div class="gm-evidence-body"><h3>Claims under inspection</h3><p class="gm-evidence-hint">Open a claim to see its source location, support, counterevidence and limits.</p>'
 if r.get('evidenceReview'):
  note=r['evidenceReview']
  out+=f'<aside class="gm-evidence-reading"><h3>How to read this evidence</h3><p><strong>Source fidelity:</strong> {esc(note["sourceFidelity"])}</p><p><strong>Bounded conclusion:</strong> {esc(note["conclusion"])}</p><p><strong>Evidence type and limit:</strong> {esc(note["evidenceBoundary"])}</p><p><strong>Next check:</strong> {esc(note["nextVerification"])}</p></aside>'
 out+='<div class="gm-claim-list">'
 for c in r['claims']:
  role='Historical ledger' if c['kind']=='historical-ledger-entry' else ('Advice / interpretation' if c['kind'] in {'speaker-advice','speaker-opinion','speaker-inference','speaker-framing','editorial-inference','framework-example'} else 'Source or factual assertion')
  support_types=', '.join(dict.fromkeys(refs[i]['sourceType'] for i in c['references'])) or 'None qualified'
  counter_types=', '.join(dict.fromkeys(refs[i]['sourceType'] for i in c['counterevidence'])) or 'None qualified'
  out+=f'<details id="{esc(c["id"])}"><summary><span class="gm-claim-label">{esc(role)} <span class="gm-claim-status">{esc(c["status"].capitalize())}</span></span><span class="gm-claim-proposition">{esc(c["proposition"])}</span></summary><div class="gm-claim-detail"><p>Claim ID: <code>{esc(c["id"])}</code>. As of {esc(c["asOf"])}. Kind: {esc(c["kind"])}. Mapped source location: {esc(c["sourceLocation"])}</p><p>Supporting evidence type: {esc(support_types)}. Counterevidence type: {esc(counter_types)}. These labels describe the mapped record, not an article-wide verification score.</p><p>{esc(c["assessment"])}</p><p>Limits: {esc(c["limits"])}</p><p>Supporting evidence: {links(c["references"])}</p><p>Counterevidence / constraints: {links(c["counterevidence"])}</p></div></details>'
 out+='</div><h3>External references and independence</h3>'
 if not refs:out+='<p>No new independent reference is qualified for these claims. The original source links remain available for scrutiny. Do not treat a repeated assertion as confirmation.</p>'
 for x in refs.values():
  out+=f'<article id="ref-{esc(x["id"])}"><h4><a href="{esc(x["url"])}">{esc(x["title"])}</a></h4><p>{esc(x["author"])} · {esc(x["publisher"])} · Published {esc(x["publicationDate"])}; last update {esc(x.get("lastUpdated", "not specified"))}. {esc(x.get("dateNote", ""))} Event / measurement: {esc(x["eventDate"] or "Not specified; do not substitute publication date")}. Checked {esc(x["checkedAt"])}.</p><p>Location: {esc(x["location"])}. Type: {esc(x["sourceType"])}. {esc(x["independence"])}</p></article>'
 return out+'</div></section>'
def related(r,byid):
 out='<section class="gm-related" id="related-thinking"><p class="gm-kicker">Continue the inquiry</p><h2>Related thinking</h2><p>'+esc(r['relationshipDisposition'])+'</p><div class="gm-cards">'
 # Every admitted relationship belongs in the navigable page, as well as the receipt.
 for index,edge in enumerate(sorted(r['relationships'],key=lambda edge:edge['type']=='related topic'),1):
  t=byid[edge['target']];out+=f'<article><span class="gm-related-index">{index:02d}</span><div class="gm-related-copy"><p class="gm-kicker">{esc(edge["type"])}</p><h3><a href="/{t["slug"]}/">{esc(t["title"])}</a></h3><p>{esc(edge["reason"])}</p></div><span class="gm-related-arrow" aria-hidden="true">↗</span></article>'
 if r['source'].get('kind')=='paper':
  for ref in r['references']:
   if ref['sourceType']=='independent-different-construct-study':
    out+=f'<article><span class="gm-related-index">↗</span><div class="gm-related-copy"><p class="gm-kicker">External study / outside the Reader graph</p><h3><a href="{esc(ref["url"])}">{esc(ref["title"])}</a></h3><p>{esc(ref["independence"])}</p></div><span class="gm-related-arrow" aria-hidden="true">↗</span></article>'
 out+='</div>'
 return out+'</section>'
def illustrated_connections(r,byid):
 """Project the existing editorial relationships using locally pinned covers."""
 number=r['editorialOrder']+1
 manifest=json.loads((ROOT/'content/reader-artwork'/f'reader{number}-art-manifest.json').read_text())
 art=manifest['relatedCovers']
 seen=set()
 def card(edge,work):
  target=edge if work else byid[edge['target']]
  url=edge['url'] if work else '/'+target['slug']+'/'
  entry=art[url]
  filename=entry['file']
  if not re.fullmatch(r'[a-z0-9-]+\.jpg',filename):
   raise ValueError('Unsafe related thumbnail name')
  path=f'reader{number}/'+filename
  if hashlib.sha256((SITE/path).read_bytes()).hexdigest()!=entry['thumbnail']:
   raise ValueError('Related thumbnail changed: '+url)
  seen.add(url)
  width,height=manifest['published'][filename[:-4]]['dimensions']
  kind='gm-work-kind' if work else 'gm-related-copy'
  return (f'<a href="{esc(url)}"><img src="/{path}" alt="" width="{width}" height="{height}">'
          f'<span><small class="{kind}">{esc(entry["label"])}<b aria-hidden="true">↗</b></small>'
          f'<strong>{esc(target["title"])}</strong><span class="why86">{esc(edge["reason"])}</span></span></a>')
 readers=''.join(card(x,False) for x in r['relationships'])
 works=''.join(card(x,True) for x in r['sharePlaneRelationships'])
 if not readers or not works or set(art)!=seen:
  raise ValueError('Illustrated links must match both reviewed relationship sets')
 return ('<section id="related-thinking" class="gm-related shelf86"><h2>Related Thinking</h2>'
         '<h3>GhostMesh Readers</h3><div class="r86grid gm-cards">'+readers+'</div>'
         '<section id="shareplane-thinking" class="gm-work-routes"><h3>SharePlane Works</h3>'
         '<div class="gm-work-grid">'+works+'</div></section></section>')

def governed_reader_connections(raw, r, byid):
 """Project reviewed Reader/Work connections for #54 onward, without editing
 independently accepted authored article bytes or introducing a second graph.
 A justified zero renders visibly instead of looking like missing work.
 """
 if r.get('editorialOrder', -1) < 53:
  return raw
 slug=r['slug']
 related_section=re.search(r'<section id="related-thinking" class="gm-related">.*?</section>',raw,re.S)
 if not related_section:
  raise ValueError(f'{slug}: missing canonical related-thinking section')
 if raw.count('id="shareplane-thinking"'):
  raise ValueError(f'{slug}: authored SharePlane Work section conflicts with catalog projection')
 if r['editorialOrder']>=85 and r.get('relationships') and r.get('sharePlaneRelationships'):
  return raw[:related_section.start()]+illustrated_connections(r,byid)+raw[related_section.end():]
 reader_html=related(r,byid)
 if not r['relationships']:
  # Preserve any separate independent-study cards for paper Readers even
  # when no directed Reader edge was admitted.
  reader_html=reader_html.replace('<div class="gm-cards">',
      '<p class="gm-route-empty">No directed Reader connection admitted after source-specific review.</p>'
      '<div class="gm-cards">',1)
 raw=raw[:related_section.start()]+reader_html+raw[related_section.end():]
 works=r.get('sharePlaneRelationships',[])
 work_rows=''.join('<li><span class="gm-work-kind">'+esc(x['type'])+'</span>'
                   '<a href="'+esc(x['url'])+'">'+esc(x['title'])+'</a>'
                   '<span>'+esc(x['reason'])+'</span></li>' for x in works)
 work_html=('<section id="shareplane-thinking" class="gm-work-routes"><h2>SharePlane Work comparison</h2>'
            + ('<p class="gm-backmatter-note">Separately reviewed editorial connections, not independent validation of the original source.</p>' if r.get("editorialOrder",-1)>=80 and r["source"].get("kind") in {"article","paper","repository"} else '<p class="gm-backmatter-note">Separately reviewed editorial connections, not independent validation of the video.</p>')
            +('<ul class="gm-work-grid">'+work_rows+'</ul>' if works else
              '<p class="gm-route-empty">No SharePlane Work connection admitted after separate review. '
              +esc(r['sharePlaneReview']['rationale'])+'</p>')+'</section>')
 provenance=re.search(r'<section\b(?=[^>]*id="reasonpack-provenance")(?=[^>]*class="gm-source-scope")[^>]*>',raw)
 if not provenance:
  # A non-video Reader may have a different provenance section. Keep Work
  # comparisons in the reading column rather than inventing ReasonPack.
  provenance=re.search(r'</article>\s*<aside class="rail">',raw)
 if not provenance:
  # The approved annotated-editorial layout has a related section but no
  # separate provenance/rail boundary; place the Work plane beside it.
  provenance=re.search(r'<section class="gm-related" id="related-thinking">',raw)
 if not provenance:
  raise ValueError(f'{slug}: missing article/rail boundary for Work placement')
 if slug in {'when-code-gets-cheap-ambition-becomes-the-test', 'the-cost-of-forgetting-why-agents-keep-reading-the-same-world'}:
  # Reader #72: source/evidence then provenance, then onward-reading panels.
  # Keep this scoped; previous published Readers retain their approved order.
  # The canonical related section is now AFTER the complete provenance record.
  final_related=re.search(r'<section class="gm-related" id="related-thinking">.*?</section>',raw,re.S)
  if not final_related or not (
     raw.find('id="reasonpack-provenance"')<final_related.start()
  ):
   raise ValueError(f'{slug}: final related reading must follow provenance')
  raw=raw[:final_related.end()]+work_html+raw[final_related.end():]
 else:
  raw=raw[:provenance.start()]+work_html+raw[provenance.start():]
 # Reader rail offers both admitted graph planes at the same visual level.
 rail='<a href="#related-thinking">Related thinking</a>'
 if raw.count(rail)!=1:
  if 'data-layout-family="annotated-editorial"' not in raw:
   raise ValueError(f'{slug}: expected one Reader rail relationship link')
 else:
  raw=raw.replace(rail,rail+'<a href="#shareplane-thinking">SharePlane Work</a>',1)
 return raw


def relationship_map(readers,byid):
 if __package__:
  from .map_design import relationship_map as render
 else:
  from map_design import relationship_map as render
 return render(readers,byid)
def card(r,featured=False):
 if __package__:
  from .catalog_design import card as render
 else:
  from catalog_design import card as render
 return render(r)
def home_card(r,number,featured=False):
 tag='h2' if featured else 'h3'
 unverified=sum(c['status']=='unverified' for c in r['claims'])
 source=r['source']
 if __package__:
  from .catalog_design import written_editorial_cover
 else:
  from catalog_design import written_editorial_cover
 cover=written_editorial_cover(r)
 if source.get('kind') in {'article','repository'}:
  repository=source.get('kind')=='repository'
  visual=(f'<div class="gm-home-visual gm-home-paper"><span class="gm-home-visual-label">GM / READER {number:02d} · ORIGINAL ARTICLE</span>'
          f'<div class="gm-home-source-fallback">{esc(source["publisher"])}<br>{esc(source["title"])}</div>'
          '<span class="gm-home-visual-label">ORIGINAL SOURCE / DIRECT LINK</span></div>')
  copy=(f'<div class="gm-home-copy"><p class="gm-kicker">{esc(r["category"])} / {r["published"]}</p>'
        f'<{tag}><a href="/{r["slug"]}/">{esc(r["title"])}</a></{tag}>'
        f'<p>{esc(r["overview"])}</p>'
        f'<p class="gm-home-verdict">{esc(r["verdict"])} · Mapped evidence: {esc(r["evidenceState"])}. {unverified}/{len(r["claims"])} claims unverified</p>'
        f'<p class="gm-tags">{esc(" / ".join(r["tags"]))}</p>'
        f'<div class="gm-home-actions"><a class="gm-home-open" href="/{esc(r["slug"])}/">Open Reader →</a>'
        f'<a class="gm-home-source" href="{esc(source["url"])}">{("Pinned repository" if repository else "Original article")} ↗</a></div></div>')
  if cover:
   visual=(f'<div class="gm-home-visual gm-home-paper" data-reader-art="{r["editorialOrder"]+1}">'
           '<span class="gm-home-visual-label">GHOSTMESH / ORIGINAL EDITORIAL ART</span>'+cover+
           '<span class="gm-home-visual-label">ORIGINAL SOURCE / DIRECT LINK</span></div>')
  if repository:visual=visual.replace('ORIGINAL ARTICLE','SOURCE CODE REPOSITORY').replace('ORIGINAL SOURCE / DIRECT LINK','PINNED COMMIT / DIRECT LINK')
  if r['slug']=='claude-lean-and-the-riemann-hypothesis':
   visual=('<div class="gm-home-visual gm-home-paper" data-reader-art="71">'
           '<span class="gm-home-visual-label">GHOSTMESH READER 71 / ORIGINAL EDITORIAL ART</span>'
           '<img class="r71-card-cover" src="/reader71/square.png" width="800" height="800" '
           'loading="lazy" decoding="async" alt="Original GhostMesh Reader 71 artwork for Claude, Lean, and the Riemann Hypothesis.">'
           '<span class="gm-home-visual-label">ORIGINAL SOURCE / DIRECT LINK</span></div>')
  return f'<article class="gm-card gm-home-card" data-category="{esc(r["category"])}" data-tags="{esc(" ".join(r["tags"]))}" data-date="{r["published"]}" data-rank="{r["rank"]}">'+visual+copy+'</article>'
 if source.get('kind')=='paper':
  if __package__:
   from .catalog_design import paper_cover
  else:
   from catalog_design import paper_cover
  visual=(f'<div class="gm-home-visual gm-home-paper"><span class="gm-home-visual-label">GM / READER {number:02d} · RESEARCH PAPER</span>'
          +(cover or paper_cover(source))+
          '<span class="gm-home-visual-label">ORIGINAL READER ART / PINNED PAPER ↗</span></div>')
  copy=(f'<div class="gm-home-copy"><p class="gm-kicker">{esc(r["category"])} / {r["published"]}</p>'
        f'<{tag}><a href="/{r["slug"]}/">{esc(r["title"])}</a></{tag}>'
        f'<p>{esc(r["overview"])}</p>'
        f'<p class="gm-home-verdict">{esc(r["verdict"])} · Mapped evidence: {esc(r["evidenceState"])}. {unverified}/{len(r["claims"])} claims unverified</p>'
        f'<p class="gm-tags">{esc(" / ".join(r["tags"]))}</p>'
        f'<div class="gm-home-actions"><a class="gm-home-open" href="/{esc(r["slug"])}/">Open Reader →</a>'
        f'<a class="gm-home-source" href="{esc(source["url"])}">Original paper ↗</a></div></div>')
  return f'<article class="gm-card gm-home-card" data-category="{esc(r["category"])}" data-tags="{esc(" ".join(r["tags"]))}" data-date="{r["published"]}" data-rank="{r["rank"]}">'+visual+copy+'</article>'
 platform=source.get('platform','YouTube');aspect=source['mediaAspect']
 if aspect not in {'16:9','9:16','1:1','unknown'}:raise ValueError('Unsupported home source aspect')
 if aspect=='unknown' and not source.get('unknownAspectPlayerApproved'):
  source_id='';preview='<p class="gm-home-source-fallback">Source shape unverified.<br>Open the original source or Reader.</p>'
 elif platform=='YouTube':
  source_id=source['videoId']
  if not re.fullmatch(r'[A-Za-z0-9_-]{11}',source_id):raise ValueError('Unsafe YouTube ID for home preview')
  preview=cover or f'<img src="https://i.ytimg.com/vi/{source_id}/hqdefault.jpg" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="">'
 elif platform=='Instagram':
  source_id=source['shortcode']
  if not re.fullmatch(r'[A-Za-z0-9_-]+',source_id):raise ValueError('Unsafe Instagram shortcode for home preview')
  # No durable, approved public Reel thumbnail exists in the source record.
  preview='<p class="gm-home-source-fallback">Original Instagram Reel<br>Source image unavailable</p>'
 else:raise ValueError('Unsupported home source platform')
 playable=aspect!='unknown' or source.get('unknownAspectPlayerApproved')
 player=(f'<div class="gm-home-player" data-home-player data-source-platform="{esc(platform)}" data-source-id="{esc(source_id)}" data-gm-aspect="{esc(aspect)}">'
         +preview+'<button type="button" data-home-play hidden>Play original here</button></div>' if playable else '<div class="gm-home-unknown">'+preview+'</div>')
 visual=(f'<div class="gm-home-visual"><span class="gm-home-visual-label">GM / READER {number:02d} · {esc(platform)}</span>'
         +player+
         '<span class="gm-home-visual-label">'+('SOURCE / DIRECT LINK ONLY' if not playable else 'SOURCE SHAPE UNVERIFIED / OPT-IN PLAYER' if aspect=='unknown' else 'ORIGINAL SOURCE / OPT-IN PLAYER')+'</span></div>')
 copy=(f'<div class="gm-home-copy"><p class="gm-kicker">{esc(r["category"])} / {r["published"]}</p>'
       f'<{tag}><a href="/{r["slug"]}/">{esc(r["title"])}</a></{tag}>'
       f'<p>{esc(r["overview"])}</p>'
       f'<p class="gm-home-verdict">{esc(r["verdict"])} · Mapped evidence: {esc(r["evidenceState"])}. {unverified}/{len(r["claims"])} claims unverified</p>'
       f'<p class="gm-tags">{esc(" / ".join(r["tags"]))}</p>'
       f'<div class="gm-home-actions"><a class="gm-home-open" href="/{esc(r["slug"])}/">Open Reader →</a>'
       f'<a class="gm-home-source" href="{esc(source["url"])}">Original {esc(platform)} source ↗</a></div></div>')
 return f'<article class="gm-card gm-home-card" data-category="{esc(r["category"])}" data-tags="{esc(" ".join(r["tags"]))}" data-date="{r["published"]}" data-rank="{r["rank"]}">'+visual+copy+'</article>'
def page(title,path,body):return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+' | GhostMesh Readers</title><meta name="description" content="Original analysis, explicit evidence and accountable judgment."><link rel="canonical" href="https://youtube.shareplane.malott.ai'+path+'"><link rel="icon" href="/favicon.svg">'+head()+'</head><body class="gm-catalog"><a class="gm-skip" href="#main">Skip to content</a>'+controls()+'<main id="main">'+body+'</main>'+footer(include_email=path!='/knowledge/')+'</body></html>'
class LinkOnlySource(HTMLParser):
 def __init__(self,source_url):
  super().__init__(convert_charrefs=True);self.source_url=source_url;self.direct_link=False;self.violations=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  if tag=='a' and attrs.get('href')==self.source_url:self.direct_link=True
  if tag in {'iframe','video','audio','embed','object','source','track','canvas'}:self.violations.append(tag)
  if tag=='script' and attrs.get('src') not in {'/assets/theme.js','/assets/reader-share.js','/assets/reader-search.js'}:self.violations.append('play script')
  if any(name.startswith('on') or (name in {'href','src'} and str(value or '').lower().startswith('javascript:')) for name,value in attrs.items()):self.violations.append('active handler')
  for name in ('class','id'):
   if re.search(r'(?:^|[-_\s])(player|play|embed|iframe|video|media)(?:$|[-_\s])',attrs.get(name,'') or '',re.I):self.violations.append('player marker')
 def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs)

def validate_link_only_source(raw,source_url):
 if not isinstance(source_url,str) or not source_url.startswith('https://'):raise ValueError('Link-only fallback needs an HTTPS source URL')
 scan=LinkOnlySource(source_url);scan.feed(raw)
 if scan.violations or not scan.direct_link:raise ValueError('Unknown source aspect requires a link-only fallback with the exact direct source link; forbidden '+', '.join(sorted(set(scan.violations))) if scan.violations else 'Unknown source aspect requires a link-only fallback with the exact direct source link')

def validate_paper_source(raw,source):
 """Pin paper identity and permit only an inert opt-in original-host viewer."""
 expected_keys={'kind','identity','url','htmlUrl','pdfUrl','title','authors','publisher','version','versionDate','dateNote'}
 if set(source)!=expected_keys or source.get('kind')!='paper':raise ValueError('Paper source shape has missing or video-only fields')
 identity=source.get('identity','')
 if not re.fullmatch(r'arxiv:[0-9]{4}\.[0-9]{4,5}v[1-9][0-9]*',identity):raise ValueError('Invalid versioned arXiv identity')
 arxiv=identity.removeprefix('arxiv:')
 if source.get('version')!=f'v{arxiv.rsplit("v",1)[-1]}':raise ValueError('Paper version mismatch')
 try:date.fromisoformat(source['versionDate'])
 except (ValueError,TypeError):raise ValueError('Paper version date missing or invalid')
 if any(not isinstance(source[k],str) or not source[k].strip() for k in ('title','authors','publisher','dateNote')):raise ValueError('Paper bibliography incomplete')
 for key,route in [('url','abs'),('htmlUrl','html'),('pdfUrl','pdf')]:
  expected=f'https://arxiv.org/{route}/{arxiv}'
  if source.get(key)!=expected or f'href="{esc(expected)}"' not in raw:raise ValueError(f'Paper {key} must link to pinned original')
 scan=PaperViewerSource(source['pdfUrl']);scan.feed(raw)
 if scan.violations or len(scan.frames)!=1 or len(scan.openers)!=1 or not scan.pdf_fallback:
  raise ValueError('Paper viewer must be one inert opt-in frame with a pinned original PDF fallback; '+', '.join(sorted(set(scan.violations))))

def validate_article_source(raw,source):
 """A written source has a direct original link, never a fabricated player."""
 expected={'kind','identity','url','title','authors','publisher','publicationDate','updatedDate','dateNote'}
 if set(source)!=expected or source.get('kind')!='article':raise ValueError('Article source shape has missing or media-only fields')
 if not re.fullmatch(r'[a-z0-9][a-z0-9-]{5,}',source.get('identity','')):raise ValueError('Article identity invalid')
 for key in ('title','authors','publisher','dateNote'):
  if not isinstance(source[key],str) or not source[key].strip():raise ValueError('Article bibliography incomplete')
 try:date.fromisoformat(source['updatedDate'])
 except (ValueError,TypeError):raise ValueError('Article source date missing or invalid')
 if source['publicationDate']=='unknown':
  if 'unknown' not in source['dateNote'].lower():raise ValueError('Unknown article publication date needs a clear date note')
 else:
  try:date.fromisoformat(source['publicationDate'])
  except (ValueError,TypeError):raise ValueError('Article source date missing or invalid')
  if source['updatedDate']<source['publicationDate']:raise ValueError('Article source update precedes publication')
 validate_link_only_source(raw,source['url'])

def validate_repository_source(raw,source):
 """A repository Reader links to an exact commit without executing or embedding code."""
 expected={'kind','identity','url','repositoryUrl','repository','commit','title','authors','publisher','license','createdDate','commitDate','dateNote'}
 if set(source)!=expected or source.get('kind')!='repository':raise ValueError('Repository source shape has missing or media-only fields')
 if not re.fullmatch(r'[a-z0-9][a-z0-9-]{5,}',source.get('identity','')):raise ValueError('Repository identity invalid')
 repo=source.get('repository','');commit=source.get('commit','')
 if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo) or not re.fullmatch(r'[0-9a-f]{40}',commit):raise ValueError('Repository identity or commit invalid')
 base=f'https://github.com/{repo}'
 if source.get('repositoryUrl')!=base or source.get('url')!=f'{base}/tree/{commit}':raise ValueError('Repository source must link to exact GitHub commit')
 for key in ('title','authors','publisher','license','dateNote'):
  if not isinstance(source[key],str) or not source[key].strip():raise ValueError('Repository bibliography incomplete')
 parsed={}
 for key in ('createdDate','commitDate'):
  value=source.get(key)
  if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Repository source date missing or invalid')
  try:parsed[key]=date.fromisoformat(value)
  except ValueError:raise ValueError('Repository source date missing or invalid')
 if parsed['commitDate']<parsed['createdDate']:raise ValueError('Repository commit predates creation')
 validate_link_only_source(raw,source['url'])

class PaperViewerSource(HTMLParser):
 def __init__(self,pdf_url):
  super().__init__(convert_charrefs=True);self.pdf_url=pdf_url;self.frames=[];self.openers=[];self.pdf_fallback=False;self.violations=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if any(name.startswith('on') or (name in {'href','src'} and str(value or '').lower().startswith('javascript:')) for name,value in attrs):self.violations.append('active handler')
  if tag in {'video','audio','embed','object','source','track','canvas'}:self.violations.append(tag)
  if 'data-home-player' in a or 'data-home-play' in a or re.search(r'(?:^|\s)player(?:$|\s)',a.get('class',''),re.I):self.violations.append('video player')
  if tag=='iframe':
   self.frames.append(a)
   if set(a)-{'data-paper-frame','title','loading','referrerpolicy','hidden'} or 'data-paper-frame' not in a or 'hidden' not in a or not a.get('title') or a.get('loading')!='lazy' or a.get('referrerpolicy')!='no-referrer':self.violations.append('active or unlabelled paper frame')
  if tag=='button' and 'data-paper-open' in a:
   self.openers.append(a)
   if a.get('type')!='button' or 'hidden' not in a:self.violations.append('paper opener must be inert without JavaScript')
  if tag=='a' and 'data-paper-original' in a:
   if a.get('href')==self.pdf_url:self.pdf_fallback=True
   else:self.violations.append('unpinned PDF fallback')
  if tag=='script' and a.get('src') not in {'/assets/theme.js','/assets/reader-search.js','/assets/reader-share.js','/assets/paper-viewer.js'}:self.violations.append('unapproved paper script')
 def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs)

def validate_media_source(source):
 if not {'url','platform','mediaAspect'}<=set(source) or set(source)-MEDIA_SOURCE_FIELDS:
  raise ValueError('Media source has missing required or paper-only fields')
 if source['platform'] not in {'YouTube','Instagram'} or source['mediaAspect'] not in {'16:9','9:16','1:1','unknown'}:
  raise ValueError('Invalid media platform or aspect')
 if 'unknownAspectPlayerApproved' in source and (source['unknownAspectPlayerApproved'] is not True or source['platform']!='YouTube' or source['mediaAspect']!='unknown' or not re.fullmatch(r'[A-Za-z0-9_-]{11}',source.get('videoId','')) or source['url']!=f'https://www.youtube.com/watch?v={source.get("videoId")}'):
  raise ValueError('Unknown-aspect player requires explicit YouTube approval and safe video ID')

def player_contract(raw,aspect,source_url,source_title=None,unknown_aspect_player_approved=False):
 if aspect not in {'16:9','9:16','1:1','unknown'}:raise ValueError('Unknown media aspect declaration')
 markers=[name for name in ('video-shell','player','player-ratio') if f'class="{name}"' in raw]
 if aspect=='unknown' and not unknown_aspect_player_approved:
  validate_link_only_source(raw,source_url)
  return raw
 if unknown_aspect_player_approved and (aspect!='unknown' or not re.fullmatch(r'https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}',source_url)):
  raise ValueError('Unknown-aspect player approval requires an exact YouTube watch URL')
 if unknown_aspect_player_approved and f'href="{esc(source_url)}"' not in raw:
  raise ValueError('Unknown-aspect player requires its direct source link')
 if len(markers)!=1:raise ValueError(f'Expected exactly one source player, found {markers}')
 marker=markers[0]
 raw=raw.replace(f'class="{marker}"',f'class="{marker} gm-media-frame" data-gm-aspect="{aspect}"',1)
 if marker=='player' and source_title and '<div class="launch" id="launch">' in raw:
  raw=raw.replace('<div class="launch" id="launch">',
                  '<div class="launch" id="launch"><p class="gm-player-source-title">'+esc(source_title)+'</p>',1)
 if marker=='video-shell':
  if raw.count('class="wrap source-grid"')!=1:raise ValueError('Source panel layout changed')
  raw=raw.replace('class="wrap source-grid"','class="wrap source-grid gm-source-layout"',1)
 return raw
def projections():
 global READER_COUNT
 data=json.loads((ROOT/'content/catalog.json').read_text());validate_text(data)
 scout=validate_scout(json.loads((ROOT/'content/scout-public.json').read_text()))
 editions=validate_editions(json.loads((ROOT/'content/scout-editions.json').read_text()),scout)['editions']
 research_source=json.loads((ROOT/'content/scout-research.json').read_text())
 release_events=validate_events(json.loads((ROOT/'content/public-release-events.json').read_text()),data,scout,research_source)
 research=validate_research(research_source,scout,release_events,ROOT)
 readers=sorted(data['readers'],key=lambda r:(r['published'],r['slug']),reverse=True)
 READER_COUNT=len(readers)
 for r in readers:r['rank']=r['editorialOrder']
 byid={r['id']:r for r in readers};out={}
 for r in readers:
  raw=(ROOT/'content/readers'/f'{r["slug"]}.html').read_text()
  depth_path=ROOT/'content/editorial-depth'/f'{r["slug"]}.json'
  depth=json.loads(depth_path.read_text()) if depth_path.exists() else None
  raw=projected_publication_status(raw,r,depth)
  raw=governed_reader_connections(raw,r,byid)
  if r['slug']=='more-skills-worse-agents' and len(r.get('relationships',[]))==3 and len(r.get('sharePlaneRelationships',[]))==1:
   # Administrative public-stage labels. Preserve the exact accepted authored article.
   replacements={
    'The four editorial comparisons passed independent review; owner admission is pending.':
     'The four editorial comparisons passed independent review and were admitted by the owner as navigation, not as proof of performance.',
    'This reviewed editorial comparison remains proposed until owner admission; it does not corroborate the video.':
     'This owner-admitted editorial comparison does not corroborate the video or establish its performance claims.',
    'These editorial comparisons passed independent review, but are not yet admitted into the catalog graph or authorized for publication.':
     'These editorial comparisons passed independent review and owner admission. They are reading routes, not independent corroboration.',
    'Editorial preview only. ReasonPack verified, ASR not independently listened to. Independent review accepted for owner consideration. Four comparisons reviewed but not admitted; owner release authorization remains outstanding.':
     'Owner-approved editorial edition. ReasonPack verified; machine ASR not independently listening-certified. Four reviewed editorial comparisons are admitted; performance claims remain unverified.'
   }
   for old,new in replacements.items():
    if raw.count(old)!=1:raise ValueError('Reader 51 release label projection changed: '+old)
    raw=raw.replace(old,new,1)
  if r['slug']=='better-models-still-need-boundaries' and r.get('relationships') and r.get('sharePlaneRelationships'):
   # Project the admitted cards without changing the reviewed source or deleting
   # any of its substantive prose. The authored source remains hash-bound.
   match=re.search(r'<section id="related-thinking" class="gm-related">(.*?)</section>',raw,re.S)
   if not match:raise ValueError('Reader 52 related-thinking source wrapper changed')
   body=match.group(1)
   heading=re.search(r'<h2>.*?</h2>',body,re.S)
   paragraphs=re.findall(r'<p>.*?</p>',body,re.S)
   if not heading or len(paragraphs)!=4:raise ValueError('Reader 52 editorial comparison prose changed')
   cards=''.join('<article><span class="gm-related-index">'+str(i).zfill(2)+'</span>'
                 '<div class="gm-related-copy">'+para+'</div><span class="gm-related-arrow" aria-hidden="true">↗</span></article>'
                 for i,para in enumerate(paragraphs[1:],1))
   replacement='<section id="related-thinking" class="gm-related">'+heading.group(0)+paragraphs[0]+'<div class="gm-cards">'+cards+'</div></section>'
   raw=raw[:match.start()]+replacement+raw[match.end():]
   work=re.search(r'<section id="shareplane-thinking">(.*?)</section>',raw,re.S)
   if not work:raise ValueError('Reader 52 SharePlane source wrapper changed')
   work_body=work.group(1)
   title=re.search(r'<h2>.*?</h2>',work_body,re.S)
   prose=re.findall(r'<p>.*?</p>',work_body,re.S)
   if not title or len(prose)!=1:raise ValueError('Reader 52 SharePlane editorial prose changed')
   replacement=('<section id="shareplane-thinking" class="gm-work-routes">'+title.group(0)
                +'<ul class="gm-work-grid"><li><span class="gm-work-kind">Conceptual extension</span>'
                +prose[0]+'</li></ul></section>')
   raw=raw[:work.start()]+replacement+raw[work.end():]
  if r['slug']=='the-threshold-is-a-claim-not-a-test':
   # Preserve the incumbent writer file byte-for-byte; normalize its colliding
   # local brief anchor and missing canonical only in this public projection.
   raw=raw.replace('aria-labelledby="brief-title"','aria-labelledby="writer-brief-title"',1).replace('<h2 id="brief-title">','<h2 id="writer-brief-title">',1)
   raw=raw.replace('</head>','<link rel="canonical" href="https://youtube.shareplane.malott.ai/the-threshold-is-a-claim-not-a-test/"></head>',1)
  if r['slug']=='the-brakes-need-a-test':
   # Public-stage label only; the accepted writer article stays byte-for-byte intact.
   raw=raw.replace('Video deconstruction · source-qualified draft','Video deconstruction · source-qualified reading',1)
  if r['slug']=='the-list-is-the-business-claim':
   # Shared Reader controls wrap the writer's unchanged article source.
   raw=raw.replace('referrerpolicy="no-referrer" referrerpolicy="no-referrer"','referrerpolicy="no-referrer"')
   if 'data-gm-share' not in raw:
    share='<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span><div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button><button class="gm-share-button" data-copy-link="" type="button">Copy link</button><a class="gm-share-email" data-email-link="" href="mailto:">Email</a><span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>'
    raw=raw.replace('<!--GM_BRIEF-->',share+'<!--GM_BRIEF-->',1).replace('</body>','<script src="/assets/reader-share.js" defer></script></body>',1)
  if r['slug']=='a-model-that-says-yes-is-not-necessarily-a-model-that-knows':
   # Preserve the accepted article source; adapt its opt-in player ID only in projection.
   raw=raw.replace('class="source-launch" type="button" id="source-launch"','class="source-launch" type="button" id="launch"',1)
   raw=raw.replace("getElementById('source-launch')","getElementById('launch')")
   raw=raw.replace('▶ Play the original video</button>',
                   '<span class="gm-player-source-title">'+esc(r['source']['title'])+'</span> ▶ Play the original video</button>',1)
   # The source's about:blank frame is still an iframe before consent. Mount only on play.
   raw,n=re.subn(r'<iframe id="source-video"[^>]*></iframe>',
                 '<div id="source-video" style="position:absolute;inset:0"></div>',raw,count=1)
   if n!=1:raise ValueError('Accepted source player mount changed')
   frame_adapter=('<script>(function(){const mount=document.getElementById("source-video");'
                  'Object.defineProperty(mount,"src",{set:function(url){'
                  'let frame=mount.querySelector("iframe");if(!frame){frame=document.createElement("iframe");'
                  'frame.title="David Ondrej video under deconstruction";frame.allowFullscreen=true;'
                  'frame.referrerPolicy="strict-origin-when-cross-origin";'
                  'frame.allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";'
                  'mount.appendChild(frame)}frame.src=url}})})();</script>')
   raw=raw.replace('</body>',frame_adapter+'</body>',1)
  if r['source'].get('kind')=='paper':validate_paper_source(raw,r['source'])
  elif r['source'].get('kind')=='article':validate_article_source(raw,r['source'])
  elif r['source'].get('kind')=='repository':validate_repository_source(raw,r['source'])
  else:
   validate_media_source(r['source'])
   raw=player_contract(raw,r['source'].get('mediaAspect'),r['source']['url'],r['source'].get('title'),r['source'].get('unknownAspectPlayerApproved',False))
   if 'class="chapters" aria-label="Publisher chapters"' in raw and 'class="chapter-heading"' not in raw:
    count=raw.count('class="chapter"')
    if count:
     introduction=(f'<div class="gm-chapter-heading"><div><p class="gm-kicker">Watch with a question</p>'
                   f'<h2>{count} publisher chapters. Choose where to begin.</h2></div>'
                   '<p>Times and titles come from the source. The analysis below separately tests the claims.</p></div>')
     raw=raw.replace('<div class="chapters"',introduction+'<div class="chapters"',1)
  raw=raw.replace('</head>',f'<meta name="gm-share-description" content="{esc(r["overview"])}"></head>',1)
  for slot,value in [('HEAD',head()),('CONTROLS',''),('BRIEF',brief(r)),('EVIDENCE',evidence(r)),('RELATED',related(r,byid))]:raw=raw.replace('<!--GM_'+slot+'-->',value)
  # The shared search control is projected for every Reader, even when the
  # authored page omits the optional GM_HEAD slot.
  if '/assets/reader-search.js' not in raw:
   raw=raw.replace('</head>','<script src="/assets/reader-search.js" defer></script></head>',1)
  # Complete-edition Readers always get the styles for the projected header
  # and footer, even when the manuscript does not use the optional HEAD slot.
  if r['editorialOrder'] >= 75 and not re.search(
    r'<link\b[^>]*\bhref=["\x27]/assets/knowledge\.css["\x27]', raw, re.I):
   raw=re.sub(r'<head\b[^>]*>', lambda match: match[0]+SITE_SHELL_STYLESHEET, raw, count=1, flags=re.I)
  old_header=re.search(r'<header(?:\s[^>]*)?>.*?</header>',raw,re.S)
  if not old_header:raise ValueError(f'{r["slug"]}: expected one site header')
  new_header=controls()
  if 'id="print-page"' in old_header.group():
   new_header=new_header.replace('</nav>','<button class="gm-header-print" id="print-page" type="button">Print</button></nav>',1)
  raw,header_count=re.subn(r'<header(?:\s[^>]*)?>.*?</header>',lambda _:new_header,raw,count=1,flags=re.S)
  if header_count!=1:raise ValueError(f'{r["slug"]}: expected one site header')
  old_footer=re.search(r'<footer\b[^>]*>.*?</footer>',raw,re.S)
  if not old_footer:raise ValueError(f'{r["slug"]}: missing site footer')
  # Keep pre-existing hand-picked Reader routes as navigation, not graph claims.
  old_routes=re.findall(r'<a\b[^>]*href="(/[^"#?]+/)"[^>]*>.*?</a>',old_footer.group(),re.S)
  preserved=[u for u in dict.fromkeys(old_routes) if u.strip('/') in {x['slug'] for x in readers}]
  extra='<nav class="gm-footer-more" aria-label="More Reader routes">'+''.join(f'<a href="{esc(u)}">{esc(byid[next(x["id"] for x in readers if x["slug"]==u.strip("/"))]["title"])}</a>' for u in preserved)+'</nav>' if preserved else ''
  raw=raw[:old_footer.start()]+footer().replace('</footer>',extra+'</footer>')+raw[old_footer.end():]
  if r['slug']=='the-label-the-box-and-the-bargain':
   raw=raw.replace('class="gm-sharebar" data-gm-share=""','class="gm-sharebar"',1)
   # Shared Reader controls are projected without changing the writer-owned HTML.
   share=('<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span>'
          '<div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button>'
          '<button class="gm-share-button" data-copy-link="" type="button">Copy link</button>'
          '<a class="gm-share-email" data-email-link="" href="mailto:?subject='+esc(r['title'])+'">Email</a>'
          '<span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>')
   raw=raw.replace('</main>',share+'</main>',1).replace('</body>','<script defer src="/assets/reader-share.js"></script></body>',1)
  if r['slug']=='the-warning-is-not-a-ballot-ruling':
   # Shared Reader controls are projected without changing the writer-owned HTML.
   share=('<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span>'
          '<div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button>'
          '<button class="gm-share-button" data-copy-link="" type="button">Copy link</button>'
          '<a class="gm-share-email" data-email-link="" href="mailto:?subject='+esc(r['title'])+'">Email</a>'
          '<span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>')
   raw=raw.replace('</main>',share+'</main>',1).replace('</body>','<script defer src="/assets/reader-share.js"></script></body>',1)
  if r['slug']=='the-threshold-is-a-claim-not-a-test':
   # Shared Reader controls are projected without changing the writer-owned HTML.
   share=('<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span>'
          '<div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button>'
          '<button class="gm-share-button" data-copy-link="" type="button">Copy link</button>'
          '<a class="gm-share-email" data-email-link="" href="mailto:?subject='+esc(r['title'])+'">Email</a>'
          '<span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>')
   raw=raw.replace('</main>',share+'</main>',1).replace('</body>','<script defer src="/assets/reader-share.js"></script></body>',1)
  if r['slug']=='the-brakes-need-a-test':
   # Shared Reader controls are projected without changing the writer-owned HTML.
   share=('<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span>'
          '<div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button>'
          '<button class="gm-share-button" data-copy-link="" type="button">Copy link</button>'
          '<a class="gm-share-email" data-email-link="" href="mailto:?subject='+esc(r['title'])+'">Email</a>'
          '<span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>')
   raw=raw.replace('</main>',share+'</main>',1)
   if '/assets/reader-share.js' not in raw:
    raw=raw.replace('</body>','<script defer src="/assets/reader-share.js"></script></body>',1)
  if not re.search(r'<[^>]+\sdata-gm-share(?=[\s=>])',raw):
   # Project the shared control for authored pages that omit it.
   share=('<div class="gm-sharebar" data-gm-share=""><span class="gm-share-label">Share this Video Deconstruction</span>'
          '<div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share</button>'
          '<button class="gm-share-button" data-copy-link="" type="button">Copy link</button>'
          '<a class="gm-share-email" data-email-link="" href="mailto:?subject='+esc(r['title'])+'">Email</a>'
          '<span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div>')
   raw=raw.replace('</main>',share+'</main>',1)
   if '/assets/reader-share.js' not in raw:
    raw=raw.replace('</body>','<script defer src="/assets/reader-share.js"></script></body>',1)
  if r['slug']=='uncensored-private-or-sovereign':
   # Source-claim records remain inspectable without replacing the approved argument layout.
   register='<details class="gm-claim-appendix"><summary>Inspect the eight mapped source claims and limits</summary>'+evidence(r)+'</details>'
   raw=raw.replace('<section class="gm-related" id="related-thinking">',register+'<section class="gm-related" id="related-thinking">',1)
   # The self-contained annotated route did not import the shared chrome CSS,
   # while the generator projects shared footer/share controls into its markup.
   # Scope the minimal shared presentation to this route; no article rewrite.
   chrome='''<style data-style-scope="reader66-generated-chrome">
@media(min-width:1240px){html[data-layout-family="annotated-editorial"] .layout{grid-template-columns:minmax(0,1fr) minmax(0,740px) minmax(0,1fr);gap:clamp(18px,2vw,30px)}html[data-layout-family="annotated-editorial"] .layout::after{content:"";grid-column:3;grid-row:1}html[data-layout-family="annotated-editorial"] .layout .toc{grid-column:1;grid-row:1}html[data-layout-family="annotated-editorial"] .layout .article-body{grid-column:2;grid-row:1}}
html[data-layout-family="annotated-editorial"] .gm-work-routes{box-sizing:border-box;width:min(1100px,calc(100% - 48px));margin:64px auto 28px;padding:34px 0 0;border-top:1px solid var(--line);font-family:var(--sans);color:var(--ink)}
html[data-layout-family="annotated-editorial"] .gm-work-routes h2{font:750 clamp(25px,2.5vw,32px)/1.15 var(--sans);letter-spacing:-.045em;margin:0 0 14px;text-align:left}
html[data-layout-family="annotated-editorial"] .gm-backmatter-note{font:13px/1.65 var(--sans);color:var(--muted);margin:0 0 28px;padding:0 0 0 16px;border-left:2px solid var(--accent);max-width:75ch}
html[data-layout-family="annotated-editorial"] .gm-work-grid{list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:26px;margin:0;padding:0}
html[data-layout-family="annotated-editorial"] .gm-work-grid>li{display:flex;flex-direction:column;align-items:flex-start;gap:9px;min-width:0;padding:20px 0 8px;border-top:1px solid var(--line)}
html[data-layout-family="annotated-editorial"] .gm-work-kind{font:750 10px/1.4 var(--mono);letter-spacing:.12em;color:var(--accent);text-transform:uppercase}
html[data-layout-family="annotated-editorial"] .gm-work-grid a{font:750 clamp(17px,1.8vw,21px)/1.3 var(--sans);letter-spacing:-.025em;color:var(--ink);text-decoration:none}
html[data-layout-family="annotated-editorial"] .gm-work-grid a:hover{text-decoration:underline;text-underline-offset:4px;color:var(--accent)}
html[data-layout-family="annotated-editorial"] .gm-work-grid li>span:last-child{font:13px/1.65 var(--sans);color:var(--muted);max-width:60ch}
html[data-layout-family="annotated-editorial"] .gm-claim-appendix{box-sizing:border-box;width:min(1100px,calc(100% - 48px));margin:34px auto;padding:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);color:var(--ink);font-family:var(--sans)}
html[data-layout-family="annotated-editorial"] .gm-claim-appendix>summary{cursor:pointer;padding:17px 0;font:700 12px/1.5 var(--sans);list-style-position:inside}
html[data-layout-family="annotated-editorial"] .gm-claim-appendix>summary:hover{color:var(--accent)}
html[data-layout-family="annotated-editorial"] .gm-related{box-sizing:border-box;width:min(1100px,calc(100% - 48px));margin:52px auto 30px;padding:32px 0 0;border-top:1px solid var(--line);color:var(--ink);font-family:var(--sans)}
html[data-layout-family="annotated-editorial"] .gm-related>.gm-kicker{font:750 10px/1.5 var(--mono);letter-spacing:.13em;color:var(--accent);text-transform:uppercase}
html[data-layout-family="annotated-editorial"] .gm-related>h2{font:750 clamp(26px,2.7vw,34px)/1.15 var(--sans);letter-spacing:-.04em;margin:8px 0 14px}
html[data-layout-family="annotated-editorial"] .gm-related>p:not(.gm-kicker){font:13px/1.65 var(--sans);color:var(--muted);max-width:75ch;margin:0 0 26px}
html[data-layout-family="annotated-editorial"] .gm-related .gm-cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 28px}
html[data-layout-family="annotated-editorial"] .gm-related .gm-cards>article{display:grid;grid-template-columns:28px minmax(0,1fr) 20px;gap:10px;padding:18px 0 12px;border-top:1px solid var(--line);min-width:0}
html[data-layout-family="annotated-editorial"] .gm-related-index,html[data-layout-family="annotated-editorial"] .gm-related-arrow{font:750 12px/1.5 var(--mono);color:var(--accent)}
html[data-layout-family="annotated-editorial"] .gm-related-copy{min-width:0}
html[data-layout-family="annotated-editorial"] .gm-related-copy .gm-kicker{font:750 10px/1.5 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--accent);margin:0 0 9px}
html[data-layout-family="annotated-editorial"] .gm-related-copy h3{font:750 clamp(16px,1.6vw,20px)/1.3 var(--sans);margin:0 0 10px}
html[data-layout-family="annotated-editorial"] .gm-related .gm-cards .gm-related-copy h3{font:750 clamp(17px,1.8vw,21px)/1.3 var(--sans);letter-spacing:-.025em;text-transform:none;margin:0 0 10px}
html[data-layout-family="annotated-editorial"] .gm-related-copy h3 a{color:var(--ink);text-decoration:none}
html[data-layout-family="annotated-editorial"] .gm-related-copy h3 a:hover{color:var(--accent);text-decoration:underline}
html[data-layout-family="annotated-editorial"] .gm-related-copy>p:not(.gm-kicker){font:13px/1.6 var(--sans);color:var(--muted);margin:0}
html[data-layout-family="annotated-editorial"] .gm-sharebar{box-sizing:border-box;width:100%;margin:34px 0 0;padding:14px max(24px,calc((100vw - 1100px)/2));border-top:1px solid #505861;border-bottom:1px solid #505861;background:#0e1114;display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;color:#f4f5f7;font-family:var(--sans)}
html[data-layout-family="annotated-editorial"] .gm-share-label{font:750 10px/1.5 var(--mono);letter-spacing:.13em;text-transform:uppercase;color:#c4cad2}
html[data-layout-family="annotated-editorial"] .gm-share-actions{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:10px;margin-left:auto}
html[data-layout-family="annotated-editorial"] .gm-share-button,html[data-layout-family="annotated-editorial"] .gm-share-email{display:inline-flex;align-items:center;justify-content:center;min-height:38px;box-sizing:border-box;padding:8px 11px;border:1px solid transparent;border-radius:2px;background:transparent;color:#f4f5f7;font:700 12px/1.4 var(--sans);text-decoration:none;cursor:pointer}
html[data-layout-family="annotated-editorial"] .gm-share-button:first-child{border-color:#87919b}
html[data-layout-family="annotated-editorial"] .gm-share-button:hover,html[data-layout-family="annotated-editorial"] .gm-share-email:hover{border-color:#87919b;color:#fff}
html[data-layout-family="annotated-editorial"] .gm-share-icon{display:block;width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none;margin-right:9px}
html[data-layout-family="annotated-editorial"] .gm-share-message:empty{display:none}
html[data-layout-family="annotated-editorial"] .gm-reader-footer{background:#0e1114;color:#f4f5f7;border-top:1px solid #343a42;margin-top:0}
html[data-layout-family="annotated-editorial"] .gm-reader-footer-inner{box-sizing:border-box;max-width:1180px;margin:0 auto;padding:36px 28px;display:grid;grid-template-columns:minmax(240px,1fr) minmax(0,2fr);align-items:start;gap:32px}
html[data-layout-family="annotated-editorial"] .gm-footer-brand{display:flex;align-items:center;gap:10px;color:#fff;text-decoration:none}
html[data-layout-family="annotated-editorial"] .gm-footer-brand strong{font:750 15px/1.3 var(--sans);letter-spacing:.18em}
html[data-layout-family="annotated-editorial"] .gm-footer-brand strong em{color:#ff7890;font-style:normal}
html[data-layout-family="annotated-editorial"] .gm-reader-footer-note{color:#b4bac4;font:11px/1.7 var(--sans);margin:12px 0 0}
html[data-layout-family="annotated-editorial"] .gm-footer-links{display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:10px 17px}
html[data-layout-family="annotated-editorial"] .gm-footer-links a{color:#e4e7ee;font:650 12px/1.5 var(--sans);text-decoration:none;border-bottom:1px solid transparent;padding:5px 0}
html[data-layout-family="annotated-editorial"] .gm-footer-links a:hover{color:#fff;border-bottom-color:#ff7890}
html[data-layout-family="annotated-editorial"] .gm-share-button:focus-visible,html[data-layout-family="annotated-editorial"] .gm-share-email:focus-visible,html[data-layout-family="annotated-editorial"] .gm-footer-links a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
@media(max-width:690px){html[data-layout-family="annotated-editorial"] .gm-work-grid,html[data-layout-family="annotated-editorial"] .gm-related .gm-cards{grid-template-columns:1fr;gap:14px}html[data-layout-family="annotated-editorial"] .gm-work-routes{margin-top:42px}html[data-layout-family="annotated-editorial"] .gm-sharebar{align-items:flex-start}html[data-layout-family="annotated-editorial"] .gm-share-actions{width:100%;margin-left:0;justify-content:flex-start}html[data-layout-family="annotated-editorial"] .gm-reader-footer-inner{grid-template-columns:1fr;gap:24px}html[data-layout-family="annotated-editorial"] .gm-footer-links{justify-content:flex-start}}
@media print{html[data-layout-family="annotated-editorial"] .gm-sharebar,html[data-layout-family="annotated-editorial"] .gm-footer-links{display:none!important}}
</style>'''
   raw=raw.replace('</head>',chrome+'</head>',1)
  out[f'{r["slug"]}/index.html']=ensure_reader_description(raw,r)
  receipt=dict(r.get('legacyReceipt') or {'schema':'ghostmesh-reader-receipt-v2','source':r['source'],'custody':{'status':'historical-public-account-only','note':'No private source pack was opened or reverified during normalization. See original provenance on the Reader.'}})
  # Internal commissioning records stay in source custody, outside public receipts.
  intake=receipt.get('intake')
  if isinstance(intake,str) and intake.startswith('https://github.com/pinklon/shareplane-control-tower/'):
   receipt.pop('intake')
  receipt['normalization']={k:v for k,v in r.items() if k not in ['legacyReceipt','rank']}
  receipt.setdefault('editorial',{}).update({k:r[k] for k in ['overview','whyItMatters','ghostMeshTakeaway']})
  out[f'{r["slug"]}/receipt.json']=dump(receipt)
 public={**data,'readers':[{k:v for k,v in r.items() if k!='legacyReceipt'} for r in readers]};out['catalog.json']=dump(public)
 search_docs=[]
 for r in readers:
  parser=PublicArticleText();parser.feed(out[f'{r["slug"]}/index.html'])
  article=parser.text()
  if len(article)<100:raise ValueError('Reader article search text missing: '+r['slug'])
  search_docs.append({'id':r['id'],'title':r['title'],'url':'/'+r['slug']+'/','category':r['category'],'text':article})
 out['readers/search-index.json']=dump({'schema':'ghostmesh-public-reader-text-v1','scope':f'{READER_COUNT} published Reader article pages only','readerCount':READER_COUNT,'readers':search_docs})
 categories='<nav aria-label="Categories" class="gm-categories">'+''.join(f'<a href="/readers/categories/{i}/">{esc(c)}</a>' for i,c in enumerate(CATEGORIES))+'</nav>'
 signal=(ROOT/'content/home-signal.svg').read_text().strip()
 # Tony-approved homepage line. Keep its two-part reading hierarchy intact.
 home_intro=('<header class="gm-intro"><div class="gm-hero-copy"><p class="gm-kicker">GhostMesh / independent deconstructions</p>'
             '<h1 id="hero-title"><span class="gm-hero-premise">THE ALGORITHM GOT YOUR ATTENTION.</span> '
             '<span class="gm-hero-question">DID THE ARGUMENT EARN IT?</span></h1>'
             '<p>Public sources are the starting point. Each Reader traces the source, tests material claims against available evidence, shows counterevidence and marks what remains unverified. You keep the judgment.</p>'
             '<div class="gm-hero-actions"><a class="gm-cta" href="#readers">Read a deconstruction ↗</a>'
             '<a class="gm-cta gm-cta-secondary" href="#method">See the method ↓</a></div>'
             '<div class="gm-sharebar gm-site-share" data-gm-share=""><span class="gm-share-label">Pass the reading room along</span><div class="gm-share-actions"><button class="gm-share-button" data-native-share="" type="button">Share site</button><button class="gm-share-button" data-copy-link="" type="button">Copy link</button><span aria-live="polite" class="gm-share-message" data-gm-share-message="" role="status"></span></div></div></div>'
             '<div class="gm-signal">'+signal+'<p>Context, evidence and continuity <span>Conceptual illustration · Human authority</span></p></div></header>'
             '<div class="gm-system-strip" aria-label="Reader principles"><div>01 / SOURCE<strong>Original kept in view</strong></div>'
             '<div>02 / EVIDENCE<strong>Claims open to challenge</strong></div><div>03 / JUDGMENT<strong>Decision stays human</strong></div></div>')
 featured=byid[data['featuredId']]
 compact=[r for r in readers if r['id']!=data['featuredId']][:6]
 home_readers=('<section id="readers"><div class="gm-section-heading"><div><p class="gm-kicker">01 / The reading room</p>'
               '<h2>Ideas worth examining.</h2></div><p>Start with the source. Read an independent thesis. Follow the evidence and challenge the interpretation.</p></div>'
               '<section class="gm-feature" aria-label="Featured Reader">'+home_card(featured,1,True)+'</section>'
               '<h2>Continue reading</h2><div class="gm-cards">'+''.join(home_card(r,i) for i,r in enumerate(compact,2))+'</div></section>')
 home_browse=('<section class="gm-home-browse"><div class="gm-section-heading"><div><p class="gm-kicker">02 / Follow a question</p>'
              '<h2>Find the thread you want to pull.</h2></div><p>Find GhostMesh Readers and, when available, SharePlane Works. Without JavaScript, browse the Reader archive.</p></div>'
              '<form class="gm-home-search" role="search" action="/readers/" method="get"><label for="home-query">Search publications</label><div><input id="home-query" name="q" type="search" placeholder="A title, topic or passage"><button type="submit">Open Reader archive ↗</button></div></form>'
              '<div class="gm-home-scope"><a href="/readers/">Complete archive →</a><a href="/map/">Relationship map →</a><a href="/knowledge/">Source-only data →</a></div>'
              +categories+'</section>')
 claim_count=sum(len(r['claims']) for r in readers);unverified_count=sum(c['status']=='unverified' for r in readers for c in r['claims'])
 home_method=('<section id="method" class="gm-method"><div class="gm-section-heading"><div><p class="gm-kicker">03 / The working method</p><h2>What you can actually inspect.</h2></div>'
              '<p>A Reader is a traced argument, not a score for a creator or an automatic verdict on a source.</p></div>'
              '<div class="gm-method-steps"><article><span>01 / SOURCE</span><h3>Start where the claim started.</h3><p>Open the original public source. The Reader names its context and limits instead of asking you to trust a summary alone.</p></article>'
              '<article><span>02 / EVIDENCE</span><h3>Separate assertion from support.</h3><p>Material claims carry dated corroboration, counterevidence and explicit uncertainty. A custody receipt proves handling, not truth.</p></article>'
              '<article><span>03 / JUDGMENT</span><h3>Keep the conclusion revisable.</h3><p>GhostMesh states an editorial takeaway and what would change it. The final interpretation and decision remain yours.</p></article></div>'
              f'<div class="gm-proofline"><p><strong>{len(readers)}</strong><span>published Readers</span></p><p><strong>{claim_count}</strong><span>mapped claim records</span></p><p><strong>{unverified_count}</strong><span>explicitly unverified</span></p>'
              '<p><a href="/knowledge/#how-to-read">Inspect the evidence labels ↗</a><small>These counts describe claim-register entries, not a verification score or a tally of false claims.</small></p></div>'
              '<aside class="gm-shorthand"><div><span>PROPOSED ARCHITECTURE SHORTHAND / FOR REVIEW</span><h3>Context. Continuity. Control.</h3></div>'
              '<p>The public Reader record is a semantic layer: it keeps source, claim and qualification connected across revisions. That context can inform future agentic work, while authority to act stays with people. This is a proposed description, not a claim that an estate-wide agent or search system is live.</p></aside></section>')
 out['index.html']=page('The algorithm got your attention. Did the argument earn it?','/',home_intro+home_readers+home_browse+home_method)
 home=out['index.html'];legacy='<details class="gm-legacy"><summary>Earlier video bookmarks</summary><ul>'+''.join('<li id="'+esc(r['source'].get('videoId') or r['source'].get('shortcode',''))+'"><a href="/'+r['slug']+'/">'+esc(r['title'])+'</a></li>' for r in readers if r['source'].get('kind') not in {'paper','article','repository'})+'</ul></details>'
 home=home.replace('<body class="gm-catalog">','<body class="gm-catalog" id="home">').replace('<h2>Continue reading</h2>','<h2 id="readers-title">Continue reading</h2>')
 destinations=('<section id="about" class="gm-home-about"><div><p class="gm-kicker">04 / Why this exists</p><h2 id="about-title">Why I built it.</h2><p class="gm-about-side">A public reading practice for an age of compressed certainty.</p></div>'
               '<div><p>I built this surface to slow the jump from a persuasive source to a settled conclusion. The original stays one click away; my reading sits beside it, with claim-level corroboration, counterevidence, unverified labels and sanitized handling receipts you can inspect.</p>'
               '<p>GhostMesh is Tony Malott’s AI identity and collaboration, research and learning system. These deconstructions are one public editorial surface within it. They are independent interpretations, not endorsements by a source’s creator or publisher.</p>'
               '<p class="gm-authority">GhostMesh can help organize a reading, but it does not make the decision for you. People remain accountable for what is published and for any action taken from it.</p>'
               '<div class="gm-source-scope"><p><strong>Available now</strong> Published videos, research papers, written articles and pinned public repositories, each with a direct original link and visible evidence limits.</p>'
               '<p><strong>Proposed future inputs</strong> Other websites, Reddit threads and viewpoints require their own source, rights and review contracts. None is indexed as a live Reader input here.</p></div></div></section>'
               '<section id="ecosystem"><div class="gm-section-heading"><div><p class="gm-kicker">05 / Connected destinations</p><h2 id="ecosystem-title">A wider mesh, with clear boundaries.</h2></div><p>These public destinations answer different questions. This site does not search or merge their content.</p></div>'
               '<div class="gm-destinations">'
               '<a class="gm-destination gm-destination-ghostmesh" href="https://ghostmesh.ai/">'
               '<span class="gm-destination-meta">01 / ARCHITECTURE</span><strong>GhostMesh<span>.ai</span></strong>'
               '<p>How the broader identity, knowledge and authority architecture is described.</p>'
               '<span class="gm-destination-action">Explore the architecture <span aria-hidden="true">↗</span></span></a>'
               '<a class="gm-destination gm-destination-malott" href="https://malott.ai/">'
               '<span class="gm-destination-meta">02 / HUMAN IDENTITY</span><strong>Malott<span>.ai</span></strong>'
               '<p>The person accountable for the editorial choices and the work behind them.</p>'
               '<span class="gm-destination-action">Meet the person <span aria-hidden="true">↗</span></span></a>'
               '<a class="gm-destination gm-destination-shareplane" href="https://shareplane.malott.ai/">'
               '<span class="gm-destination-meta">03 / PUBLISHED THINKING</span><strong>SharePlane</strong>'
               '<p>A separate public reference surface for published thinking. Follow it directly; no cross-site relationship is inferred here.</p>'
               '<span class="gm-destination-action">Read the published work <span aria-hidden="true">↗</span></span></a></div>'
               '<div class="gm-ecosystem-note"><strong>Connected in purpose.<br><em>Separate in evidence.</em></strong><p>The Reader is where a public source becomes a challengeable argument. GhostMesh.ai describes the broader architecture; Malott.ai identifies the person accountable; SharePlane carries separately published work. The links above take you to those surfaces directly. This site does not silently search them, borrow their claims, or infer a relationship.</p></div></section>'
               '<section id="contact"><div class="gm-section-heading"><div><p class="gm-kicker">06 / Open a conversation</p><h2 id="contact-title">Challenge the reading.</h2></div><p>A useful counterexample or a better source should change the next revision. Choose the route that fits your message.</p></div>'
               '<div class="gm-contact-note"><span>CORRECTION / SOURCE / COUNTEREXAMPLE</span><strong>A stronger record can change the conclusion.</strong><p>Point to the Reader, the specific claim, a source link and its date. Say what the source supports or contests. That gives a human editor something checkable to revisit instead of a vague request for agreement.</p></div>'
               '<div class="gm-contact-grid"><a href="mailto:tony@malott.ai?subject=GhostMesh%20Readers%20feedback"><span>HUMAN CONTACT / TONY MALOTT</span><strong>Write to Tony ↗</strong><p>Editorial judgment, correction requests and human decisions.</p></a>'
               '<a href="mailto:ghostmesh@malott.ai?subject=GhostMesh%20Reader%20counterexample"><span>AI CORRESPONDENCE / GHOSTMESH</span><strong>Send a source or counterexample ↗</strong><p>Name the Reader, the claim and the evidence you want examined.</p></a></div></section>')
 out['index.html']=home.replace('</main>',legacy+destinations+'</main>').replace('</body>','<script src="/assets/home-player.js" defer></script><script src="/assets/reader-share.js" defer></script></body>').replace('all 13 Readers',f'all {len(readers)} Readers').replace('<link rel="icon" href="/favicon.svg">','<link rel="alternate" type="application/json" href="/.well-known/ghostmesh-knowledge.json" title="GhostMesh public knowledge discovery"><link rel="icon" href="/favicon.svg">',1)
 if __package__:
  from . import catalog_design
 else:
  import catalog_design
 out['readers/index.html']=page('The Reader library','/readers/',catalog_design.archive(readers,CATEGORIES)).replace('</head>','<link rel="stylesheet" href="/assets/catalog-design.css"></head>')
 for i,c in enumerate(CATEGORIES):
  out[f'readers/categories/{i}/index.html']=page(c,f'/readers/categories/{i}/',catalog_design.category(readers,CATEGORIES,c)).replace('</head>','<link rel="stylesheet" href="/assets/catalog-design.css"></head>')
 out['readers/index.html']=out['readers/index.html'].replace('all 13 Readers',f'all {len(readers)} Readers').replace('>13 Readers<',f'>{len(readers)} Readers<')
 out['map/index.html']=page('Reader relationship map','/map/',relationship_map(readers,byid)).replace('</head>','<link rel="stylesheet" href="/assets/map-design.css"></head>').replace('<body class="gm-catalog">','<body class="gm-catalog gm-map-page">')
 if __package__:
  from .map_design import relationship_graph
 else:
  from map_design import relationship_graph
 out['map/relationships.json']=dump(relationship_graph(readers,byid,data['host']))
 def scout_page(title,url,body):
  return page(title,url,body).replace('</head>','<link rel="stylesheet" href="/assets/scout.css"></head>')
 latest=max(editions,key=lambda edition:(edition['reviewedOn'],edition['id']))
 out['scout/index.html']=scout_page('Scout','/scout/',scout_home(scout,latest,research))
 out['scout/archive/index.html']=scout_page('Scout review library','/scout/archive/',archive_page(scout))
 out['scout/research/index.html']=scout_page('Scout Research Library','/scout/research/',research_page(research,release_events))
 out['scout/research/relationships.json']=dump(research_graph(research))
 out['scout/method/index.html']=scout_page('How Scout works','/scout/method/',method_page((ROOT/'content/scout/method.md').read_text()))
 for edition in editions:
  url=edition_url(edition)
  out[url.strip('/')+'/index.html']=scout_page(edition['title'],url,edition_page(edition,scout,(ROOT/'content/scout/editions'/f'{edition["id"]}.md').read_text()))
 for review in scout['reviews']:
  url=review_url(review)
  out[url.strip('/')+'/index.html']=scout_page(review['title'],url,review_page(review,(ROOT/'content/scout/reviews'/f'{review["id"]}.md').read_text()))
 out['feed.xml']=feed_xml(release_events,data['host'])
 urls=['/','/readers/','/map/','/knowledge/','/scout/','/scout/archive/','/scout/research/','/scout/method/','/scout/essays/']+[record['url'] for record in research['records']]+[edition_url(edition) for edition in editions]+['/'+r['slug']+'/' for r in readers]+[f'/readers/categories/{i}/' for i in range(len(CATEGORIES))]
 out['sitemap.xml']='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+data['host']+u+'</loc></url>' for u in sorted(urls))+'</urlset>\n'
 out['404.html']=page('Page not found','/404.html','<h1>That page is not here.</h1><p><a href="/readers/">Browse the complete Reader library</a> or return to the <a href="/">homepage</a>.</p>')
 social_approval(ROOT)
 for route,spec in social_specs(data).items():
  key='index.html' if route=='/' else route.strip('/')+'/index.html'
  out[key]=inject_social(out[key],spec)
 return out
if __name__=='__main__':
 outputs=projections();bad=[]
 for rel,content in outputs.items():
  p=SITE/rel
  if '--check' in sys.argv:
   if not p.exists() or p.read_text()!=content:bad.append(rel)
  else:p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
 if bad:print('Generated projections drift: '+', '.join(bad));sys.exit(1)
 print('PASS: '+str(len(outputs))+' deterministic projections'+(' checked' if '--check' in sys.argv else ' generated'))
