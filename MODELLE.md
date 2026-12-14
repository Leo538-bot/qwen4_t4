# Eigene Modelle auf der T4

Du brauchst nur das bisherige Image qwen4-t4:1.1.0, Docker Compose v2 und
Bash auf Linux. Kein Neubau beim Modellwechsel. Wenn das Image noch nicht
geladen wurde, einmalig `docker load -i ../qwen4-t4-1.1.0.tar.gz` oder
`docker compose build qwen4` ausführen. Qwen4 muss nicht erst gestartet werden.

Für Zugriff von anderen Geräten siehe [LAN mit API-Key](README.md#zugriff-im-lan-optional-docker-compose). Die Einstellung gilt auch nach dem Modellwechsel. Die folgenden curl-Beispiele ohne Key gelten nur im lokalen Standardbetrieb.

## Menü

Im Projektordner **bash modell.sh** starten. Pro Aufruf eine Aktion:

- **+** Eine lokale GGUF-Datei über ihren Pfad kopieren. Pfad ohne Anführungszeichen,
  z. B. /home/user/Downloads/Mein Modell.gguf. Das Original bleibt erhalten.
  Alternativ eigene Dateien direkt in den Ordner **models/** legen.
- **1, 2, …** Eigenes Modell anhand der angezeigten Nummer starten.
- **0** Zum Standardmodell Qwen4 mit seinen bisherigen Einstellungen wechseln.
- **s** Container stoppen und entfernen. Modelle und Messwerte bleiben gespeichert.
- **-** Eine lokale Datei anhand der Nummer endgültig aus models/ löschen.
  Bestätigung mit **JA**. Ein noch ausgewähltes Modell zuerst stoppen oder wechseln.
  Beim direkten Ablegen in models/ wird die dortige Datei selbst gelöscht.
- **x** Menü verlassen.

Nur ein Modell gleichzeitig. Wechsel unterbricht laufende Anfragen und ggf.
Qwen4-Messungen. Immer denselben Projektordner und Compose-Projektnamen verwenden.
Einen separat mit docker run gestarteten Container zuvor stoppen. Der Wechsel
ersetzt den bisherigen Dienst, ein defektes neues Modell kann den Start verhindern.
Zum Zurückwechseln `bash modell.sh qwen4` verwenden. Einfaches `docker compose up`
oder `bash start.sh` startet ebenfalls das Qwen4-Profil.

## Direkte Befehle (alternativ)

```bash
bash modell.sh add "/pfad/Mein Modell.gguf"
bash modell.sh liste
bash modell.sh start "Mein Modell.gguf"
docker compose logs -f qwen4
curl -fsS http://127.0.0.1:8080/v1/models
bash modell.sh stop
bash modell.sh remove "Mein Modell.gguf"
bash modell.sh qwen4
```

Der Dienst heißt in beiden Profilen qwen4. Der API-Modellname ist für eigene
Modelle immer **local**, für Qwen4 **qwen4-35b-a3b**. Weboberfläche und
API bleiben unter http://127.0.0.1:8080/ und http://127.0.0.1:8080/v1 erreichbar
(ggf. PORT anpassen). Die API wechselt das geladene Modell nicht.

## Was wird unterstützt?

- Vertrauenswürdige, einzelne GGUF-Textmodelle, die llama.cpp b13235 unterstützt.
  Keine Symlinks, geteilten Modelle, Bildprojektoren oder separaten Adapter.
  Headerprüfung ist keine Integritätsgarantie. Prüfsumme beim Anbieter abgleichen.
- Nur fertige Downloads in models/ legen. Der Ordner wird schreibgeschützt
  eingebunden; keine vertraulichen Dateien darin ablegen. UID 10001 muss den Ordner
  betreten und die Dateien lesen können. Beim Menü-Import erhält die Kopie Modus 0644.
  Modelle sind von Git und Docker-Build ausgeschlossen.
- Kein Qwen4-Download, kein AutoOptimizer und keine Änderung der Qwen4-Messwerte
  bei eigenen Modellen. llama.cpp verteilt die Schichten gemäß freiem VRAM
  (--fit on, FIT_MIB als Zielreserve). CPU-Anteile bei größeren Modellen möglich.
  Standard: ein Slot, 8192 Tokens. Bei Bedarf LOCAL_CTX in .env ändern und über
  das Menü erneut starten. Modellgrenzen und Speicher beachten. Kein T4-Praxistest.
- Beim Umstieg aus einem älteren Projekt die ZIP in ein leeres Verzeichnis entpacken,
  die eigene .env und ggf. eigene Modelle übernehmen, alten Dienst vorher mit
  docker compose down (ohne -v) stoppen. Bestehende Docker-Volumes werden nicht gelöscht.
