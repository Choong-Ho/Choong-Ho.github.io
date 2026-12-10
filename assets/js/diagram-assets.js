(()=>{
'use strict';
const base=new URL('../../',document.currentScript.src), scripts=new Map(), sources=new Map();
function assetUrl(path){const u=new URL(path,base),v=window.PortfolioAssetVersions?.[path];if(v)u.searchParams.set('v',v);return u}
function load(path){if(!scripts.has(path)){const promise=new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=assetUrl(path);s.onload=resolve;s.onerror=()=>{s.remove();reject(Error('Resource could not be loaded: '+path))};document.head.append(s)});scripts.set(path,promise);promise.catch(()=>scripts.delete(path))}return scripts.get(path)}
let renderPromise,editorPromise;
function renderer(){return renderPromise??=(load('vendor/runtime.js').then(()=>load('vendor/renderer.js')).then(()=>{window.Mermaid=window.PortfolioVendor.require(90227).default})).catch(e=>{renderPromise=null;throw e})}
function editor(){return editorPromise??=(load('vendor/runtime.js').then(()=>load('vendor/editor.js')).then(()=>{const r=window.PortfolioVendor.require;window.CM={...r(49296),...r(56003),...r(44353),...r(62491),...r(48313)};return load('vendor/prism.js')}).then(()=>load('assets/js/diagram-editor.js'))).catch(e=>{editorPromise=null;throw e})}
function source(path){if(!sources.has(path)){const p=fetch(assetUrl(path)).then(r=>{if(!r.ok)throw Error('Diagram source unavailable: '+path);return r.text()});sources.set(path,p);p.catch(()=>sources.delete(path))}return sources.get(path)}
window.PortfolioAssets=Object.freeze({renderer,editor,source});
})();
