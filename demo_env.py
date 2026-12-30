"""Isolated synthetic demo: its own database and files, random passwords. --reset starts over."""
import os,sys,shutil,secrets,nilam,auth
d=nilam.ROOT/'demo_run'
if '--reset' in sys.argv: 
    for f in d.rglob('*'): f.chmod(0o700 if f.is_dir() else 0o600)  # Windows cannot delete read-only files
    if d.exists(): shutil.rmtree(d)  # fails loudly if a demo server still holds the database
d.mkdir(exist_ok=True);nilam.DB=d/'demo.db';nilam.STORE=d/'store';auth.core=nilam;q=auth.db()
if not q.execute('select 1 from user').fetchone():
    for name,role in(('coordinator','coordinator'),('reviewer','reviewer')):
        pw=secrets.token_urlsafe(12);auth.create_user(q,name,pw,role);print(name,pw,flush=True)
else: print('Accounts exist. Use --reset for new passwords and clean data.')
PORT=int(os.environ.get('DEMO_PORT',8001));print(f'http://127.0.0.1:{PORT}',flush=True);auth.ThreadingHTTPServer(('127.0.0.1',PORT),auth.Web).serve_forever()
