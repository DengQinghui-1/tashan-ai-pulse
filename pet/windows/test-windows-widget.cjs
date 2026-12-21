// Optional Edge/Playwright smoke test. Every network response is a fixture.
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'), assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../..');
const source=(s)=>fs.readFileSync(path.join(root,s),'utf8');
const site="https://preview.tashan.ac.cn/quota/";
const api="https://preview.tashan.ac.cn/digital-employee/api/";
const widget="plugins/digital-employee/widget.html";
const manifest=JSON.parse(source("plugins/registry.json"));
(async()=>{
 const browser=await chromium.launch({channel:process.env.PW_CHANNEL || "msedge",headless:true});
 try {
  const p=await browser.newPage();
  p.setDefaultTimeout(5500);
  const errors=[];p.on("pageerror",e=>errors.push(e.message));
  p.on("console",msg=>{if(msg.text().includes("CORS"))console.log(msg.text().slice(0,300))});
  let enabled=false,requests=0;
  await p.addInitScript(()=>{
    window.testCopies=[];
    Object.defineProperty(navigator,"clipboard",{value:{writeText:async s=>window.testCopies.push(s)}});
  });
  await p.route("**/*",async route=>{
    const r=route.request(),url=r.url();
    if(url===site||url===site+widget)
      return route.fulfill({contentType:"text/html; charset=utf-8",body:source(url===site?"index.html":widget)});
    if(url.startsWith(api)){
      const headers={"access-control-allow-origin":"*","access-control-allow-headers":"Content-Type","access-control-allow-methods":"POST,GET,OPTIONS"};
      if(r.method()==="OPTIONS")return route.fulfill({status:204,headers});
      if(url===api+"health")return route.fulfill({headers,json:{ok:true,bundle_ready:true,current_version:"v-test"}});
      if(url===api+"redeem"&&r.method()==="POST"){
        requests++;
        assert.equal(r.postDataJSON().code,"LOCAL-TEST");
        return route.fulfill({headers,json:{ok:true,version:"v-test",expires_at:Math.floor(Date.now()/1000)+300,install_prompt:"TEST-ONLY"}})
      }
    }
    if(url===site+"api/me")return route.fulfill({json:{authenticated:true,username:"demo"}});
    if(url.startsWith(site+"api/dashboard"))return route.fulfill({json:{my_teams:[],accounts:[],summary:{}}});
    if(url.startsWith(site+"api/messages"))return route.fulfill({json:{ok:true,messages:[],members:[],unread_count:0}});
    if(url===site+"plugins/registry.json")return route.fulfill({json:manifest});
    if(url===site+"api/plugins")return route.fulfill({json:{plugins:[{id:"digital-employee",name:"他山数字员工",version:"0.1.0",widget:"https://invalid.example/widget",enabled}]}});
    if(url.startsWith(site+"plugins/")&&/\.(css|svg)$/.test(url)&&!url.includes("..")&&fs.existsSync(path.join(root,url.slice(site.length))))
        return route.fulfill({path:path.join(root,url.slice(site.length))});
    return route.fulfill({status:404,body:""});
  });
  await p.goto(site,{waitUntil:"load"});
  await p.waitForFunction(()=>state.user?.username==="demo");
  await p.evaluate(async()=>{await loadPublicPlugins();enterWorkspace()});
  await p.waitForFunction(()=>!!state.data);
  await p.locator('#viewSeg [data-view="xiaoyu"]').click();
  await p.evaluate(async()=>await loadPlugins(true));
  assert.equal(await p.locator("#pubPluginsGrid a[href='"+widget+"']").count(),1);
  assert.equal(await p.locator("#employeeWidgetSlot iframe").count(),0);
  enabled=true;
  await p.evaluate(()=>loadPlugins(true));
  const f=p.frameLocator("#employeeWidgetSlot iframe");
  await f.locator("#codeInput").waitFor({state:"attached"});
  assert.equal(await p.locator("#employeeWidgetSlot iframe").getAttribute("src"),widget);
  await f.locator("#codeInput").fill("local-test");
  await p.evaluate(()=>loadPlugins(true));
  assert.equal(await f.locator("#codeInput").inputValue(),"local-test");
  await f.locator("#btnRedeem").click();
  await f.locator("#btnCopyPrompt").waitFor({state:"visible",timeout:2800}).catch(async()=>{
    console.log(requests,errors);
    throw Error("redeem form unavailable");
  });
  await f.locator("#btnCopyPrompt").click();
  const frame=p.frames().find(x=>x.url()===site+widget);
  assert.deepEqual(await frame.evaluate(()=>window.testCopies),["TEST-ONLY","TEST-ONLY"]);
  assert.equal(requests,1);
  assert.equal(await frame.evaluate(()=>self.origin),"null");
  await p.evaluate(()=>showLogin());
  assert.equal(await p.locator("#employeeWidgetSlot iframe").count(),0);
  assert.deepEqual(errors,[]);
  console.log("PASS Edge: public link, opt-in, fixed sandbox widget, across refresh, one redemption, clipboard, logout");
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
