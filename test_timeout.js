const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=require('node:fs').readFileSync('game.js','utf8');
const fn=source.slice(source.indexOf('async function request('),source.indexOf('function enter('));
(async()=>{
 let cleared=0, messages={}, session=null;
 const ctx={AbortController,setTimeout:fn=>{queueMicrotask(fn);return 1},clearTimeout:()=>cleared++,txt:(k,v)=>messages[k]=v,$:k=>({textContent:messages[k]}),session,state:{},busy:false,sessionStorage:{setItem(){}},render(){},fetch:(_url,opts)=>new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(new DOMException('aborted','AbortError')))),DOMException};
 vm.createContext(ctx);vm.runInContext(fn,ctx);
 assert.equal(await ctx.act('state'),false);assert.equal(cleared,1);assert.match(messages.error,/タイムアウト/);assert.equal(ctx.busy,false);
 ctx.fetch=async()=>({ok:true,json:async()=>({token:'t',state:{code:'c'}})});assert.equal(await ctx.act('state'),true);assert.equal(messages.error,'');
 ctx.fetch=async()=>({ok:false,status:400,text:async()=> 'invalid'});assert.equal(await ctx.act('move'),false);assert.equal(messages.connection,'接続中');assert.equal(messages.error,'invalid');
 ctx.fetch=async()=>({ok:true,json:async()=>({token:'t',state:{code:'c'}})});assert.equal(await ctx.act('state'),true);assert.equal(messages.error,'invalid');
 assert.equal(await ctx.act('move'),true);assert.equal(messages.error,'');assert.equal(cleared,5);
 ctx.fetch=async()=>({ok:false,status:503,text:async()=> 'unavailable'});assert.equal(await ctx.act('state'),false);assert.equal(messages.connection,'接続確認中');assert.equal(cleared,6);
 console.log('PASS: timeout, HTTP 400/503, polling error retention, recovery, busy release, timer cleanup');
})().catch(e=>{console.error(e);process.exitCode=1});
