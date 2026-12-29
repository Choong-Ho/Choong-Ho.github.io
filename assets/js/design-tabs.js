
(()=>{
 const projects=[...document.querySelectorAll('.design-project')];
 function select(project,tab,focus=false){
  for(const b of project.querySelectorAll('.design-tab')){const active=b===tab;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;const panel=document.getElementById(b.getAttribute('aria-controls'));if(panel)panel.hidden=!active;}
  if(focus)tab.focus();
 }
 for(const project of projects){
  const tabs=[...project.querySelectorAll('.design-tab')];
  select(project,tabs[0]);
  tabs.forEach((tab,i)=>{tab.addEventListener('click',()=>select(project,tab));tab.addEventListener('keydown',e=>{let n=i;if(e.key==='ArrowRight')n=(i+1)%tabs.length;else if(e.key==='ArrowLeft')n=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')n=0;else if(e.key==='End')n=tabs.length-1;else return;e.preventDefault();tabs[n].click();tabs[n].focus();});});
 }
 function activate(id){const panel=document.getElementById(id);if(!panel?.matches('.design-panel'))return;const project=panel.closest('.design-project');const tab=project?.querySelector('[aria-controls="'+CSS.escape(id)+'"]');if(tab)select(project,tab);}
 window.PortfolioDesign=Object.freeze({activate});
 function hashView(){activate(decodeURIComponent(location.hash.slice(1)));}
 hashView();window.addEventListener('hashchange',hashView);
})();
