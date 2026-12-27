"""Mac-Programm mit nachgebautem rtmidi gegen den echten Netzwerkteil des Pi."""
import sys,types,threading,time,os
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(R/'pi'),str(R/'mac')]
ports={}
class Port:
    def __init__(s): s.sent=[]; s.cb=None
    def open_virtual_port(s,n): ports[n]=s
    def ignore_types(s,**k): pass
    def set_callback(s,cb): s.cb=cb
    def send_message(s,m): s.sent.append(m)
sys.modules['rtmidi']=types.SimpleNamespace(MidiIn=Port,MidiOut=Port)
import maschine_link as L
from mk3 import netmidi as N
os.environ['HOME']='/tmp/h'
got=[]; N.hub.callbacks[0]=lambda e,d:got.append(e[0]); N.hub.start(0,'127.0.0.1'); L.TCP_PORT=N.hub.port
link=L.Link(); res=[]
def loop():
    while True:
        try: res.append(link.session('127.0.0.1'))
        except OSError: pass
        time.sleep(.1)
threading.Thread(target=loop,daemon=True).start(); time.sleep(.3)
ports['NuendoBridge In'].cb(([0xF0]+[1]*3000+[0xF7],0),None); time.sleep(.2); assert len(got[0])==3002
out=N.MidiOut(); out.open_virtual_port('BridgeNotes'); t=[]
out.send_message([0x90,60,100]); time.sleep(.1); assert ports['BridgeNotes'].sent==[[0x90,60,100]]
N.hub.client.close(); time.sleep(.6); out.send_message([0x80,60,0]); time.sleep(1.6); out.send_message([0x80,61,0]); time.sleep(.2)
assert [0x80,61,0] in ports['BridgeNotes'].sent,('reconnect',ports['BridgeNotes'].sent)
N.hub.goodbye(); time.sleep(.3); assert res[-1] is True
print('Mac-Link: SysEx, Noten, Wiederverbindung, Abschied ok'); os._exit(0)
