/* MATEat 앱: 프로토타입(MATEat_Prototype_Stage)의 19개 화면을 실제 동작하는 한 화면 앱으로 구현합니다.
   학교 계정별 서버 상태를 사용하며 버튼과 대화는 공통 에이전트를 실행합니다. 브라우저의 이전 자료는 확인 후 가져옵니다. */
'use strict';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s ?? '').replace(/\s+/g, '').toLowerCase();
const today = () => { const d = new Date(); return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`; };
const dateLabel = value => {
  if (!value) return '이전 자료 · 시각 미확인';
  const date = new Date(value); if (!Number.isFinite(date.getTime())) return '시각 미확인';
  return new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).format(date);
};
const LOGO = '/logo.png';

/* ---------- icons (from the prototype) ---------- */
const svg = (p, s = 20) => `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const P = {search:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',menu:'<path d="M4 7h16M4 12h16M4 17h16"/>',back:'<path d="M15 5l-7 7 7 7"/>',chev:'<path d="M9 5l7 7-7 7"/>',down:'<path d="M5 9l7 7 7-7"/>',aeo:'<path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z"/>',fridge:'<rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M6 10h12M9 6v1.5M9 13v3"/>',book:'<path d="M5 4h10a3 3 0 013 3v13H8a3 3 0 01-3-3z"/><path d="M5 17a3 3 0 013-3h10"/>',user:'<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',send:'<path d="M5 12h14M13 6l6 6-6 6"/>',check:'<path d="M5 12.5l4.5 4.5L19 7.5"/>',plus:'<path d="M12 5v14M5 12h14"/>',mic:'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/>',pause:'<path d="M8 5v14M16 5v14"/>',replay:'<path d="M4 12a8 8 0 108-8H8M8 4L5 7l3 3"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',x:'<path d="M6 6l12 12M18 6L6 18"/>',srcb:'<path d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"/>',ext:'<path d="M14 4h6v6M10 14L20 4M19 13v6a1 1 0 01-1 1H5a1 1 0 01-1-1V6a1 1 0 011-1h6"/>',newc:'<path d="M12 5v14M5 12h14"/>'};
const STAR = '<svg viewBox="0 0 24 24" width="36" height="36" aria-hidden="true"><path d="M12 2.8l2.8 6 6.5.8-4.8 4.5 1.3 6.5L12 17.4 6.2 20.6l1.3-6.5L2.7 9.6l6.5-.8z"/></svg>';

/* ---------- ingredient vocabulary (Korean) ---------- */
const ICON = {밥:'🍚',쌀:'🍚',계란:'🥚',달걀:'🥚',김치:'🌶️',고추:'🌶️',양파:'🧅',대파:'🌿',쪽파:'🌿',파:'🌿',마늘:'🧄',당근:'🥕',감자:'🥔',토마토:'🍅',오이:'🥒',양배추:'🥬',배추:'🥬',상추:'🥬',시금치:'🥬',브로콜리:'🥦',버섯:'🍄',옥수수:'🌽',가지:'🍆',피망:'🫑',파프리카:'🫑',애호박:'🥒',호박잎:'🍃',숙주:'🌱',콩나물:'🌱',두부:'🍱',돼지고기:'🥓',소고기:'🥩',닭고기:'🍗',닭:'🍗',오리고기:'🍗',스팸:'🥫',햄:'🍖',소시지:'🌭',베이컨:'🥓',새우:'🍤',오징어:'🦑',참치:'🐟',연어:'🐟',명란:'🍣',어묵:'🍢',조개:'🦪',우유:'🥛',치즈:'🧀',버터:'🧈',요거트:'🥛',생크림:'🥛',식빵:'🍞',빵:'🍞',라면:'🍜',소면:'🍜',당면:'🍜',면:'🍜',떡:'🍡',간장:'🫙',고추장:'🫙',된장:'🫙',쌈장:'🍯',참기름:'🍶',식용유:'🫗',올리브오일:'🫒',설탕:'🧂',소금:'🧂',고춧가루:'🌶️',꿀:'🍯',땅콩버터:'🥜',사과:'🍎',복숭아:'🍑',오렌지:'🍊',귤:'🍊',포도:'🍇',레몬:'🍋',블루베리:'🫐',딸기:'🍓',바나나:'🍌',배:'🍐',김:'🍙'};
const ICON_KEYS = Object.keys(ICON).sort((a, b) => b.length - a.length);
const icoFor = name => { const n = norm(name); const k = ICON_KEYS.find(k => n.includes(k)); return k ? ICON[k] : '🍽️'; };
const CATS = {
  '과일': ['사과','복숭아','오렌지','귤','포도','레몬','블루베리','딸기','바나나','배'],
  '채소': ['당근','양배추','브로콜리','양파','감자','토마토','오이','옥수수','마늘','버섯','파프리카','가지','대파','애호박'],
  '육류': ['소고기','돼지고기','닭고기','소시지','스팸','햄','베이컨','오리고기'],
  '유제품·계란': ['우유','치즈','요거트','버터','계란','생크림'],
  '해산물': ['새우','연어','오징어','참치','명란젓','어묵','조개'],
  '곡물·면': ['밥','라면','식빵','떡','소면','당면'],
  '양념': ['간장','고추장','된장','참기름','식용유','설탕','소금','고춧가루','다진 마늘','올리브오일'],
};
const SYN = { 달걀: '계란', 계란프라이: '계란', 흰쌀밥: '밥', 쌀밥: '밥', 다진마늘: '마늘' };
const canon = s => { const n = norm(s); return SYN[n] || n; };

/* ---------- profile model ---------- */
const PRESET = { tools: [], diet: ['채식','비건','페스코','저탄수'], allergy: ['견과류','유제품','계란','해산물','글루텐'], pref: ['한식','건강식','빠른 요리','가성비','매운 요리','한 팬 요리'], avail: ['밥','계란','김치','두부','양파','스팸'] };
const EXP = ['초보','중급','고급'], TIMES = ['상관없음','15분 이내','30분 이내'];
const DEF_PROFILE = { tools: [], name: '메이트', exp: '초보', pref: ['한식','빠른 요리'], diet: [], allergy: [], avail: [], time: '상관없음', other: '', saved: false };
const KW = {
  meat: ['고기','돼지','소고기','닭','삼겹','목살','앞다리','베이컨','햄','스팸','소시지','차돌','우삼겹','불고기','다짐육','갈비','오리'],
  sea: ['새우','오징어','명란','참치','어묵','조개','홍합','꽃게','게살','생선','멸치','액젓','굴','연어','고등어','문어','주꾸미','낙지'],
  egg: ['계란','달걀','노른자','흰자','메추리알'], dairy: ['우유','치즈','버터','생크림','요거트','크림','연유'],
  nut: ['땅콩','호두','아몬드','잣','견과','캐슈'], gluten: ['밀가루','빵','면','부침가루','튀김가루','파스타','라면','국수','우동','소면','빵가루','식빵'],
  carb: ['밥','면','빵','떡','밀가루','설탕','감자','당면'], spicy: ['고추장','고춧가루','김치','청양','고추'],
};
const ALLERGY_KW = { 견과류: KW.nut, 유제품: KW.dairy, 계란: KW.egg, 해산물: KW.sea, 글루텐: KW.gluten };

/* ---------- fridge design ---------- */
const SWATCH = [['크림','#efe7cf','#d9cc9f'],['아이보리','#f7f1e5','#e2d5bc'],['세이지','#d3dfc4','#a4b792'],['올리브','#d6d6a6','#a9a96c'],['피치','#f9dcc2','#eebc92'],['핑크','#f3d4d0','#dba5a1'],['레드','#e84138','#b92f28'],['토프','#d3c8ba','#a99b89']];
const PATS = [['solid','단색'],['stripes','줄무늬'],['dots','물방울'],['stars','별']];
const patCss = (base, ink, p) => { const i = ink.replace('#', '%23');
  if (p === 'stripes') return `repeating-linear-gradient(90deg,${base} 0 14px,${ink} 14px 28px)`;
  if (p === 'dots') return `radial-gradient(circle,${ink} 4.5px,transparent 5.5px) 0 0/26px 26px,${base}`;
  if (p === 'stars') return `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='30' height='30'%3E%3Cpolygon points='15,4 17.6,11 25,11.3 19.2,16 21.2,23.2 15,19 8.8,23.2 10.8,16 5,11.3 12.4,11' fill='${i}'/%3E%3C/svg%3E") 0 0/30px 30px,${base}`;
  return base; };
const DEF_FRIDGE = [['쌈장','참기름','땅콩버터','버터'],['요거트','계란','스팸','식빵'],['김치','양배추','브로콜리'],['당근','밥']];

/* ---------- state ---------- */
const STORE = 'mateat.app.v1';
const S = {
  cur: 'S0', connected: false, authError: '', token: '', server: null, workspaceVersion: 0, options: { ingredients: [], tools: [] }, stock: {}, aliases: {}, keys: {}, fridgeOn: false, fridge: [[],[],[],[]], fridgeSample: false,
  ext: { c: 0, p: 'solid' }, int: { c: 1, p: 'solid' }, target: 'ext',
  profile: JSON.parse(JSON.stringify(DEF_PROFILE)), draft: null,
  searches: [], cooked: [], book: [],
  chat: [], recipes: null, recipesErr: null, status: null,
  selected: null, from: 'A3', cook: null, rating: 0, cat: '채소', sel: null, banner: null, newItem: null,
  quick: [], popOpen: false, histTab: 'search', voice: { paused: false, speaking: false },
};
const PERSIST = ['fridgeOn','fridge','fridgeSample','ext','int','profile','searches','cooked','book'];
function load() { try { const d = JSON.parse(localStorage.getItem(STORE) || '{}'); PERSIST.forEach(k => { if (d[k] !== undefined) S[k] = d[k]; }); } catch { /* 저장소를 못 쓰면 기본값 */ } }
function save() { queueWorkspace(); }

/* ---------- recipe helpers ---------- */
const ingName = i => i ? (i.normalized_name || i.name || '') : '';
const timeText = r => r && r.time && r.time.total_minutes != null ? `${r.time.total_minutes}분` : '시간 정보 없음';
const minutes = r => r && r.time && typeof r.time.total_minutes === 'number' ? r.time.total_minutes : null;
const servText = r => { const s = (r && r.servings) || {}; return s.min == null ? '' : s.max != null && s.max !== s.min ? `${s.min}~${s.max}인분` : `${s.min}인분`; };
const diffOf = r => { const d = r && r.difficulty && r.difficulty.normalized; if (!d) return null; return /하|쉬|easy|초/.test(d) ? ['easy', d === 'easy' ? '쉬움' : d] : ['medium', d]; };
const hay = r => [r.recipe_name, ...(r.ingredients || []).map(i => `${i.name} ${i.normalized_name || ''}`)].join(' ');
const hasAny = (text, words) => words.some(w => text.includes(w));
function fridgeSet() { return new Set(S.fridge.flat().map(canon)); }
function inFridge(item, fs = fridgeSet()) {
  if (item?.ingredient_id) return Object.values(S.keys).includes(item.ingredient_id);
  const n = canon(ingName(item)), raw = canon(item && item.name);
  if (fs.has(n) || fs.has(raw)) return true;
  for (const f of fs) if (f.length >= 2 && (n.includes(f) || raw.includes(f))) return true;
  return false;
}
function fridgeMatch(r) { const fs = fridgeSet(), list = (r.ingredients || []).filter(i => i && !i.optional);
  const uniq = [...new Map(list.map(i => [canon(ingName(i)), i])).values()];
  const have = uniq.filter(i => inFridge(i, fs)); return { have, missing: uniq.filter(i => !have.includes(i)), total: uniq.length }; }
const TONES = ['#F4E4C1','#DFE7D2','#F9DEC6','#EFDAD5','#F7D5CA','#E6E6D2','#E3EAD3','#F3E2C8','#F7DCCF'];
function mainEmoji(r) { const t = `${r.recipe_name} ${r.category || ''}`;
  const M = [[/비빔밥|덮밥|볶음밥|밥/, '🍚'],[/찌개|국|탕|전골/, '🍲'],[/카스테라|케이크|타르트|빵|쿠키/, '🍰'],[/닭/, '🍗'],[/불고기|고기|스테이크|갈비/, '🥩'],[/어묵/, '🍢'],[/나물|무침|샐러드/, '🥗'],[/면|국수|파스타/, '🍜'],[/볶음/, '🍳']];
  const m = M.find(([re]) => re.test(t)); return m ? m[1] : '🍽️'; }
function scene(r, h, pl, k = 1) {
  const id = String(r.recipe_id || r.recipe_name || ''); let hsh = 0; for (const c of id) hsh = (hsh * 31 + c.charCodeAt(0)) >>> 0;
  const tone = TONES[hsh % TONES.length];
  const sats = [...new Set((r.ingredients || []).map(i => icoFor(ingName(i))).filter(e => e !== '🍽️'))].slice(0, 4);
  while (sats.length < 4) sats.push(['🌿','🍃','✨','🌱'][sats.length]);
  const pos = [[8,10,-16],[79,10,18],[8,68,12],[79,68,-14]];
  return `<div class="fl" style="--tone:${tone};--h:${h}px;--pl:${pl}px;--k:${k}" aria-hidden="true">${sats.map((e, i) => `<i class="sat" style="left:${pos[i][0]}%;top:${pos[i][1]}%;--r:${pos[i][2]}deg;--z:24px">${e}</i>`).join('')}<span class="plate"><span>${mainEmoji(r)}</span></span></div>`;
}
const metaRow = r => { const d = diffOf(r); return `<div class="mt2"><span class="tm">${svg(P.clock, 15)}${esc(timeText(r))}</span>${d ? `<span class="df ${d[0]}">${esc(d[1])}</span>` : ''}${servText(r) ? `<span class="tm">${esc(servText(r))}</span>` : ''}</div>`; };
function srcRow(r) { const s = r.source || {}, who = s.post_author ? `${esc(s.post_author)}${s.is_naver_mate ? ' · 네이버 메이트' : ''}` : '네이버 블로그';
  const link = /^https:\/\//.test(s.url || '') ? `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">원문 보기 ${svg(P.ext, 13)}</a>` : '<span class="na">원문 링크 없음</span>';
  return `<p class="src">${svg(P.srcb, 15)}<span>출처: <b>${who}</b></span>${link}</p>`; }
const fmt = t => esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');

/* ---------- api ---------- */
async function api(path, data, method) {
  const headers = { 'X-MATEAT-Request': '1' };
  if (S.token) headers.Authorization = `Bearer ${S.token}`;
  const opt = { method: method || (data === undefined ? 'GET' : 'POST'), headers, credentials: 'same-origin', cache: 'no-store' };
  if (data !== undefined) { headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(data); }
  const res = await fetch(path, opt); let body = {}; try { body = await res.json(); } catch { /* safe fallback */ }
  if (!res.ok) {
    if (res.status === 401) disconnect('로그인이 만료됐어요. 학교 플랫폼에서 앱을 다시 열어 주세요.');
    const error = new Error(body.error || '요청을 처리하지 못했어요. 다시 시도해 주세요.'); error.status = res.status; throw error;
  }
  return body;
}
async function loadRecipes(force) {
  if (S.recipes && !force) return;
  try { const result = await api('/api/recipes'); S.recipes = result.recipes || []; S.recipesErr = null; if (S.status) S.status.recipe_count = S.recipes.length; }
  catch (e) { S.recipesErr = e.message; }
  if (['A1','A2','B4'].includes(S.cur)) render();
}

/* ---------- shared pieces ---------- */
const MENU_BTN = () => `<button class="ib" data-act="menu" aria-label="빠른 필터" aria-expanded="${S.popOpen}">${svg(P.menu)}</button>`;
const QUICK = ['15분 이내','한식','채식','냉장고 재료'];
const POP = () => S.popOpen ? `<div class="pop">${QUICK.map(q => `<button class="pill ${S.quick.includes(q) ? 'on' : ''}" data-act="quick" data-v="${q}">${q}</button>`).join('')}</div>` : '';
const tabs = a => `<div class="topbar">${a === 'A' ? MENU_BTN() : '<span class="sp"></span>'}<div class="tabs"><button class="tab ${a === 'A' ? 'on' : ''}" data-go="A1">AEO</button><button class="tab ${a === 'B' ? 'on' : ''}" data-go="B1">내 냉장고</button></div><span class="sp"></span>${a === 'A' ? POP() : ''}</div>`;
const nav = a => `<nav class="nav" aria-label="메인 메뉴">${[['A1','AEO','aeo'],['B1','내 냉장고','fridge'],['B7','레시피북','book'],['C1','프로필','user']].map(([id, l, ic]) => `<button class="${a === id ? 'on' : ''}" data-go="${id}" ${a === id ? 'aria-current="page"' : ''}><span>${svg(P[ic], 20)}</span>${l}</button>`).join('')}</nav>`;
const hd = (t, back, right = '') => `<div class="hd"><button class="ib" data-go="${back}" aria-label="뒤로">${svg(P.back)}</button><h4>${esc(t)}</h4>${right}</div>`;
const fchip = () => `<button class="fchip ${S.fridgeOn ? 'on' : 'off'}" data-act="toggleFridge" aria-pressed="${S.fridgeOn}">내 냉장고 ${S.fridgeOn ? 'ON' : 'OFF'}</button>`;
const toggle = () => `<div class="tgrow">${svg(P.fridge, 20)}<span>내 냉장고 사용</span><button class="tg ${S.fridgeOn ? 'on' : ''}" role="switch" aria-checked="${S.fridgeOn}" data-act="toggleFridge" aria-label="내 냉장고 사용"><i></i></button><em class="tgs">${S.fridgeOn ? 'ON' : 'OFF'}</em></div>`;
const ini = () => esc((S.profile.name.trim()[0] || 'M').toUpperCase());
const emp = (t, s, extra = '') => `<div class="emp"><b>${t}</b>${s}${extra}</div>`;

/* ---------- screens ---------- */
const F = {};
F.S0 = () => `<div class="splash"><img src="${LOGO}" alt="MATEat"></div>`;

F.A1 = () => { const st = S.status;
  const line = !st ? '' : st.test_mode ? '개발 검사용 자료·모델로 연결된 화면입니다.' : st.status === 'ready' ? `등록된 레시피 ${st.recipe_count ?? ''}개를 바탕으로 답해요.` : '학교 AI 연결을 기다리고 있어요. 추천 목록과 조리 버튼은 사용할 수 있어요.';
  return `${tabs('A')}
<div class="a1">
  <img class="logo" src="${LOGO}" alt="MATEat">
  <form class="search" data-form="ask"><input id="q" type="text" placeholder="레시피를 검색하거나 무엇이든 물어보세요" aria-label="레시피 검색" maxlength="1200" autocomplete="off"><button type="submit" aria-label="검색">${svg(P.search)}</button></form>
  <p class="sub">네이버 메이트 레시피 데이터로 맞춤 답변을 받아 보세요.</p>
  ${toggle()}
  <p class="status ${st && st.status !== 'ready' ? 'bad' : ''}">${esc(line)}</p>
  <div class="try"><small>이렇게 물어보세요</small>${['명란 비빔밥 만드는 법 알려줘','간장 소불고기 몇 분 걸려?','김치찌개 재료가 뭐야?'].map(q => `<button class="pill" data-act="askq" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
</div>
<button class="more" data-go="A2">추천 레시피${svg(P.down)}</button>
${S.server?.cooking_status === 'cooking' ? '<button class="btn pri" data-act="resumeCooking">진행 중인 요리 이어가기</button>' : ''}${S.legacy ? '<button class="btn" data-act="importLegacy">이 기기의 이전 자료 확인</button>' : ''}${nav('A1')}`; };

function recs() {
  const P_ = S.profile, list = S.recipes || [];
  const maxm = P_.time.startsWith('15') || S.quick.includes('15분 이내') ? 15 : P_.time.startsWith('30') ? 30 : null;
  const diets = [...P_.diet, ...(S.quick.includes('채식') ? ['채식'] : [])];
  const out = list.filter(r => {
    const h = hay(r), m = minutes(r);
    if (maxm && m != null && m > maxm) return false;
    if (diets.includes('채식') && hasAny(h, [...KW.meat, ...KW.sea])) return false;
    if (diets.includes('비건') && hasAny(h, [...KW.meat, ...KW.sea, ...KW.egg, ...KW.dairy])) return false;
    if (diets.includes('페스코') && hasAny(h, KW.meat)) return false;
    if (diets.includes('저탄수') && hasAny(h, KW.carb)) return false;
    if (P_.allergy.some(a => hasAny(h, ALLERGY_KW[a] || [a]))) return false;
    if (S.quick.includes('한식') && !/한식|한국/.test(r.cuisine || '')) return false;
    return true;
  }).map((r, k) => {
    const h = hay(r), fm = fridgeMatch(r), av = P_.avail.filter(a => h.includes(a)).length;
    const pm = P_.pref.filter(p => (p === '한식' && /한식|한국/.test(r.cuisine || '')) || (p === '빠른 요리' && minutes(r) != null && minutes(r) <= 20) || (p === '매운 요리' && hasAny(h, KW.spicy)) || (p === '건강식' && /나물|무침|샐러드|국|다이어트|저당/.test(h)) || (p === '한 팬 요리' && (r.cooking_tools || []).length <= 1)).length;
    const fridgeScore = S.fridgeOn || S.quick.includes('냉장고 재료') ? fm.have.length : 0;
    let why = [r.source && r.source.is_naver_mate ? '네이버 메이트 레시피' : (r.category || '네이버 블로그 레시피'), 'peach'];
    if (P_.saved && diets.length) why = ['식단에 맞아요', 'sage']; else if (fm.have.length >= 2 && fridgeScore) why = [`냉장고 재료 ${fm.have.length}/${fm.total}개`, 'olive']; else if (pm >= 1 && P_.saved) why = ['취향에 맞아요', 'pink'];
    return { r, k, have: fm.have.length, score: 0 /* keep the server baseline order; deferred weights stay inactive */, why };
  });
  return out.filter(o => !S.quick.includes('냉장고 재료') || o.have > 0).sort((a, b) => b.score - a.score || a.k - b.k);
}
function card({ r, why }, i, n) {
  const feat = i === 0, wide = !feat && i === n - 1 && (n - 1) % 2 === 1;
  const [h, pl, kk] = feat ? [216, 136, 1.4] : wide ? [124, 74, .8] : (i % 2 ? [150, 86, 1] : [178, 100, 1.1]);
  return `<button class="card ${feat ? 'feat' : wide ? 'wide' : ''}" data-act="askRecipe" data-name="${esc(r.recipe_name)}">${scene(r, h, pl, kk)}<div class="tx"><b>${esc(r.recipe_name)}</b>${metaRow(r)}<span class="why ${why[1]}">${esc(why[0])}</span></div></button>`;
}
F.A2 = () => { let body;
  if (S.recipesErr) body = emp('레시피를 불러오지 못했어요', esc(S.recipesErr), `<br><br><button class="btn sm2" data-act="reloadRecipes">다시 불러오기</button>`);
  else if (!S.recipes) body = emp('불러오는 중', '추천 레시피를 가져오고 있어요.');
  else { const l = recs(); body = l.length ? `<div class="mag">${l.map((c, i) => card(c, i, l.length)).join('')}</div>` : emp('조건에 맞는 레시피가 아직 없어요', '식단·알레르기·시간 조건이나 빠른 필터를 조금 풀어 보세요.', `<br><br><button class="btn sm2" data-go="C2">프로필 설정 바꾸기</button>`); }
  const P_ = S.profile, bits = [...P_.diet, ...P_.allergy.map(a => `${a} 제외`), ...(P_.time !== '상관없음' ? [P_.time] : []), ...S.quick];
  const flt = bits.length ? `<div class="flt">적용된 조건:${bits.map(b => `<span>${esc(b)}</span>`).join('')}<button class="flt" data-go="C2" style="all:unset;cursor:pointer"><a>수정</a></button></div>` : '';
  return `${tabs('A')}
<button class="sh" data-go="A1">${svg(P.search, 18)} 레시피를 검색하거나 무엇이든 물어보세요</button>
<div class="sc" data-sc>
  <p class="eyebrow">당신을 위한 추천</p>
  <h3 class="h2">추천 레시피</h3>
  <p class="note">프로필, 냉장고 재료, 네이버 메이트 레시피 데이터를 바탕으로 골랐어요. 카드를 누르면 AEO가 레시피를 알려 줘요.</p>
  ${flt}${body}
</div>
${nav('A1')}`; };

/* A3 / A4: conversation */
function ingRows(r, withFridge) { const fs = fridgeSet();
  return (r.ingredients || []).map(i => { const tag = !withFridge ? '' : inFridge(i, fs) ? '<span class="tag ok">✓ 냉장고에 있어요</span>' : i.optional ? '' : '<span class="tag no">! 없어요</span>';
    return `<li><span>${esc(i.name)} <em>${esc(i.amount_raw || '')}${i.component ? ` · ${esc(i.component)}` : ''}</em>${i.ingredient_id ? `<button class="btn sm2" data-act="ingredientOptions" data-id="${esc(i.ingredient_id)}">재료 옵션</button>` : ''}</span>${tag}</li>`; }).join(''); }
function recipeCard(r, opts = {}) {
  const fm = S.fridgeOn ? fridgeMatch(r) : null, tools = (r.cooking_tools || []).filter(t => t && t.name);
  const steps = [...(r.steps || [])].sort((a, b) => (a.order || 0) - (b.order || 0));
  return `<div class="rc">${scene(r, 216, 124, 1.3)}<div class="in">
    <div><h5>${esc(r.recipe_name)}</h5>${metaRow(r)}${srcRow(r)}</div>
    ${r.recipe_summary ? `<p style="margin:0;color:var(--f-sub)">${esc(r.recipe_summary)}</p>` : ''}
    ${tools.length ? `<div><p class="sec">도구</p><div class="tl">${tools.map(t => `<span class="pill">${esc(t.name)}</span>`).join('')}</div></div>` : ''}
    <div><p class="sec">재료 ${servText(r) ? `<span class="srv">${esc(servText(r))}</span>` : ''}</p>${fm ? `<div class="callout"><b>${fm.have.length} / ${fm.total}</b>&nbsp;재료가 내 냉장고에 있어요.</div>` : ''}<ul class="ing">${ingRows(r, !!fm)}</ul></div>
    ${opts.steps === false ? '' : `<div><p class="sec">만드는 법</p><ol class="st">${steps.map(s => `<li>${esc(s.text)}</li>`).join('')}</ol></div>`}
  </div></div>`;
}
function missingOpt(r) { if (!S.fridgeOn) return ''; const { missing } = fridgeMatch(r); if (!missing.length) return '';
  const subs = r.substitutions || [];
  return `<div class="opt"><small>없는 재료</small><b>${missing.map(i => esc(i.name)).join(', ')}</b>
    ${missing.map(i => { const s = subs.find(x => norm(x.original_ingredient).includes(norm(i.name)) || norm(i.name).includes(norm(x.original_ingredient))); return s ? `<p>원문에 기록된 대체 후보: ${s.substitutes.map(esc).join(', ')}. 적용하려면 검토된 조리법을 확인해 주세요.</p>` : ''; }).join('')}
    <p>재료를 준비하거나 근거가 확인된 대안을 요청해 주세요. 생략·대체는 별도 확인이 필요해요.</p><div class="subl">${missing.slice(0, 4).map(i => `<a class="btn pri sm2" href="https://search.shopping.naver.com/search/all?query=${encodeURIComponent(i.name)}" target="_blank" rel="noopener noreferrer">${esc(i.name)} 네이버에서 사기</a>`).join('')}</div></div>`; }
function turnHTML(t, idx) {
  const label = `<span class="aib">${svg(P.aeo, 13)} MATEat AI · ${S.fridgeOn ? '내 냉장고와 비교' : '네이버 메이트 레시피'}</span>`;
  let ai = '';
  if (t.status === 'wait') ai = `<div class="ai">${label}<div class="am wait">레시피를 찾고 있어요<span class="dots"><i></i><i></i><i></i></span></div></div>`;
  else if (t.status === 'err') ai = `<div class="ai">${label}<div class="am err">${esc(t.err)}</div><button class="btn sm2 retry" data-act="retry" data-i="${idx}">다시 보내기</button></div>`;
  else { const r = t.res, recs = (r.recipes || []).map(e => e.data);
    if (r.answer_format === 'choices') {
      const live = idx === S.chat.length - 1 && !t.chosen;
      ai = `<div class="ai">${label}<div class="am">${fmt(r.answer)}</div><div class="cand">${(r.recipes || []).map(e => { const x = e.data, fm = S.fridgeOn ? fridgeMatch(x) : null;
        return `<div class="opt"><small>후보 ${e.candidate}</small><b>${esc(x.recipe_name)}</b>${metaRow(x)}<p>재료: ${(x.ingredients || []).slice(0, 8).map(i => esc(i.name)).join(', ')}${(x.ingredients || []).length > 8 ? ' …' : ''}</p>${fm ? `<p>내 냉장고: ${fm.have.length} / ${fm.total}개</p>` : ''}<button class="btn ${live ? 'pri' : ''} sm2" data-act="choose" data-i="${idx}" data-c="${e.candidate}" ${live ? '' : 'disabled'}>${live ? '이 레시피 선택' : '선택이 끝났어요'}</button></div>`; }).join('')}</div></div>`;
    } else if (r.answer_format === 'steps' && recs.length) {
      ai = `<div class="ai">${label}${recs.map(x => recipeCard(x)).join('')}${recs.map(missingOpt).join('')}<div class="act"><button class="btn pri" data-act="pick" data-i="${idx}">이 레시피로 요리하기</button></div></div>`;
    } else if (recs.length) {
      ai = `<div class="ai">${label}<div class="am">${fmt(r.answer)}</div><div class="opt"><small>참고한 레시피</small><b>${esc(recs[0].recipe_name)}</b>${metaRow(recs[0])}<div class="rowb"><button class="btn sm2" data-act="pick" data-i="${idx}">레시피 보기</button></div></div></div>`;
    } else ai = `<div class="ai">${label}<div class="am">${fmt(r.answer)}</div></div>`;
  }
  const options = t.res?.ingredient_options;
  const buttons = options ? `<div class="two">${options.options.includes('skip') ? `<button class="btn" data-act="ingredientSkip" data-id="${esc(options.ingredient.ingredient_id)}">생략 제안</button>` : ''}${(options.substitutions || []).map(s => `<button class="btn" data-act="ingredientSubstitute" data-id="${esc(options.ingredient.ingredient_id)}" data-replacement="${esc(s.replacement_ingredient_id)}">검토된 대체 제안</button>`).join('')}<button class="btn" data-act="ingredientShop" data-id="${esc(options.ingredient.ingredient_id)}">구매 검색</button></div>` : '';
  return `<div class="u">${esc(t.q)}</div>${ai}${buttons}${t.res && t.res.pending ? `<div class="two"><button class="btn pri" data-act="agentConfirm" data-version="${t.res.session.version}">변경 적용</button><button class="btn" data-act="agentCancel" data-version="${t.res.session.version}">취소</button></div>` : ''}`;
}
F.A3 = () => { const busy = S.chat.some(t => t.status === 'wait');
  return `${hd('MATEat', 'A1', `${fchip()}<button class="ib" data-act="newChat" aria-label="새 대화">${svg(P.newc)}</button>`)}
<div class="sc" data-sc id="chatsc"><div class="chat">${S.chat.length ? S.chat.map(turnHTML).join('') : '<p class="welcome">궁금한 요리를 물어보세요.</p>'}</div></div>
<div class="dock"><form class="ask" data-form="follow"><input id="fq" type="text" placeholder="이어서 물어보세요" aria-label="이어서 질문하기" maxlength="1200" autocomplete="off" ${busy ? 'disabled' : ''}><button type="submit" aria-label="보내기" ${busy ? 'disabled' : ''}>${svg(P.send, 18)}</button></form></div>`; };

/* A5 showcase */
F.A5 = () => { const r = S.selected; if (!r) return F.A1(); const fm = fridgeMatch(r), d = diffOf(r);
  return `<div class="herow">${scene(r, 420, 240, 1).replace('class="fl"', 'class="fl hero"')}<button class="ib bk" data-go="${S.from}" aria-label="뒤로">${svg(P.back)}</button><span class="hbadge">${svg(P.fridge, 16)} 내 냉장고 재료 ${fm.have.length} / ${fm.total}개</span></div>
<div class="showtx"><p class="eyebrow" style="margin:0">${esc(fm.missing.length <= 1 ? '냉장고 재료로 만들 수 있어요' : (r.category || '오늘의 레시피'))}</p><h3 class="stitle">${esc(r.recipe_name)}</h3>
  <p class="lead">${esc(r.recipe_summary || '')}</p>
  <div class="facts"><div class="fact"><small>시간</small><b>${esc(timeText(r).replace(' 정보 없음', ' -'))}</b></div><div class="fact"><small>난이도</small><b>${esc(d ? d[1] : '-')}</b></div>${servText(r) ? `<div class="fact"><small>분량</small><b>${esc(servText(r))}</b></div>` : ''}</div></div>
${agentWarnings(r)}<div class="blk"><label class="lbl2" for="servings-preview">분량 계산</label><input class="in1" id="servings-preview" type="number" min="1" max="100" value="${r.servings?.min || 1}"><button class="btn" data-act="quantityPreview" ${r._agent?.capabilities?.quantity_calculation ? '' : 'disabled'}>재료 수량 미리보기</button>${r._agent?.capabilities?.quantity_calculation ? '<p>계산만 미리 보며 원본·단계·재고는 바꾸지 않아요.</p>' : '<p>기준 인분·재료 수량·단위가 없어 계산할 수 없어요.</p>'}</div><div class="showcta"><button class="btn pri" style="width:100%" data-act="${S.server?.cooking_status === 'cooking' ? 'resumeCooking' : 'startCook'}">${S.server?.cooking_status === 'cooking' ? '이어서 조리하기' : '요리 시작하기'} ${svg(P.send, 20)}</button></div>`; };

/* A6 cooking */
const cookSteps = () => [...(S.cook.recipe.steps || [])].sort((a, b) => (a.order || 0) - (b.order || 0)).map(s => s.text);
F.A6 = () => { if (!S.cook) return F.A1(); const steps = cookSteps(), n = steps.length, i = S.cook.step, r = S.cook.recipe;
  return `${hd(r.recipe_name, 'A5')}
<div class="prog">${steps.map((_, k) => `<i class="${k <= i ? 'd' : ''}"></i>`).join('')}</div>
<p class="stp">STEP ${i + 1} / ${n}</p>
<div class="sc" data-sc>
<div class="box"><p class="sec" style="margin-bottom:2px">재료 준비</p>${(r.ingredients || []).map((g, k) => `<button class="chk ${S.cook.prep[k] ? 'on' : ''}" data-act="prep" data-i="${k}" aria-pressed="${!!S.cook.prep[k]}"><span class="cb">${svg(P.check, 16)}</span><span class="t">${esc(g.name)} ${esc(g.amount_raw || '')}</span></button>`).join('')}</div>
<div class="cur"><small>현재 단계 · STEP ${i + 1}</small><p>“${esc(steps[i] || '')}”</p></div>
<div class="two"><button class="btn" data-act="prev" ${i === 0 ? 'disabled' : ''}>이전</button>${i < n - 1 ? '<button class="btn pri" data-act="next">다음 단계</button>' : '<button class="btn pri" data-go="A8">요리 완료</button>'}</div>
<div style="padding:12px 20px 0"><button class="btn ai" style="width:100%" data-go="A7">${svg(P.mic, 20)} 보이스 메이트 켜기</button></div><div class="gap"></div>
</div>`; };

/* A7 voice */
const canSpeak = () => 'speechSynthesis' in window && typeof SpeechSynthesisUtterance === 'function';
F.A7 = () => { if (!S.cook) return F.A1(); const steps = cookSteps(), n = steps.length, i = S.cook.step, v = S.voice;
  return `${hd(S.cook.recipe.recipe_name, 'A6')}
<div class="prog">${steps.map((_, k) => `<i class="${k <= i ? 'd' : ''}"></i>`).join('')}</div>
<p class="stp">STEP ${i + 1} / ${n}</p>
<div class="sc" data-sc>
<div class="spk"><span class="aib">${svg(P.mic, 13)} 보이스 메이트</span><span id="vst">${!canSpeak() ? '이 브라우저는 읽어 주기를 지원하지 않아요' : v.paused ? '일시정지' : v.speaking ? '읽는 중…' : '대기 중'}</span></div>
<div class="orb ${v.paused || !v.speaking ? 'paused' : ''}" id="orb" style="margin-top:30px"><b></b><b></b><b></b><b></b><b></b></div>
<div class="cap" id="cap"><small>자막</small>“${esc(steps[i] || '')}”</div>
<div class="two" style="padding-top:16px"><button class="btn" data-act="vpause" ${canSpeak() ? '' : 'disabled'}>${svg(P.pause, 18)} ${v.paused ? '계속' : '일시정지'}</button><button class="btn" data-act="vreplay" ${canSpeak() ? '' : 'disabled'}>${svg(P.replay, 18)} 다시 듣기</button></div>
<div class="two"><button class="btn" data-act="vprev" ${i === 0 ? 'disabled' : ''}>이전 단계</button><button class="btn" data-act="vnext" ${i >= n - 1 ? 'disabled' : ''}>다음 단계</button></div>
<div style="padding:16px 20px 0"><button class="btn" data-act="listenCommand">음성 명령 한 번 듣기</button><button class="btn pri" style="width:100%" data-go="A8">요리 마치기</button></div><div class="gap"></div>
</div>`; };

/* A8 after cooking */
F.A8 = () => { if (!S.cook) return F.A1(); const r = S.cook.recipe, fs = fridgeSet();
  const used = (r.ingredients || []).filter(i => inFridge(i, fs));
  const names = [...new Map(used.map(i => [canon(ingName(i)), i])).values()];
  return `<div class="sc" data-sc>
<div class="done" style="padding-top:18px"><span class="ring">${svg(P.check, 28)}</span><div><h3>요리 완성!</h3><p>${esc(r.recipe_name)} · ${esc(timeText(r))}</p></div></div>
<div class="blk"><h5>이 레시피는 어땠나요?</h5><div class="stars" id="stars">${[1,2,3,4,5].map(i => `<button data-act="star" data-n="${i}" class="${i <= S.rating ? 'on' : ''}" aria-label="별 ${i}개">${STAR}</button>`).join('')}</div><textarea class="fb" id="fb" placeholder="다음에 참고할 메모를 남겨 보세요" aria-label="메모" maxlength="200">${esc(S.cook.note || '')}</textarea></div>
<div class="blk"><h5>내 레시피북에 저장할까요?</h5><div class="rowb">${S.cook.saved ? '<span class="tag ok">✓ 레시피북에 저장했어요</span>' : '<button class="btn pri" data-act="saveBook">레시피 저장</button><button class="btn" data-act="notnow">저장 안 함</button>'}</div></div>
<div class="blk" id="cons"><h5>냉장고 재료 업데이트</h5>${names.length ? `<p>사용한 재료를 고르세요. 고른 재료는 내 냉장고에서 빠져요.</p><div class="cgrid">${names.map(i => { const k = canon(ingName(i)); return `<button class="chk ${S.cook.used.includes(k) ? 'on' : ''}" data-act="usedtoggle" data-k="${esc(k)}"><span class="cb">${svg(P.check, 16)}</span><span class="t" style="text-decoration:none">${esc(ingName(i))}</span></button>`; }).join('')}</div><div class="two"><button class="btn pri" data-act="consumeStock">선택 재료 수량 차감</button><button class="btn" data-act="updateFridge">선택 재료 목록에서 빼기</button></div><p>수량 차감은 분량·단위와 보유량이 확인된 재료만 가능해요.</p>` : '<p>이 레시피에 쓰인 재료 중 내 냉장고에 있던 재료가 없어요.</p>'}</div>
<div style="padding:14px 20px 0"><button class="btn" style="width:100%" data-go="A1">AEO로 돌아가기</button></div><div class="gap"></div>
</div>`; };

/* B: my fridge */
const extFridge = (cls = '', go = true) => `<${go ? 'button' : 'div'} class="ext ${cls}" ${go ? 'data-go="B2" aria-label="냉장고 열기" style="cursor:pointer;--w:238px"' : ''}><img class="lg" src="${LOGO}" alt="MATEat"><span class="hd2"></span></${go ? 'button' : 'div'}>`;
F.B1 = () => `${tabs('B')}
<div class="top-sh"><div class="shelf1"><div class="cap2">나의 레시피북</div><div class="books"><button class="book b1" data-go="B7" aria-label="레시피북 열기">집밥 레시피</button><button class="book b2" data-go="B7" aria-label="레시피북 열기">메이트 픽</button><span class="book b3"></span></div><div class="plank"></div></div></div>
<div style="flex:1;display:flex;flex-direction:column;justify-content:center;align-items:center;padding-top:4px">
  ${extFridge()}<div class="plinth" style="width:214px"></div>
  <p class="tap">냉장고를 눌러 안을 확인하세요 · 재료 ${S.fridge.flat().length}개</p>
</div>
${nav('B1')}`;
const item = n => `<div class="item ${S.sel === n ? 'sel' : ''} ${S.newItem === n ? 'new' : ''}" data-name="${esc(n)}" role="button" tabindex="0" aria-label="${esc(n)}"><span class="ico">${icoFor(n)}</span><span class="nm">${esc(n)}</span></div>`;
F.B2 = () => `${hd('내 냉장고', 'B1')}
${S.banner ? `<div class="banner">${svg(P.check, 18)} <span>${esc(S.banner)}</span></div>` : `<p class="hint">${S.fridgeSample ? '예시 재료가 들어 있어요. 눌러서 빼거나 끌어서 칸을 옮기세요.' : '끌어서 칸을 옮기고, 눌러서 선택하면 뺄 수 있어요.'}</p>`}
${S.sel ? `<div class="edit"><span>${esc(S.sel)}</span><button class="btn pri sm2" data-act="removeItem">냉장고에서 빼기</button><button class="btn sm2" data-act="unsel">취소</button></div>` : ''}
${stockEditor()}<div class="sc" data-sc><div class="fridge"><div class="lt"></div>${S.fridge.map((sh, i) => `<div class="shelf" data-shelf="${i}">${sh.map(item).join('')}</div>`).join('')}</div><div style="height:8px"></div></div>
<div class="bar"><button class="btn" data-go="B6">냉장고 꾸미기</button><button class="btn pri" data-go="B3">+ 재료 추가</button></div>`;
F.B3 = () => { const have = fridgeSet();
  return `${hd('재료 추가', 'B2')}
<div class="cats">${Object.keys(CATS).map(c => `<button class="pill ${c === S.cat ? 'on' : ''}" data-act="cat" data-c="${c}">${c}</button>`).join('')}</div>
<div class="sc" data-sc><div class="fg">${CATS[S.cat].map(n => { const h = have.has(canon(n)); return `<div class="fc ${h ? 'have' : ''}"><span class="e">${icoFor(n)}</span><b>${esc(n)}</b><button data-act="addIng" data-n="${esc(n)}" aria-label="${esc(n)} 추가" ${h ? 'disabled' : ''}>${h ? svg(P.check, 16) : svg(P.plus, 16)}</button></div>`; }).join('')}</div>
<div style="padding:0 16px 16px"><button class="btn soft" style="width:100%" data-go="B4">찾는 재료가 없나요? 직접 입력하기</button></div></div>`; };
function vocab() { const set = new Set(); (S.recipes || []).forEach(r => (r.ingredients || []).forEach(i => { const n = ingName(i); if (n) set.add(n); })); Object.values(CATS).flat().forEach(n => set.add(n)); return [...set]; }
F.B4 = () => `${hd('새 재료 입력', 'B3')}
<form style="padding:8px 20px 0" data-form="addCustom"><label class="lbl2" for="ing4">재료 이름</label><input class="in1" id="ing4" type="text" maxlength="20" autocomplete="off" placeholder="예: 무화과">
<div class="sug" id="sug"></div>
<div style="margin-top:18px"><button class="btn pri" style="width:100%" type="submit">재료 추가</button></div></form>`;
function renderSug() { const box = $('#sug'), inp = $('#ing4'); if (!box || !inp) return; const q = norm(inp.value);
  const list = q ? vocab().filter(n => norm(n).includes(q) && norm(n) !== q).slice(0, 6) : [];
  box.innerHTML = list.length ? `<span>추천</span>${list.map(n => `<button type="button" class="pill" data-act="pickSug" data-n="${esc(n)}">${esc(n)}</button>`).join('')}` : ''; }
F.B6 = () => { const t = S[S.target];
  return `${hd('냉장고 꾸미기', 'B2')}
<div class="segm"><button class="${S.target === 'ext' ? 'on' : ''}" data-act="target" data-t="ext">겉면</button><button class="${S.target === 'int' ? 'on' : ''}" data-act="target" data-t="int">안쪽</button></div>
<div class="sc" data-sc><div class="cust">
<div class="prev"><div class="pv ${S.target === 'ext' ? 'on' : ''}" data-act="target" data-t="ext" role="button"><div style="width:132px;height:214px;display:grid;place-items:center">${extFridge('mini', false)}</div><b>겉면</b></div>
<div class="pv ${S.target === 'int' ? 'on' : ''}" data-act="target" data-t="int" role="button"><div class="minin">${S.fridge.map(sh => `<div>${sh.slice(0, 3).map(icoFor).join('')}</div>`).join('')}</div><b>안쪽</b></div></div>
<p class="h6">색상 · ${S.target === 'ext' ? '겉면' : '안쪽'}</p>
<div class="sw">${SWATCH.map((s, i) => `<button style="background:${s[1]}" class="${i === t.c ? 'on' : ''}" data-act="color" data-i="${i}" aria-label="${s[0]}"></button>`).join('')}</div>
<p class="h6">무늬</p>
<div class="pats">${PATS.map(([k, l]) => { const s = SWATCH[t.c]; return `<button class="${t.p === k ? 'on' : ''}" data-act="pat" data-p="${k}"><i style="background:${patCss(s[1], s[2], k).replace(/"/g, '&quot;')}"></i>${l}</button>`; }).join('')}</div>
</div></div>
<div class="bar"><button class="btn pri" data-act="saveDesign">디자인 저장</button></div>`; };
function applyFridge() { const r = document.documentElement.style, e = SWATCH[S.ext.c], n = SWATCH[S.int.c]; r.setProperty('--ext', patCss(e[1], e[2], S.ext.p)); r.setProperty('--int', patCss(n[1], n[2], S.int.p)); }

/* B7 recipe book */
F.B7 = () => `<div class="cover"><span class="av">${ini()}</span><div><h3>나의 레시피북</h3><p>${esc(S.profile.name)}의 부엌 · 저장한 레시피 ${S.book.length}개</p></div></div>
<div class="sc blog" data-sc>${S.book.length ? `<div class="posts">${S.book.map((b, k) => `<article class="post ${k === 0 && b.fresh ? 'fresh' : ''}">${k === 0 && b.fresh ? '<span class="nb">방금 저장</span>' : ''}<button class="del" data-act="delBook" data-i="${k}" aria-label="${esc(b.recipe.recipe_name)} 삭제">${svg(P.x, 16)}</button><button class="open" data-act="openBook" data-i="${k}" aria-label="${esc(b.recipe.recipe_name)} 열기">${scene(b.recipe, 158, 96, 1.15)}<div class="tx"><h5>${esc(b.recipe.recipe_name)}</h5><div class="mt"><span>출처: ${esc((b.recipe.source && b.recipe.source.post_author) || '네이버 블로그')}</span><span>${esc(dateLabel(b.date))} 저장</span></div>${b.rating ? `<div class="stars-s" aria-label="별점 ${b.rating}점">${'★'.repeat(b.rating)}${'☆'.repeat(5 - b.rating)}</div>` : ''}${b.note ? `<q>${esc(b.note)}</q>` : ''}</div></button></article>`).join('')}</div>` : emp('아직 저장한 레시피가 없어요', '요리를 마치고 레시피북에 저장하면 여기에 모여요.', `<br><br><button class="btn sm2" data-go="A2">추천 레시피 보기</button>`)}</div>
${nav('B7')}`;

/* C: profile */
F.C1 = () => { const PR = S.profile, ch = a => a.length ? a.map(x => `<span class="pill">${esc(x)}</span>`).join('') : '<span class="nonev">없음</span>';
  return `<div class="sc" data-sc>
<div class="hd" style="padding-bottom:0"><h4>프로필</h4></div>
<div class="prof"><span class="av">${ini()}</span><div><h3>${esc(PR.name)}</h3><p>요리 실력 ${esc(PR.exp)}${PR.saved ? '' : ' · 프로필을 설정해 보세요'}</p></div></div>
<button class="btn pri pe" data-go="C2">프로필 설정</button>
<dl class="info" style="margin-bottom:14px">
<div><dt>닉네임</dt><dd>${esc(PR.name)}</dd></div><div><dt>요리 실력</dt><dd>${esc(PR.exp)}</dd></div>
<div><dt>좋아하는 요리</dt><dd>${ch(PR.pref)}</dd></div><div><dt>식단</dt><dd>${ch(PR.diet)}</dd></div><div><dt>알레르기</dt><dd>${ch(PR.allergy)}</dd></div>
<div><dt>자주 있는 재료</dt><dd>${ch(PR.avail)}</dd></div><div><dt>요리 시간</dt><dd>${esc(PR.time)}</dd></div>${PR.other ? `<div><dt>기타</dt><dd>${esc(PR.other)}</dd></div>` : ''}</dl>
<div class="list">${[['검색 기록','hs'],['요리 기록','hc'],['이전 대화 이어가기','sessions'],['저장한 레시피','B7'],['내 냉장고','B2']].map(([l, g]) => `<button ${g === 'hs' ? 'data-act="hopen" data-v="search"' : g === 'hc' ? 'data-act="hopen" data-v="cooked"' : g === 'sessions' ? 'data-act="sessions"' : `data-go="${g}"`}><span>${l}</span>${svg(P.chev, 18)}</button>`).join('')}</div>
</div>
${nav('C1')}`; };
const chipsF = (k, label, hint, warn) => { const d = S.draft, pre = PRESET[k], custom = d[k].filter(x => !pre.includes(x));
  return `<section class="fs"><h6>${label}</h6>${hint ? `<p class="hnt">${hint}</p>` : ''}<div class="chs" role="group" aria-label="${label}">${pre.map(v => { const on = d[k].includes(v); return `<button class="ch ${warn ? 'warn' : ''} ${on ? 'on' : ''}" role="checkbox" aria-checked="${on}" data-act="dt" data-k="${k}" data-v="${esc(v)}">${on ? svg(P.check, 14) : ''}${v}</button>`; }).join('')}${custom.map(v => `<button class="ch ${warn ? 'warn' : ''} on" data-act="dr" data-k="${k}" data-v="${esc(v)}" aria-label="${esc(v)} 지우기">${esc(v)}<span class="x">${svg(P.x, 12)}</span></button>`).join('')}</div>
  <div class="addrow"><input class="inp" id="add-${k}" data-enter="da" data-k="${k}" placeholder="직접 추가…" maxlength="30" aria-label="${label} 직접 추가"><button class="btn sm2" data-act="da" data-k="${k}">추가</button></div></section>`; };
const segF = (k, label, arr) => `<section class="fs"><h6>${label}</h6><div class="segf" role="radiogroup" aria-label="${label}">${arr.map(v => `<button class="${S.draft[k] === v ? 'on' : ''}" role="radio" aria-checked="${S.draft[k] === v}" data-act="dset" data-k="${k}" data-v="${v}">${v}</button>`).join('')}</div></section>`;
F.C2 = () => `${hd('프로필 설정', 'C1')}
<div class="sc" data-sc><div class="pform">
<section class="fs"><h6>이름</h6><input class="inp" id="pn" data-in="name" value="${esc(S.draft.name)}" maxlength="24" aria-label="이름" autocomplete="off"></section>
${segF('exp', '요리 실력', EXP)}
${chipsF('pref', '좋아하는 요리', '어떤 레시피를 좋아하나요?')}
${chipsF('diet', '식단', '맞지 않는 레시피는 추천에서 빠져요.')}
${chipsF('allergy', '알레르기', '이 재료가 들어간 레시피는 추천에서 빠져요.', true)}
${chipsF('avail', '자주 있는 재료', '이 재료를 쓰는 레시피를 먼저 보여 드려요.')}${chipsF('tools', '보유 조리 도구', '등록하면 검색·질문에서 같은 도구 조건을 확인해요.')}
${segF('time', '요리 시간', TIMES)}
<section class="fs"><h6>기타</h6><textarea class="inp" data-in="other" placeholder="예: 덜 짜게, 튀김 요리 제외" maxlength="140" aria-label="기타">${esc(S.draft.other)}</textarea></section>
</div></div>
<div class="dock"><button class="btn pri" data-act="psave">저장</button><button class="btn" data-act="pcancel">취소</button></div>`;
F.C3 = () => { const s = S.histTab === 'search';
  const body = s ? (S.searches.length ? S.searches.map((r, i) => `<div class="hi"><button class="hgo" data-act="hsearch" data-i="${i}" aria-label="다시 검색: ${esc(r.q)}"><span class="htile q">${svg(P.search, 22)}</span><span style="min-width:0"><b>${esc(r.q)}</b><small>${esc(dateLabel(r.d))}</small></span></button><button class="hx" data-act="hdel" data-i="${i}" aria-label="기록 지우기">${svg(P.x, 12)}</button></div>`).join('') : emp('검색 기록이 없어요', 'AEO에서 검색한 레시피가 여기에 모여요.'))
    : (S.cooked.length ? S.cooked.map(c => `<div class="hi"><div class="hgo" ${c.run_id ? `role="button" tabindex="0" data-act="readHistory" data-run="${esc(c.run_id)}"` : ''}><span class="htile" style="background:var(--peach-soft)">${mainEmoji(c)}</span><span style="min-width:0"><b>${esc(c.recipe_name)}</b><small>${esc(dateLabel(c.date))} 요리${c.rating ? ` · ${'★'.repeat(c.rating)}` : ''}</small>${c.note ? `<div class="hn">“${esc(c.note)}”</div>` : ''}</span></div></div>`).join('') : emp('아직 요리한 기록이 없어요', '레시피를 끝까지 따라 하면 여기에 남아요.'));
  return `${hd('나의 기록', 'C1')}
<div class="segf hseg" role="tablist" aria-label="기록 종류"><button class="${s ? 'on' : ''}" role="tab" aria-selected="${s}" data-act="htab" data-v="search">검색</button><button class="${s ? '' : 'on'}" role="tab" aria-selected="${!s}" data-act="htab" data-v="cooked">요리</button></div>
<div class="sc" data-sc>
<div class="hmeta"><span>${s ? `최근 검색 ${S.searches.length}개` : `요리한 레시피 ${S.cooked.length}개`}</span>${s && S.searches.length ? '<button data-act="hclear">모두 지우기</button>' : ''}</div>
<div class="hl">${body}</div>
</div>
${nav('C1')}`; };

/* ---------- render / navigation ---------- */
const app = $('#app');
function render(keepScroll) {
  if (!S.connected) { renderConnection(); return; }
  const sc = $('[data-sc]', app), y = keepScroll && sc ? sc.scrollTop : 0;
  app.innerHTML = F[S.cur]();
  const n = $('[data-sc]', app); if (n) n.scrollTop = y;
  if (S.cur === 'A3' && !keepScroll) { const c = $('#chatsc'), us = $$('.u', app), last = us[us.length - 1];
    if (c && last) c.scrollTop = Math.max(0, last.offsetTop - c.offsetTop - 8); }
  if (S.cur === 'B4') renderSug();
}
function navigate(id) {
  if (!F[id]) return;
  if (S.cur === 'A7' && id !== 'A7') stopVoice();
  if (S.cur === 'A7' && id !== 'A7' && recognition) recognition.abort();
  if (id === 'C2' && S.cur !== 'C2') S.draft = JSON.parse(JSON.stringify(S.profile));
  S.banner = null; S.newItem = null; S.sel = null;
  S.popOpen = false; S.cur = id; render();
  if (id === 'A2') loadRecipes();
  if (id === 'B4') { loadRecipes(); $('#ing4') && $('#ing4').focus(); }
  if (id === 'A7') speakStep();
  window.scrollTo(0, 0);
}
let toastTimer;
function toast(m) { const t = $('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 2400); }

/* ---------- AEO chat ---------- */
async function ask(q) {
  q = q.trim(); if (!q || S.chat.some(t => t.status === 'wait') || !S.connected) return;
  const turn = { q, status: 'wait', request_id: requestId() }; S.chat.push(turn); go('A3');
  await sendTurn(turn);
}
async function sendTurn(turn) {
  try {
    await flushWorkspace();
    const res = await api('/api/chat', { question: turn.q, request_id: turn.request_id, session_id: S.server.id, expected_version: S.server.version });
    applyPacket(res); turn.res = res; turn.status = 'ok';
  } catch (e) { turn.status = 'err'; turn.err = e.message; if (e.status === 409) await refreshSession(); }
  if (S.cur === 'A3') render();
}
async function choose(idx, cand) {
  const t = S.chat[idx]; if (!t?.res?.choice_token) return;
  try {
    const res = await api('/api/select', { choice_token: t.res.choice_token, candidate: cand, request_id: requestId(), session_id: S.server.id, expected_version: S.server.version });
    applyPacket(res); t.chosen = true; S.chat.push({ q: `후보 ${cand} 선택`, status: 'ok', res }); render();
  } catch (e) { toast(e.message); if (e.status === 409) await refreshSession(); }
}
async function pick(idx) {
  const r = S.chat[idx]?.res?.recipes?.[0]?.data; if (!r) return;
  try { await agentAction({ action: 'select', recipe_id: r.recipe_id }); S.from = 'A3'; go('A5'); } catch (e) { toast(e.message); }
}

/* ---------- voice ---------- */
function speakStep() {
  S.voice = { paused: false, speaking: false };
  if (!canSpeak() || !S.cook) { render(); return; }
  const text = cookSteps()[S.cook.step] || ''; window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(`${S.cook.step + 1}단계. ${text}`); u.lang = 'ko-KR'; u.rate = 0.95;
  const ko = window.speechSynthesis.getVoices().find(v => /^ko/i.test(v.lang)); if (ko) u.voice = ko;
  u.onstart = () => { S.voice.speaking = true; syncVoice(); };
  u.onend = u.onerror = () => { S.voice.speaking = false; S.voice.paused = false; syncVoice(); };
  window.speechSynthesis.speak(u); S.voice.speaking = true; render();
}
function syncVoice() { if (S.cur !== 'A7') return; const o = $('#orb'), s = $('#vst');
  if (o) o.classList.toggle('paused', S.voice.paused || !S.voice.speaking);
  if (s) s.textContent = S.voice.paused ? '일시정지' : S.voice.speaking ? '읽는 중…' : '다 읽었어요'; }
function stopVoice() { if (canSpeak()) window.speechSynthesis.cancel(); S.voice = { paused: false, speaking: false }; }

/* ---------- fridge ops ---------- */
function addToFridge(name) {
  name = name.trim().replace(/\s+/g, ' '); if (!name) return false;
  if (fridgeSet().has(canon(name))) { toast(`${name}은(는) 이미 냉장고에 있어요`); return false; }
  const shelf = S.fridge.reduce((best, sh, i) => sh.length < S.fridge[best].length ? i : best, 0);
  S.fridge[shelf].push(name); S.fridgeSample = false; save(); return true;
}
function syncFridgeFromDom() { S.fridge = $$('.shelf', app).map(sh => $$('.item', sh).map(it => it.dataset.name)); S.fridgeSample = false; save(); }

/* ---------- actions ---------- */
function localAct(a, t) {
  const d = t.dataset;
  switch (a) {
    case 'menu': S.popOpen = !S.popOpen; render(true); break;
    case 'quick': { const i = S.quick.indexOf(d.v); i < 0 ? S.quick.push(d.v) : S.quick.splice(i, 1); if (S.cur !== 'A2') go('A2'); else render(true); break; }
    case 'toggleFridge': S.fridgeOn = !S.fridgeOn; save(); render(true); break;
    case 'askq': ask(d.q); break;
    case 'askRecipe': ask(`${d.name} 만드는 법 알려줘`); break;
    case 'reloadRecipes': S.recipesErr = null; S.recipes = null; render(); loadRecipes(true); break;
    case 'retry': { const tq = S.chat[+d.i].q; S.chat.splice(+d.i, 1); ask(tq); break; }
    case 'choose': choose(+d.i, +d.c); break;
    case 'pick': pick(+d.i); break;
    case 'newChat': api('/api/reset', {}).catch(() => {}); S.chat = []; render(); toast('새 대화를 시작했어요'); break;
    case 'startCook': S.cook = { recipe: S.selected, step: 0, prep: [], used: [], saved: false, logged: false, note: '' }; S.rating = 0; go('A6'); break;
    case 'prep': S.cook.prep[+d.i] = !S.cook.prep[+d.i]; t.classList.toggle('on', S.cook.prep[+d.i]); t.setAttribute('aria-pressed', S.cook.prep[+d.i]); break;
    case 'prev': if (S.cook.step > 0) { S.cook.step--; render(true); } break;
    case 'next': if (S.cook.step < cookSteps().length - 1) { S.cook.step++; render(true); } break;
    case 'vprev': if (S.cook.step > 0) { S.cook.step--; speakStep(); } break;
    case 'vnext': if (S.cook.step < cookSteps().length - 1) { S.cook.step++; speakStep(); } break;
    case 'vreplay': speakStep(); break;
    case 'vpause': if (!canSpeak()) break; if (S.voice.paused) { window.speechSynthesis.resume(); S.voice.paused = false; } else if (S.voice.speaking) { window.speechSynthesis.pause(); S.voice.paused = true; } else { speakStep(); break; } render(true); break;
    case 'star': S.rating = +d.n; $$('#stars button', app).forEach((b, i) => b.classList.toggle('on', i < S.rating)); if (S.cooked[0]) { S.cooked[0].rating = S.rating; save(); } break;
    case 'saveBook': { const note = ($('#fb') || {}).value || ''; S.cook.note = note; S.cook.saved = true;
      S.book = [{ recipe: S.cook.recipe, date: today(), rating: S.rating, note: note.trim(), fresh: true }, ...S.book.map(b => ({ ...b, fresh: false })).filter(b => b.recipe.recipe_id !== S.cook.recipe.recipe_id)];
      if (S.cooked[0]) { S.cooked[0].note = note.trim(); S.cooked[0].rating = S.rating; } save(); toast('레시피북에 저장했어요'); render(true); break; }
    case 'notnow': { const c = $('#cons'); toast('저장하지 않았어요. 냉장고는 업데이트할 수 있어요.'); c && c.scrollIntoView({ behavior: 'smooth', block: 'start' }); break; }
    case 'usedtoggle': { const i = S.cook.used.indexOf(d.k); i < 0 ? S.cook.used.push(d.k) : S.cook.used.splice(i, 1); t.classList.toggle('on'); break; }
    case 'updateFridge': { const used = new Set(S.cook.used); if (!used.size) { toast('고른 재료가 없어요'); break; }
      const before = S.fridge.flat().length; S.fridge = S.fridge.map(sh => sh.filter(n => !used.has(canon(n)) && ![...used].some(u => u.length >= 2 && canon(n).includes(u))));
      const removed = before - S.fridge.flat().length; S.cook.used = []; S.fridgeSample = false; save(); S.banner = `재료 ${removed}개를 냉장고에서 뺐어요`; S.cur = 'B2'; render(); break; }
    case 'cat': S.cat = d.c; render(true); break;
    case 'addIng': if (addToFridge(d.n)) { toast(`${d.n}을(를) 냉장고에 넣었어요`); render(true); } break;
    case 'pickSug': { const i = $('#ing4'); if (i) { i.value = d.n; renderSug(); i.focus(); } break; }
    case 'removeItem': { const n = S.sel; S.fridge = S.fridge.map(sh => sh.filter(x => x !== n)); S.sel = null; S.fridgeSample = false; save(); toast(`${n}을(를) 뺐어요`); render(true); break; }
    case 'unsel': S.sel = null; render(true); break;
    case 'target': S.target = d.t; render(true); break;
    case 'color': S[S.target].c = +d.i; applyFridge(); render(true); break;
    case 'pat': S[S.target].p = d.p; applyFridge(); render(true); break;
    case 'saveDesign': save(); toast('냉장고 디자인을 저장했어요'); go('B2'); break;
    case 'openBook': S.selected = S.book[+d.i].recipe; S.from = 'B7'; go('A5'); break;
    case 'delBook': { const b = S.book.splice(+d.i, 1)[0]; save(); toast(`${b.recipe.recipe_name}을(를) 레시피북에서 지웠어요`); render(true); break; }
    case 'dt': { const arr = S.draft[d.k], i = arr.indexOf(d.v); i < 0 ? arr.push(d.v) : arr.splice(i, 1); render(true); break; }
    case 'dr': { const arr = S.draft[d.k], i = arr.indexOf(d.v); if (i >= 0) arr.splice(i, 1); render(true); break; }
    case 'dset': S.draft[d.k] = d.v; render(true); break;
    case 'da': { const k = d.k, inp = $(`#add-${k}`), v = ((inp && inp.value) || '').trim().replace(/\s+/g, ' '); if (!v) break;
      const arr = S.draft[k], val = PRESET[k].find(x => norm(x) === norm(v)) || v; if (arr.some(x => norm(x) === norm(val))) { toast('이미 추가했어요'); break; }
      arr.push(val); render(true); const n = $(`#add-${k}`); n && n.focus({ preventScroll: true }); break; }
    case 'psave': { const dr = JSON.parse(JSON.stringify(S.draft)); dr.name = dr.name.trim(); if (!dr.name) { toast('이름을 입력해 주세요'); $('#pn') && $('#pn').focus(); break; }
      dr.saved = true; S.profile = dr; save(); toast('프로필을 저장했어요. 추천이 바뀌었어요.'); go('C1'); break; }
    case 'pcancel': go('C1'); break;
    case 'htab': S.histTab = d.v; render(); break;
    case 'hopen': S.histTab = d.v; go('C3'); break;
    case 'hdel': S.searches.splice(+d.i, 1); save(); render(true); break;
    case 'hclear': S.searches = []; save(); toast('검색 기록을 지웠어요'); render(); break;
    case 'hsearch': ask(S.searches[+d.i].q); break;
  }
}

document.addEventListener('click', e => {
  const t = e.target.closest('[data-act],[data-go]'); if (!t || t.disabled || !app.contains(t)) return;
  if (t.dataset.act) act(t.dataset.act, t); else if (t.dataset.go) go(t.dataset.go);
});
document.addEventListener('submit', e => { const f = e.target.dataset.form; if (!f) return; e.preventDefault();
  if (f === 'ask') ask($('#q').value);
  if (f === 'follow') { const v = $('#fq').value; if (v.trim()) ask(v); }
  if (f === 'addCustom') { const v = $('#ing4').value; if (!v.trim()) { toast('재료 이름을 입력해 주세요'); return; } if (addToFridge(v)) { S.cur = 'B2'; S.banner = `${v.trim()}을(를) 냉장고에 넣었어요`; S.newItem = v.trim().replace(/\s+/g, ' '); render(); } }
});
document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.in; if (k && S.draft) S.draft[k] = e.target.value; if (e.target.id === 'ing4') renderSug(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && e.target.dataset && e.target.dataset.enter) { e.preventDefault(); act(e.target.dataset.enter, e.target); }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('item')) { e.preventDefault(); S.sel = S.sel === e.target.dataset.name ? null : e.target.dataset.name; render(true); }
});

/* drag items between fridge shelves (from the prototype) */
let drag = null;
document.addEventListener('pointerdown', e => { const it = e.target.closest('.fridge .item'); if (!it) return; const r = it.getBoundingClientRect(); drag = { it, ox: e.clientX - r.left, oy: e.clientY - r.top, x: e.clientX, y: e.clientY, g: null, sh: null }; });
document.addEventListener('pointermove', e => {
  if (!drag) return;
  if (!drag.g) { if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return; const g = drag.it.cloneNode(true); g.classList.add('ghost'); g.classList.remove('new', 'sel'); document.body.appendChild(g); drag.g = g; drag.it.classList.add('lift'); }
  e.preventDefault(); drag.g.style.left = (e.clientX - drag.ox) + 'px'; drag.g.style.top = (e.clientY - drag.oy) + 'px';
  const sh = document.elementFromPoint(e.clientX, e.clientY)?.closest('.shelf');
  if (drag.sh !== sh) { drag.sh && drag.sh.classList.remove('hl'); drag.sh = sh || null; drag.sh && drag.sh.classList.add('hl'); }
});
function endDrag(e, ok) {
  if (!drag) return; const d = drag; drag = null;
  if (!d.g) { if (ok) { S.sel = S.sel === d.it.dataset.name ? null : d.it.dataset.name; render(true); } return; }
  d.g.remove(); d.it.classList.remove('lift'); d.sh && d.sh.classList.remove('hl');
  if (ok && d.sh) { const sibs = $$('.item', d.sh).filter(x => x !== d.it); const before = sibs.find(x => { const r = x.getBoundingClientRect(); return e.clientX < r.left + r.width / 2 && e.clientY < r.bottom; }); before ? d.sh.insertBefore(d.it, before) : d.sh.appendChild(d.it); syncFridgeFromDom(); }
}
document.addEventListener('pointerup', e => endDrag(e, true));
document.addEventListener('pointercancel', e => endDrag(e, false));

/* ---------- start ---------- */
function fitViewport() { document.documentElement.style.setProperty('--app-height', `${window.visualViewport ? window.visualViewport.height : window.innerHeight}px`); }
window.addEventListener('resize', fitViewport); if (window.visualViewport) window.visualViewport.addEventListener('resize', fitViewport);
/* ---------- authenticated server state and shared actions ---------- */
const requestId = () => crypto.randomUUID();
let pendingWorkspace = Promise.resolve(), workspaceFailed = false, mutationBusy = false, recognition = null;
function workspaceState() {
  return JSON.parse(JSON.stringify({ fridgeOn: S.fridgeOn, fridge: S.fridge, fridgeSample: false, ext: S.ext, int: S.int, profile: S.profile, stock: S.stock, aliases: S.aliases }));
}
async function ingredientKey(name) {
  const value = canon(String(name).normalize('NFKC'));
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  const key = 'ing:' + [...new Uint8Array(bytes)].map(n => n.toString(16).padStart(2, '0')).join('').slice(0, 16);
  return S.aliases[key] || key;
}
function queueWorkspace() {
  if (!S.connected) return;
  const value = workspaceState();
  pendingWorkspace = pendingWorkspace.then(async () => {
    if (workspaceFailed) return;
    const keys = await Promise.all(value.fridge.flat().map(ingredientKey));
    value.stock = Object.fromEntries(Object.entries(value.stock).filter(([k]) => keys.includes(k)));
    const result = await api('/api/workspace', { request_id: requestId(), expected_version: S.workspaceVersion, state: value }, 'PUT');
    S.workspaceVersion = result.workspace.version;
    S.stock = result.workspace.state.stock;
    S.keys = result.ingredient_keys || S.keys;
  }).catch(async e => {
    workspaceFailed = true; toast(e.message);
    if (S.connected) { try { applyPacket(await api('/api/session')); render(); } catch { /* auth UI already cleared */ } }
  });
}
async function flushWorkspace() {
  await pendingWorkspace;
  if (workspaceFailed) { workspaceFailed = false; throw new Error('저장이 완료되지 않았어요. 최신 상태를 확인한 뒤 다시 시도해 주세요.'); }
}
function applyPacket(packet) {
  if (packet.ingredient_keys) S.keys = packet.ingredient_keys;
  if (packet.import_available !== undefined) S.importAvailable = packet.import_available;
  if (packet.workspace) {
    const w = packet.workspace; S.workspaceVersion = w.version;
    Object.assign(S, JSON.parse(JSON.stringify(w.state)));
  }
  if (packet.book) S.book = packet.book;
  if (packet.cooked) S.cooked = packet.cooked;
  if (packet.searches) S.searches = packet.searches;
  if (packet.session) {
    S.server = packet.session;
    const r = S.server.selected_recipe;
    S.selected = r;
    if (r && ['cooking', 'completed'].includes(S.server.cooking_status)) {
      const ids = (r._agent?.ingredients || []).map(i => i.ingredient_id);
      const old = S.cook;
      S.cook = { recipe: r, step: S.server.current_step_index || 0, prep: ids.map(id => S.server.prepared_ingredient_ids.includes(id)),
        used: old?.recipe?.recipe_id === r.recipe_id ? old.used : [], saved: S.book.some(b => b.recipe.recipe_id === r.recipe_id), logged: S.server.cooking_status === 'completed', note: S.server.last_feedback?.comment || '' };
      S.rating = S.server.last_feedback?.rating || 0;
    } else S.cook = null;
  }
  applyFridge();
}
async function refreshSession() { if (S.connected) { applyPacket(await api('/api/session')); render(); } }
async function agentAction(command) {
  if (mutationBusy) throw new Error('이전 요청을 처리 중이에요. 잠시 기다려 주세요.');
  mutationBusy = true;
  try {
    await flushWorkspace();
    const result = await api('/api/actions', { command, request_id: requestId(), session_id: S.server.id, expected_version: S.server.version });
    applyPacket(result);
    if (result.kind === 'validation_error') throw new Error(result.answer);
    return result;
  } catch (e) { if (e.status === 409) await refreshSession(); throw e; }
  finally { mutationBusy = false; }
}
function go(id) {
  if (id === 'A8' && S.server?.cooking_status !== 'completed') {
    agentAction({ action: 'finish' }).then(() => navigate('A8')).catch(e => toast(e.message)); return;
  }
  navigate(id);
}
function disconnect(message) {
  if (recognition) recognition.abort(); stopVoice();
  Object.assign(S, { connected: false, authError: message, token: '', server: null, profile: JSON.parse(JSON.stringify(DEF_PROFILE)), fridge: [[], [], [], []],
    stock: {}, aliases: {}, chat: [], book: [], cooked: [], searches: [], selected: null, cook: null, draft: null, recipes: null });
  renderConnection();
}
function renderConnection() {
  const main = $('#app');
  main.innerHTML = `<div class="sc"><div class="blk"><img class="logo" src="${LOGO}" alt="MATEat"><h3>요리 메이트 연결</h3><p role="status">${esc(S.authError || '계정과 저장한 정보를 확인하고 있어요…')}</p><button class="btn pri" data-connect>다시 연결</button>${S.status?.auth_mode === 'local' ? '<label class="lbl2" for="local-token">로컬 실행 접근 토큰</label><input class="in1" id="local-token" type="password" autocomplete="off"><button class="btn" data-local-connect>로컬 연결</button>' : '<p>학교 플랫폼에서 로그인한 상태로 앱을 열어 주세요.</p>'}</div></div>`;
}
async function connectApp() {
  try {
    S.status = await api('/api/status');
    applyPacket(await api('/api/session')); S.connected = true; S.authError = '';
    const opts = await api('/api/options'); S.options = opts; PRESET.tools = opts.tools.map(t => t.name);
    try { const legacy = JSON.parse(localStorage.getItem(STORE) || 'null'); S.legacy = S.importAvailable && legacy ? legacy : null; } catch { S.legacy = null; }
    S.cur = S.server.cooking_status === 'cooking' ? 'A6' : 'A1';
    applyFridge(); render(); await loadRecipes();
  } catch (e) { S.authError = e.message; S.connected = false; renderConnection(); }
}
function agentWarnings(recipe) {
  const info = recipe?._agent?.capabilities;
  if (!info) return '';
  return `<div class="callout"><p>출처 상태: ${info.review_status === 'reviewed' ? '검토 기록 있음' : '게시글별 검토 전'}</p>${(info.limitations || []).map(v => `<p>${esc(v)}</p>`).join('')}</div>`;
}
function stockEditor() {
  if (!S.sel) return '';
  const options = S.options.ingredients || [];
  const current = S.stock[S.keys[S.sel]];
  return `<div class="blk"><p>수량·단위를 입력한 재료만 정확한 차감을 시도할 수 있어요.</p><input class="in1" id="stock-q" type="number" min="0" step="any" value="${current ? esc(current.quantity) : ''}" placeholder="보유 수량"><input class="in1" id="stock-u" value="${current ? esc(current.unit) : ''}" placeholder="단위: 개, g, ml 등" maxlength="20"><button class="btn pri" data-act="stockSave">수량 저장</button><p>직접 입력한 이름을 표준 재료와 연결하려면 본인이 확인해 주세요.</p><select class="in1" id="stock-map"><option value="">연결할 재료 선택</option>${options.map(i => `<option value="${esc(i.id)}">${esc(i.name)}</option>`).join('')}</select><button class="btn" data-act="mapStock">확인하고 재료 연결</button></div>`;
}
async function act(action, target) {
  try {
    const d = target.dataset;
    if (action === 'askRecipe') {
      const recipe = S.recipes.find(r => r.recipe_name === d.name); if (!recipe) return;
      const res = await agentAction({ action: 'select', recipe_id: recipe.recipe_id });
      S.chat.push({ q: `${recipe.recipe_name} 레시피 보기`, status: 'ok', res }); go('A3'); return;
    }
    if (action === 'retry') { const turn = S.chat[+d.i]; turn.status = 'wait'; render(); await sendTurn(turn); return; }
    if (action === 'newChat') {
      await flushWorkspace(); applyPacket(await api('/api/reset', { request_id: requestId() })); S.chat = []; render(); return;
    }
    if (action === 'startCook') { await agentAction({ action: 'start' }); go('A6'); return; }
    if (action === 'resumeCooking') { await refreshSession(); go('A6'); return; }
    if (['prev','next','vprev','vnext'].includes(action)) {
      await agentAction({ action: action.endsWith('prev') ? 'previous' : 'next' });
      if (action.startsWith('v')) speakStep(); else render(true); return;
    }
    if (action === 'prep') {
      const i = +d.i, id = S.cook.recipe._agent.ingredients[i].ingredient_id;
      await agentAction({ action: 'prepare', prepare_ingredient_id: id, checked: !S.cook.prep[i] }); render(true); return;
    }
    if (action === 'agentConfirm' || action === 'agentCancel') {
      if (Number(d.version) !== S.server.version) throw new Error('이전 변경안은 만료됐어요. 최신 변경 내용을 확인해 주세요.');
      const res = await agentAction({ action: action === 'agentConfirm' ? 'confirm' : 'cancel' }); S.chat.push({ q: action === 'agentConfirm' ? '변경 적용' : '변경 취소', status: 'ok', res }); render(); return;
    }
    if (['ingredientOptions','ingredientSkip','ingredientSubstitute','ingredientShop'].includes(action)) {
      const command = { action: { ingredientOptions: 'ingredient_options', ingredientSkip: 'skip', ingredientSubstitute: 'substitute', ingredientShop: 'shop' }[action], ingredient_id: d.id };
      if (d.replacement) command.replacement_ingredient_id = d.replacement;
      const res = await agentAction(command);
      S.chat.push({ q: '재료 옵션 확인', status: 'ok', res }); go('A3');
      if (res.kind === 'shopping_link') {
        const link = document.createElement('a'); link.href = res.shopping_url; link.textContent = '네이버 쇼핑 검색 열기'; link.target = '_blank'; link.rel = 'noopener noreferrer'; $('#chatsc .chat').appendChild(link);
      }
      return;
    }
    if (action === 'star') { await agentAction({ action: 'feedback', rating: +d.n }); render(true); return; }
    if (action === 'saveBook') {
      const note = ($('#fb')?.value || '').trim();
      if (note || S.rating) await agentAction({ action: 'feedback', comment: note || undefined, rating: S.rating || undefined });
      await agentAction({ action: 'save_recipe', comment: note }); toast('레시피북에 저장했어요'); render(true); return;
    }
    if (action === 'openBook') { const r = S.book[+d.i].recipe; await agentAction({ action: 'select', recipe_id: r.recipe_id }); S.from = 'B7'; go('A5'); return; }
    if (action === 'delBook') { applyPacket(await api(`/api/book/${encodeURIComponent(S.book[+d.i].recipe.recipe_id)}`, undefined, 'DELETE')); render(true); return; }
    if (action === 'hclear' || action === 'hdel') {
      const query = action === 'hdel' ? `?query=${encodeURIComponent(S.searches[+d.i].q)}` : '';
      const result = await api('/api/searches' + query, undefined, 'DELETE'); S.searches = result.searches; render(); return;
    }
    if (action === 'stockSave') {
      const n = Number($('#stock-q').value), unit = $('#stock-u').value.trim();
      if (!$('#stock-q').value || !Number.isFinite(n) || n < 0 || !unit) throw new Error('수량과 단위를 입력해 주세요.');
      const key = await ingredientKey(S.sel); S.stock[key] = { quantity: n, unit }; save(); await flushWorkspace(); toast('수량을 저장했어요'); return;
    }
    if (action === 'mapStock') {
      const id = $('#stock-map').value; if (!id || !confirm(`${S.sel}을(를) 선택한 표준 재료와 연결할까요?`)) return;
      await flushWorkspace();
      const result = await api('/api/map-ingredient', { request_id: requestId(), expected_version: S.workspaceVersion, name: S.sel, target_id: id, confirmed: true });
      applyPacket(result); toast('재료 연결을 저장했어요'); render(true); return;
    }
    if (action === 'consumeStock') {
      const ids = S.cook.recipe._agent.ingredients.filter(i => S.cook.used.includes(canon(i.name))).map(i => i.ingredient_id);
      await agentAction({ action: 'consume', consumption_ingredient_ids: ids }); toast('선택한 수량을 차감했어요'); render(true); return;
    }
    if (action === 'listenCommand') { listenCommand(); return; }
    if (action === 'importLegacy') { await importLegacy(); return; }
    if (action === 'quantityPreview') {
      const servings = Number($('#servings-preview').value);
      if (!Number.isInteger(servings) || servings < 1 || servings > 100) throw new Error('1~100인분을 입력해 주세요.');
      await flushWorkspace();
      const result = await api(`/api/quantities?servings=${servings}`);
      if (result.recipe_id !== S.selected.recipe_id) throw new Error('선택한 요리가 변경됐어요. 다시 확인해 주세요.');
      const panel = document.createElement('dialog'); panel.className = 'history-dialog';
      panel.innerHTML = `<h3>${servings}인분 재료 계산</h3><ul>${result.items.map(i => `<li>${esc(i.name)}: ${esc(i.required_quantity)} ${esc(i.unit)}</li>`).join('')}</ul><p>원본·조리 단계·재고는 바꾸지 않았어요. 재료별 손질·조리 적합성을 확인해 주세요.</p><button class="btn" data-close-preview>닫기</button>`;
      panel.addEventListener('close', () => panel.remove(), { once: true });
      panel.querySelector('[data-close-preview]').addEventListener('click', () => panel.close());
      document.body.appendChild(panel); panel.showModal(); return;
    }
    if (action === 'readHistory') {
      const result = await api(`/api/history/${encodeURIComponent(d.run)}`);
      const panel = document.createElement('dialog'); panel.className = 'history-dialog';
      panel.innerHTML = `<h3>${esc(result.recipe.recipe_name)}</h3><p>${esc(dateLabel(result.completed_at))} · 저장 당시 조리 기록</p><ol>${(result.recipe.steps || []).map(s => `<li>${esc(s.text)}</li>`).join('')}</ol><button class="btn" data-close-history>닫기</button>`;
      panel.querySelector('[data-close-history]').addEventListener('click', () => { panel.close(); panel.remove(); });
      document.body.appendChild(panel); panel.showModal(); return;
    }
    if (action === 'sessions') {
      const result = await api('/api/sessions');
      const rows = result.items || []; if (!rows.length) { toast('이전 대화가 없어요'); return; }
      const choice = prompt(rows.map((r, i) => `${i + 1}. ${r.title || r.selected_recipe_title || r.session_id || r.id}`).join('\n') + '\n이어갈 번호를 입력하세요.');
      const row = rows[Number(choice) - 1]; if (!row) return;
      applyPacket(await api(`/api/sessions/${encodeURIComponent(row.session_id || row.id)}/resume`, {}));
      S.chat = []; go(S.server.cooking_status === 'cooking' ? 'A6' : S.selected ? 'A5' : 'A1'); return;
    }
    localAct(action, target);
    if (['psave','addIng','removeItem','toggleFridge','stockSave','mapStock'].includes(action)) { await flushWorkspace(); await loadRecipes(true); }
  } catch (e) { toast(e.message); }
}
async function importLegacy() {
  const old = S.legacy;
  if (!old || !confirm(`이 기기에 저장된 자료가 본인 자료인가요?\n냉장고·프로필·디자인과 레시피북/완료 목록을 가져옵니다. 예시 재료·과거 시각은 가져오지 않아요.\n서버에 이미 저장한 자료는 덮어쓰지 않습니다.`)) return;
  const profile = { ...JSON.parse(JSON.stringify(DEF_PROFILE)), ...(old.profile || {}), tools: old.profile?.tools || [] };
  const state = { fridgeOn: !!old.fridgeOn, fridge: old.fridgeSample ? [[], [], [], []] : (old.fridge || [[], [], [], []]), fridgeSample: false,
    ext: old.ext || { c: 0, p: 'solid' }, int: old.int || { c: 1, p: 'solid' }, profile, stock: {}, aliases: {} };
  const book = (old.book || []).filter(b => S.recipes?.some(r => r.recipe_id === b.recipe.recipe_id)).map(b => ({ recipe_id: b.recipe.recipe_id, note: b.note || '' }));
  applyPacket(await api('/api/import', { request_id: requestId(), expected_version: S.workspaceVersion, confirmed_owner: true, state, book, cooked: old.cooked || [], searches: (old.searches || []).map(q => q.q).filter(q => typeof q === 'string').slice(0,50) }));
  S.legacy = null; toast('확인한 자료를 가져왔어요'); render(); await loadRecipes(true);
}
function listenCommand() {
  const Engine = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Engine) { toast('이 브라우저는 음성 명령을 지원하지 않아요. 버튼은 사용할 수 있어요.'); return; }
  if (recognition) recognition.abort(); recognition = new Engine(); recognition.lang = 'ko-KR'; recognition.continuous = false;
  recognition.onresult = async event => {
    const words = event.results[0][0].transcript.replace(/\s+/g, '');
    const command = /다음/.test(words) ? 'next' : /이전/.test(words) ? 'previous' : /다시|반복/.test(words) ? 'repeat' : null;
    if (!command) { toast('다음·이전·다시 중 하나를 말해 주세요.'); return; }
    try { await agentAction({ action: command }); speakStep(); } catch (e) { toast(e.message); }
  };
  recognition.onerror = () => toast('마이크를 사용할 수 없어요. 권한을 확인하거나 버튼을 사용해 주세요.');
  recognition.start(); toast('다음·이전·다시 중 하나를 말해 주세요');
}
document.addEventListener('click', event => {
  if (event.target.closest('[data-connect]')) connectApp();
  if (event.target.closest('[data-local-connect]')) { S.token = $('#local-token').value; connectApp(); }
});

fitViewport(); renderConnection(); connectApp();
