const $ = id => document.getElementById(id);
let checked = false;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function notice(target, kind, text) { target.replaceChildren(el('div', `notice ${kind}`, text)); }

async function post(path, data) {
  const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || '요청을 처리하지 못했어요.');
  return result;
}

$('file').addEventListener('change', async () => {
  const file = $('file').files[0];
  if (!file) return;
  const buffer = await file.arrayBuffer();
  try { $('text').value = new TextDecoder('utf-8', {fatal: true}).decode(buffer); }
  catch { $('text').value = new TextDecoder('euc-kr').decode(buffer); }  // 메모장 ANSI 저장 파일
});

function numberOrNull(id) { const v = $(id).value.trim(); return v === '' ? null : Number(v); }

$('extract').addEventListener('click', async () => {
  const text = $('text').value.trim(), url = $('url').value.trim();
  if (!text || !url) { notice($('source-status'), 'error', '원문과 원문 URL을 모두 입력해 주세요.'); return; }
  $('extract').disabled = true;
  notice($('source-status'), 'info', '추출하고 있어요. 30초 정도 걸릴 수 있어요.');
  try {
    const result = await post('/api/extract', {
      text, url, author: $('author').value, mate: $('mate').checked, published_date: $('published').value,
      likes: numberOrNull('likes'), comments: numberOrNull('comments'),
    });
    $('json').value = JSON.stringify(result.records, null, 2);
    $('step-review').classList.remove('hidden');
    $('source-status').replaceChildren();
    showResult(result.records, result);
    $('step-review').scrollIntoView({behavior: 'smooth'});
  } catch (error) { notice($('source-status'), 'error', error.message); }
  finally { $('extract').disabled = false; }
});

function showResult(records, notes) {
  const problems = Object.entries(notes.problems || {}), fresh = Object.entries(notes.new_ingredients || {});
  checked = problems.length === 0;
  const box = $('notes'); box.replaceChildren();
  if (problems.length) box.append(el('div', 'notice error', '고칠 부분\n' + problems.map(([n, list]) => `${n}번째 레시피: ${list.join(' / ')}`).join('\n')));
  else box.append(el('div', 'notice ok', `형식 검사 통과 · 레시피 ${records.length}개. 내용이 원문과 맞는지 확인한 뒤 내려받으세요.`));
  if (fresh.length) box.append(el('div', 'notice warn', 'DB에 없는 재료명입니다. 기존 표기(예: 달걀→계란)와 다르면 normalized_name을 고쳐 주세요.\n' + fresh.map(([n, list]) => `${n}번째 레시피: ${list.join(', ')}`).join('\n')));
  renderPreview(records);
  $('download').disabled = $('copy').disabled = !checked;
  $('review-status').replaceChildren();
}

function renderPreview(records) {
  const preview = $('preview'); preview.replaceChildren();
  records.forEach((r, i) => {
    if (!r || typeof r !== 'object') return;
    const card = el('div', 'card');
    card.append(el('h3', '', `${i + 1}. ${r.recipe_name || '(요리명 없음)'}`));
    if (Array.isArray(r.aliases) && r.aliases.length) card.append(el('p', '', '별칭: ' + r.aliases.join(', ')));
    const time = r.time && r.time.total_minutes != null ? `${r.time.total_minutes}분` : '시간 정보 없음';
    const s = r.servings || {}, serving = s.min == null ? '인분 정보 없음' : s.max != null && s.max !== s.min ? `${s.min}~${s.max}인분` : `${s.min}인분`;
    card.append(el('p', '', `${time} · ${serving}`));
    if (Array.isArray(r.ingredients)) card.append(el('p', '', '재료: ' + r.ingredients.map(x => `${x.name}${x.amount_raw ? ' ' + x.amount_raw : ''}${x.component ? ` (${x.component})` : ''}`).join(', ')));
    if (Array.isArray(r.substitutions) && r.substitutions.length) card.append(el('p', '', '대체: ' + r.substitutions.map(x => `${x.original_ingredient}→${(x.substitutes || []).join('/')}`).join(', ')));
    if (Array.isArray(r.steps)) { const ol = el('ol'); r.steps.forEach(step => ol.append(el('li', '', step.text))); card.append(ol); }
    preview.append(card);
  });
}

function parsedJson() {
  const records = JSON.parse($('json').value);
  if (!Array.isArray(records) || !records.length) throw new Error('JSON은 레시피 배열이어야 합니다.');
  return records;
}

$('json').addEventListener('input', () => { checked = false; $('download').disabled = $('copy').disabled = true; });

$('check').addEventListener('click', async () => {
  let records;
  try { records = parsedJson(); } catch (error) { notice($('review-status'), 'error', 'JSON 문법 오류: ' + error.message); return; }
  $('check').disabled = true;
  try { showResult(records, await post('/api/check', {records})); }
  catch (error) { notice($('review-status'), 'error', error.message); }
  finally { $('check').disabled = false; }
});

function fileName(records) {
  const match = (records[0].source && records[0].source.url || '').match(/blog\.naver\.com\/([^/?#]+)\/(\d+)/);
  return match ? `recipe_${match[1]}_${match[2]}.json` : `recipe_${Date.now()}.json`;
}

$('download').addEventListener('click', () => {
  const records = parsedJson();
  const link = el('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(records, null, 2) + '\n'], {type: 'application/json'}));
  link.download = fileName(records);
  document.body.append(link); link.click(); link.remove();
  notice($('review-status'), 'ok', `${link.download} 파일을 DB 관리자에게 보내 주세요. 내려받기가 안 되면 'JSON 복사'로 내용을 보내도 됩니다.`);
});

$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('json').value); notice($('review-status'), 'ok', 'JSON을 복사했어요. 메신저에 붙여 넣어 DB 관리자에게 보내 주세요.'); }
  catch { $('json').select(); notice($('review-status'), 'warn', '자동 복사가 막혀 있어요. 선택된 JSON을 Ctrl+C로 복사해 주세요.'); }
});
