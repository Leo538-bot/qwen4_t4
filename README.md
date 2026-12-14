# Qwen4 auf einer NVIDIA Tesla T4 (16 GB)

Linux/amd64 · llama.cpp b13235 · CUDA 12.8.1 · Qwen4-35B-A3B Q4_K_M · Text + Bild

Ein Container stellt die llama.cpp-Weboberfläche und eine OpenAI-kompatible API bereit.
Das Modell ist **nicht im Image**. Beim ersten Start lädt der Container drei GGUF-Teile
und den Q8_0-Bildprojektor von Hugging Face in das Docker-Volume `qwen4-t4-models`.
Insgesamt **33.512.032.704 Bytes** (33,51 GB, 31,21 GiB). Die Revision ist festgelegt.
Die SHA-256-Prüfung aller vier Dateien läuft bei jedem Start. Keine Cloud-Inferenz.

**Eigene GGUF-Textmodelle:** Dateien in `models/` legen und `bash modell.sh` aufrufen. [Anleitung](MODELLE.md).

## Voraussetzungen

- Linux x86-64, Docker Engine mit Compose v2, funktionierender NVIDIA-Treiber
  für CUDA 12.8 (Empfehlung: Zweig 570 oder neuer mit T4-Unterstützung)
  und [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
- Eine Tesla T4 mit 16 GB, standardmäßig GPU 0. Vorab mit `nvidia-smi` prüfen.
- Empfehlung: 48 GiB System-RAM oder mehr und mindestens 55 GB freier Speicher
  am Docker-Datenpfad; schnelle SSD. Die Gewichte passen nicht komplett in den VRAM.
- Internet beim ersten Modelldownload. Keine separate CUDA-Installation im Container nötig.

## Schnellstart mit fertigem Archiv

Projekt-ZIP entpacken. Das Image-Archiv **neben den entpackten Projektordner** legen.
Im Ordner mit dieser README ausführen:

```bash
bash start.sh ../qwen4-t4-1.1.0.tar.gz
docker compose logs -f qwen4
```

Alternativ direkt ohne Compose, **nicht zusätzlich** zum obigen Start:

```bash
docker load -i qwen4-t4-1.1.0.tar.gz
docker run -d --name qwen4-t4 --gpus device=0 --init \
  -p 127.0.0.1:8080:8080 -v qwen4-t4-models:/opt/qwen4/data \
  qwen4-t4:1.1.0
docker logs -f qwen4-t4
```

## Aus dem Repository bauen

```bash
bash start.sh
docker compose logs -f qwen4
```

Der Dockerfile verwendet das offizielle, per Digest fixierte
[llama.cpp CUDA-Server-Image](https://github.com/ggml-org/llama.cpp/blob/6790357d4f99d81e3ead72b4e7f64e33467d6066/docs/docker.md).
Das Image läuft als UID/GID 10001. Der Docker-Start benötigt GPU-Passthrough;
der Build selbst benötigt keine GPU.

## Zugriff im LAN (optional, Docker Compose)

Standardmäßig nur localhost. Für Web-Chat und API zusätzlich auf der **privaten
IPv4-Adresse des Linux-Servers** lauschen (nicht die des Clients). Im Projektordner
mit vorhandenem Image 1.1.0, ohne Neubau:

```bash
ip -br -4 addr                 # IP der LAN-Schnittstelle suchen
bash lan.sh 192.168.1.20       # Beispiel-IP ersetzen
bash modell.sh qwen4           # alternativ: bash modell.sh und eigenes Modell wählen
bash lan.sh key                # nur am eigenen Terminal anzeigen
```

- Web-Chat: `http://192.168.1.20:8080/` – Schlüssel in der Weboberfläche eintragen.
- OpenAI-Client: Basis `http://192.168.1.20:8080/v1`, API-Key wie oben,
  Modell `qwen4-35b-a3b` oder `local`. Bei eigenem PORT die URL anpassen.
- Test von einem zweiten Rechner mit Bash (während der Optimierung noch nicht erreichbar):

```bash
read -rsp 'API-Key: ' key; echo
curl -fsS -H @- http://192.168.1.20:8080/v1/models <<< "Authorization: Bearer $key"
unset key
```

Auch lokal ist jetzt der Schlüssel erforderlich. Die statische UI und `/health`
sind ohne Schlüssel abrufbar. Nur im vertrauenswürdigen Netz einsetzen: **HTTP
ist unverschlüsselt**. Keine Portweiterleitung; Zugriff auf vertraute Clients
beschränken (Docker-Firewall beachten). Die IP-Bindung ist keine Quellnetzfilterung.
Für fremde Netze stattdessen SSH-Tunnel oder VPN verwenden.

`bash lan.sh off` entfernt die Freigabe aus der Konfiguration. **Nach jeder
Änderung das gewünschte Modell erneut starten**, z. B. `bash modell.sh qwen4`.
Ein bloßes `docker compose restart` übernimmt keine Portänderungen.
Beim Wechsel können laufende Anfragen und Messungen abbrechen.

Das Skript erzeugt `compose.override.yaml` und einmalig `.env.lan` (Modus 600).
Beide sind von Git ausgeschlossen. Der Schlüssel bleibt nach dem Abschalten
gespeichert. Nicht weitergeben: Auch `docker compose config` und `docker inspect`
können ihn anzeigen. Für die LAN-Funktion die Startskripte oder Compose ohne
explizites `-f` verwenden. Der direkte `docker run` oben bleibt lokal.

## Benutzen

Beim Erststart können Download, CUDA-JIT und Profilvergleich zusammen mehrere Stunden dauern.
Die API wird erst nach Abschluss der Auswahl freigegeben. Während der Tests ist Port 8080 nicht verfügbar. Strg+C beendet die
Loganzeige, nicht den Dienst.

- Web-Chat: http://127.0.0.1:8080/
- API-Basis: http://127.0.0.1:8080/v1 · Modell-ID: `qwen4-35b-a3b`
- Auf einem entfernten Rechner über SSH vom eigenen PC: `ssh -N -L 8080:127.0.0.1:8080 benutzer@server`.
  Anschließend dieselbe lokale Adresse öffnen. Standardmäßig kein API-Schlüssel:
  nur auf localhost binden, nicht ungeschützt im LAN oder Internet freigeben.

```bash
docker compose ps
curl -fsS http://127.0.0.1:8080/health
bash tests/smoke.sh       # benötigt curl + Python 3 auf dem Host; erwartet 391
nvidia-smi                # VRAM prüfen, auch Logs auf CUDA0 und Offload prüfen
docker compose down       # Container stoppen und entfernen, Volume behalten
docker compose up -d      # wieder starten
```

**Kein `down -v`**: Das würde das Modellvolume löschen.
Für Offline-Betrieb nach abgeschlossenem Download `OFFLINE=1` in .env setzen
und `docker compose up -d --no-build --pull never` nutzen. Das verhindert erneute
Modelldownloads, ist aber keine Netzwerksperre.

## T4-Profil

Die CUDA-Bibliothek enthält PTX für Compute Capability 7.5. Der Treiber übersetzt
es auf der T4 beim ersten Lauf. Der JIT-Cache liegt im Modellvolume (bis 1 GiB).
Fehlt CUDA0, bricht der Server vor dem Download ab. `--fit on` teilt das Modell
anhand des verfügbaren Grafikspeichers zwischen CUDA0 und Hauptspeicher auf.
Keine feste Layerzahl und keine Zusage, dass der gesamte VRAM genutzt wird.

## Automatische Auswahl ab 1.1.0

**Standard: AUTO_TUNE=on.** Für eine einzelne Tesla T4 und ca. 64 GB Hauptspeicher.
Das Programm optimiert llama.cpp-Parameter; die Gewichte bleiben unverändert.
Am besten einen ruhigen Zeitraum wählen, in dem keine andere GPU-Last läuft.
Der Vergleich findet einmalig vor Freigabe des Dienstes statt, nicht bei Nutzeranfragen.

1. Kontextgrößen 128k, 192k und 256k mit F16- und Q8_0-KV testen. Pro Kandidat
   prüft der Optimierer die tatsächlich geladene Größe über /props und eine Rechenaufgabe.
   Dann misst er zweimal die Prompt- und Generierungsrate mit festem Seed und
   je 64 Ausgabetokens. Getestet wird intern über 127.0.0.1:18081.
2. Beim führenden Profil zusätzlich andere Threadzahlen und Batch/Microbatch
   512/128 und 2048/512 gegen 1024/256 vergleichen. Die Auswahl ist eine
   begrenzte Suche, kein Beweis für ein globales Optimum.
3. Der Score schätzt die Zeit für 2048 Eingabe- und 128 Ausgabetokens aus
   beiden Läufen. Je Kontextverdopplung teilt er diese Zeit durch 1,20.
   Für Q8_0 wird sie mit 1,03 multipliziert. Kleinster Wert gewinnt:
   Ein größeres Fenster darf etwas langsamer sein, muss aber nicht gewinnen.
4. Der Favorit muss aus einem synthetischen Text mit mindestens 90 % des
   Fensters drei Prüfcodes in der richtigen Reihenfolge wiedergeben.
   Falsche Antwort: dieselbe Kontext/Cache-Kombination verwerfen und die
   nächste Variante versuchen. Das ist ein Texttest, kein Bild- oder Dauertest.
5. Die Entscheidung bleibt im Modellvolume. Auch ein abgebrochener Versuch
   wird vermerkt und bei einem Neustart übersprungen. Scheitert der gewählte
   Server beim Laden oder beendet er sich mit Fehler, versucht der Controller
   den nächsten Kandidaten. Besteht keiner, startet er ein ausdrücklich
   **ungeprüftes 32k-Notprofil**. Ein hart beendeter Gesamtcontainer ist auf
   einen Neustart angewiesen. Keine Garantie gegen OOM oder Hardwareausfälle.

Während der Messung und beim Laden stoppt eine Prüfung den jeweiligen Prozess,
wenn weniger als 4 GiB RAM verfügbar sind (Host und, soweit lesbar, cgroup v2).
GPU-Platzierung per llama.cpp --fit mit 1536 MiB Zielreserve. Die Messung
verwendet einen Slot, Flash Attention, 1 GiB Promptcache und Reasoning aus.
Die Zeit für das Laden geht nicht in den Score ein.

### Messwerte und Einstellungen

```bash
docker compose logs -f qwen4
docker compose exec -T qwen4 cat /opt/qwen4/data/t4-tuning.json
```

In der JSON-Datei: winner = gewähltes Profil; samples_pp_tg = Paare
[Prompt-Tokens/s, Ausgabe-Tokens/s]; verified_tokens = tatsächlich geprüfte
Eingabelänge; min_free_mib = kleinste beobachtete RAM-Reserve im Test.
Es werden keine Nutzerchats für den Vergleich verwendet.

Bei Bedarf .env.example nach .env kopieren, anpassen und im Wartungsfenster
`docker compose up -d --no-build --pull never` ausführen. Bestehende .env nicht
überschreiben. Wichtige Optionen:

- MAX_CTX=262144 ist eine Obergrenze, kein erzwungenes Fenster. Alternativ
  32768, 65536, 131072, 196608 oder 524288. Die experimentelle 512k-Stufe
  verwendet nur Q8_0. Bei Limits unter 128k wird nur die gewählte Größe verglichen.
- TUNE_ID=2 (oder jeweils einen neuen Wert) löst einen frischen Vergleich aus.
  Gleiches gilt für geänderte MAX_CTX-, THREADS- oder FIT_MIB-Werte, eine
  andere erkennbare GPU-Bezeichnung, CPU-Anzahl oder ein geändertes Tuning-Skript.
  Nach RAM-/Treiberwechsel oder abgebrochenem Test TUNE_ID selbst erhöhen.
- AUTO_TUNE=off und CTX_SIZE=131072 für manuellen Betrieb ohne Messung und
  ohne automatischen Rückfall; bei wenig RAM z. B. CTX_SIZE=32768 wählen.
- THREADS=8 ist der Ausgangswert, maximal die verfügbare CPU-Affinität.
  Bei GPU-Speicherproblemen FIT_MIB auf 2048 oder 2560 erhöhen (mehr CPU-RAM).
- GPU_ID ist der Host-GPU-Index. Die einzeln durchgereichte GPU ist im Container CUDA0.
- PORT ist der lokale Port. Für den Test z. B. `PORT=8081 bash tests/smoke.sh`.

Version 1.1.0 verwendet das benannte Modellvolume aus 1.0.0 weiter. Vor
einem Wechsel den alten Container stoppen, das Volume nicht löschen. Bei
direktem docker run einen neuen Containernamen verwenden, falls der alte
noch existiert. Das Image korrigiert außerdem die Suche nach llama.cpp-
Bibliotheken beim Wechsel ins Datenverzeichnis.

- Downloadabbruch: erneut starten. Unvollständige Dateien werden mit HTTP Range
  fortgesetzt. Bei Prüfsummenfehlern nur die im Log genannte Datei im Volume
  manuell umbenennen, danach neu starten. Vorhandene defekte Dateien werden
  nicht automatisch überschrieben.
- Modell separat ohne GPU laden oder prüfen (statt parallelem Serverstart):
  `docker run --rm -v qwen4-t4-models:/opt/qwen4/data qwen4-t4:1.1.0 download`
  bzw. mit `verify` statt `download`. Bei eigenen Bind-Mounts Schreibrechte
  für UID 10001 sicherstellen. Nur vertrauenswürdige Volumes verwenden.

## GitHub und GitHub Container Registry (GHCR)

Nur diesen Projektordner inklusive .github und der übrigen Punktdateien hochladen.
Kein Image-Archiv, keine Modelle, keine Zugangsdaten ins Git-Repository.
Nach Anlegen eines leeren GitHub-Repositories und lokaler Git-Anmeldung:

```bash
git init -b main
git add .
git status --short  # vor dem Commit prüfen
git commit -m "Qwen4 auf llama.cpp für Tesla T4"
git remote add origin https://github.com/DEIN-NAME/qwen4-t4.git
git push -u origin main
```

Der Workflow lässt sich auf main unter Actions manuell als reiner Buildtest
ausführen. Erst ein Versions-Tag startet die Veröffentlichung des Images:

```bash
git tag v1.1.0
git push origin v1.1.0
```

Dazu müssen Actions und Schreibzugriff auf Packages erlaubt sein. Der Workflow
nutzt den kurzlebigen GITHUB_TOKEN. Sichtbarkeit des Pakets separat in GitHub
prüfen. Bei privaten Paketen vor dem Pull bei GHCR anmelden. Beispiel auf dem
Zielsystem mit kleingeschriebenem Kontonamen: `IMAGE=ghcr.io/dein-name/qwen4-t4:1.1.0`
in .env eintragen, dann `docker compose pull && docker compose up -d --no-build`.

Upstream: [Modell und Lizenz](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/tree/a13293c9b6e09d4a3d767b3f5cad8e0b8491eb11)
· [llama.cpp](https://github.com/ggml-org/llama.cpp) ·
[NVIDIA CUDA](https://docs.nvidia.com/cuda/eula/index.html).
Für die Weitergabe des Images die jeweiligen Lizenzbedingungen beachten.
