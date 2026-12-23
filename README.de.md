# GNOME Scaling Fix: echte Auflösung für X11-Spiele

[English](README.md)

Bei einer krummen Skalierung (125 %, 133 %, 150 % …) lässt GNOME X11-Programme
und -Spiele in einer viel höheren Auflösung rendern, als der Monitor hat, und
rechnet das Bild danach wieder herunter. Mit diesem Patch sehen sie die echte
Auflösung. Die Messwerte stehen in der [englischen README](README.md).

## Benutzung

Benötigt GNOME unter Wayland und eine dieser Distributionen:

| Distribution | GNOME | Getestet |
|--------------|-------|----------|
| Arch-basiert (mit `base-devel` und `git`) | 51 | CachyOS, auf einem echten Desktop |
| Fedora 45 | 51 | im Container, noch nicht mit echtem Desktop und Spielen |
| Fedora 44 | 50 | im Container, noch nicht mit echtem Desktop und Spielen |

Abbild-basierte Systeme wie Silverblue und Bazzite werden nicht unterstützt.

### App

```bash
curl -fsSL https://raw.githubusercontent.com/Pixel-Test/gnome-scaling-fix/main/install.sh | bash
```

Das fügt „Skalierungs-Fix“ zur App-Übersicht hinzu und ändert nur Dateien in
deinem persönlichen Ordner. Aus einer Kopie dieses Projekts heraus macht
`./app-setup install` dasselbe.

Sie zeigt deine Bildschirme, deren Skalierung und was Spiele sehen, und
installiert oder entfernt den Fix per Klick. Das Menü der App oder
`./app-setup uninstall` entfernt die App wieder.

Die App aktualisiert sich nach der Anmeldung und einmal am Tag selbst aus den
Veröffentlichungen dieses Projekts. Das lässt sich in der App ausschalten. Ändert
eine neue Version den Fix selbst, fragt sie dich vorher.

### Terminal

```bash
./mutter-fractional-fix install   # bauen, testen und installieren
./mutter-fractional-fix remove    # Originalpaket wiederherstellen
./mutter-fractional-fix status
```

Ohne Angabe erscheint ein Menü.

**Nach dem Installieren oder Entfernen ab- und wieder anmelden**, bis dahin läuft
GNOME mit der vorherigen Version weiter.

`install` baut die Mutter-Version deiner Distribution mit
[einem Patch](patches) neu und testet sie vor der
Installation in einer eigenen, unsichtbaren Sitzung. Schlägt etwas fehl, wird
nichts installiert.

## Gut zu wissen

- **Updates ersetzen den Fix.** Ein Mutter-Update bringt das Originalpaket
  zurück, führe dann `install` noch einmal aus. Für eine neue
  Mutter-Version kann ein angepasster Patch nötig sein.
- **Nach einem Mutter-Update** merkt die App, dass der Fix fehlt, schickt eine
  Benachrichtigung und baut ihn mit einem Klick wieder ein. Passt der Patch noch
  nicht zur neuen Version, sagt sie das und verändert nichts.
- **Scharfe X11-Fenster.** Mutter richtet nur Wayland-Fenster an echten Pixeln
  aus. Der Patch macht das auch für X11-Fenster, sonst wären sie bei krummen
  Skalierungen unscharf. Bei mehreren Monitoren mit verschiedener Skalierung sind
  nur die mit der höchsten ganz scharf.
- **Größe von X11-Programmen.** GNOME meldet X11-Programmen nur ganze Stufen,
  Steam und andere wären bei 125 % oder 133 % deshalb zu klein. `app-setup` richtet
  darum einen kleinen Hintergrunddienst ein, der den exakten Wert meldet. In der
  App gibt es dafür einen Schalter. Starte betroffene Programme nach einer
  Änderung neu.
- **Skalierung ändern, während Programme offen sind.** Die Fenster bleiben scharf,
  starte X11-Programme aber neu, damit die Größe stimmt. Bis dahin kann bei
  Fenstern mit fester Größe der Rahmen zu groß oder zu klein sein, siehe den
  [offenen Vorschlag für Mutter](https://gitlab.gnome.org/GNOME/mutter/-/merge_requests/5543).
- **Protokoll des letzten Laufs:** `~/.local/state/mutter-fractional-fix/last.log`,
  auch im Menü der App.
- **Mehrere Monitore:** Xwayland hat nur einen Faktor, den des Monitors mit der
  höchsten Skalierung. Auf den anderen sehen X11-Programme weiterhin eine höhere
  Auflösung.
- **Falls der Desktop nicht startet:** mit Strg+Alt+F3 auf eine Textkonsole
  wechseln, anmelden und `sudo pacman -S mutter` ausführen, unter
  Fedora `sudo dnf distro-sync mutter mutter-common`.

Inoffizieller Patch, nicht vom GNOME-Projekt. Lizenz: GPL-2.0-or-later, wie
Mutter.
