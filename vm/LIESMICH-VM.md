# MusicPI in einer VM am Mac

Für Macs mit Apple-Chip (M1 oder neuer). Die VM nutzt dieselbe ARM-DAW und dieselben Plugins wie der Pi, statt der Maschine öffnet sich eine virtuelle MK3 zum Klicken.

## Einmal einrichten
1. **UTM** installieren (Mac App Store oder mac.getutm.app).
2. **Debian holen**, einer der zwei Wege:
   - **Schnell, fertiges Image:** `debian-12` aus der UTM-Galerie (naveenrajm7.github.io/utm-gallery, arm64, mit GNOME, etwa 1,8 GB). Nicht `bookworm`, das hat keinen Desktop. Benutzer und Passwort: `vagrant`. Als Erstes im Terminal `passwd` eingeben und ein eigenes Passwort setzen, das alte kennt jeder.
   - **Selbst installieren:** Debian 13 „netinst“ für **arm64** von cdimage.debian.org/debian-cd/current/arm64/iso-cd (der große Download-Knopf auf debian.org ist für Intel). Weiter mit 3 und 4.
3. Nur beim Selbstinstallieren, in UTM: Neue VM > **Virtualisieren** > Linux > die Debian-ISO wählen. 4 GB RAM, 4 Kerne, 25 GB Platte.
4. Debian installieren:
   - Root-Passwort **leer lassen**, sonst fehlt `sudo`.
   - Bei der Softwareauswahl einen Desktop (Xfce ist am leichtesten) und zusätzlich **SSH server** ankreuzen.
   - Danach die ISO in UTM auswerfen und neu starten.
5. In der VM im Terminal `hostname -I` eingeben, das ist die IP der VM (für TouchOSC).
6. In der VM, im Terminal auf dem Desktop:

       sudo apt install git
       git clone --single-branch --depth 1 -b musicpi-daw https://github.com/seren-a/musicpi_mk3 musicpi-daw
       bash musicpi-daw/vm/starten.sh

Beim ersten Mal holt das Skript die nötigen Pakete und spielt DAW und Theme ein. Vorher zeigt es eine Liste, in der du die Plugins anhakst, die gleich mitkommen (Leertaste hakt an, `a` nimmt alle, Enter bestätigt, `q` lässt alles weg). Später geht das jederzeit mit `musicpi choose` oder am Gerät. Danach öffnet derselbe Befehl nur noch das Fenster. Nach einem Update: `git pull`, dann `starten.sh --neu`.

## Bedienen
- Maus: Pads, Tasten, Regler (ziehen nach oben oder rechts, oder Mausrad darüber). Mausrad über einem Display: in einer Liste blättert es, sonst dreht es den Wert unter der Maus (ziehen geht dort auch). Im EQ ziehst du die Punkte direkt: seitlich Frequenz, hoch und runter Gain, Mausrad Q, Doppelklick aus und an. Bei Dynamics ziehst du Kurve und Linien, im BROWSER klickst du Zeilen an, Doppelklick lädt. Listen auch über NAV, auf der Tastatur die Pfeiltasten, Enter drückt den Regler. Die Beschriftung oben auf den Displays ist klickbar wie D1 bis D8. F10 zeigt die Tastenkürzel. Das Fenster lässt sich am Rand ziehen, alles wächst mit. Vollbild: oben rechts auf **F11 Full screen** klicken, zurück genauso (die Taste F11 fängt macOS oft selbst ab). Wird nur ein kleiner Teil des Mac-Bildschirms genutzt: das UTM-Fenster vergrößern oder in den Debian-Einstellungen eine höhere Auflösung wählen.
- MIDI-Geräte wie der OXI: In UTM muss die VM ohne „Apple Virtualization“ angelegt sein, dann lassen sie sich über das USB-Symbol im VM-Fenster in die VM geben (nicht geprüft). Danach SETTINGS > Clock In oder Clock Out.
- **Im Browser am Mac:** `starten.sh` nennt eine Adresse wie `http://192.168.64.5:8090`. Dort ist dieselbe Maschine, scharf in jeder Größe, mit Maus, Tastatur und Vollbild. Das Fenster in der VM muss offen bleiben. Der Ton kommt weiter aus der VM.
- Projekte: FILE öffnet die Liste. Das offene oder neueste Projekt ist markiert, D1 Load lädt es (Doppelklick oder Enter auch), D2 Save sichert das offene, D3 Save as legt ein neues an, D4 New beginnt leer. SHIFT + FILE sichert sofort.
- Klänge: BROWSER lädt in das gewählte Pad (weiß umrandet). D1 zeigt die Samples, am Anfang ist das leer, eigene kommen nach `~/maschinepi/samples`. D2 bis D4 zeigen Synths, Effekte und MIDI: anhaken mit Enter, installieren und laden mit D5.

- Ton: Meldet die DAW „No sound card“, läuft alles, aber stumm. `starten.sh` sagt beim Start, was fehlt. Hat die VM keine Soundkarte: VM ausschalten, in UTM bearbeiten und das Gerät „Sound“ hinzufügen.

## TouchOSC
- **Am Mac selbst** (einfachster Weg): TouchOSC für macOS, `ipad/MusicPI_Remote.tosc` öffnen, OSC-Verbindung 1: UDP, Host = IP der VM, Send 9000, Receive 9001. Geht mit UTMs Standardnetz („Gemeinsames Netzwerk“).
- Bluetooth: Die VM sieht das Bluetooth des Macs nicht, die Seite SETTINGS > Bluetooth bleibt dort leer.
- **Vom iPad**: Die VM muss ins WLAN. In UTM: VM bearbeiten > Netzwerk > „Bridged“, VM neu starten, neue IP nehmen. Über WLAN klappt das nicht bei jedem Router, per Netzwerkkabel am Mac eher.

## Was die VM nicht zeigt
CPU-Last und Aussetzer am Pi 4 (der Mac ist viel schneller), Latenz, die echte Maschine mit Displays und LEDs, dein Audio-Interface. Knackser in der VM sagen nichts über den Pi.

## Geprüft
Startskript, Fenster und Beenden mit der ARM-DAW in Emulation unter Linux. Die DAW braucht glibc 2.35, Debian 12 hat 2.36. Nicht geprüft: UTM, das Galerie-Image, ein frisches Debian 12 oder 13, die Paketinstallation dort.
