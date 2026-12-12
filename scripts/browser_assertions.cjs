// Shared with the browser regression fixture. Catalog size is not a migration constant.
async function archiveComplete(page,catalog){
 return await page.locator('.gm-card').count()===catalog.readers.length;
}
// Browser-only computed shell witness for a newly drafted Reader. Structural
// checks cannot catch an oversized SVG or a CSS selector hiding the wrong icon.
async function currentReaderShell(page) {
 return page.evaluate(() => {
  const visible = el => !!el && getComputedStyle(el).visibility !== 'hidden'
      && getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().width > 0
      && el.getBoundingClientRect().height > 0;
  const size = el => el ? {width:el.getBoundingClientRect().width,
                         height:el.getBoundingClientRect().height} : {width:0,height:0};
  const themeIcons = [...document.querySelectorAll('.gm-theme-control .gm-theme-sun, .gm-theme-control .gm-theme-moon')];
  const chapterNavs = [...document.querySelectorAll('nav[aria-label="Reader chapter navigation"], nav[aria-label="Article contents"]')];
  return {
   viewport:innerWidth,
   scroll:document.documentElement.scrollWidth,
   headerCount:document.querySelectorAll('header.gm-site-header').length,
   footerCount:document.querySelectorAll('footer.gm-reader-footer').length,
   footerTags:document.querySelectorAll('footer').length,
   headerHeight:size(document.querySelector('header.gm-site-header')).height,
   searchIcon:size(document.querySelector('.gm-search-control svg')),
   themeIcons:themeIcons.length,
   visibleThemeIcons:themeIcons.filter(visible).length,
   theme:document.documentElement.dataset.theme,
   chapterNavs:chapterNavs.length,
   desktopChapterLinks:chapterNavs.flatMap(nav=>[...nav.querySelectorAll('a')]).filter(visible).length,
   shareControls:document.querySelectorAll('[data-gm-share]').length
  };
 });
}
function readerShellProblems(m, width) {
 const out=[];
 if(m.scroll>width+1)out.push('document horizontal overflow');
 if(m.headerCount!==1 || m.headerHeight===0 || m.headerHeight>(width>=1000?140:170))out.push('shared header singleton/size');
 if(m.footerCount!==1 || m.footerTags!==1)out.push('shared footer singleton');
 if(m.searchIcon.width<10 || m.searchIcon.height<10 || m.searchIcon.width>40 || m.searchIcon.height>40)out.push('search SVG computed size');
 if(m.themeIcons!==2 || m.visibleThemeIcons!==1)out.push('one visible appearance glyph');
 if(width>=1000 && m.chapterNavs>0 && m.desktopChapterLinks===0)out.push('desktop chapter navigation hidden');
 if(m.shareControls!==1)out.push('shared share controls');
 return out;
}
// Interior measurements supplement the shell smoke; they do not certify design quality.
async function currentReaderInterior(page) {
 return page.evaluate(()=>{
  const box=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,width:r.width,height:r.height};};
  const sections=['reader-folio','ghostmesh-verdict','related-thinking','shareplane-thinking','sources-and-evidence','external-evidence']
    .flatMap(id=>{const e=document.getElementById(id);return e?[{id,...box(e),scroll:e.scrollWidth,client:e.clientWidth}]:[];});
  const figures=[...document.querySelectorAll('figure.gm-editorial-figure')].map((e,i)=>({
    id:e.id||'figure-'+(i+1),...box(e),scroll:e.scrollWidth,client:e.clientWidth,
    caption:!!e.querySelector('figcaption'),
    children:[...e.querySelectorAll('svg,img')].map(box)
  }));
  const tables=[...document.querySelectorAll('main table, article table')].map((e,i)=>({
    id:e.id||'table-'+(i+1),...box(e),
    columns:[...e.querySelectorAll('tr > th,tr > td')].map(c=>({width:box(c).width,text:(c.textContent||'').trim()}))
  }));
  return {sections,figures,tables};
 });
}
function readerInteriorProblems(m,width) {
 const out=[];
 const outside=e=>e.left < -1 || e.right > width+1;
 for(const e of [...m.sections,...m.figures]){
  if(e.width<=0 || e.height<=0 || outside(e))out.push(e.id+': missing or outside viewport');
  if(e.scroll>e.client+2)out.push(e.id+': interior horizontal overflow');
 }
 for(const f of m.figures){
  if(!f.caption)out.push(f.id+': missing caption');
  if(f.children.some(c=>c.left<f.left-1 || c.right>f.right+1))out.push(f.id+': figure child outside container');
 }
 // Flag compressed text columns on wide screens; responsive scrollable
 // mobile tables are judged in the existing visual pass, not prohibited.
 if(width>=1000)for(const t of m.tables){
  if(t.columns.some(c=>c.text.length>=12 && c.width<72))out.push(t.id+': compressed text column');
 }
 return out;
}
module.exports={archiveComplete,currentReaderShell,readerShellProblems,currentReaderInterior,readerInteriorProblems};
