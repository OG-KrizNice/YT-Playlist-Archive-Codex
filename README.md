# YT Playlist Archiv

[Deutsch](#deutsch) · [English](#english)

![Playlist archive workflow — add a playlist, scan for new tracks, and export a TXT file](playlist-intro.gif)

## Deutsch

**Deine Lieblingsplaylists im Blick. Neue Tracks direkt als TXT.**

[![Portable Windows-EXE](https://img.shields.io/badge/Windows-portable_EXE-2563eb?style=flat-square)](https://github.com/OG-KrizNice/YT-Playlist-Archive-Codex/releases/latest)

Die Idee stammt aus meinem faulen, verrückten Kopf. Ich wollte wissen, was in meinen Lieblingsplaylists neu ist, ohne die Listen jedes Mal von Hand durchzugehen. Mit Hilfe von Codex ist daraus eine kleine Windows-App geworden.

### So funktioniert’s

1. **Playlist hinzufügen.** Kopiere einen YouTube-Playlist-Link und wechsle zur App. Der Dialog übernimmt den Link und fragt nach dem Hinzufügen, ob du gleich scannen willst.
2. **Nach neuen Tracks suchen.** Der erste Scan merkt sich den Ausgangsstand. Spätere Scans zeigen unter **Neu**, was seit dem jeweiligen vorherigen Scan hinzugekommen ist.
3. **Neue Tracks exportieren.** Unter **Noch nicht exportiert** sammelt jede Playlist ihre neuen Links über mehrere Scans hinweg. Der TXT-Export schreibt einen YouTube-Link pro Zeile. Damit kannst du dir auf YouTube eine neue Playlist zusammenstellen. Nach erfolgreichem Export wird die Vormerkliste dieser Playlist geleert.

Du kannst eine einzelne Playlist oder alle auf einmal scannen, beim Start automatisch prüfen lassen und dein Archiv als JSON sichern oder wieder importieren.

### Download und Speicherort

Lade die **portable Windows-EXE** aus dem [aktuellen GitHub-Release](https://github.com/OG-KrizNice/YT-Playlist-Archive-Codex/releases/latest) und starte sie direkt. In der App führt **Nach Updates suchen** zum Download, wenn eine neuere Version verfügbar ist.

| Was | Wo |
| --- | --- |
| Archivdatei | `Dokumente/YT-Playlist-Archiv/playlist_archiv_portable.json` |
| Vorgeschlagener Exportordner | `Dokumente/YT-Playlist-Archiv/Exporte` |

Beim ersten Start kann die App eine vorhandene Archivdatei neben der EXE übernehmen. Die App speichert deine Daten lokal und ruft die Playlist-Einträge mit [yt-dlp](https://github.com/yt-dlp/yt-dlp) ab.

### Mach’s dir passend

Wähle unter **Design** zwischen Dunkel, Hell, Kontrast, GTA, Minecraft und Diablo. Über **Design-Beispieldatei speichern …** kannst du eine JSON-Vorlage bearbeiten und anschließend als eigenes Design laden. Die Oberfläche gibt es auf Deutsch, Englisch, Französisch, Spanisch, Italienisch und Portugiesisch.

---

## English

**Keep track of your favorite playlists. Export new tracks as plain text.**

The idea came from my lazy, slightly mad brain. I wanted to know what was new in my favorite playlists without going through each one by hand. With a little help from Codex, that idea turned into a small Windows app.

### How it works

1. **Add a playlist.** Copy a YouTube playlist link and switch back to the app. It fills in the link for you and asks whether you want to scan the playlist right after adding it.
2. **Check for new tracks.** The first scan saves a baseline. Later scans show what was added since the previous scan in the **New** column.
3. **Export new tracks.** Each playlist collects its new links under **Pending export**, even across multiple scans. The TXT file contains one YouTube link per line, so you can use it to put together a new playlist on YouTube. Once the export succeeds, the app clears that playlist’s pending list.

You can scan one playlist or all of them at once, enable automatic scans on startup, and back up or restore your archive as JSON.

### Download and storage

Download the **portable Windows EXE** from the [latest GitHub release](https://github.com/OG-KrizNice/YT-Playlist-Archive-Codex/releases/latest) and run it directly. In the app, **Check for updates** offers a download when a newer version is available.

| What | Where |
| --- | --- |
| Archive file | `Documents/YT-Playlist-Archiv/playlist_archiv_portable.json` |
| Suggested export folder | `Documents/YT-Playlist-Archiv/Exporte` |

On first launch, the app can import an existing archive file from the same folder as the EXE. It stores your data locally and fetches playlist entries with [yt-dlp](https://github.com/yt-dlp/yt-dlp).

### Make it yours

Under **Theme**, choose Dark, Light, Contrast, GTA, Minecraft, or Diablo. Use **Save sample theme …** to save a JSON template, edit it, and load it as your own theme. The interface is available in German, English, French, Spanish, Italian, and Portuguese.

## Version 1.1.6

- Zwolf Oberflachensprachen: Deutsch (Standard), Englisch, Mandarin (vereinfacht), Hindi, Spanisch, Arabisch, Franzosisch, Bengalisch, Portugiesisch, Indonesisch, Russisch und Italienisch.
- Gemeinsame Theme-JSONs: Import, Verwaltung und Entfernen, System-, Hell- und Dunkelmodus sowie Kopfzeilenverlaufe.
- Optionaler Update-Check beim Start. Der Download wird bestatigt; die portable EXE wird nicht ungefragt ersetzt. Archiv und Einstellungen bleiben im bisherigen Dokumente-Ordner.

English: Version 1.1.6 adds twelve UI languages, shared theme management, and optional startup update checks. Downloads require confirmation; replace only the executable after closing the old version.
