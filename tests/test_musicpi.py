"""The musicpi program against lists on a local server, in a home folder of its own.
Run it as root on a PC with qemu-aarch64-static; it starts the program as "nobody"."""
import hashlib,http.server,json,os,shutil,subprocess,sys,tarfile,tempfile,threading,io
T=tempfile.mkdtemp(); H=T+'/home'; W=T+'/web'; os.makedirs(H); os.makedirs(W+'/syn'); os.makedirs(W+'/fx/packages')
class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=W,**k)
    def log_message(s,*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Q); threading.Thread(target=srv.serve_forever,daemon=True).start(); U=f'http://127.0.0.1:{srv.server_port}'
ROOT=H+'/.local/share/musicpi'; shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','store'),ROOT)
E={**os.environ,'HOME':H,'MUSICPI_TEST':'1','SCHWUNG_LV2_RUN':'qemu-aarch64-static -L /usr/aarch64-linux-gnu'}; E.pop('MUSICPI_ROOT',None)
# as an ordinary user would: the program refuses root
def m(*a,ok=True):
    r=subprocess.run(['setpriv','--reuid=65534','--regid=65534','--clear-groups',sys.executable,ROOT+'/musicpi.py',*a],capture_output=True,text=True,env=E); 
    subprocess.run(['true']); assert (r.returncode==0)==ok,(a,r.returncode,r.stdout,r.stderr); return r.stdout
def owner(): subprocess.run(['chown','-R','65534:65534',T])
def put(p): d=open(p,'rb').read(); return dict(sha256=hashlib.sha256(d).hexdigest(),size=len(d))
def entry(id,name,url,p,kind='synth',**k): return dict(id=id,name=name,kind=kind,version='1.0',url=url,format='schwung',bundle=f'schwung-{id}.lv2',about='x',**put(p),**k)
for i,u in (('303','schwung-303/releases/download/v0.3.3'),('dexed','schwung-dx7/releases/download/v0.6.0')): subprocess.run(['curl','-sSLf','-o',W+f'/syn/{i}.tar.gz',f'https://github.com/charlesvestal/{u}/{i}-module.tar.gz'],check=True)
syn=dict(format=1,plugins=[entry('303','303',U+'/syn/303.tar.gz',W+'/syn/303.tar.gz'),entry('dexed','Dexed','dexed.tar.gz',W+'/syn/dexed.tar.gz',folders=['banks']),{**entry('evil','Evil','303.tar.gz',W+'/syn/303.tar.gz'),'bundle':'../../x.lv2'}])
json.dump(syn,open(W+'/syn/catalog.json','w'))
def tar(name,items):
    with tarfile.open(name,'w:gz') as t:
        for n,d in items:
            i=tarfile.TarInfo(n)
            if isinstance(d,bytes): i.size=len(d); t.addfile(i,io.BytesIO(d))
            else: i.type=tarfile.SYMTYPE; i.linkname=d; t.addfile(i)
tar(W+'/fx/packages/a.tar.gz',[('a.vst3/Contents/x.so',b'1'*50)]); tar(W+'/fx/packages/out.tar.gz',[('../../../../boo',b'1')]); tar(W+'/fx/packages/link.tar.gz',[('b.lv2/l','/etc'),('b.lv2/l/x',b'2')])
P=lambda id,f,b:dict(id=id,name=id.title(),kind='effect',version='1.0',url='packages/'+f,format='package',bundles=[b],about='',**put(W+'/fx/packages/'+f))
fx=dict(format=1,plugins=[P('a','a.tar.gz','a.vst3'),P('out','out.tar.gz','o.lv2'),P('link','link.tar.gz','b.lv2'),{**P('sum','a.tar.gz','a.vst3'),'sha256':'0'*64}]); json.dump(fx,open(W+'/fx/catalog.json','w'))
owner()
assert 'Added: syn' in m('source','add',U+'/syn/catalog.json'); m('source','add',U+'/fx/catalog.json'); assert 'evil' not in m('list')
m('install','303','dexed'); L=H+'/.lv2/'
assert os.path.exists(L+'schwung-303.lv2/plugin.ttl') and os.path.islink(L+'schwung-dexed.lv2/module/banks') and os.path.isdir(H+'/Schwung/dexed/banks')
names=open(L+'schwung-dexed.lv2/presets.txt').read().split('\n')[:-1]; assert len(names)>=32 and names[0].startswith('preset\t0\t') and os.path.exists(L+'schwung-303.lv2/presets.txt'),names[:3]
os.remove(L+'schwung-dexed.lv2/presets.txt'); assert f'{len(names)} preset names' in m('names') and open(L+'schwung-dexed.lv2/presets.txt').read().split('\n')[:-1]==names; assert '0 preset names' in m('names')
j=json.loads(m('--json','list','installed')); assert [p['id'] for p in j]==['303','dexed'] and not any(p['update'] for p in j)
assert [p['loads'] for p in j]==[['urn:schwung-lv2:303'],['urn:schwung-lv2:dexed']],j
# several at once: a bad one does not stop the others, and what was fetched ahead is gone afterwards
o=m('--json','install','a','sum','link','303',ok=False); assert '"failed_count": 2' in o and '"done_count": 1' in o,o; assert not os.path.exists(ROOT+'/tmp') or not os.listdir(ROOT+'/tmp'); m('remove','a')
# the list to tick things in, on a pretend terminal
import pty,time,select,fcntl,termios,struct
def tick(keys,size=(24,90)):
    ids=T+'/ids'; open(ids,'w').close(); owner(); pid,fd=pty.fork()
    if pid==0: os.setgid(65534); os.setuid(65534); os.environ.update(E,TERM='xterm-256color'); os.execv(sys.executable,[sys.executable,ROOT+'/musicpi.py','choose','--save',ids])
    fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack('HHHH',*size,0,0)); out=b''; end=time.time()+20; keys=list(keys); began=0
    while time.time()<end:
        if select.select([fd],[],[],.25)[0]:
            try: x=os.read(fd,65536)
            except OSError: break
            if not x: break
            out+=x; began=began or b'Which' in out
        elif began and keys: os.write(fd,keys.pop(0))
    assert os.waitpid(pid,0)[1]==0,out[-600:]; return open(ids).read().split()
D=b'\x1bOB'
r1=tick([b'a',b'\n']); assert set(r1)=={'a','out','link','sum'},r1      # what is installed already is left out
assert tick([b'/',b's',b'u',b'm',b'\n',b'a',b'\n'])==['sum']; assert tick([b'a',b'q'])==[]; assert set(tick([b'a',b'\n'],(6,30)))==set(r1)
# update keeps files the owner put there, and replaces the rest
open(L+'schwung-303.lv2/module/my.txt','w').write('mine'); os.remove(L+'schwung-303.lv2/module/help.json')
syn['plugins'][0]['version']='1.1'; json.dump(syn,open(W+'/syn/catalog.json','w')); owner(); out=m('--json','update'); assert '"ok": "Installed"' in out and out.count('"name"')==1,out
assert open(L+'schwung-303.lv2/module/my.txt').read()=='mine' and os.path.exists(L+'schwung-303.lv2/module/help.json'); assert 'up to date' in m('update')
# refused things leave nothing behind
for id,why in (('sum','not the one that was tested'),('out','should not'),('link','leads outside')): assert why in m('install',id,ok=False),id
assert not os.path.exists(T+'/boo') and not os.path.exists(L+'b.lv2') and not os.listdir(ROOT+'/tmp')
m('install','a'); assert os.path.exists(H+'/.vst3/a.vst3/Contents/x.so'); m('remove','a'); assert not os.path.exists(H+'/.vst3/a.vst3')
assert 'Did you mean: dexed' in m('install','dex',ok=False)
# a file that a newer version has replaced: the list is fetched again first
m('install','a'); tar(W+'/fx/packages/a2.tar.gz',[('a.vst3/Contents/x.so',b'2'*50)]); os.remove(W+'/fx/packages/a.tar.gz')
fx['plugins'][0]={**P('a','a2.tar.gz','a.vst3'),'version':'2.0'}; json.dump(fx,open(W+'/fx/catalog.json','w')); owner(); m('update','a'); assert open(H+'/.vst3/a.vst3/Contents/x.so').read()=='2'*50; m('remove','a')
# a broken new version leaves the old one alone
os.truncate(W+'/syn/303.tar.gz',500); syn['plugins'][0].update(version='1.2',**put(W+'/syn/303.tar.gz')); json.dump(syn,open(W+'/syn/catalog.json','w')); owner(); x=m('update',ok=False); assert 'damaged' in x; assert os.path.exists(L+'schwung-303.lv2/bridge.so')
# plugins from the package before there was a store
os.remove(ROOT+'/installed.json'); j=json.loads(m('--json','list','installed')); assert {p['id']:p['installed'] for p in j}=={'303':'0.3.3','dexed':'0.6.0'},j
m('remove','303'); assert not os.path.exists(L+'schwung-303.lv2')
# without a connection
srv.shutdown(); srv.server_close(); assert 'No connection' in m('refresh',ok=False); assert 'Dexed' in m('list')
# tags from Maschine: hand made ones count, a plain "one-shot" without any does not, and a broken file is refused
import sqlite3
d=sqlite3.connect(T+'/k.db3'); d.executescript("""create table k_sound_info(id,file_name,file_ext,file_size,device_type_flags,tempo); create table k_category(id,category,subcategory); create table k_sound_info_category(sound_info_id,category_id);
insert into k_sound_info values(1,'/Volumes/A/Pack/Ünder/BD 1.wav','wav',100,4,0),(2,'/Volumes/A/Pack/thing loop.wav','wav',200,4,0),(3,'/Volumes/A/Pack/perc.wav','wav',300,8,124.6),(4,'/x/y.nksf','nksf',1,1,0);
insert into k_category values(1,'One Shots',null),(2,'Drums','Kick'),(3,'Loops','Percussion'); insert into k_sound_info_category values(1,1),(1,2),(3,3);"""); d.commit(); d.close(); owner()
assert '3 samples, 2 of them' in m('tags',T+'/k.db3',T+'/t.tsv'); t=open(T+'/t.tsv',encoding='utf-8').read().split('\n'); assert t[0].startswith('#maschine 1 ')
assert any(x=='bd 1.wav\tVolumes/A/Pack/Ünder\t100\tO\tDrums\tKick\t0' for x in t) and 'perc.wav\tVolumes/A/Pack\t300\tL\tPercussion\t\t125' in ' '.join(t).replace('\t/','\t') and not any('thing' in x for x in t),t
open(T+'/bad.db3','wb').write(b'x'*5000); owner(); assert 'no database of Maschine' in m('tags',T+'/bad.db3',T+'/u.tsv',ok=False)
E.pop('MUSICPI_TEST'); r=subprocess.run([sys.executable,ROOT+'/musicpi.py','list'],capture_output=True,text=True,env=E); assert 'without sudo' in r.stdout
shutil.rmtree(T); print('alles gut')
