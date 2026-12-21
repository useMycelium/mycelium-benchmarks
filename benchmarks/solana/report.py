from pathlib import Path
import json,sys
here=Path(__file__).resolve().parent
p=Path(sys.argv[1] if len(sys.argv)>1 else 'results.json').resolve()
data=json.loads(p.read_text())
ref=json.loads((here/'reference.json').read_text())
html=(here/'template.html').read_text()
for key,obj in [('__RUN__',data),('__REF__',ref)]:
    html=html.replace(key,json.dumps(obj,separators=(',',':')).replace('<',r'\u003c'))
out=p.with_name('Mycelium-SolanaBench.html')
out.write_text(html)
print(out)
