(()=>{
'use strict';
const base=new URL('../../',document.currentScript.src), scripts=new Map(), sources=new Map();
function assetUrl(path){const u=new URL(path,base),v=window.PortfolioAssetVersions?.[path];if(v)u.searchParams.set('v',v);return u}
function load(path){if(!scripts.has(path)){const promise=new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=assetUrl(path);s.onload=resolve;s.onerror=()=>{s.remove();reject(Error('Resource could not be loaded: '+path))};document.head.append(s)});scripts.set(path,promise);promise.catch(()=>scripts.delete(path))}return scripts.get(path)}
let renderPromise,editorPromise;
function renderer(){return renderPromise??=import(assetUrl('vendor/npm/renderer.mjs').href).then(m=>{window.Mermaid=m.mermaid;window.PortfolioElkLayouts=m.elkLayouts}).catch(e=>{renderPromise=null;throw e})}
function editor(){return editorPromise??=import(assetUrl('vendor/npm/editor.mjs').href).then(async m=>{window.CM=m.CM;window.Prism=await m.loadPrism();return load('assets/js/diagram-editor.js')}).catch(e=>{editorPromise=null;throw e})}
function source(path){if(!sources.has(path)){const p=fetch(assetUrl(path)).then(r=>{if(!r.ok)throw Error('Diagram source unavailable: '+path);return r.text()});sources.set(path,p);p.catch(()=>sources.delete(path))}return sources.get(path)}
window.PortfolioAssets=Object.freeze({renderer,editor,source});
})();
