/* MATEat 화면: MATEAT_Prototype_Stage의 19개 화면(S0, A1~A8, B1~B7, C1~C3)을 서버 API에 연결합니다.
   계정·냉장고·요리 노트는 서버가 저장하고, 검색 기록만 이 브라우저에 계정별로 저장합니다. */
'use strict';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s ?? '').replace(/\s+/g, '').toLowerCase();
const clone = o => JSON.parse(JSON.stringify(o));
const day = v => new Date(v).toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' });

// 받침에 맞는 조사: josa('두부','을','를') → 두부를, josa('오겹살','으로','로') → 오겹살로
const josa = (w, a, b) => { const c = w.charCodeAt(w.length - 1) - 0xAC00, f = c >= 0 && c < 11172 ? c % 28 : 0; return w + (f && !(a === '으로' && f === 8) ? a : b); };

/* ---------- 아이콘 ---------- */
const svg = (p, s = 20) => `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const P = { search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>', back: '<path d="M15 5l-7 7 7 7"/>', chev: '<path d="M9 5l7 7-7 7"/>', down: '<path d="M5 9l7 7 7-7"/>', aeo: '<path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z"/>', fridge: '<rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M6 10h12M9 6v1.5M9 13v3"/>', book: '<path d="M5 4h10a3 3 0 013 3v13H8a3 3 0 01-3-3z"/><path d="M5 17a3 3 0 013-3h10"/>', user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>', send: '<path d="M5 12h14M13 6l6 6-6 6"/>', check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>', plus: '<path d="M12 5v14M5 12h14"/>', mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/>', pause: '<path d="M8 5v14M16 5v14"/>', replay: '<path d="M4 12a8 8 0 108-8H8M8 4L5 7l3 3"/>', clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', x: '<path d="M6 6l12 12M18 6L6 18"/>', src: '<path d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"/>', ext: '<path d="M7 17 17 7M8 7h9v9"/>' };
const STAR = '<svg viewBox="0 0 24 24" width="36" height="36" aria-hidden="true"><path d="M12 2.8l2.8 6 6.5.8-4.8 4.5 1.3 6.5L12 17.4 6.2 20.6l1.3-6.5L2.7 9.6l6.5-.8z"/></svg>';

/* ---------- 재료 그림과 목록 ---------- */
const ICON = { 콩나물: '🌱', 참치캔: '🥫', 밥: '🍚', 쌀: '🍚', 계란: '🥚', 달걀: '🥚', 김치: '🌶️', 고추: '🌶️', 고춧가루: '🌶️', 양파: '🧅', 대파: '🌿', 쪽파: '🌿', 파슬리: '🌿', 마늘: '🧄', 당근: '🥕', 감자: '🥔', 토마토: '🍅', 오이: '🥒', 애호박: '🥒', 단호박: '🎃', 호박잎: '🍃', 양배추: '🥬', 배추: '🥬', 청경채: '🥬', 상추: '🥬', 시금치: '🥬', 무: '🥬', 숙주: '🌱', 브로콜리: '🥦', 버섯: '🍄', 옥수수: '🌽', 가지: '🍆', 파프리카: '🫑', 피망: '🫑', 두부: '🧊', 소고기: '🥩', 돼지고기: '🥓', 닭고기: '🍗', 오리고기: '🍗', 소시지: '🌭', 스팸: '🥫', 햄: '🍖', 베이컨: '🥓', 우유: '🥛', 요거트: '🥛', 생크림: '🥛', 치즈: '🧀', 버터: '🧈', 새우: '🍤', 연어: '🐟', 참치: '🐟', 멸치: '🐟', 오징어: '🦑', 명란젓: '🐟', 어묵: '🍢', 조개: '🦪', 김: '🍙', 다시마: '🌿', 면: '🍜', 떡: '🍡', 빵: '🍞', 밀가루: '🌾', 박력분: '🌾', 강력분: '🌾', 부침가루: '🌾', 사과: '🍎', 배: '🍐', 복숭아: '🍑', 오렌지: '🍊', 귤: '🍊', 포도: '🍇', 레몬: '🍋', 블루베리: '🫐', 딸기: '🍓', 바나나: '🍌', 수박: '🍉', 간장: '🍶', 된장: '🍯', 고추장: '🍯', 쌈장: '🍯', 꿀: '🍯', 올리고당: '🍯', 참기름: '🍶', 들기름: '🍶', 식용유: '🍶', 오일: '🫒', 식초: '🍶', 맛술: '🍶', 미림: '🍶', 설탕: '🧂', 소금: '🧂', 후추: '🧂', 깨: '🌾', 육수: '🍲', 소스: '🥫', 아몬드: '🥜', 견과: '🥜', 땅콩: '🥜', 물: '💧' };
const ICON_KEYS = Object.keys(ICON).sort((a, b) => b.length - a.length);
const icoFor = name => { const n = norm(name), k = ICON_KEYS.find(k => k.length > 1 ? n.includes(k) : n === k || n.endsWith(k)); return k ? ICON[k] : '🍽️'; };
const CATS = {
  '과일': ['사과', '복숭아', '오렌지', '귤', '포도', '레몬', '블루베리', '딸기', '바나나', '배'],
  '채소': ['당근', '양배추', '브로콜리', '양파', '감자', '토마토', '오이', '마늘', '버섯', '파프리카', '대파', '쪽파', '애호박', '숙주'],
  '육류': ['소고기', '돼지고기', '닭고기', '소시지', '스팸', '햄', '베이컨', '오리고기'],
  '유제품·계란': ['우유', '치즈', '요거트', '버터', '계란', '생크림'],
  '해산물': ['새우', '연어', '오징어', '참치', '명란젓', '어묵', '조개', '김'],
  '곡물·면': ['밥', '라면', '식빵', '가래떡', '소면', '박력분'],
  '양념·기타': ['김치', '두부', '간장', '고추장', '된장', '참기름', '식용유', '설탕', '고춧가루', '올리브오일'],
};
const FRIDGE_GROUPS = {
  '육류·수산물': ['돼지고기', '소고기', '닭고기', '오리고기', '삼겹살', '돼지목살', '새우', '연어', '오징어', '참치', '조개', '멸치', '고등어', '바지락', '전복', '게살'],
  '채소·버섯': [...CATS.채소, '콩나물', '주키니', '쥬키니', '주키니호박', '쥬키니호박', '양송이', '가지', '배추', '청경채', '상추', '시금치', '무', '호박', '옥수수', '고구마', '피망', '고추'],
  '계란·콩류·유제품': [...CATS['유제품·계란'], '달걀', '계란 흰자', '계란 노른자', '두부', '콩', '검은콩', '병아리콩', '두유', '요구르트'],
  '과일': [...CATS.과일, '수박', '파인애플', '망고', '키위', '라임', '참외'],
  '곡류·면류': [...CATS['곡물·면'], '쌀', '현미', '현미밥', '밀가루', '강력분', '부침가루', '중면', '파스타면', '스파게티면', '당면', '우동면', '빵'],
  '가공·저장식품': ['김치', '햄', '소시지', '스팸', '베이컨', '만두', '통조림', '참치캔', '어묵', '명란젓', '김', '김가루', '다시마', '단무지', '피클'],
  '양념·소스': ['간장', '진간장', '양조간장', '소금', '설탕', '식용유', '참기름', '들기름', '고춧가루', '고추장', '된장', '후추', '식초', '굴소스', '소스', '올리브오일', '카놀라오일', '올리고당', '참치액', '맛술', '청주', '미림', '꿀', '케첩', '마요네즈', '쌈장'],
  '기타': [],
};
const fridgeCategoryByName = new Map(Object.entries(FRIDGE_GROUPS)
  .flatMap(([category, names]) => names.map(name => [norm(name), category])));
const fridgeCategorySuffixes = [...fridgeCategoryByName.keys()].filter(name => name.length > 1)
  .sort((a, b) => b.length - a.length);
const fridgeSort = new Intl.Collator('ko');
function fridgeCategory(name) {
  const key = norm(name);
  return fridgeCategoryByName.get(key) ??
    fridgeCategoryByName.get(fridgeCategorySuffixes.find(suffix => key.endsWith(suffix))) ?? '기타';
}
const UNITS = ['g', 'kg', 'ml', 'L', '개', '팩'];
const shopUrl = name => 'https://shopping.naver.com/logistics/search?q=' + encodeURIComponent(name) + '&queryType=ac&tomorrowArrival=true&guaranteedDays=1';

/* ---------- 프로필과 냉장고 디자인 ---------- */
const PRESET = { diet: ['채식', '비건', '페스코', '저탄수'], allergy: ['견과류', '유제품', '계란', '해산물', '글루텐'], liked: ['김치찌개', '비빔밥', '볶음밥', '불고기', '파스타', '디저트'], disliked: ['오이', '고수', '가지', '당근', '버섯'], available_ingredients: ['밥','계란','김치','두부','양파','스팸'] };
const SEG = { exp: ['초보', '중급', '고급'], time: ['상관없음', '15분 이내', '30분 이내', '60분 이내'], gender: ['남성', '여성', '기타'], age: ['10대', '20대', '30대', '40대', '50대', '60대 이상'], household: ['1인', '2인', '3인', '4인', '5인 이상'] };
const SWATCH = [['크림', '#efe7cf', '#d9cc9f'], ['아이보리', '#f7f1e5', '#e2d5bc'], ['세이지', '#d3dfc4', '#a4b792'], ['올리브', '#d6d6a6', '#a9a96c'], ['피치', '#f9dcc2', '#eebc92'], ['핑크', '#f3d4d0', '#dba5a1'], ['레드', '#e84138', '#b92f28'], ['토프', '#d3c8ba', '#a99b89']];
const PATS = [['solid', '단색'], ['stripes', '줄무늬'], ['dots', '물방울'], ['stars', '별']];
const patCss = (base, ink, p) => { const i = ink.replace('#', '%23');
  if (p === 'stripes') return `repeating-linear-gradient(90deg,${base} 0 14px,${ink} 14px 28px)`;
  if (p === 'dots') return `radial-gradient(circle,${ink} 4.5px,transparent 5.5px) 0 0/26px 26px,${base}`;
  if (p === 'stars') return `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='30' height='30'%3E%3Cpolygon points='15,4 17.6,11 25,11.3 19.2,16 21.2,23.2 15,19 8.8,23.2 10.8,16 5,11.3 12.4,11' fill='${i}'/%3E%3C/svg%3E") 0 0/30px 30px,${base}`;
  return base; };
const DESIGN = { logo: true, ext: { c: 0, p: 'solid' }, int: { c: 1, p: 'solid' } };

/* ---------- 상태 ---------- */
const RECENT_ACCOUNT_KEY = 'mateat.recentAccounts';
function readRecentAccounts() {
  try {
    const accounts = JSON.parse(sessionStorage.getItem(RECENT_ACCOUNT_KEY) || '[]');
    return Array.isArray(accounts) ? accounts.filter(account => account && typeof account.name === 'string' && /^[a-z0-9_]{3,20}$/.test(account.username)).slice(-2) : [];
  } catch { return []; }
}
const S = { cur: 'S0', fridgeOn: false, user: null, items: [], design: clone(DESIGN), draftDesign: null, target: 'ext', cuisines: [],
  favoriteIds: [], favoriteBusy: [], home: null, homeErr: null, browse: null, browseErr: null, browseLoading: false, browseRequest: 0, browseFilters:{category:'all',cuisine:'all',minutes:'0',difficulty:'all',q:''}, chat: [], chatThreads: [], chatId: null, busy: false, selected: null, from: 'A3', cook: null, mods: {}, voice: { paused: false, speaking: false },
  cat: '채소', add: null, sel: null, fridgeList: false, fridgeOrder: 'name', banner: null, newItem: null, book: null, bookTab: 'saved', draft: null, history: null, historyErr: null, authErr: '', authName: '', authBusy: false, recentAccounts: readRecentAccounts(), cartSelected: new Set(), cartPurchase: [] };

const CHAT_STREAM = 'application/x-ndjson';
async function readChatStream(response, onProgress) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffered = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffered += decoder.decode(value, { stream: true });
      const lines = buffered.split('\n');
      buffered = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const message = JSON.parse(line);
        if (message.event === 'progress') onProgress(message.stage);
        if (message.event === 'response') return message;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  throw Error('채팅 응답이 중간에 끊겼어요. 다시 시도해 주세요.');
}
async function api(path, data, onProgress) {
  let res;
  const headers = { 'Content-Type': 'application/json', 'X-Lang': I18N.lang };
  if (onProgress) headers.Accept = CHAT_STREAM;
  try { res = await fetch(path, data === undefined ? {} : { method: 'POST', headers, body: JSON.stringify(data) }); }
  catch { throw Error('서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.'); }
  let status = res.status, body = {};
  if (onProgress && res.ok && res.headers.get('Content-Type')?.startsWith(CHAT_STREAM)) {
    try { ({ status, body } = await readChatStream(res, onProgress)); }
    catch { throw Error('채팅 응답이 중간에 끊겼어요. 다시 시도해 주세요.'); }
  } else {
    try { body = await res.json(); } catch { /* 빈 응답 */ }
  }
  if (status === 401 && S.user && !['/api/me', '/api/onboarding'].includes(path)) loadMe().then(() => render(true), () => {});
  if (status < 200 || status >= 300) throw Object.assign(Error(body.error || '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.'), { status });
  return body;
}
function applyAccount(d) { if (d.language) I18N.set(d.language); S.speech = !!d.speech; S.user = d.user; S.favoriteIds = d.favorite_ids || []; S.cuisines = d.cuisines; S.design = { ...clone(DESIGN), ...d.design }; setItems(d.items); applyFridge(); S.home = null; S.browse=null; S.browseRequest++; S.browseFilters={category:'all',cuisine:'all',minutes:'0',difficulty:'all',q:''}; S.history = null; S.book = null; }
async function loadMe() { applyAccount(await api('/api/me')); }
function setItems(items) {
  S.items = items;
  missing.clear();
}
function fridgeShelves() {
  const shelves = new Map(Object.keys(FRIDGE_GROUPS).map(category => [category, []]));
  for (const {name} of S.items) shelves.get(fridgeCategory(name)).push(name);
  for (const names of shelves.values()) names.sort(fridgeSort.compare);
  return [...shelves];
}
const itemOf = name => S.items.find(i => i.name === name);
const amountText = i => i ? `${i.amount}${i.unit}` : '';

/* ---------- 검색 기록(이 브라우저에 계정별로) ---------- */
const searchKey = () => `mateat.searches.${S.user.username}`;
function searches() { try { return S.user ? JSON.parse(localStorage.getItem(searchKey()) || '[]') : []; } catch { return []; } }
function setSearches(list) { try { localStorage.setItem(searchKey(), JSON.stringify(list.slice(0, 30))); } catch { /* 저장할 수 없으면 기록하지 않음 */ } }

/* ---------- 레시피 표시 ---------- */
const timeEstimate = r => !r.time.time_known && r.time_estimate?.status === 'estimated' ? r.time_estimate : null;
const minuteText = value => {
  if (value == null || !Number.isFinite(Number(value)) || Number(value) < 0) return '시간 미확인';
  const totalSeconds = Math.round(Number(value) * 60), minutes = Math.floor(totalSeconds / 60), seconds = totalSeconds % 60;
  return seconds ? `${minutes ? minutes + '분 ' : ''}${seconds}초` : `${minutes}분`;
};
const timeRange = (lo, hi) => {
  if (hi == null || lo === hi) return minuteText(lo);
  return Number.isInteger(lo) && Number.isInteger(hi) ? `${lo}~${hi}분` : `${minuteText(lo)}~${minuteText(hi)}`;
};
const timeText = r => timeEstimate(r) ? `예상 ${timeRange(r.time_estimate.cooking_minutes_min, r.time_estimate.cooking_minutes_max)}` : r.time.time_known ? minuteText(r.time.minutes) : r.time.minutes ? `${minuteText(r.time.minutes)} 이상` : '시간 미확인';
const waitTypes = {maturation:'Aging', pickling:'Pickling', soaking:'Soaking', thawing:'Thawing',
  fermentation:'Fermentation', cooling:'Cooling', resting:'Resting', other:'Other wait', unknown:'Unspecified wait'};
const waitLabel = w => I18N.lang === 'en' ? (w.label && I18N.cachedEnglish(w.label)) || waitTypes[w.type] || 'Extra wait' : w.label;
const waitingLine = (r, detailed = false) => {
  const e = timeEstimate(r); if (!e) return '';
  const items = (e.waiting_details || []).filter(w => Number.isFinite(w.minutes_min) && Number.isFinite(w.minutes_max) && w.minutes_min >= 0 && w.minutes_max >= w.minutes_min);
  const lo = items.length ? items.reduce((n,w) => n + w.minutes_min, 0) : e.waiting_minutes_min;
  const hi = items.length ? items.reduce((n,w) => n + w.minutes_max, 0) : e.waiting_minutes_max;
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || lo < 0 || hi < lo || hi <= 0) return '';
  const summary = `<p class="time-waiting">별도: ${timeRange(lo, hi)}</p>`;
  if (!detailed) return summary;
  const details = items.length ? `<p class="time-waiting">${items.map(w =>
    `${esc(waitLabel(w))} ${I18N.t(timeRange(w.minutes_min, w.minutes_max))}`).join(' · ')}</p>` : '';
  return summary + details + '<p class="time-waiting">별도 시간은 조리 시간에 포함되지 않아요. 여러 대기는 항목별 합산이며, 동시에 진행하면 실제 소요는 달라질 수 있어요.</p>';
};
const timeInfoLink = r => timeEstimate(r) ? `<button class="time-info-link" data-act="timeInfo" data-r="${esc(r.recipe_id)}">시간 안내 ⓘ</button>` : '';
const timeBasisLabel = kind => ({source_explicit:'원문 명시', model_estimated:'AI 예상', mixed:'원문 시간 + AI 예상', not_applicable:'대기 없음', unknown:'확인 필요'})[kind] || '출처 미분류';
function showTimeInfo(r, trigger) {
  const e = timeEstimate(r); if (!e) return;
  const dialog = document.createElement('dialog'); dialog.className = 'recipe-time-dialog'; dialog.setAttribute('aria-label', '시간 안내');
  const basis = e.time_basis?.cooking?.kind;
  dialog.innerHTML = `<div class="time-dialog-heading"><h3>시간 안내</h3><button class="ib" data-act="closeTimeInfo" aria-label="시간 안내 닫기">${svg(P.x, 18)}</button></div>
    <p>조리 시간은 손질·준비를 포함한 AI 예상이에요. 별도 시간은 조리 시간에 포함되지 않으며, 대기 항목별 합산이에요. 동시에 진행하면 실제 소요는 달라질 수 있어요.</p>
    <div class="time-basis-row"><b>조리 ${timeRange(e.cooking_minutes_min,e.cooking_minutes_max)}</b><span class="time-estimate-badge">${timeBasisLabel(basis)}</span><p>${esc(e.time_basis?.cooking?.reason || e.reason || '')}</p></div>
    ${(e.waiting_details || []).map(w => `<div class="time-basis-row"><b>${esc(waitLabel(w))} · ${I18N.t(timeRange(w.minutes_min,w.minutes_max))}</b><span class="time-estimate-badge">${timeBasisLabel(w.time_basis)}</span><blockquote>${esc(w.evidence_text)}</blockquote></div>`).join('')}
    <details><summary>이 예상의 가정 보기</summary><ul>${(e.assumptions || []).map(a => `<li>${esc(a)}</li>`).join('')}</ul></details>
    <p class="time-basis-note">원문 명시 구분은 저장된 추출 단계 기준이며, 실제 조리 시간의 정확성을 보증하지 않아요. 이 예상값으로 타이머를 자동 설정하지 않아요.</p>`;
  dialog.addEventListener('close', () => { dialog.remove(); if (trigger?.isConnected) trigger.focus(); });
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
  app.append(dialog); dialog.showModal();
}
const servText = r => (r.servings && r.servings.raw) || '';
const diffClass = d => d==='하'?'easy':d==='상'?'hard':d==='中'||d==='중'?'medium':'unknown';
const metaRow = r => `<div class="mt2"><span class="tm">${svg(P.clock, 15)}${timeText(r)}</span>${timeEstimate(r) ? '<span class="time-estimate-badge">AI 예상</span>' : ''}${r.difficulty ? `<span class="df ${diffClass(r.difficulty)}">난이도 ${esc(r.difficulty)}</span>` : ''}</div>${waitingLine(r)}`;
const TONES = ['#F4E4C1', '#DFE7D2', '#F9DEC6', '#EFDAD5', '#F7D5CA', '#E6E6D2', '#E3EAD3', '#F3E2C8', '#F7DCCF'];
const MAIN = [[/비빔밥|덮밥|볶음밥|밥$/, '🍚'], [/찌개|국|탕|전골/, '🍲'], [/카스테라|케이크|타르트|빵|쿠키|디저트/, '🍰'], [/떡볶이|떡/, '🍡'], [/닭|강정/, '🍗'], [/불고기|고기|스테이크|갈비/, '🥩'], [/새우/, '🍤'], [/나물|무침|샐러드/, '🥗'], [/면|국수|파스타/, '🍜'], [/전$|부침/, '🥞'], [/볶음/, '🍳']];
const mainEmoji = r => (MAIN.find(([re]) => re.test(r.recipe_name)) || MAIN.find(([re]) => re.test(r.category || '')) || [0, '🍽️'])[1];
const tone = r => { let h = 0; for (const c of r.recipe_id) h = (h * 31 + c.charCodeAt(0)) >>> 0; return TONES[h % TONES.length]; };
function scene(r, h, pl, k = 1, cls = '') {
  const sats = [...new Set(r.art.map(icoFor).filter(e => !'🍽️💧🧂'.includes(e)))].slice(0, 4);
  while (sats.length < 4) sats.push(['🌿', '🍃', '✨', '🌱'][sats.length]);
  return `<div class="fl ${cls}" style="--tone:${tone(r)};--h:${h}px;--pl:${pl}px;--k:${k}" aria-hidden="true">${sats.map((e, i) => `<i class="sat" style="left:${[8, 79, 8, 79][i]}%;top:${[10, 10, 68, 68][i]}%;--r:${[-16, 18, 12, -14][i]}deg;--z:24px">${e}</i>`).join('')}<span class="plate"><span>${mainEmoji(r)}</span></span></div>`;
}
function srcRow(r) { const s = r.source || {}, who = esc(s.post_author || '네이버 블로그') + (s.is_naver_mate ? ' · 네이버 메이트' : '');
  return (/^https?:\/\//i.test(s.url || '') ? `<p class="src">${svg(P.src, 15)}<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">출처: <b>${who}</b> ${svg(P.ext, 13)}</a></p>` : `<p class="src">${svg(P.src, 15)}<span class="na">원문 링크가 없어요</span></p>`) + '<p class="src mtn">AI로 번역했어요. 알레르기 성분은 원문을 꼭 확인하세요.</p>'; }
function dietNote(r) { if (!r.diet || r.diet.status === 'ok') return '';
  const bad = r.diet.status === 'blocked';
  return `<div class="dietn ${bad ? 'bad' : ''}"><b>${bad ? '내 알레르기·식단에 맞지 않아요' : '성분 확인이 필요해요'}</b>${esc(r.diet.reasons.join(', '))}<small>재료 이름으로 판단했어요. 제품 성분표와 원문을 꼭 확인하세요.</small></div>`; }

/* ---------- 부족한 재료 구매 링크 ---------- */
const missing = new Set();  // 서버가 부족하다고 계산한 재료. 냉장고가 바뀌면 비웁니다.
const shopLink = name => `<a href="${shopUrl(name)}" target="_blank" rel="noopener noreferrer" title="네이버 쇼핑에서 ${esc(name)} 찾기">${esc(name)}</a>`;
// 쉼표·콜론·줄 시작 등으로 구분된 항목이 재료 이름일 때만 링크로 바꿉니다('명란 비빔밥' 안의 '밥'은 제외).
function linkify(text) {
  const ko = new Map([...missing].flatMap(n => [[I18N.t(n).toLowerCase(), n], [n, n]])), names = [...ko.keys()].sort((a, b) => b.length - a.length).map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  if (!names.length) return esc(text);
  const re = new RegExp('(^|[,:·•\\n(]\\s*|[-–—]\\s+|\\d\\.\\s+)(' + names.join('|') + ')(?=\\s*(?:$|[,\\n()·.]|\\d|없음|부족|is missing|missing|short))', 'gi');
  let out = '', last = 0;
  for (const m of text.matchAll(re)) { const at = m.index + m[1].length; out += esc(text.slice(last, at)) + shopLink(ko.get(m[2].toLowerCase()) || m[2]); last = at + m[2].length; }
  return out + esc(text.slice(last));
}
const fmt = text => text.replace(/^#{1,6}\s+(.+)$/gm, (_, t) => '**' + t.replace(/\*\*/g, '') + '**').split(/\*\*(.+?)\*\*/gs).map((p, i) => i % 2 ? `<b>${linkify(p)}</b>` : linkify(p)).join('').replace(/\n/g, '<br>');
const noteMissing = row => { for (const n of (row && row.missing) || []) missing.add(n); };

/* ---------- 공통 조각 ---------- */
const pageHeader = (title, showRecent = false, left = '<span class="sp" aria-hidden="true"></span>') => `<header class="topbar">${showRecent ? recentChatButton('sp') : left}<h4 class="page-header-title">${esc(title)}</h4><button class="sp langb" data-act="lang" aria-label="한국어·영어 바꾸기" translate="no"><span class="ko">EN</span><span class="en">한</span></button></header>`;
const langSeg = () => `<div class="segf langs" role="group" aria-label="언어">${[['ko', '한국어'], ['en', 'English']].map(([v, l]) => `<button data-act="lang" data-v="${v}" translate="no" lang="${v}">${l}</button>`).join('')}</div>`;
const nav = a => `<nav class="nav" aria-label="메인 메뉴">${[['A1', 'Chat', 'aeo'], ['B1', '내 냉장고', 'fridge'], ['B7', '요리 노트', 'book'], ['C1', '프로필', 'user']].map(([id, l, ic]) => `<button class="${a === id ? 'on' : ''}" data-go="${id}" ${a === id ? 'aria-current="page"' : ''}><span>${svg(P[ic], 20)}</span>${l}</button>`).join('')}</nav>`;
const hd = (t, back, right = '') => `<div class="hd"><button class="ib" data-go="${back}" aria-label="뒤로">${svg(P.back)}</button><h4>${esc(t)}</h4>${right}</div>`;
const fchip = () => `<button class="fchip ${S.fridgeOn ? 'on' : 'off'}" data-act="toggleFridge" aria-pressed="${S.fridgeOn}">내 냉장고: ${S.fridgeOn ? 'ON' : 'OFF'}</button>`;
const emp = (t, s, extra = '') => `<div class="emp"><b>${t}</b>${s}${extra}</div>`;
const myName = () => S.user ? S.user.profile.name || S.user.username : '';
const ini = () => esc((myName()[0] || 'M').toUpperCase());
const avatarMarkup = (photo=S.user?.profile?.avatar) => photo && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(photo) ? `<img class="profile-photo" src="${photo}" alt="프로필 사진">` : ini();
const loginHint = what => emp('로그인이 필요해요', what, '<br><br><button class="btn pri sm2" data-go="C1">로그인하러 가기</button>');
const askBar = (id, form, ph) => `<form class="ask" data-form="${form}"><input id="${id}" type="text" placeholder="${ph}" aria-label="${ph}" maxlength="1200" autocomplete="off" enterkeyhint="send" ${S.busy ? 'disabled' : ''}>${micB(form)}<button type="submit" aria-label="보내기" ${S.busy ? 'disabled' : ''}>${svg(P.send, 18)}</button></form>`;

/* 최근 대화: 로그인 계정의 서버 기록을 조회하며 체험 계정은 임시 보관한다. */

const recentChatButton = (extra = '') => `<button class="ib recent-chat-trigger ${extra}" data-act="recentChats" aria-label="최근 채팅" aria-haspopup="dialog" ${S.busy ? 'disabled' : ''}>${svg('<path d="M4 6h16M4 12h16M4 18h10"/>')}</button>`;
function keepChatThread(q) {
  if (!S.chatId) {
    S.chatId = crypto.randomUUID();
    S.chatThreads.push({id:S.chatId, title:q.slice(0,64), updated:Date.now(), turns:S.chat});
  }
  const thread = S.chatThreads.find(t => t.id === S.chatId);
  if (thread) thread.updated = Date.now();
}
function closeRecentChats() { $('#recent-chat-dialog')?.close(); }
async function showRecentChats(trigger) {
  if (S.busy) return;
  $('#recent-chat-dialog')?.remove();
  const dialog = document.createElement('dialog');
  dialog.id = 'recent-chat-dialog'; dialog.className = 'recent-chat-dialog';
  dialog.setAttribute('aria-labelledby', 'recent-chat-title');
  dialog.innerHTML = `<header class="recent-chat-heading"><div><small>MATEAT</small><h2 id="recent-chat-title">최근 채팅</h2></div><button class="ib" data-act="closeRecentChats" aria-label="최근 채팅 닫기">${svg(P.x)}</button></header>
    <button class="btn pri recent-chat-new" data-act="newChat">${svg(P.plus)} 새 채팅</button>
    <nav class="recent-chat-list" aria-label="최근 대화 목록"><p class="recent-chat-empty" role="status">대화를 불러오고 있어요.</p></nav>
    <p class="recent-chat-note">${S.user?.demo ? '체험 대화는 임시 저장되며 서버 재시작 시 사라져요.' : '내 계정의 대화만 저장하고 불러와요.'}</p>`;
  app.append(dialog);
  const rect=app.getBoundingClientRect();
  Object.assign(dialog.style,{left:rect.left+'px',top:rect.top+'px',height:rect.height+'px',width:Math.min(300,rect.width-32)+'px'});
  dialog.addEventListener('click',e=>{if(e.target===dialog) {const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
  dialog.addEventListener('close',()=>{dialog.remove();if(trigger?.isConnected)trigger.focus({preventScroll:true});},{once:true});
  dialog.showModal();
  await loadRecentThreads(dialog);
}
async function loadRecentThreads(dialog, more=false) {
  const box=$('.recent-chat-list',dialog);
  try {
    const d=await api('/api/chats?offset='+(more?S.chatThreads.length:0));
    if(!dialog.isConnected)return;
    const previous=new Map(S.chatThreads.map(t=>[t.id,t]));
    const incoming=d.threads.map(t=>({...t,turns:previous.get(t.id)?.turns||[]}));
    S.chatThreads=more?[...S.chatThreads,...incoming.filter(t=>!previous.has(t.id))]:incoming;
    box.innerHTML=S.chatThreads.length?S.chatThreads.map(t=>`<button class="recent-chat-item ${t.id===S.chatId?'on':''}" data-act="openChat" data-id="${esc(t.id)}" ${t.id===S.chatId?'aria-current="true"':''}><span class="recent-chat-icon">${svg('<path d="M20 11a8 8 0 01-8 8H5l-3 3V11a9 9 0 0118 0Z"/>',18)}</span><span><b>${esc(t.title)}</b><small>${day(t.updated)} · 질문 ${t.turn_count??t.turns.length}개</small></span>${t.id===S.chatId?'<i>현재</i>':''}</button>`).join(''):'<div class="recent-chat-empty">'+svg(P.aeo,30)+'<b>아직 채팅이 없어요</b><p>새 채팅으로 요리 이야기를 시작해 보세요.</p></div>';
    if(d.has_more)box.insertAdjacentHTML('beforeend','<button class="btn sm2" data-act="moreChats">이전 대화 더 보기</button>');
  }catch(e){if(dialog.isConnected){box.replaceChildren();const p=document.createElement('p');p.className='recent-chat-empty';p.textContent=e.message;box.append(p);}}
}

/* ---------- 화면 ---------- */
const F = {};
F.S0 = () => '<div class="splash"><img src="/logo_ivory.png" alt="MATEat"></div>';
F.A1 = () => `${pageHeader('MATEAT', true)}
<div class="a1">
  <img class="logo" src="/logo.png" alt="MATEat">
  <form class="search" data-form="home"><input id="q" type="text" placeholder="레시피를 검색하거나 무엇이든 물어보세요" aria-label="검색" maxlength="1200" autocomplete="off" enterkeyhint="search"><button type="button" class="search-clear" data-act="clearSearch" data-input="q" aria-label="검색어 지우기" hidden>${svg(P.x,16)}</button>${micB('home')}<button type="submit" aria-label="검색">${svg(P.search)}</button></form>
  <p class="sub">네이버 메이트 데이터로 맞춤 답변을 받아 보세요.</p>
  <div class="tgrow">${svg(P.fridge, 20)}<span>내 냉장고 사용</span><button class="tg ${S.fridgeOn ? 'on' : ''}" role="switch" aria-checked="${S.fridgeOn}" data-act="toggleFridge" aria-label="내 냉장고 사용"><i></i></button><em class="tgs">${S.fridgeOn ? 'ON' : 'OFF'}</em></div>
  ${S.chat.length ? '<button class="btn sm2 soft" data-go="A3">이전 대화 이어 보기</button>' : ''}
</div>
<button class="more" data-go="A2">추천 레시피${svg(P.down)}</button>
${nav('A1')}`;

function favoriteStar(r, title = r.recipe_name) {
  const on=S.favoriteIds.includes(r.recipe_id),pending=S.favoriteBusy.includes(r.recipe_id);
  const label=I18N.lang==='en'&&title!==r.recipe_name ? `${on?'Unsave':'Save'} ${title}` : `${title} ${on?'찜한 요리 해제':'찜한 요리 추가'}`;
  return `<button type="button" class="recipe-favorite ${on?'on':''}" data-act="toggleFavorite" data-r="${esc(r.recipe_id)}" aria-label="${esc(label)}" aria-pressed="${on}" ${pending?'disabled':''}>${svg('<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3l-5.6 2.9 1.1-6.2L3 9.6l6.2-.9Z"/>',22)}</button>`;
}
function updateFavoriteState(book) { S.book=book;S.favoriteIds=book.filter(r=>r.favorite).map(r=>r.recipe_id);S.home=null; }
const cuisineLabel = r => {
  const raw=String(r.browse_cuisine || r.cuisine || '').trim();
  const code=raw.toLowerCase().replace(/[\s-]+/g,'_').replace(/_(?:cuisine|food)$/,'');
  return BROWSE_CUISINES[code] || (code==='fusion'?'퓨전':raw) || '미분류';
};
const cuisineBadge = r => `<span class="recipe-cuisine">${esc(cuisineLabel(r))}</span>`;
function homeCard(r, i, n) {
  const feat = i === 0, wide = !feat && i === n - 1 && (n - 1) % 2 === 1;
  const [h, pl, k] = feat ? [216, 136, 1.4] : wide ? [124, 74, .8] : i % 2 ? [150, 86, 1] : [178, 100, 1.1];
  return `<div class="favorite-card-shell"><button class="card ${feat ? 'feat' : wide ? 'wide' : ''}" data-act="askRecipe" data-name="${esc(r.recipe_name)}">${scene(r, h, pl, k)}<div class="tx"><b>${esc(r.recipe_name)}</b>${metaRow(r)}<span class="why ${r.badge[1]}">${esc(r.badge[0])}</span>${r.diet.status === 'unknown' ? '<span class="why warn">성분 확인 필요</span>' : ''}</div></button>${favoriteStar(r)}</div>`;
}
function filterLine() { const p = S.user && S.user.profile; if (!p) return '';
  const bits = [...p.diet, ...p.allergy.map(a => `${a} 제외`), ...(p.time !== '상관없음' ? [`${p.time} 우선`] : [])];
  return bits.length ? `<div class="flt">내 프로필 적용:${bits.map(b => `<span>${esc(b)}</span>`).join('')}<button class="fltb" data-go="C2">수정</button></div>` : ''; }
const BROWSE_CATEGORIES = [{"code": "all", "label": "전체", "emoji": "🍽️"}, {"code": "rice", "label": "밥·죽", "emoji": "🍚"}, {"code": "noodles", "label": "면", "emoji": "🍜"}, {"code": "soup", "label": "국·탕", "emoji": "🥣"}, {"code": "stew", "label": "찌개·전골", "emoji": "🍲"}, {"code": "stir_fry", "label": "볶음", "emoji": "🍳"}, {"code": "braise", "label": "조림", "emoji": "🥘"}, {"code": "grill", "label": "구이", "emoji": "🍖"}, {"code": "steam", "label": "찜·수육", "emoji": "♨️"}, {"code": "fried", "label": "튀김", "emoji": "🍤"}, {"code": "pancake", "label": "전·부침", "emoji": "🥞"}, {"code": "pickle", "label": "절임·김치", "emoji": "🥒"}, {"code": "sauce", "label": "소스·양념", "emoji": "🥫"}, {"code": "salad", "label": "무침·샐러드", "emoji": "🥗"}, {"code": "dessert", "label": "빵·디저트", "emoji": "🍪"}, {"code": "drink", "label": "음료", "emoji": "🥤"}, {"code": "other", "label": "기타", "emoji": "🍽️"}, {"code": "unknown", "label": "미분류", "emoji": "❔"}];
const BROWSE_CUISINES = {"all": "모든 음식 문화", "korean": "한식", "western": "양식", "japanese": "일식", "chinese": "중식", "southeast_asian": "동남아식", "south_asian": "남아시아식", "middle_eastern_mediterranean": "중동·지중해식", "latin_american": "중남미식", "other": "기타", "unknown": "미분류"};
const englishBrowseTitle = r => r.english_title || I18N.cachedEnglish(r.recipe_name);
function stockSummary(fridge) {
  return I18N.lang === 'en'
    ? `In fridge ${fridge.present}/${fridge.total} types · Enough ${fridge.covered}`
    : `보유 ${fridge.present}/${fridge.total}종 · 수량 충분 ${fridge.covered}종`;
}
function recipeListCard(r, from, loading = false) {
  const f=r.fridge;
  const title = from === 'A2' && I18N.lang === 'en'
    ? (englishBrowseTitle(r) || (r.englishTitleChecked ? 'English title unavailable' : 'Translating title…'))
    : r.recipe_name;
  return `<div class="favorite-card-shell"><button class="browse-card" ${loading?'disabled':''} data-act="selectId" data-r="${esc(r.recipe_id)}" data-from="${from}">${scene(r,132,87,0.9)}<span class="browse-copy"><b>${esc(title)}</b>${metaRow(r)}${f?`<span class="browse-stock">${svg(P.fridge,12)}<span>${stockSummary(f)}</span></span>`:''}${from==='B7'?dietNote(r):''}</span></button>${cuisineBadge(r)}${favoriteStar(r,title)}</div>`;
}
const browseCard = (r,i) => recipeListCard(r,'A2',S.browseLoading);
F.A2 = () => {
  const d=S.browse,f=S.browseFilters,cat=BROWSE_CATEGORIES.find(c=>c.code===f.category);
  const title=f.category==='all'?(f.cuisine==='all'&&f.minutes==='0'&&f.difficulty==='all'&&!f.q?'당신을 위한 추천':'조건에 맞는 레시피'):(cat?.label||'선택한 요리')+' 레시피';
  return `${pageHeader('레시피 탐색', true)}
    <div class="browse-intro"><div class="browse-heading"><div><p class="eyebrow">${f.category==='all'?'FOR YOU':'EXPLORE'}</p><h3 class="h2">${esc(title)}</h3></div><span>${d&&!S.browseLoading?'레시피 '+d.total.toLocaleString()+'개':'메뉴 확인 중'}</span></div>
    <p class="note">${f.minutes!=='0'?'AI 예상시간은 범위의 최대값 기준이며 별도 대기는 제외해요.':S.fridgeOn?'내 냉장고 재료를 더 반영하고, 취향도 함께 고려했어요.':'프로필과 요리 취향을 반영해 골랐어요.'}</p>

</div>
  <form class="browse-search" data-form="browse">${svg(P.search,18)}<input id="browse-query" type="text" aria-label="레시피 이름 검색" placeholder="어떤 요리가 생각나세요?" maxlength="80" value="${esc(f.q)}"><button type="button" class="search-clear" data-act="clearSearch" data-input="browse-query" aria-label="검색어 지우기" ${f.q?'':'hidden'}>${svg(P.x,16)}</button><button class="ib" type="submit" aria-label="레시피 찾기">${svg(P.search,18)}</button></form>
  <div class="sc browse-scroll" data-sc>
    <div class="browse-categories" aria-label="요리 카테고리">${BROWSE_CATEGORIES.map(c=>`<button class="browse-category" data-act="browseCategory" data-code="${esc(c.code)}" aria-pressed="${f.category===c.code}"><span aria-hidden="true">${c.emoji}</span><small>${esc(c.label)}</small></button>`).join('')}</div>
    <div class="browse-filters"><select id="browse-cuisine" aria-label="음식 문화">${Object.entries(BROWSE_CUISINES).map(([code,label])=>`<option value="${esc(code)}" ${f.cuisine===code?'selected':''}>${esc(label)}</option>`).join('')}</select><select id="browse-minutes" aria-label="조리시간"><option value="0">시간 전체</option>${[15,30,60].map(n=>`<option value="${n}" ${f.minutes===String(n)?'selected':''}>${n}분 이내</option>`).join('')}</select><select id="browse-difficulty" aria-label="난이도"><option value="all">난이도 전체</option>${[['low','하'],['medium','중'],['high','상']].map(([code,label])=>`<option value="${code}" ${f.difficulty===code?'selected':''}>${label}</option>`).join('')}</select><button data-act="toggleFridge" aria-label="내 냉장고 사용" aria-pressed="${S.fridgeOn}">${svg(P.fridge,13)} ${I18N.t(S.fridgeOn ? '냉장고 ON' : '냉장고 OFF')}</button></div>
    ${f.ingredient ? `<p class="browse-ingredient"><b>${esc(f.ingredient)}</b> · ${I18N.t('이 재료를 포함한 레시피')} <button class="btn sm2" data-act="clearBrowseIngredient">${I18N.t('해제')}</button></p>` : ''}
    <div class="browse-body">
    ${S.browseErr?emp('레시피를 불러오지 못했어요',esc(S.browseErr),'<br><button class="btn sm2" data-act="reloadBrowse">다시 불러오기</button>'):S.browseLoading&&!d?emp('레시피를 불러오는 중','메뉴 목록을 가져오고 있어요. 카테고리와 필터는 바로 선택할 수 있어요.'):d?`${S.browseLoading?'<p class="note" role="status">목록을 갱신하고 있어요.</p>':''}<div class="browse-grid" ${S.browseLoading?'aria-busy="true"':''}>${d.recipes.map(browseCard).join('')||emp('조건에 맞는 레시피가 없어요','카테고리나 필터를 바꿔보세요.','<br><button class="btn sm2" data-act="browseReset">필터 초기화</button>')}</div>${d.has_more?`<button class="btn browse-more" data-act="browseMore" ${S.browseLoading?'disabled':''}>레시피 더 보기</button>`:''}`:''}
    </div></div>${nav('A1')}`;
};

async function loadBrowse(more=false) {
  const request=++S.browseRequest;
  S.browseLoading=true;S.browseErr=null;
  const f=S.browseFilters;
  const params=new URLSearchParams({category:f.category,cuisine:f.cuisine,minutes:f.minutes,difficulty:f.difficulty,fridge:S.fridgeOn?'1':'0',q:f.q,offset:more?String(S.browse?.next_offset||0):'0'});
  params.set('language', I18N.lang);
  if (f.ingredient) params.set('ingredient', f.ingredient);
  if(S.cur==='A2')render(true);
  try {
    const result=await api('/api/browse?'+params);
    if(request!==S.browseRequest)return;
    S.browse=more&&S.browse?{...result,recipes:[...S.browse.recipes,...result.recipes.filter(r=>!S.browse.recipes.some(old=>old.recipe_id===r.recipe_id))]}:result;
    if (I18N.lang === 'en') {
      const missing = result.recipes.filter(r => !englishBrowseTitle(r));
      if (missing.length) void I18N.load([...new Set(missing.map(r => r.recipe_name.trim()))], 'browse_titles').then(() => {
        for (const r of missing) r.englishTitleChecked = true;
        if (S.cur === 'A2' && request === S.browseRequest) render(true);
      });
    }
  }
  catch(e){if(request===S.browseRequest)S.browseErr=e.message;}
  finally{if(request===S.browseRequest){S.browseLoading=false;if(S.cur==='A2')render(true);}}
}

/* A3·A4 대화 */
const modsOf = id => S.mods[id] || (S.mods[id] = {});
function ingRow(r, g, i) {
  const m = modsOf(r.recipe_id)[i], amount = [g.amount, g.note && `· ${g.note}`, g.optional && '(선택)'].filter(Boolean).join(' ');
  if (m && m.skip) return `<li class="skip"><span>${esc(g.name)}</span><span class="tag">빼고 만들기</span></li>`;
  const label = m ? `${esc(m.sub)} <em>${esc(amount)} (${esc(g.name)} 대신)</em>` : `${esc(g.name)} <em>${esc(amount)}</em>`;
  const tag = m ? '<span class="tag ok">✓ 대체</span>' : g.state === 'have' ? '<span class="tag ok">✓ 냉장고에 있어요</span>' : g.state === 'missing' ? `<a class="tag no" href="${shopUrl(g.shop)}" target="_blank" rel="noopener noreferrer">! 부족해요</a>` : '';
  return `<li><span>${label}</span>${tag}</li>`;
}
/* 부족한 재료: 구매는 항상, 대체는 원문에 대체재가 있을 때, 빼기는 선택 재료일 때만 보여 줍니다. */
function missingCards(r) {
  const rows = r.ingredients.map((g, i) => [g, i]).filter(([g, i]) => g.state === 'missing' && !modsOf(r.recipe_id)[i]);
  const extra = r.ingredients.map((g, i) => [g, i]).filter(([g, i]) => g.state === null && g.optional && r.fridge && !modsOf(r.recipe_id)[i]);
  if (!rows.length && !extra.length) return '';
  const full = rows.filter(([g]) => g.substitutes.length).slice(0, 3), rest = rows.filter(x => !full.includes(x));
  return full.map(([g, i]) => `<div class="opt"><small>부족한 재료</small><b>${esc(g.name)}</b><p>원문에서 ${esc(josa(g.substitutes.join(', '), '으로', '로'))} 바꿔도 된다고 해요.</p><div class="rowb"><a class="btn pri sm2" href="${shopUrl(g.shop)}" target="_blank" rel="noopener noreferrer">네이버에서 사기</a>${g.substitutes.map(s => `<button class="btn sm2" data-act="sub" data-r="${esc(r.recipe_id)}" data-i="${i}" data-s="${esc(s)}">${esc(josa(s, '으로', '로'))} 대체</button>`).join('')}</div></div>`).join('')
    + (rest.length ? `<div class="opt"><small>부족한 재료</small><p>눌러서 네이버 쇼핑에서 찾아보세요.</p><div class="subl">${rest.map(([g]) => `<a class="btn sm2" href="${shopUrl(g.shop)}" target="_blank" rel="noopener noreferrer">${esc(g.shop)}</a>`).join('')}</div></div>` : '')
    + (extra.length ? `<div class="opt"><small>선택 재료</small><p>빼고 만들어도 되는 재료예요.</p><div class="subl">${extra.map(([g, i]) => `<button class="btn sm2" data-act="skip" data-r="${esc(r.recipe_id)}" data-i="${i}">${esc(g.name)} 빼기</button>`).join('')}</div></div>` : '');
}
const metricNumber = new Intl.NumberFormat('ko-KR');
function searchMetrics(r) {
  const metrics = r.search_metrics;
  if (!metrics) return '';
  const citations = metrics.blogger_ai_citations;
  const rating = metrics.sample_rating;
  const stars = Array.from({ length: 5 }, (_, index) => {
    const fill = Math.round(Math.max(0, Math.min(1, rating - index)) * 100);
    return `<span style="--star-fill:${fill}%" aria-hidden="true"></span>`;
  }).join('');
  return `<dl class="search-metrics">
    <div><dt>별점</dt><dd><span class="rating-stars" role="img" aria-label="${rating.toFixed(1)} / 5">${stars}</span></dd></div>
    <div><dt>리뷰 수</dt><dd>${metricNumber.format(metrics.sample_review_count)}</dd></div>
    <div><dt>블로거 AI 인용수</dt><dd>${citations == null ? '미확인' : metricNumber.format(citations)}</dd></div>
  </dl>`;
}
function recipeCard(r, ti) {
  const key = `data-t="${ti}" data-r="${esc(r.recipe_id)}"`;
  const metrics = searchMetrics(r);
  if (!r.open) return `<div class="opt cand">
    <div class="search-card-heading"><div><b class="search-card-name">${esc(r.recipe_name)}</b>${metaRow(r)}${r.fridge ? `<p>${stockSummary(r.fridge)}</p>` : ''}</div>${metrics}${favoriteStar(r)}</div>
    ${dietNote(r)}${r.recipe_summary ? `<p>${esc(r.recipe_summary)}</p>` : ''}<div class="rowb"><button class="btn sm2" data-act="openCard" ${key}>조리 카드 보기</button><button class="btn pri sm2" data-act="select" ${key}>이 레시피 선택</button></div></div>`;
  const timed = r.timed_steps.filter(t => t.minutes_min != null).map(t => `${t.label} ${timeRange(t.minutes_min,t.minutes_max)}`).join(' · ');
  return `<div class="rc favorite-card-shell">${favoriteStar(r)}${scene(r, 216, 124, 1.3)}<div class="in">
    <div><h5 class="search-card-name">${esc(r.recipe_name)}</h5><div class="search-card-heading detail-meta">${metaRow(r)}${metrics}</div>${timeInfoLink(r)}${srcRow(r)}${dietNote(r)}${r.recipe_summary ? `<p class="rsum">${esc(r.recipe_summary)}</p>` : ''}${timed ? `<p class="rsum">${esc(timed)}</p>` : ''}</div>
    ${r.cooking_tools.length ? `<div><p class="sec">도구</p><div class="tl">${r.cooking_tools.map(t => `<span class="pill">${esc(t.name)}${t.required === false ? ' (선택)' : ''}</span>`).join('')}</div></div>` : ''}
    <div><p class="sec">재료 ${servText(r) ? `<span class="srv">${esc(servText(r))}</span>` : ''}</p>${r.fridge ? `<div class="callout"><span><b>${r.fridge.total}개 중 ${r.fridge.covered}개</b>가 내 냉장고에 충분해요.<!----> ${linkify(r.fridge.details.join(', '))}</span></div>` : ''}<ul class="ing">${r.ingredients.map((g, i) => ingRow(r, g, i)).join('')}</ul></div>
    <div><p class="sec">조리 순서</p><ol class="st">${r.steps.map(s => `<li>${esc(s.text)}</li>`).join('')}</ol></div>
  </div></div>${missingCards(r)}<div class="rowb"><button class="btn" data-act="closeCard" ${key}>조리카드 접기</button><button class="btn pri" data-act="select" ${key}>이 레시피 선택</button></div>`;
}
const CHAT_PROGRESS_TEXT = {
  understand: '질문을 확인하고 있어요',
  search: '레시피를 찾고 있어요',
  fridge: '내 냉장고 재료와 비교하고 있어요',
  substitution: '대체재를 찾고 있어요',
  steps: '레시피의 조리 단계를 확인하고 있어요',
  answer: '답변을 정리하고 있어요',
};
const CHAT_PROGRESS_DELAY = 350;
function turnHTML(t, i) {
  const label = `<span class="aib">${svg(P.aeo, 13)} <span>MATEAT AI · <span>${t.fridge ? '내 냉장고와 비교' : '네이버 메이트 레시피 데이터'}</span></span></span>`;
  let ai;
  if (t.wait) ai = `<div class="am chat-progress" data-wait-turn="${i}" role="status" aria-atomic="true" ${t.progress ? '' : 'hidden'}>
    <span class="chat-progress-label">${t.progress || ''}</span>
    <span class="chat-progress-dots" aria-hidden="true"><span></span><span></span><span></span></span>
  </div>`;
  else if (t.err) ai = `<div class="am err">${esc(t.err)}</div><button class="btn sm2 retry" data-act="retry" data-i="${i}">다시 보내기</button>`;
  else {
    const d = t.res, parts = [];
    const notice = { max_steps: '도구 호출 한도에 도달해 지금까지 찾은 결과로 답했어요.', timeout: '응답이 길어져 중간 결과만 보여 드려요. 다시 물어봐 주세요.' }[d.status];
    if (d.answer) parts.push(`<div class="am">${fmt(d.answer)}</div>`);
    if (d.fridge_confirmation_id) parts.push(`<div class="rowb"><button class="btn pri sm2" data-act="confirmFridge" data-i="${i}" data-d="apply">변경 적용</button><button class="btn sm2" data-act="confirmFridge" data-i="${i}" data-d="cancel">취소</button></div>`);
    if (notice) parts.push(`<div class="am">${notice}</div>`);
    let empty = false;
    for (const [name, , r] of d.results) {
      if (!r || r.error) continue;
      if (name === 'list_fridge_items') parts.push(`<div class="am">${r.map(x => esc(x.name + ' ' + amountText(x))).join(', ') || '냉장고가 비어 있어요.'}</div>`);
      if (name === 'compare_recipe_to_fridge') parts.push(`<div class="am">${linkify(r.details.join(', ') || '필수 재료가 모두 충분해요.')}</div>`);
      if (name === 'lookup_substitution') {
        const sourceCard = s => {
          const held = s.available_substitutes?.length;
          const label = held ? '원문 대체재 · 냉장고 보유' : '원문의 대체재';
          const options = held ? s.available_substitutes : s.substitutes;
          const others = held ? s.substitutes.filter(name => !options.includes(name)) : [];
          return `<div class="opt"><small>${label}</small><b>${esc(s.original_ingredient)} → ${esc(options.join(', '))}</b>${others.length ? `<p><span>그 외 원문 후보</span> · ${esc(others.join(', '))}</p>` : ''}<p>${esc(s.evidence_text)}</p></div>`;
        };
        for (const s of r.substitutions.filter(s => s.available_substitutes?.length)) parts.push(sourceCard(s));
        if (r.fridge_candidates?.length) {
          const candidates = r.fridge_candidates.map(c => `<p><b class="fridge-candidate-name">${esc(c.name)}</b> · ${esc(c.reason)}</p>${c.evidence ? `<p>원문 ${esc(c.step_order)}단계 · ${esc(c.evidence)}</p>` : ''}`).join('');
          const usage = r.cooking_usage;
          const evidence = usage ? `<p><b>조리 용도</b> · ${esc(usage.purpose)}</p><p><b>원문 ${esc(usage.step_order)}단계</b> · ${esc(usage.evidence)}</p>` : '';
          parts.push(`<div class="opt"><small>냉장고 대체 후보</small>${candidates}${evidence}<p>대체 분량은 확인이 필요해요.</p></div>`);
        }
        for (const s of r.substitutions.filter(s => !s.available_substitutes?.length)) parts.push(sourceCard(s));
        for (const a of r.alternatives) parts.push(`<div class="opt"><small>${r.kind === 'same_menu' ? '같은 메뉴의 대체재' : '이 재료 없이 만드는 레시피'}</small><b>${esc(a.recipe_name)}</b>${(a.substitutions || []).map(s => `<p>${esc(s.original_ingredient)} → ${esc(s.substitutes.join(', '))}</p>`).join('')}<button class="btn sm2" data-act="selectId" data-r="${esc(a.recipe_id)}">레시피 보기</button></div>`);
      }
      if (['search_recipes', 'find_recipes_by_fridge'].includes(name) && !r.length) empty = true;
    }
    const page = d.search_page;
    if (page && page.shown < page.total) parts.push(`<div class="am">조건에 맞는 레시피 ${page.total}개 중 ${page.shown}개를 보여드려요.</div>`);
    parts.push(...d.cards.map(c => recipeCard(c, i)));
    if (page?.id && page.shown < page.total) parts.push(`<div class="rowb"><button class="btn sm2" data-act="moreSearch" data-i="${i}">검색 결과 더 보기</button></div>`);
    if (empty && !d.cards.length && !d.answer) parts.push('<div class="am">조건에 맞는 레시피를 찾지 못했어요.</div>');
    ai = parts.join('') || '<div class="am">결과를 찾지 못했어요. 다르게 물어봐 주세요.</div>';
  }
  return `<div class="u">${esc(t.q)}</div><div class="ai">${label}${ai}</div>`;
}
F.A3 = () => `${hd('MATEAT', 'A1', fchip())}
<div class="sc" data-sc id="chatsc"><div class="chat">${S.chatBefore ? '<button class="btn sm2 soft" data-act="olderMessages">이전 메시지 더 보기</button>' : ''}${S.chat.map((turn, i) => `<div class="chat-turn">${turnHTML(turn, i)}</div>`).join('') || '<p class="welcome">궁금한 요리를 물어보세요.</p>'}</div></div>
<div class="dock">${askBar('fq', 'follow', '이어서 물어보세요')}</div>`;

function recipeBookInfo(r) {
  if(S.from!=='B7')return '';
  const saved=S.book?.find(item=>item.recipe_id===r.recipe_id);if(!saved)return '';
  return `<section class="recipe-book-info"><h5>나의 요리 기록</h5><p>${saved.saved_at?`${day(saved.saved_at)} 저장 · `:''}${saved.cook_count||0}번 요리</p>${stars(saved.rating)}${saved.note?`<p translate="no">${esc(saved.note)}</p>`:''}${saved.saved_at?`<button class="btn sm2" data-act="mark" data-r="${esc(r.recipe_id)}" data-m="remove">만든 요리에서 빼기</button>`:''}</section>`;
}

/* A5 레시피 소개 */
const previewTitle = r => I18N.lang === 'en' ? r.previewEnglishTitle || I18N.cachedEnglish(r.recipe_name) || 'Recipe' : r.recipe_name;
const recipeServings = r => r.servings?.min > 0 && r.servings.min === r.servings.max ? r.servings.min : null;
const shortAmount = amount => +amount.toFixed(3);
function ingredientPlan(r) {
  const base = recipeServings(r);
  const ratio = base ? (r.planServings || base) / base : 1;
  const available = new Map();
  return (r.ingredients || []).map(g => {
    const m = g.measure || {}, unit = m.unit;
    const low = m.amount_min ?? m.amount_value, high = m.amount_max ?? m.amount_value;
    const numeric = unit && Number.isFinite(low) && Number.isFinite(high) && low > 0 && high >= low;
    const amount = ratio === 1 && g.amount ? g.amount
      : numeric ? `${shortAmount(low * ratio)}${low === high ? '' : '–' + shortAmount(high * ratio)}${unit}` : g.amount || '';
    const comparison = g.comparison_measure;
    const needed = comparison ? comparison.max * ratio : null;
    const baseUnit = comparison?.unit ?? null;
    const name = g.shop || g.name;
    const key = JSON.stringify([g.stock_key || name, baseUnit]);
    const stock = g.stock || [];
    const sameUnit = stock.filter(s => s.comparison_unit === baseUnit);
    if (!available.has(key)) available.set(key, sameUnit.reduce((sum, s) => sum + s.comparison_amount, 0));
    const before = available.get(key);
    if (needed !== null && !g.optional) available.set(key, Math.max(0, before - needed));
    const comparable = needed !== null && (sameUnit.length > 0 || !stock.length);
    const shortage = !g.optional && (g.stock_key || name) !== '물'
      && (comparable ? needed - before > 1e-9 : !stock.length && g.state === 'missing');
    const missing = shortage ? {name, key:g.stock_key || norm(name), unit:comparable ? baseUnit : null,
      amount:comparable ? shortAmount(needed - before) : null} : null;
    return {g, amount, missing: missing?.amount === 0 ? null : missing,
      unconfirmedStock: stock.length > 0 && !comparable ? stock.map(s => `${shortAmount(s.amount)}${s.unit}`).join(', ') : ''};
  });
}
function recipePrep(r) {
  const rows = ingredientPlan(r), base = recipeServings(r), count = r.planServings || base;
  const tools = (r.cooking_tools || []).map(tool => typeof tool === 'string' ? tool : tool.name).filter(Boolean);
  return `<section class="recipe-prep">
    ${tools.length ? `<p><b>필요한 조리 도구</b> · ${esc(tools.join(', '))}</p>` : ''}
    <header><h4>재료 준비</h4>${base ? `<div class="serving-buttons">
      <button class="ib" data-act="recipeServings" data-d="-1" aria-label="인분 줄이기" ${count <= 1 ? 'disabled' : ''}>−</button>
      <b aria-live="polite">${count}인분</b><button class="ib" data-act="recipeServings" data-d="1" aria-label="인분 늘리기" ${count >= 99 ? 'disabled' : ''}>+</button></div>` : ''}</header>
    <ul role="list">${rows.map(({g, amount, missing, unconfirmedStock}, i) => `<li><div><b>${esc(g.name)}</b> <span>${esc(amount)}</span>
      ${missing ? `<small>${missing.amount === null ? '필요량 확인' : `부족 ${missing.amount}${esc(missing.unit)}`}</small>` : ''}
      ${unconfirmedStock ? `<small>${I18N.t('보유')} ${esc(unconfirmedStock)} · ${I18N.t('필요')} ${esc(amount || I18N.t('필요량 확인'))}</small>` : ''}
      ${g.substitutes?.length ? `<small>원문 대체재 · ${esc(g.substitutes.join(', '))}</small>` : ''}</div>
      ${missing ? `<button class="btn sm2" data-act="shopAdd" data-index="${i}">+ 담기</button>` : ''}</li>`).join('')}</ul>
    ${rows.some(row => /큰술|작은술|tbsp|tsp/i.test(row.amount)) ? '<div class="unit-help"><button class="btn sm2" data-act="measurement" data-unit="tbsp">큰술</button><button class="btn sm2" data-act="measurement" data-unit="tsp">작은술</button></div>' : ''}
    <div class="rowb">${rows.some(row => row.missing) ? '<button class="btn sm2" data-act="shopAdd">부족한 재료 한 번에 담기</button>' : ''}<button class="btn sm2" data-act="openShopping" data-from="A5">장바구니</button></div>
  </section>`;
}
F.A5 = () => { const r = S.selected, f = r.fridge;
  const title = previewTitle(r);
  const summary = I18N.lang === 'en' && r.recipe_summary ? I18N.cachedEnglish(r.recipe_summary) : r.recipe_summary;
  const intro = summary ? `<p class="lead">${esc(summary)}</p>` : I18N.lang === 'en' && r.recipe_summary?.trim()
    ? `<p class="lead" role="status">${r.previewTranslationDone ? 'Translation unavailable' : 'Waiting for translation…'}</p>`
    : '';
  return `<div class="herow">${scene(r, 420, 240, 1, 'hero')}${favoriteStar(r, title)}<button class="ib bk" data-go="${S.from}" aria-label="뒤로">${svg(P.back)}</button><span class="hbadge">${svg(P.fridge, 16)}${stockSummary(f)}</span></div>
<div class="showtx" data-sc><p class="eyebrow" style="margin:0">${f.covered === f.total ? '냉장고 재료로 만들 수 있어요' : esc(r.category || r.cuisine || '오늘의 레시피')}</p><h3 class="stitle">${esc(title)}</h3>
  ${intro}${dietNote(r)}
  <div class="facts"><div class="fact"><small>시간</small><b>${timeText(r)}</b></div>${r.difficulty ? `<div class="fact"><small>난이도</small><b>${esc(r.difficulty)}</b></div>` : ''}${servText(r) ? `<div class="fact"><small>분량</small><b>${esc(servText(r))}</b></div>` : ''}</div>
  ${timeEstimate(r) ? `<div class="time-detail-extra"><span class="time-estimate-badge">AI 예상 · 준비·손질 포함</span>${waitingLine(r, true)}${timeInfoLink(r)}</div>` : ''}${srcRow(r)}${recipeBookInfo(r)}
  ${I18N.lang === 'ko' || r.englishContent === 'ready' ? recipePrep(r) : `<button class="btn sm2" data-act="showRecipePrep" ${r.englishContent === 'loading' ? 'disabled' : ''}>${r.englishContent === 'loading' ? 'Waiting for translation…' : 'View ingredients and tools'}</button>`}</div>
<div class="showcta"><button class="btn pri" style="width:100%" data-act="startCook">요리 시작하기 ${svg(P.send, 20)}</button></div>`; };

/* A6 따라 하기 */
const progress = () => `<div class="prog">${S.cook.r.steps.map((_, k) => `<i class="${k <= S.cook.step ? 'd' : ''}"></i>`).join('')}</div><p class="stp">${I18N.lang === 'en' ? 'Step ' : ''}${S.cook.step + 1} / ${S.cook.r.steps.length}${I18N.lang === 'ko' ? '단계' : ''}</p>`;
function stepIngredients(recipe, step) {
  const indexes = step.ingredient_indexes || [];
  if (!indexes.length) return '';
  const rows = indexes.map(index => {
    const g = recipe.ingredients[index];
    if (!g || modsOf(recipe.recipe_id)[index]?.skip) return '';
    const after = step.text.slice(step.text.indexOf(g.name) + g.name.length);
    const amount = /^\s*(\d+(?:[./]\d+)?\s*(?:큰술|작은술|개|쪽|장|팩|g|kg|mL|ml|컵))/u.exec(after)?.[1];
    return `<li>${esc(g.name)}${amount ? ` · ${esc(amount)}` : ''}</li>`;
  }).filter(Boolean);
  return rows.length ? `<div class="step-ingredients"><small>이번 단계 재료</small><ul role="list">${rows.join('')}</ul></div>` : '';
}
F.A6 = () => { const c = S.cook, r = c.r, n = r.steps.length, s = r.steps[c.step];
  if (I18N.lang === 'en' && c.showOriginal) {
    return `${hd('Korean recipe', 'A5')}<div class="sc" data-sc><div class="showtx" lang="ko" translate="no">
      <h3>${esc(r.recipe_name)}</h3><p>${esc(r.recipe_summary || '')}</p>
      <ul>${r.ingredients.map(g => `<li>${esc(g.name)} ${esc(g.amount || '')}</li>`).join('')}</ul>
      <ol>${r.steps.map(step => `<li>${esc(step.text)}</li>`).join('')}</ol>
      </div><button class="btn" data-act="englishRecipe">Back to English</button></div>`;
  }
  if (I18N.lang === 'en' && c.waitForEnglish && r.englishContent !== 'ready') {
    const failed = r.englishContent === 'failed';
    return `${hd(previewTitle(r), 'A5')}<section class="sc" data-sc>
      <div role="status">${emp(failed ? 'Translation unavailable' : 'Preparing English instructions…',
        failed ? 'Try again or open the Korean recipe.' : 'Translating ingredients and cooking steps.')}</div>
      <div class="showcta">
        ${failed ? '<button class="btn sm2" data-act="retryRecipeEnglish">Try again</button>' : ''}
        <button class="btn sm2" data-act="originalRecipe">View Korean recipe</button>
      </div></section>`;
  }
  const home = `<button class="ib" data-go="A1" aria-label="홈으로">${svg('<path d="m3 10 9-7 9 7M5 9v11h5v-6h4v6h5V9"/>', 17)}</button>`;
  return `${hd(previewTitle(r), 'A5', home)}
${progress()}
<div class="sc" data-sc role="region" aria-labelledby="cook-step-title" tabindex="0">
<details class="box prep" ${c.prepOpen ? 'open' : ''}><summary class="sec">재료 준비</summary>${r.ingredients.map((g, k) => { const m = modsOf(r.recipe_id)[k]; if (m && m.skip) return '';
    return `<button class="chk ${c.prep[k] ? 'on' : ''}" data-act="prep" data-i="${k}" aria-pressed="${!!c.prep[k]}"><span class="cb">${svg(P.check, 16)}</span><span class="t">${esc(m ? m.sub : g.name)}<!----> ${esc(g.amount || '')}${g.note ? ` · ${esc(g.note)}` : ''}</span></button>`; }).join('')}</details>
<div class="cur"><small id="cook-step-title">현재 단계${s.phase ? ` · ${esc(s.phase)}` : ''}</small><p>${esc(s.text)}</p>${stepIngredients(r, s)}</div>
${c.qa.length ? `<div class="chat qa">${c.qa.map((t, i) => turnHTML(t, 'qa' + i)).join('')}</div>` : ''}<div class="gap"></div>
</div>
<div class="cook-controls">
<button class="btn ai" data-go="A7">${svg(P.mic, 20)} 보이스 메이트 켜기</button>
<div class="two"><button class="btn" data-act="step" data-d="-1" ${c.step === 0 ? 'disabled' : ''}>이전</button>${c.step < n - 1 ? '<button class="btn pri" data-act="step" data-d="1">다음 단계</button>' : '<button class="btn pri" data-act="finish">요리 완료</button>'}</div>
</div>
<div class="dock cook-dock">${askBar('cq', 'cook', '조리 중 궁금한 점을 물어보세요')}</div>`; };

/* A7 보이스 메이트 */
const canSpeak = 'speechSynthesis' in window && typeof SpeechSynthesisUtterance === 'function';
/* 음성 진단(?vdebug=1): 아이폰에서 소리·호출어 문제를 찾으려고 잠시 넣은 기록 창입니다. 원인을 찾으면 지웁니다. */
const VDBG = typeof location !== 'undefined' && /[?&]vdebug=1(&|$)/.test(location.search), vlogs = [];  // 화면 검토 빌드(node)에는 location이 없습니다.
function vlog(...a) {
  if (!VDBG) return;
  const d = new Date(), z = (n, w = 2) => String(n).padStart(w, '0');
  vlogs.push(`${z(d.getMinutes())}:${z(d.getSeconds())}.${z(d.getMilliseconds(), 3)} ${a.map(x => typeof x === 'string' ? x : JSON.stringify(x)).join(' ')}`);
  if (vlogs.length > 400) vlogs.shift();
  let el = document.getElementById('vdbg');
  if (!el) {
    el = document.createElement('div'); el.id = 'vdbg'; el.setAttribute('translate', 'no');
    el.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:99999;max-height:38vh;display:flex;flex-direction:column;background:rgba(0,0,0,.86);color:#9f9;font:10px/1.35 ui-monospace,Menlo,monospace';
    el.innerHTML = '<div style="display:flex;gap:6px;padding:4px 6px;background:#222"><b style="flex:1;color:#fff">voice debug</b><button type="button" data-v="copy">복사</button><button type="button" data-v="clear">지우기</button><button type="button" data-v="hide">접기</button></div><pre style="margin:0;padding:4px 6px;overflow:auto;white-space:pre-wrap;flex:1"></pre>';
    el.addEventListener('click', e => { const v = e.target.dataset && e.target.dataset.v; if (!v) return; e.stopPropagation();
      const pre = el.querySelector('pre');
      if (v === 'clear') { vlogs.length = 0; pre.textContent = ''; }
      if (v === 'hide') pre.style.display = pre.style.display === 'none' ? '' : 'none';
      if (v === 'copy') { const txt = vlogs.join('\n'); (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(() => toast('기록을 복사했어요'), () => {
        const ta = document.createElement('textarea'); ta.value = txt; document.body.append(ta); ta.select(); document.execCommand('copy'); ta.remove(); toast('기록을 복사했어요'); }); } });
    document.body.append(el);
  }
  const pre = el.querySelector('pre'); pre.textContent = vlogs.join('\n'); pre.scrollTop = pre.scrollHeight;
}
if (VDBG) addEventListener('load', () => vlog('start', navigator.userAgent, 'speech=' + !!S.speech, 'voices=' + (canSpeak ? speechSynthesis.getVoices().length : 'none'), 'frame=' + (window.self !== window.top)));
// &as=1: 안내 음성 직전에는 재생 전용, 마이크를 열 때는 녹음+재생으로 오디오 모드를 바꿔 봅니다(아이폰 실험).
const VAS = VDBG && /[?&]as=1(&|$)/.test(location.search) && 'audioSession' in navigator;
function vas(type) { if (!VAS) return; try { navigator.audioSession.type = type; vlog('audioSession ->', type, '=', navigator.audioSession.type); } catch (e) { vlog('audioSession fail', type, e.name); } }
const vlv = { max: 0, at: 0 }, vpos = { at: 0 };
const vtrk = () => { const tr = cap.stream && cap.stream.getAudioTracks()[0]; return tr ? tr.readyState + (tr.muted ? '/muted' : '') + (tr.enabled ? '' : '/off') : '-'; };
// 아이폰 등은 화면을 처음 누를 때 음성을 한 번 내야 그 뒤 안내 음성이 나옵니다. 첫 터치에 소리 없는 음성을 냅니다.
if (canSpeak) document.addEventListener('click', () => { const u = new SpeechSynthesisUtterance(' '); u.volume = 0; vlog('unlock utt speak');
  u.onstart = () => vlog('unlock utt start'); u.onend = () => vlog('unlock utt end'); u.onerror = e => vlog('unlock utt error', e.error); speechSynthesis.speak(u); }, { once: true, capture: true });
// 재생을 멈춘 직후 바로 낸 음성은 무시될 때가 있어 잠깐 쉬었다가 냅니다.
const speakSoon = u => setTimeout(() => { if (S.voice.u === u) speechSynthesis.speak(u); }, 60);
const koVoice = () => canSpeak && speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith(I18N.lang));
/* 서버 음성: 서버에 음성 키가 있으면(S.speech) 안내를 Google 음성 파일로 읽습니다. 아이폰에서 브라우저 음성은 마이크를 끊기 때문입니다.
   첫 터치에 소리 없는 파일을 한 번 재생해 두어야 이후 자동으로 재생됩니다. 실패하면 브라우저 음성으로 읽습니다. */
const player = new Audio(), ttsUrls = new Map();
const SILENT = (() => { const n = 800, v = new DataView(new ArrayBuffer(44 + n * 2)), w = (p, s) => { for (let i = 0; i < s.length; i++) v.setUint8(p + i, s.charCodeAt(i)); };  // 0.1초 무음 WAV
  w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 8000, true);
  v.setUint32(28, 16000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 2, true); return URL.createObjectURL(new Blob([v.buffer], { type: 'audio/wav' })); })();
document.addEventListener('click', () => { player.src = SILENT; vlog('unlock play'); player.play().then(() => vlog('unlock play ok'), e => vlog('unlock play fail', e.name)); }, { once: true, capture: true });
const hasVoice = () => !!S.speech || !!koVoice();
async function ttsUrl(text) {
  const key = `${I18N.lang}|${text}`;
  if (!ttsUrls.has(key)) {
    const res = await fetch('/api/tts', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Lang': I18N.lang }, body: JSON.stringify({ text: text.slice(0, 600) }) });
    if (!res.ok) throw Error('tts ' + res.status);
    if (ttsUrls.size > 60) { const [k, u] = ttsUrls.entries().next().value; URL.revokeObjectURL(u); ttsUrls.delete(k); }
    ttsUrls.set(key, URL.createObjectURL(await res.blob()));
  }
  return ttsUrls.get(key);
}
player.onended = () => { const v = S.voice; if (v.audio && !v.paused) { v.speaking = false; syncVoice(); } };
player.onplaying = () => { if (S.voice.audio) { S.voice.started = true; syncVoice(); } };
if (VDBG) player.addEventListener('timeupdate', () => { const n = Date.now(); if (n - vpos.at < 1000) return; vpos.at = n;
  vlog('player at', player.currentTime.toFixed(1) + '/' + (isFinite(player.duration) ? player.duration.toFixed(1) : '?'), 'vol=' + player.volume, player.muted ? 'muted' : ''); });
if (VDBG) for (const ev of ['play', 'playing', 'pause', 'ended', 'error', 'stalled', 'waiting', 'emptied'])
  player.addEventListener(ev, () => vlog('player', ev, player.src === SILENT ? 'silent' : 'tts', 't=' + player.currentTime.toFixed(2), player.error ? 'err' + player.error.code : ''));
function browserSpeak(text, mine) {
  mine.audio = false;
  vlog('browserSpeak', koVoice() ? koVoice().name : 'no voice', 'ss.speaking=' + speechSynthesis.speaking);
  if (!koVoice()) { mine.speaking = false; mine.ok = false; if (S.cur === 'A7') render(true); return; }
  const u = new SpeechSynthesisUtterance(text); u.voice = koVoice(); u.lang = u.voice.lang; u.rate = .95 * RATES[rateAt]; mine.u = u;
  u.onstart = () => { if (S.voice === mine) { mine.started = true; syncVoice(); } vlog('utt start'); };
  u.onboundary = e => {
    if (S.voice !== mine || S.cur !== 'A7' || !mine.stepText || !u.text.endsWith(mine.stepText)) return;
    const start = e.charIndex - (u.text.length - mine.stepText.length);
    if (start < 0 || start >= mine.stepText.length) return;
    const size = e.charLength || (/^\S+/u.exec(mine.stepText.slice(start))?.[0].length || 1);
    const display = $('#voice-step-text');
    if (display) display.innerHTML = esc(mine.stepText.slice(0, start)) + '<mark>' +
      esc(mine.stepText.slice(start, start + size)) + '</mark>' + esc(mine.stepText.slice(start + size));
  };
  u.onend = u.onerror = e => { vlog('utt', e.type, e.error || ''); if (S.voice !== mine || mine.paused) return; mine.speaking = false; syncVoice(); };
  speechSynthesis.cancel(); speakSoon(u);
}
// S.voice(mine)를 정한 뒤 부릅니다. 서버 음성이 있으면 파일로, 없거나 실패하면 브라우저 음성으로 읽습니다.
function speakText(text, mine) {
  if (I18N.lang === 'ko') {
    text = text.replace(/(?<![a-z0-9])(\d+(?:[.,]\d+)*)[ \t]*(ml|l|㎖|ℓ)(?![a-z0-9])/gi,
      (_, amount, unit) => `${amount} ${/^(ml|㎖)$/i.test(unit) ? '밀리리터' : '리터'}`);
  }
  mine.speaking = true; mine.u = { text }; player.pause(); if (canSpeak) speechSynthesis.cancel();
  mine.started = false;
  if (!S.speech) return browserSpeak(text, mine);
  mine.audio = true; vlog('speak server', text.slice(0, 24));
  ttsUrl(text).then(url => { vlog('tts ready', S.voice === mine ? '' : '(stale)'); if (S.voice !== mine) return; player.src = url; player.defaultPlaybackRate = player.playbackRate = RATES[rateAt];
    vas(hands.on ? 'play-and-record' : 'playback');
    if (!mine.paused) return player.play().then(() => vlog('play ok'), e => { vlog('play fail', e.name); throw e; }); })
    .catch(e => { vlog('fallback to browser', (e && (e.name || e.message)) || ''); if (S.voice === mine) browserSpeak(text, mine); });
}
F.A7 = () => { const c = S.cook, n = c.r.steps.length, v = S.voice;
  return `${hd(c.r.recipe_name, 'A6')}
${progress()}
<div class="sc" data-sc>
<div class="spk"><span class="aib">${svg(P.mic, 13)} 보이스 메이트</span><span id="vst">${voiceText()}</span></div>
<div class="orb ${v.paused || !v.speaking ? 'paused' : ''}" id="orb" style="margin-top:30px"><b></b><b></b><b></b><b></b><b></b></div>
<div class="cap voice-step ${v.started && v.speaking && !v.paused ? 'reading' : ''}" id="cap"><small>현재 단계</small><p id="voice-step-text">${esc(c.r.steps[c.step].text)}</p>${stepIngredients(c.r, c.r.steps[c.step])}</div>
${timer.end ? `<p class="vhint tmrl"><span>타이머</span><b id="tmrt" translate="no">${clock((timer.end - Date.now()) / 1000)}</b><button class="btn sm2" data-act="tmrOff">타이머 끄기</button></p>` : ''}
${canListen ? `<div class="hf">${S.hfAsk ? `<div class="opt hfask"><p>${S.speech ? '켜 두는 동안 말소리가 음성 인식을 위해 MATEat 서버를 거쳐 음성 인식 서비스(Groq)로 전송돼요. 그동안 화면은 꺼지지 않아요.' : '켜 두는 동안 주변 소리가 음성 인식을 위해 브라우저의 음성 인식 서버(Chrome은 Google)로 전송돼요. 그동안 화면은 꺼지지 않아요.'}</p><div class="rowb"><button class="btn pri sm2" data-act="hfYes">켜기</button><button class="btn sm2" data-act="hfNo">취소</button></div></div>`
  : `<button class="btn ${hands.on ? 'pri' : ''} hfb" data-act="handsfree" aria-pressed="${hands.on}">${svg(P.mic, 18)} ${hands.on ? '불러서 말하기 끄기' : '불러서 말하기 켜기'}</button>${hands.stuck ? `<button class="btn pri hftap" data-act="hfRestart">${svg(P.mic, 24)}<b>탭해서 계속 듣기</b><small>아이폰은 대답을 들은 뒤 한 번 눌러야 다시 들을 수 있어요</small></button>` : ''}`}<p class="vhint hfst" id="hfst" aria-live="polite">${hfText()}</p><p class="vhint hfheard" id="hfheard" translate="no"></p></div>` : ''}
${canListen ? `<div style="padding:16px 20px 0"><button class="btn ai micbig" data-act="mic" data-w="voice" ${S.busy ? 'disabled' : ''}>${svg(P.mic, 20)} <span id="micl">말로 하기</span></button><p class="vhint">“다음 단계”, “3단계로”, “5분 타이머”라고 말하거나 궁금한 점을 물어보세요.</p></div>` : ''}
${c.heard ? `<div class="cap vqa"><small>내가 한 말</small><span translate="no">${esc(c.heard.q)}</span>${c.heard.a === undefined ? '' : `<small>답</small>${c.heard.a === null ? '답을 찾고 있어요…' : fmt(c.heard.a)}`}</div>` : ''}
</div><div class="dock voice-controls">
<div class="rowb"><button class="btn" data-act="vstep" data-d="-1" ${c.step === 0 ? 'disabled' : ''}>이전 단계</button>
<button class="btn" data-act="vreplay" ${v.ok ? '' : 'disabled'}>다시 읽기</button>
${c.step < n - 1 ? '<button class="btn pri" data-act="vstep" data-d="1">다음 단계</button>' : '<button class="btn pri" data-act="finish">요리 완료</button>'}</div>
<button class="btn sm2" data-act="vpause" id="vp" ${v.ok ? '' : 'disabled'}>${svg(P.pause, 18)} ${v.paused ? '계속' : '일시정지'}</button>
</div>`; };
const voiceText = () => !S.voice.ok ? '이 기기에 맞는 음성이 없어 자막만 보여 드려요' : S.voice.paused ? '일시정지' : S.voice.speaking ? (S.voice.started ? '읽어주는 중' : '음성 준비 중') : '다 읽었어요';
function speakStep() {
  S.voice = { ok: hasVoice(), paused: false, speaking: false };
  if (S.voice.ok) {
    const said = S.cook.r.steps[S.cook.step].text, mine = S.voice;
    if (!I18N.ready(said)) { I18N.load([said]).then(() => { if (S.voice === mine && S.cur === 'A7') I18N.ready(said) ? speakStep() : (mine.ok = false, render(true)); }); if (S.cur === 'A7') render(true); return; }
    mine.stepText = I18N.t(said);
    speakText(`${I18N.t(`${S.cook.step + 1}단계`)}. ${mine.stepText}`, mine);
  }
  if (S.cur === 'A7') render(true);
}
function syncVoice() { if (S.cur !== 'A7') return;
  const reading = S.voice.started && S.voice.speaking && !S.voice.paused;
  $('#orb')?.classList.toggle('paused', !reading);
  $('#cap')?.classList.toggle('reading', !!reading);
  if (!reading && $('#voice-step-text mark')) $('#voice-step-text').textContent = I18N.t(S.cook.r.steps[S.cook.step].text);
  if ($('#vst')) $('#vst').textContent = I18N.t(voiceText());
  if ($('#vp')?.lastChild) $('#vp').lastChild.textContent = S.voice.paused ? ' 계속' : ' 일시정지';
}
function stopVoice() { if (canSpeak) speechSynthesis.cancel(); player.pause(); S.voice = { paused: false, speaking: false }; }
// 안드로이드 브라우저는 일시정지가 불안정해 멈춘 단계를 처음부터 다시 읽습니다.
function pauseVoice() { const v = S.voice, android = /Android/.test(navigator.userAgent);
  if (v.audio) {  // 서버 음성 파일은 그 자리에서 멈췄다가 이어 읽습니다.
    if (v.paused) { v.paused = false; player.play().catch(() => {}); } else if (v.speaking) { v.paused = true; player.pause(); } else return speakStep();
    return syncVoice(); }
  if (v.paused) { if (android) return speakStep(); speechSynthesis.resume(); v.paused = false; }
  else if (v.speaking) { v.paused = true; android ? speechSynthesis.cancel() : speechSynthesis.pause(); }
  else return speakStep();
  syncVoice(); }
if (canSpeak) speechSynthesis.onvoiceschanged = () => { if (S.cur === 'A7' && !S.voice.ok && koVoice()) speakStep(); };

/* 음성 입력: 누를 때마다 한 마디를 듣고 바로 보냅니다. Chrome·Edge·Safari에서만 됩니다. */
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition, canListen = !!SpeechRec;
const iOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const micB = w => canListen ? `<button type="button" class="micb" data-act="mic" data-w="${w}" aria-label="음성으로 입력" ${S.busy ? 'disabled' : ''}>${svg(P.mic, 18)}</button>` : '';
let rec = null;
function listen(done) {
  if (rec) { rec.stop(); return; }  // 듣는 중에 다시 누르면 멈춥니다.
  hfPause();
  if (document.featurePolicy && !document.featurePolicy.allowsFeature('microphone')) return micNote('not-allowed');  // 포털 iframe이 마이크를 막은 경우(Chrome)
  if (canSpeak) speechSynthesis.cancel(); player.pause(); if (S.voice.speaking) { S.voice.speaking = false; syncVoice(); }  // 안내 음성을 내 말로 듣지 않게
  const mark = on => { $$('[data-act="mic"]').forEach(b => b.classList.toggle('on', on)); const l = $('#micl'); if (l) l.textContent = I18N.t(on ? '명령을 듣는 중' : '말로 하기'); };
  if (S.speech && iOS) return capListen(done, mark);
  const r = rec = new SpeechRec(); r.lang = I18N.lang === 'en' ? 'en-US' : 'ko-KR'; r.interimResults = false; r.maxAlternatives = 1;
  r.onresult = e => { const said = (e.results[0][0].transcript || '').trim(); vlog('mic heard', said); if (said) done(said); };
  r.onerror = e => { vlog('mic error', e.error); if (e.error === 'aborted') return; if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(e.error)) return micNote(e.error);
    toast(e.error === 'no-speech' ? '말소리를 듣지 못했어요. 다시 눌러 말해 주세요.' : '음성을 알아듣지 못했어요. 다시 눌러 말해 주세요.'); };
  r.onend = () => { vlog('mic end'); if (rec === r) rec = null; mark(false); };
  vas('play-and-record'); vlog('mic start');
  try { r.start(); mark(true); } catch { rec = null; toast('음성을 알아듣지 못했어요. 다시 눌러 말해 주세요.'); }
}
/* 아이폰: 브라우저 음성 인식을 한 번 쓰면 그 뒤 안내 음성이 들리지 않고, 불러서 말하기 마이크도 소리 없이 0만 받습니다.
   서버 음성 인식이 있으면 '말로 하기'도 불러서 말하기와 같은 녹음(cap)으로 한 마디를 받아 서버에서 글자로 바꿉니다. */
function capListen(done, mark) {
  const started = Date.now();
  let wait = 0;
  const me = rec = {
    stop() {  // 듣는 중에 다시 누르면 지금까지 말한 것을 보냅니다.
      if (cap.seg && cap.once) { const d = cap.seg, once = cap.once; cap.seg = null; cap.once = null; capSend(d.chunks, cap.ctx.sampleRate, once); }
      else if (cap.once) end('');
    },
    abort() { end(''); },
  };
  function end(said, heard) {
    if (rec !== me) return;
    clearTimeout(wait); rec = null; cap.once = null; cap.seg = null; mark(false);
    if (!hands.on) capClose();
    vlog('mic end', said || '');
    if (said) done(said); else if (heard) toast('음성을 알아듣지 못했어요. 다시 눌러 말해 주세요.');
  }
  // 말하는 중이거나 글자로 바꾸는 중이면 조금 더 기다립니다.
  const timeout = () => { if (rec !== me) return;
    if ((cap.seg || !cap.once) && Date.now() - started < 20000) { wait = setTimeout(timeout, 1000); return; }
    end(''); toast('말소리를 듣지 못했어요. 다시 눌러 말해 주세요.'); };
  cap.once = said => end(said, true);
  mark(true); vlog('mic start (server)');
  capOpen().then(() => { if (rec === me) wait = setTimeout(timeout, 8000); },
    e => { end(''); micNote(e && e.name === 'NotFoundError' ? 'audio-capture' : 'not-allowed'); });
}
// 마이크를 못 쓸 때 이유와 할 일을 알려 줍니다. VibeHub 포털(iframe) 안에서는 포털이 마이크를 막을 수 있습니다.
const inFrame = (() => { try { return window.self !== window.top; } catch { return true; } })();
function micNote(err) {
  const old = $('.micnote'); if (old) old.remove();
  const lines = [], box = document.createElement('div'); box.className = 'micnote'; box.setAttribute('role', 'alert');
  if (inFrame) lines.push('포털 화면 안에서는 마이크가 막힐 수 있어요. 새 창에서 열면 음성 입력을 쓸 수 있어요(처음 화면부터 다시 시작할 수 있어요).');
  if (/CriOS|FxiOS|EdgiOS/.test(navigator.userAgent)) lines.push('아이폰의 Chrome·Firefox·Edge에서는 음성 인식이 안 될 수 있어요. Safari에서 열어 주세요.');
  if (!lines.length) lines.push(err === 'not-allowed' ? '마이크가 막혀 있어요. 주소창 왼쪽의 사이트 설정에서 마이크를 허용한 뒤 다시 눌러 주세요.'
    : err === 'audio-capture' ? '마이크를 찾지 못했어요. 마이크가 연결돼 있는지 확인해 주세요.' : '이 브라우저에서는 음성 인식 서비스를 쓸 수 없어요. 다른 브라우저에서 열거나 글로 입력해 주세요.');
  for (const l of lines) { const p = document.createElement('p'); p.textContent = I18N.t(l); box.append(p); }
  const row = document.createElement('div'); row.className = 'rowb';
  if (inFrame) { const a = document.createElement('a'); a.className = 'btn pri sm2'; a.href = location.origin + '/'; a.target = '_blank'; a.rel = 'noopener'; a.textContent = I18N.t('새 창에서 열기'); row.append(a); }
  const x = document.createElement('button'); x.type = 'button'; x.className = 'btn sm2'; x.textContent = I18N.t('닫기'); x.onclick = () => box.remove(); row.append(x);
  box.append(row); document.body.append(box);
}
// 보이스 메이트의 짧은 명령. 길거나 맞지 않으면 조리 질문으로 봅니다.
// 공백·문장부호를 뺀 말에 맞춥니다. '전자레인지…', '다시 끓여?' 같은 질문은 명령이 아닙니다.
const VOICE_CMDS = [['prev', /^이전(단계|$)|^(앞|전)단계|이전단계|^previous|^goback|^back$|^뒤로(가|가줘|가자)?$|^(이전|전)으로|^돌아가(줘)?$|^아까단계/],
  ['next', /^다음(단계|$)|다음단계|^next|^다음(거|꺼|것|은|으로|이요|요|가자|가|넘어가|보여줘|읽어줘|알려줘|말해줘|해줘)|^그다음|^넘어가|^넘겨|^(됐어|됐다|오케이|좋아|했어|다했어)다음|^goon$|^moveon|^whatsnext/],
  ['again', /^(다시|한번더)(들려|말해|읽어|알려)?(줘|주세요|줄래)?$|^repeat|again$|^뭐라고(요|했어|했지|했어요|하셨어요)?$|^방금뭐라|^(잘)?못들었어|^안들려|^다시한번(만)?(더)?(들려|말해|읽어|알려)?(줘|주세요|줄래)?$|^한번만더|^아까거|^(이|지금)단계(다시)?(들려|말해|읽어|알려)?(줘|주세요)?$|^what$|^pardon|^comeagain|^onemoretime/],
  ['hfoff', /^(이제)?(그만들어|듣지마|호출꺼)|^stoplistening/],
  ['pause', /^(멈춰|정지|그만|일시정지|잠깐)|^stop|^pause/], ['resume', /^계속(해|해줘|읽어|읽어줘)?$|^resume|^continue/],
  ['ingredients', /^재료(알려|읽어|뭐|말해|가뭐|$)|^ingredients|^whataretheingredients/], ['where', /^(지금)?몇(번째)?단계|어디까지|^whatstep|^whichstep/],
  ['first', /^처음부터|^첫단계|^맨처음|^startover|^fromthebeginning|^fromthetop/],
  ['finish', /^(요리)?(끝났어|끝났어요|다했어|다만들었어|완료)$|^요리끝|^(im)?done$|^finished$/]];
// 말 속 숫자: '3', '삼십', '세', '열두', 'three', 'twenty five'.
const KNUM = '\\d+|[일이삼사오육칠팔구십]+|(?:열|스물|스무|서른|마흔|쉰)?(?:하나|한|둘|두|셋|세|석|넷|네|다섯|여섯|일곱|여덟|아홉)|열|스물|스무|서른|마흔|쉰';
const ENUM = '\\d+|(?:twenty|thirty|forty|fifty|sixty)(?:one|two|three|four|five|six|seven|eight|nine)?|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|eleven|twelve|one|two|three|four|five|six|seven|eight|nine|ten|an|a';
const KO_N = { 하나: 1, 한: 1, 둘: 2, 두: 2, 셋: 3, 세: 3, 석: 3, 넷: 4, 네: 4, 다섯: 5, 여섯: 6, 일곱: 7, 여덟: 8, 아홉: 9, 열: 10, 스물: 20, 스무: 20, 서른: 30, 마흔: 40, 쉰: 50 };
const EN_N = { a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13,
  fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60 };
const ORD = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth'];
function toNum(s) {
  if (/^\d+$/.test(s)) return +s;
  if (/^[일이삼사오육칠팔구십]+$/.test(s)) { const D = '_일이삼사오육칠팔구', m = /^(?:([이삼사오육칠팔구])?(십))?([일이삼사오육칠팔구])?$/.exec(s);
    return m ? (m[2] ? (m[1] ? D.indexOf(m[1]) : 1) * 10 : 0) + (m[3] ? D.indexOf(m[3]) : 0) : NaN; }
  let m = /^(열|스물|스무|서른|마흔|쉰)?(하나|한|둘|두|셋|세|석|넷|네|다섯|여섯|일곱|여덟|아홉)?$/.exec(s);
  if (m && s) return (KO_N[m[1]] || 0) + (KO_N[m[2]] || 0);
  m = /^(twenty|thirty|forty|fifty|sixty)?(.*)$/.exec(s);
  return ((EN_N[m[1]] || 0) + (m[2] ? EN_N[m[2]] ?? NaN : 0)) || NaN;
}
// '5분', '1분30초', '3분반', '한시간', '5minutes' → 초(최대 6시간). 없으면 0.
function durOf(n) {
  const at = (num, unit) => { const m = new RegExp(`(${num})(?:${unit})`).exec(n); return m ? toNum(m[1]) : 0; };
  const sec = (at(KNUM, '시간') || at(ENUM, 'hours?|hrs?')) * 3600 + (at(KNUM, '분') || at(ENUM, 'minutes?|mins?')) * 60 + (at(KNUM, '초') || at(ENUM, 'seconds?|secs?'))
    + (/시간반|halfanhour/.test(n) ? 1800 : /분반|andahalfminutes?$/.test(n) ? 30 : 0);
  return sec > 0 && sec <= 6 * 3600 ? sec : 0;
}
// 요리 타이머(하나). 끝나면 삐 소리와 음성으로 알립니다.
const timer = { end: 0, id: 0, tick: 0 };
const clock = sec => { sec = Math.max(0, Math.ceil(sec)); return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`; };
const durText = sec => [[3600, '시간'], [60, '분'], [1, '초']].map(([u, w]) => { const v = Math.floor(sec / u); sec %= u; return v ? v + w : ''; }).filter(Boolean).join(' ');
let beepCtx = null;
function timerOff() { clearTimeout(timer.id); clearInterval(timer.tick); timer.end = 0; }
function timerSet(sec) {
  timerOff(); timer.end = Date.now() + sec * 1000; timer.id = setTimeout(timerDone, sec * 1000);
  timer.tick = setInterval(() => { const el = $('#tmrt'); if (el) el.textContent = clock((timer.end - Date.now()) / 1000); }, 1000);
  try { if (!cap.ctx && !beepCtx) beepCtx = new (window.AudioContext || window.webkitAudioContext)(); } catch { /* 소리를 못 내는 브라우저 */ }
}
function timerDone() {
  timerOff(); toast(I18N.t('타이머가 끝났어요!'));
  try { const ctx = cap.ctx || beepCtx; ctx.resume();
    [0, .35, .7].forEach(t => { const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = 880; g.gain.value = .25;
      o.connect(g).connect(ctx.destination); o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + .2); }); } catch { /* 소리를 못 내는 브라우저 */ }
  if (S.cur === 'A7') render(true);
  if (hasVoice()) say(I18N.t('타이머가 끝났어요!'));
}
// 안내 음성 속도: 천천히·빠르게 말하면 한 칸씩 바꿉니다.
const RATES = [.7, .85, 1, 1.15, 1.3];
let rateAt = 2;
// '간장 얼마나 넣어?'처럼 재료 양을 물으면 레시피에서 바로 답합니다. '대신', '없으면'이 들어간 말은 조리 질문으로 넘깁니다.
function ingredientAmount(n) {
  if (!/얼마|몇|양은|양이|얼만큼|어느정도|만큼|howmuch|howmany|amountof/.test(n) || /몇(분|초|시간|번|단계|도)|대신|말고|없으면|insteadof|without|minutes|seconds/.test(n)) return null;
  const c = S.cook, mods = modsOf(c.r.recipe_id);
  let best = null;
  c.r.ingredients.forEach((g, k) => { const m = mods[k];
    for (const name of [g.name, m && m.sub].filter(Boolean)) for (const w of [name, I18N.t(name)]) {
      const key = w.toLowerCase().replace(/[\s.,!?~'’-]+/g, '');
      if (key && n.includes(key) && (!best || key.length > best.len)) best = { g, m, len: key.length };
    } });
  if (!best) return null;
  const { g, m } = best, topic = josa(m && m.sub ? m.sub : g.name, '은', '는');
  return m && m.skip ? `${topic} 빼기로 했어요.` : g.amount ? `${topic} ${g.amount} 넣어요.` : `${topic} 양이 적혀 있지 않아요.`;
}
// 정해진 짧은 명령보다 먼저 보는 명령: 타이머, N단계로 이동, 몇 단계 앞뒤로, 읽기 속도, 재료 양.
function voiceExtra(n, c, last) {
  const rel = d => () => { const to = c.step + d;
    if (to < 0 || to > last) return say(I18N.t(to < 0 ? '첫 번째 단계예요.' : '마지막 단계예요. 다 만들었으면 요리 완료를 눌러 주세요.'));
    c.step = to; speakStep(); };
  const goTo = to => to >= 0 && to <= last ? rel(to - c.step) : () => say(I18N.t(`그 단계는 없어요. 전체 ${last + 1}단계예요.`));
  const left = () => say(I18N.t(timer.end ? `타이머 ${durText(Math.max(1, Math.ceil((timer.end - Date.now()) / 1000)))} 남았어요.` : '타이머가 없어요.'));
  if (/타이머|알람|timer|alarm/.test(n)) {
    if (/꺼|끄|취소|멈춰|중지|그만|없애|지워|해제|cancel|stop|clear|turnoff|delete/.test(n)) return () => { const had = timer.end; timerOff(); render(true); say(I18N.t(had ? '타이머를 껐어요.' : '타이머가 없어요.')); };
    const sec = durOf(n);
    if (sec) return () => { timerSet(sec); render(true); say(I18N.t(`타이머 ${durText(sec)} 맞췄어요.`)); };
    if (/맞춰|설정|켜|시작|^set|start/.test(n)) return () => say(I18N.t('시간을 같이 말해 주세요. 예: 5분 타이머'));
    return left;
  }
  if (/(재|알려|깨워)(줘|주세요|줄래)$|remindme/.test(n) && durOf(n)) { const sec = durOf(n); return () => { timerSet(sec); render(true); say(I18N.t(`타이머 ${durText(sec)} 맞췄어요.`)); }; }
  if (/^(남은시간|얼마남았|몇분남았)|time(is)?left|howlong(is)?(it)?left|timeremaining/.test(n)) return left;
  const SUF = '(?:로|으로)?(?:가|가줘|가자|이동|이동해|이동해줘|넘어가|넘어가줘|보여줘|읽어줘|들려줘|알려줘|말해줘)?(?:요|주세요)?$';
  let m = new RegExp(`^(${KNUM}|첫)(번째)?단계${SUF}`).exec(n);  // '두 단계'는 몇 단계 앞뒤로, '이 단계'는 지금 단계라서 '2단계', '두 번째 단계'만 이동으로 봅니다.
  if (m && (m[2] || /^\d+$/.test(m[1]) || /^(?!이$)[일이삼사오육칠팔구십]+$/.test(m[1]))) return goTo((m[1] === '첫' ? 1 : toNum(m[1])) - 1);
  if (new RegExp(`^맨?마지막단계${SUF}`).test(n)) return goTo(last);
  m = new RegExp(`^(?:goto|jumpto|skipto|moveto|go)?(?:the)?(?:step(${ENUM})|(${ORD.join('|')}|last)step)(?:please)?$`).exec(n);
  if (m) return goTo(m[1] ? toNum(m[1]) - 1 : m[2] === 'last' ? last : ORD.indexOf(m[2]));
  m = new RegExp(`^(${KNUM})(?:개)?단계(?:씩)?(?:더)?(앞으로|넘어가|건너뛰|다음으로|뒤로|이전으로|전으로|돌아가)`).exec(n);
  if (m && toNum(m[1])) return rel(toNum(m[1]) * (/뒤로|이전|전으로|돌아가/.test(m[2]) ? -1 : 1));
  m = new RegExp(`^(go|skip|move|jump)?(back|forward|ahead)?(${ENUM})steps?(back|backwards|forward|ahead)?(?:please)?$`).exec(n);
  if (m && toNum(m[3]) && (m[2] || m[4] || m[1] === 'skip')) return rel(toNum(m[3]) * (/back/.test((m[2] || '') + (m[4] || '')) ? -1 : 1));
  const sp = /^(좀|조금|더|약간|너무)*(천천히|느리게)(말해|읽어|해|얘기해)?(줘|주세요|줄래)?$|^너무빨라|^속도(좀)?(줄여|낮춰)|^(speak|talk|read)?(abit|alittle)?slower|^slowdown/.test(n) ? -1
    : /^(좀|조금|더|약간)*(빨리|빠르게)(말해|읽어|해|얘기해)?(줘|주세요|줄래)?$|^너무느려|^속도(좀)?(올려|높여)|^(speak|talk|read)?(abit|alittle)?faster|^speedup/.test(n) ? 1
    : /^(원래|보통|기본)속도|^normalspeed/.test(n) ? 0 : null;
  if (sp !== null) return () => { const to = sp ? rateAt + sp : 2;
    if (to < 0 || to >= RATES.length) return say(I18N.t(to < 0 ? '가장 느린 속도예요.' : '가장 빠른 속도예요.'));
    rateAt = to; speakStep(); };
  const amt = ingredientAmount(n);
  return amt && (() => say(I18N.t(amt)));
}
function voiceCommand(said) {
  const n = said.toLowerCase().replace(/[\s.,!?~'’-]+/g, ''), c = S.cook, last = c.r.steps.length - 1;
  const extra = n.length <= 24 && voiceExtra(n, c, last);
  if (extra) { c.heard = null; return extra(); }
  const cmd = n.length <= 16 && (VOICE_CMDS.find(([, re]) => re.test(n)) || [])[0];
  if (!cmd) return voiceAsk(said);
  c.heard = null;
  if (cmd === 'next' || cmd === 'prev') {
    const to = c.step + (cmd === 'next' ? 1 : -1);
    if (to < 0 || to > last) return say(I18N.t(cmd === 'next' ? '마지막 단계예요. 다 만들었으면 요리 완료를 눌러 주세요.' : '첫 번째 단계예요.'));
    c.step = to; return speakStep();
  }
  if (cmd === 'again') return speakStep();
  if (cmd === 'first') { c.step = 0; return speakStep(); }
  if (cmd === 'where') return say(I18N.t(`전체 ${last + 1}단계 중 ${c.step + 1}단계예요.`));
  if (cmd === 'ingredients') return say(`${I18N.t('재료')}: ${c.r.ingredients.map((g, k) => { const m = modsOf(c.r.recipe_id)[k];
    return m && m.skip ? '' : `${I18N.t(m ? m.sub : g.name)} ${I18N.t(g.amount || '')}`.trim(); }).filter(Boolean).join(', ')}`);
  if (cmd === 'finish') return A.finish();
  if (cmd === 'hfoff') { stopHands(); return say(I18N.t('불러서 말하기를 껐어요.')); }
  if (cmd === 'pause') { if (S.voice.speaking && !S.voice.paused) pauseVoice(); return render(true); }
  if (S.voice.paused) pauseVoice(); else speakStep();
}
async function voiceAsk(said) {
  const c = S.cook; c.heard = { q: said, a: null }; render(true);
  await send(c.qa, I18N.back(said), c.r, 'A7');
  const t = c.qa.at(-1), a = t.err || (t.res && t.res.answer) || (t.res && t.res.cards.length ? '조리 화면에 레시피 카드를 보여 드렸어요.' : '답을 찾지 못했어요. 다르게 물어봐 주세요.');
  if (c.heard && c.heard.q === said) { c.heard.a = a; if (S.cur === 'A7') { render(true); say(I18N.t(a).replace(/\*\*/g, '')); } }
}
function say(text) {
  S.voice = { ok: hasVoice(), paused: false, speaking: false };
  if (S.voice.ok) speakText(text, S.voice);
  syncVoice();
}

/* 불러서 말하기: 보이스 메이트에서 켜 두면 '메이트잇아'라고 부를 때 명령을 받습니다. 브라우저 음성 인식을 계속 켜 두고,
   안내 음성을 읽거나 답을 기다리는 동안 들은 말은 쓰지 않습니다. 화면을 떠나거나 다른 탭으로 가면 꺼집니다.
   읽는 동안에는 듣기를 끊고, 끝나면 다시 켭니다. 아이폰(Safari 엔진)은 화면을 누르지 않고 다시 켠 듣기가 소리를 받지 못하므로,
   켠 뒤 3초가 지나도 소리를 받지 못하면 '지금은 듣지 못해요'로 바꾸고 화면 아래에 큰 '탭해서 계속 듣기'를 보여 줍니다. */
const hands = { on: false, rec: null, armed: 0, wantArm: false, follow: false, lock: null, tick: 0,
  quietAt: 0, startedAt: 0, audio: false, stuck: false, talkAt: 0, heard: '' };
const FOLLOW_MS = 10000;  // 대화 모드: 답을 읽은 뒤 이 시간 동안은 부르지 않아도 이어서 받습니다.
// 인식기가 '메이트 잇아', '매이트이야', 'MATEat'처럼 다르게 적어도 받습니다.
// 꼬리(잇아·이야·잇다…)는 뒤가 띄어쓰기·문장부호·끝일 때만 붙입니다('메이트 다음 단계'의 '다'는 명령).
const WAKE = /(?<![가-힣a-z])(?:hey\s*)?(?:(?:메|매)\s*이?\s*[트드]|메잇|mat(?:ey|e))(?:\s*(?:잇\s*[아야다어]|있\s*[아어]|이\s*[야다아사]|잇|있|이|아|야|다|어|eat|at|it)(?=$|[\s,.!?~]))?/i;
// 앱이 읽기를 시작한 순간(S.voice.speaking)부터 브라우저가 끝을 알릴 때까지를 '읽는 중'으로 봅니다.
const talking = () => (canSpeak && speechSynthesis.speaking && !speechSynthesis.paused) || (S.voice.speaking && !S.voice.paused);
/* 서버 인식(S.speech): 켤 때 마이크 녹음을 한 번 열어 두고, 말소리 구간(앞 0.3초 포함, 0.8초 쉬면 끝)을 /api/stt로 보냅니다.
   듣기 멈춤·재개는 녹음을 끊지 않고 들어온 소리를 받지 않거나 다시 받는 것으로 합니다(아이폰에서 녹음은 안내 음성 뒤에도 유지됩니다). */
const cap = { stream: null, ctx: null, proc: null, pre: [], seg: null, quiet: 0, noise: 0.01, heardAt: 0, once: null };
// Whisper가 조용한 구간을 이런 말로 지어낼 때가 있어 버립니다.
const PHANTOM = /^(감사합니다|고맙습니다|시청해\s*주셔서\s*감사합니다|구독과\s*좋아요.*|좋아요와\s*구독.*|MBC\s*뉴스.*|thank\s*you( for watching)?|you)[.!\s]*$/i;
function capLive() { const tr = cap.stream && cap.stream.getAudioTracks()[0]; return !!tr && tr.readyState === 'live' && !tr.muted && cap.ctx.state === 'running' && Date.now() - cap.heardAt < 2000; }
async function capOpen() {  // 화면을 누른 순간에 불러야 아이폰에서 소리를 받습니다.
  if (cap.stream && Date.now() - cap.heardAt > 2000) capClose();  // 0만 받던 녹음은 통째로 다시 엽니다.
  if (!cap.ctx) cap.ctx = new (window.AudioContext || window.webkitAudioContext)();
  await cap.ctx.resume().catch(() => {});
  const tr = cap.stream && cap.stream.getAudioTracks()[0];
  if (tr && tr.readyState === 'live' && !tr.muted) return;
  if (tr) tr.stop();
  vas('play-and-record');
  cap.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  if (cap.proc) cap.proc.disconnect();
  cap.proc = cap.ctx.createScriptProcessor(4096, 1, 1); cap.ctx.createMediaStreamSource(cap.stream).connect(cap.proc); cap.proc.connect(cap.ctx.destination);
  cap.proc.onaudioprocess = capAudio; cap.pre = []; cap.seg = null; cap.heardAt = Date.now();
  vlog('capOpen', 'ctx=' + cap.ctx.state, 'rate=' + cap.ctx.sampleRate, 'trk=' + vtrk());
}
function capClose() { if (cap.stream) cap.stream.getTracks().forEach(t => t.stop()); if (cap.proc) cap.proc.disconnect(); if (cap.ctx) cap.ctx.close().catch(() => {}); Object.assign(cap, { stream: null, ctx: null, proc: null, pre: [], seg: null }); }
function capAudio(e) {
  const raw = e.inputBuffer.getChannelData(0);
  if (raw.some(v => v !== 0)) cap.heardAt = Date.now();  // 아이폰은 마이크를 열어 둔 채 0만 넘길 때가 있습니다.
  if (!hands.rec && !cap.once) { cap.seg = null; return; }  // 읽는 중·멈춤이면 받지 않습니다('말로 하기' 중이면 받습니다).
  const x = new Float32Array(raw), now = Date.now(), rate = cap.ctx.sampleRate;
  let s = 0; for (const v of x) s += v * v; const lv = Math.sqrt(s / x.length);
  if (!cap.seg) cap.noise = cap.noise * 0.95 + Math.min(lv, 0.05) * 0.05;
  const loud = lv > Math.max(0.02, cap.noise * 3);
  if (VDBG) { vlv.max = Math.max(vlv.max, lv); if (now - vlv.at > 1000) { vlog('mic level max=' + vlv.max.toFixed(3), 'noise=' + cap.noise.toFixed(3), 'need>' + Math.max(0.02, cap.noise * 3).toFixed(3), cap.seg ? 'in-speech' : ''); vlv.max = 0; vlv.at = now; } }
  if (!cap.seg) {
    cap.pre.push(x); while (cap.pre.length > Math.ceil(0.3 * rate / x.length)) cap.pre.shift();
    if (loud) { cap.seg = { chunks: [...cap.pre], start: now }; cap.quiet = 0; vlog('speech start'); }
    return;
  }
  cap.seg.chunks.push(x);
  if (loud) cap.quiet = 0; else if (!cap.quiet) cap.quiet = now;
  const long = now - cap.seg.start;
  if ((cap.quiet && now - cap.quiet > 800) || long > 8000) {
    const done = cap.seg; cap.seg = null; cap.pre = [];
    vlog('speech end', long + 'ms', long > 1100 ? 'send' : 'too short');
    if (long > 1100) { const once = cap.once; cap.once = null; capSend(done.chunks, rate, once); }
  }
}
function capWav(chunks, rate) {  // 16kHz 모노 16비트 WAV
  const total = chunks.reduce((n, c) => n + c.length, 0), ratio = rate / 16000, out = new Int16Array(Math.floor(total / ratio)), all = new Float32Array(total);
  let o = 0; for (const c of chunks) { all.set(c, o); o += c.length; }
  for (let i = 0; i < out.length; i++) { const a = Math.floor(i * ratio), b = Math.min(total, Math.floor((i + 1) * ratio)); let s = 0; for (let j = a; j < b; j++) s += all[j]; out[i] = Math.max(-1, Math.min(1, s / Math.max(1, b - a))) * 32767; }
  const v = new DataView(new ArrayBuffer(44 + out.length * 2)), w = (p, s) => { for (let i = 0; i < s.length; i++) v.setUint8(p + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); v.setUint32(4, 36 + out.length * 2, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, out.length * 2, true);
  new Int16Array(v.buffer, 44).set(out);
  return new Blob([v.buffer], { type: 'audio/wav' });
}
async function capSend(chunks, rate, once) {
  try {
    const res = await fetch('/api/stt', { method: 'POST', headers: { 'Content-Type': 'audio/wav', 'X-Lang': I18N.lang }, body: capWav(chunks, rate) });
    const d = await res.json().catch(() => ({}));
    vlog('stt', res.status, d.text || d.error || '');
    if (!res.ok) { if (res.status === 503) { S.speech = false; stopHands(); if (!once) toast('서버 음성 인식을 쓸 수 없어요. 불러서 말하기를 다시 켜 주세요.'); } return once && once(''); }
    const said = (d.text || '').trim(), ok = !!said && !PHANTOM.test(said);
    if (once) return once(ok ? said : '');
    if (ok) hfHeard(said);
  } catch { if (once) once(''); /* 불러서 말하기는 한 번 놓쳐도 다음 말을 받습니다. */ }
}
const hfLive = () => hands.on && !hands.stuck && !!hands.rec && hands.audio && !S.busy && !talking();
const hfText = () => !hands.on ? '켜 두면 “메이트잇아, 다음 단계”처럼 불러서 말할 수 있어요.'
  : hands.stuck ? '지금은 듣지 못해요 · 아래를 탭하면 다시 들어요'
  : S.busy || talking() ? '지금은 듣지 않아요 · 안내가 끝나면 다시 들어요'
  : !hfLive() ? '듣기를 준비하고 있어요…'
  : hands.armed > Date.now() ? '명령을 듣는 중'
  : '듣고 있어요 · “메이트잇아”라고 불러 주세요';
function hfStatus() {
  const el = $('#hfst'), h = $('#hfheard');
  if (el) { el.textContent = I18N.t(hfText()); el.classList.toggle('live', hfLive()); el.classList.toggle('idle', hands.on && !hfLive()); }
  if (h) h.textContent = hands.on && hands.heard ? `${I18N.t('들은 말')}: “${hands.heard}”` : '';
}
function hfPause() {
  const r = hands.rec; hands.rec = null;
  if (r === cap) return hfStatus();  // 서버 인식은 녹음을 끊지 않고 받지만 않습니다.
  if (r) { r.onend = r.onresult = r.onerror = r.onaudiostart = null; try { r.abort(); } catch { /* 이미 멈춤 */ } }
  hfStatus();
}
function hfListen() {
  if (!hands.on || hands.stuck || hands.rec || rec || S.cur !== 'A7' || S.busy || talking()) return;
  if (S.speech) {  // 녹음은 켤 때 열어 둔 것을 다시 받기만 합니다. 마이크가 끊겨 있으면 멈춘 것으로 봅니다.
    if (!cap.stream) return;
    hands.rec = cap; hands.audio = capLive(); hands.startedAt = Date.now(); return hfStatus();  // 끊겨 있으면 3초 뒤 '탭해서 계속 듣기'
  }
  const r = hands.rec = new SpeechRec(); r.lang = I18N.lang === 'en' ? 'en-US' : 'ko-KR'; r.interimResults = false; r.maxAlternatives = 1;
  r.continuous = !/Android/.test(navigator.userAgent);  // 안드로이드는 연속 듣기가 불안정해 한 마디씩 다시 켭니다.
  r.onaudiostart = () => { vlog('hf audiostart'); if (hands.rec === r) hands.audio = true; };
  r.onresult = e => { for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) hfHeard((e.results[i][0].transcript || '').trim()); };
  r.onerror = e => { vlog('hf error', e.error); if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(e.error)) { stopHands(); micNote(e.error); } };
  r.onend = () => { vlog('hf end'); if (hands.rec === r) { hands.rec = null; hfStatus(); } };
  vlog('hf start web');
  hands.audio = false; hands.startedAt = Date.now();
  try { r.start(); } catch { hands.rec = null; }
  hfStatus();
}
function hfTick() {
  // 아이폰은 마이크가 켜진 동안 소리를 내지 않으면서 '읽는 중'으로만 남을 때가 있습니다. 너무 오래 끝나지 않으면 끊고 다시 듣습니다.
  if (talking()) {
    if (!hands.talkAt) hands.talkAt = Date.now();
    if (Date.now() - hands.talkAt > 6000 + ((S.voice.u && S.voice.u.text.length) || 0) * 250) {
      vlog('talk timeout'); if (canSpeak) speechSynthesis.cancel(); player.pause(); hands.talkAt = 0; S.voice.speaking = false; syncVoice(); toast('안내 음성이 나오지 않아 멈췄어요. 자막을 봐 주세요.');
    }
  } else hands.talkAt = 0;
  const busy = S.busy || talking();
  if (busy) {
    hands.quietAt = 0;
    if (hands.rec) hfPause();  // 읽는 동안에는 듣기를 끊었다가 끝나면 다시 켭니다.
  } else if (!hands.quietAt) hands.quietAt = Date.now();
  // 읽기가 끝나고 듣고 있으면 대화 모드 시간을 셉니다.
  if (!busy && hands.wantArm && hands.rec && Date.now() - hands.quietAt >= 300) {
    hands.follow = hands.wantArm === 'follow'; hands.wantArm = false; hands.armed = Date.now() + FOLLOW_MS;
  }
  if (hands.rec === cap) hands.audio = capLive();
  if (hands.rec && !hands.audio && Date.now() - hands.startedAt > 3000) { vlog('hf stuck (no audio 3s)'); hfPause(); hands.stuck = true; render(true); return; }
  if (!hands.rec) hfListen();
  hfStatus();
}
function hfHeard(said) {
  if (!said || !hands.on) return;
  // 읽는 중이거나 막 끝났을 때 들은 말은 쓰지 않습니다.
  if (S.busy || talking() || !hands.quietAt || Date.now() - hands.quietAt < 500) return vlog('heard ignored', said, S.busy ? 'busy' : talking() ? 'talking' : 'just ended');
  hands.heard = said; hfStatus();
  const m = WAKE.exec(said), armed = hands.armed > Date.now();
  vlog('heard', said, m ? 'wake' : armed ? 'armed' : 'no wake');
  if (!m && !armed) return;  // 부르지 않은 말에는 반응하지 않습니다.
  hands.armed = 0;
  const rest = m ? said.slice(m.index + m[0].length).replace(/^[\s,.!?~]+/, '').trim() : said;
  hfPause();
  if (!rest || (m && norm(rest).length < 2)) { hands.wantArm = 'call'; return say(I18N.t('네, 말씀하세요')); }
  hands.wantArm = 'follow';  // 답을 읽고 나면 호출어 없이 이어서 받습니다('그만 들어'면 stopHands가 지웁니다).
  voiceCommand(rest);
}
async function startHands() {
  if (document.featurePolicy && !document.featurePolicy.allowsFeature('microphone')) return micNote('not-allowed');
  vlog('startHands', S.speech ? 'server stt' : 'browser stt');
  hands.on = true; hands.armed = 0; hands.wantArm = false; hands.stuck = false; hands.quietAt = 0; hands.heard = ''; render(true);
  clearInterval(hands.tick);
  hands.tick = setInterval(hfTick, 400);
  if (S.speech) { try { await capOpen(); } catch (e) { hands.on = false; clearInterval(hands.tick); render(true); return micNote(e && e.name === 'NotFoundError' ? 'audio-capture' : 'not-allowed'); } }
  hfListen();
  try { if ('wakeLock' in navigator) hands.lock = await navigator.wakeLock.request('screen'); } catch { /* 화면 꺼짐 방지를 못 쓰는 브라우저 */ }
}
function stopHands() {
  if (!hands.on) return;
  vlog('stopHands');
  hands.on = false; clearInterval(hands.tick); hfPause(); capClose(); hands.armed = 0; hands.wantArm = false; hands.stuck = false;
  if (hands.lock) { hands.lock.release().catch(() => {}); hands.lock = null; }
  if (S.cur === 'A7') render(true);
}
document.addEventListener('visibilitychange', () => { if (document.hidden) stopHands(); });
// 진단: 보이스 메이트 화면에서 상태가 바뀔 때마다 한 줄씩 남깁니다.
let vlast = '';
if (VDBG) setInterval(() => { if (S.cur !== 'A7') return vlast = '';
  const s = `talk=${talking() ? 1 : 0} voice=${S.voice.speaking ? 'speaking' : 'idle'}${S.voice.paused ? '/paused' : ''}${S.voice.audio ? '/file' : ''} ss=${canSpeak ? (speechSynthesis.speaking ? 1 : 0) + (speechSynthesis.pending ? 'q' : '') + (speechSynthesis.paused ? 'p' : '') : '-'} `
    + `player=${player.paused ? 'paused' : 'playing'} hf=${hands.on ? 1 : 0} rec=${hands.rec === cap ? 'cap' : hands.rec ? 'web' : '-'} audio=${hands.audio ? 1 : 0} stuck=${hands.stuck ? 1 : 0} `
    + `ctx=${cap.ctx ? cap.ctx.state : '-'} trk=${vtrk()} session=${(navigator.audioSession && navigator.audioSession.type) || '-'} busy=${S.busy ? 1 : 0}`;
  if (s !== vlast) vlog(vlast = s); }, 300);

/* A8 요리 완료 */
// 재고와 환산할 수 있는 단위. 예전에 저장한 단위(모, 대 등)는 그 단위로만 뺍니다.
const unitsFor = u => ['g', 'kg'].includes(u) ? ['g', 'kg'] : ['ml', 'L', 'l'].includes(u) ? ['ml', 'L'] : [u];
const inUnit = (amount, from, to) => { const k = u => u === 'kg' || u === 'L' || u === 'l' ? 1000 : 1; return +(amount * k(from) / k(to)).toFixed(6); };
function leftText(name) { const u = S.cook.used[name], it = itemOf(name), left = +(inUnit(it.amount, it.unit, u.unit) - u.amount).toFixed(6);
  return !(u.amount > 0) ? '사용량을 적어 주세요' : left < 0 ? `${amountText(it)}만 있어요` : left === 0 ? '다 써서 냉장고에서 빠져요' : `남는 양 ${left}${u.unit}`; }
function useRow(s) { const u = S.cook.used[s.name], n = esc(s.name);
  return `<div class="use"><button class="chk ${u ? 'on' : ''}" data-act="used" data-n="${n}" aria-pressed="${!!u}"><span class="cb">${svg(P.check, 16)}</span><span class="t" style="text-decoration:none">${n} <em>${esc(amountText(s))}</em></span></button>${!u ? '' : `<div class="userow">${['개','팩'].includes(u.unit) ? `<button class="btn sm2" data-act="usedStep" data-n="${n}" data-d="-1" aria-label="${n} 하나 줄이기">−</button>` : ''}<input class="in1" type="number" inputmode="decimal" step="any" min="0" value="${u.amount}" data-used="${n}" aria-label="${n} 사용량">${['개','팩'].includes(u.unit) ? `<button class="btn sm2" data-act="usedStep" data-n="${n}" data-d="1" aria-label="${n} 하나 늘리기">＋</button>` : ''}${unitsFor(s.unit).length > 1 ? `<select class="in1" data-usedunit="${n}" aria-label="${n} 단위">${unitsFor(s.unit).map(x => `<option ${x === u.unit ? 'selected' : ''}>${x}</option>`).join('')}</select>` : `<span class="uu">${esc(u.unit)}</span>`}<button class="btn sm2" data-act="usedAll" data-n="${n}">전부</button></div><small class="left" data-left="${n}">${esc(leftText(s.name))}</small>`}</div>`; }
F.A8 = () => { const c = S.cook, d = c.done, end = c.end;
  if (end) return `<div class="sc" data-sc><div class="done"><span class="ring">${svg(P.check, 28)}</span><div><h3>잘 먹겠습니다!</h3><p>${esc(c.r.recipe_name)}${end.cook_count ? ` · ${end.cook_count}번째 요리` : ''}</p></div></div>
${c.ask ? `<div class="blk"><h5>찜한 요리에 추가할까요?</h5><p>이 레시피를 ${end.cook_count}번 요리했어요.</p><div class="rowb"><button class="btn pri" data-act="favYes">찜한 요리에 추가</button><button class="btn" data-act="favNo">나중에</button></div></div>` : ''}
<div class="blk">${Object.keys(c.used).length ? `<p>냉장고에서 ${esc(Object.entries(c.used).map(([n, u]) => `${n} ${u.amount}${u.unit}`).join(', '))}만큼 뺐어요.</p>` : ''}<div class="rowb">${S.user ? '<button class="btn pri" data-go="B7">요리 노트 보기</button>' : ''}<button class="btn" data-go="A1">홈으로</button></div></div>
${c.mealSaved ? '<div class="blk"><button class="btn sm2" data-act="openMeals" data-from="A8">식단 기록 보기</button></div>' :
  `<details class="blk meal-form"><summary>식단에 기록하기</summary><form data-form="mealLog">
    <label class="stock-field">날짜<input class="in1" id="meal-date" type="date" value="${calendarDay()}" required></label>
    <label class="stock-field">끼니<select class="in1" id="meal-slot">${mealOptions()}</select></label>
    <label class="stock-field">완성 사진 (선택)<input id="meal-photo" type="file" accept="image/jpeg,image/png,image/webp"></label>
    <button class="btn pri sm2" type="submit">식단 기록 저장</button>
  </form></details>`}</div>`;
  const stock = [...new Map(d.ingredients.flatMap(i => i.stock).map(s => [s.name, s])).values()];
  return `<div class="sc" data-sc>
<div class="done"><span class="ring">${svg(P.check, 28)}</span><div><h3>요리가 완성됐어요!</h3><p>${esc(c.r.recipe_name)} · ${timeText(c.r)}</p></div></div>
${d.logged_in ? `<div class="blk"><h5>이 레시피는 어땠나요?</h5><div class="stars" id="stars">${[1, 2, 3, 4, 5].map(i => `<button data-act="star" data-n="${i}" class="${i <= c.rating ? 'on' : ''}" aria-label="별 ${i}개">${STAR}</button>`).join('')}</div><textarea class="fb" id="fb" placeholder="다음에 참고할 메모를 남겨 보세요" aria-label="메모" maxlength="200">${esc(c.note)}</textarea></div>
<div class="blk"><h5>나의 요리 노트에 저장할까요?</h5><div class="rowb"><button class="btn ${c.save ? 'pri' : ''}" data-act="save" data-v="1" aria-pressed="${c.save}">레시피 저장</button><button class="btn ${c.save ? '' : 'pri'}" data-act="save" data-v="" aria-pressed="${!c.save}">저장 안 함</button></div></div>`
    : '<div class="blk"><h5>요리 노트</h5><p>로그인하면 요리 노트에 저장하고 요리 횟수를 기록할 수 있어요.</p></div>'}
<div class="blk" id="cons"><h5>냉장고 재료 업데이트</h5>${stock.length ? `<p>쓴 재료를 누르고 사용량을 적어 주세요. 쓴 만큼 냉장고에서 빠져요.</p><div class="uses">${stock.map(useRow).join('')}</div>` : '<p>이 레시피에 쓰인 재료 중 내 냉장고에 있는 재료가 없어요.</p>'}</div>
${c.err ? `<p class="errp" role="alert">${esc(c.err)}</p>` : ''}</div>
<div class="dock"><button class="btn pri" data-act="complete" aria-busy="${S.busy}" ${S.busy ? 'disabled' : ''}>${S.busy ? '저장 중…' : '완료'}</button><button class="btn" data-go="A6" ${S.busy ? 'disabled' : ''}>돌아가기</button></div>`; };

/* B 내 냉장고 */
const extFridge = d => `${d.logo ? '<img class="lg" src="/logo.png" alt="MATEat">' : ''}<span class="hd2"></span>`;
const cartIconButton = from => {
  const label = esc(I18N.t('장바구니'));
  return `<button class="ib" type="button" data-act="openShopping" data-from="${from}" aria-label="${label}" title="${label}">${svg('<path d="M2 3h3l3 12h11l2-8H6"/><circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/>', 18)}</button>`;
};
F.B1 = () => `${pageHeader('내 냉장고', false, cartIconButton('B1'))}
<div class="b1c"><button class="ext" data-go="B2" aria-label="냉장고 열기" style="cursor:pointer;--w:238px">${extFridge(S.design)}</button><div class="plinth" style="width:214px"></div><p class="tap">냉장고를 눌러 안을 확인하세요</p></div>
${nav('B1')}`;
const FRIDGE_ORDER = {name:'이름순', expiry:'소비기한순', recent:'최근 등록순'};
const EXPIRING_DAYS = 3;
const calendarDay = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
function daysUntil(useBy, today = calendarDay()) {
  return useBy ? Math.round((Date.parse(useBy) - Date.parse(today)) / 86400000) : null;
}
function fridgeReviewDate(stock) {
  const review = S.user?.profile?.onboarding_fridge_review_dates?.[stock.name];
  if (!stock.use_by && stock.created_at && review?.created_at === stock.created_at) return review.date;
  return '';
}
function item(n, list = false) {
  const stock = itemOf(n), amount = amountText(stock);
  const days = daysUntil(stock.use_by), reviewDate = fridgeReviewDate(stock);
  const expiry = reviewDate ? I18N.t('확인 예정일') + ' ' + reviewDate
    : days === null ? I18N.t('기한 미등록') : days < 0 ? I18N.t('기한 지남') : days === 0 ? I18N.t('오늘') : days <= EXPIRING_DAYS ? `D-${days}` : stock.use_by;
  const meta = list ? ` · ${expiry}` : '';
  return `<button class="item ${S.newItem === n ? 'new' : ''} ${S.sel === n ? 'sel' : ''}" type="button" data-act="editFridgeItem" aria-expanded="${S.sel === n}" data-name="${esc(n)}" aria-label="${esc(n + ' ' + amount + meta)}"><span class="ico" aria-hidden="true">${icoFor(n)}</span><span class="nm">${esc(n)}</span><span class="am2">${esc(amount)}</span>${list ? `<span class="stock-expiry ${days !== null && days <= EXPIRING_DAYS ? 'urgent' : ''}" title="${esc(stock.use_by || reviewDate)}">${esc(expiry)}</span>` : ''}</button>`;
}
function fridgeListMarkup(shelves) {
  const labels = Object.entries(FRIDGE_ORDER).map(([key, label]) =>
    `<option value="${key}" ${S.fridgeOrder === key ? 'selected' : ''}>${I18N.t(label)}</option>`).join('');
  const occupied = shelves.map(([category, names]) => [category, S.fridgeExpiring
    ? names.filter(name => { const days = daysUntil(itemOf(name).use_by); return days !== null && days >= 0 && days <= EXPIRING_DAYS; })
    : names]).filter(([, names]) => names.length);
  const empty = shelves.filter(([, names]) => !names.length);
  const order = S.fridgeOrder;
  const compare = (a, b) => {
    const first = itemOf(a), second = itemOf(b);
    const dates = order === 'expiry' ? (first.use_by || '9999-12-31').localeCompare(second.use_by || '9999-12-31')
      : order === 'recent' ? (Date.parse(second.created_at) || 0) - (Date.parse(first.created_at) || 0) : 0;
    return dates || fridgeSort.compare(a, b);
  };
  return `<div class="fridge-list">
    <div class="fridge-list-controls"><label class="fridge-expiring-filter">
      <input id="fridge-expiring" type="checkbox" ${S.fridgeExpiring ? 'checked' : ''}>
      <span>${svg(S.fridgeExpiring ? P.check : P.clock, 15)}${I18N.t('임박 재료만')}</span></label>
      <label class="fridge-order">${I18N.t('정렬')} <select id="fridge-order">${labels}</select></label></div>
    ${occupied.length ? occupied.map(([category, names]) => `<section><h5>${esc(category)}
      <span class="shelf-count">${I18N.lang === 'en' ? names.length + ' items' : names.length + '종'}</span></h5>
      <ul role="list">${names.sort(compare).map(name => `<li class="fridge-list-row">${item(name, true)}
        <button class="ib" data-act="findIngredientRecipes" data-name="${esc(name)}" aria-label="${I18N.t('이 재료로 요리 찾기')} · ${esc(name)}" title="${I18N.t('이 재료로 요리 찾기')}">${svg(P.search,16)}</button></li>`).join('')}</ul></section>`).join('')
      : `<p class="hint">${I18N.t(S.fridgeExpiring ? '소비기한이 임박한 재료가 없어요.' : '냉장고에 재료가 없어요.')}</p>`}
    ${empty.length && !S.fridgeExpiring ? `<details class="fridge-empty"><summary>${I18N.t('빈 카테고리')} (${empty.length})</summary>
      <ul role="list">${empty.map(([category]) => `<li>${esc(category)}</li>`).join('')}</ul></details>` : ''}
  </div>`;
}
function fridgeFields(stock = {}) {
  const reviewDate = fridgeReviewDate(stock);
  return `<label class="stock-field">${I18N.t('소비기한 (선택)')}<input id="use-by" class="in1" type="date" value="${esc(stock.use_by || '')}" ${reviewDate ? 'aria-describedby="fridge-review-date"' : ''}></label>${reviewDate ? `<p class="hint" id="fridge-review-date">${I18N.t('확인 예정일')} ${esc(reviewDate)} · ${I18N.t('보관 상태를 확인하고, 포장에 소비기한이 있으면 입력해 주세요.')}</p>` : ''}`;
}
const fridgeFieldValues = () => ({use_by: $('#use-by').value || null});
const unitSel = u => `<select class="in1" id="unit" required aria-label="단위">${u && !UNITS.includes(u) ? `<option value="">${esc(u)} → 선택</option>` : ''}${UNITS.map(x => `<option ${x === (u || 'g') ? 'selected' : ''}>${x}</option>`).join('')}</select>`;
F.B2 = () => {
  const shelves = fridgeShelves();
  const switchLabel = I18N.t(S.fridgeList ? '선반 보기' : '목록 보기');
  const switchIcon = S.fridgeList ? P.fridge : '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>';
  const toggle = `<button class="ib" type="button" id="fridge-view-toggle" data-act="toggleFridgeView"
    aria-controls="fridge-stock" aria-label="${esc(switchLabel)}" title="${esc(switchLabel)}">${svg(switchIcon, 20)}</button>`;
  const contents = S.fridgeList
    ? fridgeListMarkup(shelves)
    : `<div class="fridge"><div class="lt"></div>${shelves.map(([category, names]) => `<section class="shelf" data-category="${category}"><h5>${category}${names.length ? `<span class="shelf-count">${names.length}</span>` : ''}</h5><div class="shelf-items">${names.map(name => item(name)).join('')}</div></section>`).join('')}</div><div style="height:8px"></div>`;
  return `${hd('내 냉장고', 'B1', cartIconButton('B2') + toggle)}
${S.banner ? `<div class="banner">${svg(P.check, 18)} <span>${esc(S.banner)}</span></div>` : `<p class="hint">${S.user ? '재료를 눌러 수량을 바꿀 수 있어요.' : '예시 냉장고예요. 로그인하면 내 냉장고가 저장돼요.'}</p>`}
<div class="sc" id="fridge-stock" data-sc>${contents}</div>
${S.sel ? `<form class="edit" data-form="editItem" aria-labelledby="fridge-edit-name">
  <b id="fridge-edit-name" tabindex="-1">${esc(S.sel)}</b><input class="in1" id="amt" type="number" step="any" min="0" required value="${itemOf(S.sel).amount}" aria-label="수량">${unitSel(itemOf(S.sel).unit)}
  ${fridgeFields(itemOf(S.sel))}
  <div class="rowb"><button class="btn pri sm2" type="submit">저장</button><button class="btn sm2" type="button" data-act="removeItem">빼기</button><button class="btn sm2" type="button" data-act="unsel">취소</button></div>
</form>` : `<div class="bar"><button class="btn" data-act="customize">냉장고 꾸미기</button><button class="btn pri" data-go="B3">+ 재료 추가</button></div>`}`;
};
F.B3 = () => `${hd('재료 추가', 'B2')}
<div class="cat-strip">
  <button class="cat-arrow" data-act="scrollCats" data-dir="-1" aria-controls="ingredient-categories" aria-label="이전 카테고리 보기" disabled>${svg(P.chev, 18)}</button>
  <div class="cats" id="ingredient-categories" role="group" aria-label="재료 카테고리">${Object.keys(CATS).map(c => `<button class="pill ${c === S.cat ? 'on' : ''}" data-act="cat" data-c="${c}" aria-pressed="${c === S.cat}">${c}</button>`).join('')}</div>
  <button class="cat-arrow" data-act="scrollCats" data-dir="1" aria-controls="ingredient-categories" aria-label="다음 카테고리 보기">${svg(P.chev, 18)}</button>
</div>
<div class="sc" data-sc><div class="fg">${CATS[S.cat].map(n => { const have = !!itemOf(n); return `<div class="fc ${have ? 'have' : ''}"><span class="e">${icoFor(n)}</span><b>${esc(n)}</b><button data-act="addPick" data-n="${esc(n)}" aria-label="${esc(n)} ${have ? '수량 바꾸기' : '추가'}">${svg(have ? P.check : P.plus, 16)}</button></div>`; }).join('')}</div>
<div style="padding:0 16px 16px"><button class="btn soft" style="width:100%" data-act="addPick" data-n="">찾는 재료가 없나요? 직접 입력하기</button></div></div>`;
F.B4 = () => `${hd('새 재료 추가', 'B3')}
<form class="sc" style="padding:8px 20px 0" data-form="addItem"><label class="lbl2" for="ing4">재료 이름</label><input class="in1" id="ing4" type="text" maxlength="100" required autocomplete="off" placeholder="예: 무화과" value="${esc(I18N.t(S.add))}">
<div class="sug" id="sug"></div>
<div class="amtrow"><div><label class="lbl2" for="amt">수량</label><input class="in1" id="amt" type="number" step="any" min="0" required placeholder="예: 300"></div><div><label class="lbl2" for="unit">단위</label>${unitSel(/계란|양파|오이|당근|사과|배$/.test(S.add) ? '개' : 'g')}</div></div>
<div class="amtrow stock-fields">${fridgeFields()}</div>
<div style="margin-top:18px"><button class="btn pri" style="width:100%" type="submit">재료 추가</button></div></form>`;

const personalKey = name => `mateat.${name}.${S.user?.username || 'guest'}`;
function personalRows(name) {
  try { const rows = JSON.parse(localStorage.getItem(personalKey(name)) || '[]'); return Array.isArray(rows) ? rows : []; }
  catch { return []; }
}
function storePersonalRows(name, rows) {
  try { localStorage.setItem(personalKey(name), JSON.stringify(rows)); return true; }
  catch { toast('이 브라우저에 저장할 공간이 부족해요.'); return false; }
}
const MEAL_SLOTS = {breakfast:'아침', lunch:'점심', dinner:'저녁', snack:'간식'};
const mealOptions = () => Object.entries(MEAL_SLOTS).map(([key, label]) => `<option value="${key}" ${key==='dinner'?'selected':''}>${I18N.t(label)}</option>`).join('');
async function saveMeal() {
  const cook = S.cook, owner = personalKey('meals');
  if (!cook?.end || cook.mealSaved || cook.mealSaving) return;
  const date = $('#meal-date').value, slot = $('#meal-slot').value, file = $('#meal-photo').files[0];
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Object.hasOwn(MEAL_SLOTS, slot)) return;
  cook.mealSaving = true;
  try {
    let photo = '';
    if (file) {
      if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size > 10 * 1024 * 1024) {
        return toast('10MB 이하 JPG·PNG·WebP 사진을 선택해 주세요.');
      }
      const url = URL.createObjectURL(file);
      try {
        const image = new Image(); image.src = url; await image.decode();
        const scale = Math.min(1, 384 / Math.max(image.naturalWidth, image.naturalHeight));
        const canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        photo = canvas.toDataURL('image/jpeg', .72);
      } finally { URL.revokeObjectURL(url); }
    }
    if (S.cook !== cook || personalKey('meals') !== owner) return;
    if (storePersonalRows('meals', [{date, slot, name: cook.r.recipe_name, photo}, ...personalRows('meals')])) {
      cook.mealSaved = true;
      S.mealMonth = date.slice(0, 7);
      if (S.cur === 'A8') render(true);
    }
  } catch { toast('사진을 읽지 못했어요. 다른 사진을 선택해 주세요.'); }
  finally { cook.mealSaving = false; }
}
function renderMeals() {
  const month = S.mealMonth || calendarDay().slice(0, 7);
  const [year, countMonth] = month.split('-').map(Number);
  const firstDay = new Date(year, countMonth - 1, 1);
  const monthLabel = new Intl.DateTimeFormat(I18N.lang, {year:'numeric', month:'long'}).format(firstDay);
  const dateCounts = new Map();
  const rows = personalRows('meals');
  for (const row of rows) {
    if (row.date.startsWith(month + '-')) dateCounts.set(row.date, (dateCounts.get(row.date) || 0) + 1);
  }
  const selected = S.mealDay;
  const blanks = '<span></span>'.repeat(firstDay.getDay());
  const dates = Array.from({length: new Date(year, countMonth, 0).getDate()}, (_, index) => {
    const day = index + 1, date = `${month}-${String(day).padStart(2, '0')}`, count = dateCounts.get(date) || 0;
    const active = selected === date;
    const countLabel = I18N.lang === 'en' ? `${count} ${count === 1 ? 'meal' : 'meals'}` : `식단 ${count}건`;
    return `<button class="btn sm2" data-act="mealDay" data-date="${date}" aria-pressed="${active}" data-meal-level="${Math.min(count, 3)}" aria-label="${date} · ${countLabel}">${day}</button>`;
  });
  const list = rows.filter(row => row.date === selected);
  const details = selected ? `<section class="meal-day-details" aria-label="${esc(selected)}" aria-live="polite">
    <h5>${esc(selected)}</h5>
    ${list.length ? `<ul role="list">${list.map(row => `<li><div><b>${esc(row.name)}</b><small>${I18N.t(MEAL_SLOTS[row.slot])}</small></div>
      ${/^data:image\/jpeg;base64,[a-z0-9+/=]+$/i.test(row.photo || '') ? `<img class="meal-photo" src="${esc(row.photo)}" alt="완성 사진">` : ''}</li>`).join('')}</ul>` : '<p>이날 식단 기록이 없어요.</p>'}
    <h5>끼니별 통계</h5>
    <dl class="meal-day-stats">${Object.entries(MEAL_SLOTS).map(([key,label]) =>
      `<div><dt>${I18N.t(label)}</dt><dd>${list.filter(row => row.slot === key).length}</dd></div>`).join('')}</dl>
  </section>` : '<p class="hint">날짜를 선택하면 식단 기록을 볼 수 있어요.</p>';
  return `${hd('식단 기록', S.mealFrom || 'C3')}<div class="sc" data-sc><div class="recipe-prep">
    <div class="meal-month">
      <h5 aria-live="polite" translate="no">${esc(monthLabel)}</h5>
      <div class="meal-month-controls">
        <button class="ib" data-act="mealMonth" data-d="1" aria-label="${I18N.t('다음 달')}">${svg(P.down,18)}</button>
        <button class="ib" data-act="mealMonth" data-d="-1" aria-label="${I18N.t('이전 달')}">${svg(P.down,18)}</button>
      </div>
    </div>
    <div class="meal-calendar">${blanks}${dates.join('')}</div>
    <p class="meal-calendar-key"><span aria-hidden="true"><i data-meal-level="1"></i><i data-meal-level="2"></i><i data-meal-level="3"></i></span>기록이 많은 날일수록 진하게 표시돼요.</p>
    ${details}
  </div></div>`;
}
F.C5 = renderMeals;
const cartOptions = name => [...new Set(name.split(/\s+또는\s+|\s+or\s+/i).map(option => option.trim()).filter(Boolean))];
const cartProduct = name => S.shoppingProducts?.find(item => norm(item.ingredient) === norm(name));
const cartPurchaseUrl = name => cartProduct(name)?.url || 'https://search.shopping.naver.com/search/all?query=' + encodeURIComponent(name);
F.B8 = () => {
  const rows = personalRows('shopping');
  const allSelected = rows.length > 0 && rows.every((_, index) => S.cartSelected.has(index));
  const disabled = rows.some((_, index) => S.cartSelected.has(index)) ? '' : 'disabled';
  return `${hd('장바구니', S.shoppingFrom || 'B2')}<div class="sc" data-sc><div class="recipe-prep">
    ${rows.length ? `<header><label class="cart-select"><input id="cart-select-all" type="checkbox" ${allSelected ? 'checked' : ''}>전체 선택</label></header>
      <ul role="list">${rows.map((row, i) => {
      const options = cartOptions(row.name);
      const product = options.length === 1 ? cartProduct(options[0]) : null;
      return `<li><label class="cart-select"><input type="checkbox" data-cart-index="${i}" aria-label="${esc(row.name)}" ${S.cartSelected.has(i) ? 'checked' : ''}></label>
        <div class="cart-item"><b>${esc(row.name)}</b>
        <small>${row.amount === null ? '필요량 확인' : esc(row.amount + row.unit)}</small>
        ${product ? `<div class="cart-product"><img src="${esc(product.image)}" alt="" loading="lazy">
          <small>${esc(product.name)} · ${esc(product.capacity)} · ${esc(product.price)}</small></div>` : ''}</div>
        <div class="cart-actions">${options.length > 1 ? `<button class="btn sm2 pri" data-act="cartBuy" data-index="${i}">구매</button>`
          : `<a class="btn sm2 pri" href="${esc(cartPurchaseUrl(options[0] || row.name))}" target="_blank" rel="noopener noreferrer">구매</a>`}
          <button class="btn sm2" data-act="shopRemove" data-index="${i}">삭제</button>
          <button class="btn sm2 cart-complete" data-act="cartComplete" data-index="${i}">구매 완료</button></div></li>`;
    }).join('')}</ul>` : emp('장바구니가 비어 있어요.', '')}
  </div></div>
  <div class="bar cart-bulk-actions">
    <button class="btn sm2" data-act="cartBuy" ${disabled}>일괄 구매</button>
    <button class="btn sm2" data-act="shopRemove" ${disabled}>삭제</button>
    <button class="btn sm2 pri" data-act="cartComplete" ${disabled}>완료</button>
  </div>`;
};
F.B9 = () => {
  const rows = personalRows('shopping').map((row, index) => ({row, index})).filter(({index}) => S.cartPurchase.includes(index));
  return `${hd('구매할 재료', 'B8')}<div class="sc" data-sc><div class="recipe-prep">
    ${rows.length ? `<p>구매할 재료의 상품이나 검색 결과를 열어 쇼핑몰에서 주문하세요.</p>
    <ul role="list">${rows.map(({row, index}) => `<li class="cart-purchase-row"><b>${esc(row.name)}</b><div class="cart-purchase-options">
      ${cartOptions(row.name).map(option => `<a class="btn sm2" href="${esc(cartPurchaseUrl(option))}" target="_blank" rel="noopener noreferrer">${esc(option)}</a>`).join('')}
      <button class="btn sm2" data-act="cartComplete" data-index="${index}">구매 완료</button>
    </div></li>`).join('')}</ul>` : emp('구매할 재료가 없어요.', '')}
  </div></div>`;
};
function cartReceiptMarkup() {
  const purchase = S.cartReceipt, options = cartOptions(purchase.row.name);
  const {name, amount, unit} = purchase.data || purchase;
  return `<div class="time-dialog-heading"><h3 id="cart-receipt-title">구매 완료</h3>
    <button class="ib" type="button" data-act="closeCartReceipt" aria-label="${esc(I18N.t('구매 완료 창 닫기'))}" ${S.busy ? 'disabled' : ''}>${svg(P.x,18)}</button></div>
  <form data-form="cartReceipt">
    <p>실제로 구매한 재료와 수량을 확인해 주세요.</p>
    <fieldset class="cart-receipt" ${purchase.data || S.busy ? 'disabled' : ''}>
      <label class="stock-field">구매한 재료<select class="in1" name="ingredient" required>
        ${options.length > 1 ? '<option value="">재료 선택</option>' : ''}
        ${options.map(option => `<option ${option === name ? 'selected' : ''}>${esc(option)}</option>`).join('')}
      </select></label>
      <label class="stock-field">구매 수량<input class="in1" name="amount" type="number" inputmode="decimal" min="0.000001" step="any" value="${esc(amount ?? '')}" required></label>
      <label class="stock-field">단위<select class="in1" name="unit" required><option value="">단위 선택</option>
        ${UNITS.map(option => `<option ${option === unit ? 'selected' : ''}>${option}</option>`).join('')}</select></label>
    </fieldset>
    ${purchase.error ? `<p class="errp" role="alert">${esc(purchase.error)}</p>` : ''}
    <button class="btn pri" type="submit" ${S.busy || purchase.conflict ? 'disabled' : ''}>${S.busy ? '저장 중…' : '냉장고에 추가'}</button>
  </form>`;
}
function updateCartReceiptSheet() {
  const dialog = $('#cart-receipt-sheet', app);
  if (dialog) dialog.innerHTML = cartReceiptMarkup();
}
function openCartReceiptSheet(trigger) {
  const dialog = document.createElement('dialog');
  dialog.id = 'cart-receipt-sheet';
  dialog.className = 'cart-receipt-sheet';
  dialog.setAttribute('aria-labelledby', 'cart-receipt-title');
  dialog.addEventListener('cancel', event => { if (S.busy) event.preventDefault(); });
  dialog.addEventListener('close', () => {
    const active = $('#cart-receipt-sheet', app) === dialog;
    const refresh = active && S.cartReceipt?.refreshOnClose;
    if (active) S.cartReceipt = null;
    dialog.remove();
    if (refresh) render(true);
    const target = trigger?.isConnected ? trigger : $('.cart-bulk-actions [data-act="cartComplete"]:not([disabled])', app);
    target?.focus({preventScroll:true});
  }, {once:true});
  app.append(dialog);
  updateCartReceiptSheet();
  dialog.showModal();
}
function renderSug() { const box = $('#sug'), q = norm($('#ing4').value);
  const all = [...new Set(Object.values(CATS).flat())];
  const list = q ? all.filter(n => (norm(n).includes(q) || norm(I18N.t(n)).includes(q)) && norm(n) !== q && norm(I18N.t(n)) !== q).slice(0, 6) : [];
  box.innerHTML = list.length ? `<span>추천</span>${list.map(n => `<button type="button" class="pill" data-act="pickSug" data-n="${esc(n)}">${esc(n)}</button>`).join('')}` : ''; }
F.B6 = () => { const D = S.draftDesign, t = D[S.target], ex = S.target === 'ext';
  return `${hd('냉장고 꾸미기', 'B2')}
<div class="segm"><button class="${ex ? 'on' : ''}" data-act="target" data-t="ext">겉면</button><button class="${ex ? '' : 'on'}" data-act="target" data-t="int">안쪽</button></div>
<div class="sc" data-sc><div class="cust">
<div class="prev"><div class="pv ${ex ? 'on' : ''}" data-act="target" data-t="ext" role="button" tabindex="0"><div style="width:132px;height:214px;display:grid;place-items:center"><div class="ext mini">${extFridge(D)}</div></div><b>겉면</b></div>
<div class="pv ${ex ? '' : 'on'}" data-act="target" data-t="int" role="button" tabindex="0"><div class="minin">${fridgeShelves().map(([, names]) => `<div>${names.slice(0, 3).map(icoFor).join('')}</div>`).join('')}</div><b>안쪽</b></div></div>
${ex ? `<p class="h6">로고</p><div class="logorow"><img src="/logo.png" alt="MATEat 로고 스티커" class="${D.logo ? '' : 'off'}"><button class="btn sm2 ${D.logo ? '' : 'pri'}" data-act="logo">${D.logo ? '로고 떼기' : '로고 붙이기'}</button></div>` : ''}
<p class="h6">색상 · ${ex ? '겉면' : '안쪽'}</p>
<div class="sw">${SWATCH.map((s, i) => `<button style="background:${s[1]}" class="${i === t.c ? 'on' : ''}" data-act="color" data-i="${i}" aria-label="${s[0]}" aria-pressed="${i === t.c}"></button>`).join('')}</div>
<p class="h6">무늬</p>
<div class="pats">${PATS.map(([k, l]) => `<button class="${t.p === k ? 'on' : ''}" data-act="pat" data-p="${k}" aria-pressed="${t.p === k}"><i style="background:${esc(patCss(SWATCH[t.c][1], SWATCH[t.c][2], k))}"></i>${l}</button>`).join('')}</div>
</div></div>
<div class="bar"><button class="btn pri" data-act="saveDesign">디자인 저장</button></div>`; };
function applyFridge(d = S.design) { for (const [k, v] of [['--ext', d.ext], ['--int', d.int]]) document.documentElement.style.setProperty(k, patCss(SWATCH[v.c][1], SWATCH[v.c][2], v.p)); }

/* B7 요리 노트 */
const stars = n => n ? `<div class="stars-s" aria-label="별점 ${n}점">${'★'.repeat(n)}${'☆'.repeat(5 - n)}</div>` : '';
F.B7 = () => { if (!S.user) return `<div class="sc" data-sc>${loginHint('로그인하면 레시피를 저장하고 찜한 요리를 모을 수 있어요.')}</div>${nav('B7')}`;
  const fav = S.bookTab === 'favorite', all = S.book || [], list = all.filter(r => fav ? r.favorite : r.saved_at);
  return `<div class="cover"><span class="av">${avatarMarkup()}</span><div><h3>나의 요리 노트</h3><p>${esc(myName())}의 부엌 · 저장 ${all.filter(r => r.saved_at).length} · 찜한 요리 ${all.filter(r => r.favorite).length}</p></div></div>
<div class="segf hseg" role="tablist"><button class="${fav ? '' : 'on'}" role="tab" aria-selected="${!fav}" data-act="bookTab" data-t="saved">만든 요리</button><button class="${fav ? 'on' : ''}" role="tab" aria-selected="${fav}" data-act="bookTab" data-t="favorite">찜한 요리</button></div>
<div class="sc blog" data-sc>${!S.book ? emp('불러오는 중', '요리 노트을 가져오고 있어요.') : list.length ? `<div class="browse-grid recipe-book-grid">${list.map(r => recipeListCard(r,'B7')).join('')}</div>`
    : emp(fav ? '아직 찜한 요리가 없어요' : '아직 만든 요리가 없어요', fav ? '레시피 카드의 별을 누르면 여기에 모여요.' : '요리를 마치고 저장하면 여기에 모여요.', '<br><br><button class="btn sm2" data-go="A2">추천 레시피 보기</button>')}</div>
${nav('B7')}`; };

/* C 프로필 */
const pills = a => a.length ? a.map(x => `<span class="pill">${esc(x)}</span>`).join('') : '<span class="nonev">없음</span>';
const LOGO = '/logo.png';
const signupStatus = () => '<div class="sb" aria-hidden="true"><b>9:41</b><span class="sbi"><i></i><i></i><i></i><i></i><u></u></span></div>';
const byLanguage = (ko, en) => I18N.lang === 'ko' ? ko : en;
function rememberAccount(user) {
  const account = {username: user.username, name: user.onboarding?.draft?.name || user.profile.name || user.username};
  const index = S.recentAccounts.findIndex(item => item.username === account.username);
  if (index >= 0) S.recentAccounts[index] = account;
  else S.recentAccounts = [...S.recentAccounts, account].slice(-2);
  try { sessionStorage.setItem(RECENT_ACCOUNT_KEY, JSON.stringify(S.recentAccounts)); } catch { /* account cards remain available in this page */ }
}
function accountForm(mode) {
  const text = byLanguage;
  const signup = mode === 'signup';
  const useForm = mode !== 'select';
  const action = signup ? text('회원가입', 'Sign up') : text('로그인', 'Log in');
  const accounts = useForm ? '' : `<div class="auth-accounts" role="group" aria-label="${text('로그인할 계정','Account to log in with')}">
    <button type="button" class="auth-card" data-act="pick-demo" aria-pressed="${S.authChoice === 'demo'}"><b>${text('MATEAT 체험 계정','MATEAT Demo Account')}</b><span>demo@example.com</span></button>
    ${S.recentAccounts.map(account => `<div class="auth-saved-account"><button type="button" class="auth-card" data-act="pick-account" data-user="${esc(account.username)}"><b>${esc(account.name)}</b><span>${esc(account.username)}</span></button><button type="button" class="ib auth-account-remove" data-act="forget-account" data-user="${esc(account.username)}" aria-label="${esc(account.username)} ${text('로그인 목록에서 삭제','remove from login list')}">${svg(P.x,16)}</button></div>`).join('')}
    <button type="button" class="text-btn auth-other-account" data-act="pick-account">${text('다른 계정으로 로그인','Log in with another account')}</button></div>`;
  const heading = useForm ? `<div class="hd auth-heading"><button class="ib" data-go="C1" aria-label="${text('계정 선택으로 돌아가기','Back to account selection')}">${svg(P.back)}</button><h4>${action}</h4>${languageButton()}</div>` : `<div class="setup-pause-language">${languageButton()}</div>`;
  return `${signupStatus()}${heading}<div class="sc" data-sc><div class="onbody auth">
    <img class="auth-logo" src="${LOGO}" alt="MATEAT">
    <h2>${signup ? text('새 계정을 만들어요.', 'Create your account.') : text('다시 오셨네요.', 'Welcome back.')}</h2>
    <p class="lead">${signup ? text('가입 후 요리 프로필을 설정할 수 있어요.', 'After you sign up, set up your cooking profile.') : useForm ? text('아이디와 비밀번호를 입력하세요.', 'Enter your username and password.') : text('로그인할 계정을 선택하세요.', 'Choose an account to log in.')}</p>
    ${accounts}${useForm ? `<form id="account-form" data-form="${signup ? 'signup' : 'login'}">
      <section class="fs"><label class="field-label" for="lu">${text('아이디','Username')}</label><input class="inp" id="lu" required minlength="3" maxlength="20" pattern="[A-Za-z0-9_]{3,20}" autocomplete="username" autocapitalize="none" placeholder="${text('영문·숫자·_ 3~20자','3–20 letters, numbers, or underscores')}" value="${esc(S.authName)}"></section>
      <section class="fs"><label class="field-label" for="lp">${text('비밀번호','Password')}</label><input class="inp" id="lp" type="password" required minlength="8" maxlength="72" autocomplete="${signup ? 'new-password' : 'current-password'}" placeholder="${text('8자 이상','At least 8 characters')}"></section>
      ${S.authErr ? `<p class="errp" role="alert">${esc(I18N.t(S.authErr))}</p>` : ''}
    </form>` : ''}</div></div>
    <div class="dock">${signup ? '' : `<button class="btn" data-go="L2">${text('회원가입','Sign up')}</button>`}
    ${useForm ? `<button class="btn pri" type="submit" form="account-form" ${S.authBusy ? 'disabled' : ''}>${action}</button>` : `<button class="btn pri" data-act="${S.authChoice === 'demo' ? 'start-demo' : 'pick-account'}" ${S.authBusy ? 'disabled' : ''}>${action}</button>`}
    ${signup ? `<button class="text-btn" data-go="C1">${text('로그인으로 돌아가기','Back to log in')}</button>` : ''}</div>`;
}
F.L2 = () => accountForm('signup');
F.L3 = () => accountForm('login');
F.C1 = () => { if (!S.user) return accountForm('select');
  const p = S.user.profile, score = Object.entries(S.user.cuisines).map(([k, v]) => `${k} ${v}점`), row = (k, v) => v ? `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>` : '';
  return `<div class="sc" data-sc>
${pageHeader('프로필')}
<div class="prof"><span class="av">${avatarMarkup()}</span><div><h3 translate="no">${esc(S.user.demo && !p.name ? (I18N.lang === 'en' ? 'Demo account' : '데모 계정') : myName())}</h3><p>${esc([`요리 ${p.exp}`, p.household && `${p.household} 가구`].filter(Boolean).join(' · '))}</p></div></div>

<dl class="info" style="margin-bottom:14px">
${row('아이디', S.user.username)}${row('이름', p.name)}${row('성별', p.gender)}${row('연령대', p.age)}${row('가구', p.household)}${row('요리 경험', p.exp)}
<div><dt>좋아하는 음식</dt><dd>${pills(S.user.preferred_foods)}</dd></div><div><dt>싫어하는 재료</dt><dd>${pills(S.user.disliked_ingredients)}</dd></div><div><dt>요리 유형 점수</dt><dd>${pills(score)}</dd></div>
<div><dt>식단</dt><dd>${pills([...p.diet, ...(p.custom_diet || [])])}</dd></div><div><dt>알레르기</dt><dd>${pills(p.allergy)}</dd></div>
<div><dt>조리 시간</dt><dd>${esc(p.time==='상관없음'?'상관 없음':p.time==='60분 이내'?'1시간 이내':p.time)}</dd></div>${row('기타', p.other)}</dl>
<button class="btn pri pe" data-go="C2">프로필 설정</button>
<div class="list"><button data-act="hopen"><span>나의 기록</span>${svg(P.chev,18)}</button><button data-act="openMeals" data-from="C1"><span>식단 기록</span>${svg(P.chev,18)}</button><button data-act="openShopping" data-from="C1"><span>장바구니</span>${svg(P.chev,18)}</button></div>
<button class="guide-replay" type="button" data-act="guideMenu" translate="no">${byLanguage('안내 다시 보기','Replay guide')}</button>
<button class="btn sm2 profile-logout" type="button" data-act="logout">로그아웃</button>
</div>
${nav('C1')}`; };
const SETUP_KO = {disliked:PRESET.disliked,pref:['한식','건강식','빠른 요리','가성비','매운 요리','한 팬 요리'],
  diet:PRESET.diet, allergy:PRESET.allergy, avail:['밥','계란','김치','두부','양파','스팸']};
const SETUP_PRESET={disliked:['Cucumber','Cilantro','Eggplant','Carrot','Mushroom'],pref:['Korean food','Healthy food','Quick meals','Budget-friendly','Spicy','One-pan'],diet:['Vegetarian','Vegan','Pescatarian','Low-carb'],allergy:['Nuts','Dairy','Eggs','Seafood','Gluten'],avail:['Rice','Egg','Kimchi','Tofu','Onion','Spam']};
const SETUP_EXP=['Beginner','Intermediate','Advanced'], SETUP_TIMES=['Any','15 min or less','30 min or less','60 min or less'];
const emptySetup = () => ({name:'', exp:'', pref:[], disliked:[], cuisines:{}, gender:'', age:'', household:'', diet:[], allergy:[], avail:[], time:'', time_options:[], avatar:null, other:'', none:{diet:false, allergy:false}});
const setupKo = {
  Back:'이전 단계', 'Save &amp; exit':'저장하고 나가기', 'Skip setup':'설정 건너뛰기', 'Skip this step':'이 단계만 건너뛰기',
  Continue:'계속', 'Complete setup':'설정 완료', 'Go to Chat':'Chat 시작하기', 'Profile setup complete':'프로필 설정 완료',
  Name:'이름', Required:'필수', Optional:'선택', 'Optional · Select all that apply':'선택 · 여러 개 선택 가능',
  'What should we call you?':'어떻게 불러 드릴까요?', 'Please enter your name to continue.':'계속하려면 이름을 입력해 주세요.',
  'Cooking experience':'요리 경험', 'I’m just getting started':'요리를 막 시작했어요',
  'I cook a few times a week':'일주일에 몇 번 요리해요', 'I feel at home in the kitchen':'요리에 익숙해요',
  'Disliked ingredients':'싫어하는 재료', 'Cuisine preferences':'요리 유형 점수', Gender:'성별', Age:'연령대', Household:'가구 규모',
  'Cooking preferences':'좋아하는 요리', 'Preferred cooking time':'선호 조리 시간', 'Any time':'상관 없음',
  'Dietary restrictions':'식단 제한', Allergies:'알레르기', 'No restrictions':'식단 제한 없음', 'No known allergies':'알려진 알레르기 없음',
  'Available ingredients':'보유 재료', 'Other preferences':'기타 선호', 'Anything else you’d like us to know?':'추가로 알려주고 싶은 사항이 있나요?',
  'Add your own…':'직접 입력…', Add:'추가', 'Already added':'이미 추가한 항목이에요.', 'You can add up to 20 items.':'항목은 20개까지 추가할 수 있어요.',
  'e.g. less salty, no deep-frying':'예: 덜 짜게, 튀김 요리 제외',
  'Welcome to MATEAT':'MATEAT에 오신 걸 환영해요', 'A little about you.<br>A better way to cook.':'나에게 맞는 요리,<br>지금 시작해 볼까요?',
  'Let’s set up your kitchen profile for recipes that feel like you.':'나에게 맞는 레시피를 찾을 수 있도록 프로필을 설정해요.',
  'Your cooking style':'나의 요리 취향', 'What sounds good<br>to you?':'어떤 요리를<br>좋아하세요?',
  'Tell us what you enjoy and how much time you have.':'좋아하는 요리와 선호하는 조리 시간을 알려 주세요.',
  'Choose the recipes you’d like to see more often.':'추천에서 자주 보고 싶은 요리를 골라 주세요.',
  'Your tastes help us find your next everyday favorite.':'취향에 맞는 일상 요리를 찾아드려요.',
  'Made for your needs':'나에게 맞는 레시피', 'What works<br>for your plate?':'피해야 할 음식이<br>있나요?',
  'Share any dietary restrictions and ingredients you need to avoid.':'식단 제한과 피해야 할 재료를 알려 주세요.',
  'Help us recommend recipes that fit your diet.':'내 식단에 맞는 레시피를 추천할 수 있어요.',
  'Tell us which ingredients to exclude.':'제외할 재료를 알려 주세요.',
  'We’ll use these choices to filter recommendations. Always check recipe ingredients yourself.':'입력한 정보는 추천에 반영돼요. 조리 전 재료는 직접 확인해 주세요.',
  'Your kitchen, your way':'나의 주방', 'Start with what<br>you already have.':'지금 있는 재료로<br>시작해 보세요.',
  'Add a few ingredients and any final preferences. You can fine-tune these later.':'가지고 있는 재료와 기타 선호를 알려 주세요. 나중에 바꿀 수 있어요.',
  'Selected ingredients go to My Fridge with a starting quantity and a date to check them.':'고른 재료는 기본 수량과 소비기한 확인 예정일을 넣어 내 냉장고에 추가해요.',
  'A little less food waste.<br>A little more possibility.':'재료를 남기지 않고<br>더 다양한 요리를 만들어 보세요.',
  'You’re all set':'설정 완료', 'Your profile is ready. Let’s make everyday cooking a little more you.':'프로필이 준비됐어요. 이제 나에게 맞는 요리를 찾아보세요.',
  'Your name':'이름', 'Your cooking journey starts here':'지금부터 요리를 시작해요', 'A profile that grows with you':'언제든 바꿀 수 있어요',
  'Your tastes, dietary needs and kitchen preferences are ready for your first visit.':'취향과 식단, 보유 재료는 프로필 설정에서 수정할 수 있어요.',
  'Welcome back.':'다시 오셨네요.', 'Your progress is saved.':'설정 진행 내용을 저장했어요.',
  'New member':'신규 회원', 'Log in &amp; resume setup':'로그인하고 설정 이어하기',
  'Profile Settings':'프로필 설정', 'Back to Chat':'Chat으로 돌아가기', 'Save changes':'변경 사항 저장', Cancel:'취소', 'More profile settings':'추가 프로필 설정',
  'What kinds of recipes do you enjoy?':'어떤 레시피를 좋아하세요?',
  'Recipes that do not fit are hidden from your recommendations.':'식단에 맞지 않는 레시피는 추천에서 제외돼요.',
  'Recipes containing these are removed from your recommendations.':'선택한 알레르기 재료가 든 레시피는 추천에서 제외돼요.',
  'Recipes that use what you have are ranked first.':'가지고 있는 재료를 쓰는 레시피를 먼저 보여드려요.',
};
const setupText = value => I18N.lang === 'ko' ? setupKo[value] || value : value;
const languageButton = () => `<button class="sp langb setup-language" data-act="lang" aria-label="한국어·영어 바꾸기" translate="no"><span class="ko">EN</span><span class="en">한</span></button>`;
function renderSetup(step, draft, error) {
  const t = setupText;
  const svg=(path,size=20)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
  const icons={check:'M5 12l4 4L19 6',back:'M14 6l-6 6 6 6',leaf:'M20 4C10 2 3 6 4 14c1 7 10 7 14 1 2-3 2-7 2-11ZM6 18L16 8',pan:'M4 10h12v4a6 6 0 0 1-12 0v-4ZM16 12h6M7 6V3M12 6V3',heart:'M20 5a5 5 0 0 0-8 1 5 5 0 0 0-8-1c-4 4 1 9 8 14 7-5 12-10 8-14Z',info:'M12 11v6M12 7h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z',shield:'M12 3l8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3ZM8 12l3 3 5-6'};
  function head(step,back){return `${signupStatus()}<div class="signup-head">${back?`<button class="ib" data-act="setup-back" aria-label="${t('Back')}">${svg(icons.back)}</button>`:`<img src="${LOGO}" alt="MATEAT">`}
    <div class="signup-head-actions">${step<5?`<button class="text-btn exit-setup" data-act="setup-pause">${t('Save &amp; exit')}</button>`:''}${languageButton()}</div></div>
    <div class="progress" aria-label="${I18N.lang === 'ko' ? '전체 5단계 중 ' + step + '단계' : 'Step ' + step + ' of 5'}">${[1,2,3,4,5].map(i=>`<span class="${i<=step?'done':''}"></span>`).join('')}</div>`}
  const title=(eyebrow,hint,lead)=>`<div class="signup-title-row"><p class="eyebrow">${t(eyebrow)}</p><span class="step-label">${I18N.lang === 'ko' ? '단계' : 'STEP'} ${step}/5</span></div><h2>${t(hint)}</h2><p class="lead">${t(lead)}</p>`;
  const dock=label=>`<div class="dock">
   <button class="btn pri" data-act="setup-next">${t(label)}</button>
   <button class="btn skip-setup" data-act="setup-skip">${t('Skip this step')}</button>
  </div>`;
  function experience(){if(step==='settings')return `<section class="fs"><h6>${t('Cooking experience')}</h6><div class="chs" role="group" aria-label="${t('Cooking experience')}">${SETUP_EXP.map((v,i)=>`<button class="ch ${draft.exp===v?'on':''}" data-act="setup-single" data-single="exp" data-value="${v}" aria-pressed="${draft.exp===v}">${I18N.lang==='ko'?SEG.exp[i]:v}</button>`).join('')}</div></section>`;return `<section class="fs"><h6>${t('Cooking experience')} <small>${t('Optional')}</small></h6><div class="exp-list" role="group" aria-label="${t('Cooking experience')}">${SETUP_EXP.map((v,i)=>`<button class="exp-card ${draft.exp===v?'on':''}" aria-pressed="${draft.exp===v}" data-act="setup-single" data-single="exp" data-value="${v}"><span class="level-icon">${svg(icons[['leaf','pan','heart'][i]])}</span><span><b>${I18N.lang === 'ko' ? SEG.exp[i] : v}</b><small>${t(['I’m just getting started','I cook a few times a week','I feel at home in the kitchen'][i])}</small></span><span class="radio-dot"></span></button>`).join('')}</div></section>`}
  function chips(key,label,hint){const d=draft,values=[...SETUP_PRESET[key].filter(v=>key!=='diet'||v!=='Vegan'||d[key].includes(v)),...d[key].filter(v=>!SETUP_PRESET[key].includes(v))];return `<section class="fs"><h6>${t(label)} ${step==='settings'?'':`<small>${t('Optional · Select all that apply')}</small>`}</h6>${step==='settings'?'':`<p class="hnt">${t(hint)}</p>`}<div class="chs" role="group" aria-label="${t(label)}">${['diet','allergy'].includes(key)?`<button class="ch nonechip ${d.none[key]?'on':''}" data-act="setup-none" data-none="${key}" aria-pressed="${d.none[key]}">${d.none[key]?svg(icons.check,14):''}${t(key==='diet'?'No restrictions':'No known allergies')}</button>`:''}${values.map(v=>`${SETUP_PRESET[key].includes(v)?'':'<span class="custom-choice">'}<button class="ch ${key==='allergy'?'warn':''} ${d[key].includes(v)?'on':''}" data-act="setup-toggle" data-toggle="${key}" data-value="${esc(v)}" aria-pressed="${d[key].includes(v)}">${d[key].includes(v)?svg(icons.check,14):''}${esc(I18N.lang === 'ko' ? SETUP_KO[key][SETUP_PRESET[key].indexOf(v)] ?? v : v)}</button>${SETUP_PRESET[key].includes(v)?'':`<button class="choice-delete" data-act="setup-remove" data-remove="${key}" data-value="${esc(v)}" aria-label="${esc(v)} ${I18N.lang==='ko'?'삭제':'remove'}">${svg('M6 6l12 12M18 6L6 18',16)}</button></span>`}`).join('')}</div><div class="addrow"><input class="inp" data-custom="${key}" maxlength="30" placeholder="${t('Add your own…')}" aria-label="${I18N.lang === 'ko' ? t(label) + ' 직접 추가' : 'Add custom ' + label}"><button class="btn sm2" data-act="setup-add" data-add="${key}">${t('Add')}</button></div></section>`}
  function time(){
    const own=[...new Set(draft.time_options||[])];
    if(draft.time&&!SETUP_TIMES.includes(draft.time)&&!own.includes(draft.time))own.push(draft.time);
    const values=[...SETUP_TIMES,...own.filter(v=>!SEG.time.includes(v))];
    return `<section class="fs"><h6>${t('Preferred cooking time')}</h6><div class="chs" id="setup-time-options" role="group" aria-label="${t('Preferred cooking time')}">${values.map((v,i)=>`${i<SETUP_TIMES.length?'':'<span class="custom-choice">'}<button class="ch ${i===0?'nonechip ':''}${draft.time===v?'on':''}" data-act="setup-single" data-single="time" data-value="${esc(v)}" aria-pressed="${draft.time===v}">${esc(i<SETUP_TIMES.length?(I18N.lang==='ko'?(i===0?'상관 없음':i===3?'1시간 이내':SEG.time[i]):v==='Any'?'Any time':v):I18N.lang==='ko'?v:v.replace('분 이내',' min or less'))}</button>${i<SETUP_TIMES.length?'':`<button class="choice-delete" data-act="setup-remove" data-remove="time" data-value="${esc(v)}" aria-label="${esc(v)} ${I18N.lang==='ko'?'삭제':'remove'}">${svg('M6 6l12 12M18 6L6 18',16)}</button></span>`}`).join('')}</div><div class="addrow" id="setup-time-editor"><label for="setup-custom-minutes" class="sr-only">${t('Preferred cooking time')}</label><input class="inp" id="setup-custom-minutes" type="number" min="1" max="1440" step="1" inputmode="numeric" placeholder="${I18N.lang==='ko'?'분 단위 입력':'Minutes'}"><span>${I18N.lang==='ko'?'분 이내':'min or less'}</span><button class="btn sm2" data-act="setup-time-add">${t('Add')}</button></div><p id="setup-time-error" class="errp" role="alert" hidden></p></section>`;
  }
  const namefield=()=>`<section class="fs"><label class="field-label" for="setup-name">${t('Name')} <small>${t('Required')}</small></label><input class="inp" id="setup-name" data-setup-field="name" value="${esc(draft.name)}" maxlength="24" placeholder="${t('What should we call you?')}" autocomplete="given-name" aria-required="true" ${error?'aria-invalid="true" aria-describedby="setup-name-error"':''}>${error?`<span class="error" id="setup-name-error" role="alert">${t('Please enter your name to continue.')}</span>`:''}</section>`;
  const otherfield=()=>`<section class="fs"><label class="field-label" for="setup-other">${t('Other preferences')} ${step==='settings'?'':`<small>${t('Optional')}</small>`}</label>${step==='settings'?'':`<p class="hnt">${t('Anything else you’d like us to know?')}</p>`}<textarea class="inp" id="setup-other" data-setup-field="other" maxlength="140" placeholder="${t('e.g. less salty, no deep-frying')}">${esc(draft.other)}</textarea></section>`;
  const demographic=(key,label)=>`<section class="fs"><h6>${t(label)}</h6><div class="chs" role="group" aria-label="${t(label)}">${SEG[key].map(value=>`<button class="ch ${draft[key]===value?'on':''}" data-act="setup-single" data-single="${key}" data-value="${esc(value)}" aria-pressed="${draft[key]===value}">${esc(I18N.t(value))}</button>`).join('')}</div></section>`;
  const demographics=()=>demographic('age','Age')+demographic('household','Household');
  const cuisineScores=()=>`<section class="fs"><h6>${t('Cuisine preferences')}</h6><div class="cuis profile-cuisine-grid">${S.cuisines.map(c=>`<label><span>${esc(I18N.t(c))}</span><input class="inp" type="number" min="0" max="5" step="1" inputmode="numeric" data-setup-cuisine="${esc(c)}" aria-label="${esc(I18N.t(c))} ${I18N.lang==='ko'?'점수':'score'}" value="${draft.cuisines[c]||0}"></label>`).join('')}</div></section>`;
  const F = {};
  F.O1=()=>`${head(1)}<div class="sc" data-sc><div class="onbody">${title('Welcome to MATEAT','A little about you.<br>A better way to cook.','Let’s set up your kitchen profile for recipes that feel like you.')}${namefield()}${experience()}</div></div>${dock('Continue')}`;
  F.O2=()=>`${head(2,'O1')}<div class="sc" data-sc><div class="onbody">${title('Your cooking style','What sounds good<br>to you?','Tell us what you enjoy and how much time you have.')}${chips('pref','Cooking preferences','Choose the recipes you’d like to see more often.')}${time()}<div class="notice">${svg(icons.heart)}<span>${t('Your tastes help us find your next everyday favorite.')}</span></div></div></div>${dock('Continue')}`;
  F.O3=()=>`${head(3,'O2')}<div class="sc" data-sc><div class="onbody">${title('Made for your needs','What works<br>for your plate?','Share any dietary restrictions and ingredients you need to avoid.')}${chips('diet','Dietary restrictions','Help us recommend recipes that fit your diet.')}${chips('allergy','Allergies','Tell us which ingredients to exclude.')}<div class="notice allergy">${svg(icons.shield)}<span>${t('We’ll use these choices to filter recommendations. Always check recipe ingredients yourself.')}</span></div></div></div>${dock('Continue')}`;
  F.O4=()=>`${head(4,'O3')}<div class="sc" data-sc><div class="onbody">${title('Your kitchen, your way','Start with what<br>you already have.','Add a few ingredients and any final preferences. You can fine-tune these later.')}${chips('avail','Available ingredients','Selected ingredients go to My Fridge with a starting quantity and a date to check them.')}${otherfield()}<div class="notice">${svg(icons.leaf)}<span>${t('A little less food waste.<br>A little more possibility.')}</span></div></div></div>${dock('Complete setup')}`;
  F.O6=()=>{const d=draft;return `${head(5)}<div class="sc" data-sc><div class="onbody success"><div class="success-icon">${svg(icons.check,36)}</div>${title('You’re all set',I18N.lang === 'ko' ? `${esc(d.name)}님,<br>환영해요!` : `Welcome to your<br>kitchen${d.name?', '+esc(d.name):''}.`,'Your profile is ready. Let’s make everyday cooking a little more you.')}<span class="saved-badge">${svg(icons.check,15)}${t('Profile setup complete')}</span><div class="profile-tile"><span class="avatar">${esc((d.name.trim()[0]||'M').toUpperCase())}</span><div><b translate="no">${esc(d.name || t('Your name'))}</b><p>${esc(d.exp ? (I18N.lang === 'ko' ? '요리 경험 · ' + SEG.exp[SETUP_EXP.indexOf(d.exp)] : d.exp + ' cook') : t('Your cooking journey starts here'))}</p></div></div><div class="mini-overview"><h3>${t('A profile that grows with you')}</h3><p>${t('Your tastes, dietary needs and kitchen preferences are ready for your first visit.')}</p></div></div></div><div class="dock"><button class="btn pri" data-act="setup-home">${t('Go to Chat')}</button></div>`};
  if (step === 'settings') return `<header class="topbar"><button class="ib sp" data-go="C1" aria-label="${t('Back')}">${svg(icons.back)}</button><h4 class="page-header-title">${t('Profile Settings')}</h4>${languageButton()}</header>
    <div class="sc" data-sc><div class="pform"><section class="fs profile-photo-editor"><span class="av" id="setup-avatar-preview">${avatarMarkup(draft.avatar)}</span><div><button class="btn sm2" data-act="setup-photo-pick">${I18N.lang==='ko'?'사진 변경':'Change photo'}</button><button class="text-btn" data-act="setup-photo-remove">${I18N.lang==='ko'?'사진 삭제':'Remove photo'}</button><input id="setup-photo-file" type="file" accept="image/jpeg,image/png,image/webp" hidden></div></section>${namefield()}${demographic('gender','Gender')}${experience()}
    ${chips('pref','Cooking preferences','What kinds of recipes do you enjoy?')}
    ${chips('disliked','Disliked ingredients','')}${cuisineScores()}
    ${chips('diet','Dietary restrictions','Recipes that do not fit are hidden from your recommendations.')}
    ${chips('allergy','Allergies','Recipes containing these are removed from your recommendations.')}
    ${time()}${demographics()}${otherfield()}</div></div>
    <div class="dock"><button class="btn pri" data-act="settings-save">${t('Save changes')}</button><button class="btn" data-go="A1">${t('Cancel')}</button></div>`;
  return F[step === 5 ? 'O6' : 'O' + step]();
}
F.O1 = () => renderSetup(S.user.onboarding.step, S.setupDraft, S.setupError);
F.O5 = () => renderSetup(5, S.setupDraft, false);
F.C2 = () => renderSetup('settings', S.setupDraft, S.setupError);
F.C4 = F.C2;
F.C3 = () => {
  const list=searches(),cooked=S.history;
  const records=[...list.map((r,i)=>({kind:'search',at:r.t,row:r,index:i})),...(cooked||[]).map(r=>({kind:'cooked',at:r.last_cooked_at,row:r}))].sort((a,b)=>(new Date(b.at).getTime()||0)-(new Date(a.at).getTime()||0));
  const body=records.map(item=>{const r=item.row;
    return item.kind==='search'?`<div class="hi"><button class="hgo" data-act="hsearch" data-i="${item.index}"><span class="htile q">${svg(P.search,22)}</span><span style="min-width:0"><b>${esc(r.q)}</b><small>검색 · ${day(r.t)}</small></span></button><button class="hx" data-act="hdel" data-i="${item.index}" aria-label="검색 기록 지우기">${svg(P.x,12)}</button></div>`:`<div class="hi"><button class="hgo" data-act="selectId" data-r="${esc(r.recipe_id)}" data-from="C3"><span class="htile" style="background:${tone(r)}">${mainEmoji(r)}</span><span style="min-width:0"><b>${esc(r.recipe_name)}</b><small>요리 · ${day(r.last_cooked_at)} · ${r.cook_count}번 요리</small>${r.note?`<div class="hn" translate="no">“${esc(r.note)}”</div>`:''}</span></button>${svg(P.chev,18)}</div>`;
  }).join('');
  return `${hd('나의 기록','C1','<button class="btn sm2" data-act="openMeals" data-from="C3">식단 기록</button>')}<div class="sc" data-sc><div class="hmeta"><span>검색 ${list.length}개 · 요리 ${cooked?cooked.length:0}개</span>${list.length?'<button data-act="hclear">검색 기록 지우기</button>':''}</div>${S.historyErr?`<p class="errp" role="alert">${esc(S.historyErr)}</p><button class="btn sm2" data-act="hopen">다시 불러오기</button>`:!cooked?'<p class="hint" role="status">요리 기록을 가져오고 있어요.</p>':''}<div class="hl">${body||((cooked&&!S.historyErr)?emp('아직 기록이 없어요','검색하거나 요리를 완료하면 여기에 모여요.'):'')}</div></div>${nav('C1')}`;
};

/* ---------- 그리기와 이동 ---------- */
const app = $('#app');
function syncCategoryArrows(row) {
  row.previousElementSibling.disabled = row.scrollLeft <= 1;
  row.nextElementSibling.disabled = row.scrollLeft + row.clientWidth >= row.scrollWidth - 1;
}
function render(keep) {
  if (S.cartReceipt && $('#cart-receipt-sheet', app)?.open) {
    if (['B8', 'B9'].includes(S.cur) && S.cartReceipt.owner === personalKey('shopping')) return;
    S.cartReceipt = null;
  }
  const sc = $('[data-sc]', app), y = keep && sc ? sc.scrollTop : 0;
  const question = keep && sc?.id === 'chatsc' ? $('.chat-turn:last-child .u', sc) : null;
  const questionTop = question ? question.getBoundingClientRect().top - sc.getBoundingClientRect().top : null;
  const browseFocus = S.cur==='A2'&&document.activeElement?.id==='browse-query'?document.activeElement.selectionStart:null;
  const browseLeft=$('.browse-categories',app)?.scrollLeft;
  const categoryLeft = $('#ingredient-categories', app)?.scrollLeft;
  const setupScreen = ['O1', 'O5', 'C2'].includes(S.cur);
  const accountScreen = !S.user && ['C1', 'L2', 'L3'].includes(S.cur);
  app.classList.toggle('signup-screen', ['O1','O5'].includes(S.cur) || accountScreen);
  app.setAttribute('translate', setupScreen || accountScreen ? 'no' : 'yes');
  app.innerHTML = F[S.cur](); app.dataset.screen = S.cur;
  if(browseFocus!==null){const input=$('#browse-query',app);input?.focus({preventScroll:true});input?.setSelectionRange(browseFocus,browseFocus);}
  const browseRow=$('.browse-categories',app);if(browseRow){browseRow.scrollLeft=browseLeft??Math.max(0,($('.browse-category[aria-pressed=true]',browseRow)?.offsetLeft||0)-browseRow.offsetLeft-12);}
  const n = $('[data-sc]', app); if (n) n.scrollTop = y;
  if (S.cur === 'B3') {
    const row = $('#ingredient-categories', app);
    row.addEventListener('scroll', () => syncCategoryArrows(row), { passive: true });
    row.addEventListener('wheel', event => {
      if (event.ctrlKey || event.shiftKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return;
      const step = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? row.clientWidth : 1;
      const before = row.scrollLeft;
      row.scrollLeft += event.deltaY * step;
      if (row.scrollLeft !== before) event.preventDefault();
    }, { passive: false });
    requestAnimationFrame(() => {
      if (!row.isConnected) return;
      if (categoryLeft === undefined) $('.pill.on', row).scrollIntoView({ block: 'nearest', inline: 'nearest' });
      else row.scrollLeft = categoryLeft;
      syncCategoryArrows(row);
    });
  }
  if (S.cur === 'A3') {
    if (!keep) showLastQuestion(n);
    else if (questionTop !== null && questionTop <= 9) showLastQuestion(n, questionTop);
  }
  if (S.cur === 'B4') renderSug();
  renderUsageGuide();
}
const USAGE_GUIDES = {
  A1: [
    ["[data-form=\"home\"]", {"ko": "검색", "en": "Search"}, {"ko": "먹고 싶은 메뉴를 적고 돋보기를 눌러 보세요. ‘계란 요리 추천해 줘’처럼 물어봐도 좋아요.", "en": "Enter the dish you feel like eating and tap Search. You can also ask, “Suggest an egg dish.”"}],
    [".tgrow", {"ko": "내 냉장고 사용", "en": "Use My Fridge"}, {"ko": "스위치를 켜면 냉장고에 등록한 재료를 추천에 반영해요.", "en": "Turn on the switch to use your fridge ingredients in recommendations."}],
    [".more", {"ko": "추천 레시피", "en": "Recommended recipes"}, {"ko": "추천 레시피를 누르면 레시피 탐색 화면이 열려요.", "en": "Tap Recommended Recipes to open recipe browsing."}],
  ],
  A2: [
    [".browse-search", {"ko": "레시피 이름 검색", "en": "Search by name"}, {"ko": "찾는 요리 이름을 입력하고 돋보기를 누르세요.", "en": "Enter a recipe name and tap Search."}],
    [".browse-filters", {"ko": "탐색 필터", "en": "Filters"}, {"ko": "음식 문화·조리시간·난이도로 좁히고, 냉장고 ON/OFF를 바꿀 수 있어요.", "en": "Filter by cuisine, cooking time, or difficulty, or turn on fridge-based recommendations."}],
    [".browse-grid", {"ko": "레시피 카드", "en": "Recipe card"}, {"ko": "카드를 누르면 상세 화면으로 가요. 별을 누른 요리는 요리 노트의 ‘찜한 요리’에서 볼 수 있어요.", "en": "Tap a card for details. Starred recipes appear under Favorites in Recipe Book."}],
  ],
  A3: [
    ["[data-act=\"openCard\"],[data-act=\"closeCard\"]", {"ko": "조리 카드 보기 · 접기", "en": "Expand or collapse"}, {"ko": "‘조리 카드 보기’를 누르면 도구, 재료, 조리 순서가 펼쳐져요. ‘조리카드 접기’를 누르면 다시 접혀요.", "en": "Open the card for tools, ingredients, and steps. Collapse it to return to the summary."}],
    ["[data-act=\"select\"]", {"ko": "이 레시피 선택", "en": "Choose this recipe"}, {"ko": "이 버튼을 누르면 해당 요리의 레시피 상세 화면이 열려요.", "en": "Tap to open the recipe detail page."}],
    ["[data-form=\"follow\"]", {"ko": "이어서 물어보세요", "en": "Ask a follow-up"}, {"ko": "아래 입력창에 질문을 적고 보내기 버튼을 누르세요.", "en": "Type a follow-up in the field below and tap Send."}],
  ],
  A5: [
    [".facts", {"ko": "시간 · 출처", "en": "Time and source"}, {"ko": "조리 시간을 보고, 출처 링크가 있으면 원문 레시피를 열어 보세요.", "en": "Check the time and open the original recipe when a source link is shown."}],
    [".recipe-prep", {"ko": "재료 준비 · 장바구니", "en": "Ingredients and shopping list"}, {"ko": "보유 여부와 부족량을 확인하세요. ‘+ 담기’로 필요한 재료를 장바구니에 담을 수 있어요.", "en": "Check what you have and what is missing. Tap Add to put missing items on the shopping list."}],
    [".showcta", {"ko": "요리 시작하기", "en": "Start cooking"}, {"ko": "‘요리 시작하기’를 누르면 첫 조리 단계로 이동해요.", "en": "Tap Start Cooking to open the first instruction."}],
  ],
  A6: [
    [".prep", {"ko": "재료 준비", "en": "Ingredient checklist"}, {"ko": "‘재료 준비’를 펼쳐 준비한 재료를 눌러서 체크해요.", "en": "Expand the checklist and tap each ingredient you have prepared."}],
    [".cook-controls .two", {"ko": "다음 단계 · 요리 완료", "en": "Next step or Finish Cooking"}, {"ko": "준비되면 ‘다음 단계’를 누르세요. 마지막에는 ‘요리 완료’로 바뀌어요.", "en": "Tap Next Step when ready. The last step shows Finish Cooking."}],
    [".cook-controls [data-go=\"A7\"]", {"ko": "보이스 메이트 켜기", "en": "Turn on Voice Mate"}, {"ko": "조리 중 음성 기능을 쓰려면 ‘보이스 메이트 켜기’를 눌러요. 마이크 권한 안내가 나올 수 있어요.", "en": "Tap Turn On Voice Mate to use voice features while cooking. A microphone permission prompt may appear."}],
    [".cook-dock [data-act=\"mic\"]", {"ko": "마이크로 조리 안내 받기", "en": "Get cooking guidance by microphone"}, {"ko": "입력창 옆 마이크를 누르고 ‘불은 어느 정도로 켜?’처럼 물어보면 조리 안내를 받을 수 있어요. 질문을 직접 적어도 돼요.", "en": "Tap the microphone next to the input and ask a question like “How high should the heat be?” to get cooking guidance. You can also type your question."}],
  ],
  A8: [
    ["#stars", {"ko": "별점과 메모", "en": "Rating and note"}, {"ko": "별점을 누르고, 다음에 참고할 내용을 메모에 적으세요.", "en": "Pick a rating and write anything you want to remember."}],
    ["[data-act=\"save\"]", {"ko": "레시피 저장", "en": "Save recipe"}, {"ko": "‘레시피 저장’을 선택하면 요리 노트의 ‘만든 요리’에서 볼 수 있어요.", "en": "Choose Save Recipe to keep it under Cooked in Recipe Book."}],
    ["#cons", {"ko": "냉장고 재료 업데이트", "en": "Update fridge ingredients"}, {"ko": "사용한 재료를 누르고 사용량을 입력하면 그만큼 냉장고에서 빠져요.", "en": "Select ingredients you used and enter the amounts to subtract."}],
    ["[data-act=\"complete\"]", {"ko": "완료", "en": "Done"}, {"ko": "선택한 내용을 확인하고 ‘완료’를 눌러 마무리하세요.", "en": "Review your selections and tap Done."}],
  ],
  B2: [
    ["#fridge-stock", {"ko": "재료 수량 바꾸기", "en": "Change quantity"}, {"ko": "종류별로 나뉜 재료에서 수량을 바꿀 재료를 누르세요.", "en": "Tap an ingredient in its category to edit the quantity."}],
    ["[data-go=\"B3\"]", {"ko": "+ 재료 추가", "en": "Add ingredients"}, {"ko": "‘+ 재료 추가’에서 종류를 골라요. 목록에 없으면 ‘찾는 재료가 없나요? 직접 입력하기’를 누르세요.", "en": "Choose a category under Add Ingredients, or use the manual entry option."}],
  ],
  B7: [
    [".hseg", {"ko": "만든 요리 · 찜한 요리", "en": "Cooked and Favorites"}, {"ko": "요리 완료 후 저장한 레시피는 ‘만든 요리’에, 별을 누른 레시피는 ‘찜한 요리’에 모여요.", "en": "Recipes saved after cooking appear in Cooked. Starred recipes appear in Favorites."}],
    [".recipe-book-grid", {"ko": "레시피 다시 열기", "en": "Reopen a recipe"}, {"ko": "저장한 요리 카드를 누르면 레시피를 다시 볼 수 있어요.", "en": "Tap a saved recipe card to reopen it."}],
  ],
  C1: [
    ["[data-go=\"C2\"]", {"ko": "프로필 설정", "en": "Profile settings"}, {"ko": "요리 경험, 좋아하는 요리, 식단 제한, 알레르기, 선호 조리 시간을 설정할 수 있어요.", "en": "Set cooking experience, food preferences, dietary restrictions, allergies, and preferred cooking time."}],
    ["[data-act=\"hopen\"]", {"ko": "나의 기록", "en": "My History"}, {"ko": "‘나의 기록’을 눌러 계정의 활동 기록을 확인하세요.", "en": "Open My History to review account activity."}],
    ["[data-act=\"openMeals\"]", {"ko": "식단 기록 · 장바구니", "en": "Food record and shopping list"}, {"ko": "프로필에서 식단 기록과 장바구니로 바로 갈 수 있어요.", "en": "Open food records and your shopping list directly from Profile."}],
  ],
  B1: [
    ["[data-go=\"B2\"]", {"ko": "냉장고 열기", "en": "Open fridge"}, {"ko": "냉장고 그림을 누르면 안에 있는 재료와 수량을 볼 수 있어요.", "en": "Tap the fridge to see your ingredients and their quantities."}],
    ["[data-act=\"openShopping\"]", {"ko": "장바구니", "en": "Shopping list"}, {"ko": "장바구니 아이콘을 누르면 담아 둔 재료를 확인할 수 있어요.", "en": "Tap the shopping list icon to see the ingredients you added."}],
  ],
};

const GUIDE_TABS = [
  ['A1', 'Chat', 'Chat', ['A1','A2','A3','A5','A6','A7','A8']],
  ['B1', '내 냉장고', 'My Fridge', ['B1','B2','B3','B4','B6']],
  ['B7', '요리 노트', 'Recipe Book', ['B7']],
  ['C1', '프로필', 'Profile', ['C1','C2','C3','C5']],
];
const usageGuide = {account:null, tab:null, open:false, screen:null, point:0, finished:new Set(), seen:new Set()};

function syncUsageGuide() {
  const account = S.user?.username ?? null;
  const tab = account && GUIDE_TABS.find((entry) => entry[3].includes(S.cur));
  if (account !== usageGuide.account) {
    usageGuide.account = account;
    usageGuide.tab = null;
  }
  if (tab !== usageGuide.tab) {
    usageGuide.tab = tab;
    usageGuide.open = false;
    usageGuide.finished.clear();
    usageGuide.screen = null;
    if (tab) {
      const key = `mateat.guide.${account}.${tab[0]}`;
      try { if (localStorage.getItem(key)) usageGuide.seen.add(key); } catch {}
      usageGuide.open = !usageGuide.seen.has(key);
      usageGuide.seen.add(key);
      try { localStorage.setItem(key, '1'); } catch {}
    }
  }
  if (usageGuide.screen !== S.cur) {
    usageGuide.screen = S.cur;
    usageGuide.point = 0;
  }
}

function renderUsageGuide() {
  syncUsageGuide();
  const points = USAGE_GUIDES[S.cur];
  if (!usageGuide.open || !points || usageGuide.finished.has(S.cur) ||
      (S.cur === 'A3' && S.chat.at(-1)?.wait) ||
      (S.cur === 'A8' && S.cook?.end)) return;
  const overlay = document.createElement('div');
  overlay.className = 'usage-guide';
  overlay.setAttribute('translate', 'no');
  overlay.innerHTML = `<div class="usage-guide-focus" hidden></div><section class="usage-guide-card" aria-label="${byLanguage('사용 안내','Usage guide')}">
    <div class="usage-guide-copy" role="status" aria-atomic="true">
      <div class="usage-guide-meta"><span class="usage-guide-label"></span><span class="usage-guide-count"></span></div>
      <div class="usage-guide-progress" aria-hidden="true"></div><h3></h3><p></p>
    </div>
    <div class="usage-guide-actions"><button type="button" class="btn sm2 guide-close" data-act="guideClose">${byLanguage('닫기','Close')}</button><button type="button" class="btn pri sm2 guide-next" data-act="guideNext"><span></span><span aria-hidden="true"></span></button></div>
  </section>${points.map((_, i) => `<button type="button" class="usage-guide-marker" data-act="guidePoint" data-i="${i}">${i+1}</button>`).join('')}`;
  app.append(overlay);
  setUsageGuidePoint(usageGuide.point);
}

function setUsageGuidePoint(index, reveal=false) {
  const overlay = $('.usage-guide', app);
  if (!overlay) return;
  const points = USAGE_GUIDES[S.cur];
  usageGuide.point = index;
  const [selector, title, text] = points[index];
  $('.usage-guide-label', overlay).textContent = byLanguage(usageGuide.tab[1], usageGuide.tab[2]);
  $('.usage-guide-count', overlay).textContent = `${index+1} / ${points.length}`;
  overlay.style.setProperty('--guide-progress', `${(index+1)/points.length*100}%`);
  $('h3', overlay).textContent = title[I18N.lang];
  $('p', overlay).textContent = text[I18N.lang];
  const last = index === points.length-1;
  $('.guide-next span', overlay).textContent = last ? byLanguage('완료','Done') : byLanguage('다음','Next');
  $('.guide-next [aria-hidden]', overlay).textContent = last ? '✓' : '→';
  $$('.usage-guide-marker', overlay).forEach((button, i) => {
    button.setAttribute('aria-pressed', String(i === index));
    button.setAttribute('aria-label', `${i+1}. ${points[i][1][I18N.lang]}`);
  });
  if (reveal) $(selector, app)?.scrollIntoView({block:'nearest', inline:'nearest'});
  positionUsageGuide();
}

function positionUsageGuide() {
  const overlay = $('.usage-guide', app);
  if (!overlay) return;
  const points = USAGE_GUIDES[S.cur], bounds = app.getBoundingClientRect();
  const card = $('.usage-guide-card', overlay);
  const focus = $('.usage-guide-focus', overlay);
  focus.hidden = true;
  const reserved = $('.nav', app)?.getBoundingClientRect().height ?? 0;
  const height = card.offsetHeight;
  const maxY = Math.max(8, bounds.height - reserved - height - 10);
  const clamp = (value, min, max) => Math.max(min, Math.min(value, max));
  const obstacles = [];
  let preferred = maxY;
  $$('.usage-guide-marker', overlay).forEach((button, i) => {
    const target = $(points[i][0], app), rect = target?.getBoundingClientRect();
    const scroller = target?.closest('[data-sc]')?.getBoundingClientRect();
    const visible = rect && rect.width > 0 && rect.height > 0 &&
      rect.bottom > (scroller?.top ?? bounds.top) && rect.top < (scroller?.bottom ?? bounds.bottom);
    button.hidden = !visible;
    if (!visible) return;
    const top = Math.max(rect.top, scroller?.top ?? bounds.top) - bounds.top;
    const bottom = Math.min(rect.bottom, scroller?.bottom ?? bounds.bottom) - bounds.top;
    button.style.left = `${clamp(rect.left - bounds.left - 7, 6, bounds.width - 40)}px`;
    const markerTop = clamp(top - 12, 5, bounds.height - reserved - 35);
    button.style.top = `${markerTop}px`;
    obstacles.push([markerTop, markerTop + 30, 1]);
    if (i === usageGuide.point) {
      focus.hidden = false;
      const left = Math.max(2, rect.left - bounds.left - 3);
      const right = Math.min(bounds.width - 2, rect.right - bounds.left + 3);
      focus.style.left = `${left}px`;
      focus.style.top = `${Math.max(2, top - 3)}px`;
      focus.style.width = `${right - left}px`;
      focus.style.height = `${Math.min(bounds.height - 2, bottom + 3) - Math.max(2, top - 3)}px`;
      obstacles.push([top - 3, bottom + 3, 10]);
      preferred = bottom + 10 <= maxY ? bottom + 10 : clamp(top - height - 13, 8, maxY);
    }
  });
  const replay = $('.guide-replay', app);
  if (replay) {
    const rect = replay.getBoundingClientRect();
    const scroller = replay.closest('[data-sc]').getBoundingClientRect();
    if (rect.bottom > scroller.top && rect.top < scroller.bottom) {
      obstacles.push([rect.top - bounds.top, rect.bottom - bounds.top, 20]);
    }
  }
  const candidates = [preferred, 8, maxY, ...obstacles.flatMap(([top,bottom]) => [
    clamp(top-height-8, 8, maxY), clamp(bottom+8, 8, maxY),
  ])];
  const penalty = y => obstacles.reduce((score, [top,bottom,weight]) =>
    score + (y < bottom && y+height > top ? weight : 0), 0);
  candidates.sort((a,b) => penalty(a)-penalty(b) || Math.abs(a-preferred)-Math.abs(b-preferred));
  overlay.classList.toggle('no-focus', focus.hidden);
  card.style.top = `${candidates[0]}px`;
}

function hideUsageGuide(all=false) {
  if (all) usageGuide.open = false;
  else usageGuide.finished.add(S.cur);
  const overlay = $('.usage-guide', app);
  const wasFocused = overlay?.contains(document.activeElement);
  overlay?.remove();
  if (wasFocused) $('[aria-current="page"], .guide-replay, header button, [data-go]', app)?.focus({preventScroll:true});
}

function advanceUsageGuide() {
  if (!$('.usage-guide', app)) return;
  const next = usageGuide.point + 1;
  if (next >= USAGE_GUIDES[S.cur].length) hideUsageGuide();
  else setUsageGuidePoint(next, true);
}

function openUsageGuideMenu(trigger) {
  const dialog = document.createElement('dialog');
  dialog.className = 'usage-guide-menu';
  dialog.setAttribute('translate', 'no');
  dialog.setAttribute('aria-labelledby', 'usage-guide-menu-title');
  dialog.innerHTML = `<h3 id="usage-guide-menu-title">${byLanguage('어느 탭의 안내를 볼까요?','Which tab would you like help with?')}</h3>
    ${GUIDE_TABS.map(([screen, ko, en]) => `<button type="button" class="btn" data-replay-tab="${screen}">${byLanguage(ko,en)} <span aria-hidden="true">›</span></button>`).join('')}
    <form method="dialog"><button class="btn sm2">${byLanguage('닫기','Close')}</button></form>`;
  dialog.addEventListener('click', (event) => {
    const choice = event.target.closest('[data-replay-tab]');
    if (!choice) return;
    dialog.close();
    const screen = choice.dataset.replayTab;
    go(screen);
    usageGuide.open = true;
    usageGuide.point = 0;
    usageGuide.finished.clear();
    $('.usage-guide', app)?.remove();
    renderUsageGuide();
    $('[data-act="guideNext"]', app)?.focus({preventScroll:true});
  });
  dialog.addEventListener('close', () => {
    dialog.remove();
    if (trigger.isConnected) trigger.focus({preventScroll:true});
  }, {once:true});
  document.body.append(dialog);
  dialog.showModal();
}

document.addEventListener('scroll', positionUsageGuide, true);

function showLastQuestion(box, offset = 8) { const last = $$('.u', box).at(-1); if (last) box.scrollTop += last.getBoundingClientRect().top - box.getBoundingClientRect().top - offset; }
const load = (path, key, screen) => api(path).then(d => { S[key] = d.recipes; if (S.cur === screen) render(true); });
function loadHome() { S.homeErr = null; load('/api/home', 'home', 'A2').catch(e => { S.homeErr = e.message; if (S.cur === 'A2') render(); }); }
function go(id) {
  if(id==='C4')id='C2';
  if (id === 'O1' && !S.user?.onboarding) id = S.user ? 'A1' : 'C1';
  if (['C2', 'C3', 'C4'].includes(id) && !S.user) id = 'C1';
  if (id === 'L2' && S.cur !== 'L2') S.authName = '';
  if (S.cur === 'A7' && id !== 'A7') stopVoice();
  if (rec && id !== S.cur) rec.abort();
  if (id !== 'A7') { stopHands(); S.hfAsk = false; }
  if (id === 'C2') {
    const p = S.user.profile;
    S.setupDraft = setupFields({...p, name:myName(), pref:S.user.preferred_foods, disliked:S.user.disliked_ingredients, cuisines:clone(S.user.cuisines), diet:[...p.diet, ...(p.custom_diet || [])], avail:p.available_ingredients || [], none:p.restriction_choices});
    S.setupError = false;
  }
  if (S.cur === 'B6' && id !== 'B6') applyFridge();
  if (id !== 'B2') { S.banner = null; S.newItem = null; }
  if (id !== 'B7') S.fresh = null;
  S.sel = null; S.authErr = '';
  S.cur = id;
  if (id === 'A7') vlog('go A7', 'speech=' + !!S.speech, 'voices=' + (canSpeak ? speechSynthesis.getVoices().length : 'none'));
  if (id === 'A7') speakStep();
  render();
  if (id === 'A2') loadBrowse();
  if (id === 'B8' && !S.shoppingProducts) api('/api/shopping/products').then(data => {
    S.shoppingProducts = data.products;
    if (S.cur === 'B8' && !S.cartReceipt) render(true);
  }).catch(() => {});
  if (id === 'B7' && S.user) load('/api/book', 'book', 'B7').catch(e => toast(e.message));
  if (id === 'C3') { S.historyErr=null; load('/api/history', 'history', 'C3').catch(e => { S.historyErr=e.message; if(S.cur==='C3')render(true); }); }
}
let toastTimer;
function toast(m) { const t = $('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 2400); }
async function busy(fn) { if (S.busy) return; S.busy = true; try { await fn(); } catch (e) { toast(e.message); } finally { S.busy = false; } }

/* ---------- 대화 ---------- */
async function ask(q) {
  q = I18N.back(q.trim()); if (!q || S.busy) return;
  keepChatThread(q);
  await send(S.chat, q, null, 'A3');
}
async function send(list, q, recipe, screen, confirmation) {
  if (S.busy) return;
  const previous = list.at(-1)?.res;
  if (previous?.fridge_confirmation_id) {
    const text = q.replace(/[.!?\s]+$/g, '');
    const decision = /^(?:네|예|응|확인|(?:(?:네|예|응)[,\s]+)?(?:변경\s*)?적용(?:해\s*(?:줘|주세요))?|yes|ok|okay|apply)$/i.test(text) ? 'apply'
      : /^(아니|아니요|취소(?:해\s*(?:줘|주세요))?|no|cancel)$/i.test(text) ? 'cancel' : null;
    if (!confirmation && decision) confirmation = { confirmation_id: previous.fridge_confirmation_id, decision };
    delete previous.fridge_confirmation_id;
  }
  if (!confirmation && list === S.chat && S.user) setSearches([{ q, t: Date.now() }, ...searches().filter(s => s.q !== q)]);
  const t = { q, wait: true, fridge: S.fridgeOn, confirmation, requestId:crypto.randomUUID() }; list.push(t); S.busy = true;
  if (S.cur !== screen) go(screen); else render(screen !== 'A3');
  const box = () => $('[data-sc]', app);
  if (screen === 'A6') showLastQuestion(box());
  const waitTurn = (list === S.chat ? '' : 'qa') + (list.length - 1);
  let nextStage, progressTimer;
  function showProgress(stage) {
    if (!Object.hasOwn(CHAT_PROGRESS_TEXT, stage) || stage === nextStage) return;
    nextStage = stage;
    clearTimeout(progressTimer);
    progressTimer = setTimeout(() => {
      t.progress = CHAT_PROGRESS_TEXT[stage];
      const bubble = $(`[data-wait-turn="${waitTurn}"]`, app);
      if (bubble) {
        $('.chat-progress-label', bubble).textContent = t.progress;
        bubble.hidden = false;
      }
    }, CHAT_PROGRESS_DELAY);
  }
  showProgress('understand');
  try {
    if (confirmation) {
      const d = await api('/api/fridge/confirm', {...confirmation, request:q, conversation_id:recipe?undefined:S.chatId, request_id:t.requestId});
      setItems(d.items); S.home = null;
      if (S.sel && !itemOf(S.sel)) S.sel = null;
      t.res = { answer: d.answer, results: [], cards: [] };
    } else {
      t.res = await api('/api/chat', { request: q, conversation_id:recipe?undefined:S.chatId, request_id:t.requestId, use_fridge: S.fridgeOn, recipe_id: recipe ? recipe.recipe_id : null, step_index: recipe ? S.cook.step : 0 }, showProgress);
    }
    const d = t.res;
    if (d.search_page?.id) {
      for (const older of list.slice(0, -1)) {
        if (older.res?.search_page) delete older.res.search_page.id;
      }
    }
    for (const [, , r] of d.results) for (const row of [].concat(r)) { noteMissing(row); noteMissing(row && row.fridge); }
    d.cards.forEach(c => noteMissing(c.fridge));
  } catch (e) { t.err = e.message; }
  finally { clearTimeout(progressTimer); }
  t.wait = false; S.busy = false;
  if (S.cur === screen) { render(true); if (screen === 'A6') showLastQuestion(box()); }
}
async function prepareRecipeEnglish(r) {
  if (I18N.lang !== 'en' || ['loading', 'ready'].includes(r.englishContent)) return;
  r.englishContent = 'loading';
  if ((S.cur === 'A6' && S.cook?.r === r) || (S.cur === 'A5' && S.selected === r)) render(true);
  const texts = [r.recipe_name,
    ...(r.ingredients || []).flatMap(g => [g.name, g.amount, g.note, ...(g.substitutes || [])]),
    ...(r.steps || []).flatMap(step => [step.text, step.phase]),
    ...(r.cooking_tools || []).map(tool => typeof tool === 'string' ? tool : tool.name)];
  try {
    const storedTitle = r.previewEnglishTitle;
    r.englishContent = await I18N.recipeContent(r.recipe_id, texts, storedTitle && [r.recipe_name, storedTitle]) ? 'ready' : 'failed';
  } catch {
    r.englishContent = 'failed';
  }
  if ((S.cur === 'A6' && S.cook?.r === r) || (S.cur === 'A5' && S.selected === r)) render(true);
}

async function select(id, from) { await busy(async () => {
  const {card} = await api('/api/recipe?id=' + encodeURIComponent(id));
  noteMissing(card.fridge);
  card.previewEnglishTitle = S.browse?.recipes.find(item => item.recipe_id === id && item.recipe_name === card.recipe_name)?.english_title;
  S.selected = card; S.from = from; go('A5');
  if (I18N.lang === 'en') {
    const texts = [card.previewEnglishTitle ? '' : card.recipe_name, card.recipe_summary]
      .filter(text => typeof text === 'string' && text.trim() && !I18N.cachedEnglish(text))
      .map(text => text.trim());
    if (texts.length) void I18N.load([...new Set(texts)], 'recipe_content', id).then(() => {
      card.previewTranslationDone = true;
      if (S.selected === card && S.cur === 'A5') render(true);
    });
  }
}); }
const turnOf = t => String(t).startsWith('qa') ? S.cook.qa[+t.slice(2)] : S.chat[+t];
const cardOf = d => turnOf(d.t).res.cards.find(c => c.recipe_id === d.r);

/* ---------- 냉장고 ---------- */
async function changeItem(change, banner) {
  await busy(async () => {
    const d = await api('/api/fridge', change);
    const added = d.items.find(({name}) => !itemOf(name));
    setItems(d.items);
    S.home = null;
    const editing = S.cur === 'B2' && !!S.sel;
    S.sel = null; S.cur = 'B2'; S.banner = banner; S.newItem = added?.name ?? null; render(editing);
    $('#fridge-stock .item.new', app)?.scrollIntoView({ block: 'nearest' });
  });
}
async function saveCartReceipt(form) {
  const purchase = S.cartReceipt;
  if (S.busy || purchase.conflict || personalKey('shopping') !== purchase.owner) return;
  const fields = form.elements;
  if (!purchase.data) {
    const name = fields.ingredient.value, amount = fields.amount.valueAsNumber, unit = fields.unit.value;
    if (!cartOptions(purchase.row.name).includes(name) || !Number.isFinite(amount) || amount <= 0 || !UNITS.includes(unit)) return;
    Object.assign(purchase, {name, amount, unit});
  }
  S.busy = true;
  purchase.error = '';
  updateCartReceiptSheet();
  try {
    if (!purchase.saved) {
      if (!purchase.data) {
        const {revision} = await api('/api/fridge?purchase=1');
        if (!Number.isInteger(revision) || personalKey('shopping') !== purchase.owner) throw Error('냉장고를 다시 열어 확인해 주세요.');
        const data = {action:'purchase', request_id:crypto.randomUUID(), revision,
          name:purchase.name, amount:purchase.amount, unit:purchase.unit};
        const rows = personalRows('shopping');
        const index = rows.findIndex(row => JSON.stringify(row) === JSON.stringify(purchase.row));
        if (index < 0) throw Error('장바구니가 변경됐어요. 목록을 다시 확인해 주세요.');
        rows[index] = {...rows[index], purchaseRequest:data};
        if (!storePersonalRows('shopping', rows)) throw Error('구매 완료 상태를 이 브라우저에 저장하지 못했어요.');
        purchase.row = rows[index];
        purchase.data = data;
      }
      const result = await api('/api/fridge', purchase.data);
      if (personalKey('shopping') !== purchase.owner) throw Error('구매 내역의 계정이 바뀌었어요. 냉장고를 확인해 주세요.');
      if (!Array.isArray(result.items)) throw Error('냉장고 저장 결과를 확인하지 못했어요. 다시 시도해 주세요.');
      setItems(result.items);
      S.home = S.browse = null;
      purchase.saved = true;
    }
    const rows = personalRows('shopping');
    const index = rows.findIndex(row => JSON.stringify(row) === JSON.stringify(purchase.row));
    if (index >= 0 && !removeCartRows(rows, new Set([index]))) {
      purchase.error = '냉장고에 추가했어요. 장바구니를 정리하려면 다시 눌러 주세요.';
      return;
    }
    const next = purchase.bulk && index >= 0 ? nextCartReceipt() : null;
    if (next) {
      S.cartReceipt = {...next, refreshOnClose:true};
      return;
    }
    S.cartReceipt = null;
    $('#cart-receipt-sheet', app)?.close();
    render(true);
    toast(index >= 0 ? '구매한 재료를 냉장고에 추가했어요.' : '냉장고에 추가했어요. 변경된 장바구니 항목은 직접 확인해 주세요.');
  } catch (error) {
    purchase.error = error.message;
    if ((error.status === 400 || error.status === 409) && purchase.data && personalKey('shopping') === purchase.owner) {
      const rows = personalRows('shopping');
      const row = rows.find(item => item.purchaseRequest?.request_id === purchase.data.request_id);
      if (row) {
        delete row.purchaseRequest;
        if (storePersonalRows('shopping', rows)) {
          purchase.row = row;
          purchase.data = null;
        }
      }
    }
    if (error.status === 409) purchase.conflict = true;
  } finally {
    S.busy = false;
    if (S.cartReceipt) updateCartReceiptSheet();
  }
}
function removeCartRows(rows, indexes) {
  const retainedIndexes = new Map(), remaining = [];
  for (const [index, row] of rows.entries()) {
    if (indexes.has(index)) continue;
    retainedIndexes.set(index, remaining.length);
    remaining.push(row);
  }
  if (remaining.length === rows.length || !storePersonalRows('shopping', remaining)) return false;
  S.cartSelected = new Set([...S.cartSelected].filter(i => retainedIndexes.has(i)).map(i => retainedIndexes.get(i)));
  S.cartPurchase = S.cartPurchase.filter(i => retainedIndexes.has(i)).map(i => retainedIndexes.get(i));
  return true;
}
function cartReceiptFor(row, bulk) {
  const options = cartOptions(row.name);
  return {row, bulk, owner:personalKey('shopping'), data:row.purchaseRequest,
    name:options.length === 1 ? options[0] : '', amount:UNITS.includes(row.unit) ? row.amount : null, unit:row.unit};
}
function nextCartReceipt() {
  const row = personalRows('shopping').find((_, index) => S.cartSelected.has(index));
  return row ? cartReceiptFor(row, true) : null;
}
async function finish() { await busy(async () => {
  timerOff();
  const c = S.cook; c.done = await api('/api/fridge/complete?id=' + encodeURIComponent(c.r.recipe_id));
  const b = c.done.book; c.save = !!(b && b.saved_at); c.rating = (b && b.rating) || 0; c.note = (b && b.note) || ''; c.used = {}; c.err = '';
  go('A8');
}); if(S.cur==='A8')render(true); }
function addSetupChoice(draft, key, value) {
  const entry = value.trim().replace(/\s+/g, ' ');
  if (!entry) return 'empty';
  const option = SETUP_PRESET[key].find((item, index) =>
    item.toLowerCase() === entry.toLowerCase() || SETUP_KO[key][index] === entry) || entry;
  if (draft[key].some(item => item.toLowerCase() === option.toLowerCase())) return 'duplicate';
  if (draft[key].length >= 20) return 'limit';
  draft[key].push(option);
  if (key in draft.none) draft.none[key] = false;
  return 'added';
}
function editSetup(action, {single, toggle, none, add, remove, value}) {
  if (S.setupBusy) return;
  const draft = S.setupDraft;
  if(action==='setup-remove'){
    if(remove==='time'){if(SETUP_TIMES.includes(value)||SEG.time.includes(value))return;draft.time_options=(draft.time_options||[]).filter(v=>v!==value);if(draft.time===value)draft.time='';}
    else if(SETUP_PRESET[remove]&&!SETUP_PRESET[remove].includes(value))draft[remove]=draft[remove].filter(v=>v!==value);
    else return;
  }
  if (action === 'setup-single') draft[single] = draft[single] === value ? '' : value;
  if (action === 'setup-none') {
    draft.none[none] = !draft.none[none];
    if (draft.none[none]) draft[none] = [];
  }
  if (action === 'setup-toggle') {
    if (!draft[toggle].includes(value) && draft[toggle].length >= 20) return toast(setupText('You can add up to 20 items.'));
    draft[toggle] = draft[toggle].includes(value) ? draft[toggle].filter(item => item !== value) : [...draft[toggle], value];
    if (toggle in draft.none) draft.none[toggle] = false;
  }
  if (action === 'setup-add') {
    const input = $(`[data-custom="${add}"]`);
    const result = addSetupChoice(draft, add, input.value);
    if (result === 'empty') return;
    if (result === 'duplicate') return toast(setupText('Already added'));
    if (result === 'limit') return toast(setupText('You can add up to 20 items.'));
  }
  render(true);
  if (add) $(`[data-custom="${add}"]`)?.focus({preventScroll:true});
}

function setupFields(draft) {
  const fields = { ...emptySetup(), ...draft, none: { ...emptySetup().none, ...draft.none } };
  for (const key of Object.keys(SETUP_PRESET)) {
    fields[key] = fields[key].map(value => SETUP_PRESET[key][SETUP_KO[key].indexOf(value)] ?? value);
  }
  fields.exp = SETUP_EXP[SEG.exp.indexOf(fields.exp)] || '';
  fields.time = SETUP_TIMES[SEG.time.indexOf(fields.time)] || (/^[1-9]\d{0,3}분 이내$/.test(fields.time)?fields.time:'');
  return fields;
}
function displaySetup() {
  S.setupDraft = setupFields(S.user.onboarding.draft);
  S.setupError = false;
  go('O1');
}
function openAfterSignIn(signingUp) {
  const setup = S.user?.onboarding;
  if (setup && (signingUp || setup.resume_on_login)) displaySetup();
  else go('A1');
}
function setupPayload() {
  const draft = clone(S.setupDraft);
  for (const key of Object.keys(SETUP_PRESET)) {
    draft[key] = draft[key].map(value => SETUP_KO[key][SETUP_PRESET[key].indexOf(value)] ?? value);
  }
  if (draft.exp) draft.exp = SEG.exp[SETUP_EXP.indexOf(draft.exp)];
  else delete draft.exp;
  if (draft.time) draft.time = SEG.time[SETUP_TIMES.indexOf(draft.time)] || draft.time;
  else delete draft.time;
  return draft;
}
async function saveSetup(action) {
  if (S.setupBusy || !S.user?.onboarding || !commitCustomTime()) return;
  const step = S.user.onboarding.step;
  if (action === 'next' && step === 1 && !S.setupDraft.name.trim()) {
    S.setupError = true;
    render(true);
    $('#setup-name')?.focus();
    return;
  }
  S.setupBusy = true;
  const controls = $$('button, input, textarea', app);
  controls.forEach(el => { el.disabled = true; });
  try {
    await pendingLanguage;
    const data = await api('/api/onboarding', {step, action, draft: setupPayload()});
    applyAccount(data);
    if (action === 'pause') {
      const name = S.user.username;
      rememberAccount(S.user);
      applyAccount(await api('/api/logout', {}));
      S.authName = name;
      S.authChoice = null;
      S.setupDraft = null;
      go('C1');
    } else if (!S.user?.onboarding) {
      if (step === 4) {
        const profile = S.user.profile;
        S.setupDraft = {...S.setupDraft, name:profile.name};
        go('O5');
      } else go('A1');
    } else {
      displaySetup();
    }
  } catch (error) {
    toast(I18N.t(error.message));
    if (error.status === 401) { await loadMe().catch(() => {}); go('C1'); }
  } finally {
    S.setupBusy = false;
    controls.forEach(el => { el.disabled = false; });
  }
}
async function login(path) {
  const f = $('#account-form'); if (!f?.reportValidity() || S.authBusy) return;
  const body = { username: $('#lu').value.trim().toLowerCase(), password: $('#lp').value };
  S.authName = body.username; S.authBusy = true; S.authErr = ''; $$('button', app).forEach(b => { b.disabled = true; });
  try { applyAccount(await api(path, body)); S.chat = []; S.chatThreads = []; S.chatId = null; S.chatBefore = null; S.cook = null; S.mods = {}; S.authName = ''; }
  catch (e) { S.authErr = e.message; }
  S.authBusy = false;
  if (S.authErr) render();
  else openAfterSignIn(path === '/api/signup');
}

/* ---------- 동작 ---------- */
let pendingLanguage = Promise.resolve();
const A = {
  async toggleFavorite(d){
    if(!S.user){toast('로그인하면 찜한 요리를 저장할 수 있어요.');return;}
    if(S.favoriteBusy.includes(d.r))return;
    const on=S.favoriteIds.includes(d.r);S.favoriteBusy.push(d.r);
    $$('[data-act="toggleFavorite"]',app).filter(b=>b.dataset.r===d.r).forEach(b=>{b.disabled=true;});
    try{const result=await api('/api/book',{recipe_id:d.r,action:on?'unfavorite':'favorite'});updateFavoriteState(result.recipes);toast(on?'찜한 요리를 해제했어요.':'찜한 요리에 추가했어요.');}
    catch(e){toast(e.message);}finally{S.favoriteBusy=S.favoriteBusy.filter(id=>id!==d.r);render(true);}
  },
  clearSearch(d,button){const input=$('#'+d.input,app);if(!input)return;input.value='';button.hidden=true;input.focus({preventScroll:true});if(d.input==='browse-query'){S.browseFilters.q='';loadBrowse();}},
  browseCategory(d){S.browseFilters.category=d.code;loadBrowse();},
  reloadBrowse(){loadBrowse();},
  browseMore(){if(!S.browseLoading)loadBrowse(true);},
  browseReset(){S.browseFilters={category:'all',cuisine:'all',minutes:'0',difficulty:'all',q:''};loadBrowse();},
  clearBrowseIngredient() { delete S.browseFilters.ingredient; S.browse=null; loadBrowse(); },
  findIngredientRecipes(d) {
    S.browseFilters={category:'all',cuisine:'all',minutes:'0',difficulty:'all',q:'',ingredient:d.name};
    S.browse=null; go('A2');
  },
  recentChats(d, trigger) { showRecentChats(trigger); },
  closeRecentChats() { closeRecentChats(); },
  newChat() { if(S.busy)return;closeRecentChats();S.chat=[];S.chatId=null;S.chatBefore=null;go('A3');$('#fq')?.focus(); },
  async openChat(d) {
    if(S.busy)return;S.busy=true;
    try{const saved=await api('/api/chats/thread?id='+encodeURIComponent(d.id));const thread=S.chatThreads.find(t=>t.id===d.id);S.chat=saved.turns;S.chatId=saved.id;S.chatBefore=saved.has_more?saved.before:null;if(thread)thread.turns=S.chat;closeRecentChats();S.busy=false;go('A3');}
    catch(e){toast(e.message);}finally{S.busy=false;}
  },
  async moreChats(d,trigger){if(trigger.disabled)return;trigger.disabled=true;try{await loadRecentThreads(trigger.closest('dialog'),true);}finally{trigger.disabled=false;}},
  async olderMessages(d,trigger){if(S.busy)return;trigger.disabled=true;try{const saved=await api('/api/chats/thread?id='+encodeURIComponent(S.chatId)+'&before='+S.chatBefore);S.chat.unshift(...saved.turns);S.chatBefore=saved.has_more?saved.before:null;render(true);}catch(e){toast(e.message);trigger.disabled=false;}},
  timeInfo(d, trigger) { const r = S.selected?.recipe_id === d.r ? S.selected : S.chat.flatMap(t => t.res?.cards || []).find(r => r.recipe_id === d.r); if (r) showTimeInfo(r, trigger); },
  closeTimeInfo(d, trigger) { trigger.closest('dialog').close(); },
  'settings-save'() {
    if(S.photoBusy || !commitCustomTime() || $$('[data-setup-cuisine]',app).some(input=>!input.reportValidity()))return;
    const foodInput = $('[data-custom="pref"]', app);
    const foodResult = addSetupChoice(S.setupDraft, 'pref', foodInput?.value || '');
    if (foodResult === 'limit') {
      toast(setupText('You can add up to 20 items.'));
      foodInput.focus();
      return;
    }
    const {pref, disliked, cuisines, avail, none, ...profile} = setupPayload();
    if (!profile.name.trim()) { S.setupError = true; render(true); $('#setup-name')?.focus(); return; }
    const extraDiet = profile.diet.filter(value => !SETUP_KO.diet.includes(value));
    profile.diet = profile.diet.filter(value => SETUP_KO.diet.includes(value));
    profile.exp ||= SEG.exp[0];
    profile.time ||= SEG.time[0];
    profile.available_ingredients = avail;
    profile.custom_diet = extraDiet;
    profile.restriction_choices = none;
    return busy(async () => {
      await pendingLanguage;
      applyAccount(await api('/api/profile', {profile, preferred_foods:pref, disliked_ingredients:disliked, cuisines}));
      go('A1');
    });
  },
  async 'start-demo'() {
    if (S.authBusy) return;
    S.authBusy = true;
    const buttons = $$('button', app);
    buttons.forEach(button => { button.disabled = true; });
    try {
      applyAccount(await api('/api/demo', {}));
      S.chat = []; S.chatThreads = []; S.chatId = null; S.chatBefore = null; S.cook = null; S.mods = {};
      go('A1');
    } catch (error) { toast(error.message); }
    finally { S.authBusy = false; buttons.forEach(button => { button.disabled = false; }); }
  },
  'pick-demo'() { S.authChoice = S.authChoice === 'demo' ? null : 'demo'; S.authErr = ''; render(true); $('[data-act="pick-demo"]')?.focus({preventScroll:true}); },
  'pick-account'({user}) { S.authChoice = null; S.authName = user || ''; go('L3'); $(user ? '#lp' : '#lu')?.focus(); },
  'forget-account'({user}) {
    S.recentAccounts = S.recentAccounts.filter(account => account.username !== user);
    try { sessionStorage.setItem(RECENT_ACCOUNT_KEY, JSON.stringify(S.recentAccounts)); } catch { /* keep the current list */ }
    if (S.authName === user) S.authName = '';
    render(true);
    toast(byLanguage('로그인 목록에서 삭제했어요', 'Removed from the login list'));
  },
  lang(d) {
    const v = d.v || (I18N.lang === 'ko' ? 'en' : 'ko');
    if (v === I18N.lang || S.setupBusy) return;
    const setup = ['O1', 'O5', 'C2'].includes(S.cur);
    const account = !S.user && ['C1', 'L2', 'L3'].includes(S.cur);
    const username = account ? $('#lu')?.value : undefined;
    const password = account ? $('#lp')?.value : undefined;
    const pending = setup ? $$('[data-custom]', app).map(el => [el.dataset.custom, el.value]) : [];
    if (setup && !commitCustomTime()) return;
    I18N.set(v); stopVoice(); hfPause();
    if (S.cur === 'A2') { S.browse = null; void loadBrowse(); }
    if (setup) {
      render(true);
      for (const [key, value] of pending) $(`[data-custom="${key}"]`).value = value;
      $('.setup-language')?.focus({preventScroll:true});
    }
    if (account) {
      if (username !== undefined) S.authName = username;
      render(true);
      if (password !== undefined && $('#lp')) $('#lp').value = password;
      $('.setup-language')?.focus({preventScroll:true});
    }
    if (S.user) pendingLanguage = pendingLanguage.then(() => api('/api/language', { language: v })).catch(() => toast('언어를 계정에 저장하지 못했어요. 이 기기에는 저장됐어요.'));
  },
  'setup-next'() { saveSetup('next'); },
  'setup-back'() { saveSetup('back'); },
  'setup-skip'() { saveSetup('skip'); },
  'setup-pause'() { saveSetup('pause'); },
  'setup-home'() { go('A1'); },
  'setup-time-add'() { if(commitCustomTime()){render(true);$('#setup-custom-minutes')?.focus();} },
  'setup-photo-pick'() { $('#setup-photo-file')?.click(); },
  'setup-photo-remove'() { S.setupDraft.avatar=null; render(true); },
  'setup-single'(d) { editSetup('setup-single', d); },
  'setup-remove'(d) { editSetup('setup-remove', d); },
  'setup-toggle'(d) { editSetup('setup-toggle', d); },
  'setup-none'(d) { editSetup('setup-none', d); },
  'setup-add'(d) { editSetup('setup-add', d); },
  toggleFridge() {
    S.fridgeOn = !S.fridgeOn;
    if (S.cur === 'A2') return loadBrowse();
    render(true);
  },
  askRecipe(d) { ask(`${d.name} 만드는 법 알려줘`); },
  reloadHome() { S.home = null; loadHome(); render(); },
  retry(d) { const cooking = String(d.i).startsWith('qa'), list = cooking ? S.cook.qa : S.chat, t = turnOf(d.i);
    if (S.busy) return; list.splice(list.indexOf(t), 1); send(list, t.q, cooking ? S.cook.r : null, cooking ? 'A6' : 'A3', t.confirmation); },
  confirmFridge(d) { const cooking = String(d.i).startsWith('qa'), list = cooking ? S.cook.qa : S.chat;
    const confirmation_id = turnOf(d.i)?.res?.fridge_confirmation_id;
    if (confirmation_id) send(list, d.d === 'apply' ? '변경 적용' : '취소', cooking ? S.cook.r : null,
      cooking ? 'A6' : 'A3', { confirmation_id, decision: d.d }); },
  moreSearch(d) { const result = turnOf(d.i)?.res, page = result?.search_page;
    if (!page?.id || page.shown >= page.total) return;
    return busy(async () => {
      const next = await api('/api/chat/search-more', { id: page.id, offset: page.shown });
      next.cards.forEach(card => noteMissing(card.fridge));
      result.cards.push(...next.cards);
      page.shown += next.cards.length;
      render(true);
    });
  },
  openCard(d) { cardOf(d).open = true; render(true); },
  closeCard(d) { cardOf(d).open = false; render(true); },
  select(d) { if (S.cook && S.cur === 'A6' && S.cook.r.recipe_id === d.r) return toast('지금 만들고 있는 레시피예요.'); select(d.r, 'A3'); },
  selectId(d) { select(d.r, d.from || S.cur); },
  retryRecipeEnglish() { void prepareRecipeEnglish(S.cook.r); },
  showRecipePrep() { void prepareRecipeEnglish(S.selected); },
  recipeServings(d) {
    const r = S.selected, base = recipeServings(r);
    if (!base) return;
    r.planServings = Math.max(1, Math.min(99, (r.planServings || base) + Number(d.d)));
    render(true);
    $$('[data-act="recipeServings"]', app).find(button => button.dataset.d === d.d && !button.disabled)?.focus({preventScroll:true});
  },
  measurement(d) {
    toast(d.unit === 'tbsp' ? '표준 계량 큰술 1 = 15 mL' : '표준 계량 작은술 1 = 5 mL');
  },
  shopAdd(d) {
    const plan = ingredientPlan(S.selected);
    const additions = d.index === undefined ? plan.map(row => row.missing).filter(Boolean) : [plan[+d.index]?.missing].filter(Boolean);
    const rows = personalRows('shopping');
    for (const next of additions) {
      const previous = rows.find(row => !row.purchaseRequest && (row.key || norm(row.name)) === next.key && row.unit === next.unit);
      if (previous && next.amount !== null) previous.amount = shortAmount(previous.amount + next.amount);
      else if (!previous) rows.push(next);
    }
    if (storePersonalRows('shopping', rows)) toast('장바구니에 담았어요.');
  },
  openShopping(d) { S.shoppingFrom = d.from; S.cartSelected.clear(); go('B8'); },
  cartBuy(d) {
    S.cartPurchase = d.index === undefined ? [...S.cartSelected] : [Number(d.index)];
    if (S.cartPurchase.length) go('B9');
  },
  cartComplete(d, trigger) {
    if (S.busy || S.cartReceipt) return;
    const row = personalRows('shopping')[Number(d.index)];
    S.cartReceipt = d.index === undefined ? nextCartReceipt() : row ? cartReceiptFor(row, false) : null;
    if (!S.cartReceipt) return;
    openCartReceiptSheet(trigger);
  },
  closeCartReceipt() { if (!S.busy) $('#cart-receipt-sheet', app)?.close(); },
  openMeals(d) { S.mealFrom = d.from; S.mealDay = null; go('C5'); },
  mealMonth(d) {
    const [year, month] = (S.mealMonth || calendarDay().slice(0, 7)).split('-').map(Number);
    S.mealMonth = calendarDay(new Date(year, month - 1 + Number(d.d), 1)).slice(0, 7);
    S.mealDay = null;
    render(true);
    $(`.meal-month-controls [data-d="${d.d}"]`, app)?.focus({preventScroll:true});
  },
  mealDay(d) {
    S.mealDay = d.date;
    render(true);
    $('.meal-calendar [aria-pressed="true"]', app)?.focus({preventScroll:true});
  },
  shopRemove(d) {
    const rows = personalRows('shopping');
    const indexes = d.index === undefined ? S.cartSelected : new Set([Number(d.index)]);
    if (removeCartRows(rows, indexes)) render(true);
  },
  originalRecipe() { S.cook.showOriginal = true; render(true); },
  englishRecipe() { S.cook.showOriginal = false; render(true); },
  sub(d) { modsOf(d.r)[+d.i] = { sub: d.s }; render(true); toast(`${josa(d.s, '으로', '로')} 바꿨어요`); },
  skip(d) { modsOf(d.r)[+d.i] = { skip: true }; render(true); },
  startCook() {
    const r = S.selected;
    if (!r.steps?.length) return toast('조리 단계가 등록되어 있지 않아요.');
    S.cook = { r, step: 0, prep: [], prepOpen: true, qa: [], heard: null, waitForEnglish: I18N.lang === 'en' };
    go('A6');
    void prepareRecipeEnglish(r);
  },
  prep(d, t) { const p = S.cook.prep; p[+d.i] = !p[+d.i]; t.classList.toggle('on', p[+d.i]); t.setAttribute('aria-pressed', p[+d.i]); },
  step(d) { S.cook.step += +d.d; S.cook.prepOpen = false; render(); },
  vstep(d) { S.cook.step += +d.d; S.cook.heard = null; speakStep(); },
  mic(d) { if (S.busy && !rec) return;
    listen(said => { if (d.w === 'voice') return S.cur === 'A7' && voiceCommand(said);
      if (d.w === 'cook') return send(S.cook.qa, said, S.cook.r, 'A6');
      ask(said); }); },
  handsfree() { if (hands.on) return stopHands(); S.hfAsk = true; render(true); },
  hfYes() { S.hfAsk = false; startHands(); },
  hfNo() { S.hfAsk = false; render(true); },
  hfRestart() { hands.stuck = false; if (S.speech) capOpen().then(() => { hfListen(); render(true); }, () => micNote('not-allowed')); else hfListen(); render(true); },  // 화면을 누른 순간 다시 켜야 아이폰에서 소리를 받습니다.
  vpause() { pauseVoice(); }, vreplay() { speakStep(); }, tmrOff() { timerOff(); render(true); },
  finish() { finish(); },
  star(d) { S.cook.rating = +d.n; S.cook.save = true; S.cook.note = $('#fb').value; render(true); },
  save(d) { S.cook.save = !!d.v; S.cook.note = $('#fb').value; render(true); },
  used(d) { const u = S.cook.used, it = itemOf(d.n); if (u[d.n]) delete u[d.n]; else {
      const unit = unitsFor(it.unit)[0], row = S.cook.done.ingredients.flatMap(i => i.stock).find(s => s.name === d.n);
      u[d.n] = { unit, amount: row.suggest ?? inUnit(it.amount, it.unit, unit) }; }
    if ($('#fb')) S.cook.note = $('#fb').value; render(true); },
  usedStep(d) { const u = S.cook.used[d.n], max = itemOf(d.n).amount; u.amount = Math.max(1, Math.min(max, Math.floor(u.amount || 0) + +d.d)); if ($('#fb')) S.cook.note = $('#fb').value; render(true); },
  usedAll(d) { const u = S.cook.used[d.n], it = itemOf(d.n); u.amount = inUnit(it.amount, it.unit, u.unit); if ($('#fb')) S.cook.note = $('#fb').value; render(true); },
  async complete() { const c = S.cook; if ($('#fb')) c.note = $('#fb').value;
    if (S.busy) return; S.busy = true; c.err = ''; render(true);
    try { c.end = await api('/api/fridge/complete', { recipe_id: c.r.recipe_id, revision: c.done.revision, used: c.used, save: !!c.save, rating: c.rating || null, note: c.note.trim() });
      setItems(c.end.items); c.ask = c.end.ask_favorite; S.history=null; delete S.mods[c.r.recipe_id]; S.home = null; S.fresh = c.save ? c.r.recipe_id : null; }
    catch (e) { c.err = e.message; }
    S.busy = false; if (S.cur === 'A8') render(!!c.err); if (c.err) { const s = $('[data-sc]', app); s.scrollTop = s.scrollHeight; } },
  favYes() { busy(async () => { updateFavoriteState((await api('/api/book', { recipe_id: S.cook.r.recipe_id, action: 'favorite' })).recipes); S.cook.ask = false; render(); toast('찜한 요리에 추가했어요'); }); },
  favNo() { S.cook.ask = false; render(); toast('요리 노트에서 언제든 ☆를 눌러 추가할 수 있어요'); },
  openBook(d) { S.bookTab = d.t; go('B7'); },
  bookTab(d) { S.bookTab = d.t; render(); },
  mark(d) { busy(async () => { updateFavoriteState((await api('/api/book', { recipe_id: d.r, action: d.m })).recipes); render(true); }); },
  scrollCats(d) {
    const row = $('#ingredient-categories', app);
    row.scrollBy({ left: Number(d.dir) * row.clientWidth * .8,
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
  },
  cat(d) { if (S.cat !== d.c) { S.cat = d.c; render(); $('.cats .pill.on', app).focus({ preventScroll: true }); } },
  toggleFridgeView() {
    S.fridgeList = !S.fridgeList;
    render();
    $('#fridge-view-toggle')?.focus({ preventScroll: true });
  },
  editFridgeItem(d, trigger) {
    if (S.sel === d.name) return A.unsel();
    S.sel = d.name; render(true);
    if (trigger?.matches(':focus-visible')) $('#fridge-edit-name')?.focus({ preventScroll: true });
  },
  addPick(d) { if (d.n && itemOf(d.n)) { go('B2'); A.editFridgeItem({ name: d.n }); } else { S.add = d.n; go('B4'); (S.add ? $('#amt') : $('#ing4')).focus(); } },
  pickSug(d) { $('#ing4').value = I18N.t(d.n); renderSug(); $('#amt').focus(); },
  removeItem() { changeItem({ action: 'delete', name: S.sel }, `${josa(S.sel, '을', '를')} 뺐어요`); },
  unsel() {
    const name = S.sel;
    S.sel = null; render(true);
    $$('#fridge-stock .item', app).find(el => el.dataset.name === name)?.focus({ preventScroll: true });
  },
  customize() { S.draftDesign = clone(S.design); S.target = 'ext'; go('B6'); },
  target(d) { S.target = d.t; render(true); },
  color(d) { S.draftDesign[S.target].c = +d.i; applyFridge(S.draftDesign); render(true); },
  pat(d) { S.draftDesign[S.target].p = d.p; applyFridge(S.draftDesign); render(true); },
  logo() { S.draftDesign.logo = !S.draftDesign.logo; render(true); },
  saveDesign() { busy(async () => { S.design = (await api('/api/fridge/design', S.draftDesign)).design; applyFridge(); go('B2'); toast('냉장고 디자인을 저장했어요'); }); },
  logout() { busy(async () => { const user = S.user; applyAccount(await api('/api/logout', {})); if (user && !user.demo) rememberAccount(user); S.authChoice = null; S.chat = []; S.chatThreads = []; S.chatId = null; S.chatBefore = null; S.cook = null; S.mods = {}; go('C1'); toast('로그아웃했어요'); }); },
  hopen() { go('C3'); },
  guideMenu(_data, trigger) { openUsageGuideMenu(trigger); },
  guideClose() { hideUsageGuide(true); },
  guideNext() { advanceUsageGuide(); },
  guidePoint(data) { setUsageGuidePoint(Number(data.i), true); },
  hdel(d) { const l = searches(); l.splice(+d.i, 1); setSearches(l); render(true); },
  hclear() { setSearches([]); render(); toast('검색 기록을 지웠어요'); },
  hsearch(d) { const q = I18N.t(searches()[+d.i].q); go('A1'); $('#q').value = q; $('#q').focus(); },
};
document.addEventListener('click', e => {
  if (!app.contains(e.target)) return;
  const t = e.target.closest('[data-act],[data-go]');
  if (t) {
    if (!t.disabled) t.dataset.act ? A[t.dataset.act](t.dataset, t) : go(t.dataset.go);
  } else if (!e.target.closest('button, a, input, textarea, select, label, summary, dialog, .usage-guide')) {
    advanceUsageGuide();
  }
});
document.addEventListener('submit', e => { if(e.target.dataset.form==='browse'){e.preventDefault();S.browseFilters.q=$('#browse-query').value.trim();loadBrowse();return;} const f = e.target.dataset.form; if (!f) return; e.preventDefault();
  if (f === 'home') ask($('#q').value);
  if (f === 'follow') ask($('#fq').value);
  if (f === 'cook') { const q = $('#cq').value.trim(); if (q && !S.busy) send(S.cook.qa, q, S.cook.r, 'A6'); }
  if (f === 'login') login('/api/login');
  if (f === 'signup') login('/api/signup');
  if (f === 'mealLog') saveMeal();
  if (f === 'cartReceipt') void saveCartReceipt(e.target);
  if (f === 'editItem') changeItem({ action: 'save', name: S.sel, amount: $('#amt').valueAsNumber, unit: $('#unit').value, ...fridgeFieldValues() }, `${S.sel} 정보를 바꿨어요`);
  if (f === 'addItem') {
    const name = I18N.back($('#ing4').value.trim());
    const details = Object.fromEntries(Object.entries(fridgeFieldValues()).filter(([, value]) => value !== null));
    changeItem({ action: 'save', name, amount: $('#amt').valueAsNumber, unit: $('#unit').value, ...details }, `${josa(name, '을', '를')} 냉장고에 넣었어요`);
  }
});
document.addEventListener('input', e => { if(e.target.dataset.setupCuisine){updateSetupCuisine(e.target);return;} if(e.target.id==='setup-custom-minutes'){previewCustomTime();return;} if(e.target.id==='q'||e.target.id==='browse-query'){const clear=e.target.closest('form')?.querySelector('.search-clear');if(clear)clear.hidden=!e.target.value;} const d = e.target.dataset;
  if (d.used) { S.cook.used[d.used].amount = e.target.valueAsNumber || 0; e.target.closest('.use').querySelector('.left').textContent = leftText(d.used); }
  if (d.setupField) {
    S.setupDraft[d.setupField] = e.target.value;
    if (d.setupField === 'name' && e.target.value.trim() && S.setupError) {
      S.setupError = false;
      e.target.removeAttribute('aria-invalid');
      e.target.removeAttribute('aria-describedby');
      $('#setup-name-error')?.remove();
    }
  }
  if (e.target.id === 'ing4') renderSug();
  if (e.target.id === 'fb' && e.target.value.trim() && !S.cook.save) { S.cook.save = true; S.cook.note = e.target.value; const at = e.target.selectionStart; render(true); $('#fb').focus(); $('#fb').setSelectionRange(at, at); } });
document.addEventListener('change', e => {
  if (S.cur === 'B8' && (e.target.id === 'cart-select-all' || e.target.dataset.cartIndex !== undefined)) {
    const index = e.target.dataset.cartIndex;
    if (index === undefined) S.cartSelected = new Set(e.target.checked ? personalRows('shopping').keys() : []);
    else if (e.target.checked) S.cartSelected.add(Number(index));
    else S.cartSelected.delete(Number(index));
    render(true);
    $(index === undefined ? '#cart-select-all' : `[data-cart-index="${index}"]`, app)?.focus({preventScroll:true});
    return;
  }
  if (e.target.id === 'fridge-expiring') {
    S.fridgeExpiring = e.target.checked;
    $('.fridge-list', app).outerHTML = fridgeListMarkup(fridgeShelves());
    $('#fridge-expiring', app).focus({preventScroll: true});
    return;
  }
  if (e.target.id === 'fridge-order') {
    if (!Object.hasOwn(FRIDGE_ORDER, e.target.value)) return;
    S.fridgeOrder = e.target.value;
    $('.fridge-list', app).outerHTML = fridgeListMarkup(fridgeShelves());
    $('#fridge-order', app).focus({preventScroll: true});
    return;
  }
  if(e.target.id==='setup-photo-file'){changeProfilePhoto(e.target.files[0]);return;} if(['browse-cuisine','browse-minutes','browse-difficulty'].includes(e.target.id)){S.browseFilters[e.target.id==='browse-cuisine'?'cuisine':e.target.id==='browse-minutes'?'minutes':'difficulty']=e.target.value;loadBrowse();return;} const n = e.target.dataset.usedunit;
  if (n) { const u = S.cook.used[n]; u.amount = inUnit(u.amount, u.unit, e.target.value); u.unit = e.target.value; if ($('#fb')) S.cook.note = $('#fb').value; render(true); return; }
  if(e.target.dataset.setupCuisine)updateSetupCuisine(e.target); });
document.addEventListener('toggle', e => { if (e.target.classList && e.target.classList.contains('prep') && S.cook) S.cook.prepOpen = e.target.open; }, true);
document.addEventListener('keydown', e => {
  if(e.target.id==='setup-custom-minutes'&&e.key==='Enter'){e.preventDefault();commitCustomTime();return;}
  if (e.key === 'Enter' && !e.isComposing && (e.target.dataset.custom || e.target.dataset.setupField === 'name')) {
    e.preventDefault();
    if (e.target.dataset.custom) editSetup('setup-add', {add:e.target.dataset.custom});
    else if (S.cur === 'C2') A['settings-save']();
    else saveSetup('next');
  }
  const preview = e.target.closest('.pv');
  if ((e.key === 'Enter' || e.key === ' ') && preview) { e.preventDefault(); A.target(preview.dataset); } });

/* 홈에서 아래로 밀면 추천, 추천 맨 위에서 위로 밀면 홈 */
const atTop = () => { const s = $('[data-sc]', app); return !s || s.scrollTop <= 0; };
document.addEventListener('wheel', e => { if (S.cur === 'A1' && e.deltaY > 25) go('A2'); else if (S.cur === 'A2' && e.deltaY < -25 && atTop()) go('A1'); }, { passive: true });
let ty = null;
document.addEventListener('touchstart', e => { ty = atTop() ? e.touches[0].clientY : null; }, { passive: true });
document.addEventListener('touchend', e => { if (ty === null) return; const d = ty - e.changedTouches[0].clientY; if (S.cur === 'A1' && d > 50) go('A2'); else if (S.cur === 'A2' && d < -50) go('A1'); ty = null; });

/* ---------- 시작 ---------- */
const fit = () => {
  document.documentElement.style.setProperty('--app-height', `${window.visualViewport ? visualViewport.height : innerHeight}px`);
  const row = $('#ingredient-categories', app);
  if (row) syncCategoryArrows(row);
};
addEventListener('resize', fit); if (window.visualViewport) visualViewport.addEventListener('resize', fit);
fit(); applyFridge(); render();
const splashReady = new Promise(resolve => setTimeout(resolve, 2000));
Promise.all([splashReady, loadMe().catch(e => toast(e.message))]).then(() => {
  if (S.cur !== 'S0') return;
  const signup = new URLSearchParams(location.search).get('signup') === '1';
  go(S.user ? 'A1' : signup ? 'L2' : 'C1');
});

function updateSetupCuisine(input){
 const key=input.dataset.setupCuisine;if(!S.cuisines.includes(key))return;
 const value=input.value,n=Number(value),valid=value===''||(/^[0-5]$/.test(value)&&Number.isInteger(n));
 input.setCustomValidity(valid?'':I18N.lang==='ko'?'0~5 사이의 정수를 입력해 주세요.':'Enter a whole number from 0 to 5.');
 if(valid){n?S.setupDraft.cuisines[key]=n:delete S.setupDraft.cuisines[key];}
}
function previewCustomTime(){
 const input=$('#setup-custom-minutes');if(!input)return;
 const n=Number(input.value),valid=/^[1-9]\d{0,3}$/.test(input.value)&&n<=1440;
 $('#setup-time-preview')?.remove();const error=$('#setup-time-error');error.hidden=!input.value||valid;error.textContent=I18N.lang==='ko'?'1~1440분 사이의 정수를 입력해 주세요.':'Enter whole minutes from 1 to 1440.';
 if(!valid)return;
 const canonical=`${n}분 이내`,value=SETUP_TIMES[SEG.time.indexOf(canonical)]||canonical;S.setupDraft.time=value;
 const existing=$$('[data-single="time"]',app);existing.forEach(b=>{const on=b.dataset.value===value;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));});
 if(existing.some(b=>b.dataset.value===value))return;
 const wrapper=document.createElement('span');wrapper.id='setup-time-preview';wrapper.className='custom-choice';const chip=document.createElement('button');chip.className='ch on';chip.dataset.act='setup-single';chip.dataset.single='time';chip.dataset.value=value;chip.setAttribute('aria-pressed','true');chip.textContent=I18N.lang==='ko'?value:`${n} min or less`;wrapper.append(chip);const remove=document.createElement('button');remove.className='choice-delete';remove.dataset.act='setup-remove';remove.dataset.remove='time';remove.dataset.value=value;remove.setAttribute('aria-label',`${value} ${I18N.lang==='ko'?'삭제':'remove'}`);remove.innerHTML=svg(P.x,12);wrapper.append(remove);$('#setup-time-options').append(wrapper);
}
function commitCustomTime(){
 const input=$('#setup-custom-minutes');if(!input||!input.value)return true;
 const n=Number(input.value);if(!/^[1-9]\d{0,3}$/.test(input.value)||n>1440){previewCustomTime();return false;}
 const value=`${n}분 이내`;const d=S.setupDraft;d.time_options||=[];
 if(!SEG.time.includes(value)&&!d.time_options.includes(value)){if(d.time_options.length>=20){toast('조리 시간은 20개까지 추가할 수 있어요.');return false;}d.time_options.push(value);}
 d.time=SETUP_TIMES[SEG.time.indexOf(value)]||value;input.value='';return true;
}
document.addEventListener('focusout',e=>{if(e.target.id==='setup-custom-minutes')commitCustomTime();});
async function changeProfilePhoto(file){
 if(!file)return;
 if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>10*1024*1024){toast('10MB 이하 JPG·PNG·WebP 사진을 선택해 주세요.');return;}
 const draft=S.setupDraft,url=URL.createObjectURL(file);S.photoBusy=true;
 try{const image=new Image();image.src=url;await image.decode();if(S.setupDraft!==draft)return;
 const canvas=document.createElement('canvas');canvas.width=canvas.height=128;const c=canvas.getContext('2d');const size=Math.min(image.naturalWidth,image.naturalHeight);c.drawImage(image,(image.naturalWidth-size)/2,(image.naturalHeight-size)/2,size,size,0,0,128,128);
 let value=canvas.toDataURL('image/jpeg',0.75);if(value.length>32000)value=canvas.toDataURL('image/jpeg',0.45);if(value.length>32000)throw Error();draft.avatar=value;if(S.cur==='C2')render(true);
 }catch{toast('사진을 읽지 못했어요. 다른 사진을 선택해 주세요.');}finally{S.photoBusy=false;URL.revokeObjectURL(url);}
}
