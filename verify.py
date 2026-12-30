"""One command for Windows, Linux or macOS: python verify.py"""
import sys,os,shutil,subprocess,platform,datetime
from pathlib import Path
os.chdir(Path(__file__).parent);env=dict(os.environ,PYTHONUTF8='1');env.pop('NILAM_VOICE',None)
out=[f'{datetime.datetime.now():%Y-%m-%d %H:%M} {platform.platform()} Python {platform.python_version()}']
out+=[f'{t}: {shutil.which(t) or "NOT FOUND"}' for t in('tesseract','pdftoppm')]
def run(*a):
    try: r=subprocess.run([sys.executable,'-W','ignore',*a],capture_output=True,text=True,encoding='utf-8',errors='replace',env=env,timeout=300)
    except subprocess.TimeoutExpired: return False,'timed out'
    return r.returncode==0,r.stdout+r.stderr
for f in sorted(Path('.').glob('test_*.py')):
    ok,text=run(str(f));out.append(f'{"PASS" if ok else "FAIL"} {f.name}')
    if not ok: out.append(text[-2500:])
ok,text=run('nilam.py','eval')
if ok: ok,text=run('score.py','data/ground_truth.csv','findings.csv','gaps.csv')
out.append(('SCORE\n' if ok else 'SCORE FAILED\n')+text)
report='\n'.join(out);failed=any(x.startswith(('FAIL ','SCORE FAILED')) for x in out);Path('VERIFY_RESULTS.txt').write_text(report,encoding='utf-8');print(report.encode('ascii','replace').decode());sys.exit(1 if failed else 0)
