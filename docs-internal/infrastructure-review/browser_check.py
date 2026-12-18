from pathlib import Path
import subprocess,tempfile,re
page=Path(__file__).resolve().parent/'checks/aegis-page-check.html'
app=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
p=subprocess.run([str(app),'--headless','--no-first-run','--disable-background-networking','--disable-sync','--disable-extensions','--disable-gpu','--user-data-dir='+tempfile.mkdtemp(prefix='aegis-review-'),'--dump-dom',page.as_uri()],capture_output=True,timeout=45)
print(p.returncode,len(p.stdout),re.findall(b'<title>([^<]+)',p.stdout)[:1])
assert b'<title>PASS6</title>' in p.stdout
