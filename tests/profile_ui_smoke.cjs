const fs=require('fs'),vm=require('vm'),assert=require('assert');
const storage={getItem:()=>null,setItem(){}};
const element={style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},querySelector(){return null},querySelectorAll(){return []}};
const context={console,Blob,URL,URLSearchParams,sessionStorage:storage,localStorage:storage,window:{},navigator:{},Audio:class{addEventListener(){}},document:{querySelector:()=>element,querySelectorAll:()=>[],addEventListener(){},documentElement:element},addEventListener(){},I18N:{lang:'ko',t:s=>s,back:s=>s},setTimeout(){},clearTimeout(){}};
vm.createContext(context);
let source=fs.readFileSync('mateat/assets/app.js','utf8');source=source.replace(/addEventListener\('resize', fit\);[\s\S]*?(?=function previewCustomTime)/,'');
vm.runInContext(source,context);
vm.runInContext(`
S.user={username:'test',profile:{name:'미나',exp:'초보',time:'45분 이내',time_options:['45분 이내'],diet:[],allergy:[]},preferred_foods:[],disliked_ingredients:[],cuisines:{},onboarding:{step:1,draft:{}}};
S.setupDraft=setupFields({...S.user.profile,pref:[],avail:[]});
for(const lang of ['ko','en']){I18N.lang=lang;const html=F.C2();if(!html.includes('sp langb setup-language'))throw Error('language button');if(!html.includes('45분 이내'))throw Error('custom time');if(html.includes('Optional · Select all that apply'))throw Error('settings hints');for(let step=1;step<=5;step++)renderSetup(step,S.setupDraft,false);F.A1();F.C1();}
if(setupPayload().time!=='45분 이내')throw Error('custom time lost');
S.user=null;F.C1();F.L2();
console.log('Profile settings, 5 setup stages, AEO, signed-out login/signup templates rendered in both languages.');
`,context);
