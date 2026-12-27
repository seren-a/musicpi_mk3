"""Ende-zu-Ende: echte HID-Pakete → Pi-Programm → TCP → echtes Cubase-Skript (nachgebaute API)."""
import json,os,queue,socket,struct,subprocess,sys,threading,time
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R/'pi')); sys.path.insert(0,str(R/'tests'))
os.environ['HOME']='/tmp/h-e2e'; os.makedirs('/tmp/h-e2e',exist_ok=True)
import shots
from mk3 import protocol as P, netmidi
a=shots.app(); st=a['state']; push=a['push']; push.hw.read=lambda:time.sleep(.1)
assert a['link'].start() and a['ctrl'].start(); push.start_io(); netmidi.hub.start(0,'127.0.0.1')
node=subprocess.Popen(['node',str(R/'tests/cubase_mock.js'),str(R/'cubase/MusicPI_MaschineMK3.js')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
sock=socket.create_connection(('127.0.0.1',netmidi.hub.port)); notes=[]; seen=[]; errors=[]
def from_cubase():
    for l in node.stdout:
        o=json.loads(l)
        if 'midi' in o: sock.sendall(netmidi.pack(0,bytes(o['midi'])))
        elif 'cmd' in o or 'host' in o: seen.append(o)
        elif 'error' in o or 'fatal' in o: errors.append(o)
def to_cubase():
    for port,data in netmidi.read_packets(sock):
        if port==1 and data and data[0]!=0xF0: node.stdin.write(json.dumps(list(data))+'\n')
        elif port==2: notes.append(list(data))
for f in (from_cubase,to_cubase): threading.Thread(target=f,daemon=True).start()
BIT={v:k for k,v in P.BUTTON_BITS.items()}; held=set(); cnt=[0]*9; strip=0
def report():
    d=bytearray(42); d[0]=1; d[1:11]=sum(1<<BIT[n] for n in held).to_bytes(10,'little'); d[11]=cnt[0]%16
    struct.pack_into('<8H',d,12,*[c%1000 for c in cnt[1:]]); struct.pack_into('<H',d,30,strip); push.feed(bytes(d))
def tap(n,wait=.12): held.add(n);report();time.sleep(.03);held.discard(n);report();time.sleep(wait)
def turn(i,d): cnt[i]+=d; report(); time.sleep(.15)
def pad(slot,kind,v):
    d=bytearray(64); d[0]=2; d[1]=P.PAD_SLOTS.index(slot); d[2]=kind|(v>>8); d[3]=v&255; push.feed(bytes(d))
def hit(slot): pad(slot,0x10,1500); time.sleep(.05); pad(slot,0x30,0); time.sleep(.05)
n=0
def check(what,ok):
    global n; n+=1; print(('ok   ' if ok else 'FAIL ')+what,flush=True)
    if not ok: check.bad.append(what)
check.bad=[]
def cmd(c): return any(o.get('cmd')==c for o in seen)
def hostp(p): return [o for o in seen if p in o.get('host','')]
def expect(what,action,test): seen.clear(); notes.clear(); action(); time.sleep(.25); check(what,test())
report(); t=time.time()
while not st.nuendo_connected and time.time()-t<12: time.sleep(.1)
check('Verbindung: Herzschlag vom Cubase-Skript',st.nuendo_connected)
time.sleep(3.2); shots.fill(st)
expect('PLAY',lambda:(tap('PLAY',.4)),lambda:bool(hostp('mStart')) )
expect('STOP',lambda:tap('STOP'),lambda:bool(hostp('mStop')))
expect('RESTART = zum Anfang',lambda:tap('RESTART'),lambda:cmd('Transport / Return to Zero'))
expect('SHIFT+RESTART = Loop',lambda:(held.add('SHIFT'),tap('RESTART',.6),held.discard('SHIFT'),report()),lambda:bool(hostp('mCycle')))
expect('TAP = Metronom',lambda:tap('TAP'),lambda:bool(hostp('mMetronomeActive')))
v0=st.tracks[2].volume
expect('Regler 3 = Lautstärke Spur 3',lambda:turn(3,60),lambda:bool(hostp('mVolume')) and st.tracks[2].volume!=v0)
expect('MUTE-Reihe: GROUP A',lambda:(tap('GROUP A')),lambda:bool(hostp('mMute')))
expect('DISPLAY 5 wählt Spur 5',lambda:tap('DISPLAY 5',.5),lambda:bool(hostp('mSelected')) and st.selected_track_index==4)
expect('Pad 1 spielt Note',lambda:hit(0),lambda:len(notes)==2 and notes[0][0]==0x90 and notes[1][0]==0x80)
a['ctrl'].pad_grid.set_scale(0); a['ctrl'].pad_grid.set_root(0)
expect('Pads 1–8 = C-Dur-Leiter',lambda:[hit(i) for i in range(8)],lambda:[m[1]%12 for m in notes if m[0]==0x90]==[0,2,4,5,7,9,11,0])
tap('CHORDS')
expect('CHORDS: Pad 2 = d-Moll-Dreiklang',lambda:hit(1),lambda:[m[1]%12 for m in notes if m[0]==0x90]==[2,5,9] and sum(m[0]==0x80 for m in notes)==3)
tap('CHORDS');tap('CHORDS');tap('CHORDS')
check('Akkorde wieder aus',a['extra'].chord==0)
tap('PAD MODE'); expect('PAD MODE: Drum ab C1',lambda:hit(0),lambda:notes and notes[0][1]==36)
check('Drum-Seite merkt den Anschlag',a['extra'].page=='drums' and a['extra'].hits[-1][0]==36)
expect('GROUP A schaltet hinter der Drum-Seite nichts',lambda:tap('GROUP A'),lambda:not hostp('mMute'))
tap('KEYBOARD'); check('KEYBOARD zeigt Skalenseite',a['extra'].page=='scale' and not a['ctrl'].pad_grid.drum_mode)
turn(1,48); check('Skalenseite: Regler 1 ändert Grundton',a['ctrl'].pad_grid.root_note!=0)
tap('DISPLAY 3'); check('Skalenseite: Dorisch',a['ctrl'].pad_grid.scale_name=='Dorian')
tap('MIXER'); check('MIXER verlässt Skalenseite',a['extra'].page is None and st.mode=='volume')
expect('SHIFT+Pad 5 = Quantize',lambda:(held.add('SHIFT'),report(),hit(4),held.discard('SHIFT'),report()),lambda:cmd('MIDI / Quantize') and not notes)
expect('SHIFT+Pad 1 = Undo',lambda:(held.add('SHIFT'),report(),hit(0),held.discard('SHIFT'),report()),lambda:cmd('Edit / Undo'))
tap('EVENTS'); expect('EVENTS-Menü: Quantize',lambda:tap('DISPLAY 1'),lambda:cmd('MIDI / Quantize'))
expect('EVENTS-Menü: Duplicate',lambda:tap('GROUP C'),lambda:cmd('Edit / Duplicate')); tap('EVENTS'); check('Menü zu',st.expand_menu is None)
tap('FILE'); expect('FILE-Menü: Instrument',lambda:tap('GROUP B'),lambda:cmd('AddTrack / Instrument'))
tap('CHANNEL'); check('CHANNEL = Channel Strip',st.mode=='channel_strip' and st.expand_menu is None)
tap('PLUG-IN',.4); check('PLUG-IN = Inserts',st.mode=='inserts')
tap('SAMPLING'); check('SAMPLING = Sends',st.mode=='sends'); tap('SAMPLING'); check('nochmal = Pan',st.mode=='pan')
tap('MACRO'); check('MACRO = Quick Controls',st.mode=='device'); tap('VOLUME'); check('VOLUME = Control Room',st.mode=='controlroom')
tap('SETTINGS'); check('SETTINGS = Setup',st.mode=='setup'); tap('MIXER')
expect('Rad = Cursor',lambda:turn(0,1),lambda:any('cmd' in o for o in seen))
tap('ARRANGER'); expect('ARRANGER: Pad 13 = Zoom',lambda:hit(12),lambda:any('oom' in o.get('cmd','') for o in seen)); print('    ',seen[:3])
tap('KEYBOARD'); check('KEYBOARD beendet Navigation',not st.nav_active); tap('KEYBOARD'); tap('MIXER')
tap('PERFORM'); 
def sw():
    global strip
    strip=512; report(); time.sleep(.1); strip=0; report()
expect('PERFORM: Touchstrip = Lautstärke',sw,lambda:bool(hostp('mVolume')))
check('LEDs: 62+41 Werte, im Bereich',push.hw.led and [len(r) for r in push.hw.led]==[63,42] and all(max(r[1:])<=127 for r in push.hw.led))
check('Beide Displays bespielt',sorted(push.hw.disp)==[0,1] and all(len(p)==261120 for p in push.hw.disp.values()))
from mk3 import themes
tap('KEYBOARD'); time.sleep(.2); cobalt=push.hw.led[1][-16:]
tap('VARIATION'); check('VARIATION zeigt Themes',a['extra'].page=='theme')
tap('DISPLAY 2'); check('DISPLAY 2 = Hot Pink, gespeichert',themes.current['name']=='Hot Pink' and 'Hot Pink' in themes.FILE.read_text())
time.sleep(.2); check('Pad-Farben folgen dem Theme',push.hw.led[1][-16:]!=cobalt)
themes.use('Cobalt'); themes.load(); check('Theme nach Neustart wieder da',themes.current['name']=='Hot Pink')
tap('VARIATION'); check('VARIATION schließt',a['extra'].page is None)
check('Keine Zeichenfehler im Betrieb',a['extra'].draw_error is None)
held.update(('SHIFT','SETTINGS'));report();time.sleep(1.8)
check('SHIFT+SETTINGS halten = Startmenü',a['done'].is_set() and a['result']['code']==42)
print('Skriptfehler (Mock):',{e.get('error',e.get('fatal'))[:160] for e in errors})
print(n,'Prüfungen,',len(check.bad),'Fehler',check.bad); node.kill(); os._exit(bool(check.bad))
