const fs=require('fs'),vm=require('vm'),assert=require('assert');
const nodes={};function el(id){return nodes[id]??={innerHTML:'',textContent:'',open:false,hidden:false,addEventListener(){},showModal(){this.open=true},close(){this.open=false}}}
const ctx={document:{querySelector:el,querySelectorAll(){return[]}},setInterval(){},setTimeout(){},clearTimeout(){},console};vm.createContext(ctx);
let s=fs.readFileSync('static/app.js','utf8');s=s.slice(0,s.lastIndexOf('boot();'));
vm.runInContext(s,ctx);
const reqs=[];ctx.mockApi=path=>new Promise((resolve,reject)=>reqs.push({path,resolve,reject}));
vm.runInContext("api=mockApi;state.me={id:'a',name:'Demo',email:'demo@example.test'};state.capsules=[{id:'one',title:'Existing memory',kind:'message',unlock_at:'2090-01-01T00:00:00Z',locked:true}];render()",ctx);
(async()=>{
 const opening=vm.runInContext("switchView('notifications')",ctx);
 assert(nodes['#root'].innerHTML.includes('Checking your memories'));
 assert(nodes['#root'].innerHTML.includes('aria-current="page">Notifications'));
 assert.deepEqual(reqs.map(r=>r.path),['capsules','notifications']);
 const cap=reqs[0],notes=reqs[1];
 await vm.runInContext("switchView('settings')",ctx);
 assert(nodes['#root'].innerHTML.includes('Your account'));
 cap.resolve({capsules:[],server_time:'2030-01-01T00:00:00Z'});notes.resolve({items:[]});
 await opening;
 assert(nodes['#root'].innerHTML.includes('Your account'));
 assert.equal(vm.runInContext('state.capsules[0].title',ctx),'Existing memory');
 const n=vm.runInContext("switchView('notifications')",ctx);
 reqs[2].resolve({capsules:[{id:'one',title:'Existing memory',kind:'message',unlock_at:'2020-01-01T00:00:00Z',locked:false}],server_time:'2030-01-01T00:00:00Z'});
 reqs[3].resolve({items:[{capsule_id:'one',status:'queued',created:'2030-01-01T00:00:00Z'}]});
 await n;assert(nodes['#root'].innerHTML.includes('Existing memory'));
 const v=vm.runInContext("switchView('vault')",ctx);
 assert(nodes['#root'].innerHTML.includes('Existing memory'));
 reqs[4].resolve({capsules:[],server_time:'2030-01-01T00:00:00Z'});await v;
 assert(nodes['#root'].innerHTML.includes('Your story starts here.'));
 console.log('PASS: immediate tab repaint, parallel requests, stale navigation cancellation, cached vault, notifications rendered after data');
})().catch(e=>{console.error(e);process.exitCode=1})
