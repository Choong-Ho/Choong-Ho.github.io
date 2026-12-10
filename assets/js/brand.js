
(()=>{
  'use strict';
  const brand=document.querySelector('.site-nav .brand-symbol');
  const navLinks=document.querySelector('.site-nav .navlinks');
  const responsibility=document.getElementById('responsibility-line');
  const headingAccent=document.querySelector('.footer-copy h2 .footer-head-line:last-child');

  if(headingAccent){
    document.querySelector('.footer-copy').style.setProperty(
      '--iv-responsibility-accent',getComputedStyle(headingAccent).color);
  }
  if(responsibility){
    const sentences={
      ko:'맡은 역할에는 <span class="responsibility-word">책임</span>을 다합니다.',
      en:'and take <span class="responsibility-word">responsibility</span> for the work entrusted to me.'
    };
    let shown=null;
    const sync=()=>{
      const language=document.documentElement.lang==='en'?'en':'ko';
      // Avoid re-render on unrelated observer events; the original i18n
      // replaces text nodes but not this internal emphasized markup.
      if(shown===language && responsibility.innerHTML===sentences[language])return;
      responsibility.innerHTML=sentences[language];
      shown=language;
    };
    new MutationObserver(sync).observe(document.documentElement,
      {attributes:true,attributeFilter:['lang']});
    sync();
  }
  if(!brand || !navLinks)return;
  let scheduled=false;
  function update(){
    scheduled=false;
    const active=[...navLinks.querySelectorAll('a[aria-current="location"]')].length>0;
    brand.dataset.contextActive=String(active);
    if(active)brand.removeAttribute('aria-current');
    else brand.setAttribute('aria-current','location');
  }
  const schedule=()=>{
    if(!scheduled){scheduled=true;requestAnimationFrame(update);}
  };
  new MutationObserver(schedule).observe(navLinks,{
    subtree:true,attributes:true,attributeFilter:['aria-current']
  });
  window.addEventListener('scroll',schedule,{passive:true});
  window.addEventListener('resize',schedule,{passive:true});
  window.addEventListener('popstate',schedule);
  // Original scroll-state controller manages selected nav items; this follows
  // that single source of truth instead of inventing a second scroll model.
  schedule();
})();
