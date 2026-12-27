"""Zeichnet alle Seiten mit Beispieldaten: python3 tests/shots.py ORDNER [Theme]"""
import os,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R/'pi'))
import run
from mk3 import protocol as P, themes
class Fake:
    palette=P.FALLBACK_PALETTE
    def __init__(s): s.led=None; s.disp={}
    def read(s): return None
    def leds(s,r): s.led=r
    def display(s,i,p): s.disp[i]=p
def app(): return run.build(Fake())
def fill(st):
    from state import TrackInfo
    names=['Kick','Snare','Bass 303','Lead Vox','Backing Vocals','Pads','FX Return','Mono Voice','Room','Drums','Strings']
    cols=[(230,90,110),(230,90,110),(240,170,60),(90,190,230),(90,190,230),(170,120,230),(120,200,120),(240,120,200),(120,120,120),(240,170,60),(170,120,230)]
    st.total_tracks=len(names); st.nuendo_connected=True
    for i,n in enumerate(names):
        while len(st.tracks)<=i: st.tracks.append(TrackInfo(len(st.tracks)))
        t=st.tracks[i]; t.name=n;t.color=cols[i];t.populated=True;t.volume=[.78,.7,.62,.75,.5,.55,.4,.68,.3,.6,.7][i]
        t.volume_db=[0.4,-3.1,-6.2,-1.0,-12.0,-9.4,-16.8,-3.9,-20,-5,-3][i]
        t.pan=[0,.1,0,0,-.5,.6,0,.2,0,0,0][i]; t.vu_meter=[.6,.02,.5,.3,.08,.1,.03,.2,0,0,0][i]
    st.tracks[1].is_muted=True; st.tracks[3].is_armed=True; st.tracks[2].is_solo=True; st.tracks[3].automation_read=True
    st.selected_track_index=3
def fill_more(st):
    st.send_names=['Hall','Plate Vocal','Delay 1/8','Parallel Comp']+['']*4; st.send_levels=['-6.0 dB','-12.5 dB','-oo','0.0 dB']+['']*4
    st.send_on=[True,True,False,True]+[False]*4; st.send_prepost=[False,False,False,True]+[False]*4
    q=st.tracks[3].quick_controls
    for i,(n,v,d) in enumerate([('Drive',.35,'35 %'),('Low Cut',.2,'82 Hz'),('Air',.6,'+3.1 dB'),('De-Ess',.4,'-18.0 dB'),('Reverb Mix',.195,'19.5 %'),('Predelay',.1,'12 ms'),('Width',.5,'100 %'),('Output',.75,'0.0 dB')]): q[i].name=n;q[i].value=v;q[i].display_value=d
    st.current_insert_names=['Pro-Q 4','Magneto II','Standard Compressor','Valhalla VintageVerb']+['']*12; st.current_insert_active=[True,True,False,True]+[False]*12
    cs=st.channel_strip
    for mod,name,on in ((0x10,'Noise Gate',1),(0x11,'Standard Compressor',1),(0x12,'DeEsser',0),(0x13,'Magneto II',1),(0x14,'Brickwall Limiter',1)):
        s=cs.slots[mod]; s.plugin_name=name; s.on=bool(on); s.bypassed=not on; s.params[0]={'value':127*on}
    for i,(n,d,v) in enumerate((('Threshold','-20.0 dB',60),('Ratio','2.00:1',32),('Attack','1.0 ms',10),('Release','500 ms',64))): cs.slots[0x11].params[i+1]={'name':n,'display':d,'value':v}
    cs.slots[0x11].params[6]={'name':'Make-Up','display':'3.0 dB','value':40}; cs.slots[0x11].params[5]={'name':'Au-Rel','display':'On','value':127}; cs.slots[0x11].params[7]={'name':'Au-Mk','display':'Off','value':0}
    for b,(on,ty,g,f,q) in enumerate([(1,.1,.62,.3,.2),(1,.5,.35,.5,.4),(0,.5,.5,.7,.3),(1,.9,.58,.87,.2)]):
        for k,v in zip((5,6,7,8,9),(on,ty,g,f,q)): st.da_strip_toggle_values[('EQ',k+b*6)]=v
        cs.eq[(b+1)*0x10+4]={'display':'On' if on else 'Off'}
    st.da_strip_toggle_values[('EQ',0)]=0; st.eq_selected_band=1
    st.eq_band_cache=[{'freq':110,'gain':4,'q':1,'type':'low shelf'},{},{'freq':2500,'gain':0,'q':1,'type':'peak'},{'freq':9000,'gain':5,'q':1,'type':'high shelf'}]
    cs.prefilter.update({0:{'display':'0.0 dB','value':64},5:{'display':'80.0 Hz','value':40},6:{'display':'On','value':127},2:{'display':'16000 Hz','value':110},3:{'display':'Off','value':0},1:{'display':'Off','value':0},0x7f:{'display':'Off','value':0}})
def shot(a,name,out):
    e=a['extra']; e.draw_error=None
    f=sys.modules['renderer'].render_frame(a['state'],a['ctrl'].pad_grid,a['ctrl'].cr_state)
    assert e.draw_error is None,(name,e.draw_error)
    if out: f.image.save(f'{out}/{name}.png')
    return f.image
def pages(a,out=None):
    st=a['state']; e=a['extra']; g=a['ctrl'].pad_grid; ims=[]
    def s(n): ims.append((n,shot(a,n,out)))
    s('waiting'); fill(st); fill_more(st); s('mixer'); st.mode='pan'; s('pan'); st.mode='sends'; s('sends')
    st.mode='device'; s('quick'); st.mode='channel_strip'; st.cs_page='overview'; s('strip'); st.cs_page='comp'; s('comp'); st.cs_page='gate'; s('gate')
    st.insert_param_values=['','Peak','420 Hz','1.4','-6.5 dB','','','']; st.insert_param_names=['Band','Type','Freq','Q','Gain','LC','HC','Pre']; st.cs_page='eq'; s('eq')
    st.mode='inserts'; s('inserts'); st.insert_params_mode=True; st.insert_param_names=['Frequency','Gain','Q','Shape','Slope','Dynamic Range','Mix','Output Level']; st.insert_param_values=['1.20 kHz','-3.0 dB','1.41','Bell','24 dB/oct','-6.0 dB','100 %','0.0 dB']; s('plugin'); st.insert_params_mode=False
    st.mode='browser'; st.browser_phase='slot_select'; s('slots'); st.browser_phase='plugin_list'; st.browser_list_ready=True; st.browser_collection_name='Default'
    st.browser_plugins=[dict(name=n,vendor=v,sub_categories=c) for n,v,c in [('Compressor','Steinberg','Fx|Dynamics'),('Frequency 2','Steinberg','Fx|EQ'),('Magneto II','Steinberg','Fx|Distortion'),('Pro-C 3','FabFilter','Fx|Dynamics'),('Pro-Q 4','FabFilter','Fx|EQ'),('Quadrafuzz v2','Steinberg','Fx|Distortion'),('Raum','Native Instruments','Fx|Reverb'),('REVerence','Steinberg','Fx|Reverb'),('Spectral Panner','Example Audio','Fx|Spatial'),('Tube Compressor','Steinberg','Fx|Dynamics'),('ValhallaRoom','Valhalla DSP','Fx|Reverb')]]
    st.browser_selected=6; s('browser'); st.mode='volume'
    e.page='scale'; e.chord=1; g.set_scale(2); g.set_root(1); e.sounding={49:[49,52,56]}; g.pad_pressed[7][0]=True; s('scale'); g.pad_pressed[7][0]=False; e.sounding={}
    g.note_layout='drum'; g._update_note_map(); e.hits=[(36+(i*5)%16,40+(i*37)%88) for i in range(24)]; e.page='drums'; s('drums'); e.page='theme'; s('themes'); e.page=None
    st.expand_menu='edit'; s('edit'); st.expand_menu='addtrack'; s('addtrack'); st.expand_menu='play'; s('playmenu'); st.expand_menu=None
    st.nav_active=st.master_held=True; s('nav'); st.nav_active=st.master_held=False
    st.mode='controlroom'; s('controlroom'); st.mode='midicc'; s('midicc'); st.mode='setup'; s('setup'); st.mode='xy'; s('xy'); st.mode='track'; s('track'); st.mode='volume'
    return ims
if __name__=='__main__':
    from PIL import Image
    out=sys.argv[1]; os.makedirs(out,exist_ok=True); a=app()
    if len(sys.argv)>2: themes.use(sys.argv[2])
    ims=pages(a,out); n=(len(ims)+1)//2
    s=Image.new('RGB',(1940,n*284),(90,90,90))
    for i,(_,im) in enumerate(ims): s.paste(im,((i%2)*975,(i//2)*284))
    s.crop((0,0,1940,7*284)).save(f'{out}/sheetA.png'); s.crop((0,7*284,1940,n*284)).save(f'{out}/sheetB.png'); os._exit(0)
