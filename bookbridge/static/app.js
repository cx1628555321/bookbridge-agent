'use strict';
const $ = id => document.getElementById(id);
const labels = {queued:'排队中',running:'翻译中',paused:'已暂停',failed:'需要处理',cancelled:'已取消',completed:'译稿已生成',completed_with_warnings:'有待核对项'};
let inputMode = 'paste', activeId = null, currentJob = null, chunkIndex = 0, editing = false, chunkSignature = '', eventCursor = 0, allEvents = [], generation = 0, busy = false, selectedFile = null;
let disconnected = false;
const pageSize = 80;
function notice(message) { $('notice').textContent = message; $('notice').hidden = !message; }
async function api(path, options = {}) {
  const response = await fetch(path, {cache:'no-store', ...options});
  if (!response.ok) { let body; try { body = await response.json(); } catch { body = {}; } const error=new Error(typeof body.detail === 'string' ? body.detail : `请求失败（${response.status}）`);error.status=response.status;throw error; }
  return response.status === 204 ? null : response.json();
}
function jsonOptions(method, body) { return {method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}; }
function glossary() {
  const result = {};
  for (const line of $('glossary').value.split('\n').filter(x => x.trim())) {
    const at = line.indexOf('=');
    if (at < 1 || !line.slice(at+1).trim()) throw new Error('术语表格式：每行“原文 = 译文”。');
    const key = line.slice(0,at).trim();
    if (Object.hasOwn(result,key)) throw new Error(`术语重复：${key}`);
    Object.defineProperty(result,key,{value:line.slice(at+1).trim(),enumerable:true,configurable:true});
  }
  return result;
}
function payload() { return {title:$('title').value.trim() || '未命名译稿', text:$('source').value, target:$('target').value, style:$('style').value, chunk_chars:Number($('chunk-size').value), glossary:glossary()}; }
function setMode(mode) {
  inputMode = mode;
  for (const name of ['paste','upload']) { $(`${name}-panel`).hidden = name !== mode; $(`${name}-tab`).classList.toggle('active',name===mode); $(`${name}-tab`).setAttribute('aria-pressed',String(name===mode)); }
  $('preview-button').hidden = mode === 'upload'; $('preview-result').hidden = true;
}
$('paste-tab').onclick = () => setMode('paste'); $('upload-tab').onclick = () => setMode('upload');
$('source').oninput = () => { $('char-count').textContent = `${Array.from($('source').value).length.toLocaleString()} 字`; $('preview-result').hidden = true; };
function chooseFile(file) { selectedFile = file || null; $('file-label').textContent = file ? `${file.name} · ${(file.size/1024).toFixed(1)} KiB` : '选择或拖入一本电子书'; if (file && !$('title').value.trim()) $('title').value = file.name.replace(/\.(txt|text)$/i,'').slice(0,120); }
$('file').onchange = () => chooseFile($('file').files[0]);
for (const type of ['dragenter','dragover']) $('drop-zone').addEventListener(type,e=>{e.preventDefault();$('drop-zone').classList.add('drag');});
for (const type of ['dragleave','drop']) $('drop-zone').addEventListener(type,e=>{e.preventDefault();$('drop-zone').classList.remove('drag');});
$('drop-zone').addEventListener('drop',e=>chooseFile(e.dataTransfer.files[0]));
$('preview-button').onclick = async () => { try { notice(''); const p=payload(); if (!p.text.trim()) throw new Error('请先粘贴中文原文。'); const r=await api('/api/preview',jsonOptions('POST',p)); $('preview-result').textContent=`原文 ${r.source_chars.toLocaleString()} 字，将安排 ${r.chunks} 个片段。${r.headings.length ? '识别章节：'+r.headings.slice(0,8).join(' / ') : '按段落与句子边界切分。'}`; $('preview-result').hidden=false; } catch(e) { notice(e.message); } };
$('create-form').onsubmit = async e => {
  e.preventDefault(); if (busy) return; busy=true; $('start-button').disabled=true;
  try {
    notice(''); let job;
    if (inputMode==='upload') { if (!selectedFile) throw new Error('请先选择 TXT 文件。'); if (selectedFile.size>8*1024*1024) throw new Error('文件超过 8 MiB。'); const p=payload(), data=new FormData(); data.set('file',selectedFile); for(const key of ['title','target','style','chunk_chars']) data.set(key,p[key]); data.set('glossary',JSON.stringify(p.glossary)); job=await api('/api/uploads',{method:'POST',body:data}); }
    else { const p=payload(); if (!p.text.trim()) throw new Error('请先粘贴中文原文。'); job=await api('/api/jobs',jsonOptions('POST',p)); }
    openJob(job.id); await refreshHistory();
  } catch(e) { notice(e.message); } finally { busy=false; $('start-button').disabled=false; }
};
function newJob() { if(editing&&!confirm('校订尚未保存，确定离开？')) return; generation++;activeId=null;currentJob=null;editing=false;try{localStorage.removeItem('bookbridge-job');}catch{}$('create-view').hidden=false;$('job-view').hidden=true;$('breadcrumb').textContent='新建译稿';notice('');refreshHistory().catch(()=>{}); }
$('new-job').onclick = newJob;
async function refreshHistory() {
  const {jobs}=await api('/api/jobs');$('job-count').textContent=jobs.length;$('history').replaceChildren();
  if(!jobs.length){const p=document.createElement('p');p.className='history-empty';p.textContent='你的下一本译稿，从这里开始。';$('history').append(p);}
  for(const job of jobs){const b=document.createElement('button');b.className='history-item'+(job.id===activeId?' selected':'');const n=document.createElement('span');n.className='history-name';n.textContent=job.title;const meta=document.createElement('span');meta.className='history-meta';const status=document.createElement('span');status.textContent=labels[job.status]||job.status;const progress=document.createElement('span');progress.textContent=`${job.done} / ${job.total}`;meta.append(status,progress);b.append(n,meta);b.onclick=()=>{if(editing&&!confirm('校订尚未保存，确定离开？'))return;openJob(job.id);};$('history').append(b);}
}
function openJob(id) { generation++;activeId=id;currentJob=null;chunkIndex=0;editing=false;chunkSignature='';eventCursor=0;allEvents=[];try{localStorage.setItem('bookbridge-job',id);}catch{}$('create-view').hidden=true;$('job-view').hidden=false;$('translation-editor').hidden=true;$('edit-actions').hidden=true;$('translation-output').hidden=false;notice('');refreshJob().catch(e=>notice(e.message));refreshHistory().catch(()=>{}); }
function controlButton(label, action) { const b=document.createElement('button');b.type='button';b.className='button secondary small';b.textContent=label;b.onclick=async()=>{b.disabled=true;try{await api(`/api/jobs/${activeId}/${action}`,{method:'POST'});await refreshJob();await refreshHistory();}catch(e){notice(e.message);b.disabled=false;}};return b; }
function renderJob(job) {
  currentJob=job;$('job-title').textContent=job.title;$('breadcrumb').textContent=job.title;$('job-meta').textContent=`中文 → ${job.target==='en'?'English':'日本語'} · ${job.source_chars.toLocaleString()} 字原文 · ${job.chunk_chars} 字 / 段`;
  $('job-status').textContent=labels[job.status]||job.status;$('job-status').className='status-tag'+(['failed','completed_with_warnings'].includes(job.status)?' warning':'');
  const percent=job.total?Math.floor(job.done/job.total*100):0;$('progress').value=percent;$('progress-label').textContent=`${percent}% · ${job.done} / ${job.total} 段`;$('progress-text').textContent=job.pause_requested&&job.status==='running'?'正在完成当前片段，随后暂停':job.cancel_requested&&job.status==='running'?'正在完成当前片段，随后取消':job.warnings?`${job.warnings} 个片段有待核对项`:'进度自动保存在服务端';
  const u=job.usage;$('job-usage').textContent=`模型调用 ${u.calls} 次 · 已记录输入 ${(u.prompt_tokens??0).toLocaleString()} / 输出 ${(u.completion_tokens??0).toLocaleString()} tokens${u.unknown_usage_calls?' · '+u.unknown_usage_calls+' 次用量未知':''}`;
  $('job-updated').textContent='更新于 '+new Date(job.updated_at).toLocaleString('zh-CN');$('job-error').textContent=job.error||'';$('job-error').hidden=!job.error;
  $('job-controls').replaceChildren();if(['queued','running'].includes(job.status)){$('job-controls').append(controlButton('暂停','pause'),controlButton('取消任务','cancel'));}if(['paused','failed'].includes(job.status)){$('job-controls').append(controlButton(job.status==='failed'?'重试未完成片段':'继续翻译','resume'),controlButton('取消任务','cancel'));}
  $('chunk-count').textContent=`${job.total} 段`;renderChunks(job);$('translation-language').textContent=job.target==='en'?'English':'日本語';
  for(const format of ['txt','bilingual','json','calls'])$(`export-${format}`).href=`/api/jobs/${job.id}/export?format=${format}`;
  $('delete-job').hidden=['running','queued'].includes(job.status);
}
function renderChunks(job) {
  const nav=$('chunks');nav.replaceChildren();const page=Math.floor(chunkIndex/pageSize),start=page*pageSize;
  for(const c of job.chunks.slice(start,start+pageSize)){const b=document.createElement('button');b.className='chunk-item'+(c.idx===chunkIndex?' selected':'');b.type='button';const icon=document.createElement('span');icon.className='chunk-icon';icon.textContent=c.status==='done'?'✓':c.status==='needs_review'?'!':c.status==='failed'?'×':'·';const label=document.createElement('span');label.className='chunk-label';label.textContent=c.heading||`片段 ${String(c.idx+1).padStart(2,'0')}`;b.title=label.textContent;b.append(icon,label);b.onclick=()=>{if(editing&&!confirm('校订尚未保存，确定离开？'))return;editing=false;chunkIndex=c.idx;chunkSignature='';renderChunks(job);loadChunk().catch(e=>notice(e.message));};nav.append(b);}
  if(job.total>pageSize){const bar=document.createElement('div');bar.className='chunk-page-nav';const prev=document.createElement('button'),next=document.createElement('button');prev.textContent='上一页';next.textContent='下一页';for(const b of [prev,next]){b.type='button';b.className='button secondary small';}prev.disabled=page===0;next.disabled=start+pageSize>=job.total;prev.onclick=()=>selectPage(Math.max(0,start-pageSize));next.onclick=()=>selectPage(start+pageSize);bar.append(prev,next);nav.append(bar);}
}
function selectPage(idx){if(editing&&!confirm('校订尚未保存，确定离开？'))return;editing=false;chunkIndex=idx;chunkSignature='';renderChunks(currentJob);loadChunk().catch(e=>notice(e.message));}
async function loadChunk() {
  if(!activeId||!currentJob||editing)return;const id=activeId,idx=chunkIndex,gen=generation;const c=await api(`/api/jobs/${id}/chunks/${idx}`);if(gen!==generation||id!==activeId||idx!==chunkIndex||editing)return;
  $('chunk-heading').textContent=c.heading||`片段 ${idx+1}`;$('chunk-detail').textContent=`原文位置 ${c.start+1}–${c.end} · ${c.attempts} 次生成${c.edited?' · 用户已校订':''}`;$('source-output').textContent=c.source;$('translation-output').textContent=c.translation||'片段完成后，译文会出现在这里。';$('translation-output').classList.toggle('empty-translation',!c.translation);$('translation-output').hidden=false;$('translation-editor').hidden=true;$('edit-actions').hidden=true;
  $('issues').textContent=c.issues.map(i=>i.message).join('；');$('issues').hidden=!c.issues.length;$('edit-button').hidden=!c.translation||['queued','running'].includes(currentJob.status);$('translation-editor').value=c.translation;
  const summary=currentJob.chunks[idx];chunkSignature=summary?JSON.stringify(summary):'';
}
async function refreshJob() {
  if(!activeId)return;const id=activeId,gen=generation;const job=await api(`/api/jobs/${id}`);if(gen!==generation||id!==activeId)return;renderJob(job);
  const signature=JSON.stringify(job.chunks[chunkIndex]);if(!editing&&signature!==chunkSignature)await loadChunk();
  const result=await api(`/api/jobs/${id}/events?after=${eventCursor}`);if(gen!==generation||id!==activeId)return;for(const event of result.events){eventCursor=event.id;allEvents.push(event);}allEvents=allEvents.slice(-25);$('events').replaceChildren();for(const event of [...allEvents].reverse()){const li=document.createElement('li'),time=document.createElement('time'),message=document.createElement('span');time.dateTime=event.at;time.textContent=new Date(event.at).toLocaleTimeString('zh-CN',{hour12:false});message.textContent=event.message;li.append(time,message);$('events').append(li);}
}
$('edit-button').onclick=()=>{editing=true;$('translation-output').hidden=true;$('translation-editor').hidden=false;$('edit-actions').hidden=false;$('edit-button').hidden=true;$('translation-editor').focus();};
$('discard-edit').onclick=()=>{editing=false;chunkSignature='';loadChunk().catch(e=>notice(e.message));};
$('save-edit').onclick=async()=>{const id=activeId,idx=chunkIndex;$('save-edit').disabled=true;try{await api(`/api/jobs/${id}/chunks/${idx}`,jsonOptions('PATCH',{translation:$('translation-editor').value}));editing=false;chunkSignature='';notice('');await refreshJob();}catch(e){notice(e.message);}finally{$('save-edit').disabled=false;}};
$('delete-job').onclick=async()=>{if(!confirm('删除任务会同时删除原文、译文和调用记录，确定删除？'))return;try{await api(`/api/jobs/${activeId}`,{method:'DELETE'});editing=false;newJob();}catch(e){notice(e.message);}};
async function health(){try{const h=await api('/api/health');$('model-status').textContent=h.model.ready?'本地模型已就绪':'模型尚未就绪 · 可先建立任务';$('model-status').classList.toggle('ready',h.model.ready);}catch{$('model-status').textContent='连接中断，正在重连…';$('model-status').classList.remove('ready');}}
let ticks=0;
async function poll(){try{if(activeId)await refreshJob();if(ticks%4===0)await refreshHistory();if(ticks%7===0)await health();ticks++;if(disconnected){disconnected=false;notice('');}}catch(e){if(e.status===404&&activeId){editing=false;newJob();notice('该任务已不存在，可以新建译稿。');}else{disconnected=true;notice('连接暂时中断，将自动重连。'+e.message);}}finally{setTimeout(poll,1500);}}
window.addEventListener('beforeunload',e=>{if(editing){e.preventDefault();e.returnValue='';}});
try{const saved=localStorage.getItem('bookbridge-job');if(saved)openJob(saved);}catch{}
health();poll();
