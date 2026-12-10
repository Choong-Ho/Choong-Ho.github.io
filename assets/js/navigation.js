
(() => {
  const nav = document.querySelector('.site-nav');
  if (!nav) return;
  const defaultBackLinks=new Map([...document.querySelectorAll('.design-family-head .design-jump')].map(link=>[link,link.getAttribute('href')]));
  function applyDesignOrigin(id,originId){
    const family=document.getElementById(id)?.closest('.design-family');
    const back=family?.querySelector('.design-family-head .design-jump');
    if(back)back.setAttribute('href',originId&&document.getElementById(originId)?'#'+originId:defaultBackLinks.get(back));
  }
  let navigation = 0;
  document.addEventListener('portfolio:locale-start',()=>{navigation++;});
  window.addEventListener('keydown',event=>{if(['Tab','ArrowUp','ArrowDown','PageUp','PageDown','Home','End',' '].includes(event.key))navigation++;});
  const resize = () => {
    const height = `${Math.ceil(nav.getBoundingClientRect().height)}px`;
    if (document.documentElement.style.getPropertyValue('--nav-height') !== height)
      document.documentElement.style.setProperty('--nav-height', height);
  };
  resize();
  if (typeof ResizeObserver === 'function') new ResizeObserver(resize).observe(nav);
  else window.addEventListener('resize', resize, { passive: true });
  async function navigate(id, smooth = true) {
    document.dispatchEvent(new CustomEvent('portfolio:navigation-start'));
    const ticket = ++navigation;
    // Stop an earlier smooth scroll at its current position before choosing a new target.
    window.scrollTo({top:scrollY, behavior:'instant'});
    if (document.fonts) await document.fonts.ready;
    await new Promise(requestAnimationFrame);
    if (ticket !== navigation) return;
    resize();
    window.PortfolioDesign?.activate(id);
    const destination = document.getElementById(id);
    const target=destination?.matches('.design-panel')?destination.closest('.design-project'):destination;
    if (!target) return;
    const focusTarget=target.querySelector('h1,h2,h3,h4')||target;
    const finish=()=>{if(ticket!==navigation)return;focusTarget.setAttribute('tabindex','-1');focusTarget.classList.add('navigation-target');focusTarget.focus({preventScroll:true});};
    const top = Math.min(document.documentElement.scrollHeight - innerHeight, Math.max(0, target.getBoundingClientRect().top + scrollY - nav.getBoundingClientRect().height - 16));
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const from = scrollY;
    const distance = top - from;
    if (!smooth || reduced || Math.abs(distance) < 1) {
      window.scrollTo({top, behavior:'instant'});
      finish();
      return;
    }
    const duration = Math.min(700, 300 + Math.abs(distance) * .02);
    const started = performance.now();
    function frame(now) {
      if (ticket !== navigation) return;
      const t = Math.min(1, Math.max(0, (now - started) / duration));
      const eased = t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      window.scrollTo({top:from + distance * eased, behavior:'instant'});
      if (t < 1) requestAnimationFrame(frame);else finish();
    }
    requestAnimationFrame(frame);
  }
  for (const type of ['wheel','touchstart','pointerdown'])
    window.addEventListener(type, () => { navigation++; }, {passive:true});
  document.addEventListener('click', event => {
    const link = event.target.closest('.site-nav a[href^="#"], a.project-link[href^="#"], a.return-top[href^="#"], a.design-jump[href^="#"]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const hash = link.getAttribute('href');
    let id; try { id = decodeURIComponent(hash.slice(1)); } catch (_) { return; }
    if (!document.getElementById(id)) return;
    event.preventDefault();
    const originId=link.closest('.stage')?.id||null;
    applyDesignOrigin(id,originId);
    if(location.hash!==hash||history.state?.portfolioDesignOrigin!==originId)
      history.pushState({...history.state,portfolioDesignOrigin:originId},'',location.pathname+location.search+hash);
    navigate(id, !link.matches('.project-link'));
  });
  window.addEventListener('popstate',event=>{const id=decodeURIComponent(location.hash.slice(1))||'top';applyDesignOrigin(id,event.state?.portfolioDesignOrigin);navigate(id,false);});
  if (location.hash) {
    const initialTicket=navigation;
    const initial=()=>{if(navigation!==initialTicket)return;const id=decodeURIComponent(location.hash.slice(1));applyDesignOrigin(id,history.state?.portfolioDesignOrigin);navigate(id,false);};
    if (document.readyState === 'complete') initial();
    else window.addEventListener('load', initial, {once:true});
  }
})();
