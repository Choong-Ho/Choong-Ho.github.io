"""Patch only the exact already-built r19 portfolio shell; preserve the runtime."""
from pathlib import Path
import hashlib, json, sys
root=Path(sys.argv[1]);site=root/'site110';manifest=root/'mms110/site-manifest.json';js=site/'mms/assets/portfolio.js'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def inventory():return {p.relative_to(site).as_posix():sha(p) for p in site.rglob('*') if p.is_file()}
old=inventory();assert old==json.loads(manifest.read_text());source=sha(root/'mms110.zip')
s=js.read_text()
old_focus="    if (restoreFocus) { const card=focus?.closest('.code-file'); if(card?.open){const target=card.querySelector('.editor-host');const pending=showCode(target,target.dataset.source,target.dataset.mode);activeCard=card;pending.then(()=>focus.focus());}else focus?.focus(); }"
new_focus="""    // Restore focus as part of closing the dialog, not when a later network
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
    }"""
old_filter="          if(!filtering)beforeFilter=null;"
new_filter="""          // Restoring a collapsed folder must also release an editor in a
          // descendant that can no longer be seen or interacted with.
          for(const card of byId('web-code-files').querySelectorAll('.code-file[open]')){
            if(card.hidden||card.parentElement.closest('details:not([open]),[hidden]')){
              if(activeCard===card)releaseEditor();
              card.open=false;
            }
          }
          if(!filtering)beforeFilter=null;"""
for a,b in [(old_focus,new_focus),(old_filter,new_filter)]:assert s.count(a)==1,a;s=s.replace(a,b)
js.write_text(s);new=inventory();assert old.keys()==new.keys();changed=[k for k in old if old[k]!=new[k]];assert changed==['mms/assets/portfolio.js'];assert sha(root/'mms110.zip')==source
manifest.write_text(json.dumps(new,ensure_ascii=False,indent=2)+'\n')
(root/'focus-audit.json').write_text(json.dumps({'changed':changed,'source_sha256':source,'site_files':len(new),'before':old[changed[0]],'after':new[changed[0]]},indent=2))
print((root/'focus-audit.json').read_text())
