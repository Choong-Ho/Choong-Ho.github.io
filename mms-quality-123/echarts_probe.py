"""Independent candidate evaluation. No integration or publication of private data."""
from pathlib import Path
import json,sys,hashlib,time
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
script=root/'node_modules/echarts/dist/echarts.min.js'
report={'version':json.loads((root/'node_modules/echarts/package.json').read_text())['version'],'bundleBytes':script.stat().st_size,'sha256':hashlib.sha256(script.read_bytes()).hexdigest(),'samples':100000,'runs':[]}
with sync_playwright() as p:
    browser=p.chromium.launch();page=browser.new_page(viewport={'width':1100,'height':700});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content('<html><body><div id="host" style="width:920px;height:230px"></div></body></html>')
    page.add_script_tag(path=str(script))
    cdp=page.context.new_cdp_session(page)
    def heap():
        cdp.send('HeapProfiler.collectGarbage')
        return cdp.send('Runtime.getHeapUsage')['usedSize']
    baseline=heap()
    for large in (False,True):
        for cycle in range(3):
            result=page.evaluate('''async ({large,cycle})=>{
                const host=document.getElementById('host');
                const chart=echarts.init(host,null,{renderer:'canvas',devicePixelRatio:1});
                const points=Array.from({length:100000},(_,id)=>{
                    let noise=Math.imul(id+38721,2654435761)>>>0;noise=(noise^(noise>>>16))>>>0;
                    const die=Math.floor(id/2)%20;
                    return [id,29.5+Math.hypot(die%5-2,Math.floor(die/5)-1.5)*.8+(noise/4294967295-.5)*2.5];
                });
                let selected=null, renderMs=null, brushMs=null, message=null;
                const expected=points.filter(v=>v[0]>=20000&&v[0]<=50000&&v[1]>=29.5&&v[1]<=31.5).map(v=>v[0]);
                let started=performance.now();
                try{
                    chart.setOption({animation:false,grid:{left:36,right:15,top:25,bottom:25},xAxis:{type:'value',min:0,max:99999},yAxis:{type:'value',min:28,max:36},brush:{xAxisIndex:0,yAxisIndex:0,brushType:'rect',brushMode:'single',throttleDelay:0},series:[{type:'scatter',data:points,symbolSize:3,large,largeThreshold:2000,progressive:0}]});
                    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                    renderMs=performance.now()-started;
                    chart.on('brushSelected', e=>{selected=(e.batch?.[0]?.selected?.[0]?.dataIndex||[]).slice().sort((a,b)=>a-b);});
                    started=performance.now();
                    chart.dispatchAction({type:'brush',areas:[{brushType:'rect',xAxisIndex:0,yAxisIndex:0,coordRange:[[20000,50000],[29.5,31.5]]}]});
                    const deadline=performance.now()+2000;
                    while(selected===null&&performance.now()<deadline)await new Promise(r=>setTimeout(r,20));
                    brushMs=performance.now()-started;
                }catch(e){message=String(e);}
                const expectedSet=new Set(expected);const observedSet=new Set(selected||[]);
                const missing=expected.filter(v=>!observedSet.has(v)).length;
                const extra=[...observedSet].filter(v=>!expectedSet.has(v)).length;
                chart.dispose();
                return {large,cycle,renderMs,brushMs,expected:expected.length,observed:selected?.length??null,missing,extra,exact:selected!==null&&missing===0&&extra===0&&selected.length===expected.length,disposed:echarts.getInstanceByDom(host)===undefined&&host.querySelectorAll('canvas').length===0,exception:message};
            }''',{'large':large,'cycle':cycle})
            result['heapAfterDispose']=heap();report['runs'].append(result);print(json.dumps(result),flush=True)
    report['heapBaseline']=baseline;report['pageErrors']=errors
    report['browserVersion']=browser.version
    browser.close()
(out/'result.json').write_text(json.dumps(report,indent=2))
# This is a diagnostic, not a product acceptance gate. Preserve incomplete brush results.
assert len(report['runs'])==6 and all(r['disposed'] for r in report['runs']),report
print('ECHARTS_PROBE_COMPLETE',flush=True)
