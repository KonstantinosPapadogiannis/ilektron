// usage: DISPLAY=:0 node design/tools/find-header-logo.cjs <url> <out-dir> <max-y>
// Opens the page in a visible browser and saves every <img> and <svg> above max-y (through open shadow
// roots) as the page drew or loaded it: inline SVGs with xmlns added and <use> targets copied in,
// images from the bytes the page itself received. Prints each with its box, source and ancestors.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const fs=require('fs'); const [url,out,yMax]=process.argv.slice(2);
(async()=>{const b=await chromium.launch({headless:false,executablePath:'/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome'});
 const c=await b.newContext({viewport:{width:1440,height:900},locale:'en-GB'}); const p=await c.newPage(); const got={};
 p.on('response',async r=>{try{const t=r.headers()['content-type']||'';if(/image|svg/.test(t))got[r.url()]={t,b:await r.body()}}catch{}});
 await p.goto(url,{waitUntil:'domcontentloaded',timeout:60000}); await p.waitForTimeout(6000); fs.mkdirSync(out,{recursive:true});
 const res=await p.evaluate((yMax)=>{const all=[];const walk=r=>{for(const e of r.querySelectorAll('*')){all.push(e);if(e.shadowRoot)walk(e.shadowRoot)}};walk(document);
  return all.filter(e=>['IMG','svg'].includes(e.tagName)).map(e=>({e,r:e.getBoundingClientRect()})).filter(o=>o.r.top<+yMax&&o.r.width>=18&&o.r.height>=8&&o.r.width<700)
  .map(({e,r})=>{let s=e.tagName==='svg'?e.outerHTML:null; if(s){for(const u of e.querySelectorAll('use')){const id=(u.getAttribute('href')||u.getAttribute('xlink:href')||'').replace('#','');const t=id&&(e.getRootNode().getElementById?.(id)||document.getElementById(id));if(t)s=s.replace(/(<svg[^>]*>)/,'$1<defs>'+t.outerHTML+'</defs>')}}
   let a=[],x=e;for(let i=0;x&&i<5;i++){a.push((x.id||'')+'.'+(x.className?.baseVal??x.className)+' '+(x.getAttribute?.('aria-label')||''));x=x.parentElement}
   return {tag:e.tagName,box:[r.x,r.y,r.width,r.height].map(Math.round),src:e.currentSrc||null,svg:s,color:getComputedStyle(e).color,anc:a.join(' < ').slice(0,200)}})},yMax);
 res.forEach((r,i)=>{if(r.svg){let s=r.svg;if(!/xmlns=/.test(s))s=s.replace('<svg','<svg xmlns="http://www.w3.org/2000/svg"');fs.writeFileSync(`${out}/f-${i}.svg`,s)}
  if(r.src&&got[r.src]){const t=got[r.src].t;fs.writeFileSync(`${out}/f-${i}.${t.includes('svg')?'svg':t.split('/')[1].split(';')[0]}`,got[r.src].b)} delete r.svg; console.log(i,JSON.stringify(r).slice(0,330))});
 await p.screenshot({path:out+'/top.png',clip:{x:0,y:0,width:1440,height:260}}); await b.close()})();
