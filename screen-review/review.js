'use strict';
const screens=window.reviewScreens;
const byId=id=>document.getElementById(id);
const make=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text)node.textContent=text;return node;};
const groups=[...new Set(screens.map(screen=>screen.group))];
const storageKey='mateat-screen-review-v1';
let notes={};
try{notes=JSON.parse(localStorage.getItem(storageKey)||'{}')||{};}catch{}
let activeGroup='',active=null,visible=[];
const dialog=byId('viewer');
const observer=new ResizeObserver(entries=>{for(const entry of entries){entry.target.firstElementChild.style.transform='scale('+entry.contentRect.width/390+')';}});
function filter(){
 const query=byId('query').value.trim().toLowerCase();
 visible=screens.filter(screen=>(!activeGroup||screen.group===activeGroup)&&(!byId('flagged').checked||notes[screen.id]?.flagged)&&(!query||(screen.name+' '+screen.group+' '+screen.screen+' '+(notes[screen.id]?.note||'')).toLowerCase().includes(query)));
 for(const button of byId('filters').children)button.setAttribute('aria-pressed',String(button.dataset.group===activeGroup));
 byId('count').textContent=visible.length+'개 화면 / 전체 '+screens.length+'개';
 const gallery=byId('gallery');observer.disconnect();gallery.replaceChildren();
 for(const group of groups){
  const list=visible.filter(screen=>screen.group===group);if(!list.length)continue;
  const section=make('section','group');section.append(make('h2','',group));
  const grid=make('div','grid');
  for(const screen of list){
   const card=make('button','card');card.type='button';card.dataset.screen=screen.id;
   const heading=make('span','card-top');heading.append(make('span','',screen.name));
   if(notes[screen.id]?.flagged)heading.append(make('span','badge','수정 필요'));
   const thumb=make('span','thumb');const frame=make('iframe');frame.src='screens/'+screen.id+'.html';frame.title=screen.name;frame.loading='lazy';frame.tabIndex=-1;frame.setAttribute('aria-hidden','true');frame.setAttribute('sandbox','');thumb.append(frame);
   card.append(heading,thumb);grid.append(card);observer.observe(thumb);card.addEventListener('click',()=>openScreen(screen));
  }
  section.append(grid);gallery.append(section);
 }
 if(!visible.length)gallery.append(make('p','group','조건에 맞는 화면이 없습니다.'));
}
function openScreen(screen){
 active=screen;byId('viewerTitle').textContent=screen.name;
 byId('large').src='screens/'+screen.id+'.html';byId('large').title=screen.name;
 byId('mark').checked=!!notes[screen.id]?.flagged;byId('note').value=notes[screen.id]?.note||'';byId('saveState').textContent='';
 const index=visible.indexOf(screen);byId('previous').disabled=index<=0;byId('next').disabled=index>=visible.length-1;
 if(!dialog.open)dialog.showModal();
}
function save(){
 if(!active)return;
 notes[active.id]={flagged:byId('mark').checked,note:byId('note').value};
 try{localStorage.setItem(storageKey,JSON.stringify(notes));byId('saveState').textContent='이 브라우저에 저장됨';}
 catch{byId('saveState').textContent='브라우저 저장이 제한되어 있습니다. 메모를 내보내세요.';}
}
for(const group of ['',...groups]){
 const button=make('button','',group||'전체');button.dataset.group=group;byId('filters').append(button);
 button.addEventListener('click',()=>{activeGroup=group;filter();});
}
byId('query').addEventListener('input',filter);byId('flagged').addEventListener('change',filter);
byId('mark').addEventListener('change',save);byId('note').addEventListener('input',save);
byId('close').onclick=()=>dialog.close();
byId('previous').onclick=()=>openScreen(visible[visible.indexOf(active)-1]);
byId('next').onclick=()=>openScreen(visible[visible.indexOf(active)+1]);
dialog.addEventListener('close',()=>{filter();byId('gallery').querySelector('[data-screen="'+active.id+'"]')?.focus({preventScroll:true});});
byId('export').onclick=()=>{
 const lines=screens.filter(s=>notes[s.id]?.flagged||notes[s.id]?.note).map(s=>'## '+s.name+(notes[s.id].flagged?' [수정 필요]':'')+'\n\n'+notes[s.id].note);
 const url=URL.createObjectURL(new Blob(['# MATEAT 화면 수정 메모\n\n'+(lines.join('\n\n')||'저장한 메모가 없습니다.')],{type:'text/markdown;charset=utf-8'}));
 const link=make('a');link.href=url;link.download='MATEAT-화면-수정-메모.md';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
byId('refresh').addEventListener('click',()=>{
 if(location.protocol==='file:'){
  location.assign('https://mateat-chatbot.ai.hy.miwork.ai/screen-review');
  return;
 }
 location.reload();
});
byId('version').textContent='앱 기준 버전 '+window.reviewCommit;
filter();
