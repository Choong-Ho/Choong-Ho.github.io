"""Apply the existing C# source formatting contract without changing execution semantics.
Input is an extracted exact, verified r18 artifact. Rebuild from the resulting source.
"""
from pathlib import Path
import hashlib, json, re, sys, zipfile
base,root,site,overlay=map(Path,sys.argv[1:5])
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None
    z.extractall(root)
    files=[n for n in z.namelist() if not n.endswith('/')]
source=root/'projects'
original={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files}
assert len(files)==196
prop=re.compile(r'^([ \t]*)((?:public|internal|protected|private)\s+[^{}]+?)\s+\{\s*get;\s*((?:(?:private|internal|protected)\s+)?(?:set|init);)?\s*\}(.*)$')
line_maps={}; audit={}; total_props=total_gaps=total_events=0
for f in sorted(source.rglob('*.cs')):
    data=f.read_bytes(); old=data.decode('utf-8'); ls=old.splitlines(keepends=True)
    out=[]; line_map={}; props=gaps=events=0
    previous=''
    for i,line in enumerate(ls,1):
        text=line.rstrip('\r\n'); eol=line[len(text):] or '\n'; stripped=text.strip()
        # A blank line separates existing adjacent role regions, without adding or moving declarations.
        if previous.strip()=='#endregion' and stripped.startswith('#region '):
            out.append(eol);gaps+=1
        if f.relative_to(source).as_posix()=='Demo.Web.Core/TabWorkspace.cs' and stripped=='protected override event NotifyCollectionChangedEventHandler CollectionChanged;':
            out.append('            #region Events'+eol);events+=1
        line_map[i]=len(out)+1
        m=prop.fullmatch(text)
        if m:
            indent,decl,setter,tail=m.groups()
            replacement=[indent+decl.rstrip(),indent+'{',indent+'    get;']
            if setter:replacement.append(indent+'    '+setter)
            replacement.append(indent+'}'+tail)
            # The exact non-whitespace characters of this declaration, including initializer, are unchanged.
            assert re.sub(r'\s+','',''.join(replacement))==re.sub(r'\s+','',text)
            out.extend(s+eol for s in replacement);props+=1
        else:out.append(line)
        if f.relative_to(source).as_posix()=='Demo.Web.Core/TabWorkspace.cs' and stripped=='protected override event PropertyChangedEventHandler PropertyChanged;':
            out.append('            #endregion'+eol)
        previous=text
    new=''.join(out)
    if new!=old:
        # Except for the explicitly documented event region, every change is whitespace.
        normalized=new
        if events:
            normalized=normalized.replace('            #region Events\n            protected override event NotifyCollectionChangedEventHandler CollectionChanged;','            protected override event NotifyCollectionChangedEventHandler CollectionChanged;',1)
            normalized=normalized.replace('            protected override event PropertyChangedEventHandler PropertyChanged;\n            #endregion','            protected override event PropertyChangedEventHandler PropertyChanged;',1)
        assert re.sub(r'\s+','',old)==re.sub(r'\s+','',normalized),f
        f.write_bytes(new.encode('utf-8'))
        audit[f.relative_to(source).as_posix()]={'properties':props,'region_gaps':gaps,'event_regions':events}
        total_props+=props;total_gaps+=gaps;total_events+=events
    line_maps[f.relative_to(source).as_posix()]=line_map
    assert not any(prop.fullmatch(l) for l in new.splitlines()),f
assert total_props==32 and total_gaps==172 and total_events==1,(total_props,total_gaps,total_events)
changed=[n for n in files if original[n]!=hashlib.sha256((root/n).read_bytes()).hexdigest()]
assert set(changed)=={'projects/'+n for n in audit}
# Preserve the exact old source anchor by mapping its original line, not a nearest substring match.
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text());refs=0
for item in a.values():
    if item.get('source')!='web':continue
    for ref in item['refs']:
        file=ref['file'];old_line=ref['line'];old_lines=(assets/'code/web71'/file).read_text().splitlines();assert ref['anchor'] in old_lines[old_line-1],ref
        if file in line_maps:ref['line']=line_maps[file][old_line]
        actual=(source/file).read_text().splitlines();assert ref['anchor'] in actual[ref['line']-1],ref
        refs+=1
assert refs==336 and len(reviews)==62
with zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as z:
    for n in files:z.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json','mms/assets/code-reviews.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
report={'source_files':len(files),'changed':len(changed),'unchanged':len(files)-len(changed),'properties':total_props,'region_gaps':total_gaps,'event_regions':total_events,'references':refs,'reviews':len(reviews),'files':audit}
(root.parent/'style-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('R19_STYLE_AUDIT',json.dumps(report,ensure_ascii=False))
