from pathlib import Path as P
import os,json,csv,re,html,io,math
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from docx import Document
from docx.shared import Pt,Inches,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
os.chdir(P(__file__).parent)
pages,figs,tables=json.loads(P('content.json').read_text(encoding='utf8'))
out='AEGIS_INFRASTRUCTURE_REPORT'
def write(f,txt):P(f).write_text(txt,encoding='utf8')
e=html.escape
navy='#102E4B';blue='#155982';teal='#086C69';ink='#233D52';pale='#EAF3F8'
fonts=['C:/Windows/Fonts/arial'+w+'.ttf' for w in ('','bd')]
for i,f in enumerate(fonts):pm.registerFont(TTFont(['AR','AB'][i],f))
folder=P('diagrams');folder.mkdir(exist_ok=True)
renders={}
def diagram(j,title,flow):
 path=folder/f'figure-{j:02d}'
 write(str(path)+'.json',json.dumps(dict(title=title,flow=flow),indent=2))
 h=len(flow)*39+12 if isinstance(flow,dict) else len(flow.split('|'))*105+10
 im=Image.new('RGB',(2400,h*2),'white');dr=ImageDraw.Draw(im)
 svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" role="img"><title>{e(title)}</title><rect width="100%" height="100%" fill="white"/>']
 def box(x,y,w,z,c):
  dr.rectangle((2*x,2*y,2*(x+w),2*(y+z)),fill=c);svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{z}" fill="{c}"/>')
 def label(x,y,t,w,c=navy,s=24):
  while pm.stringWidth(t,'AB',s)>w:s-=1
  assert s>=15,(t,s)
  dr.text((x*2,y*2),t,font=ImageFont.truetype(fonts[1],s*2),anchor='mm',fill=c)
  svg.append(f'<text x="{x}" y="{y+0.34*s}" fill="{c}" font-family="Arial" font-weight="bold" font-size="{s}" text-anchor="middle">{e(t)}</text>')
 if isinstance(flow,dict):
  for i,(k,v) in enumerate(flow.items()):
   y=24+i*39;label(160,y,k,310);box(330,y-11,720*v/max(flow.values()),22,blue if i else teal);label(1122,y,f'{v:,}',130)
 else:
  for i,row in enumerate(flow.split('|')):
   a=row.split('>');y=58+i*105
   for k,t in enumerate(a[::2]):
    x=4+k*450;box(x,y-36,292,72,teal if '[' in t else navy if k==0 else blue);label(x+146,y,t,277,'white')
   for k,t in enumerate(a[1::2]):
    x=300+k*450;label(x+75,y-16,t,147,ink,20);box(x,y+8,132,4,teal)
    dr.polygon([(2*(x+130),2*y),(2*(x+130),2*y+40),(2*(x+150),2*y+20)],fill=teal)
    svg.append(f'<path fill="{teal}" d="M{x+130} {y}v20l20 -10Z"/>')
 sv=''.join(svg)+'</svg>';write(str(path)+'.svg',sv);im.save(str(path)+'.png',dpi=(320,320));renders[j]=(path,sv,h)
for j,(title,flow,_) in enumerate(figs,1):
 override=folder/f'figure-{j:02d}.override.json'
 if override.exists():flow=json.loads(override.read_text(encoding='utf8'))['flow']
 diagram(j,title,flow)
title='Infrastructure, Architecture, and Systems Engineering Review'
sub='A Comprehensive Guide to the Design, Operation, Maintenance, and Continued Development of an Investment Research Platform'
meta='Prepared for Jacob Clement   •   December 17, 2026   •   Version 1.0'
rev='main   /   de4870815a7fa5bd2305e646c9e560bdcf1cc72c'
toc={};blocks=[]
for i,(ch,t,body) in enumerate(pages):
 toc.setdefault(ch,(t,i+5))
 b=[]
 for a in body:
  if isinstance(a,str):
   b.append(('h',a[3:]) if a.startswith('## ') else ('call',a[1:]) if a.startswith('!') else ('code',a[1:]) if a.startswith('@') else ('p',a))
  elif a[0]=='table':b.extend([('h','Table '+str(a[1])+'   '+a[2]),('table',a[3])])
  else:
   _,j,ft,w,r=a;flow=figs[j-1][1];chart=isinstance(flow,dict)
   b.extend([('h',f'Figure {j}   {ft}'),('fig',j),('note',('Read by bar length. Largest entry is '+next(iter(flow))+'.' if chart else 'Read each row left to right. '+flow.split('|')[0].split('>')[0]+' leads to '+flow.split('|')[0].split('>')[-1]+'.')+'  Why it matters  '+w+'  Watch for  '+r)])
 blocks.append((ch,t,b))
front=[('','AEGIS CAPITAL',[('h',title),('p',sub),('call',meta),('note',rev),('p','Private technical review   /   Local distribution only')]),('','Contents',[('index',f'{k}    {t}  |{v}') for k,(t,v) in toc.items()]),('','List of figures',[('index',f'{i}    {t}|{p+4}') for i,(t,f,p) in enumerate(figs,1)]),('','List of tables',[('index',f'{i}    {t}|{p+4}') for i,(t,p) in enumerate(tables,1)])]
full=front+blocks
def heading(ch,t):return (ch+'   ' if ch else '')+t
def md(ch,t,b):
 m=['# '+heading(ch,t)]
 for typ,x in b:
  if typ=='table':
   rows=['| '+' | '.join(a)+' |' for a in x];rows.insert(1,'|'+'---|'*len(x[0]));m.append('\n'.join(rows))
  elif typ=='fig':m.append(f'![{figs[x-1][0]}]({renders[x][0].as_posix()}.png)')
  elif typ=='index':m.append(x.replace('|',' · p. '))
  else:m.append({'code':'    ','call':'> ','h':'## '}.get(typ,'')+x)
 return '\n\n'.join(m)
write(out+'.md','\n\n'.join(md(*a) for a in full))
write('EXECUTIVE_SUMMARY.md',md(*blocks[0])+'\n\n'+meta+'\n\n'+rev+'\n\n## Immediate priorities\n\n'+'\n\n'.join('- '+x[8] for x in list(csv.reader(open('TECHNICAL_DEBT_REGISTER.csv',encoding='utf-8-sig')))[1:6]))
def widths(rows):
 n=len(rows[0]);m=[max(len(r[i]) for r in rows)**.56 for i in range(n)]
 return [506*x/sum(m) for x in m]
pdf=Canvas(out+'.pdf',pagesize=(612,792));pdf.setTitle('AEGIS CAPITAL | '+title)
def drawpage(num,ch,t,b,s,act):
 y=590 if num==1 else 720
 def rect(x,y,w,h,c):
  if act:pdf.setFillColor(HexColor(c));pdf.rect(x,y,w,h,stroke=0,fill=1)
 def line(x,y,text,size=9,c=blue):
  if act:pdf.setFillColor(HexColor(c));pdf.setFont('AB',size);pdf.drawString(x,y,text)
 def par(text,x,y,w,size,col=ink,bold=False,paint=True,leading=1.33):
  pa=Paragraph(e(text),ParagraphStyle('p',fontName='AB' if bold else 'AR',fontSize=size,textColor=HexColor(col),leading=size*leading));h=pa.wrap(w,1000)[1]
  if act and paint:pa.drawOn(pdf,x,y-h)
  return h
 line(53,753,'AEGIS    /    CAPITAL                                     SYSTEMS ENGINEERING                                     PRIVATE',9)
 rect(53,741,506,1,blue);rect(53,47,506,1,blue);line(53,30,'17 DEC 2026     /     MAIN    de48708                                              INTERNAL REVIEW',8);line(535,30,str(num))
 if num==1:rect(53,622,80,6,teal)
 y-=par(heading(ch,t),53,y,506,38 if num==1 else 22,navy,True,leading=1.14)+16
 for typ,x in b:
  if typ=='fig':
   path,_,h=renders[x];ht=h*506/1200
   if act:pdf.drawImage(str(path)+'.png',53,y-ht,506,ht)
   y-=ht+5
  elif typ=='table':
   ws=widths(x)
   for i,row in enumerate(x):
    size=min(9.5,s*.88);h=max(par(a,0,0,w-10,size,bold=not i,paint=False,leading=1.2) for w,a in zip(ws,row))+9
    rect(53,y-h,506,h,navy if not i else pale if i%2 else '#F7FAFC');xx=53
    for a,w in zip(row,ws):par(a,xx+5,y-4,w-10,size,'#FFFFFF' if not i else ink,not i,leading=1.2);xx+=w
    y-=h
   y-=10
  elif typ=='index':
   name,p=x.split('|');line(54,y-10,name,9.3);line(536,y-10,p,9.3);y-=17 if num==3 else 22
   if act:pdf.linkRect('',f'p{p}',(53,y,559,y+16),relative=0,thickness=0)
  else:
   size={'h':s*1.08,'code':s*.9,'note':s*.87}.get(typ,s)
   if num==1:size={'h':23,'p':15}.get(typ,11);y-=18
   if typ=='call':
    h=par(x,0,0,481,size,paint=False)+16;rect(53,y-h,506,h,pale);rect(53,y-h,3,h,teal);par(x,65,y-8,481,size,navy);y-=h+10
   else:y-=par(x,54,y,503,size,blue if typ in ['code','h'] else teal if typ=='note' else ink,typ=='h')+(3 if typ=='code' else 9)
 return y
sizes=[]
for num,(ch,t,b) in enumerate(full,1):
 s=11.5
 while drawpage(num,ch,t,b,s,False)<58 and s>7:s-=.25
 pdf.bookmarkPage('p'+str(num));pdf.addOutlineEntry(heading(ch,t),'p'+str(num))
 y=drawpage(num,ch,t,b,s,True);assert y>=52,(num,t,y)
 sizes.append(s);pdf.showPage()
pdf.save();print(len(full),min(sizes))

doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.left_margin=sec.right_margin=Inches(.75);sec.top_margin=sec.bottom_margin=Inches(.8)
def color(c):return RGBColor.from_string(c[1:])
base=doc.styles['Normal'];base.font.name='Arial';base.font.size=Pt(10.5);base.font.color.rgb=color(ink);base.paragraph_format.space_after=Pt(6);base.paragraph_format.line_spacing=1.12
def run(p,x,size=10,c=blue,bold=False):
 r=p.add_run(x);r.font.name='Arial';r.font.size=Pt(size);r.font.color.rgb=color(c);r.bold=bold
def shade(p,c):
 v=OxmlElement('w:shd');v.set(qn('w:fill'),c[1:]);p.append(v)
run(sec.header.paragraphs[0],'AEGIS CAPITAL     /     SYSTEMS ENGINEERING                                         PRIVATE',9,blue,True)
foot=sec.footer.paragraphs[0];run(foot,'17 DEC 2026      /      MAIN   de48708                                                    INTERNAL      /      ',9)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
for num,(ch,t,b) in enumerate(full,1):
 p=doc.add_paragraph(style='Heading 1');p.paragraph_format.page_break_before=num>1;p.paragraph_format.space_before=Pt(115 if num==1 else 0);p.paragraph_format.space_after=Pt(15)
 run(p,heading(ch,t),32 if num==1 else 20,navy,True)
 for typ,x in b:
  if typ=='table':
   tb=doc.add_table(rows=0,cols=len(x[0]));tb.autofit=False
   for co,w in zip(tb.columns,widths(x)):co.width=Pt(w*.99)
   for i,row in enumerate(x):
    cells=tb.add_row().cells
    for cell,a,w in zip(cells,row,widths(x)):
     cell.width=Pt(w*.99);shade(cell._tc.get_or_add_tcPr(),navy if not i else pale if i%2 else '#F7FAFC');p=cell.paragraphs[0];p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3);run(p,a,8.4,'#FFFFFF' if not i else ink,not i)
   continue
  p=doc.add_paragraph()
  if typ=='fig':p.add_run().add_picture(str(renders[x][0])+'.png',width=Inches(6.93));continue
  if typ=='h':p.style='Heading 2';p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(4)
  if typ=='call':shade(p._p.get_or_add_pPr(),pale)
  if typ in ('index','code'):p.paragraph_format.space_after=Pt(2)
  if typ=='index':p.paragraph_format.tab_stops.add_tab_stop(Inches(6.65));x=x.replace('|','\t')
  run(p,x,(21 if typ=='h' else 13) if num==1 else dict(index=9,code=9,note=9,h=11).get(typ,10.5),ink if typ=='p' else teal if typ=='note' else blue,typ=='h')
doc.save(out+'.docx')
ht=['''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:"><title>Aegis Capital • Architecture explorer</title><style>
*{box-sizing:border-box}body{margin:0;--bg:#edf3f7;--paper:white;--text:#19364e;--accent:#145e82;--line:#c6d8e4;background:var(--bg);color:var(--text);font:16px/1.6 'Segoe UI',sans-serif}body.dark{--bg:#0b1824;--paper:#152b3e;--text:#e7f0f6;--accent:#78d0e6;--line:#315067}aside{position:fixed;width:275px;background:#102e4b;color:white;inset:0 auto 0 0;overflow:auto;padding:24px 19px}aside a{color:#d8eafa;text-decoration:none;display:block;padding:6px;font-size:14px}aside a:hover,button:hover{background:#16758c;color:white}main{margin-left:275px;padding:4vw;max-width:1250px}summary{cursor:pointer;font-size:1.22rem;font-weight:650;color:var(--accent)}details,header,article{background:var(--paper);border:1px solid var(--line);margin:12px 0;padding:20px;border-radius:9px;overflow-wrap:anywhere}button,input,select{font:inherit;font-size:14px;border:1px solid var(--line);color:var(--text);background:var(--paper);padding:8px;border-radius:6px;max-width:100%;margin:3px;cursor:pointer}button{text-align:left}input{width:96%}svg{width:100%;cursor:zoom-in}h1{line-height:1.15;font-size:clamp(26px,4vw,48px)}h3,b{color:var(--accent)}.call,code{display:block;background:var(--bg);border-left:4px solid #17807e;padding:9px;overflow-wrap:anywhere}.note{font-size:14px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:8px;text-align:left;border-bottom:1px solid var(--line)}th{background:#164768;color:white}dialog{width:90%;max-height:90vh;background:var(--paper);color:var(--text);border:2px solid var(--line);border-radius:8px}dialog::backdrop{background:#071b30ac}dialog svg{min-width:1150px}#entries{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:5px}#entries button{padding:14px;overflow-wrap:anywhere}.brand{letter-spacing:3px;font-weight:bold}small{display:block}a{color:var(--accent)}[hidden]{display:none!important}@media(max-width:760px){aside{position:static;width:100%;height:240px}main{margin:0}}@media print{aside,button,input,select,dialog,#entries{display:none}main{margin:0;padding:0}body,body.dark{--paper:white;--text:black;--bg:white;--accent:#123}details{border:0;break-before:page}svg,tr{break-inside:avoid}}
</style><body id=top><aside><div class=brand>AEGIS CAPITAL</div><p>Architecture explorer</p><input type=search id=query placeholder="Search text and records" aria-label="Search"><button id=theme>Light / dark</button><button id=expand>Expand all</button><a href="#top">↑ Back to top</a><a href="#registry">Explore inventories</a>''']
for ch,(t,p) in toc.items():ht.append(f'<a href="#p{p}">{ch} · {e(t)}</a>')
ht.append(f'''</aside><main><header><div class=brand>PRIVATE   /   1.0</div><h1>{title}</h1><p>{sub}</p><small>{meta}<br>{rev}</small></header><article id=registry><h2>Explore the system</h2><select id=kind aria-label="Inventory"></select><select id=status aria-label="Implementation status"></select><p id=count></p><div id=entries></div></article><div id=chapters>''')
for i,(ch,t,b) in enumerate(blocks,5):
 ht.append(f'<details id=p{i} '+('open' if i==5 else '')+'><summary>'+e(heading(ch,t))+'</summary>')
 for typ,x in b:
  if typ=='fig':ht.append('<div tabindex=0 class=zoom aria-label="Zoom diagram">'+renders[x][1]+'</div>')
  elif typ=='table':ht.append('<div class=scroll><table>'+''.join('<tr>'+''.join(f'<{tag}>{e(z)}</{tag}>' for z in row)+'</tr>' for row,tag in zip(x,['th']+['td']*len(x)))+'</table></div>')
  else:
   tag={'code':'code','h':'h3'}.get(typ,'p');ht.append(f'<{tag} class="{typ}">{e(x)}</{tag}>')
 ht.append('</details>')
bank={}
for k,v in zip(['Components','Agents and workflows','Sources','Technical debt'],['SYSTEM_INVENTORY','AGENT_INVENTORY','DATA_SOURCE_INVENTORY','TECHNICAL_DEBT_REGISTER']):
 bank[k]=list(csv.DictReader(open(v+'.csv',encoding='utf-8-sig')))
ht.append('''</div><a href="#top">↑ Back to top</a></main><dialog id=popup><button id=closeBtn>Close ×</button><div id=inside></div></dialog><script>const bank='''+json.dumps(bank).replace('<','\\u003c')+''';
const $=id=>document.getElementById(id),panels=[...document.querySelectorAll('details')],kind=$('kind'),statusBox=$('status'),input=$('query');
function openView(el){$('inside').replaceChildren(el);$('popup').showModal()}
function show(row){let div=document.createElement('div');for(let [k,v] of Object.entries(row)){let p=document.createElement('p'),b=document.createElement('b');b.textContent=k+'  ';p.append(b,document.createTextNode(v||'—'));div.append(p)}openView(div)}
for(let k in bank)kind.add(new Option(k,k));
function options(){statusBox.replaceChildren(new Option('All statuses',''));for(let x of new Set(bank[kind.value].map(r=>Object.values(r).at(-1))))statusBox.add(new Option(x,x));search()}
function search(){let q=input.value.toLowerCase().trim(),out=$('entries');out.replaceChildren();for(let r of bank[kind.value]){let vals=Object.values(r),s=vals.at(-1);if(statusBox.value&&statusBox.value!=s||!vals.join(' ').toLowerCase().includes(q))continue;let el=document.createElement('button'),sm=document.createElement('small');el.textContent=kind.value=='Components'?vals[0].split('aegis-capital/').at(-1).split('Aegis-1.0/').at(-1):kind.value=='Technical debt'?vals[0]+' · '+vals[1]:vals[0];sm.textContent=s;el.append(sm);el.onclick=()=>show(r);out.append(el)}
let n=0;for(let p of panels){p.hidden=!p.textContent.toLowerCase().includes(q);if(!p.hidden)n++;if(q)p.open=!p.hidden}$('count').textContent=out.childElementCount+' records · '+n+' sections'}
kind.onchange=options;input.oninput=statusBox.onchange=search;options();
$('theme').onclick=()=>document.body.classList.toggle('dark');$('expand').onclick=function(){let on=this.textContent=='Expand all';panels.forEach(p=>p.open=on);this.textContent=on?'Collapse all':'Expand all'};
$('closeBtn').onclick=()=>$('popup').close();document.querySelectorAll('.zoom').forEach(z=>{z.onclick=()=>openView(z.firstElementChild.cloneNode(true));z.onkeydown=e=>{if(e.key=='Enter')z.click()}});
document.querySelectorAll('aside a').forEach(a=>a.onclick=()=>{let p=$(a.hash.slice(1));if(p.tagName=='DETAILS'){input.value='';search();p.open=true;p.scrollIntoView()}});
let prev;window.onbeforeprint=()=>{prev=panels.map(p=>p.open);panels.forEach(p=>p.open=true)};window.onafterprint=()=>panels.forEach((p,i)=>p.open=prev[i]);
</script></body></html>''')
write('AEGIS_ARCHITECTURE_EXPLORER.html',''.join(ht))

