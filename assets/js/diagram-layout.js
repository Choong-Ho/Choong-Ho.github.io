(()=>{
'use strict';let serial=0;
// Mermaid ELK adapter: pass the existing source spacing settings through to ELK.
// ELK calculates all positions and edge paths; no rendered geometry is replaced.
const configureOriginalSttElk=(graph,data)=>{
  const cfg=data.type==='classDiagram'||data.type==='class'?data.config.class:data.config.flowchart;
  const ns=Math.max(12,Math.min(60,Number(cfg?.nodeSpacing)||24));
  const rs=Math.max(24,Math.min(90,Number(cfg?.rankSpacing)||40));
  function configure(g,root=false){
    if(!g.children?.length)return;
    const opts=g.layoutOptions??(g.layoutOptions={});
    if(!root){
      const labels=(g.labels||[]).filter(x=>x&&typeof x==='object');g.labels=labels;
      const titleHeight=labels.length?Math.max(...labels.map(x=>Number(x.height)||0)):0;
      opts['elk.padding']='[top='+Math.ceil(Math.max(18,titleHeight+17))+',left=14,bottom=14,right=14]';
    }
    opts['elk.spacing.nodeNode']=String(ns);
    opts['elk.layered.spacing.nodeNodeBetweenLayers']=String(rs);
    opts['elk.spacing.edgeNode']='12';
    opts['elk.layered.spacing.edgeNodeBetweenLayers']='14';
    opts['elk.layered.spacing.edgeEdgeBetweenLayers']='9';
    opts['elk.spacing.labelNode']='9';
    g.children.forEach(c=>configure(c));
  }
  configure(graph,true);
  // Use ELK's polyline routing for grouped resolver/converter inheritance, so adjacent classes do not acquire tiny U-turns.
  if((data.type==='class'||data.type==='classDiagram')&&data.nodes.some(x=>x.id==='JsonConverter')&&data.nodes.some(x=>x.id==='Converter')){
    const route=g=>{if(g.children?.length){g.layoutOptions['elk.edgeRouting']='POLYLINE';g.layoutOptions['elk.layered.nodePlacement.favorStraightEdges']='true';g.children.forEach(route)}};
    route(graph);
    for(const e of graph.edges||[])if(e.sources[0]==='JsonConverter'&&e.targets[0]==='Converter')(e.layoutOptions??={})['elk.layered.priority.shortness']='20';
  }
  // Prefer direct request paths over reciprocal notification paths.
  if(data.type.startsWith('flowchart')){
    for(const e of graph.edges||[]){
      const opposite=(graph.edges||[]).find(x=>x!==e&&x.sources[0]===e.targets[0]&&x.targets[0]===e.sources[0]);
      if(!opposite)continue;
      const opts=e.layoutOptions??(e.layoutOptions={});
      opts['elk.layered.priority.shortness']='10';
      const original=data.edges.find(x=>x.id===e.id), reverse=data.edges.find(x=>x.id===opposite.id);
      if(original?.pattern==='normal'&&reverse?.pattern==='dotted'){opts['elk.layered.priority.direction']='100';graph.layoutOptions['elk.layered.cycleBreaking.strategy']='GREEDY';}
    }
  }
};
window.configurePortfolioElk=(graph,data)=>{
  if(data.nodes.some(x=>x.id==='STTManager'||x.id==='M')&&data.nodes.some(x=>x.id==='RebindNote')&&data.nodes.some(x=>x.id==='S'))return configureOriginalSttElk(graph,data);
  const cfg=data.type==='classDiagram'||data.type==='class'?data.config.class:data.config.flowchart;
  const ns=Math.max(12,Math.min(60,Number(cfg?.nodeSpacing)||24));
  const rs=Math.max(24,Math.min(90,Number(cfg?.rankSpacing)||40));
  function configure(g,root=false){
    if(!g.children?.length)return;
    const opts=g.layoutOptions??(g.layoutOptions={});
    if(!root){
      const labels=(g.labels||[]).filter(x=>x&&typeof x==='object');g.labels=labels;
      const titleHeight=labels.length?Math.max(...labels.map(x=>Number(x.height)||0),Number(g.labelData?.height)||0):0;
      opts['elk.padding']='[top='+Math.ceil(Math.max(28,titleHeight+24))+',left=18,bottom=18,right=18]';
    }
    opts['elk.spacing.nodeNode']=String(ns);
    opts['elk.layered.spacing.nodeNodeBetweenLayers']=String(rs);
    opts['elk.spacing.edgeNode']='12';
    opts['elk.layered.spacing.edgeNodeBetweenLayers']='14';
    opts['elk.layered.spacing.edgeEdgeBetweenLayers']='9';
    opts['elk.spacing.labelNode']='12';
    if(g.id==='Overview'){opts['elk.direction']='RIGHT';opts['elk.padding']='[top=4,left=4,bottom=4,right=4]';}
    g.children.forEach(c=>configure(c));
  }
  configure(graph,true);
  // Use ELK's polyline routing for grouped resolver/converter inheritance, so adjacent classes do not acquire tiny U-turns.
  if((data.type==='class'||data.type==='classDiagram')&&data.nodes.some(x=>x.id==='JsonConverter')&&data.nodes.some(x=>x.id==='Converter')){
    const route=g=>{if(g.children?.length){g.layoutOptions['elk.edgeRouting']='POLYLINE';g.layoutOptions['elk.layered.nodePlacement.favorStraightEdges']='true';g.children.forEach(route)}};
    route(graph);
    for(const e of graph.edges||[])if(e.sources[0]==='JsonConverter'&&e.targets[0]==='Converter')(e.layoutOptions??={})['elk.layered.priority.shortness']='20';
  }
  // Prefer direct request paths over reciprocal notification paths.
  if(data.type.startsWith('flowchart')){
    for(const e of graph.edges||[]){
      const opposite=(graph.edges||[]).find(x=>x!==e&&x.sources[0]===e.targets[0]&&x.targets[0]===e.sources[0]);
      if(!opposite)continue;
      const opts=e.layoutOptions??(e.layoutOptions={});
      opts['elk.layered.priority.shortness']='10';
      const original=data.edges.find(x=>x.id===e.id), reverse=data.edges.find(x=>x.id===opposite.id);
      if(original?.pattern==='normal'&&reverse?.pattern==='dotted'){opts['elk.layered.priority.direction']='100';graph.layoutOptions['elk.layered.cycleBreaking.strategy']='GREEDY';}
    }
  }
};
// Reuse ELK's compound-node geometry and edge sections to place the original title in a clear part of its header.
window.finishPortfolioElk=(graph)=>{
  const nodes=new Map(),groups=[];
  function visit(g,x=0,y=0,parent=null){const ax=x+(g.x||0),ay=y+(g.y||0);nodes.set(g.id,{g,x:ax,y:ay,parent});if(g.children?.length){if(parent)groups.push(nodes.get(g.id));for(const c of g.children)visit(c,ax,ay,g.id)}}
  visit(graph);
  function ancestors(id){let a=[];while(id&&nodes.has(id)){a.push(id);id=nodes.get(id).parent}return a}
  const segments=[];
  for(const e of graph.edges||[]){if(e.thickness==='invisible'||e.pattern==='invisible'||e.type==='arrow_open'&&e.stroke==='invisible'||e.stroke==='invisible')continue;const a=ancestors(e.sources[0]),b=ancestors(e.targets[0]);const p=nodes.get(a.find(x=>b.includes(x))||'root');if(!p)continue;for(const z of e.sections||[]){const pts=[z.startPoint,...(z.bendPoints||[]),z.endPoint];for(let i=1;i<pts.length;i++)segments.push([pts[i-1].x+p.x,pts[i-1].y+p.y,pts[i].x+p.x,pts[i].y+p.y])}}
  for(const {g,x,y} of groups){if(!g.label?.trim()||!g.labels?.length)continue;const l=g.labels[0],w=Number(l.width)||0,h=Number(l.height)||22;if(w<1||g.width<w+8)continue;const y0=y+5,y1=y+Math.max(28,h+13);const blocks=[];for(const [ax,ay,bx,by] of segments){if(Math.max(ay,by)<y0||Math.min(ay,by)>y1)continue;const t0=by===ay?0:Math.max(0,Math.min(1,(y0-ay)/(by-ay))),t1=by===ay?1:Math.max(0,Math.min(1,(y1-ay)/(by-ay)));const xx=[ax+(bx-ax)*t0,ax+(bx-ax)*t1];blocks.push([Math.min(...xx)-6-x,Math.max(...xx)+6-x])}const center=(g.width-w)/2;const candidates=[center,10,g.width-w-10,...blocks.flatMap(([a,b])=>[a-w-4,b+4])].filter(a=>a>=8&&a+w<=g.width-8);const score=a=>blocks.reduce((n,[u,v])=>n+Math.max(0,Math.min(a+w,v)-Math.max(a,u)),0)*1000+Math.abs(a-center);candidates.sort((a,b)=>score(a)-score(b));if(candidates.length)g.portfolioTitleX=candidates[0];}
  // A global explanation has no technical edges. Keep an already-top annotation group aligned with the left of the diagram.
  for(const g of graph.children||[]){if(g.id!=='Overview')continue;const other=(graph.children||[]).filter(c=>c!==g);if(other.length&&other.every(c=>c.y>=g.y+g.height-2))g.x=Math.min(g.x,...other.map(c=>c.x));}
};

// Layout-only orientation hints. Preserve Mermaid's logical relationship and arrow markers.
let layoutReversals=new Set();
window.preparePortfolioElk=graph=>{const changed=new Set();for(const e of graph.edges||[]){if(!layoutReversals.has(e.sources[0]+'>'+e.targets[0]))continue;[e.sources,e.targets]=[e.targets,e.sources];changed.add(e.id);}return changed;};
window.restorePortfolioElk=(graph,changed)=>{for(const e of graph.edges||[]){if(!changed.has(e.id))continue;[e.sources,e.targets]=[e.targets,e.sources];for(const s of e.sections||[]){[s.startPoint,s.endPoint]=[s.endPoint,s.startPoint];s.bendPoints?.reverse();}}};
// Native-label arrangement: use measured Mermaid output, never redraw its graph.
function arrangeNativeLabels(markup,notesLeft=false,compactStt=false){
  const host=document.createElement('div');host.style.cssText='position:fixed;left:-30000px;top:0;visibility:hidden;pointer-events:none;overflow:visible;';host.innerHTML=markup;document.body.append(host);
  try{
    const svg=host.querySelector('svg');if(!svg)return markup;
    const logicalSvgId=function logicalSvgId(id,rootId){
  const value=String(id??'');
  const prefix=rootId?`${rootId}-`:'';
  return prefix&&value.startsWith(prefix)?value.slice(prefix.length):value;
};
    const logicalId=e=>logicalSvgId(e.id,svg.id);
    // Mermaid class connectors are spaced in SVG user units. Default strokeWidth-scaled markers exceed that clearance.
    for(const marker of svg.querySelectorAll('marker.class')) marker.setAttribute('markerUnits','userSpaceOnUse');
    const vb=svg.viewBox.baseVal;svg.style.width=vb.width+'px';svg.style.height=vb.height+'px';svg.style.maxWidth='none';
    const box=e=>{const b=e.getBoundingClientRect();return {x:b.left,y:b.top,w:b.width,h:b.height,r:b.right,b:b.bottom}};
    const overlap=(a,b,p=0)=>Math.min(a.r+p,b.r)-Math.max(a.x-p,b.x)>0&&Math.min(a.b+p,b.b)-Math.max(a.y-p,b.y)>0;
    const rect=(x,y,w,h)=>({x,y,w,h,r:x+w,b:y+h});
    const union=arr=>{if(!arr.length)return null;const x=Math.min(...arr.map(a=>a.x)),y=Math.min(...arr.map(a=>a.y)),r=Math.max(...arr.map(a=>a.r)),b=Math.max(...arr.map(a=>a.b));return rect(x,y,r-x,b-y)};
    const move=(el,dx,dy)=>{if(Math.abs(dx)<.1&&Math.abs(dy)<.1)return;const inv=el.parentElement.getScreenCTM().inverse();const a=new DOMPoint(0,0).matrixTransform(inv),b=new DOMPoint(dx,dy).matrixTransform(inv);el.setAttribute('transform',`translate(${b.x-a.x},${b.y-a.y}) ${el.getAttribute('transform')||''}`);};
    const nodes=[...svg.querySelectorAll('g.node')].filter(e=>!e.closest('g.node g.node'));
    const visible=e=>{const s=getComputedStyle(e);return s.display!=='none'&&s.opacity!=='0'&&!(s.fill==='none'&&s.stroke==='none')};
    const labelText=e=>(e.querySelector('.nodeLabel')?.textContent||e.textContent||'').trim();
    const legend=e=>e.classList.contains('portfolioLegend')||(!e.classList.contains('portfolioNote')&&/^(범례|Legend)(?=\s|[A-Z가-힣]|$)/.test(labelText(e)));
    const general=e=>e.classList.contains('portfolioNote')||e.classList.contains('portfolioLegend')||/^(설계 설명|Design notes|범례|Legend)(?=\s|[A-Z가-힣]|$)/.test(labelText(e));
    const allNotes=nodes.filter(e=>e.classList.contains('portfolioNote')||e.classList.contains('portfolioLegend')||/^note\d+$/.test(logicalId(e)));
    for(const n of allNotes){const isLegend=legend(n);n.classList.add(isLegend?'portfolioLegend':'portfolioNote');for(const t of n.querySelectorAll('foreignObject div, foreignObject span, foreignObject p')){t.style.setProperty('text-align','left','important');t.style.setProperty('color','#243C52','important');}for(const t of n.querySelectorAll('.basic.label-container path,.basic.label-container rect,rect.basic.label-container,polygon.basic.label-container,path.basic.label-container')){if(getComputedStyle(t).fill!=='none'&&t.getAttribute('fill')!=='none')t.style.setProperty('fill',isLegend?'#F7E8EE':'#FFF4D4','important');if(getComputedStyle(t).stroke!=='none')t.style.setProperty('stroke',isLegend?'#9C657B':'#B99B50','important');}}
    const notes=allNotes.filter(n=>!/^note\d+$/.test(logicalId(n))||/^(설계 설명|Design notes|범례|Legend)/.test(labelText(n))),technical=nodes.filter(n=>!notes.includes(n));
    const paths=[...svg.querySelectorAll('path.flowchart-link,path.relation')].filter(e=>!e.classList.contains('edge-thickness-invisible')&&getComputedStyle(e).stroke!=='none'&&parseFloat(getComputedStyle(e).strokeWidth)>0);
    if(compactStt){
      const edge=paths.find(p=>/^L_M_View_/.test(logicalId(p))),m=technical.find(n=>/^flowchart-M-/.test(logicalId(n)));
      if(edge&&m){const b=box(m),ctm=edge.getScreenCTM(),inv=ctm.inverse(),end=edge.getPointAtLength(edge.getTotalLength()).matrixTransform(ctm);const x=b.r,y=b.y+b.h*.25;const pt=(x,y)=>{const q=new DOMPoint(x,y).matrixTransform(inv);return `${q.x},${q.y}`};edge.setAttribute('d',`M${pt(x,y)} L${pt(end.x,y)} L${pt(end.x,end.y)}`);}
    }
    // Align connectors to actual painted shapes rather than rectangular layout proxies.
    const named=new Map(nodes.map(n=>[logicalId(n).replace(/^(flowchart-|classId-)/,'').replace(/-\d+$/,''),n]));
    for(const g of svg.querySelectorAll('g.cluster[id]')) named.set(logicalId(g),g);
    const names=[...named.keys()].sort((a,b)=>b.length-a.length),shapeCache=new Map();
    function shapes(n){if(!shapeCache.has(n)){const els=n.classList.contains('cluster')?[n.querySelector(':scope > rect')]:[...n.querySelectorAll('.label-container path,.label-container rect,.label-container polygon,.label-container circle,.label-container ellipse,path.label-container,rect.label-container,polygon.label-container,circle.label-container,ellipse.label-container')];shapeCache.set(n,els.filter(e=>e&&typeof e.isPointInFill==='function'&&e.getAttribute('fill')!=='none'&&getComputedStyle(e).fill!=='none'&&getComputedStyle(e).fill!=='transparent').map(e=>({e,inv:e.getScreenCTM().inverse()})));}return shapeCache.get(n);}
    const inShape=(n,x,y)=>shapes(n).some(({e,inv})=>e.isPointInFill(new DOMPoint(x,y).matrixTransform(inv)));
    function markerReach(p,start){const a=p.getAttribute(start?'marker-start':'marker-end');const marker=a&&svg.querySelector('#'+CSS.escape(a.match(/#([^)]*)/)?.[1]||''));if(!marker)return 0;const b=marker.querySelector('path,circle,polygon')?.getBBox();if(!b)return 0;const vb=marker.viewBox.baseVal;const scale=vb.width?Math.min(marker.markerWidth.baseVal.value/vb.width,marker.markerHeight.baseVal.value/vb.height):1;const unit=marker.getAttribute('markerUnits')==='strokeWidth'?parseFloat(getComputedStyle(p).strokeWidth)||1:1;return (start?marker.refX.baseVal.value-b.x:b.x+b.width-marker.refX.baseVal.value)*scale*unit;}
    function terminals(p){const id=logicalId(p),pre=id.startsWith('L_')?'L_':id.startsWith('id_')?'id_':null;if(!pre)return [];const rem=id.slice(pre.length);for(const a of names){if(!rem.startsWith(a+'_'))continue;for(const b of names){if(rem.slice(a.length+1).startsWith(b+'_'))return [named.get(a),named.get(b)];}}return [];}
    function adjustTerminal(p,n,start){if(!n||!shapes(n).length)return;const m=p.getScreenCTM(),inv=m.inverse(),len=p.getTotalLength();if(len<2)return;const end=p.getPointAtLength(start?0:len).matrixTransform(m),near=p.getPointAtLength(start?Math.min(2,len):Math.max(0,len-2)).matrixTransform(m);const norm=Math.hypot(near.x-end.x,near.y-end.y);if(norm<.01)return;const ux=(near.x-end.x)/norm,uy=(near.y-end.y)/norm;const unit=Math.hypot(m.a,m.b),reach=markerReach(p,start)*unit;
      const at=t=>inShape(n,end.x+ux*t,end.y+uy*t);let candidates=[];for(let t=-48;t<48;t+=1){if(at(t)&&!at(t+1)){let a=t,b=t+1;for(let i=0;i<10;i++){const mid=(a+b)/2;if(at(mid))a=mid;else b=mid;}candidates.push((a+b)/2);}}if(!candidates.length)return;const boundary=candidates.sort((a,b)=>Math.abs(a+reach)-Math.abs(b+reach))[0];const delta=boundary+reach;if(Math.abs(delta)<.7||Math.abs(delta)>40||delta>len*.45)return;
      const q=new DOMPoint(end.x+ux*delta,end.y+uy*delta).matrixTransform(inv),d=p.getAttribute('d');const pair=`${q.x.toFixed(3)},${q.y.toFixed(3)}`;if(start)p.setAttribute('d',d.replace(/^M\s*[-+\d.eE]+[ ,]+[-+\d.eE]+/,`M${pair}`));else p.setAttribute('d',d.replace(/[-+\d.eE]+[ ,]+[-+\d.eE]+\s*$/,pair));p.dataset.portfolioTerminalFix=(p.dataset.portfolioTerminalFix||'')+(start?'S':'E');
    }
    for(const p of paths){const [a,b]=terminals(p);adjustTerminal(p,a,true);adjustTerminal(p,b,false);}
    function samplePath(p){const m=p.getScreenCTM(),len=p.getTotalLength(),n=Math.max(2,Math.min(700,Math.ceil(len/5)));let a;const segs=[];for(let i=0;i<=n;i++){const q=p.getPointAtLength(len*i/n),b=new DOMPoint(q.x,q.y).matrixTransform(m);if(a)segs.push([a.x,a.y,b.x,b.y]);a=b;}return segs;}
    const pathSegments=new Map(paths.map(p=>[p,samplePath(p)]));
    // Reduce only real, collision-free detours in native linear paths. Never move nodes, labels or endpoints.
    const pathObstacles=technical.map(box),labelObstacles=[...svg.querySelectorAll('g.edgeLabel,g.cluster-label')].filter(e=>e.textContent.trim()).map(e=>({e,b:box(e)}));
    function crossing(a,b){const orient=(x,y,u,v,p,q)=>(u-x)*(q-y)-(v-y)*(p-x);const [x,y,u,v]=a,[p,q,r,t]=b;const eps=.01;if(Math.max(x,u)+eps<Math.min(p,r)||Math.max(p,r)+eps<Math.min(x,u)||Math.max(y,v)+eps<Math.min(q,t)||Math.max(q,t)+eps<Math.min(y,v))return false;return orient(x,y,u,v,p,q)*orient(x,y,u,v,r,t)<=eps&&orient(p,q,r,t,x,y)*orient(p,q,r,t,u,v)<=eps;}
    function length(a,b){return Math.hypot(a.x-b.x,a.y-b.y);}
    function segments(pts){return pts.slice(1).map((b,i)=>[pts[i].x,pts[i].y,b.x,b.y]);}
    for(const p of paths){if(!p.classList.contains('flowchart-link')||/^L_M_View_/.test(logicalId(p))&&compactStt)continue;const raw=p.getAttribute('d')||'';if(!/^M[-.0-9]+,[-.0-9]+(?:L[-.0-9]+,[-.0-9]+)+$/.test(raw))continue;const matrix=p.getScreenCTM(),inverse=matrix.inverse();let pts=[...raw.matchAll(/[ML]([-.0-9]+),([-.0-9]+)/g)].map(m=>new DOMPoint(+m[1],+m[2]).matrixTransform(matrix));if(pts.length<6)continue;
      const labels=labelObstacles.filter(z=>logicalSvgId(z.e.querySelector('[data-id]')?.getAttribute('data-id'),svg.id)!==logicalId(p)).map(z=>z.b);const own=labelObstacles.find(z=>logicalSvgId(z.e.querySelector('[data-id]')?.getAttribute('data-id'),svg.id)===logicalId(p))?.b;const other=[...pathSegments].filter(([q])=>q!==p).flatMap(([,v])=>v);let best=null;
      for(let i=1;i<pts.length-3;i++)for(let j=i+3;j<pts.length-1;j++){const a=pts[i],b=pts[j];const old=pts.slice(i,j+1);const oldLen=old.slice(1).reduce((v,q,k)=>v+length(old[k],q),0);const direct= Math.abs(a.x-b.x)+Math.abs(a.y-b.y);if(oldLen-direct<28||oldLen<direct*1.20)continue;for(const elbow of [new DOMPoint(a.x,b.y),new DOMPoint(b.x,a.y)]){const candidate=[a,elbow,b].filter((q,k,arr)=>k===0||length(q,arr[k-1])>.2);const seg=segments(candidate);if(!seg.length||seg.some(z=>pathObstacles.some(o=>intersects(z,o,3))||labels.some(o=>intersects(z,o,2))||other.some(e=>crossing(z,e))))continue;if(own&&segments(old).some(z=>intersects(z,own,8))&&!seg.some(z=>intersects(z,own,8)))continue;const saving=oldLen-direct;if(!best||saving>best.saving)best={i,j,candidate,saving};}}
      if(best){pts=[...pts.slice(0,best.i),...best.candidate,...pts.slice(best.j+1)];p.setAttribute('d',pts.map((q,i)=>{const a=q.matrixTransform(inverse);return `${i?'L':'M'}${a.x.toFixed(3)},${a.y.toFixed(3)}`}).join(''));pathSegments.set(p,samplePath(p));}
    }
    const edges=[...pathSegments.values()].flat();
    // Segment/rectangle intersection; includes short segments and diagonal paths.
    function intersects(seg,b,pad=1){const [x,y,u,v]=seg;let lo=0,hi=1;for(const [a,d,mn,mx] of [[x,u-x,b.x-pad,b.r+pad],[y,v-y,b.y-pad,b.b+pad]]){if(Math.abs(d)<1e-8){if(a<mn||a>mx)return false;}else{const p=(mn-a)/d,q=(mx-a)/d;lo=Math.max(lo,Math.min(p,q));hi=Math.min(hi,Math.max(p,q));if(lo>hi)return false;}}return true;}
    const groupRects=[...svg.querySelectorAll('g.cluster > rect')].filter(e=>{const s=getComputedStyle(e);return (s.fill!=='none'&&s.fill!=='rgba(0, 0, 0, 0)'&&s.fill!=='transparent')||(s.stroke!=='none'&&s.stroke!=='transparent'&&s.stroke!=='rgba(0, 0, 0, 0)'&&parseFloat(s.strokeWidth)>0)});
    const groups=groupRects.map(e=>({el:e,box:box(e)}));
    // Differentiate nested visible group boundaries without changing node colors.
    for(const g of groups){const b=g.box;const depth=groups.filter(o=>o!==g&&o.box.x<b.x-1&&o.box.y<b.y-1&&o.box.r>b.r+1&&o.box.b>b.b+1).length;if(depth){g.el.style.setProperty('fill',depth===1?'#E7EDF3':'#DAE4ED','important');g.el.style.setProperty('stroke',depth===1?'#8FA9BE':'#7894AB','important');}}

    const edgeLabels=[...svg.querySelectorAll('g.edgeLabel')].filter(e=>box(e).w>2&&box(e).h>2);
    const titleEls=[...svg.querySelectorAll('g.cluster-label')].filter(e=>e.textContent.trim());
    const techBoxes=technical.map(box);const edgeBoxes=edgeLabels.map(box);
    // Fix text occlusion by selecting a free slot for the existing title within its native cluster header.
    const titleBoxes=[];
    for(const t of titleEls){const g=t.closest('g.cluster'),r=g?.querySelector(':scope > rect');if(!r)continue;const gb=box(r),tb=box(t);if(tb.w<1||tb.h<1)continue;const inside=techBoxes.filter(n=>n.x>=gb.x-1&&n.r<=gb.r+1&&n.y>=gb.y-1&&n.b<=gb.b+1);const first=inside.length?Math.min(...inside.map(n=>n.y)):gb.b;const low=gb.y+4,high=Math.min(first-5-tb.h,gb.b-tb.h-4);const xs=new Set([tb.x,gb.x+6,gb.r-tb.w-6,gb.x+(gb.w-tb.w)/2]);const ys=new Set([tb.y,low,high]);
      for(let x=gb.x+6;x+tb.w<=gb.r-5;x+=8)xs.add(x);for(let y=low;y<=high;y+=5)ys.add(y);
      const forbidden=[...techBoxes,...edgeBoxes,...titleBoxes,...groups.filter(z=>z.el!==r&&!(z.box.x<=gb.x&&z.box.r>=gb.r&&z.box.y<=gb.y&&z.box.b>=gb.b)).map(z=>z.box)];let best=null;
      const consider=(x,y,outside=false)=>{if(!Number.isFinite(x)||!Number.isFinite(y))return;const a=rect(x,y,tb.w,tb.h);if(!outside&&(x<gb.x+3||a.r>gb.r-3||y<gb.y+3||a.b>first-2))return;const boxes=forbidden.filter(b=>overlap(a,b,2)).length;const lines=edges.filter(e=>intersects(e,a,2)).length;const score=boxes*1000000+lines*10000+(outside?800:0)+Math.abs(x-tb.x)*.22+Math.abs(y-tb.y)*.5;if(!best||score<best.score)best={a,score,boxes,lines};};
      for(const y of ys)for(const x of xs)consider(x,y);
      // A label tab just above/beside the group is preferable to an obscured title.
      if(!best||best.boxes||best.lines){for(let x=gb.x+4;x+tb.w<=gb.r-4;x+=8)for(let y=gb.y+4;y+tb.h<=Math.min(gb.b,first-2);y+=6)consider(x,y,true);for(const x of [gb.x+6,gb.r-tb.w-6,gb.x+(gb.w-tb.w)/2])for(const y of [gb.y-tb.h-6,gb.y-tb.h-12])consider(x,y,true);}
      if(!best||best.boxes||best.lines){for(let x=gb.x+3;x+tb.w<=gb.r-3;x+=3)for(let y=gb.y+3;y+tb.h<=first-2;y+=3)consider(x,y,true);}
      if((!best||best.boxes||best.lines)&&t.querySelector('text')&&tb.w>100){const tx=t.querySelector('text'),orig=tx.getAttribute('transform');const b=tx.getBBox();tx.setAttribute('transform',`translate(${b.x},${b.y}) scale(.94,1) translate(${-b.x},${-b.y}) ${orig||''}`);const small=box(t);tb.w=small.w;tb.r=small.r;best=null;for(let x=gb.x+3;x+tb.w<=gb.r-3;x+=2)for(let y=gb.y+3;y+tb.h<=first-2;y+=3)consider(x,y,true);}
      if(!best||best.boxes||best.lines){for(let dy=0;dy<=36;dy+=4){for(let x=gb.x+3;x+tb.w<=gb.r-3;x+=4)consider(x,gb.y-tb.h-4-dy,true);for(const x of [gb.x-tb.w-5,gb.r+5])consider(x,gb.y+5+dy,true);}}
      if(best){move(t,best.a.x-tb.x,best.a.y-tb.y);titleBoxes.push(box(t));}else titleBoxes.push(tb);
    }
    // Overall explanation and legend are native disconnected annotation nodes. Reuse unused horizontal space, otherwise a compact upper-left row.
    if(notes.length){const tech=union([...techBoxes,...groupRects.map(box),...paths.map(box),...edgeLabels.map(box),...titleEls.map(box)].filter(a=>a.w||a.h));if(tech){const sorted=notes.slice().sort((a,b)=>Number(legend(a))-Number(legend(b)));const sizes=sorted.map(box);const gap=18,margin=24;const rowW=sizes.reduce((n,a)=>n+a.w,0)+gap*(sizes.length-1),rowH=Math.max(...sizes.map(a=>a.h));const colW=Math.max(...sizes.map(a=>a.w)),colH=sizes.reduce((n,a)=>n+a.h,0)+gap*(sizes.length-1);const side=notesLeft||(tech.h>1.42*tech.w&&tech.w+colW+margin<=1250&&colH>=tech.h*.38&&colH<tech.h*.92);let x=side?tech.x-colW-margin:tech.x,y=side?tech.y:tech.y-rowH-margin;
      if(side){const obstacles=[...techBoxes,...groupRects.map(box),...edgeLabels.map(box),...titleEls.map(box)];let top=y;let limit=tech.x+tech.w*.5;for(const b of sizes){const bottom=top+b.h;for(const o of obstacles){if(o.b>top-8&&o.y<bottom+8)limit=Math.min(limit,o.x-b.w-margin);}for(const [ax,ay,bx,by] of edges){if(Math.max(ay,by)<top-8||Math.min(ay,by)>bottom+8)continue;limit=Math.min(limit,Math.min(ax,bx)-b.w-margin);}top=bottom+gap;}x=Math.max(x,limit);}for(let i=0;i<sorted.length;i++){const b=sizes[i];move(sorted[i],x-b.x,y-b.y);if(side)y+=b.h+gap;else x+=b.w+gap;}}}
    // Crop only redundant transparent layout wrappers; keep native nodes, group borders, labels and every technical edge.
    const relevant=[...nodes.map(box),...groupRects.map(box),...paths.map(box),...edgeLabels.map(box),...titleEls.map(box)].filter(a=>a.w||a.h);if(relevant.length&&nodes.length){const bb=union(relevant),inv=svg.getScreenCTM().inverse(),p=new DOMPoint(bb.x-12,bb.y-12).matrixTransform(inv),q=new DOMPoint(bb.r+12,bb.b+12).matrixTransform(inv);if(q.x>p.x&&q.y>p.y)svg.setAttribute('viewBox',`${p.x} ${p.y} ${q.x-p.x} ${q.y-p.y}`);}
    svg.style.removeProperty('width');svg.style.removeProperty('height');svg.style.removeProperty('max-width');return svg.outerHTML;
  }finally{host.remove();}
}

const config={startOnLoad:false,securityLevel:'strict',theme:'base',themeVariables:{fontFamily:'Arial, sans-serif',fontSize:'16px',primaryColor:'#e4eff9',primaryTextColor:'#19354c',primaryBorderColor:'#547493',lineColor:'#365a78',noteBkgColor:'#fff4d4',noteTextColor:'#243c52',noteBorderColor:'#b99b50',clusterBkg:'#f5f7f9',clusterBorder:'#b4c8d8',edgeLabelBackground:'#ffffff'},class:{hideEmptyMembersBox:true},flowchart:{htmlLabels:false,curve:'basis'}};let initialized=false;
let renderQueue=Promise.resolve();async function renderSource(src){const task=renderQueue.then(async()=>{await window.PortfolioAssets.renderer();if(!initialized){Mermaid.registerLayoutLoaders(window.PortfolioElkLayouts);Mermaid.initialize(config);initialized=true;}layoutReversals=new Set([...src.matchAll(/^\s*%% @layout reverse (.+)$/gm)].flatMap(m=>m[1].trim().split(/\s+/)));const r=await Mermaid.render('diagram'+(++serial),src);if(!r.svg.includes('<svg'))throw Error('No diagram');return arrangeNativeLabels(r.svg,/^\s*%% @layout notes-left\s*$/m.test(src),/^\s*%% @layout compact-stt-event\s*$/m.test(src))});renderQueue=task.catch(()=>{});return task}

window.PortfolioRenderSource=renderSource;
})();
