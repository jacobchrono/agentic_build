from pathlib import Path as P
import ast,subprocess,collections as c,json,re,csv,tomllib,os
os.chdir(P(__file__).parent)
root=P('../..')
def git(*args):return subprocess.check_output(['git','-C',str(root),*args]).decode().strip()
files=git('ls-files').splitlines()
R='docs/Aegis-1.0-source/Aegis-1.0/'
L=R.replace('source','linux-x86_64')
A='Aegis-GitHub/aegis-capital/'
S=A+'src/aegis/'
def read(p):return (root/R/p).read_text(encoding='utf8')
def dump(n,rows):
 with open(n+'.csv','w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
paths=[i[len(R):] for i in files if i.startswith(R)]
print('different',[i for i in paths if not (root/L/i).exists() or (root/L/i).read_bytes()!=(root/R/i).read_bytes()])
print('extra',[i[len(L):] for i in files if i.startswith(L) and i[len(L):] not in paths])
lang=c.Counter();group=c.Counter();stats=c.Counter();fan=c.Counter();mods={};loc={};tests={}
manifest=[['path','bytes','category','physical lines','functions','classes','internal imports']]
for i in files:
 p=root/i;ext=p.suffix;size=p.stat().st_size
 if i.endswith('.bundle'):raw=''
 else:raw=p.read_text(encoding='utf8',errors='replace')
 if re.search(r'(?i)(?:sk-[a-z0-9_-]{32,}|ghp_[a-z0-9]{30,}|-----BEGIN (?:RSA )?PRIVATE KEY)',raw):print('review',i)
 key=i.removeprefix(R);n=len(raw.splitlines());fn=cl=0;deps=set()
 g='packaging'
 if i.startswith(R):
  if ext in ['.py','.js','.css','.html','.cmd','.sh'] or key=='aegis':
   g='tests' if '/tests/' in key else 'scripts' if '/scripts/' in key else 'operations' if '/ops/' in key else 'research' if key.startswith(S) else 'dashboard' if key.startswith('docs/') else 'launcher'
   lang[ext or '.sh']+=n;loc[key.replace(S,'').replace(A,'')]=n
   if ext=='.py':
    tree=ast.parse(raw); nodes=list(ast.walk(tree));func=[x for x in nodes if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))]
    fn=len(func);cl=sum(isinstance(x,ast.ClassDef) for x in nodes)
    stats['modules']+=1;stats['functions']+=fn;stats['classes']+=cl
    if g=='tests':tests[p.stem]=sum(x.name.startswith('test_') for x in func)
    for x in nodes:
     if isinstance(x,ast.ImportFrom) and (x.level or (x.module or '').startswith('aegis')):deps.add((x.module or '').split('.')[-1])
    if key.startswith(S):
     fan.update(deps);mods[key[len(S):]]=[n,(ast.get_docstring(tree) or '').split('\n')[0],','.join(sorted(deps)),{x.name:x.lineno for x in tree.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}]
  elif ext=='.md':g='manual'
  elif ext in ['.json','.csv']:g='data'
  elif ext in ['.yaml','.yml','.toml','.example','.lock'] or p.name in ['.gitignore','.dockerignore','Dockerfile']:g='config'
  group[g]+=n;stats[g]+=1
 manifest.append([i,size,g,n,fn,cl,' '.join(sorted(deps))])
dump('FILES',manifest)
snap=json.loads(read('docs/snapshot.json'));pf=next(i for i in snap['issuers'] if i['symbol']=='PFE')
print(len(files),len(set(q for i in files for q in P(i).parents))-1,sum(i[1] for i in manifest[1:]),len(paths),stats,lang,group,sum(tests.values()),sum(i[1] for i in manifest[1:] if i[2]=='data'),len(tomllib.loads(read(A+'uv.lock'))['package']))
print(fan.most_common(8),c.Counter(loc).most_common(8),pf['ttm'])
for k,(n,b,d,f) in mods.items():print(k,n,b[:42],','.join(f)[-87:])
json.dump(dict(stats=stats,lang=lang,group=group,fan=fan,loc=loc,mods=mods,tests=tests),open('audit.json','w'))
