const fs=require('fs'),vm=require('vm'),assert=require('assert');
const storage={getItem:()=>null,setItem(){}};
const element={style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},querySelector(){return null},querySelectorAll(){return []}};
const context={assert,console,Blob,URL,URLSearchParams,sessionStorage:storage,localStorage:storage,window:{},navigator:{},Audio:class{addEventListener(){}},document:{querySelector:()=>element,querySelectorAll:()=>[],addEventListener(){},documentElement:element},addEventListener(){},I18N:{lang:'ko',t:s=>s,back:s=>s},setTimeout(){},clearTimeout(){}};
vm.createContext(context);
let source=fs.readFileSync('mateat/assets/app.js','utf8');source=source.replace(/addEventListener\('resize', fit\);[\s\S]*?(?=function previewCustomTime)/,'');
vm.runInContext(source,context);
vm.runInContext(`
S.user={username:'test',profile:{name:'미나',exp:'초보',time:'45분 이내',time_options:['45분 이내'],diet:[],allergy:[]},preferred_foods:[],disliked_ingredients:[],cuisines:{},onboarding:{step:1,draft:{}}};
S.setupDraft=setupFields({...S.user.profile,pref:[],avail:[]});
for(const lang of ['ko','en']){I18N.lang=lang;const html=F.C2();if(!html.includes('sp langb setup-language'))throw Error('language button');if(!html.includes('45분 이내'))throw Error('custom time');if(html.includes('Optional · Select all that apply'))throw Error('settings hints');for(let step=1;step<=5;step++)renderSetup(step,S.setupDraft,false);F.A1();F.C1();}
if(setupPayload().time!=='45분 이내')throw Error('custom time lost');
I18N.lang='ko';S.setupDraft.pref=['파스타'];S.setupDraft.time_options=['45분 이내'];S.setupDraft.time='45분 이내';
const settings=F.C2();
assert(settings.includes('1시간 이내'));
assert(!settings.includes('<path d="<path'));
assert(settings.includes('<path d="M6 6l12 12M18 6L6 18"'));
assert(!settings.includes('data-value="Vegan"'));
S.setupDraft.diet=['Vegan'];assert(F.C2().includes('data-value="Vegan"'));assert(setupPayload().diet.includes('비건'));S.setupDraft.diet=[];

assert(!settings.includes('data-custom="avail"'));
assert(settings.includes('data-remove="pref" data-value="파스타"'));
assert(settings.includes('data-remove="time" data-value="45분 이내"'));
assert(!settings.includes('data-remove="pref" data-value="Korean food"'));
render=()=>{};
editSetup('setup-remove',{remove:'pref',value:'파스타'});assert.equal(S.setupDraft.pref.length,0);
editSetup('setup-remove',{remove:'time',value:'45분 이내'});assert.equal(S.setupDraft.time,'');assert.equal(S.setupDraft.time_options.length,0);
S.setupDraft.pref=['Korean food'];editSetup('setup-remove',{remove:'pref',value:'Korean food'});assert.equal(S.setupDraft.pref.length,1);
S.setupDraft.time='60 min or less';assert.equal(setupPayload().time,'60분 이내');

S.user=null;F.C1();F.L2();
console.log('Profile settings, 5 setup stages, AEO, signed-out login/signup templates rendered in both languages.');
`,context);
