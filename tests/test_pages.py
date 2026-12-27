"""Jede Seite in jedem Theme, ohne Ausweichen auf die alte Darstellung. Dazu Tempo."""
import os,time,shots
from mk3 import themes
a=shots.app()
for name in themes.NAMES:
    themes.use(name); a['state'].nuendo_connected=False; n=len(shots.pages(a))
print(len(themes.NAMES),'Themes x',n,'Seiten ohne Fehler')
import renderer
st=a['state']
for m in ('volume','channel_strip','device'):
    st.mode=m; st.cs_page='comp' if m=='channel_strip' else 'overview'
    t=time.time()
    for i in range(60): st.tracks[0].volume=i/60; renderer.render_frame(st,a['ctrl'].pad_grid,a['ctrl'].cr_state)
    print(m,round((time.time()-t)/60*1000,1),'ms je Bild (x86)')
os._exit(0)
