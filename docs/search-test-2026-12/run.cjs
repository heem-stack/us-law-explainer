const {chromium}=require('playwright');const fs=require('fs');
const base=process.argv[2],out=process.argv[3];let cases=JSON.parse(fs.readFileSync(require('path').join(__dirname,'searches.json')));
if(process.argv[4])cases=cases.filter(c=>process.argv[4][0]==='%'?c.id%3==process.argv[4][1]:process.argv[4].split(',').includes(String(c.id)));
(async()=>{const b=await chromium.launch(process.env.HTTPS_PROXY&&!base.includes('localhost')?{proxy:{server:process.env.HTTPS_PROXY}}:{});
const ctx=await b.newContext({ignoreHTTPSErrors:false});const res=[];
for(const c of cases){const p=await ctx.newPage();const errs=[];const r={...c,errs};
 p.on('console',m=>m.type()==='error'&&!/ERR_TUNNEL/.test(m.text())&&errs.push(m.text().slice(0,200)));p.on('pageerror',e=>errs.push('PAGEERR '+e.message.slice(0,200)));p.on('dialog',d=>{errs.push('DIALOG');d.dismiss()});
 p.on('response',x=>x.status()>=400&&errs.push(x.status()+' '+x.url().slice(0,150)));
 try{const topic=c.query[0]==='#';
  await p.goto(base+(topic?`/search?topic=${c.query.slice(1)}&jurisdiction=${c.place}`:c.place?`/search?jurisdiction=${c.place}`:'/'),{waitUntil:'load',timeout:60000});
  if(!topic){await p.locator('input[name=q]').first().fill(c.query);}
  const t=Date.now();
  if(!topic)await p.locator('input[name=q]').first().press('Enter');
  await p.waitForFunction(t=>{const h=document.querySelector('main h1');return h&&(t||/Results for/.test(h.innerText))||/went wrong|couldn.t|error/i.test(document.querySelector('main')?.innerText||'')},topic,{timeout:60000});
  await p.waitForFunction(()=>document.querySelector('main a[href^="/statute/"]')||/no matching law|don.t have|went wrong/i.test(document.querySelector('main').innerText),null,{timeout:60000}).catch(()=>{r.noresult=true});
  r.ms=Date.now()-t;r.url=p.url();r.h1=await p.locator('main h1').first().innerText();
  r.hits=await p.locator('main a[href^="/statute/"]').evaluateAll(a=>a.map(x=>({href:x.getAttribute('href'),text:x.innerText.slice(0,600)})));
  r.main=(await p.locator('main').innerText()).slice(0,1500);
  if(r.hits.length){let k=0;if(c.expect[0]!=='@'){const re=new RegExp(c.expect);const i=r.hits.findIndex(h=>h.text.split(/\n|·/).some(s=>re.test(s.trim())));r.rank=i+1;if(i>0)k=i;}
   const t2=Date.now();await p.locator('main a[href^="/statute/"]').nth(k).click();await p.waitForURL('**/statute/**',{timeout:60000});await p.waitForFunction(()=>document.querySelector('main h1')&&!/Results for|Laws about/.test(document.querySelector('main h1').innerText),null,{timeout:60000});
   r.lawMs=Date.now()-t2;r.law=(await p.locator('main').innerText()).slice(0,900);}
 }catch(e){r.fail=e.message.slice(0,300)}
 console.log([c.id,c.group,r.rank??'-',r.hits?.length,r.ms,r.lawMs,c.query,'=>',(r.hits?.[0]?.text||r.main||r.fail||'').replace(/\s+/g,' ').slice(0,110),errs.length?'ERR '+errs[0]:'',r.fail?'FAIL':''].join(' | '));
 res.push(r);fs.writeFileSync(out,JSON.stringify(res,null,1));await p.close();}
await b.close()})()
