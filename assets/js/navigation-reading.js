/* Keep the current reading section visible in navigation without changing its layout. */
(()=>{
 const nav=document.querySelector('.site-nav');
 const links=[...nav.querySelectorAll('.navlinks a')];
 const sections=[['about','about'],['projects','projects'],['finance','projects'],['mirero','projects'],['douzone','projects'],['additional-experience','projects'],['architecture','architecture'],['skills','skills'],['contact','contact']].map(([id,key])=>({el:document.getElementById(id),key})).filter(x=>x.el);
 let pending=false;
 function update(){
  pending=false;let current=null;
  const edge=nav.getBoundingClientRect().bottom+32;
  for(const section of sections){if(section.el.getBoundingClientRect().top<=edge)current=section.key;else break;}
  const scroll=document.scrollingElement;
  // A tall footer can begin near the middle of a short tablet viewport.
  // Highlight Contact when it is meaningfully visible, not only at the
  // mathematically exact maximum scroll position (mobile UI chrome and
  // fractional scrolling can prevent that exact value from being reached).
  const footer=document.getElementById('contact');
  const footerRect=footer?.getBoundingClientRect();
  if(footerRect && footerRect.bottom>edge && footerRect.top<=Math.max(edge,innerHeight*.65))current='contact';
  if(scroll.scrollTop+scroll.clientHeight>=scroll.scrollHeight-2)current='contact';
  for(const link of links){if(link.getAttribute('href')==='#'+current)link.setAttribute('aria-current','location');else link.removeAttribute('aria-current');}
 }
 const schedule=()=>{if(!pending){pending=true;requestAnimationFrame(update);}};
 window.addEventListener('scroll',schedule,{passive:true});
 window.addEventListener('resize',schedule);
 window.addEventListener('load',schedule,{once:true});
 update();
})();
