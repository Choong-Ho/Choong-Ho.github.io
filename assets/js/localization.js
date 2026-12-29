
(()=>{
 const dictionary=window.PortfolioLocaleData.text;
 const richDictionary=window.PortfolioLocaleData.rich;
 const richNodes=[...document.querySelectorAll('[data-rich-copy]')];
 const nodes=[];const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,{acceptNode(n){return n.parentElement?.closest('script,style,svg,.language-toggle,[data-rich-copy],.integrated-diagram > :not(figcaption),#source-dialog')?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT;}});
 while(walker.nextNode()){const node=walker.currentNode;nodes.push({node,original:node.nodeValue});}
 const attrs=[];for(const el of document.querySelectorAll('*'))for(const name of ['alt','title','aria-label','data-diagram-title'])if(el.hasAttribute(name)&&!el.hasAttribute('data-language-option')&&!el.closest('.integrated-diagram > :not(figcaption),#source-dialog'))attrs.push({el,name,original:el.getAttribute(name)});
 let lang='ko';const selector=document.getElementById('site-language');

 let preservation=null;
 function stopPreserving(){
  const state=preservation;if(!state)return;
  preservation=null;cancelAnimationFrame(state.frame);state.observer?.disconnect();
  for(const {el,properties}of state.settings)for(const {name,value,priority}of properties){
   if(value)el.style.setProperty(name,value,priority);else el.style.removeProperty(name);
  }
 }
 function readingAnchor(){
  const footer=document.getElementById('contact');
  const rect=footer?.getBoundingClientRect();
  if(rect&&rect.bottom>0&&rect.top<innerHeight)return footer;
  const edge=document.querySelector('.site-nav')?.getBoundingClientRect().bottom||0;
  const candidates=[...document.querySelectorAll('[data-rich-copy],h1,h2,h3,h4,p,.arch-figure,.stage')]
   .filter(el=>!el.closest('[hidden],dialog,.site-nav')&&el.getClientRects().length)
   .map(el=>({el,rect:el.getBoundingClientRect()}))
   .filter(({rect})=>rect.bottom>edge&&rect.top<innerHeight);
  candidates.sort((a,b)=>Math.abs(a.rect.top-edge)-Math.abs(b.rect.top-edge));
  return candidates[0]?.el||document.querySelector('main')||document.body;
 }
 function beginPreserving(){
  stopPreserving();
  // Invalidate both active navigation frames and a navigation waiting for fonts/load.
  document.dispatchEvent(new CustomEvent('portfolio:locale-start'));
  const anchor=readingAnchor();
  // No viewport-pinned footer row: language changes preserve the footer artwork anchor.
  const state={anchor,top:anchor.getBoundingClientRect().top,frame:0,settled:false,quiet:0,lastHeight:0,
   settings:[document.documentElement,document.body].map(el=>({el,properties:['overflow-anchor','scroll-behavior'].map(name=>({name,value:el.style.getPropertyValue(name),priority:el.style.getPropertyPriority(name)}))}))};
  preservation=state;
  for(const {el}of state.settings){el.style.setProperty('overflow-anchor','none');el.style.setProperty('scroll-behavior','auto');}
  // Stop native smooth motion too; the content itself remains in normal flow.
  window.scrollTo({top:scrollY,behavior:'instant'});
  state.correct=()=>{
   if(preservation!==state||!state.anchor.isConnected)return;
   const delta=state.anchor.getBoundingClientRect().top-state.top;
   if(delta)window.scrollTo({top:scrollY+delta,behavior:'instant'});
  };
  state.tick=()=>{
   if(preservation!==state)return;
   state.correct();
   const height=document.scrollingElement.scrollHeight;
   state.quiet=height===state.lastHeight?state.quiet+1:0;state.lastHeight=height;
   if(state.settled&&state.quiet>=2){stopPreserving();return;}
   state.frame=requestAnimationFrame(state.tick);
  };
  // Font/image completion and a late layout delivery can occur in different frames.
  if(typeof ResizeObserver==='function'){
   state.observer=new ResizeObserver(()=>{if(preservation===state){state.quiet=0;state.correct();}});
   state.observer.observe(document.body);state.observer.observe(anchor);
  }
  return state;
 }
 function settlePreserving(state){
  if(!state)return;
  state.correct();state.frame=requestAnimationFrame(state.tick);
  // Ratios reserve offscreen and hidden diagram geometry. Settle only connected
  // images the reader can actually see; never eagerly rasterize lazy diagrams.
  const pending=[];
  if(window.PortfolioDiagrams?.pending)pending.push(window.PortfolioDiagrams.pending());
  if(document.fonts)pending.push(document.fonts.ready);
  Promise.allSettled(pending).then(()=>{
   if(preservation===state){state.settled=true;state.quiet=0;state.correct();}
  });
 }
 function releaseForIntent(){stopPreserving();}
 window.addEventListener('wheel',releaseForIntent,{passive:true});
 window.addEventListener('touchmove',releaseForIntent,{passive:true});
 window.addEventListener('pointerdown',event=>{if(!selector.contains(event.target))releaseForIntent();},{passive:true});
 window.addEventListener('keydown',event=>{
  if(event.key==='Tab'||['PageUp','PageDown'].includes(event.key)||(!selector.contains(event.target)&&['ArrowUp','ArrowDown','Home','End',' '].includes(event.key)))releaseForIntent();
 });
 for(const type of ['resize','hashchange','popstate'])window.addEventListener(type,releaseForIntent);
 document.addEventListener('portfolio:navigation-start',releaseForIntent);
 const translate=(s,l)=>{const trimmed=s.trim();const key=trimmed.replace(/\s+/g,' ');if(l!=='en'||!dictionary[key])return s;return s.slice(0,s.indexOf(trimmed))+dictionary[key]+s.slice(s.indexOf(trimmed)+trimmed.length);};
 function setLanguage(value,fromUser=false){
  const state=fromUser?beginPreserving():(stopPreserving(),null);
  lang=value==='en'?'en':'ko';document.documentElement.lang=lang;selector.lang=lang;selector.dataset.language=lang;
  for(const {node,original}of nodes){const next=translate(original,lang);if(node.nodeValue!==next)node.nodeValue=next;}
  for(const el of richNodes){const markup=richDictionary[el.dataset.richCopy]?.[lang];if(markup&&el.innerHTML!==markup)el.innerHTML=markup;}
  for(const {el,name,original}of attrs){const next=translate(original,lang);if(el.getAttribute(name)!==next)el.setAttribute(name,next);}
  for(const button of selector.querySelectorAll('[data-language-option]')){const selected=button.dataset.languageOption===lang;button.setAttribute('aria-checked',String(selected));button.tabIndex=selected?0:-1;}
  window.PortfolioDiagrams?.setLanguage(lang);
  document.title=lang==='en'?'Choong-ho Shin | Senior Software Engineer':'신충호 | 시니어 소프트웨어 엔지니어';
  const meta=document.querySelector('meta[name="description"]');if(meta)meta.content=lang==='en'?'C#/.NET software engineer specializing in WPF clients, shared architecture, data-processing services, and AI integration.':'C#/.NET 기반 WPF 클라이언트·서비스 설계 및 개발, 공통 구조와 AI 서비스 연계 경험을 소개합니다.';
  const copy=document.getElementById('copy-email');if(copy)copy.dataset.copied='false';
  const feedback=document.getElementById('mail-message');if(feedback){feedback.textContent='';feedback.classList.remove('is-error');}
  try{localStorage.setItem('portfolioLanguage',lang)}catch(_){}
  if(fromUser){const url=new URL(location.href);if(lang==='en')url.searchParams.set('lang','en');else url.searchParams.delete('lang');history.replaceState(history.state,'',url.pathname+url.search+url.hash);window.PortfolioAnalytics?.track('language_change',{language:lang});}
  settlePreserving(state);
 }
 window.PortfolioI18n=Object.freeze({current:()=>lang,t:s=>translate(s,lang),set:setLanguage});
 let initial=new URL(location.href).searchParams.get('lang');if(!initial)try{initial=localStorage.getItem('portfolioLanguage')}catch(_){}
 setLanguage(initial==='en'?'en':'ko');
 const options=[...selector.querySelectorAll('[data-language-option]')];
 const choose=button=>{const value=button.dataset.languageOption;if(value!==lang)setLanguage(value,true);};
 options.forEach(button=>button.addEventListener('click',()=>choose(button)));
 selector.addEventListener('keydown',event=>{
  const current=options.indexOf(document.activeElement);if(current<0)return;
  const key=event.key;let next=current;
  if(key==='ArrowRight'||key==='ArrowDown')next=(current+1)%options.length;
  else if(key==='ArrowLeft'||key==='ArrowUp')next=(current+options.length-1)%options.length;
  else if(key==='Home')next=0;else if(key==='End')next=options.length-1;else return;
  event.preventDefault();options[next].focus({preventScroll:true});choose(options[next]);
 });
})();
