"""Check the frozen editorial inputs against the cached census before publication."""
from pathlib import Path as P
import csv,json,os,ast,subprocess
os.chdir(P(__file__).parent)
R=P('../../docs/Aegis-1.0-source/Aegis-1.0')
A=R/'Aegis-GitHub/aegis-capital'
def read(p):return json.loads(P(p).read_text(encoding='utf8'))
def table(n):return list(csv.reader(open(n+'.csv',encoding='utf-8-sig')))[1:]
data=read('audit.json')
pages,figs,tables=read('content.json')
assert len(pages)==64 and len(figs)==34 and len(tables)==25
assert sum(data['lang'].values())==18159
assert sum(data['tests'].values())==107
assert len(table('FILES'))==243
assert sum(int(x[1]) for x in table('FILES'))==5567850
assert len(read('questions.json'))==35
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()=='de4870815a7fa5bd2305e646c9e560bdcf1cc72c'
for row in table('SYSTEM_INVENTORY'):
 p=P('../..')/row[0]
 assert p.is_file()
 if row[7]:
  names={x.name:x.lineno for x in ast.parse(p.read_text(encoding='utf8')).body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
  assert row[7]==', '.join(k+':'+str(v) for k,v in names.items())
for row in table('AGENT_INVENTORY'):
 path=row[-2]
 assert (R/path[2:] if path.startswith('R/') else A/'src/aegis'/path[2:]).exists()
s=read(R/'docs/snapshot.json')
assert len(s['issuers'])==56 and len(s['rates'])==486 and sum(bool(x['ttm']) for x in s['issuers'])==53
pf=next(x for x in s['issuers'] if x['symbol']=='PFE')
for k in ['sales','profit','fcf']:assert pf['ttm'][k]==sum(x[k] for x in pf['quarterly'][-4:])
assert sum(len(x.get('bonds',[])) for x in read(R/'docs/bonds.json')['issuers'].values())==1083
for j,(name,flow,number) in enumerate(figs,1):
 assert any(isinstance(x,list) and x[:3]==['fig',j,name] for x in pages[number-1][2])
print('Verified revision, census, references, figures and financial snapshot totals.')
