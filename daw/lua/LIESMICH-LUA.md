# Seiten und E16 selbst ändern

Knopf-Seite, Makros, Karte, Ziele, LFO, Optionen, Automation und die Bedienung des OXI E16 sind Lua-Skripte. Die Fassungen hier sind in die DAW eingebaut. Zum Ändern eine Datei nach `~/maschinepi/lua/` kopieren und dort bearbeiten:

    mkdir -p ~/maschinepi/lua
    cp ~/maschinepi/lua-vorlagen/waves.lua ~/maschinepi/lua/

**Speichern reicht**, nach etwa einer Sekunde ist es da, ohne Neustart. Bei einem Fehler steht Datei, Zeile und Meldung auf dem Display, der Ton läuft weiter. Datei löschen = eingebaute Fassung ist zurück.

| Datei | Inhalt |
|---|---|
| `waves.lua` | eigene LFO-Wellen, bis zu 16 |
| `identity.lua` | je Plugin Farben, Symbol, Familie, Hauptregler und Bereiche der Karte |
| `kit.lua` | Zeichenhilfen und die Knopfformen (`knobs.name = function(x, y, r, n, c, L)`) |
| `e16.lua` | Belegung des OXI E16, oben in der Tabelle `setup` |
| `page_*.lua` | je eine Seite |
| `looks.lua` | die Looks: Farben je Look. Ein eigener ist eine Zeile in `M.list`; mit `pixel = { aus, an, akzent }` wird es ein Pixel-Display |
| `picture.lua` | die Bilder auf den Plugin-Seiten. `rules` ordnet Parameternamen einem Bild zu, `M.own` legt eins für ein bestimmtes Plugin fest |
| `scene_*.lua` | gezeichnete Ansicht statt der runden Knöpfe. In `identity.lua` beim Plugin `scene = "name"` eintragen, dann malt `scene_name.lua` mit `draw(side)` den Bereich über den Werten (bis y = 228). |
| `main.lua`, `state.lua` | Verteiler und was gerade gewählt ist |

## Elektron-Regler umschalten
In `identity.lua` oben bei `families`, Zeile `elektron`: `knob = "zahl"` ist der Kreis mit Zeiger, `knob = "balken"` der große Wert mit Balken. Jede andere Knopfform aus `kit.lua` geht auch.

## Eigene Welle
    { name = "Meine", f = function(p, s) return math.sin(2 * math.pi * p) ^ 3 end },
`p` läuft von 0 bis 1 durch den Zyklus, `s` ist der Regler Shape von -1 bis 1. Heraus kommt -1 bis 1.

## E16
Per USB anschließen, die DAW schaltet ihn in den Remote-Modus. Der Remote-Modus steckt in der normalen Firmware von OXI, im Menü des E16 taucht er nicht auf. Am besten vorher in der OXI App auf die neueste Fassung aktualisieren (gebaut nach dem Protokoll vom September 2026, Firmware 1.2.0).
- 16 Regler = die 16 Parameter des Bereichs, gleiche Plätze wie die Pads in der Karte
- Shift halten + Regler drücken: Bereich wählen. Shift kurz: Makros und LFOs. Shift halten + drehen: fein
- Drücken: Standardwert. Bei offener Karte: zuweisen oder lösen

Eigene Belegung: in `setup.layouts` steht je Regler `"param"` (Platz im Bereich), `"macro3"`, `"lfo2"` oder ein fester Parameter wie `"=cutoff"`. Weitere Listen = weitere Ebenen, Shift schaltet durch.

## Was Skripte aufrufen können
Zeichnen, ein Display hat 480 x 272 Pixel, Farben als `0xRRGGBB`:
`g.rect(x,y,w,h,farbe,rundung)` `g.frame(…,rundung,breite)` `g.line(x1,y1,x2,y2,farbe,breite)` `g.circle(x,y,r,farbe,ringbreite)` `g.arc(x,y,r,von,bis,farbe,breite)` `g.path({x,y,…},farbe,breite)` `g.fill({x,y,…},farbe)` `g.text(x,grundlinie,größe,text,farbe,ausrichtung,fett,maxbreite)` `g.width(text,größe,fett)` `g.mix(a,b,anteil)` `g.alpha(farbe,deckung)` `g.glow(x,y,r,farbe)` (weiches Licht) `g.pixel(aus,an,akzent)` (ab hier halbe Auflösung mit zwei Farben: Grau wird zum Punktmuster, reines Rot zum Akzent)

Plugin, Werte immer 0 bis 1, Parameter ab 1 gezählt:
`pi.plugin()` `pi.params()` `pi.base(p)` `pi.live(p)` `pi.rest(p)` `pi.set(p,wert)` `pi.default(p)` `pi.states(p)` (Zahl der Stellungen, nil bei stufenlosen) `pi.text(p,wert)` `pi.step(name)` (neuer Rückgängig-Schritt) `pi.toast(text)` `pi.next_plugin(1)` `pi.setting(name,text)` (im Projekt) `pi.keep(name,text)` (für alle Projekte, in `~/maschinepi/pages.txt`) `pi.time()` `pi.playing()` `pi.redraw()` `pi.animate(true)` `pi.pattern()` `pi.steps()` `pi.record(p,schritt,finger)` `pi.let_go(p)` `pi.recording()`

Modulation:
`mod.targets("macro",1)` `mod.assign("lfo",1,p,{amount=.3})` `mod.release("lfo",1,p)` `mod.macro(1,wert)` `mod.lfo(1,tabelle)` `mod.lfo_now(1)` `mod.wave(l,1,von,bis,anzahl)` `mod.waves()` `mod.rates()` `mod.lanes()` `mod.lane(p,spur)` (p = -1 bis -8: Spur eines Makros) `mod.lane_all(p,true)` (für alle Patterns) `mod.lane_gap(spur,a,b,schläge,raster,nachziehen)` `mod.lane_length(spur,schläge)` `mod.lane_add(spur,abstand,wert)` `mod.lane_curve(spur,ersatz,anzahl)` `mod.beat(p)` `mod.lock(p,step,schritt)` `mod.locks(step)` `mod.unlock(step)`

MIDI: `midi.claim("Teil des Gerätenamens")` `midi.connected()` `midi.send(bytes)`. Andere Controller gehen also auch, eine Fläche ist eine Tabelle mit `midi(bytes)`, `tick()`, `plugged()`, `unplugged()`, `goodbye()`. Es kann immer eine Fläche zur Zeit laufen.

Dynamics: `dynamics.now(n)` (die letzten n Einträge zu 10 ms: `input`, `output`, `reduction`, `gate`), `dynamics.curve(von,bis,n)`.

Bluetooth-MIDI: `bluetooth.state()` `bluetooth.run("scan")`, auch `"stop"`, `"connect"`, `"disconnect"` und `"forget"` mit dem Pfad des Gerätes.

Dateien, Netz und Systembefehle sind für Skripte gesperrt.
