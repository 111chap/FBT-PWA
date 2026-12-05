const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
function worker({shell=new Response('public shell'),fetcher=()=>{throw Error('Unexpected network');}}={}){
 const handlers={},puts=[];
 vm.runInNewContext(fs.readFileSync('static/sw.js','utf8'),{URL,Response,AbortController,Promise,setTimeout:fn=>{queueMicrotask(fn);return 1;},clearTimeout(){},caches:{open:async()=>({match:async key=>key==='/app/'?shell:new Response('asset'),addAll:async()=>{},put:async(...args)=>puts.push(args)}),keys:async()=>[]},fetch:fetcher,self:{location:{origin:'https://home.test'},clients:{claim:async()=>{}},addEventListener:(type,fn)=>handlers[type]=fn,skipWaiting:()=>{throw Error('Unexpected activation');}}});
 return {handlers,puts};
}
test('cold navigation uses matching cached shell without waiting for DNS or server',async()=>{
 const {handlers}=worker();let result;
 handlers.fetch({request:{url:'https://home.test/app/?launch=1',method:'GET',mode:'navigate'},respondWith:p=>result=p});assert.equal(await(await result).text(),'public shell');
});
test('private APIs, receipts, admin pages and other origins never enter shell caching',()=>{
 const {handlers,puts}=worker();for(const path of ['/api/snapshot/','/api/media/example/','/admin/','/login/'])handlers.fetch({request:{url:'https://home.test'+path,method:'GET',mode:'navigate'},respondWith:()=>assert.fail('Private response intercepted')});
 handlers.fetch({request:{url:'https://other.test/app/',method:'GET',mode:'navigate'},respondWith:()=>assert.fail('Cross-origin interception')});assert.equal(puts.length,0);
});
test('missing-shell navigation has an abort deadline instead of hanging',async()=>{
 const {handlers}=worker({shell:null,fetcher:(_request,{signal})=>new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(Error('Timed out'))))});let result;
 handlers.fetch({request:{url:'https://home.test/app/',method:'GET',mode:'navigate'},respondWith:p=>result=p});assert.equal((await result).type,'error');
});
test('installation waits normally and does not force activation over open forms',async()=>{
 const {handlers}=worker();let installed;handlers.install({waitUntil:p=>installed=p});await installed;
});
