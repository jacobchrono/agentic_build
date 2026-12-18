import fitz,sys,os,json,csv,re,zipfile,xml.etree.ElementTree as E
from PIL import Image
from pathlib import Path as P
os.chdir(P(__file__).parent)
base='AEGIS_INFRASTRUCTURE_REPORT'
md=P(base+'.md').read_text(encoding='utf8')
doc=E.fromstring(zipfile.ZipFile(base+'.docx').read('word/document.xml'))
ht=P('AEGIS_ARCHITECTURE_EXPLORER.html').read_text(encoding='utf8')
assert len(list(doc.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}drawing')))==34
for f in P('diagrams').glob('*.svg'):E.parse(f)
assert ht.count('<svg')==34 and ht.count('<details')==64 and 'src=' not in ht
for link in re.findall(r'\]\((diagrams/[^)]+)\)',md):assert P(link).exists()
for f in ['FILES','SYSTEM_INVENTORY']:
 for row in list(csv.reader(open(f+'.csv',encoding='utf-8-sig')))[1:]:assert (P('../..')/row[0]).exists()
for f in P('.').glob('*'):
 if f.suffix in ['.md','.csv','.html']:assert not re.search(r'(?i)(?:sk-[a-z0-9_-]{32,}|ghp_[a-z0-9]{30,}|-----BEGIN (?:RSA )?PRIVATE KEY)',f.read_text(encoding='utf8'))
tmp=P('checks').absolute();tmp.mkdir(exist_ok=True)
test="""<script>try{let ok=[];const check=x=>{if(!x)throw Error(ok.length);ok.push(1)};check($('entries').childElementCount>40);$('entries').firstChild.click();check($('popup').open);$('closeBtn').click();$('theme').click();check(document.body.classList.contains('dark'));kind.selectedIndex=1;options();statusBox.selectedIndex=1;search();check($('entries').childElementCount>0);input.value='Pfizer';search();check(panels.some(p=>!p.hidden));document.querySelector('.zoom').click();check($('popup').open);document.title='PASS'+ok.length}catch(err){document.title='FAIL'+err.message}</script>"""
(tmp/'aegis-page-check.html').write_text(ht.replace('</body>',test+'</body>'),encoding='utf8')
for f in [P(base+'.pdf')]+([tmp/'aegis-word-check.pdf'] if (tmp/'aegis-word-check.pdf').exists() else []):
 pdf=fitz.open(f);print(f.name,len(pdf),sum(len(p.get_links()) for p in pdf))
 sheet=Image.new('RGB',(8*117,((len(pdf)+7)//8)*153),'#abcdde')
 for i,p in enumerate(pdf):
  pix=p.get_pixmap(matrix=fitz.Matrix(.185,.185));sheet.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),((i%8)*117,(i//8)*153))
  if len(p.get_text())<190:print('short',i+1)
  if any(b[2]>610 or b[0]<0 or b[3]>792 for b in p.get_text('blocks')):print('bounds',i+1)
 sheet.save(tmp/(f.stem+'.png'))
print('words',len(md.split()))


