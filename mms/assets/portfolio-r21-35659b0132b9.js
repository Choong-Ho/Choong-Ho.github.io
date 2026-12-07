'use strict';
(() => {
  const byId = id => document.getElementById(id);
  const host = byId('wasm-host');
  let frame = null;
  let activeCard = null;
  let codeEditor = null;
  let codeAbort = null;
  let codeGeneration = 0;
  let editorLibrary = null;
  let architecture = null;
  let returnFocus = null;
  let selectedSource = null;
  let editorTextArea = null;
  let architectureRequest = null;
  let inspectionGeneration = 0;
  let webIndexLoaded = false;
  let webIndexLoading = false;
  const inspector = byId('architectureInspector');

  function loadEditorLibrary() {
    if (!editorLibrary) {
      editorLibrary = new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = './assets/codemirror.js';
        script.onload = resolve;
        script.onerror = () => { script.remove(); editorLibrary = null; reject(new Error('코드 편집기를 불러오지 못했습니다.')); };
        document.head.append(script);
      });
    }
    return editorLibrary;
  }

  function releaseEditor() {
    ++codeGeneration;
    codeAbort?.abort();
    codeAbort = null;
    if (codeEditor) {
      codeEditor.setValue('');
      codeEditor.clearHistory();
      codeEditor.toTextArea();
      codeEditor = null;
      editorTextArea?.remove();
      editorTextArea = null;
    }
    selectedSource = null;
    activeCard = null;
    byId('inspectEditor').replaceChildren();
  }

  async function showCode(container, path, mode, line = null) {
    releaseEditor();
    const generation = codeGeneration;
    const controller = new AbortController();
    codeAbort = controller;
    container.textContent = '코드 불러오는 중…';
    try {
      const [, response] = await Promise.all([loadEditorLibrary(), fetch(path, {signal:controller.signal})]);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const source = await response.text();
      if (generation !== codeGeneration) return;
      container.replaceChildren();
      editorTextArea = document.createElement('textarea');
      editorTextArea.value = source;
      container.append(editorTextArea);
      codeEditor = CodeMirror.fromTextArea(editorTextArea, {mode, readOnly:true, lineNumbers:true, tabSize:4, indentUnit:4, foldGutter:true, gutters:['CodeMirror-linenumbers','CodeMirror-foldgutter'], viewportMargin:12, undoDepth:0});
      codeEditor.setSize('100%', Math.min(520, Math.max(220, codeEditor.lineCount()*23+16)));
      selectedSource = path;
      if (line !== null) {
        codeEditor.addLineClass(line-1,'background','inspect-line');
        codeEditor.scrollIntoView({line:line-1,ch:0},55);
      }
      requestAnimationFrame(() => codeEditor?.refresh());
    } catch (error) {
      if (generation === codeGeneration && error.name !== 'AbortError') container.textContent = `코드 로딩 실패: ${error.message}`;
    }
  }

  // Only the active same-origin lab can request its height or document scroll position.
  window.addEventListener('message', event => {
    if (!frame || event.origin !== location.origin || event.source !== frame.contentWindow) return;
    const data = event.data;
    if (data?.type === 'mms-lab-shell-ready') {
      frame.dataset.ready = 'true';
      byId('wasm-state').textContent = '실행 중 · 미리보기 계산 중';
    } else if (data?.type === 'mms-lab-preview-state') {
      const labels = {pending:'실행 중 · 미리보기 계산 중', ready:'실행 중 · 분석 준비 완료',
        empty:'실행 중 · 검색 결과 없음', failed:'실행 중 · 미리보기 계산 실패',
        report:'실행 중 · Report 페이지'};
      if (Object.hasOwn(labels,data.state)) {
        frame.dataset.ready = 'true';
        frame.dataset.previewState = data.state;
        byId('wasm-state').textContent = labels[data.state];
      }
    } else if (data?.type === 'mms-lab-load-error') {
      byId('wasm-state').textContent='실행 파일 로드 실패 · 다시 시작 필요';
    } else if (data?.type === 'mms-lab-size' && Number.isFinite(data.height) && data.height > 0 && data.height < 20000) {
      const height = `${Math.ceil(data.height) + 4}px`;
      if (host.style.height !== height) host.style.height = height;
    } else if (data?.type === 'mms-lab-scroll' && Number.isFinite(data.top) && data.top >= 0 && data.top <= host.offsetHeight) {
      window.scrollTo({top: window.scrollY + frame.getBoundingClientRect().top + data.top, behavior: 'instant'});
    } else if (data?.type === 'mms-lab-reveal' && Number.isFinite(data.top) && Number.isFinite(data.bottom) && data.top >= -2 && data.bottom >= data.top && data.bottom <= host.offsetHeight + 4) {
      // The ChildWindow is centered inside a full-document iframe, not the visible browser viewport.
      // Reveal its actual content rectangle without changing the iframe or its analysis state.
      const rect = frame.getBoundingClientRect();
      const top = rect.top + data.top - 44;
      const bottom = rect.top + data.bottom + 12;
      if (top < 0 || bottom > window.innerHeight) {
        const shift = bottom - top >= window.innerHeight ? top : (top + bottom - window.innerHeight) / 2;
        window.scrollTo({top: Math.max(0, window.scrollY + shift), behavior: 'instant'});
      }
    }
  });

  function startLab() {
    if (frame) return;
    byId('wasm-stop').hidden=false;
    if (!['https:','http:'].includes(location.protocol)) {
      host.innerHTML='<p class="wasm-notice">WebAssembly 및 외부 소스는 HTTP/HTTPS로 제공되어야 합니다. 이 HTML은 배포용 폴더의 index.html이며 단독 파일 실행은 지원하지 않습니다.</p>';
      byId('wasm-state').textContent='HTTP/HTTPS 필요';
      return;
    }
    host.style.height='';
    frame=document.createElement('iframe');
    frame.title='실제 C#·XAML 계측 분석 클라이언트';
    frame.src='./wasm-r21-35659b0132b9/';
    const currentFrame = frame;
    frame.addEventListener('load', () => {
      if (frame !== currentFrame) return;
      if (currentFrame.dataset.ready!=='true') byId('wasm-state').textContent='실행 문서 로드 · 런타임 초기화';
      // 로딩 완료 신호는 실제 시연 문서에서 전달하며 iframe의 수명과 함께 정리한다.
    }, {once:true});
    host.replaceChildren(frame);
    byId('wasm-state').textContent='런타임 로딩 중';
    byId('wasm-stop').hidden=false;
  }

  let stopping = null;
  function removeLabFrame(completed) {
    if (frame) { const oldFrame = frame; frame = null; oldFrame.remove(); }
    host.style.height='';
    host.replaceChildren();
    const p=document.createElement('p');p.className='wasm-notice';p.textContent='시연 세션이 종료되었습니다. 다시 시작 버튼을 눌러 실행할 수 있습니다.';host.append(p);
    byId('wasm-state').textContent=completed===true?'세션 종료 · 작업 정리 완료':completed===false?'세션 종료 · 런타임 제거':'세션 종료';
    byId('wasm-stop').hidden=true;
  }

  function stopLab() {
    if (stopping) return stopping;
    const current=frame;
    if (!current || current.dataset.ready!=='true') {
      removeLabFrame(null);
      return Promise.resolve();
    }
    byId('wasm-state').textContent='세션 종료 · 작업 정리 중';
    byId('wasm-stop').disabled=true;
    byId('wasm-restart').disabled=true;
    stopping = new Promise(resolve=>{
      let timeout;
      const finish=completed=>{
        clearTimeout(timeout);
        window.removeEventListener('message',onStop);
        if (frame===current) removeLabFrame(completed);
        resolve();
      };
      const onStop=event=>{
        if(event.origin===location.origin && event.source===current.contentWindow &&
           event.data?.type==='mms-lab-stopped') finish(event.data.completed===true);
      };
      window.addEventListener('message',onStop);
      // Browser removal is a fallback, not a successful managed drain.
      timeout=setTimeout(()=>finish(false),15000);
      current.contentWindow.postMessage({type:'mms-lab-stop'},location.origin);
    }).finally(()=>{
      stopping=null;
      byId('wasm-stop').disabled=false;
      byId('wasm-restart').disabled=false;
    });
    return stopping;
  }

  function navigate(request) {
    const anchor = request === 'desktop' ? 'wpf-reference' : ['wpf-reference','web-source-list'].includes(request) ? request : null;
    const id = anchor ? 'assemblies' : ['preview','lab'].includes(request) ? 'lab-page' : document.querySelector(`[data-page="${CSS.escape(request)}"]`) ? request : 'contribution';
    ++inspectionGeneration;
    releaseEditor();
    for (const card of document.querySelectorAll('.code-file[open]')) card.open=false;
    if (inspector.open) closeInspector(false);
    // Keep one explicitly opened lab session across section navigation.
    // The user can release it at any time; pagehide also releases it.
    for (const page of document.querySelectorAll('[data-page]')) page.hidden = page.dataset.page !== id;
    for (const link of document.querySelectorAll('[data-nav]')) link.setAttribute('aria-current',link.dataset.nav===id?'page':'false');
    const group=document.querySelector('.side-nav [aria-current="page"]')?.closest('.nav-group');
    for (const other of document.querySelectorAll('.nav-group')) other.open=other===group;
    const hash = '#'+(anchor || id);
    if (location.hash !== hash) history.replaceState(null,'',hash);
    window.scrollTo(0,0);
    if (anchor) {
      const target=byId(anchor);
      if (anchor==='web-source-list') target.open=true;
      target.scrollIntoView({block:'start'});
    }
    if (id==='lab-page') startLab();
  }

  async function inspect(element) {
    const generation = ++inspectionGeneration;
    returnFocus=element;
    if (!architecture) {
      if (!architectureRequest) {
        architectureRequest = fetch('./assets/architecture.json').then(response => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return response.json();
        }).finally(() => { architectureRequest = null; });
      }
      try { architecture = await architectureRequest; }
      catch(error){console.error('Architecture source:',error);return;}
    }
    if (generation !== inspectionGeneration) return;
    const info=architecture[element.dataset.inspect];
    if (!info) return;
    for(const card of document.querySelectorAll('.code-file[open]')) if(!card.contains(element))card.open=false;
    releaseEditor();
    byId('inspectType').textContent=info.type;
    byId('inspectTitle').textContent=info.title;
    byId('inspectSourceLabel').textContent=info.source==='web'?'웹 시연 · 실제 C# / XAML 코드':'Windows WPF · 재구성 참고 코드';
    byId('inspectDesc').textContent=info.desc;
    byId('inspectRefs').replaceChildren();
    for(const id of ['inspectCodeTools','inspectEditor','inspectSourceLabel']) byId(id).hidden=!info.refs.length;
    byId('inspectEmpty').hidden=!!info.refs.length;
    if(!inspector.open) inspector.showModal();
    const buttons=info.refs.map(ref=>{
      const b=document.createElement('button');b.type='button';b.textContent=ref.file+' · L'+ref.line;
      const small=document.createElement('small');small.textContent=ref.anchor;b.append(small);
      b.onclick=()=>{for(const other of byId('inspectRefs').querySelectorAll('button'))other.setAttribute('aria-pressed',String(other===b));byId('inspectLocation').textContent=ref.file+' · L'+ref.line;showCode(byId('inspectEditor'),'./assets/code/'+(info.source==='web'?'web71':'wpf62')+'/'+ref.file,/\.(xaml|csproj|html)$/.test(ref.file)?'application/xml':'text/x-csharp',ref.line);};
      byId('inspectRefs').append(b);return b;
    });
    buttons[0]?.click();byId('inspectClose').focus();
  }

  async function copy() {
    if(!codeEditor) return;
    const value=codeEditor.getValue();
    try{await navigator.clipboard.writeText(value);}catch{const a=document.createElement('textarea');a.value=value;(inspector.open?inspector:document.body).append(a);a.select();document.execCommand('copy');a.remove();}
  }

  function editorAction(action,button) {
    if(!codeEditor) return;
    if(action==='wrap'){codeEditor.setOption('lineWrapping',!codeEditor.getOption('lineWrapping'));button.setAttribute('aria-pressed',String(codeEditor.getOption('lineWrapping')));}
    else if(action==='fold')codeEditor.execCommand('foldAll');
    else if(action==='unfold')codeEditor.execCommand('unfoldAll');
    else if(action==='copy')copy();
  }

  document.addEventListener('toggle', async event=>{
    const card=event.target;
    if(card.matches('.code-file')){
      if(!card.open){if(activeCard===card)releaseEditor();return;}
      for(const other of document.querySelectorAll('.code-file[open]'))if(other!==card)other.open=false;
      const target=card.querySelector('.editor-host');
      const pending=showCode(target,target.dataset.source,target.dataset.mode);activeCard=card;await pending;
    }
    if(card.id==='web-source-list'&&card.open&&!webIndexLoaded&&!webIndexLoading){
      webIndexLoading=true;
      try{
        const [res, reviewRes, projectRes]=await Promise.all([fetch('./assets/web-sources.json'),fetch('./assets/code-reviews.json'),fetch('./assets/assembly-projects.json')]);
        if(!res.ok||!reviewRes.ok||!projectRes.ok)throw new Error('소스 구조를 불러오지 못했습니다.');
        const files=await res.json(),reviews=await reviewRes.json(),projects=await projectRes.json();
        const frag=document.createDocumentFragment(),nodes=new Map();
        function folder(path){
          if(nodes.has(path))return nodes.get(path);
          const parts=path.split('/'),parent=parts.length===1?frag:folder(parts.slice(0,-1).join('/'));
          const d=document.createElement('details');d.className=parts.length===1?'project-node':'folder-node';d.open=parts.length===1&&path==='Demo.Web.Controls';
          const s=document.createElement('summary');s.textContent=parts[parts.length-1];d.append(s);const body=document.createElement('div');body.className='tree-children';d.append(body);parent.append(d);nodes.set(path,body);return body;
        }
        for(const file of files){
          const parts=file.split('/'),parent=folder(parts.slice(0,-1).join('/'));
          const d=document.createElement('details');d.className='code-file';const s=document.createElement('summary');s.textContent=parts.at(-1);if(reviews[file]){const tag=document.createElement('span');tag.className='review-tag';tag.textContent='리뷰';s.append(tag);}
          const h=document.createElement('div');h.className='editor-host';h.dataset.source='./assets/code/web71/'+file;h.dataset.mode=/\.(xaml|csproj|html)$/.test(file)?'application/xml':'text/x-csharp';
          const tools=document.createElement('div');tools.className='code-tools';
          for(const [action,label] of [['copy','복사'],['wrap','줄 바꿈'],['fold','모두 접기'],['unfold','모두 펼치기']]){const b=document.createElement('button');b.dataset.editorAction=action;b.textContent=label;tools.append(b);}
          d.append(s);
          if(reviews[file]){const review=document.createElement('div');review.className='source-review';const title=document.createElement('strong');title.textContent=reviews[file].title;const p=document.createElement('p');p.textContent=reviews[file].description;const button=document.createElement('button');button.dataset.inspect=reviews[file].inspect;button.textContent='관련 코드 리뷰 위치';review.append(title,p,button);d.append(review);}
          d.append(tools,h);parent.append(d);
        }
        byId('web-code-files').replaceChildren(frag);
        const filter=byId('source-filter'),reviewOnly=byId('source-review-only');
        let beforeFilter=null;
        function applyFilter(){
          const q=filter.value.trim().toLowerCase(), filtering=!!q||reviewOnly.checked;
          const folders=[...byId('web-code-files').querySelectorAll('.project-node,.folder-node')];
          if(filtering&&beforeFilter===null)beforeFilter=new Map(folders.map(folder=>[folder,folder.open]));
          let visible=0;
          for(const file of byId('web-code-files').querySelectorAll('.code-file')){
            const path=file.querySelector('.editor-host').dataset.source;
            const match=path.toLowerCase().includes(q)&&(!reviewOnly.checked||!!file.querySelector('.source-review'));
            if(!match&&file.open)file.open=false;
            file.hidden=!match;if(match)visible++;
          }
          for(const folder of folders.reverse()){
            folder.hidden=![...folder.querySelectorAll('.code-file')].some(file=>!file.hidden);
            if(filtering&&!folder.hidden)folder.open=true;
            else if(!filtering&&beforeFilter!==null)folder.open=beforeFilter.get(folder)??false;
          }
          // Restoring a collapsed folder must also release an editor in a
          // descendant that can no longer be seen or interacted with.
          for(const card of byId('web-code-files').querySelectorAll('.code-file[open]')){
            if(card.hidden||card.parentElement.closest('details:not([open]),[hidden]')){
              if(activeCard===card)releaseEditor();
              card.open=false;
            }
          }
          if(!filtering)beforeFilter=null;
          byId('source-count').textContent=visible+' / '+files.length+'개';
        }
        filter.addEventListener('input',applyFilter);reviewOnly.addEventListener('change',applyFilter);
        applyFilter();
        webIndexLoaded=true;
      }catch(e){byId('web-code-files').textContent=e.message;}finally{webIndexLoading=false;}
    }
  },true);

  document.addEventListener('click',event=>{
    const link=event.target.closest('[data-nav]');if(link){event.preventDefault();navigate(link.dataset.nav);return;}
    const node=event.target.closest('[data-inspect]');if(node){inspect(node);return;}
    const action=event.target.closest('[data-editor-action]');if(action){editorAction(action.dataset.editorAction,action);return;}
    const h=event.target.closest('[data-hierarchy]');if(h){for(const other of document.querySelectorAll('[data-hierarchy]'))other.setAttribute('aria-pressed',String(other===h));for(const figure of document.querySelectorAll('.hierarchy-switch .typed-figure'))figure.hidden=figure.dataset.graph!==h.dataset.hierarchy;}
  });
  document.addEventListener('keydown',event=>{const node=event.target.closest('[data-inspect]');if(node&&(event.key==='Enter'||event.key===' ')){event.preventDefault();inspect(node);}});
  for(const group of document.querySelectorAll('.nav-group'))group.querySelector('summary').addEventListener('click',()=>{if(!group.open)for(const other of document.querySelectorAll('.nav-group'))if(other!==group)other.open=false;});
  for(const el of document.querySelectorAll('.graph-edge,.edge-caption')){const toggle=active=>{for(const m of document.querySelectorAll(`[data-inspect="${el.dataset.inspect}"]`))m.classList.toggle('relation-highlight',active);};el.addEventListener('mouseenter',()=>toggle(true));el.addEventListener('mouseleave',()=>toggle(false));el.addEventListener('focus',()=>toggle(true));el.addEventListener('blur',()=>toggle(false));}
  function closeInspector(restoreFocus = true) {
    ++inspectionGeneration;
    releaseEditor();
    const focus = returnFocus;
    returnFocus = null;
    if (inspector.open) inspector.close();
    // Restore focus as part of closing the dialog, not when a later network
    // request completes. A user may already be typing in the source filter.
    if (restoreFocus && focus?.isConnected && !focus.closest('[hidden]') &&
        !focus.parentElement.closest('details:not([open])') && focus.getClientRects().length) {
      focus.focus({preventScroll:true});
      const card=focus.closest('.code-file');
      if (card?.open) {
        const target=card.querySelector('.editor-host');
        showCode(target,target.dataset.source,target.dataset.mode);
        activeCard=card;
      }
    }
  }
  byId('inspectClose').onclick=()=>closeInspector();
  inspector.addEventListener('cancel',event=>{event.preventDefault();closeInspector();});
  for(const [id,action] of [['inspectWrap','wrap'],['inspectFold','fold'],['inspectUnfold','unfold'],['inspectCopy','copy']])byId(id).onclick=()=>editorAction(action,byId(id));
  byId('open-web-source')?.addEventListener('click', event=>{event.preventDefault();navigate('web-source-list');});
  byId('wasm-restart').onclick=async()=>{await stopLab();startLab();};
  window.addEventListener('pageshow',event=>{if(event.persisted && !byId('lab-page').hidden) startLab();});
  byId('wasm-stop').onclick=stopLab;
  window.addEventListener('hashchange',()=>navigate(location.hash.slice(1)));
  window.addEventListener('pagehide',()=>{removeLabFrame(null);releaseEditor();});
  navigate(location.hash.slice(1)||'contribution');
})();
