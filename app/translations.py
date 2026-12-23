# SPDX-License-Identifier: GPL-2.0-or-later
"""User-visible text. English is the key, so it's also the fallback."""

from gi.repository import GLib

GERMAN = {
    "Scaling Fix": "Skalierungs-Fix",
    "Main Menu": "Hauptmenü",
    "Refresh": "Aktualisieren",
    "Show Log": "Protokoll anzeigen",
    "Uninstall This App…": "Diese App deinstallieren …",
    "About": "Info",
    "Close": "Schließen",
    "Cancel": "Abbrechen",
    "Copy": "Kopieren",
    "Log": "Protokoll",
    "Nothing has been run yet.": "Es wurde noch nichts ausgeführt.",
    # States
    "Games Render Too Many Pixels": "Spiele rendern zu viele Pixel",
    "GNOME makes games and other X11 apps render in a higher resolution than "
    "your display has. The fix makes them use the real one.":
        "GNOME lässt Spiele und andere X11-Programme in einer höheren Auflösung "
        "rendern, als dein Bildschirm hat. Der Fix sorgt dafür, dass sie die "
        "echte verwenden.",
    "Install Fix": "Fix installieren",
    "No Fix Needed Right Now": "Gerade kein Fix nötig",
    "Your current scale isn't affected. Scales such as 125 % or 150 % are.":
        "Deine aktuelle Skalierung ist nicht betroffen. Stufen wie 125 % oder "
        "150 % schon.",
    "Install Anyway": "Trotzdem installieren",
    "The Fix Is Active": "Der Fix ist aktiv",
    "Games see the real resolution of your display.":
        "Spiele sehen die echte Auflösung deines Bildschirms.",
    "Remove Fix": "Fix entfernen",
    "Update Available": "Update verfügbar",
    "A newer version of the fix is ready. It also makes X11 apps sharp.":
        "Eine neuere Version des Fixes ist bereit. Sie macht auch X11-Programme "
        "scharf.",
    "Update Fix": "Fix aktualisieren",
    "Games see the real resolution of your display. The newest version of the "
    "fix is used the next time you log in.":
        "Spiele sehen die echte Auflösung deines Bildschirms. Die neueste "
        "Version des Fixes wird ab der nächsten Anmeldung verwendet.",
    "Mutter Was Updated": "Mutter wurde aktualisiert",
    "The update replaced the fix. Add it to the new version with one click.":
        "Das Update hat den Fix ersetzt. Mit einem Klick baust du ihn in die "
        "neue Version ein.",
    "The update replaced the scaling fix. Click here to add it again.":
        "Das Update hat den Skalierungs-Fix ersetzt. Klick hier, um ihn wieder "
        "einzubauen.",
    "Add Fix Again": "Fix wieder einbauen",
    "Stop Using the Fix": "Fix nicht mehr verwenden",
    "Almost Done": "Fast fertig",
    "The fix is installed. Log out and back in to activate it.":
        "Der Fix ist installiert. Melde dich ab und wieder an, um ihn zu "
        "aktivieren.",
    "The fix is removed. Log out and back in to finish.":
        "Der Fix ist entfernt. Melde dich ab und wieder an, um das "
        "abzuschließen.",
    "Log Out…": "Abmelden …",
    "Not Supported": "Nicht unterstützt",
    "This app needs GNOME on Wayland and Fedora or an Arch-based distribution. "
    "Image-based systems such as Silverblue aren't supported.":
        "Diese App benötigt GNOME unter Wayland und Fedora oder eine "
        "Arch-basierte Distribution. Abbild-basierte Systeme wie Silverblue "
        "werden nicht unterstützt.",
    # Displays
    "Display": "Bildschirm",
    "Scale": "Skalierung",
    "Games See": "Spiele sehen",
    "Matches your display": "Entspricht deinem Bildschirm",
    "{ratio} times the pixels of your display":
        "{ratio}-mal so viele Pixel wie dein Bildschirm",
    "No display information available": "Keine Bildschirmdaten verfügbar",
    "Correct the Size of X11 Apps": "Größe von X11-Programmen korrigieren",
    "For Steam and others that look too small. Restart them after changing "
    "this.":
        "Für Steam und andere, die zu klein aussehen. Starte sie nach einer "
        "Änderung neu.",
    # Updates of the app
    "Update This App Automatically": "Diese App automatisch aktualisieren",
    "Gets new versions from GitHub. The fix itself is only changed when you "
    "confirm it.":
        "Holt neue Versionen von GitHub. Der Fix selbst wird nur geändert, wenn "
        "du es bestätigst.",
    "Check for App Updates": "Nach App-Updates suchen",
    "A new version of this app was installed":
        "Eine neue Version dieser App wurde installiert",
    "Restart": "Neu starten",
    "Couldn't get updates, try again later":
        "Updates konnten nicht geladen werden, versuch es später noch einmal",
    "You have the newest version": "Du hast die neueste Version",
    "There is a newer version of the scaling fix. Click here to install it.":
        "Es gibt eine neuere Version des Skalierungs-Fixes. Klick hier, um sie "
        "zu installieren.",
    # Progress
    "Installing": "Wird installiert",
    "Removing": "Wird entfernt",
    "You can keep using your computer. Your password is needed twice.":
        "Du kannst den Computer weiter benutzen. Dein Passwort wird zweimal "
        "benötigt.",
    "Your password is needed once.": "Dein Passwort wird einmal benötigt.",
    "Downloading the source code…": "Quellcode wird geladen …",
    "Installing build tools temporarily…":
        "Bauwerkzeuge werden vorübergehend installiert …",
    "Building… {percent} %": "Wird gebaut … {percent} %",
    "Testing before installing…": "Test vor der Installation …",
    "Installing the fix…": "Fix wird installiert …",
    "Restoring the original…": "Original wird wiederhergestellt …",
    "Cleaning up…": "Wird aufgeräumt …",
    # Dialogs
    "Install the Fix?": "Fix installieren?",
    "This rebuilds Mutter, the part of GNOME that manages windows, with a small "
    "correction. It takes a few minutes and is tested before it's installed.\n\n"
    "A Mutter update replaces the fix, then you can install it again here.":
        "Mutter, der Teil von GNOME, der die Fenster verwaltet, wird mit einer "
        "kleinen Korrektur neu gebaut. Das dauert ein paar Minuten und wird vor "
        "der Installation getestet.\n\nEin Mutter-Update ersetzt den Fix, dann "
        "kannst du ihn hier erneut installieren.",
    "Install": "Installieren",
    "Remove the Fix?": "Fix entfernen?",
    "This restores the original Mutter package of your distribution.":
        "Das originale Mutter-Paket deiner Distribution wird wiederhergestellt.",
    "Remove": "Entfernen",
    "Installation Failed": "Installation fehlgeschlagen",
    "Removal Failed": "Entfernen fehlgeschlagen",
    "The log shows what went wrong.": "Im Protokoll steht, was schiefging.",
    # Errors
    "The fix doesn't fit your new Mutter version yet. It needs to be adapted "
    "first. Nothing was changed.":
        "Der Fix passt noch nicht zu deiner neuen Mutter-Version. Er muss erst "
        "angepasst werden. Es wurde nichts verändert.",
    "The source package for your Mutter version wasn't found. It may be too new "
    "or modified. Nothing was changed.":
        "Das Quellpaket für deine Mutter-Version wurde nicht gefunden. "
        "Vielleicht ist sie zu neu oder verändert. Es wurde nichts verändert.",
    "The source code couldn't be downloaded. Check your internet connection and "
    "try again. Nothing was changed.":
        "Der Quellcode konnte nicht geladen werden. Prüfe deine "
        "Internetverbindung und versuch es noch einmal. Es wurde nichts "
        "verändert.",
    "No valid password was entered. Nothing was installed or removed.":
        "Es wurde kein gültiges Passwort eingegeben. Der Fix wurde weder "
        "installiert noch entfernt.",
    "Another installation or update is running. Wait until it's done and try "
    "again.":
        "Gerade läuft eine andere Installation oder ein Update. Warte, bis es "
        "fertig ist, und versuch es noch einmal.",
    "A required program is missing. The error output shows which one.":
        "Ein benötigtes Programm fehlt. Die Fehlerausgabe zeigt, welches.",
    "Image-based systems such as Silverblue and Bazzite aren't supported. "
    "Nothing was changed.":
        "Abbild-basierte Systeme wie Silverblue und Bazzite werden nicht "
        "unterstützt. Es wurde nichts verändert.",
    "This distribution isn't supported. Nothing was changed.":
        "Diese Distribution wird nicht unterstützt. Es wurde nichts verändert.",
    "The build tools couldn't be installed. Updating your system first often "
    "helps.":
        "Die Bauwerkzeuge konnten nicht installiert werden. Oft hilft es, "
        "vorher das System zu aktualisieren.",
    "Mutter couldn't be built. Nothing was installed.":
        "Mutter konnte nicht gebaut werden. Es wurde nichts installiert.",
    "The new Mutter didn't pass the test, so it wasn't installed. Your system "
    "is unchanged.":
        "Das neue Mutter hat den Test nicht bestanden und wurde deshalb nicht "
        "installiert. Dein System ist unverändert.",
    "The finished package couldn't be installed.":
        "Das fertige Paket konnte nicht installiert werden.",
    "The original Mutter couldn't be restored. Check your internet connection "
    "and try again.":
        "Das originale Mutter konnte nicht wiederhergestellt werden. Prüfe "
        "deine Internetverbindung und versuch es noch einmal.",
    "Uninstall This App?": "Diese App deinstallieren?",
    "This only removes the app. The fix itself stays installed, remove it first "
    "if you no longer want it.":
        "Das entfernt nur die App. Der Fix selbst bleibt installiert, entferne "
        "ihn vorher, wenn du ihn nicht mehr möchtest.",
    "This removes the app and its launcher.":
        "Das entfernt die App und ihren Eintrag in der App-Übersicht.",
    "Uninstall": "Deinstallieren",
    "Unofficial fix for fractional scaling of X11 apps in GNOME":
        "Inoffizieller Fix für die krumme Skalierung von X11-Programmen in GNOME",
}

_IS_GERMAN = any(name.split("_")[0] == "de"
                 for name in GLib.get_language_names()[:1])


def _(text: str) -> str:
    return GERMAN.get(text, text) if _IS_GERMAN else text


def format_number(value: float) -> str:
    """Formats with up to two decimals: 2.25, 1.8, 2."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if _IS_GERMAN else text
