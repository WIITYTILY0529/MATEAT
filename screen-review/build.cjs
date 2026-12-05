const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = path.resolve(__dirname,'..','mateat/assets');
const commit = process.env.REVIEW_REVISION || 'local';
const readAsset = file => fs.readFileSync(path.join(source,file));
const stub = {querySelector:()=>null,querySelectorAll:()=>[],addEventListener(){},getBoundingClientRect:()=>({left:0,top:0,width:390,height:690})};
const escapeAttr = value=>String(value).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');
function previewElement(tag){
 const children=[],attributes={},style={};
 return {...stub,style,isConnected:true,setAttribute:(k,v)=>attributes[k]=v,append:child=>children.push(child),
  showModal(){this.open=true;},innerHTML:'',textContent:'',
  serialize(){const attrs={...attributes,class:this.className,id:this.id,open:this.open?'':undefined,style:Object.entries(style).map(([k,v])=>k+':'+v).join(';')};
   return '<'+tag+Object.entries(attrs).filter(([,v])=>v!==undefined).map(([k,v])=>' '+k+'="'+escapeAttr(v)+'"').join('')+'>'+this.innerHTML+escapeAttr(this.textContent)+children.map(c=>c.serialize()).join('')+'</'+tag+'>'; }
 };
}
const overlays=[];
stub.append=element=>overlays.push(element);
const recentList=previewElement('nav');
const newElement=tag=>{const el=previewElement(tag);if(tag==='dialog')el.querySelector=selector=>selector==='.recent-chat-list'?recentList:null;return el;};
const reviewStorage = new Map();
const localStorage = {getItem:key=>reviewStorage.get(key)||null,setItem:(key,value)=>reviewStorage.set(key,value)};
const ctx = vm.createContext({Blob,URL,localStorage,document:{...stub,body:stub,createElement:newElement,querySelector:selector=>selector==='#app'?stub:null},window:{SpeechRecognition:class{}},navigator:{userAgent:''},overlays,recentList,Audio:class{},I18N:{lang:'ko',t:s=>s,back:s=>s}});
const js=readAsset('app.js').toString('utf8');
const startup=js.indexOf("addEventListener('resize', fit);");
if(startup<0) throw Error('MATEAT boot marker changed');
vm.runInContext(js.slice(0,startup),ctx);
const cardsReady=vm.runInContext(`
(async()=>{
const profile={name:'미나',exp:'초보',time:'45분 이내',time_options:['45분 이내'],gender:'',age:'',household:'2인',diet:[],allergy:[],other:''};
const user={username:'review_demo',profile,preferred_foods:['한식'],disliked_ingredients:['오이'],cuisines:{한식:4}};
const recipes=['채소 계란말이','두부구이','토마토 파스타','감자전'].map((recipe_name,i)=>({recipe_id:'sample-'+i,recipe_name,category:['볶음','구이','면','전·부침'][i],cuisine:i===2?'양식':'한식',art:['계란','양파','소금'],recipe_summary:'냉장고 재료로 간단히 만드는 예시 요리예요.',ingredients:[{name:'계란',amount:'2개'},{name:'양파',amount:'½개'}],cooking_tools:[{name:'프라이팬'}],steps:[{text:'재료를 먹기 좋은 크기로 손질해요.',phase:'손질'},{text:'팬을 예열한 뒤 준비한 재료를 익혀요.',phase:'조리'}],time:{minutes:15,time_known:true},fridge:{present:2,covered:2,total:3,details:[]}}));
Object.assign(S,{cuisines:['한식','양식','중식','일식','기타'],items:[{name:'계란',amount:6,unit:'개'},{name:'양파',amount:2,unit:'개'}],browse:{total:4,recipes},chat:[{q:'계란으로 만들 수 있는 요리 추천해 줘',res:{answer:'채소 계란말이를 추천해요. 양파를 잘게 썰어 넣어 보세요.',cards:[],results:[]}}],book:recipes.map((r,i)=>({...r,saved_at:i===0?'2026-12-04':null,favorite:i>0})),history:[{...recipes[0],cook_count:2,last_cooked_at:'2026-12-04'}],selected:recipes[0],draftDesign:clone(DESIGN),add:'',cook:{r:recipes[0],step:0,prep:{},qa:[],used:{},done:{ingredients:[],logged_in:true},note:'',rating:0}});
const cards=[];
Object.assign(S.items[0],{storage_location:'fridge',use_by:'2026-12-10',created_at:'2026-12-04T09:00:00+09:00'});
Object.assign(S.items[1],{storage_location:'pantry',created_at:'2026-12-03T09:00:00+09:00'});
function add(id,name,group,screen,render,auth=false){
 S.cur=screen;
 cards.push({id,name,group,screen,auth,lang:I18N.lang,html:render()});
}
add('splash','시작 화면','시작·가입','S0',F.S0);
add('accounts','계정 선택','시작·가입','C1',F.C1,true);
add('login','다른 계정으로 로그인','시작·가입','L3',F.L3,true);
add('signup','회원가입','시작·가입','L2',F.L2,true);
S.user=user;S.setupDraft=setupFields({...profile,pref:user.preferred_foods,disliked:user.disliked_ingredients,cuisines:user.cuisines,avail:[]});
['요리 경험 설정','요리 취향 설정','식단·알레르기 설정','내 주방 설정','첫 설정 완료'].forEach((name,i)=>add('setup-'+(i+1),name,'시작·가입',i===4?'O5':'O1',()=>renderSetup(i+1,S.setupDraft,false),true));
for(const [id,name,group,screen] of [
 ['home','메인','탐색·채팅','A1'],['browse','레시피 탐색','탐색·채팅','A2'],['chat','채팅 답변','탐색·채팅','A3'],
 ['recipe','레시피 상세','요리','A5'],['cooking','단계별 조리','요리','A6'],['voice','보이스 메이트','요리','A7'],['complete','요리 완료','요리','A8'],
 ['fridge','내 냉장고','냉장고','B1'],['fridge-inside','냉장고 내부','냉장고','B2'],['ingredients','재료 추가','냉장고','B3'],['ingredient-custom','새 재료 직접 입력','냉장고','B4'],['fridge-design','냉장고 꾸미기','냉장고','B6'],
 ['cooked','요리 노트 · 만든 요리','나의 기록·설정','B7'],['profile','프로필','나의 기록·설정','C1'],['settings','프로필 설정','나의 기록·설정','C2'],['history','나의 기록','나의 기록·설정','C3']
])add(id,name,group,screen,F[screen]);
S.cook.end={cook_count:1};add('done','잘 먹겠습니다','요리','A8',F.A8);
S.bookTab='favorite';add('favorites','요리 노트 · 찜한 요리','나의 기록·설정','B7',F.B7);
const states='화면 상태', popups='팝업', english='영문';
const mainBrowse=S.browse, mainChat=S.chat, mainBook=S.book, mainHistory=S.history;
S.browse={total:0,recipes:[]};add('browse-empty','검색 결과 없음',states,'A2',F.A2);
S.browse=null;S.browseLoading=true;add('browse-loading','레시피 목록 불러오는 중',states,'A2',F.A2);
S.browseLoading=false;S.browseErr='목록을 불러오지 못했어요.';add('browse-error','레시피 목록 조회 오류',states,'A2',F.A2);S.browseErr=null;S.browse=mainBrowse;
S.chat=[];add('chat-new','새 채팅',states,'A3',F.A3);
S.chat=[{q:'계란 요리 추천해 줘',wait:true,progress:'레시피를 찾고 있어요'}];add('chat-loading','채팅 답변 기다리는 중',states,'A3',F.A3);
S.chat=[{q:'계란 요리 추천해 줘',err:'응답이 지연됐어요. 잠시 뒤 다시 보내 주세요.'}];add('chat-error','채팅 오류와 다시 보내기',states,'A3',F.A3);
const response={answer:'채소 계란말이를 추천해요.',results:[],cards:[{...recipes[0],open:true,timed_steps:[]}]};
S.chat=[{q:'계란 요리 추천해 줘',res:response}];add('recipe-card-open','채팅 조리 카드 펼침',states,'A3',F.A3);
S.chat=[{q:'냉장고에 계란 2개 추가해 줘',res:{answer:'계란 2개를 추가할까요?',results:[],cards:[],fridge_confirmation_id:'sample'}}];add('fridge-confirm','채팅에서 냉장고 변경 확인',states,'A3',F.A3);S.chat=mainChat;
S.sel='계란';add('fridge-edit','냉장고 재료 수량 편집',states,'B2',F.B2);S.sel=null;
S.fridgeList=true;add('fridge-list','냉장고 재료 목록',states,'B2',F.B2);S.fridgeList=false;
storePersonalRows('shopping',[
 {name:'두부',key:'두부',amount:250,unit:'g'},
 {name:'슈레드치즈 또는 모짜렐라치즈',amount:null,unit:null}
]);
S.cartSelected.add(0);S.cartSelected.add(1);
add('shopping-list','장바구니',states,'B8',F.B8);
S.cartPurchase=[...S.cartSelected];
add('shopping-purchase','장바구니 · 구매할 재료',states,'B9',F.B9);
S.cartReceipt={row:personalRows('shopping')[1]};
add('shopping-complete','장바구니 · 구매 완료',states,'B8',()=>F.B8()+'<dialog open class="cart-receipt-sheet">'+cartReceiptMarkup()+'</dialog>');
S.cartReceipt=null;
S.cartSelected.clear();S.cartPurchase=[];
storePersonalRows('meals',[
 {name:'채소 계란말이',date:'2026-12-05',slot:'dinner'},
 ...['lunch','dinner'].map(slot=>({name:'두부구이',date:'2026-12-12',slot})),
 ...['breakfast','lunch','dinner'].map(slot=>({name:'양배추찜',date:'2026-12-21',slot}))
]);
S.mealMonth='2026-12';
add('meals-calendar','식단 기록 · 달력',states,'C5',F.C5);
S.mealDay='2026-12-05';add('meals-selected','식단 기록 · 날짜 선택',states,'C5',F.C5);
S.mealDay=null;
S.target='int';add('fridge-inner-design','냉장고 꾸미기 · 안쪽',states,'B6',F.B6);S.target='ext';
S.bookTab='saved';S.book=null;add('book-loading','요리 노트 불러오는 중',states,'B7',F.B7);
S.book=[];add('book-empty','요리 노트 비어 있음',states,'B7',F.B7);S.book=mainBook;
S.user=null;add('book-login','요리 노트 로그인 필요',states,'B7',F.B7);
S.authErr='아이디 또는 비밀번호를 확인해 주세요.';add('login-error','로그인 오류',states,'L3',F.L3,true);S.authErr='';S.user=user;
S.history=[];add('history-empty','나의 기록 없음',states,'C3',F.C3);
S.history=null;S.historyErr='요리 기록을 불러오지 못했어요.';add('history-error','나의 기록 조회 오류',states,'C3',F.C3);S.historyErr=null;S.history=mainHistory;
S.cook.end=null;S.cook.err='저장에 실패했어요. 다시 시도해 주세요.';add('complete-error','요리 완료 저장 오류',states,'A8',F.A8);S.cook.err='';
S.hfAsk=true;add('voice-consent','보이스 메이트 마이크 사용 안내',states,'A7',F.A7);S.hfAsk=false;
api=async()=>({threads:[{id:'sample-chat',title:'계란 요리 추천',updated:Date.UTC(2026,11,4),turn_count:2}],has_more:false});
await showRecentChats();const recent=overlays.pop();recent.innerHTML=recent.innerHTML.replace(/<nav class="recent-chat-list"[\\s\\S]*?<\\/nav>/,'<nav class="recent-chat-list" aria-label="최근 대화 목록">'+recentList.innerHTML+'</nav>');
add('recent-chats','최근 채팅 목록',popups,'A1',()=>F.A1()+recent.serialize());
const estimated={...recipes[0],time:{time_known:false},time_estimate:{status:'estimated',cooking_minutes_min:15,cooking_minutes_max:25,waiting_details:[{label:'불림',minutes_min:10,minutes_max:10,time_basis:'source_explicit',evidence_text:'10분 동안 불려요.'}],time_basis:{cooking:{kind:'model_estimated',reason:'손질과 익히는 단계를 합산했어요.'}},assumptions:['재료는 2인분 기준이에요.']}};
S.selected=estimated;showTimeInfo(estimated);add('time-info','조리 시간 안내',popups,'A5',()=>F.A5()+overlays.pop().serialize());S.selected=recipes[0];
micNote('not-allowed');add('mic-permission','마이크 권한 안내',popups,'A7',()=>F.A7()+overlays.pop().serialize());
I18N.lang='en';
S.user=null;S.authChoice=null;add('accounts-en','계정 선택 · 영어',english,'C1',F.C1,true);
add('signup-en','회원가입 · 영어',english,'L2',F.L2,true);
S.user=user;
['Cooking experience','Cooking preferences','Diet and allergies','Kitchen setup','Setup complete'].forEach((name,i)=>add('setup-'+(i+1)+'-en',name+' · 영어',english,i===4?'O5':'O1',()=>renderSetup(i+1,S.setupDraft,false),true));
add('settings-en','프로필 설정 · 영어',english,'C2',F.C2);
return cards;
})()
`,ctx);
cardsReady.then(cards => {
 const review = __dirname;
 const read = file => fs.readFileSync(path.join(review,file),'utf8').replace(/^\uFEFF/,'');
 const logos = Object.fromEntries(['logo.png','logo_ivory.png'].map(name => [name,'data:image/png;base64,'+readAsset(name).toString('base64')]));
 const appCss = readAsset('app.css').toString('utf8')+'\ndialog[open]{z-index:2}body:has(dialog[open])::after{content:"";position:fixed;inset:0;background:#231a1366;pointer-events:none}dialog[open].recipe-time-dialog{position:fixed;inset:0;margin:auto;height:max-content}';
 const safeJson = data => JSON.stringify(data).replaceAll('<','\\u003c');
 const previews = Object.fromEntries(cards.map(({id,screen,auth,lang,html})=>[id,{screen,auth,lang,html}]));
 const metadata = cards.map(({html,auth,lang,...card})=>card);
 const renderer = `function previewHtml(id) {
  const {screen,auth,lang,html}=reviewPreviews[id];
  const content=html.replace(/src="[\/]?(logo(?:_ivory)?[.]png)"/g,(_,name)=>'src="'+reviewLogos[name]+'"');
  return '<!doctype html><html lang="'+lang+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+reviewAppCss+'</style><body><main id="app" class="phone'+(auth?' signup-screen':'')+'" data-screen="'+screen+'">'+content+'</main></body></html>';
 }`;
 const js = read('review.js')
  .replace("frame.src='screens/'+screen.id+'.html'",'frame.srcdoc=previewHtml(screen.id)')
  .replace("byId('large').src='screens/'+screen.id+'.html'", "byId('large').srcdoc=previewHtml(screen.id)");
 const script = 'window.reviewScreens='+safeJson(metadata)+';window.reviewCommit='+safeJson(commit)+';const reviewPreviews='+safeJson(previews)+';const reviewLogos='+safeJson(logos)+';const reviewAppCss='+safeJson(appCss)+';'+renderer+'\n'+js;
 const html = read('index.html')
  .replace('<link rel="stylesheet" href="review.css">','<style>'+read('review.css')+'</style>')
  .replace(/<script src="(?:screens|review)[.]js" defer><\/script>/g,'')
  .replace('src="screens/logo.png"','src="'+logos['logo.png']+'"')
  .replace('</html>',()=>'<script>'+script+'</script></html>');
 const output = process.argv[2] || 'mateat/assets/screen-review.html';
 fs.writeFileSync(output,html);
 console.log(cards.length+' screen previews at '+commit);
}).catch(error=>{console.error(error);process.exitCode=1;});
