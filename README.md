# MusicPI, seren.a-Fassung

Die DAW von [MusicPI](https://github.com/music-pi/music-pi) für Raspberry Pi und Maschine MK3, erweitert, dazu ein kleiner Laden für Plugins. Inoffiziell, nicht vom MusicPI-Projekt und nicht von Native Instruments.

Branch `musicpi-daw` in [musicpi_mk3](https://github.com/seren-a/musicpi_mk3), eigenständig, wird nicht in `main` gemergt.

| Branch | Was drin ist |
|---|---|
| **musicpi-daw** (hier) | die DAW, das Programm `musicpi`, iPad-Steuerung, alle Quellen |
| [musicpi-synths](https://github.com/seren-a/musicpi_mk3/tree/musicpi-synths) | Liste der Synths |
| [musicpi-effects](https://github.com/seren-a/musicpi_mk3/tree/musicpi-effects) | Liste der Effekte und MIDI-Effekte |

> **Stand:** in ARM-Emulation geprüft, noch nicht auf einem echten Pi mit echter Maschine.

## Installieren
Auf dem Pi, als normaler Benutzer, ohne sudo:

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/install.sh)

Beim ersten Mal kommt zuerst eine Liste, in der du die Plugins anhakst, die gleich mitkommen sollen: Leertaste hakt an, `a` nimmt alle, `/` sucht, Enter bestätigt, `q` lässt alles weg.

Vorher Projekt speichern. Die originale DAW wird gesichert, zurück geht es so:

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/daw/zurueck-zum-original.sh)

## So hängt alles zusammen
**Ein Pad ist ein Sound.** Darin liegt entweder ein Sample oder ein Synth, dazu Effekte. Eine Gruppe hat 16 davon, und das weiß umrandete Pad ist das gewählte. Alle Tasten arbeiten am gewählten Pad:

| Taste | Was passiert |
|---|---|
| Pad anschlagen | spielt den Sound und wählt ihn. SELECT + Pad wählt, ohne zu spielen |
| Gruppe A bis H | wechselt die Gruppe. Eine leere wird beim ersten Druck angelegt |
| BROWSER | lädt Sample, Synth oder Effekt in das gewählte Pad |
| KEYBOARD | die Pads werden Tasten und spielen den Sound in Tonhöhen (siehe „Pads und Displays“) |
| PAD MODE | die Pads spielen die Sounds der Gruppe |
| STEP | die Pads werden die 16 Steps dieses Sounds, bei Samples genauso wie bei Synths. Bei einem Synth stellt Regler 1 die Note des Steps ein. Mehr als 16 Steps: Pfeiltasten |
| PATTERN | alle Sounds der Gruppe untereinander. Ein Pattern gehört zur Gruppe |
| SHIFT + PATTERN | **Metre**: Raster, Tuplet, Länge und Tempo je Pad, und wie ein neues Pattern einsetzt (siehe „Polymetrik“) |
| NOTE RP | **Arp**: Arpeggiator und MIDI-Effekte des Pads, Pfeil rechts: MIDI-Filter, Linien und Pedale. SHIFT + NOTE RP schaltet den Arpeggiator an und aus |
| PLUG-IN | die Regler des Synths und der Effekte auf dem Pad. Nav drücken: auf einem oder beiden Displays. SHIFT + Nav drücken: Bilder oder Regler |
| VARIATION (virtuelle MK3: VAR/NAV) | **Look** aller Plugin-Seiten wählen (siehe „Looks“) |
| SHIFT + PLUG-IN | **Presets** des Plugins: durchblättern, laden, speichern |
| SCENE | **Scenes**: welche Gruppe welches Pattern spielt, alle zusammen umschalten |
| PERFORM | **StepFX** auf dem gewählten Pad. SHIFT + PERFORM: auf dem Master |
| CHANNEL | was in das Pad hineingeht und wohin es geht: MIDI, Audio, Sends, Ausgang |
| SHIFT + CHANNEL | **Chain**: die Plugin-Kette von Sound, Gruppe und Master, einzeln oder ganz umgehen (siehe „Plugin-Kette“) |

In älteren Projekten hatten Synths eine eigene Liste. Beim Öffnen ziehen sie mit Noten, Effekten und Automation auf freie Pads um.

## Plugin-Kette
**SHIFT + CHANNEL** zeigt links die Kette, rechts alle drei Ebenen auf einen Blick. Im Mixer geht dasselbe mit D8 „Chain“.

| Bedienung | Was passiert |
|---|---|
| D1, D2, D3 | Sound (das gewählte Pad), Gruppe, Master. Steuerkreuz links und rechts geht auch, dort kommen noch die Sends A bis D |
| Nav drehen, drücken | Plugin aussuchen, seine Seite öffnen |
| D5 oder SHIFT + Nav drücken | dieses Plugin aus und an |
| D4 **All off** | alle Effekte der Ebene umgehen, nochmal bringt genau die zurück, die vorher an waren. Das Instrument spielt weiter. Auf dem Master gehören Multiband, Colour und Limiter dazu |
| D7, D8 | Effekt dazu (oder Synth, wenn noch keiner da ist), Plugin entfernen (zweimal drücken) |
| Regler 2, Regler 5 | Plugin in der Kette verschieben, Lautstärke der Ebene |

Ist der Limiter mit „All off“ aus, fehlt der Schutz vor Übersteuerung.

### Ein Sound pro Pad oder ein Synth für die ganze Gruppe
- **Ein Sound pro Pad:** wie bisher, BROWSER lädt in das gewählte Pad.
- **Ein Synth pro Gruppe:** in der Kette D2, dann D7 „Load synth“. Alle leeren Pads der Gruppe spielen ihn dann, jedes mit seiner eigenen Note und seinen eigenen Steps. Sie tragen nur noch MIDI. Regler 7 stellt die Note des Pads ein.
- **Gemischt:** Pads mit eigenem Sound behalten ihn. Regler 6 „Pad plays“ schaltet ein Pad auf den Gruppen-Synth um.
- Effekte in der Gruppe wirken auf alles zusammen, auf Pads und Gruppen-Synth.

## Mixer ohne Maus
Steuerkreuz links und rechts wechselt den Kanal. Das Nav-Rad bewegt einen Rahmen durch Mute, Plugins, EQ, Sends und Panorama, drücken schaltet oder öffnet. Runter und hoch wechselt zwischen Master, Gruppen und Pads. D1 bis D4 wählen auch einen Kanal, D5 fügt einen Effekt ein, D6 öffnet den EQ, D7 Dynamics.

## CHANNEL: MIDI, Audio, Sends
D1 zeigt das Pad, D2 seine Gruppe. Beim Pad schalten D3 und D4 die linken Regler zwischen MIDI und Audio um.

| Regler | Was passiert |
|---|---|
| MIDI in, Channel | **When chosen**: Keyboards spielen das Pad, solange es gewählt ist. Mit einem Gerät und Kanal hört das Pad immer darauf, egal was gewählt ist |
| MIDI out, Channel | Noten und Steps des Pads spielen ein MIDI-Instrument, per USB oder Bluetooth. Auf einem leeren Pad ist das Instrument der Sound, mit einem Synth spielt es mit |
| Audio in, Input | ein Mikrofon oder Line-Eingang live auf dem Pad, links, rechts oder beides. Liegt dort ein Plugin, das zuhören kann, geht das Signal hinein |
| Volume, Output | Lautstärke. Eine Gruppe kann auf ein anderes Ausgangspaar gehen, wenn das Audio-Interface mehrere hat, dann am Master vorbei |
| Regler 5 bis 8 | Sends A bis D, hinter dem Fader. A ist am Anfang ein Hall, B ein Delay |
| D5 bis D8 | der Effekt des Sends. Ist noch keiner da, öffnet sich der Browser. BROWSER lädt einen anderen dazu |

Bluetooth-Instrumente zuerst verbinden: SETTINGS, D1.

## EQ mit der Maus
In der virtuellen MK3 lassen sich die Punkte ziehen: seitlich Frequenz, hoch und runter Gain, Mausrad Q, Doppelklick aus und an. Nav drücken wechselt zwischen einem und beiden Displays, breit liegen rechts die Gains aller vier Punkte auf den Reglern.

## Plugins
**Am Gerät:** BROWSER öffnen.

| Taste oder Regler | Was passiert |
|---|---|
| D1 bis D4, oder Nav nach links und rechts | Samples, Synths, Effekte, MIDI |
| Nav drehen oder Regler 1 | blättern, mit Shift sechs auf einmal |
| Nav drücken, oder D6 | anhaken, die Auswahl bleibt beim Wechsel der Seite |
| Regler 2 | Gruppe wählen, zum Beispiel nur Wavetable |
| Regler 3 | alles, nur Installiertes oder nur Updates zeigen |
| D8 **Groups** | die Gruppen selbst ordnen, siehe unten. BROWSER schließt die Seite |
| D7 | alles auf dieser Seite anhaken, in der gewählten Gruppe |
| D5 | alles Angehakte installieren. Ohne Haken: das eine installieren, oder in das gewählte Pad laden, wenn es schon da ist |
| D7, während es läuft | anhalten |
| Bei **Installed** und **Updates** | D5 laden oder Angehaktes aktualisieren, D6 zweimal entfernen, D7 alles aktualisieren |

Während installiert wird, kannst du weiterspielen und weitere anhaken, sie stellen sich hinten an. Ein Synth ersetzt beim Laden, was auf dem Pad liegt, mit Undo kommt es zurück. Ein Effekt kommt dahinter.

**Eigene Gruppen:** BROWSER, dann D8 **Groups**. Links liegen alle Gruppen als Karten, jede auf einem Pad, rechts steht, was in der gewählten ist.

| Taste oder Regler | Was passiert |
|---|---|
| Pad oder Regler 1 | Gruppe wählen |
| Regler 2 | die gewählte Gruppe nach vorn oder hinten schieben |
| D1, D2, D3 | neue Gruppe, umbenennen, löschen (zweimal drücken) |
| D4, oder Pfeiltasten | Synths, Effekte, MIDI-Effekte |
| Nav drehen oder Regler 5 | blättern, Nav drücken oder D5 hakt an, D6 alle |
| D7 **Move** | verschieben: danach das Pad der Zielgruppe drücken. **Original** legt sie dahin zurück, wo sie herkamen |

Mit der Maus geht es auch durch Ziehen einer Zeile auf eine Karte. Beim Löschen geht nichts verloren: Was du hineingelegt hast, kehrt in seine alte Gruppe zurück, der Rest liegt in **Other**. Die Ordnung gilt für alle Projekte und bleibt bei Updates erhalten.

**Im Terminal:**

    musicpi list synths          was es gibt
    musicpi search reverb        suchen
    musicpi choose               Liste zum Anhaken, dann alles auf einmal holen
    musicpi install plaits 303   einzelne Plugins
    musicpi install effects      alle Effekte
    musicpi update               neue Versionen aller installierten Plugins
    musicpi update daw           die DAW selbst, vorher einmal musicpi update
    musicpi remove plaits

Nach einem Update eines Plugins, das gerade geladen ist, die DAW einmal neu starten.

## Regler
Langsam drehen stellt fein ein, schnell drehen kommt weit. In Listen ist langsam gedreht jede Zeile einzeln zu erreichen, eine ruhige Umdrehung sind etwa 24. Bei Parametern ist eine ruhige Umdrehung der ganze Bereich. SHIFT + drehen ist viermal so fein und ohne Beschleunigung. Gilt für alle acht Regler auf allen Seiten.

Umstellen in SETTINGS, gilt für alle Projekte:
- **Regler 6, Knob Steps:** wie weit eine langsame Drehung kommt, von Very fine bis Very coarse.
- **Regler 8, Knob Acceleration:** wie viel schnelles Drehen dazugibt: Off, Low, Normal, High.

## Samples
Eigene Samples kommen nach `~/maschinepi/samples`, die Ordner erscheinen im Browser so, wie du sie anlegst. Die zweite Ansicht nach Kategorien (Loop, One-Shot, Drum, Kick ...) errät die DAW aus dem Dateinamen und dem Namen des Ordners direkt darüber. Tags von Hand gehen vor:

**Tags aus Maschine 2 und 3 übernehmen:** Maschine schließen, dann `komplete.db3` nach `~/maschinepi` kopieren (oder direkt in den Sample-Ordner). Auf dem Mac liegt die Datei unter `~/Library/Application Support/Native Instruments/`, im Ordner von Maschine. Die DAW liest sie von selbst ein, das dauert ein paar Sekunden. Danach sortiert sie die Kategorien nach deinen Tags, zum Beispiel One-Shots > Drums > Kick. Samples erkennt sie an Dateiname und Größe, sie dürfen also in anderen Ordnern liegen als auf dem Mac. Was Maschine nicht getaggt hat, errät sie weiterhin. An der Datenbank und den Samples ändert sie nichts. Neue Tags: die Datei einfach noch einmal kopieren. Von Hand geht es mit `musicpi tags komplete.db3`.

Die Charakter-Tags (Analog, Vinyl ...) und Tags aus Ableton liest sie nicht.

## Pads und Displays
**PAD MODE, KEYBOARD und STEP** bestimmen, was die Pads tun: Sounds, Tasten oder Steps. Das bleibt so, bis du eine andere der drei Tasten drückst, auch wenn du auf den Displays woanders hingehst. Von Haus aus verhalten sie sich wie bei Maschine:

| | SETTINGS: Show page (ab Werk) | SETTINGS: Displays stay |
|---|---|---|
| Taste | Pads wechseln, die Seite des Modus erscheint | nur die Pads wechseln |
| noch einmal | die Seite geht wieder weg, die Pads bleiben | zurück zu den Sounds |
| SHIFT + Taste | nur die Pads wechseln | die Seite erscheint mit |

- Umstellen: **SETTINGS, Regler 7** (Pad Mode Buttons). Gilt für alle Projekte.
- Ein gedrücktes Pad ist in jedem Modus hell weiß. Die Taste des Modus leuchtet hell.
- Seiten, die die Pads selbst brauchen (SCENE, AUTO, LFO, Karte), bekommen sie beim Öffnen. SHIFT + PAD MODE, KEYBOARD oder STEP nimmt sie ihnen.
- STEP auf der Arp-Seite und in StepFX schaltet deren eigene Steps.
- Neben dem Mixer zeigen die Pads bei langen Patterns den Takt, der zuletzt auf der Plugin-Seite gewählt war.

## Looks
**VARIATION** öffnet die Auswahl, noch einmal schließt sie. Nav-Rad, Pfeile oder Klick wählen, das rechte Display zeigt gleich das Plugin auf dem Pad. Der Look gilt für alle Plugin-Seiten (auch Makros, LFOs, Browser, StepFX) und bleibt über alle Projekte.

| Look | |
|---|---|
| Original | jedes Plugin in seinem eigenen Gehäuse |
| Console | dunkel und flach, dünne Linien |
| Glass | Glasscheiben vor weichem Licht |
| White, Grey, Yellow, Grey inverted, Orange inverted | Pixel-Display in einer Farbe |
| Scream, Bubblegum, Neon Kiss, Lipgloss, Pink Alarm | Pixel-Display in Pink |

- **D1 Pictures, D2 Knobs:** gezeichnete Ansicht oder Regler. Am schnellsten geht das auf der Plugin-Seite mit SHIFT + Nav drücken. Die Bilder folgen den Reglern: Filterkurve, Hüllkurve, Wellenform, Echos, Hall, EQ. Seiten ohne passendes Bild zeigen weiter die Regler.
- **D5 Plugin colours, D6 Look colours:** Console und Glass in der Farbe des Plugins oder alle gleich.
- Die Seiten der DAW selbst (Mixer, Pattern, Master) haben weiter ihre eigenen Themes in `~/maschinepi/themes`.

## SYNC: Clock, Link, Start und Stop
Am Gerät: SETTINGS, dann D3 **Sync**. Oder von der MIDI-Seite mit dem Pfeil nach rechts. Links steht, wer die Clock bekommt, rechts, wer das Tempo vorgibt und wo der Takt gerade ist.

**Wer führt** (immer genau einer):

| Taste | Was passiert |
|---|---|
| D1 **Gear leads** | ein Gerät gibt das Tempo vor, zum Beispiel der Octatrack. Regler 1 wählt es, **Any** nimmt das erste, das eine Clock schickt |
| D2 **Link leads** | Ableton Link gibt Tempo und Takt vor, also Live, ein iPad und so weiter im selben Netz. Wer hier am Tempo dreht, ändert es für alle |
| D3 **MusicPI leads** | das Tempo der DAW gilt |
| D5 **Link** | Link an und aus. Führt Link nicht selbst, bekommt es Tempo und Takt von dem, der führt, und ein geändertes Tempo in Live wird zurückgestellt |

**Start und Stop:**

| Regler oder Taste | Was passiert |
|---|---|
| Regler 2 **Its Start / Stop** | **For us as well:** Start und Stop des führenden Geräts starten auch die DAW. **Not for us:** nur das Tempo, PLAY und STOP gehören dir |
| Regler 3 **PLAY begins** | sofort, auf dem nächsten Schlag oder auf dem nächsten Takt des führenden Geräts. Nochmal PLAY nimmt es zurück |
| D4 **Beat 1 now** | falls das Gerät nur Clock schickt und kein Start: auf der Eins drücken, dann ist der Takt bekannt |

**Wer was bekommt:** Gerät mit Nav oder Regler 5 wählen.

| Regler oder Taste | Was passiert |
|---|---|
| Regler 6 **Gets**, oder Nav drücken | nichts, nur Clock, oder Clock mit Start und Stop der DAW |
| D6 **Start it / Stop it** | startet nur dieses Gerät auf dem nächsten Takt, egal was sonst läuft |
| Regler 7 **Later** | dieses Gerät in Millisekunden später oder früher. Regler 4 verschiebt alle |
| Zeile **New instruments** | was ein Gerät bekommt, das zum ersten Mal eingesteckt wird |

Auch im Stand läuft die Clock weiter, im Takt des führenden Geräts. Das führende Gerät bekommt keine Clock zurück. Alles steht in `~/maschinepi/clock.txt` und gilt für alle Projekte.

**Octatrack führt, alles andere ist unabhängig:** am Octatrack CLOCK SEND an, CLOCK RECEIVE aus, TRANSPORT SEND an, TRANSPORT RECEIVE aus. Auf der Seite D1, Regler 1 auf den Octatrack, Regler 2 auf **Not for us**. USB-MIDI kann der Octatrack nur mit einer Firmware wie octabam, sonst geht es über ein DIN-Interface.

**Link führt den Octatrack:** dort CLOCK RECEIVE an, CLOCK SEND aus. Auf der Seite D2, beim Octatrack **Clock**. Schickt ihm gleichzeitig ein anderes Gerät über DIN eine Clock, ignoriert octabam die über USB.

## Bluetooth-MIDI und WIDI
Am Gerät: SETTINGS, dann D1 **Bluetooth**.

- **MusicPI verbindet sich:** Instrument einschalten, D1 **Search**, mit Nav oder Regler 1 auswählen, D5 **Connect**. Ab dann verbindet es sich von selbst, sobald es in der Nähe ist. Der Name endet auf „Bluetooth“, sonst ist es ein MIDI-Gerät wie jedes andere.
- **MusicPI lässt sich finden:** D2 **Be found**. Dann taucht es am iPad, Mac oder in der WIDI-App als „MusicPI“ auf und wird von dort verbunden. Bleibt an, bis D2 es wieder ausschaltet.

**WIDI von CME:** Es gibt zwei Wege. WIDI Master und Jack verbindet MusicPI wie jedes Bluetooth-Instrument. Verbindet sich ein WIDI schon selbst mit einem anderen WIDI, ist es für MusicPI nicht zu finden, dann die Gruppe in der WIDI-App lösen. Oder ein WIDI Bud Pro steckt in einer USB-Buchse des Pi: Für MusicPI ist es ein USB-Gerät, das Verbinden macht es selbst. Alle Geräte einer WIDI-Gruppe bekommen dann dasselbe, also eine gemeinsame Einstellung auf der Seite SYNC.

**Schneller antworten:** `musicpi bluetooth fast` lässt Bluetooth-Instrumente alle 7,5 bis 15 ms an die Reihe kommen. Zurück mit `musicpi bluetooth normal`.

Der Installer schaltet die Bluetooth-MIDI-Funktion von PipeWire ab, sonst greifen zwei Programme nach demselben Gerät. `zurueck-zum-original.sh` macht das rückgängig.

## Der Pi als USB-Gerät
Die vier großen USB-Buchsen sind für Geräte: Maschine, Octatrack, Controller, Audio-Interface. Die USB-C-Buchse kann zusätzlich ein MIDI-Instrument für einen Mac, PC oder ein iPad sein, beides gleichzeitig:

    musicpi usb            wie es gerade ist
    musicpi usb device     USB-C wird ein MIDI-Gerät namens MusicPI (mit Neustart)
    musicpi usb power      USB-C wieder nur für Strom

Auf der Seite SYNC heißt es dann **Computer on USB-C**. Nur MIDI, kein Audio.

USB-C bleibt dabei die Strombuchse. Dann muss der Mac den Pi und alles, was daran hängt, versorgen, und das reicht oft nicht. Besser: Strom über die 5-V-Pins (HAT, USV) oder ein Adapter, der Strom und Daten auf die eine Buchse legt.

## Steps, Noten und Regler aufnehmen
| Was | Wie |
|---|---|
| Wahrscheinlichkeit eines Steps | im Pattern den Step wählen, Regler 3 **Chance**: 90 bis 10 %, oder jedes 2. oder 4. Mal (1:2, 2:2, 1:4 bis 4:4) |
| Ratchet | dasselbe mit SHIFT: 2 bis 12 Schläge in einem Step |
| Melodien | in der Piano-Roll dasselbe mit Regler 4 |
| Externe Noten | REC scharf und Play: Keyboard, OXI One oder ein anderes MIDI-Gerät spielt in das gewählte Pad, Kanal 10 in die Pads |
| Reglerbewegungen | REC und Play, dann auf der Plugin-Seite drehen. Beim Loslassen wird eine Automation daraus. |
| Parameter-Lock | auf der Plugin-Seite **STEP** drücken: die Pads sind die Steps. Einen halten und drehen, der Wert gilt nur dort. D8 löscht die Locks des gehaltenen Steps. |

Automationen und Locks gehören zu dem Pattern, in dem sie entstanden sind, auch im Song. Auf der Automation-Seite macht D6 **All patterns** daraus eine für alle. Beim Kopieren eines Patterns kommen sie mit. „Clear pattern“ löscht nur die Noten.


### Polymetrik, Polyrhythmik und Patternwechsel

**SHIFT + PATTERN** öffnet die Seite Metre für das gewählte Pad. D2 **All pads** ändert alle Pads der Gruppe zusammen, D4 **Follow group** nimmt das eigene Taktmaß wieder weg.

| Regler | |
|---|---|
| 1 Grid | 1/4 bis 1/64 |
| 2 Tuplet | gerade, 3:2, 5:4, 6:4, 7:4, 9:8 bis 13:8. Mehr oder weniger Steps in derselben Zeit: **Polyrhythmik** |
| 3 Steps | Länge des Pads. 13 Steps gegen 16: gleich schnelle Steps, andere Länge, das ist **Polymetrik**. Links steht, nach wie vielen Takten beide wieder zusammen beginnen |
| 4 Speed | 1/8x bis 4x |
| 5 New pattern | **From step 1** oder **Keep place** (läuft an derselben Stelle weiter) |
| 6, 7 | Takte und Steps pro Takt der Gruppe, für alle Pads ohne eigenes Taktmaß |

D5 bis D8 legen fest, wann ein neu gewähltes Pattern einsetzt: **Now**, **Next beat**, **Next bar** oder **Pattern end**. Bis dahin spielt das alte weiter, zu sehen und zu bearbeiten ist schon das neue. Die Einstellung gehört zur Gruppe.

Kurze Pads wiederholen sich von selbst. Noten bleiben beim Ändern von Raster oder Länge liegen, wo sie sind: Was hinter dem Ende liegt, schweigt nur und kommt mit mehr Steps zurück. Zum Ansehen eines feinen Rasters auf der Patternseite **SHIFT + Regler 2 (Zoom)**: Ein Pad steht dann für 2, 4, 8 oder 16 Steps.

## Arpeggiator und MIDI-Effekte
**NOTE RP** öffnet die Seite Arp für das gewählte Pad, D2 **All pads** ändert alle Pads der Gruppe zusammen. Jedes Pad hat seinen eigenen Arpeggiator, sie laufen unabhängig voneinander. Er verarbeitet alles, was das Pad erreicht: KEYS, Pads, MIDI-Instrumente und die Noten des Patterns. Bei einem Sample ist er ein Note Repeat, solange das Pad gehalten wird.

| Bedienung | |
|---|---|
| D3 **Arp**, D4 **Latch** | an und aus; Noten nach dem Loslassen halten |
| 1 Order | Up, Down, Up + down, Random, As played, Chord |
| 2 Rate, 3 Tuplet | 1/4 bis 1/64, dazu 3:2 bis 13:8 |
| 4 Octaves, 5 Gate | 1 bis 4; 5 bis 200 % (über 100 % überlappen die Noten) |
| 6 Start | **Song**: im Raster des Songs. **First key**: im Tempo des Songs ab der ersten Taste. **Free**: eigenes Tempo in Hz |
| 7 Steps | Länge der Schrittfolge, 1 bis 16 |
| **STEP** | die Pads sind die Schritte: antippen macht eine Pause daraus, halten und drehen verstimmt den Schritt um bis zu 24 Halbtöne |

Rechts stehen die MIDI-Effekte vor dem Klang, zuerst die auf diesem Pad, darunter alle installierten: mit dem Nav-Rad wählen, D5 oder Nav drücken fügt hinzu oder entfernt, D6 öffnet ihre Regler, D7 schaltet sie aus, D8 holt weitere. Im BROWSER sind sie weiterhin auch.

Bei der Aufnahme landen die gehaltenen Tasten im Pattern, nicht die Noten des Arpeggiators. Er spielt sie dann wieder, und die Einstellungen lassen sich später noch ändern.

## MIDI-Filter, Linien und Pedale
**NOTE RP, dann Pfeil rechts.** Drei Seiten, D1 bis D3. Die Bausteine sind nach dem Vorbild des Blokas Midihub gebaut, 38 Stück, bis zu zwölf hintereinander.

| Seite | Wofür |
|---|---|
| **Pad** | Filter und MIDI-Effekte vor dem Klang des gewählten Pads. Wird mit dem Projekt gespeichert |
| **Lines** | acht Linien von einem MIDI-Gerät zu den Pads, zu einem anderen Gerät oder in einen Bus. Pfeile wechseln die Linie. Gilt für alle Projekte |
| **Controls** | was ein Pedal oder Knopf in der DAW auslöst. Gilt für alle Projekte |

| Bedienung | Was passiert |
|---|---|
| Nav drehen, drücken | Baustein wählen, aus und an. SHIFT + drehen verschiebt ihn |
| D5 **Add**, D8 **Remove** | Baustein dazu (die Liste erklärt jeden), entfernen (zweimal drücken) |
| Regler 1 bis 8 | die Werte des Bausteins, D7 **More** zeigt die zweite Hälfte |
| D4 **Learn** | was als Nächstes hereinkommt, wird übernommen: als Eingang der Linie, als Auslöser im Baustein oder als neue Zeile unter Controls |
| D7 **Also direct** | bei einer Linie: Das Original geht zusätzlich seinen gewohnten Weg |

- **Filter:** Nachrichtenarten, Kanäle, Noten-, Velocity-, CC- und Programmbereiche
- **Umsetzen:** Kanal, Note, CC, Programm, Tonleiter, Note zu Stufe und zurück, andere Stimmungen (eigene Scala-Dateien nach `~/maschinepi/tunings`)
- **Verändern:** Transpose, Velocity, Chance, Harmonizer, Randomizer, Limiter, Rescale, Equalizer, Dispatcher, Sustain, Notenlänge, Delay, Repeater, Arpeggiator, Transform
- **Clock:** Teiler, Versatz in Clocks oder Millisekunden
- **Erzeugen:** CC-LFO, Clock, CC-Tabelle, CC/RPN/NRPN

### Pedal, das nur Programmwechsel schickt (zum Beispiel ART X-11)
1. NOTE RP, Pfeil rechts, D3 **Controls**, D4 **Learn**, auf das Pedal treten.
2. Mit Regler 5 aussuchen, was es tut: Scene, Pattern, Gruppe, Pad, Preset, Play/Stop, Record, Effekte von Sound, Gruppe oder Master umgehen, StepFX-Slot, Mute, Arp.
3. Für das ganze Board reicht eine Zeile: Regler 2 auf **All**, Regler 6 auf **Its number**. Dann ist Programm 1 Scene 1, Programm 2 Scene 2 und so weiter.

Braucht ein anderes Gerät CCs statt Programmwechsel: auf einer Linie **Program to CC** einfügen (Schalter an/aus, nur einer an, immer 127 oder die Nummer als Wert). **Program to note** spielt Noten, **Transform** macht aus allem alles.

## Scenes
Eine Scene merkt sich, welches Pattern jede Gruppe spielt. **SCENE** öffnet die Seite, die Pads sind die Scenes, unten links ist die erste.

- **Freies Pad drücken:** hält fest, was die Gruppen gerade spielen.
- **Belegtes Pad drücken:** startet die Scene. Alle Gruppen wechseln auf demselben Schlag. Bis dahin blinkt sie.
- **Nav-Rad** wählt eine Scene, ohne sie zu starten. Nav drücken oder D8 startet sie. Die Pfeiltasten blättern zu den Pads 17 bis 64.

| Bedienung | |
|---|---|
| Regler 1 bis 8 (D5 **Patterns**) | das Pattern der Gruppen A bis H. **Silent**: die Gruppe schweigt. **As it is**: sie spielt weiter, was sie gerade spielt |
| D6 **Playing**, Regler 1 und 2 | wann eine Scene startet (Now, Next beat, Next bar, End) und ob ihre Patterns bei Step 1 beginnen |
| D6 **Playing**, Regler 5 und 6 | Länge in Takten und was danach kommt: Stays, Next one, One before, First one, Any other. So laufen Scenes von selbst hintereinander |
| D1 bis D4 | Rename, Update (übernimmt, was jetzt spielt), Copy, Delete |

Wählst du auf der Patternseite von Hand ein anderes Pattern, steht bei der Scene „changed“. Update übernimmt es, ein Druck auf das Pad stellt die Scene wieder her. Im Song-Modus bestimmt der Song, was spielt.

## StepFX: acht Effekte mit eigenen Patterns
**PERFORM** öffnet StepFX auf dem gewählten Pad und legt es beim ersten Mal an, **SHIFT + PERFORM** macht dasselbe auf dem Master. D1 bis D8 sind die acht Slots, der Klang läuft von links nach rechts hindurch. Am Anfang stehen dort Drive, Filter, Bits, Warble, Motion, Repeat, Delay und Reverb, alle aus. Jeder Slot kann auch mehrmals denselben Effekt haben.

Dieselbe D-Taste nochmal wechselt die Ansicht:

| Ansicht | |
|---|---|
| **Sound** | die acht Regler des Effekts |
| **Steps** | 1 Steps (1 bis 64), 2 Grid (bis 1/64), 3 Tuplet (bis 13:8), 4 Speed, 5 Gate, 6 Plays (aus, immer, nach Steps), 7 After it (was nach einem Step mit dem Rest geschieht: abschneiden oder ausklingen), 8 Mix |
| **Effect** | mit dem Nav-Rad einen anderen Effekt wählen, Nav drücken lädt ihn. Place verschiebt den Slot |

**STEP** macht die Pads zu den Steps des gewählten Slots: antippen setzt oder löscht. **Pad halten und drehen** gibt nur diesem Step einen eigenen Wert (Lock). In der Ansicht Steps stellt dasselbe Chance und Ratchet ein. Mehr als 16 Steps: Pfeiltasten.

Neben den acht eigenen Effekten lassen sich installierte in einen Slot laden, zum Beispiel TapeDelay, Magneto, BBD Delay, Forgetful, Lozzy, Junologue Chorus, Structor oder Vocoder. Acht Regler liegen auf dem Slot, SHIFT + Regler sucht einen anderen Parameter aus. TinyVoice und Tape Echo 2 fehlen mit Absicht: Sie brauchen für einen Slot zu viel Rechenzeit, als normaler Effekt gehen sie weiterhin.

## Presets
**SHIFT + PLUG-IN** zeigt die Presets des Plugins, das gerade zu sehen ist: die eigenen und die, die es mitbringt. Das geht mit Synths, Effekten und StepFX.

| Bedienung | |
|---|---|
| Nav nach links oder rechts | lädt das vorige oder nächste, dabei weiterspielen |
| Nav-Rad, dann drücken oder D5 | wählen, dann laden |
| D1 **Own**, D2 **Factory** | nur eigene oder nur mitgelieferte |
| D3 **Save**, D4 **Save new** | überschreibt das geladene eigene oder legt ein neues an, der Name lässt sich gleich ändern |
| D6 **Rename**, D7 **Delete** | bei eigenen |
| D8 **Window** | alle Parameter des Plugins als Liste (früher SHIFT + PLUG-IN) |

Die eigenen liegen als Dateien in `~/maschinepi/presets/NAME DES PLUGINS/` und lassen sich kopieren und sichern. Ein eigenes Preset enthält den Klang und die Makros: was sie bewegen, in welchem Bereich und wo sie stehen. LFOs und Automationen bleiben beim Pad. Hat ein Preset keine Makros, bleiben die vorhandenen, wie sie sind. Bei Relay sucht das Preset die Plugins im neuen Kanal nach Namen; fehlt eins, fällt nur dieses Ziel weg. Bei Modulen, die schon installiert waren, liest die DAW die Namen beim ersten Start einmal im Hintergrund. Manche Module nennen keine Namen, dann stehen dort Nummern oder nichts.

**Helm und Vial:** Bis DAW 0.18 haben die beiden den Heimatordner für das ganze Programm verstellt. Was danach gespeichert wurde, landete unter `~/Schwung/schwung/helm-config` oder `vial-config` und war im Load-Dialog nicht zu finden. Das ist behoben, und beim ersten Start kopiert die DAW solche Projekte, Samples und Presets zurück nach `~/maschinepi`.

## Dynamics: Gate und Kompressor je Kanal
Im Mixer Kanal wählen, dann D7 **Add Dynamics**. Links die Kennlinie, Pegel und Reduktion, rechts die letzten gut zwei Sekunden: Eingang als Fläche, Ausgang als Linie, Reduktion von oben, geschlossenes Gate unten markiert. D1 und D2 wechseln zwischen Kompressor und Gate. Das Gate ist ab Werk aus (**Gate Range** aufdrehen). **Key Low Cut** nimmt Bass aus der Steuerung. Kein Look-ahead, also keine Latenz. Makros, LFOs, Automation und Locks gehen wie bei jedem Plugin.

## Relay: Makros für den ganzen Kanal
**Makros aufnehmen:** Bei Aufnahme (REC, PLAY) einen Makro-Regler drehen und loslassen. Die Bewegung wird eine eigene Automationsspur, zu sehen unter AUTO als „Macro 1“ bis „Macro 8“. Ein „A“ am Regler zeigt, dass es eine gibt. Ohne Aufnahme verschiebt Drehen dann die ganze Spur.

MACRO zeigt die acht Makros des Plugins, **SHIFT + MACRO** die des Kanals. Beim ersten Mal kommt dafür das Plugin **Relay** in den Kanal. Es klingt selbst nicht. In der Karte stehen dann alle Plugins des Kanals, ein Makro, ein LFO oder eine Automation kann Synth, Delay und Hall gleichzeitig bewegen. Die Makros der einzelnen Plugins laufen weiter, Relay kommt danach. Nochmal SHIFT + MACRO führt zurück.


## Echtzeit-Kernel
Der normale Kernel lässt den Ton manchmal kurz warten, bei kleinen Puffern knackst es dann. Der Echtzeit-Kernel von Raspberry Pi OS begrenzt dieses Warten. Er macht den Pi nicht schneller: Gegen zu viele Plugins hilft er nicht. Nur für Pi 4 und 5, in der VM bringt er nichts.

1. `musicpi realtime on` misst den jetzigen Stand, installiert den Kernel und startet ihn **ein einziges Mal**.
2. Projekt abspielen und dabei `musicpi realtime test 300`. Das misst fünf Minuten lang, wie spät das System den Ton drannimmt, und zählt die Aussetzer der DAW.
3. Alles gut: `musicpi realtime keep`. Sonst einfach neu starten, dann läuft wieder der alte.

Kommt der Pi nicht hoch, Strom ab und wieder dran, dann startet der alte Kernel. Zurück geht es jederzeit mit `musicpi realtime off`. `musicpi realtime` zeigt den Stand und alle Messungen nebeneinander.

Reihenfolge der Prioritäten: USB-Interrupts 90, PipeWire und Audio 88, Helfer der DAW 85, Pads und Tasten der Maschine 60, alles andere (Displays, Browser, Suche) ohne Echtzeit. SETTINGS zeigt Last und Aussetzer.

## Was kostet welches Plugin? Der Messlauf
```bash
musicpi measure
```
Projekt speichern, Befehl starten, Enter, weggehen. Die DAW hält solange an und startet danach von selbst wieder. Jedes installierte Plugin, jeder eingebaute Effekt, jeder Master-Effekt und einige Display-Seiten werden einzeln gemessen, ungefähr eine halbe Minute pro Stück. Alles läuft ohne Ton und jeweils in einem eigenen Prozess: Stürzt ein Plugin ab oder hängt es, steht das im Bericht, und das nächste ist dran.

| Gemessen wird | Wozu |
|---|---|
| Last mit 1, 4 und 8 Noten, bei Effekten mit Musik | was es im Alltag kostet, in Prozent eines Kerns |
| Last in der Stille danach | ob es weiterrechnet, obwohl nichts klingt |
| alle Regler zufällig verstellt | was die teuerste Einstellung kostet |
| Spitzen und zu späte Blöcke | ob es knackst, obwohl der Mittelwert gut aussieht |
| Speicher, Ladezeit, Latenz, Pegel | ob es überhaupt klingt, viel zu laut ist oder ungültige Werte liefert |

Der Bericht liegt in `~/maschinepi/measure/report.html`: Urteil je Plugin (leicht, gut, schwer, zu schwer, geht nicht), wie viele davon gleichzeitig gehen, und was sich an der DAW lohnen würde. `results.json` daneben enthält alle Zahlen. Abbrechen geht jederzeit mit Strg+C, der nächste Aufruf macht dort weiter.

- `musicpi measure master` nur ein Teil: `synth`, `effect`, `midi`, `master`, `stepfx`, `channel`, `page` oder ein Wort aus dem Namen
- `musicpi measure --again` alles neu, zum Beispiel mit anderer Puffergröße oder dem Echtzeit-Kernel
- Nur Installiertes wird gemessen. Für wirklich alle vorher `musicpi install all`.

## Im Browser bedienen
Beide Displays und die ganze Maschine im Browser, für Maus, Finger und Tastatur, auch neben der echten MK3.

1. SETTINGS drücken, D2 „Browser on“. Darunter steht die Adresse, zum Beispiel `http://192.168.2.20:8090`.
2. Diese Adresse an Mac, iPad oder Handy im selben Netz öffnen. „Displays only“ zeigt nur die beiden Displays, möglichst groß.

- EQ-Punkte, Dynamics und Listen gehen mit der Maus wie in der virtuellen Maschine: ziehen, Mausrad, Doppelklick.
- Verbindung über WLAN oder ein Netzwerkkabel. Ein USB-Kabel zwischen Mac und Pi reicht nicht, der Pi braucht seinen Anschluss für den Strom.
- **Kein Passwort.** Wer im selben Netz ist, kann mitbedienen. In fremden Netzen ausschalten (D2). Aus dem Internet werden Verbindungen abgelehnt. Ab Werk aus.
- Bis zu vier Browser gleichzeitig. Anderer Port: Zahl in `~/maschinepi/browser.txt` schreiben.
- Den Ton überträgt der Browser nicht.

## Referenzkurven
SHIFT + MIXER, Analyzer, D5 „Reference“. Knopf 2 wählt, womit verglichen wird: eine Neigung von 4,5 dB pro Oktave, ein Schnappschuss des eigenen Mixes (D6) oder ein Song. Songs (WAV, AIFF, FLAC, OGG, MP3) kommen nach `~/maschinepi/references`. Verglichen wird das Mittel der letzten zehn Sekunden, beide gleich laut gerechnet und auf eine Terz geglättet. Knopf 4 „Difference“ zeigt, wo zu viel oder zu wenig ist, Knopf 3 verschiebt die Referenz.

## Woher die Plugins kommen
Fast alle sind [Schwung](https://github.com/charlesvestal/schwung)-Module. `musicpi` lädt sie direkt beim Autor und macht daraus auf dem Pi ein LV2-Plugin (`store/schwung2lv2.py`, `store/bridge.c`). In den Listen steht die Prüfsumme genau der Datei, die im Test lief. Eine andere Datei wird nicht installiert.

- Eigene Samples, ROMs und SoundFonts liegen in `~/Schwung` und bleiben bei Updates und beim Entfernen erhalten. ROMs und Betriebssysteme sind nicht dabei.
- Eigene Listen gehen auch: `musicpi source add github.com/NAME/REPO`, ein einzelner Branch mit `github.com/NAME/REPO/tree/BRANCH`. Dort muss eine `catalog.json` liegen. Plugins sind Programme, also nur Quellen eintragen, denen du traust.

## Für Bastler
- `patch/`: alle Änderungen gegen [music-pi/daw](https://github.com/music-pi/daw), Commit `6ea0bc9`, und an der Tracktion Engine
- `daw/lua/`: Seiten und E16-Steuerung als Lua-Skripte ([Anleitung](daw/lua/LIESMICH-LUA.md))
- `ipad/`: TouchOSC-Layout und Protokoll, `vm/`: alles in einer VM am Mac ausprobieren
- `tools/refresh.py`: prüft den ganzen Schwung-Katalog und schreibt die beiden Listen. Läuft zweimal pro Woche von selbst.
- `tools/pack.py`: packt eigene Plugins und die DAW
- `tools/check_catalog.py`: passt eine Liste zu ihren Dateien?
- `tests/`: Test für `musicpi`

## Pflegen
Der Pi sieht nur, was in `catalog.json` steht und in `dist/` liegt. Geänderte Quellen allein kommen also noch nicht an.

- **Programm `musicpi` geändert (`store/`):** `python3 tools/pack.py . store 1.5.1 app "musicpi" "The program behind the store and the bridge for Schwung modules" store --app`
- **DAW neu gebaut:** `maschinepi`, `themes`, `lua` und die Lizenzdateien in einen Ordner `daw` legen (Aufbau wie im letzten Paket in `dist/`), dann `python3 tools/pack.py . daw 0.28.1 app "MusicPI DAW" "The DAW with store, plugin pages, macros, LFOs, automation, channel dynamics, master page, MIDI clock and Bluetooth MIDI" PFAD/daw daw/installieren.sh daw/zurueck-zum-original.sh --app`. Das Programm muss mit glibc 2.36 auskommen. Den Patch in `patch/` dazu erneuern.

Lizenz: GPL-3.0. Jedes Plugin hat seine eigene, sie steht in der Liste.
