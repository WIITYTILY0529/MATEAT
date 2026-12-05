const fs=require('fs'),vm=require('vm'),assert=require('assert');
const saved=new Map(),storage={getItem:key=>saved.get(key)||null,setItem(key,value){saved.set(key,value);}};
const element={style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},focus(){},close(){},querySelector(){return null},querySelectorAll(){return []}};
const handlers={};
const context={handlers,assert,console,Blob,URL,URLSearchParams,sessionStorage:storage,localStorage:storage,window:{},navigator:{},Audio:class{addEventListener(){}},document:{querySelector:()=>element,querySelectorAll:()=>[],addEventListener(type,fn){handlers[type]=fn;},documentElement:element},addEventListener(){},I18N:{lang:'ko',t:s=>s,back:s=>s},setTimeout(){},clearTimeout(){},clearInterval(){}};
vm.createContext(context);
context.crypto=require('crypto');
let source=fs.readFileSync('mateat/assets/app.js','utf8');source=source.replace(/addEventListener\('resize', fit\);[\s\S]*?(?=function updateSetupCuisine)/,'');
vm.runInContext(source,context);
vm.runInContext(`
S.user={username:'test',profile:{name:'미나',exp:'초보',time:'45분 이내',time_options:['45분 이내'],diet:[],allergy:[]},preferred_foods:[],disliked_ingredients:[],cuisines:{},onboarding:{step:1,draft:{}}};
S.setupDraft=setupFields({...S.user.profile,pref:[],avail:[]});
for(const lang of ['ko','en']){I18N.lang=lang;const html=F.C2();if(!html.includes('sp langb setup-language'))throw Error('language button');if(!html.includes('45분 이내'))throw Error('custom time');if(html.includes('Optional · Select all that apply'))throw Error('settings hints');for(let step=1;step<=5;step++)renderSetup(step,S.setupDraft,false);F.A1();F.C1();}
if(setupPayload().time!=='45분 이내')throw Error('custom time lost');
I18N.lang='ko';S.setupDraft.pref=['파스타'];S.setupDraft.time_options=['45분 이내'];S.setupDraft.time='45분 이내';
S.cuisines=['한식','양식'];
const settings=F.C2();
assert(!settings.includes('data-go="C4"'));
for(const key of ['gender','age','household'])assert(settings.includes('data-single="'+key+'"'));
assert(settings.includes('data-custom="disliked"'));
assert(settings.includes('data-setup-cuisine="한식"'));
assert.equal((settings.match(/id="setup-name"/g)||[]).length,1);

assert(settings.includes('1시간 이내'));
assert(settings.includes('profile-cuisine-grid'));
assert(settings.includes('type="number" min="0" max="5" step="1"'));
assert(!settings.includes('<select'));
assert(!settings.includes('setup-time-open'));
assert(settings.includes('data-act="setup-time-add"'));
assert(settings.indexOf('id="setup-custom-minutes"')<settings.indexOf('data-act="setup-time-add"'));
assert(settings.includes('상관 없음'));
assert(settings.indexOf('id="setup-name"')<settings.indexOf('data-single="gender"'));
assert(settings.indexOf('data-single="gender"')<settings.indexOf('data-single="exp"'));
assert(settings.indexOf('data-single="gender" data-value="남성"')<settings.indexOf('data-single="gender" data-value="여성"'));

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


S.selected={recipe_id:'layout-test',recipe_name:'화면 간격 확인',category:'밥',art:['쌀'],ingredients:[],steps:[{text:'밥을 준비해 주세요.'}],time:{minutes:5,time_known:true},fridge:{covered:0,total:1},diet:{status:'ok'}};
S.cook={r:S.selected,step:0,prep:{},qa:[],used:{},done:{ingredients:[],logged_in:true},note:'',rating:0};
S.draftDesign=clone(DESIGN);S.book=[];S.history=[];
for(const id of ['A1','A2','A3','A5','A6','A7','A8','B1','B2','B3','B4','B6','B7','C1','C2','C3']){S.cur=id;assert(F[id]().length>0,id);}
S.items=[{name:'계란',amount:2,unit:'개'}];
S.sel='계란';
const fridgeEdit=F.B2();
assert(fridgeEdit.indexOf('class="fridge"')<fridgeEdit.indexOf('data-form="editItem"'));
assert(fridgeEdit.includes('aria-expanded="true"'));
assert(!fridgeEdit.includes('data-act="customize"'));
assert(fridgeEdit.includes('aria-label="목록 보기"'));
A.toggleFridgeView();
const listedFridge=F.B2();
assert(listedFridge.includes('aria-label="선반 보기"'));
assert(listedFridge.includes('data-name="계란"'));
assert(listedFridge.includes('2개'));
assert(listedFridge.indexOf('class="fridge-list"')<listedFridge.indexOf('data-form="editItem"'));
S.items=[
  {name:'오이',amount:2,unit:'개',storage_location:'fridge',use_by:'2026-12-08',created_at:'2026-12-04T00:00:00Z'},
  {name:'양파',amount:1,unit:'개',use_by:'2026-12-05',created_at:'2026-12-03T00:00:00Z'},
  {name:'대파',amount:1,unit:'개'},
  ...S.items
];
S.fridgeOrder='expiry';
const byExpiry=F.B2();
assert(byExpiry.includes('2026-12-08')&&byExpiry.includes('기한 미등록'));
assert(!byExpiry.includes('stock-location')&&!byExpiry.includes('storage-location'));
assert(byExpiry.includes('3종')&&byExpiry.includes('<details class="fridge-empty">'));
assert(byExpiry.indexOf('data-name="양파"')<byExpiry.indexOf('data-name="오이"'));
assert(byExpiry.indexOf('data-name="대파"')>byExpiry.indexOf('data-name="오이"'));
S.fridgeOrder='recent';
assert(F.B2().indexOf('data-name="오이"')<F.B2().indexOf('data-name="양파"'));
A.toggleFridgeView();
const shelvesOnly=F.B2();
assert(shelvesOnly.includes('class="fridge"'));
assert(shelvesOnly.includes('data-name="오이"')&&shelvesOnly.includes('class="am2">2개'));
assert(!shelvesOnly.includes('class="stock-location"')&&!shelvesOnly.includes('class="stock-expiry'));
A.unsel();
assert(!F.B2().includes('data-form="editItem"'));
assert(F.B2().includes('data-act="customize"'));
S.cook.end={cook_count:1};assert(F.A8().includes('잘 먹겠습니다!'));
assert(F.A8().includes('data-form="mealLog"'));
assert.equal(daysUntil('2026-12-07','2026-12-05'),2);
assert.equal(daysUntil('2026-12-05','2026-12-05'),0);
assert.equal(daysUntil(null,'2026-12-05'),null);
const originalSelected=S.selected;
S.selected={...originalSelected,servings:{min:2,max:2},planServings:4,ingredients:[
  {name:'두부',stock_key:'두부',measure:{amount_value:200,unit:'g'},stock:[{amount:0.15,unit:'kg'}]},
  {name:'대파',stock_key:'대파',amount:'적당량',state:'missing'}
]};
assert.equal(ingredientPlan(S.selected)[0].amount,'400g');
assert.equal(ingredientPlan(S.selected)[0].missing.amount,250);
assert.equal(ingredientPlan(S.selected)[1].amount,'적당량');
const realToast=toast;toast=()=>{};
A.shopAdd({index:'0'});A.shopAdd({index:'0'});
assert.equal(personalRows('shopping')[0].amount,500);
const cart=F.B8();
assert(cart.includes('shopping.naver.com')&&cart.includes('>구매</a>')&&cart.includes('>삭제</button>'));
assert(cart.indexOf('>구매</a>')<cart.indexOf('>삭제</button>'));
const cartFooter=cart.slice(cart.indexOf('cart-bulk-actions'));
assert(cartFooter.includes('disabled>일괄 구매')&&cartFooter.includes('disabled>삭제')&&cartFooter.includes('disabled>완료'));
S.shoppingProducts=[{ingredient:'두부',name:'상품 표시 검사',capacity:'300 g',price:'3,000원',url:'https://example.com/',image:'https://example.com/food.jpg'}];
assert(F.B8().includes('300 g · 3,000원'));
assert(F.B8().includes('href="https://example.com/"'));
for (const from of ['B1','B2','C1']) {
  assert(F[from]().includes('data-act="openShopping" data-from="'+from+'"'));
  A.openShopping({from});
  assert.equal(S.cur,'B8');
  assert(F.B8().includes('data-go="'+from+'"'));
}
const cheese='슈레드치즈 또는 모짜렐라치즈';
storePersonalRows('shopping',[...personalRows('shopping'),{name:cheese,amount:null,unit:null}]);
assert(F.B8().includes('일괄 구매')&&F.B8().includes('data-cart-index="1"'));
A.cartBuy({index:'1'});
assert(F.B9().includes('query='+encodeURIComponent('슈레드치즈')));
assert(F.B9().includes('query='+encodeURIComponent('모짜렐라치즈')));
assert(!F.B9().includes(encodeURIComponent(cheese)));
go('B8');
handlers.change({target:{dataset:{cartIndex:'1'},checked:true}});
A.cartBuy({});
assert.equal(S.cur,'B9');
assert(!F.B9().includes('두부'));
go('B8');
handlers.change({target:{id:'cart-select-all',dataset:{},checked:true}});
assert.equal(S.cartSelected.size,2);
A.shopRemove({index:'0'});
assert(S.cartSelected.has(0)&&!S.cartSelected.has(1));
A.cartBuy({});
assert(F.B9().includes(cheese)&&!F.B9().includes('두부'));
toast=realToast;S.selected=originalSelected;
storePersonalRows('meals',[
  {date:'2026-12-05',slot:'dinner',name:'두부구이'},
  {date:'2026-12-06',slot:'lunch',name:'감자전'},
  {date:'2026-12-06',slot:'dinner',name:'파스타'},
  ...['breakfast','lunch','dinner','snack'].map(slot=>({date:'2026-12-08',slot,name:'샐러드'}))
]);
S.mealMonth='2026-12';
assert(F.C1().includes('data-act="openMeals" data-from="C1"><span>식단 기록</span>'));
A.openMeals({from:'C1'});
assert.equal(S.cur,'C5');
assert(F.C5().includes('data-go="C1"'));
const mealCalendar=F.C5();
assert(mealCalendar.includes('data-date="2026-12-05" aria-pressed="false" data-meal-level="1" aria-label="2026-12-05 · 식단 1건">5</button>'));
assert(mealCalendar.includes('data-date="2026-12-06" aria-pressed="false" data-meal-level="2"'));
assert(mealCalendar.includes('data-date="2026-12-07" aria-pressed="false" data-meal-level="0"'));
assert(mealCalendar.includes('data-date="2026-12-08" aria-pressed="false" data-meal-level="3"'));
assert(!F.C5().includes('data-act="mealView"'));
A.mealDay({date:'2026-12-05'});
const oneDay=F.C5();
assert(oneDay.indexOf('class="meal-calendar"')<oneDay.indexOf('class="meal-day-details"'));
assert(oneDay.includes('data-date="2026-12-05" aria-pressed="true"'));
assert(oneDay.includes('두부구이')&&!oneDay.includes('감자전'));
assert(oneDay.includes('<dt>저녁</dt><dd>1</dd>'));
A.mealDay({date:'2026-12-07'});
assert(F.C5().includes('이날 식단 기록이 없어요.'));
assert(F.C5().includes('<dt>저녁</dt><dd>0</dd>'));
A.mealMonth({d:'1'});
assert.equal(S.mealMonth,'2027-01');
assert.equal(S.mealDay,null);
assert(F.C5().includes('data-date="2027-01-01"'));
A.mealMonth({d:'-1'});
assert.equal(S.mealMonth,'2026-12');
assert(stepIngredients({...S.cook.r,ingredients:[{name:'계란'}]}, {text:'계란 2개를 익힌다.',ingredient_indexes:[0]}).includes('2개'));
assert(F.A7().indexOf('id="voice-step-text"')<F.A7().indexOf('class="dock voice-controls"'));
I18N.lang='en';I18N.cachedEnglish=text=>({'요리 소개':'An easy recipe.'})[text]||null;
const englishCard=recipeListCard({...S.selected,english_title:'Layout Test'},'A2');
assert(englishCard.includes('Layout Test'));assert(!englishCard.includes('화면 간격 확인'));
assert(recipeListCard(S.selected,'A2').includes('Translating title…'));
S.selected.previewEnglishTitle='Layout Test';
S.selected.recipe_summary='번역되지 않은 소개';
assert(F.A5().includes('Waiting for translation…'));
assert(!F.A5().includes('번역되지 않은 소개'));
S.selected.previewTranslationDone=true;
assert(F.A5().includes('Translation unavailable'));
assert(!F.A5().includes('번역되지 않은 소개'));
S.selected.recipe_summary='요리 소개';
assert(F.A5().includes('Layout Test'));
assert(F.A5().includes('An easy recipe.'));
assert(!F.A5().includes('Translation unavailable'));
assert(F.A5().includes('data-act="startCook"'));
assert(!F.A5().includes('Preparing English instructions'));
S.cook.waitForEnglish=true;
assert(F.A6().includes('Preparing English instructions'));
assert(!F.A6().includes('밥을 준비해 주세요.'));
S.cook.showOriginal=true;
assert(F.A6().includes('lang="ko" translate="no"'));
assert(F.A6().includes('밥을 준비해 주세요.'));
S.cook.showOriginal=false;
S.selected.englishContent='ready';
assert(F.A6().includes('class="cur"'));
assert.equal(waitLabel({type:'cooling',label:'한 김 식히기'}),'Cooling');
I18N.lang='ko';
assert.equal(waitLabel({type:'cooling',label:'한 김 식히기'}),'한 김 식히기');
console.log('Main, browse, chat, recipe, cooking, completion, fridge, notes and profile templates rendered.');
S.user=null;S.authChoice=null;
const signedOut=F.C1();
assert(!signedOut.includes('data-form="login"')&&!signedOut.includes('내 계정으로 로그인'));
assert(signedOut.indexOf('data-act="pick-demo"')<signedOut.indexOf('다른 계정으로 로그인'));
assert(signedOut.indexOf('data-go="L2"')<signedOut.indexOf('class="btn pri"'));
A['pick-demo']();
assert(F.C1().includes('data-act="start-demo"')&&!F.C1().includes('data-form="login"'));
A['pick-demo']();
A['pick-account']({user:'saved_account'});
assert.equal(S.cur,'L3');
assert(F.L3().includes('data-form="login"')&&F.L3().includes('value="saved_account"'));
go('C1');
A['pick-account']({});
assert.equal(S.cur,'L3');
assert.equal(S.authName,'');
assert(F.L3().includes('data-go="C1"'));
assert(F.L2().includes('data-form="signup"'));
console.log('Profile settings, 5 setup stages, AEO, signed-out login/signup templates rendered in both languages.');
`,context);

vm.runInContext(`(async()=>{
 S.user={disliked_ingredients:['기존재료'],cuisines:{'한식':1}};
 S.setupDraft=setupFields({name:'미나',exp:'초보',pref:['파스타'],disliked:['오이','생강'],cuisines:{'한식':5,'양식':2},gender:'여성',age:'30대',household:'2인',diet:[],allergy:[],time:'60분 이내'});
 S.cuisines=['한식','양식'];
 const scoreInput={id:'',dataset:{setupCuisine:'한식'},value:'0',setCustomValidity(message){this.error=message;}};handlers.change({target:scoreInput});assert(!('한식' in S.setupDraft.cuisines));
 scoreInput.value='5';handlers.change({target:scoreInput});assert.equal(S.setupDraft.cuisines['한식'],5);
 for(const invalid of ['6','-1','2.5','abc']){scoreInput.value=invalid;handlers.input({target:scoreInput});assert(scoreInput.error);assert.equal(S.setupDraft.cuisines['한식'],5);}
 scoreInput.value='4';handlers.input({target:scoreInput});assert.equal(scoreInput.error,'');assert.equal(S.setupDraft.cuisines['한식'],4);
 scoreInput.value='5';handlers.change({target:scoreInput});

 editSetup('setup-single',{single:'gender',value:'여성'});assert.equal(S.setupDraft.gender,'');
 editSetup('setup-single',{single:'gender',value:'여성'});
 let captured;api=async(path,data)=>{assert.equal(path,'/api/profile');captured=data;return {};};applyAccount=()=>{};go=()=>{};
 await A['settings-save']();
 assert(captured);assert.deepEqual(captured.disliked_ingredients,['오이','생강']);assert.deepEqual(captured.cuisines,{'한식':5,'양식':2});
 assert.equal(captured.profile.gender,'여성');assert.equal(captured.profile.age,'30대');assert.equal(captured.profile.household,'2인');assert.equal(captured.profile.time,'60분 이내');
 assert(!('disliked' in captured.profile));assert(!('cuisines' in captured.profile));
 console.log('Unified settings save includes disliked ingredients, cuisine scores and demographics.');
 api=async()=>({ingredients:[],book:null});const renderStates=[];render=()=>renderStates.push(S.busy);go=id=>{S.cur=id;render();};
 await finish();assert.equal(S.cur,'A8');assert.equal(S.busy,false);assert.equal(renderStates.at(-1),false);
 console.log('Cooking completion controls render again after busy state clears.');

 storePersonalRows('shopping',[
   {name:'슈레드치즈 또는 모짜렐라치즈',amount:100,unit:'g'},
   {name:'감자',amount:1,unit:'개'}
 ]);
 S.cur='B8';
 openCartReceiptSheet=()=>{};
 A.cartComplete({index:'0'});
 assert.equal(S.cur,'B8');
 assert(cartReceiptMarkup().includes('재료 선택')&&cartReceiptMarkup().includes('냉장고에 추가'));
 let request;
 const fields={elements:{ingredient:{value:'모짜렐라치즈'},amount:{valueAsNumber:200},unit:{value:'g'}}};
 api=async(path,data)=>{
   if (path==='/api/fridge?purchase=1') return {revision:5};
   assert.equal(path,'/api/fridge');
   assert.equal(data.name,'모짜렐라치즈');
   assert.equal(data.amount,200);
   if (!request) {request=data;throw Error('응답 연결이 끊겼어요.');}
   assert.deepEqual(data,request);
   return {items:[{name:data.name,amount:200,unit:'g'}]};
 };
 await saveCartReceipt(fields);
 assert.equal(personalRows('shopping').length,2);
 assert.equal(personalRows('shopping')[0].purchaseRequest.request_id,request.request_id);
 S.cartReceipt=null;
 S.cur='B9';S.cartPurchase=[0,1];
 A.cartComplete({index:'0'});
 await saveCartReceipt(fields);
 assert.equal(S.cur,'B9');
 assert.equal(S.cartReceipt,null);
 assert(F.B9().includes('감자')&&!F.B9().includes('모짜렐라치즈'));
 assert.equal(S.items[0].name,'모짜렐라치즈');
 assert.equal(personalRows('shopping').length,1);
 assert.equal(personalRows('shopping')[0].name,'감자');

 storePersonalRows('shopping',[{name:'감자',amount:1,unit:'개'},{name:'양파',amount:2,unit:'개'},{name:'두부',amount:1,unit:'팩'}]);
 S.cur='B8';S.cartSelected=new Set([0,2]);
 A.shopRemove({});
 assert.deepEqual(personalRows('shopping').map(row=>row.name),['양파']);
 storePersonalRows('shopping',[...personalRows('shopping'),{name:'두부',amount:1,unit:'팩'},{name:'감자',amount:1,unit:'개'}]);
 S.cartSelected=new Set([0,1]);A.cartComplete({});
 const confirmed=[];
 api=async(path,data)=>{
   if (path==='/api/fridge?purchase=1') return {revision:confirmed.length};
   confirmed.push(data.name);
   return {items:[]};
 };
 const formFor=(name,amount,unit)=>({elements:{ingredient:{value:name},amount:{valueAsNumber:amount},unit:{value:unit}}});
 assert.equal(S.cartReceipt.name,'양파');
 await saveCartReceipt(formFor('양파',2,'개'));
 assert.equal(S.cartReceipt.name,'두부');
 assert(S.cartReceipt.refreshOnClose);
 await saveCartReceipt(formFor('두부',1,'팩'));
 assert.equal(S.cartReceipt,null);
 assert.equal(S.cur,'B8');
 assert.deepEqual(confirmed,['양파','두부']);
 assert.deepEqual(personalRows('shopping').map(row=>row.name),['감자']);

})()`,context).catch(error=>{console.error(error);process.exitCode=1;});
