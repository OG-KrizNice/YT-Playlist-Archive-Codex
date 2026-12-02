# YT Playlist Archiv

**Deine Lieblingsplaylists im Blick. Neue Tracks direkt als TXT.**

[![Portable Windows-EXE](https://img.shields.io/badge/Windows-portable_EXE-2563eb?style=flat-square)](https://github.com/OG-KrizNice/YT-Playlist-Archive-Codex/releases/latest)

Die Idee stammt aus meinem faulen, verrückten Kopf. Ich wollte wissen, was in meinen Lieblingsplaylists neu ist, ohne die Listen jedes Mal von Hand durchzugehen. Mit Hilfe von Codex ist daraus eine kleine Windows-App geworden.

## So funktioniert’s

1. **Playlist hinzufügen.** Kopiere einen YouTube-Playlist-Link und wechsle zur App. Der Dialog übernimmt den Link und fragt nach dem Hinzufügen, ob du gleich scannen willst.
2. **Nach neuen Tracks suchen.** Der erste Scan merkt sich den Ausgangsstand. Spätere Scans zeigen unter **Neu**, was seit dem jeweiligen vorherigen Scan hinzugekommen ist.
3. **Neue Tracks exportieren.** Unter **Noch nicht exportiert** sammelt jede Playlist ihre neuen Links über mehrere Scans hinweg. Der TXT-Export schreibt einen YouTube-Link pro Zeile. Damit kannst du dir auf YouTube eine neue Playlist zusammenstellen. Nach erfolgreichem Export wird die Vormerkliste dieser Playlist geleert.

Du kannst eine einzelne Playlist oder alle auf einmal scannen, beim Start automatisch prüfen lassen und dein Archiv als JSON sichern oder wieder importieren.

## Download und Speicherort

Lade die **portable Windows-EXE** aus dem [aktuellen GitHub-Release](https://github.com/OG-KrizNice/YT-Playlist-Archive-Codex/releases/latest) und starte sie direkt. In der App führt **Nach Updates suchen** zum Download, wenn eine neuere Version verfügbar ist.

| Was | Wo |
| --- | --- |
| Archivdatei | `Dokumente/YT-Playlist-Archiv/playlist_archiv_portable.json` |
| Vorgeschlagener Exportordner | `Dokumente/YT-Playlist-Archiv/Exporte` |

Beim ersten Start kann die App eine vorhandene Archivdatei neben der EXE übernehmen. Die App speichert deine Daten lokal und ruft die Playlist-Einträge mit [yt-dlp](https://github.com/yt-dlp/yt-dlp) ab.

## Mach’s dir passend

Wähle unter **Design** zwischen Dunkel, Hell, Kontrast, GTA, Minecraft und Diablo. Über **Design-Beispieldatei speichern …** kannst du eine JSON-Vorlage bearbeiten und anschließend als eigenes Design laden. Die Oberfläche gibt es auf Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch.
