/* Browser-only capture worker. No persistent account, user JS or shell commands. */
'use strict'
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto')
const {performance}=require('node:perf_hooks')
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const risky=/付款|付费|购买|支付|删除|清空|发布|提交|发出|发送|登录|授权|上传|下单|开通|unsubscribe|delete|remove|submit|send|publish|login|sign.?in|authorize|upload|checkout|payment|purchase/i
function check(ok,why){if(!ok)throw new Error(why)}
function publicURL(v) {
 const a=new URL(v)
 check(a.protocol==='https:'&&!a.username&&!a.password&&!a.port&&/^[a-z\d.-]+\.[a-z]{2,}$/i.test(a.hostname)&&!/\.(?:internal|local|localhost|lan|test|invalid)$/.test(a.hostname)&&!/(?:token|auth|password|secret|key)=/i.test(a.search),'只允许由用户选定的不带凭证的公开 HTTPS 演示页')
 return a
}
function checkPlan(q) {
 publicURL(q.url)
 check(Array.isArray(q.steps)&&q.steps.length>0&&q.steps.length<=36,'缺少操作步骤')
 const final=q.steps[q.steps.length-1]
 check(final.action==='download'||final.expect,'最后一步需要验证操作结果')
 for(const s of q.steps){
  if(s.expect)check(['text','value','exact','heading'].some(k=>typeof s.expect[k]==='string'&&s.expect[k].trim()) || (Number.isInteger(s.expect.count)&&s.expect.count>0),'需要明确的结果校验')
  if(typeof s.selector==='string' && s.selector.startsWith('@'))check(q.offline===true,'只能在离线练习页使用自动定位')
  if(s.field)check(typeof s.field==='string'&&s.field.length<=140&&!risky.test(s.field),'控件可能敏感')
  check(['view','click','fill','type','download','scroll','check'].includes(s.action),'不支持的动作')
  check(typeof s.selector==='string'&&s.selector.length<220&&!s.selector.includes('>>')&&!s.selector.startsWith('xpath='),'需要页面上唯一的目标')
  if(['click','download'].includes(s.action))check(!risky.test(s.selector),'操作需要人工处理')
  if(['fill','type'].includes(s.action))check(typeof s.value==='string'&&s.value.length<=1200&&!/(?:password|secret|token|验证码|密码|密钥|私钥|身份证|银行卡)/i.test(s.value),'输入内容太长或缺失')
  if(s.hold!==undefined)check(Number.isFinite(s.hold)&&s.hold>=0&&s.hold<=8,'停留超限')
  if(s.rect)check(s.rect.length===4&&s.rect.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&s.rect[2]>s.rect[0]&&s.rect[3]>s.rect[1],'焦点矩形无效')
 }
}
async function record(q,out,chromium){
 checkPlan(q)
 fs.mkdirSync(out,{mode:0o700})
 const file=k=>path.join(out,k)
 const browser=await chromium.launch({headless:true})
 const width=1280,height=800, frames=[],moves=[],actions=[]
 let stop=false,recording,err,lastPoint=[width*.54,height*.5]
 try{
   const origin=publicURL(q.url).origin
   const assets=(q.assets||[]).map(u=>publicURL(u).origin)
   const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:2,locale:'zh-CN',serviceWorkers:'block',acceptDownloads:true})
   await context.route('**/*',route=>{
    const r=route.request()
    try{
     const dest=publicURL(r.url())
     const asset=assets.includes(dest.origin)&&['script','stylesheet','font','image'].includes(r.resourceType())
     if(!['HEAD','GET'].includes(r.method())||(dest.origin!==origin&&!asset)||['websocket','eventsource'].includes(r.resourceType()))return route.abort()
     return route.continue()
    }catch{return route.abort()}
   })
   if(context.routeWebSocket)await context.routeWebSocket('**/*',ws=>ws.close())
   const page=await context.newPage()
   context.on('page',p=>{if(p!==page)p.close().catch(()=>{})})
   page.on('dialog',d=>d.dismiss())
   page.setDefaultTimeout(9500)
   const r=await page.goto(q.url,{waitUntil:'domcontentloaded',timeout:27000})
   check(r&&r.ok()&&new URL(page.url()).origin===origin,'网页不可用')
   const locator=name=>page.locator(({
    '@editor':'textarea:visible:not([readonly]):not([disabled])',
    '@heading':'h1:visible:not([contenteditable])',
    '@paragraph':'p:visible:not([contenteditable])'
   })[name]||name)
   function target(name,e={},field=''){
     if(name==='@field')return field?page.getByLabel(field,{exact:true}):page.locator('textarea:visible:not([disabled]):not([readonly]), input[type=text]:visible:not([disabled]):not([readonly])')
     if(name==='@button'){
       const opt={name:field,exact:true}
       return page.getByRole('button',opt).or(page.getByRole('tab',opt))
     }
     if(name==='@result')return page.getByText(field,{exact:true})

     let l=locator(name)
     const v=e.exact||e.body||e.heading
     if(v&&name!=='@editor')l=l.filter({hasText:v})
     return l
   }
   await target(q.steps[0].selector,q.steps[0].expect,q.steps[0].field).waitFor({state:'visible'})
   await page.evaluate(()=>document.fonts.ready)
   await sleep(750)
   if(q.offline)await context.setOffline(true)
   if(q.steps.some(s=>s.selector==='@editor')){
    check(q.offline===true,'练习编辑器必须断网操作')
    check(await locator('@editor').count()===1,'请由宿主核对唯一的公开编辑器')
   }
   const start=performance.now()
   const now=()=>Math.round(performance.now()-start)/1000
   async function stream(){
    while(!stop){
     const t=now()
     check(new URL(page.url()).origin===origin,'已离开授权演示页')
     const raw=await page.screenshot({type:'jpeg',quality:91,timeout:9000,mask:[page.locator('input[type=password], input[type=email], input[autocomplete=one-time-code]')]})
     const p=crypto.createHash('sha256').update(raw).digest('hex').slice(0,24)+'.jpg'
     if(!fs.existsSync(file(p)))fs.writeFileSync(file(p),raw)
     frames.push([t,p])
     await sleep(Math.max(6,70-1000*(now()-t)))
    }
   }
   recording=stream().catch(e=>{err=e})
   moves.push([0,...lastPoint])
   await sleep(490)
   for(const [n,s] of q.steps.entries()){
    if(err)throw err
    const el=target(s.selector,s.expect,s.field)
    await el.waitFor({state:'visible'})
    check(await el.count()===1,'控件不唯一')
    const before=now()
    const meta=await el.evaluate(el=>{
     const act=el.closest('button,a,[role=button]')||el
     return {edit:el.matches('textarea,input[type=text],input:not([type]),[contenteditable=true]'),
      blocked:!!el.closest('form,[type=password],[type=file],[autocomplete=current-password],[autocomplete=one-time-code]') ||
        /(password|token|secret|passcode|credit.?card|验证码|密码|密钥|银行卡)/i.test(Array.from(el.attributes).filter(a=>!['value','style'].includes(a.name)).map(a=>a.value).join(' ')),
      name:[act.getAttribute('title'),act.getAttribute('aria-label'),act.getAttribute('data-tooltip'),act.getAttribute('data-action'),act.innerText,act.getAttribute('href')].filter(Boolean).join(' ')}
    })
    const edit=['fill','type'].includes(s.action)
    if(edit||['click','download'].includes(s.action)){
     check(!meta.blocked,'敏感区域禁止自动操作')
     if(edit)check(meta.edit,'只允许输入普通文本')
     else check(!risky.test(meta.name)&&meta.name.length>0&&meta.name.length<240,'无法安全核对点击目标')
     if(s.action==='download')check(/下载|download/i.test(meta.name),'下载按钮不明确')
    }
    await el.scrollIntoViewIfNeeded()
    const b=await el.boundingBox();check(b&&b.width>0&&b.height>0,'找不到目标')
    let rect=s.rect?s.rect.map((v,i)=>v*(i%2?height:width)):[Math.max(b.x,1),Math.max(b.y,1),Math.min(width-1,b.x+b.width),Math.min(height-1,b.y+b.height)]
    if(s.selector==='@field'){
      const g=await el.evaluate(e=>{
        const cs=getComputedStyle(e)
        return [parseFloat(cs.paddingLeft)||0,parseFloat(cs.paddingTop)||0,parseFloat(cs.fontSize)||16]
      })
      const l=b.x+g[0],t=b.y+g[1]
      rect=[Math.max(1,l-9),Math.max(1,t-7),Math.min(width-1,b.x+b.width,l+Math.max(116,s.expect.value.length*g[2]+15)),Math.min(height-1,t+g[2]*2.3)]
    }
    if(s.selector==='@editor'){
      const g=await el.evaluate(e=>{
        const cs=getComputedStyle(e)
        return [parseFloat(cs.paddingLeft)||0,parseFloat(cs.paddingTop)||0,
          parseFloat(cs.lineHeight)||parseFloat(cs.fontSize)*1.45,parseFloat(cs.fontSize)]
      })
      const l=b.x+g[0],t=b.y+g[1]+s.line*g[2]
      const chars=Array.from(s.value.trim()).reduce((n,c)=>n+(c.charCodeAt(0)<128?.62:1),0)
      check(chars*g[3]<b.width-g[0]&&t+g[2]<height,'练习文案发生跨行，请重新核实位置')
      rect=[Math.max(1,l-10),Math.max(1,t-8),Math.min(width-1,l+chars*g[3]+16),Math.min(height-1,t+g[2]+8)]
    }
    if(s.selector==='@paragraph'||s.selector==='@heading'){
      const h=await target('@heading',{exact:s.expect.heading}).boundingBox()
      check(h,'预览标题不可见')
      rect=[Math.max(1,Math.min(h.x,b.x)-14),Math.max(1,h.y-9),
            Math.min(width-1,Math.max(h.x,b.x)+Math.min(Math.max(h.width,b.width),Math.max(186,Math.max(s.expect.heading.length*37,(s.expect.body||'').length*18)+34))),Math.min(height-1,b.y+b.height+9)]
    }
    const dest=['@editor','@paragraph','@heading'].includes(s.selector)?[rect[0]+Math.min(34,(rect[2]-rect[0])*.42),edit?Math.min(b.y+18,b.y+b.height/2):b.y+b.height/2]:edit?[b.x+Math.min(36,b.width/2),b.y+Math.min(20,b.height/2)]:[b.x+b.width*.5,b.y+b.height*.5]
    const [x,y]=lastPoint
    for(let j=1;j<=23;j++){
     const u=j/23,z=u*u*(3-2*u)
     const tx=x+(dest[0]-x)*z,ty=y+(dest[1]-y)*z
     await page.mouse.move(tx,ty);moves.push([now(),tx,ty]);await sleep(21)
    }
    lastPoint=dest
    await sleep(130)
    const at=now()
    if(edit){
     await el.click({position:{x:dest[0]-b.x,y:dest[1]-b.y}})
     if(s.action==='fill')await el.fill('')
     else await page.keyboard.press('ControlOrMeta+End')
     if(s.action==='type')await el.evaluate(e=>{if(e.setSelectionRange)e.setSelectionRange(e.value.length,e.value.length)})
     for(const c of Array.from(s.value)){await page.keyboard.insertText(c);await sleep(s.value.length>80?8:79)}
    }else if(s.action==='click')await el.click()
    else if(s.action==='scroll')await page.mouse.wheel(0,Math.max(-1200,Math.min(1200,Number(s.pixels)||300)))
    else if(s.action==='download'){
      const [d]=await Promise.all([page.waitForEvent('download'),el.click()])
      check(/\.(md|txt|csv|json)$/i.test(d.suggestedFilename()),'仅接受演示用文本导出')
      const f=await d.path()
      check(f&&fs.statSync(f).size<=2048000,'文件过大或未生成')
      const v=fs.readFileSync(f,'utf8')
      check(v.length>0&&s.contains&&v.includes(s.contains),'导出文件和预期不符')
      fs.writeFileSync(file('result.txt'),v,{flag:'wx'})
    }
    await sleep(235)
    if(s.expect){
      const observed=target(s.expect.selector||s.selector,s.expect,s.field)
      const expectation=s.expect
      const visible=async (el,v)=>await el.count()===1 && await el.isVisible() && (await el.innerText()).trim()===v
      { const target=observed
      await target.first().waitFor({state:'visible'})
      let passed=false
      for(let tr=0;tr<23;tr++){
          passed=(s.expect.count!==undefined || await target.count()===1)&&(!s.expect.text||(await target.first().innerText()).includes(s.expect.text))&&
            (s.expect.count===undefined||await target.count()===s.expect.count)&&
            (s.expect.value===undefined||await target.inputValue()===s.expect.value)
          if(expectation.exact)passed=passed&&await visible(target,expectation.exact)
          if(expectation.heading){
            const h=locator('@heading').filter({hasText:expectation.heading})
            passed=passed&&await visible(h,expectation.heading)
            if(expectation.body){
              passed=passed&&await visible(target,expectation.body)
              if(passed){
                const strong=target.locator('strong:visible,b:visible')
                passed=expectation.bold?await visible(strong,expectation.bold):await strong.count()===0
                if(passed)passed=await h.evaluate((heading,paragraph)=>
                   heading.getBoundingClientRect().bottom<=paragraph.getBoundingClientRect().top+2,await target.elementHandle())
              }
            }
          }
          if(passed)break
          await sleep(160)
      }
      check(passed,'页面未显示预期结果') }
    }

    await sleep((s.hold??.66)*1000)
    actions.push({index:n+1,before,at,end:now(),rect,action:s.action,verified:!!s.expect||s.action==='download'})
    console.log(n+1,s.action,actions[n].verified)
   }
   await sleep(380)
   stop=true;await recording;if(err)throw err
   check(frames.length>=q.steps.length*2&&actions[actions.length-1].verified,'录制不完整或缺少结果验证')
   const data={kind:'browser',frames,moves,actions,width,height,verified:true}
   fs.writeFileSync(file('take.json'),JSON.stringify(data),{flag:'wx'})
   console.log('frames',frames.length,'steps',actions.length)
 }finally{stop=true;if(recording)await recording;await browser.close()}
}
module.exports={record,checkPlan}
if(require.main===module){
 const [mode,plan,out]=process.argv.slice(2)
 const data=JSON.parse(fs.readFileSync(plan,'utf8'))
 checkPlan(data)
 if(mode==='--record'&&out)record(data,out,require(process.argv[5]||'playwright').chromium).catch(e=>{console.error(e.message.slice(0,160));process.exitCode=1})
 else console.log(JSON.stringify({preview:true,steps:data.steps.map(s=>s.action)}))
}
