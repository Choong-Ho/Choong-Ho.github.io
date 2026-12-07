"""Finish the two fixed closure requirements; reject all unrelated edits."""
from pathlib import Path
import difflib, hashlib, io, json, re, sys, zipfile
root=Path('/tmp/mms110')
src=root.parent/'mms110.zip'
overlay=Path('/tmp/integration110/overlay.zip')
before=zipfile.ZipFile(src)
names=[n for n in before.namelist() if not n.endswith('/')]
assert len(names)==196
maps={}
changes={}
for n in names:
    old=before.read(n)
    new=(root/n).read_bytes()
    if old==new:
        continue
    assert n.startswith('projects/') and n.endswith('.cs'),n
    a=old.decode('utf-8-sig').splitlines()
    b=new.decode('utf-8-sig').splitlines()
    mapping={}
    removed=[]
    for op,i,j,k,l in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_opcodes():
        if op=='equal':
            mapping.update({x+1:k+x-i+1 for x in range(i,j)})
        else:
            # IDE0005 is the only authorized transformation. Whitespace-only
            # lines may disappear alongside a using, but no other text may change.
            assert all(not line.strip() or re.fullmatch(r'\s*(?:global\s+)?using\s+(?:static\s+)?[A-Za-z_][A-Za-z0-9_:.<>,? =\[\]]*;\s*',line) for line in a[i:j]),(n,op,a[i:j])
            assert all(not line.strip() for line in b[k:l]),(n,op,b[k:l])
            removed.extend(line.strip() for line in a[i:j] if line.strip())
    assert removed,n
    maps[n.removeprefix('projects/')]=mapping
    changes[n]=removed
with zipfile.ZipFile(overlay) as z:
    shell={n:z.read(n) for n in z.namelist()}
arch=json.loads(shell['mms/assets/architecture.json'])
refs=0
for entry in arch.values():
    if entry.get('source')!='web':continue
    for ref in entry['refs']:
        f=ref['file']
        if f in maps:
            ref['line']=maps[f][ref['line']]
        lines=(root/'projects'/f).read_text(encoding='utf-8-sig').splitlines()
        assert ref['anchor'] in lines[ref['line']-1],ref
        refs+=1
assert refs==403
before.close()
if changes:
    shell['mms/assets/architecture.json']=json.dumps(arch,ensure_ascii=False,indent=2).encode()
    with zipfile.ZipFile(src,'w',zipfile.ZIP_DEFLATED) as z:
        for n in names:z.writestr(n,(root/n).read_bytes())
    with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in shell.items():z.writestr(n,b)
report={'removed_using':changes,'references':refs,'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_files':len(names)}
Path('/tmp/roslyn/import-removals.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('R21_FINAL_IMPORT_AUDIT',json.dumps(report,ensure_ascii=False))
