const $ = (id) => document.getElementById(id);
function fitViewport() { document.documentElement.style.setProperty('--app-height', `${window.visualViewport ? window.visualViewport.height : window.innerHeight}px`); }
window.addEventListener('resize', fitViewport);
if (window.visualViewport) window.visualViewport.addEventListener('resize', fitViewport);
fitViewport();
let busy = false, ready = false, toastTimer;
const scrollDown = () => $('chat-scroll').scrollTop = $('chat-scroll').scrollHeight;
function element(tag, className, text) { const node = document.createElement(tag); node.className = className; if (text !== undefined) node.textContent = text; return node; }
function notify(text) { $('toast').textContent = text; $('toast').hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').hidden = true, 2600); }
function controls() { $('send').disabled = busy || !ready || !$('question').value.trim(); $('reset').disabled = busy; $('question').disabled = busy; document.querySelectorAll('.suggestion,.retry,.choose-recipe').forEach(b => b.disabled = busy || !ready || b.dataset.expired === 'true'); }
async function status() { try { const response = await fetch('/api/status'); const data = await response.json(); ready = data.status === 'ready'; document.querySelector('.status-bar').className = 'status-bar ' + (ready ? 'ready' : data.status === 'error' ? 'error' : ''); $('status').textContent = ready ? `대화할 준비가 됐어요 · 레시피 ${data.recipe_count}개` : data.status === 'error' ? '서버 설정이 필요해요 · 터미널 안내를 확인해 주세요' : '서버를 준비하고 있어요 · 잠시만 기다려 주세요'; controls(); if (!ready && data.status !== 'error') setTimeout(status, 3000); } catch { ready = false; $('status').textContent = '서버에 연결할 수 없어요 · 다시 연결 중'; controls(); setTimeout(status, 5000); } }
async function post(path, data) { const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}); const result = await response.json(); if (!response.ok) throw new Error(result.error || '요청을 처리하지 못했어요.'); return result; }
const ingredientText = r => r.ingredients.map(i => i.amount_raw ? `${i.name} ${i.amount_raw}` : i.name).join(', ');
function recipeMeta(r) {
  const t = r.time && r.time.total_minutes != null ? `${r.time.total_minutes}분` : '시간 정보 없음';
  const s = r.servings || {}, serving = s.min == null ? '인분 정보 없음' : s.max != null && s.max !== s.min ? `${s.min}~${s.max}인분` : `${s.min}인분`;
  return [t, serving, r.difficulty && r.difficulty.normalized].filter(Boolean).join(' · ');
}
function sourceNote(r) {
  const note = element('div', 'source-note', `출처: ${r.source.post_author || r.source.platform}`);
  if (/^https:\/\//.test(r.source.url || '')) { const link = element('a', '', ' 원문 보기'); link.href = r.source.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; note.append(link); }
  return note;
}
function stepList(steps) {
  const list = element('ol', 'recipe-steps');
  steps.forEach(step => list.append(element('li', '', step)));
  return list;
}
function renderAnswer(answer, result) {
  answer.replaceChildren();
  if (result.answer_format === 'choices') {
    answer.append(element('p', 'choice-intro', result.answer));
    result.recipes.forEach(entry => {
      const r = entry.data, card = element('section', 'choice-card');
      card.append(element('strong', 'step-title', `${r.recipe_name} · 후보 ${entry.candidate}`));
      card.append(element('p', 'step-ingredients', '재료: ' + ingredientText(r)));
      card.append(element('p', 'choice-meta', recipeMeta(r)));
      const button = element('button', 'choose-recipe', '이 레시피로 요리하기');
      button.addEventListener('click', () => selectRecipe(answer, result, entry));
      card.append(button); answer.append(card);
    });
  } else if (result.answer_format === 'steps' && Array.isArray(result.step_recipes)) {
    result.step_recipes.forEach(section => {
      const block = element('section', 'step-answer');
      block.append(element('strong', 'step-title', section.title));
      block.append(element('p', 'step-ingredients', '재료: ' + section.ingredients.join(', ')));
      block.append(stepList(section.steps));
      answer.append(block);
    });
  } else { answer.textContent = result.answer; }
}
function expireChoices() {
  document.querySelectorAll('.choose-recipe').forEach(button => {
    button.dataset.expired = 'true'; button.disabled = true; button.textContent = '이전 선택 목록';
  });
}
async function selectRecipe(answer, choiceResult, entry) {
  if (busy || !ready) return;
  busy = true; controls();
  try {
    const result = await post('/api/select', {choice_token:choiceResult.choice_token, candidate:entry.candidate});
    expireChoices();
    renderAnswer(answer, result);
    const turn = answer.closest('.turn');
    turn.querySelectorAll('.evidence,.empty-evidence').forEach(node => node.remove());
    showEvidence(turn, result);
    notify(`후보 ${entry.candidate}을 선택했어요. 다음 질문도 이 레시피로 답해요.`);
  } catch (error) { notify(error.message); }
  finally { busy = false; controls(); scrollDown(); }
}
function showEvidence(turn, result) {
  if (!result.recipes.length) { turn.append(element('div', 'empty-evidence', '참고한 레시피 없음 · 저장 데이터 안내')); return; }
  const choosing = result.answer_format === 'choices';
  const detail = element('details', 'evidence'); detail.append(element('summary', '', choosing ? `검색된 후보 ${result.recipes.length}개 비교` : `✓ 참고한 레시피 ${result.recipes.length}개 보기`));
  const body = element('div', 'evidence-content');
  body.append(element('div', '', `검색 ${result.candidate_count}개 → ${choosing ? '선택 가능한' : '답변에 사용한'} ${result.recipes.length}개`));
  body.append(element('div', '', `제외 재료: ${result.analysis.exclude_ingredients.join(', ') || '없음'}`));
  result.filter_log.forEach(log => body.append(element('div', '', `후보 ${log.candidate}: ${log.excluded.length ? log.excluded.join(', ') + ' 포함으로 제외' : result.recipes.some(r => r.candidate === log.candidate) ? choosing ? '선택 가능' : '선택' : '선택하지 않음'}`)));
  result.recipes.forEach(entry => { const r = entry.data, card = element('div', 'recipe-card'); card.append(element('strong', '', `${r.recipe_name} · 후보 ${entry.candidate}`)); card.append(element('p', '', recipeMeta(r))); card.append(element('p', '', '재료: ' + ingredientText(r))); if (r.recipe_summary) card.append(element('p', '', r.recipe_summary)); if (Array.isArray(r.steps)) card.append(stepList(r.steps.map(step => step.text))); card.append(sourceNote(r)); body.append(card); });
  body.append(element('p', 'source-note', choosing ? 'Supabase에서 조회한 후보입니다. 하나를 선택하면 해당 레시피만 사용합니다.' : '선택한 레시피의 근거입니다. 답변 내용과 함께 확인해 주세요.')); detail.append(body); turn.append(detail);
}
async function sendQuestion(question) {
  if (busy || !ready || !question.trim()) return;
  expireChoices();
  busy = true; $('welcome').hidden = true; $('question').value = ''; $('question').style.height = '';
  const turn = element('article', 'turn'); turn.append(element('p', 'user-message', question)); const label = element('div', 'assistant-label'); label.append(element('span', 'mini-logo', 'm'), element('span', '', 'MATE · 요리 친구')); turn.append(label); const answer = element('div', 'answer pending', '질문을 이해하고 레시피를 찾아보고 있어요'); turn.append(answer); $('messages').append(turn); controls(); scrollDown();
  try { const result = await post('/api/chat', {question}); answer.className = 'answer'; renderAnswer(answer, result); showEvidence(turn, result); }
  catch (error) { answer.className = 'answer answer-error'; answer.textContent = error.message; const retry = element('button', 'retry', '다시 보내기'); retry.addEventListener('click', () => { retry.remove(); sendQuestion(question); }); turn.append(retry); }
  finally { busy = false; controls(); scrollDown(); }
}
$('chat-form').addEventListener('submit', e => { e.preventDefault(); sendQuestion($('question').value.trim()); });
$('question').addEventListener('input', () => { $('question').style.height = 'auto'; $('question').style.height = Math.min($('question').scrollHeight,110) + 'px'; controls(); });
$('question').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendQuestion($('question').value.trim()); } });
document.querySelectorAll('.suggestion').forEach(b => b.addEventListener('click', () => sendQuestion(b.dataset.question)));
document.querySelectorAll('[data-coming]').forEach(b => b.addEventListener('click', () => notify(`${b.dataset.coming} 기능은 준비 중이에요`)));
$('reset').addEventListener('click', async () => { if (busy) return; busy = true; controls(); try { await post('/api/reset', {}); $('messages').replaceChildren(); $('welcome').hidden = false; $('question').value = ''; notify('새 대화를 시작했어요'); } catch (error) { notify(error.message); } finally { busy = false; controls(); } });
status(); controls();
