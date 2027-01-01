# Yusri: Benutzerhandbuch

> Für Familien, die Yusri nutzen. [Zurück zur README](../../README.md) · [English](README.md) · **Deutsch**

Yusri behält im Blick, was deine Familie kauft und zu Hause hat. Es läuft auf einem Computer bei dir zu Hause, und nichts verlässt ihn, außer du schaltest eine [Online-Funktion](#online-funktionen) ein.

```mermaid
flowchart LR
  A["📷 Kassenbon fotografieren"] --> B["Yusri liest ihn"] --> C["✏️ Du prüfst"] --> D["💾 Speichern"] --> E["📦 Vorrat und Einkäufe"]
```

## Inhalt

- [Yusri installieren](#yusri-installieren)
- [Starten](#starten)
- [Kassenbon scannen](#kassenbon-scannen)
- [Vorrat](#vorrat)
- [Frag Yusri](#frag-yusri)
- [Zwei Sprachen](#zwei-sprachen)
- [Erinnerungen](#erinnerungen)
- [Einkaufen](#einkaufen)
- [Kalender und Aufgaben](#kalender-und-aufgaben)
  - [Kalender auf den Handys](#kalender-auf-den-handys)
  - [Plan importieren](#plan-importieren)
- [Routinen](#routinen)
- [Kinder](#kinder)
- [Müllabfuhr](#müllabfuhr)
- [Verträge](#verträge)
- [Statistik](#statistik)
- [Einkäufe](#einkäufe)
- [Marktdaten importieren](#marktdaten-importieren)
- [Mehr](#mehr)
  - [HTTPS (optional)](#https-optional)
  - [Online-Funktionen](#online-funktionen)
  - [Zusatzfunktionen](#zusatzfunktionen)
- [KI-Modell](#ki-modell)
- [Backups, und mit dem Zuhause umziehen](#backups-und-mit-dem-zuhause-umziehen)
- [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)

## Yusri installieren

**Ein Computer reicht.** Du installierst Yusri einmal, auf einem Computer, der zu Hause eingeschaltet bleibt, und er macht dort alles, auch die KI. Handys und Tablets brauchen keine Installation. Alles andere (Docker, ein KI-Server, ein zweiter Backup-Ordner) ist optional.

**Was der Computer braucht**

| | |
|---|---|
| System | Mac, Linux oder Windows |
| Arbeitsspeicher | 16 GB sind am besten. 8 GB gehen: Yusri wählt dann ein kleineres Modell, und ohne Grafikchip dauert ein Kassenbon einige Minuten (etwa 6 auf einem Linux-Laptop mit 8 GB). Ein KI-Server im Netzwerk macht das schneller |
| Freier Speicherplatz | Mindestens 5 GB |
| Internet | Für die Installation und das Laden des KI-Modells. Danach läuft Yusri ohne Internet, außer den optionalen Online-Funktionen |

**Was du installieren musst**

| Werkzeug | Wofür | Mac | Linux | Windows |
|---|---|---|---|---|
| Ollama | Führt die KI auf deinem Computer aus | Von [ollama.com/download](https://ollama.com/download) laden und einmal öffnen | `curl -fsSL https://ollama.com/install.sh \| sh` | Von [ollama.com/download](https://ollama.com/download) laden und einmal öffnen |
| uv | Richtet Yusri und Python für dich ein | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | Wie beim Mac | In PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Git | Holt eine Kopie von Yusri | `git --version` ausführen, dann bietet dein Mac die Installation an | Über die Paketverwaltung deines Systems | [git-scm.com](https://git-scm.com/downloads) |

Öffne danach ein neues Terminal- oder PowerShell-Fenster.

**Yusri holen und starten**

```bash
git clone https://github.com/Alswied/yusri.git
cd yusri
```

Führe dann auf einem Mac oder unter Linux `./start.sh` aus, unter Windows `start.bat`. Du kannst `start.bat` auch doppelt anklicken.

Der erste Start richtet alles ein und lädt das KI-Modell, das zum Arbeitsspeicher dieses Computers passt, etwa 3 GB. Das dauert also etwas. Das Skript nummeriert seine Schritte (1/4 bis 4/4), zeigt bei jedem langsamen den Fortschritt und sagt dann **Yusri is running** mit der Adresse für die Handys. Wenn etwas fehlt, sagt dir das Skript, was es ist und wo du es bekommst.

Wenn sich zum ersten Mal Handys verbinden, fragt dein Computer vielleicht nach eingehenden Verbindungen. Erlaube sie für private oder Heimnetzwerke.

**Linux mit Firewall:** Ist ufw oder firewalld an und lässt die Handys nicht herein, zeigt Yusri beim Start den einen Befehl, der nur dein Heimnetz hereinlässt, etwa `sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp comment 'Yusri'`. Er nimmt die echte Größe deines Netzes: Viele Mesh-Router vergeben ein `/22` (192.168.8.0 bis 192.168.11.255), und eine `/24`-Regel sperrt dort jedes Handy aus, das eine Adresse mit .69, .70 oder .71 bekommt, sodass Yusri ab und zu nicht mehr zu gehen scheint. `ip -4 addr` auf dem Computer zeigt die Größe hinter seiner Adresse, etwa `192.168.8.64/22`. Yusri ändert die Firewall nie selbst.

### Fertige Befehle: such dir deinen Weg aus

Such die passende Zeile aus, kopiere ihren Block und prüfe, was du sehen solltest. Führe alles in Yusris eigenem Ordner aus (dem Ordner `yusri`, den du geklont hast). Handys öffnen dann die Adresse, die Yusri ausgibt.

**1. Das Startskript, der übliche Weg** (Mac oder Linux; unter Windows `start.bat`):

```bash
./start.sh
```

Du solltest `Yusri is running.` und zwei Adressen sehen, eine davon mit `:8080` am Ende. Mit Strg+C stoppst du es.

**2. Das Startskript auf einem eigenen Port** (wenn 8080 belegt ist, zum Beispiel von einem anderen Yusri):

```bash
HOUSEHOLD_PORT=8097 ./start.sh
```

Die Adressen sollten auf `:8097` enden. Mit Firewall lass nur dein Heimnetz herein, in der echten Größe deines Netzes:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8097 proto tcp comment 'Yusri'
```

**3. Das Startskript mit der KI auf einem anderen Computer** (dort läuft Ollama mit `OLLAMA_HOST=0.0.0.0 ollama serve`):

```bash
OLLAMA_URL=http://192.168.1.50:11434 ./start.sh
```

Du solltest `The AI model ... is ready on http://192.168.1.50:11434` sehen. Hier wird nichts heruntergeladen. Beides lässt sich verbinden: `OLLAMA_URL=http://192.168.1.50:11434 HOUSEHOLD_PORT=8097 ./start.sh`. Unter Windows sucht `start.bat` Ollama weiter auf diesem Computer: Setze zuerst `OLLAMA_URL` und ignoriere seine Ollama-Warnung.

Yusri übernimmt diese Adresse beim ersten Start als KI-Server, solange auf der Seite KI-Modell (Mehr, Einstellungen, KI-Modell) noch nichts gewählt wurde: Die Seite zeigt dann den anderen Computer und wählt das beste dort installierte Modell. Was du später auf dieser Seite wählst, gilt immer vor `OLLAMA_URL`. Die Adresse muss eine aus deinem Heimnetz sein, und `127.0.0.1`, `localhost`, `host.docker.internal` und `ollama` zählen als dieser Computer.

Ein kleines Modell kann nicht alles übersetzen. Für Namen auf Französisch oder Arabisch braucht es das größere `qwen3.5:4b` (etwa 3,4 GB Speicher); mit dem kleinen `qwen3.5:2b` sagt Yusri „Die KI hat den Namen nur abgeschrieben, nicht übersetzt“ und du schreibst die Übersetzung selbst. Ein KI-Server mit dem größeren Modell löst das.

**4. Docker, mit dem Ollama des Computers** (Linux; auf Mac oder Windows genügt `docker compose up -d --build`):

```bash
cp .env.example .env
nano .env
mkdir -p data
sudo docker compose -f compose.yaml -f compose.host.yaml up -d --build
```

Setze in `.env` mindestens `HOUSEHOLD_ADDRESS` auf die Adresse dieses Computers und `HOUSEHOLD_PORT` für einen eigenen Port. Dann prüfe:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/
```

Du solltest `200` sehen (mit deinem Port). Startet der Container immer wieder neu mit „unable to open database file“, gehört der Datenordner root: `sudo chown 1000:1000 data`.

**5. Docker, mit Ollama in einem zweiten Container** (noch kein Ollama auf dem Computer):

```bash
cp .env.example .env
echo 'OLLAMA_URL=http://ollama:11434' >> .env
mkdir -p data
sudo docker compose --profile ai up -d --build
sudo docker compose exec ollama ollama pull qwen3.5:2b
```

Nimm statt `qwen3.5:2b` das Modell, das **Mehr → Einstellungen → KI-Modell** für deinen Speicher empfiehlt, wenn es abweicht.

**Ein gemeinsames Ollama ist der Normalfall.** Läuft Ollama schon auf dem Computer, nutzt jedes Yusri dort es mit, und seine Modelle werden nicht noch einmal geladen. Daraus folgt: Alle teilen sich den Speicher, und **Entfernen** auf der KI-Modell-Seite löscht ein Modell für alle, die dieses Ollama nutzen. Was gerade im Speicher geladen ist:

```bash
ollama ps
```

**Ein eigenes Ollama nur für dieses Yusri** ist deine Wahl und lohnt nur, wenn dein Computer zwei Modelle gleichzeitig im Speicher hält. Starte ein zweites auf einem anderen Port, in einem zweiten Terminal, und richte Yusri darauf aus:

```bash
OLLAMA_HOST=127.0.0.1:11435 ollama serve
```

```bash
OLLAMA_URL=http://127.0.0.1:11435 ./start.sh
```

Es nutzt denselben Modellordner wie das erste, also wird nichts doppelt geladen. Um von Null zu beginnen, siehe [Neu beginnen](#neu-beginnen).

### Yusri aktualisieren

Eine neue Version erscheint als neues Release auf der Projektseite. Mach zuerst ein Backup: **Mehr → Einstellungen → Daten und Backup → Backup erstellen** (bis Version 1.2.3: Mehr → Daten und Backup). Dann beende Yusri (Strg+C in dem Fenster, in dem es läuft), öffne ein Terminal im Ordner von Yusri, führe `git pull` aus und starte es wieder mit `./start.sh` (unter Windows `start.bat`). Deine Daten bleiben im Ordner `data`, und vor einem Update, das die Speicherung der Daten ändert, legt Yusri eine Kopie in `data/backups` ab. Mit Docker siehe den nächsten Abschnitt.

### Mit Docker (optional)

Das Startskript bleibt der Hauptweg. Läuft auf dem Computer schon Docker (zum Beispiel mit Dockge), kann Yusri als weiterer Container laufen, und Docker startet es dann nach jedem Neustart von selbst. Geh die Schritte der Reihe nach durch; jeder Befehl hat sein eigenes Feld zum Kopieren.

**Was du brauchst:** Docker, etwa 5 GB freien Speicher und eine KI: das Ollama dieses Computers, ein Ollama in einem zweiten Container oder einen KI-Server in deinem Netzwerk. Setze unter Linux `sudo` vor `docker`, wie es die Felder unten tun, außer dein Benutzer gehört zur Gruppe `docker`. Diese Gruppe gibt Rechte wie root über den ganzen Computer, darum ist `sudo` zum Ausprobieren die sicherere Wahl. Auf einem Mac oder unter Windows lässt du `sudo` weg.

**Auf dieser Seite**

- [Teil 1. Installation: sieben Schritte](#teil-1-installation-sieben-schritte)
  [1 Docker](#schritt-1-docker-installieren) · [2 Ordner](#schritt-2-yusris-ordner-öffnen) · [3 Einstellungen](#schritt-3-einstellungen) · [4 Datenordner](#schritt-4-datenordner-selbst-anlegen) · [5 KI und Start](#schritt-5-wähle-wo-die-ki-läuft-und-starte) · [6 Firewall](#schritt-6-handys-hereinlassen-firewall) · [7 Prüfen](#schritt-7-prüfen-ob-es-läuft) · [Wenn es nicht klappt](#wenn-die-installation-nicht-klappt)
- [Teil 2. Danach (optional)](#teil-2-danach-optional): [Familien-Computer](#als-der-eine-familien-computer-laufen) · [Aktualisieren](#auf-eine-neue-version-aktualisieren) · [Stoppen und starten](#stoppen-und-wieder-starten) · [Einstellungen](#docker-einstellungen) · [Dockge](#in-dockge-nutzen) · [Neue Version testen](#eine-neue-version-zuerst-ausprobieren)

---

#### Teil 1. Installation: sieben Schritte

##### Schritt 1. Docker installieren

[Docker Desktop](https://docs.docker.com/desktop/) auf einem Mac oder unter Windows, unter Linux die Docker Engine ([Installationsschritte](https://docs.docker.com/engine/install/)). Prüfe es dann:

```bash
docker compose version
```

Es zeigt eine Versionsnummer.

##### Schritt 2. Yusris Ordner öffnen

Der Ordner `yusri`, den du unter [Yusri installieren](#yusri-installieren) geklont hast:

```bash
cd yusri
```

##### Schritt 3. Einstellungen

Kopiere die Beispieldatei und öffne sie:

```bash
cp .env.example .env
```

```bash
nano .env
```

Trage bei `HOUSEHOLD_ADDRESS` die Adresse dieses Computers in deinem Heimnetz ein, etwa `192.168.1.20`; Yusri zeigt sie den Handys. Für einen eigenen Port setze `HOUSEHOLD_PORT` (zum Beispiel `8097`); die Startmeldung und jede Adresse, die Yusri zeigt, nennen dann ihn. Speichere mit Strg+O, Enter und verlasse den Editor mit Strg+X. So findest du die Adresse:

```bash
hostname -I
```

Auf einem Mac ist es stattdessen `ipconfig getifaddr en0`.

##### Schritt 4. Datenordner selbst anlegen

Mach das vor dem ersten Start:

```bash
mkdir -p data
```

Yusri läuft im Container als Benutzer Nummer 1000. Legt stattdessen Docker den Ordner an (als root, das passiert unter `sudo`), kann Yusri dort nicht schreiben und startet immer wieder neu mit „unable to open database file“. Ist dein eigener Benutzer nicht Nummer 1000 (`id -u` zeigt es) oder erscheint diese Meldung, gib den Ordner an 1000:

```bash
sudo chown 1000:1000 data
```

##### Schritt 5. Wähle, wo die KI läuft, und starte

Nimm **einen** Fall, nicht zwei. Jeder Startbefehl baut Yusri aus diesem Ordner neu (`--build`), damit nie eine alte Kopie von einem früheren Versuch läuft. Der erste Bau dauert ein, zwei Minuten.

**Fall A. Linux, und Ollama ist schon auf diesem Computer** (du hast das Startskript benutzt oder es installiert). Seine Modelle zeigt die Seite KI-Modell sofort, also wird nichts doppelt geladen. Ollama lässt dort nur den Computer selbst herein, und ein Container zählt als anderer Computer; darum nutzt Yusri das Host-Netzwerk, und Ollama bleibt privat:

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml up -d --build
```

**Fall B. Mac oder Windows, und Ollama ist auf diesem Computer:**

```bash
docker compose up -d --build
```

**Fall C. Noch kein Ollama: eines in einem zweiten Container starten.** Es hat zuerst kein Modell:

```bash
echo 'OLLAMA_URL=http://ollama:11434' >> .env
```

```bash
sudo docker compose --profile ai up -d --build
```

Öffne dann **Mehr → Einstellungen → KI-Modell** und tippe unter dem Modell, das Yusri für deinen Speicher empfiehlt, auf **Installieren** (die Seite zeigt seine Größe, etwa 3 GB, und den Fortschritt). Von Hand geht es so, mit dem Namen des Modells von dieser Seite:

```bash
sudo docker compose exec ollama ollama pull qwen3.5:2b
```

**Fall D. Die KI läuft auf einem anderen Computer deines Heimnetzes.** Trage zuerst seine Adresse in `.env` ein, starte dann wie in Fall A oder B:

```bash
echo 'OLLAMA_URL=http://192.168.1.50:11434' >> .env
```

##### Schritt 6. Handys hereinlassen (Firewall)

Der Port ist für das ganze Netzwerk offen. Ist eine Firewall an, erlaube ihn nur für dein Heimnetz (die echte Größe deines Netzes: siehe „Linux mit Firewall“ oben). Unter Linux geht der Port wie bei jedem Programm durch die Firewall des Computers; auf einem Mac oder unter Windows ist dieser Schritt nicht nötig:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp
```

Nimm deinen eigenen Port, wenn du in Schritt 3 einen eingestellt hast.

##### Schritt 7. Prüfen, ob es läuft

```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/
```

Du solltest `200` sehen (mit deinem Port). Öffne dann auf einem Handy `http://192.168.1.20:8080`, mit deiner eigenen Adresse. **Mehr → Einstellungen → Über Yusri** zeigt die Version. Stimmt etwas nicht, sagen es die letzten Zeilen von Yusris Protokoll:

```bash
sudo docker compose logs --tail 30 yusri
```

##### Wenn die Installation nicht klappt

> [!WARNING]
> **Du siehst:** Der Container startet immer wieder neu, und das Protokoll sagt „unable to open database file“.
>
> **Was du tust:** Der Datenordner gehört root. Gib ihn an Benutzer 1000 und starte dann neu (Schritt 5):
>
> ```bash
> sudo chown 1000:1000 data
> ```

> [!WARNING]
> **Du siehst:** Die Seite KI-Modell meldet, dass keine Antwort kommt (Linux).
>
> **Was du tust:** Starte mit Fall A in Schritt 5, dem mit `compose.host.yaml`. Sonst erreicht der Container das Ollama des Computers nicht.

> [!WARNING]
> **Du siehst:** Handys kommen nicht an die Adresse.
>
> **Was du tust:** Erlaube den Port in Schritt 6 und prüfe, dass `HOUSEHOLD_ADDRESS` in `.env` die Adresse dieses Computers ist.

> [!WARNING]
> **Du siehst:** Mehr → Einstellungen → Über Yusri zeigt eine ältere Version als erwartet.
>
> **Was du tust:** Ein Image von einem früheren Versuch wurde wiederverwendet. Starte noch einmal mit `up -d --build`, der Zeile aus Schritt 5.

> [!WARNING]
> **Du siehst:** Der Port ist belegt.
>
> **Was du tust:** Ein anderes Programm nutzt 8080. Setze `HOUSEHOLD_PORT` in `.env` (Schritt 3) und starte neu.

> [!TIP]
> **Geschafft.** Hat Schritt 7 `200` gezeigt, läuft Yusri in Docker. Alles unten ist optional, für später.

---

#### Teil 2. Danach (optional)

##### Als der eine Familien-Computer laufen

Docker startet Yusri, und Caddy für HTTPS, nach jedem Neustart von selbst; Ollama startet als eigener Dienst (Linux, Ollama auf dem Computer). Beende vorher das Startskript, damit nur ein Yusri läuft. Schreibe das in die Datei `.env`:

```bash
HOUSEHOLD_ADDRESS=192.168.1.20                  # dieser Computer im Heimnetz
HOUSEHOLD_TAILSCALE_NAME=                       # mit Fernzugriff: der Name dieses Computers, etwa yusri.tail1234.ts.net
```

Dann einmal starten; danach kommt es von selbst wieder. Caddy teilt das Netzwerk des Computers und erreicht Yusri direkt, also geht sein Port 8443 genauso durch die Firewall:

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml --profile https up -d --build
```

Deine Daten bleiben im Ordner `data`, und Caddy behält seine Zertifikate dort, also vertrauen Handys Yusri weiter.

##### Auf eine neue Version aktualisieren

Deine Daten bleiben. Mach zuerst ein Backup (**Mehr → Einstellungen → Daten und Backup → Backup erstellen**; bis Version 1.2.3: Mehr → Daten und Backup). Hole die neuen Dateien und starte dann mit derselben Zeile wie beim ersten Mal noch einmal:

```bash
git pull
```

```bash
sudo docker compose -f compose.yaml -f compose.host.yaml --profile https up -d --build
```

##### Stoppen und wieder starten

Nimm dieselben Wörter `-f` und `--profile` wie beim Start:

```bash
sudo docker compose down
```

```bash
sudo docker compose up -d
```

##### Docker-Einstellungen

`compose.yaml` liegt in Yusris Ordner. Diese Einstellungen gehören in eine Datei `.env` daneben oder in deinen Container-Manager. `.env.example` nennt jede Einstellung mit ihrem Standard: Kopiere sie nach `.env` und ändere, was du brauchst. Die wichtigsten:

| Einstellung | Was |
|---|---|
| `HOUSEHOLD_ADDRESS` | Die Adresse dieses Computers im Heimnetz, etwa `192.168.1.20`, damit Yusri den Handys die richtige zeigt |
| `OLLAMA_URL` | Wo die KI läuft: das Ollama des Computers (Standard), `http://ollama:11434` mit dem Profil `ai`, oder ein KI-Server |
| `HOUSEHOLD_DATA` | Der Datenordner auf diesem Computer, `./data`, wenn du nichts änderst |
| `TZ` | Die Zeitzone der Familie, `Europe/Berlin`, wenn du nichts änderst. Sie bestimmt, welcher Tag heute ist, und die Uhrzeit von Einträgen aus Kalenderdateien in einer anderen Zone |
| `YUSRI_MEMORY`, `OLLAMA_MEMORY` | Speichergrenzen (1 GB und 6 GB), damit Yusri den anderen Containern nie den Speicher nimmt |

##### In Dockge nutzen

Lege einen neuen Stack an, füge den Inhalt von `compose.yaml` und die Einstellungen oben ein und starte ihn. Das Image `ghcr.io/alswied/yusri` gibt es vielleicht noch nicht: Klappt das Laden nicht, baue es in Yusris Ordner mit `docker compose build`.

##### Eine neue Version zuerst ausprobieren

`compose.staging.yaml` startet ein zweites Yusri auf Port 8091 mit einer Kopie der Daten, das echte bleibt unberührt:

```bash
mkdir -p data-staging && cp data/backups/<letztes Backup>.db data-staging/household.db
YUSRI_TAG=<neuer Tag> docker compose -p yusri-staging -f compose.staging.yaml up -d
# Linux, mit Ollama auf dem Computer selbst:
HOUSEHOLD_PORT=8091 docker compose -p yusri-staging -f compose.staging.yaml -f compose.host.yaml up -d
```

Öffne `http://<Computer>:8091`, probiere es aus und entferne es mit
`docker compose -p yusri-staging -f compose.staging.yaml down`.

## Starten

1. Öffne am Computer das Terminal, gehe in den Ordner `yusri` und starte `./start.sh`. Unter Windows startest du `start.bat`.
2. Es erscheinen zwei Adressen. Nimm die mit **On phones and tablets**.
3. Verbinde dein Handy mit demselben WLAN und öffne diese Adresse im Browser.
4. Tippe auf deinen Namen in seiner Farbe oder auf **Person hinzufügen**. Keine Installation, kein Passwort. Das Handy merkt sich dich; zum Wechseln tippe oben auf deinen Namen. Steht dort **Yusri ist nicht erreichbar**, prüfe, ob der Computer an ist und das Handy im WLAN zu Hause, und tippe auf **Erneut versuchen**.

> **Tipp:** Lege die Seite auf deinem Home-Bildschirm ab, dann öffnet sie sich wie eine App.

**Jede Seite sieht gleich aus:** Ihr Titel steht oben in der Leiste, mit **‹** zum Zurückgehen auf inneren Seiten. Tippst du auf den Tab, in dem du schon bist, bleibt die Seite, wie sie ist, etwa eine Frage, die du gerade tippst, oder Yusris Antwort, und sie springt nur nach oben; auf einer inneren Seite geht es zurück zum Anfang des Tabs. **Hilfe auf jeder Seite:** Tippe auf das ⓘ oben in der Leiste, dann siehst du, wofür die Seite da ist, und bei Vorrat, Einkauf und Vorrat-Übersetzung, was jede Schaltfläche bedeutet. **Frag Yusri** dort zeigt Yusris ganze Hilfe dazu im Tab Start, sofort und ohne KI. So brauchst du dieses Handbuch nie, um herauszufinden, wie etwas geht.

## Kassenbon scannen

```mermaid
flowchart LR
  A["📷 Foto oder PDF"] --> B["Yusri liest ihn<br/>auf diesem Computer"]
  B --> C["Code prüft<br/>geht er auf?"]
  C --> D["✏️ Du prüfst<br/>markierte Zeilen zuerst"]
  D --> E["💾 Speichern"]
  E --> F["📦 Vorrat, Einkäufe,<br/>Statistik"]
  D -. "Verwerfen" .-> G["Nichts gespeichert"]
```

1. Tippe auf **Kassenbon fotografieren** oder **Foto oder PDF auswählen**.
2. Warte, während Yusri liest, und lass die Seite offen. Der Bildschirm sagt, wie lange es auf dem Computer etwa
   dauert, der liest, nach der Dauer eurer letzten Kassenbons dort. Vor dem ersten Bon nimmt er einen typischen Wert:
   unter einer Minute mit einem KI-Server oder einem schnellen Computer, mehrere Minuten auf einem Computer ohne
   Grafikchip. Antwortet der KI-Server nicht, sagt er, dass stattdessen dieser Computer liest, langsamer.
   Der Prüfbildschirm sagt dann, wer gelesen hat, etwa „Gelesen von diesem Computer (qwen3.5:2b), weil der KI-Server
   nicht geantwortet hat“. Klappt das Lesen nicht, bleibt der Grund mit deinem Foto auf dem Bildschirm, bis du auf
   **Erneut versuchen** oder **Schließen** tippst. Die KI liest eins nach dem anderen. Wird gerade der Kassenbon,
   die Heftseite, der Müllkalender oder der Plan eines anderen Handys gelesen, wartet deiner, und der Bildschirm sagt
   **Wartet auf einen anderen Auftrag…**, bis er dran ist.
3. Vergleiche die Angaben mit deinem Foto.
   - Die aktuelle Summe steht unten neben **Speichern** und ändert sich beim Bearbeiten.
   - Ein grüner Haken heißt: Die Zeilen ergeben die Summe.
   - Eine rote Meldung heißt: Etwas fehlt oder stimmt nicht.
4. Korrigiere, was nötig ist, und entferne oder ergänze Zeilen. Die Seite bleibt, wo du bist.
   - **Schon gespeichert** unter einem Namen zeigt deine Produkte mit fast gleichem Namen, etwa Banane für „BANANE LOSE“. Tippe darauf, wenn es dasselbe Produkt ist, damit es nicht doppelt gespeichert wird. Yusri merkt sich die Wahl.
   - Beim Tippen in **Geschäft** oder **Filiale oder Adresse** werden Geschäfte aus deinen gespeicherten Kassenbons vorgeschlagen, jeweils mit Adresse. Tippe auf eines, um beides einzutragen.
   - Eine Menge in eigener Zeile, etwa „2 x 0,39“ über dem Artikel (Netto) oder darunter, wird bei **Wie viele** nur eingetragen, wenn Menge × Einzelpreis genau den Zeilenpreis ergibt. Sonst bleibt 1 stehen, prüfe also Artikel, die du mehrmals gekauft hast.
   - Ergeben die Zeilen nicht die Summe, liest Yusri den Bon noch einmal aus einem schärferen Bild, bevor er ihn zeigt. Das findet kleine und eng gedruckte Zeilen und zählt nur, wenn es dann genau aufgeht. So ein Bon dauert etwas länger.
   - Ein gewogener Artikel, etwa „0,610 kg * 3,99 €/kg“ unter oder neben dem Namen, wird als nach Gewicht verkauft eingetragen, **0,61 kg**, nur wenn Gewicht × Kilopreis den Zeilenpreis ergibt. Sonst steht 1 Stück da, prüfe also Obst und Gemüse.
5. Öffne bei einer Zeile **Marke, Barcode, Ablaufdatum, Notiz und mehr** für weitere Angaben.
6. Tippe auf **Speichern**. Felder mit * sind Pflicht, und was fehlt, wird rot.

Erst das Speichern zählt. **Dein Foto wird nie gespeichert:** Nur was du bestätigst, bleibt erhalten. Die eine
Ausnahme ist eine Wahl, die ein Admin fürs Feintuning trifft: [Trainingsdaten](#trainingsdaten-optional).

| Das kannst du ergänzen | Wozu |
|---|---|
| Marke und Barcode | Unterscheidet ähnliche Produkte. Yusri trägt Barcodes nur ein, wenn der Kassenbon sie auf mindestens der Hälfte der Zeilen druckt |
| In einer Packung | Vergleicht Preise fair: Preis pro Kilo oder Liter |
| Ablauf- und Herstellungsdatum | Zeigt, was bald aufgebraucht werden sollte |
| Preisbedingung | Trennt Normal-, Mitglieds-, Coupon- und Rabattpreise |
| Notiz | Alles, was du dir merken möchtest |

Yusri merkt sich deine Korrekturen. Taucht dieselbe Zeile wieder auf, ist sie schon ausgefüllt. Scheint ein Kassenbon bereits gespeichert zu sein, warnt Yusri dich.

Entferne den Haken bei **Im Vorrat führen** für alles, was du nicht zu Hause hast, zum Beispiel ein Essen im Restaurant.

**Pfand.** Eine Zeile mit Pfand oder Leergut bekommt von selbst die Kategorie **Pfand**, mit einem Hinweis an der Zeile. Sie kommt nie in den Vorrat, wird nie als Produkt vorgeschlagen und nie auf die Einkaufsliste gesetzt. Geld zurück für Leergut zählt genauso. Normalerweise bleibt beides aus den Ausgaben heraus, weil das Pfand zurückkommt. Um beides zu zählen oder die Wörter zu ändern, gehe zu **Mehr → Einstellungen → Pfand**. Die Summe des Kassenbons bleibt immer wie gedruckt. Du kannst **Pfand** auch selbst als Kategorie einer Zeile wählen.

## Vorrat

**Vorrat** zeigt, was da ist: gelb, was in 14 Tagen abläuft, und rot, was abgelaufen ist. Tippe auf **−**, wenn du eins verbrauchst, und auf **+**, wenn eins dazukommt. Jedes Tippen wird sofort gespeichert. **−** zählt als verbraucht, so lernt Yusri euer Tempo, und **+** korrigiert die Menge. Nimm **+** für eine falsche Menge, nicht für Einkäufe: Es speichert weder Kauf noch Preis. Hast du versehentlich **+** getippt, mach es mit **−** rückgängig, dann zählt nichts als verbraucht. Tippe auf den Namen, um einen Artikel zu ändern. Für Verdorbenes tippe auf die drei Punkte, dann auf **Weggeworfen**. Unter jedem Namen steht die Kategorie, und innerhalb von 14 Tagen vor dem Ablauf auch das Ablaufdatum. Preise findest du unter **Mehr → Produkte**. So entsteht auch dein Verbrauchsverlauf.

Tippe oben in der Leiste von Vorrat oder Einkauf auf das **ⓘ**, um zu sehen, was jede Schaltfläche bedeutet. Um etwas als verdorben zu markieren, tippe auf die drei Punkte daneben, dann auf **Weggeworfen**, und gib an, wie viel: Es zählt als Abfall, nicht als verbraucht. Mengen stehen mit höchstens zwei Nachkommastellen da, 1,001 kg also als 1 kg. **Gezählt in** wählst du aus einer Liste: Stück, g, kg, ml, cl oder l. Jedes Preis- oder Mengenfeld nimmt ein Dezimalzeichen, auf Deutsch das Komma, auf Englisch den Punkt: Das andere wird beim Tippen dazu.

### Vorrat ändern

Tippe auf den Namen eines Artikels, um Name in beiden Sprachen, Menge, Kategorie, Einheit, Notiz oder Ablaufdatum zu ändern. Jede Charge behält ihr eigenes Datum. Deine Kassenbons bleiben unverändert, und ein Medikament behält immer ein Ablaufdatum. Preise änderst du, indem du den Kassenbon unter **Einkäufe → Einkäufe** korrigierst. Nach Speichern oder Abbrechen ist die Liste dort, wo du warst.

### Produktangaben korrigieren

Öffne **Mehr → Produkte**. Im ersten Tab stehen alle Produkte, auch aufgebrauchte. Suche nach Name, Marke oder Barcode und tippe auf eines, um Marke, Barcode oder Packungsgröße zu ändern, dazu alles aus dem Vorrat-Formular. Frühere Einkäufe behalten die Angaben von damals. Zwei Produkte können nicht denselben eigenen Barcode haben, aber ein Produkt wird auch über jeden Barcode gefunden, mit dem es gekauft oder hinzugefügt wurde.

**Suchen, sortieren und auswählen:** Im Tab Vorrat findest du über **Im Vorrat suchen** einen Artikel nach Name, Marke, Barcode oder Kategorie. Wie jedes Textfeld hat es ein graues ✕, das es leert. **Filter** daneben enthält jede Wahl: was angezeigt wird (**Alle**, bald ablaufend, **Immer da haben**, **Nur einmal** oder nicht entschieden), die Reihenfolge (Name, Kategorie, Ablaufdatum oder Restmenge) und eine Kategorie. Eine Wahl erscheint als Chip mit ✕ zum Zurücknehmen, und der Knopf zählt sie. Ein Tippen neben das Fenster schließt es, ohne etwas zu ändern. Jede Liste funktioniert so: Vorrat, Einkauf, Kalender, Einkäufe, Statistik und Vorrat-Übersetzung. Tippe auf **Auswählen**, hake mehrere Artikel ab und wähle eine Aktion für alle: **Immer da haben**, **Nur einmal**, **Weggeworfen** oder eine neue Kategorie.

### Ohne Kassenbon hinzufügen

Kassenbon verloren? Du kannst trotzdem den Überblick behalten.

1. Tippe bei **Vorrat** auf **Scannen** und fotografiere den Barcode des Produkts, nah und bei gutem Licht. Hast du schon ein Foto? Tippe auf **Foto**.
2. Yusri erkennt Produkte, die es schon kennt. Bei einem neuen gibst du den Namen einmal ein. Dasselbe Produkt aus einem anderen Laden hat oft einen anderen Barcode: Wähle einmal euer Produkt, danach findet auch dieser Barcode es.
3. Prüfe Menge und Kategorie, und ergänze auf Wunsch ein Ablaufdatum. Keine Kategorie passt? Wähle **Sonstiges** und tippe eine neue ein, zum Beispiel Haustiere. Sie bleibt für das nächste Mal in der Liste, auch bei Kassenbons.
4. Tippe auf **Zum Vorrat hinzufügen**.

Während du einen Namen tippst, zeigt Yusri gespeicherte Produkte, deren Name das Getippte enthält oder fast gleich ist. Tippe darauf, um dazu hinzuzufügen, statt ein zweites Produkt anzulegen. So funktioniert jedes Feld für einen Produktnamen: von Hand hinzufügen, die Kassenbon-Prüfung, die Einkaufsliste, einen Einkauf ändern und die Vorschläge von Frag Yusri. Den Namen eines Produkts selbst zu ändern gehört nicht dazu, denn das ergäbe nur zwei Produkte mit einem Namen.

Tippe auf das runde **+** neben der Suche für lose Ware. Kennst du den Preis, gib ihn ein. Sonst zeigt Yusri eine Schätzung aus deinem letzten Kauf oder aus ähnlichen Produkten. Schätzungen sind immer gekennzeichnet und zählen nicht zu deinen Ausgaben. Gibt es nichts Vergleichbares, bleibt der Preis unbekannt.

**Was die Felder bedeuten:**

| Feld | Bedeutung | Beispiel |
|---|---|---|
| **Verkauft als** * | So, wie der Laden es verkauft: einzelne Stücke, Packungen (Beutel, Karton, Flasche), nach Gewicht oder nach Volumen. Die Felder darunter passen sich an | Packungen |
| **Wie viele** * | Wie viele Stück oder Packungen du gekauft hast, oder wie viel nach Gewicht oder Volumen | 1 |
| **In einer Packung** * und ihre Einheit | Nur bei Packungen: was in einer steckt, nicht wie viele du gekauft hast | 5 Stk. für einen Beutel mit 5 Fladenbroten, 1 l für eine Flasche Milch |
| **Preis pro …** und **Gesamtpreis** | Tipp eines von beiden ein: Das andere wird aus der Anzahl ausgerechnet. Pro kg oder l, wenn nach Gewicht oder Volumen verkauft | 1,49 € pro Pkg., 2 Packungen, also 2,98 € gesamt |

In der Vorratsliste zeigt jeder Artikel seine Anzahl mit kurzer Einheit, etwa **1 Pkg.**, **6 Stk.** oder **1,25 kg**, und eine Packung zeigt unter dem Namen, was darin ist, etwa *à 5 Stk.*. Eine früher von Hand getippte Einheit wie *Stück* oder *pieces* zählt als Stück.

**Coupons:** Ein Coupon erscheint nicht als Produkt. Yusri zieht ihn von den Artikeln ab, zu denen er gehört, und jeder Artikel zeigt den Preis davor und danach. Ein Coupon für ein Produkt geht von diesem Produkt ab. Ein allgemeiner Coupon wird auf den Kassenbon verteilt, außer auf das Pfand. Die Preise werden aufgeteilt, ein Artikelpreis kann also etwas von der Rechnung des Geschäfts abweichen, aber die Summe bleibt genau.

**Ein Rabatt, den der Scan nicht gefunden hat:** Tippe unter den Zeilen neben **+ Artikel** auf **% Rabatt**. Schreib Prozent oder einen Betrag und wähle alle Artikel oder einzelne; jeder Artikel zeigt seinen neuen Preis, und Yusri sagt, ob der Kassenbon dann stimmt. **Hinzufügen** verteilt den Rabatt nach Preis, auf den Cent genau. Yusri trägt nie von selbst einen ein und schlägt keinen vor: Wenn Zeilen und Summe nicht passen, kann es genauso gut ein Lesefehler sein. Tippe auf die Zeile **Rabatt**, um ihn zu ändern oder zu entfernen, auch später beim Korrigieren des gespeicherten Kassenbons; dann ist er ein einziger Betrag. Ein Artikel mit Coupon behält ihn und bekommt keinen zweiten Rabatt. Pfand und Geld zurück bekommen nie Rabatt.

## Frag Yusri

```mermaid
flowchart LR
  A["⌨️ Du tippst eine Anfrage"] --> B["Die KI erkennt,<br/>was du meinst"]
  B --> C["Code findet die Antwort<br/>in euren Daten"]
  C --> D{"Eine Änderung?"}
  D -- "nein" --> E["💬 Die Antwort"]
  D -- "ja" --> F["Du tippst auf Bestätigen"]
  F --> G["💾 Gespeichert"]
```

Tippe eine Anfrage in **Frag Yusri** im Tab **Start** und dann auf **Fragen**. Am Computer fragt auch Enter, und Umschalt+Enter beginnt eine neue Zeile; am Handy beginnt die Eingabetaste eine neue Zeile, und nur **Fragen** sendet. Das Feld wächst beim Tippen mit. Das dauert etwa 2 Sekunden, oder länger, wenn die KI erst laden muss.

| Versuche | Du bekommst |
|---|---|
| Was läuft diese Woche ab? | Eine Liste aus deinem Vorrat |
| Was muss ich diese Woche machen? | Deine Termine und Aufgaben |
| Was habe ich heute? oder Was von Routinen und Aufgaben habe ich heute? | Termine, Aufgaben, die heutigen Routinen mit ihrem Stand und die Müllabfuhr, zusammen |
| Wann wird die Biotonne abgeholt? Welche Tonne muss diese Woche raus? Wer stellt die Tonnen raus? | Daten aus dem gespeicherten Müllkalender und wer zuständig ist |
| Was kannst du? oder Liste alle Funktionen auf | Jede Funktion in einer Zeile, aus der Hilfe |
| Wie setze ich meine PIN? Warum dauert das Lesen eines Kassenbons so lange? | Eine kurze Antwort aus Yusris eigener Hilfe, darunter die Absätze der Hilfe zum Prüfen |
| Ist der Server verbunden? Wie verbinde ich ein weiteres Handy? Wie ändere ich das KI-Modell? Wie funktioniert Yusri ohne Server? Wie ziehe ich aufs iPhone um? Wie wird das Wetter? | Sofort eine Antwort, ohne die KI: die Adresse und seit wann der Server läuft, die Schritte, und für einen Admin eine Taste zur Seite. Wetter hat Yusri nicht |
| Wann ist Selims nächste U-Untersuchung? Welche Impfungen sind fällig? | Zeilen von der Seite Kinder, mit ihren Daten. Es entscheidet die Ärztin oder der Arzt |
| Was soll ich wann kaufen? | Den nächsten Einkaufstag und was ihr braucht |
| Habe ich diese Woche eine Aufgabe verpasst? Was ist jetzt am wichtigsten? | Aufgaben, deren Tag vorbei und die noch offen sind; der heutige Plan mit allem Überfälligen |
| In welchem Markt kaufe ich am meisten? Wann habe ich zuletzt eingekauft? | Eure Läden nach Kassenbons sortiert, oder euer letzter Kassenbon mit den vorherigen |
| Was steht diese Woche für die Kinder an? | Die eigenen Termine und Aufgaben der Kinder in diesen Tagen und ihre Vorsorge |
| Wie entstehen Yusris Antworten? Wozu eine KI ohne Internet? | Eine kurze Antwort aus Yusris Hilfe |
| Wie viel haben wir im Oktober bei Rewe ausgegeben? | Die Summe aus euren Kassenbons |
| Füge 2 Liter Milch hinzu, haltbar bis 20. November | Ein Formular zum Prüfen |
| Mia hat am Dienstag um 15 Uhr Zahnarzt | Ein Formular zum Prüfen |
| *und morgen?* nach *Was steht heute an?* | Der Plan für morgen: Eine kurze Nachfrage nutzt die Frage davor |

**Die Antwort bleibt im Tab Start,** bis du sie löschst, so kannst du ihren Schritten auf anderen Seiten folgen und zurückkommen. Verlässt du Start, während Yusri nachdenkt, zeigt Start weiter, dass es nachdenkt, und dann die Antwort. **⌃** klappt die Antwort auf eine Zeile ein, **⌄** öffnet sie wieder; **✕** löscht Frage und Antwort. Eine neue Frage ersetzt sie.

**Nichts ändert sich, bevor du auf Bestätigen tippst.** Prüfe das Formular, korrigiere etwas und ergänze, was fehlt, zum Beispiel das Ablaufdatum eines Medikaments.

**Ein Gruß allein**, etwa *Hallo!* oder *Guten Morgen*, bekommt Yusris eigenes kurzes Hallo mit zwei Beispielfragen, jedes Mal gleich. Er geht nie an die KI, so bekommen auch Kinder immer dieselbe freundliche Antwort.

**Mehrere Dinge auf einmal:** „wir brauchen Butter und Käse“ ergibt für jedes ein eigenes Formular. Bestätige oder verwirf jedes einzeln.

**Mehr als feste Antworten:** Du kannst auch nach Ideen, Auswertungen oder der Bedienung der App fragen, zum Beispiel: „Was kann ich mit dem kochen, was ich habe?“, „Wie können wir weniger ausgeben?“ oder „Wie füge ich einen Kassenbon hinzu?“ Ideen kommen von der KI auf Basis einer Zusammenfassung deiner Daten, prüfe sie also bitte. Enthält eine Antwort eine Zahl, die nicht in deinen Daten steht, zeigt Yusri sie nicht. Alles andere, etwa „Erzähl mir, was bei Selim ansteht“ oder „Wer war Napoleon?“, beantwortet die KI aus einer Zusammenfassung von allem, was in der App gespeichert ist, von jeder Seite, und aus ihrem Wissen, ohne Internet, das kann also falsch sein. Eine Frage zu eurem Haushalt beantwortet sie nur aus euren Daten: Ist etwas nicht gespeichert, sagt Yusri das, statt zu raten. Fragen, die etwas erklären sollen, etwa „Was ist der Unterschied zwischen Biotonne und Restmüll?“, gehen auch an die KI. Der Plan einer Woche zeigt jede Routine einmal, mit geplanten und erledigten Tagen.

Yusri gibt nie medizinische Ratschläge. **Ist es vielleicht ein Notfall**, etwa weil jemand Reiniger, eine Batterie oder zu viele Tabletten geschluckt hat oder nicht atmet, sagt Yusri sofort, dass ihr den Notruf oder eine Giftnotrufzentrale anrufen sollt, ohne die KI und auch, wenn sie aus ist. Es erkennt das an Wörtern und kann einen übersehen, wartet also nie auf Yusri: Ruft an. Frag gleich danach *Wen soll ich anrufen?* oder *Was soll ich tun?*, dann sagt Yusri es noch einmal, mit dem Rat, am Telefon zu bleiben. Zehn Minuten lang bekommt jede weitere Frage dazu, etwa *Soll ich Milch geben?*, dieselbe Antwort und nie ein Wort der KI. Etwas für die Einkaufsliste oder den Kalender öffnet weiter sein Formular, mit dem Hinweis auf den Notruf darüber; nur was klar etwas anderes betrifft, kommt ohne ihn. Erzählst du, dass es jemandem nicht gut geht, gibt die KI auch dazu keinen Rat. **Kurze Nachfragen gehen:** Nach *Was steht heute an?* frag *und morgen?*; nach *Wie viel haben wir diesen Monat ausgegeben?*, *und letzten Monat?*; nach *Wann wird die Biotonne abgeholt?*, *und die Papiertonne?*; nach *Haben wir Milch?*, *und Butter?*; nach *Wann kann ich FitPark kündigen?*, *und der Handyvertrag?*. Yusri merkt sich deine letzte Frage 10 Minuten, nur für dich auf diesem Gerät, und die Antwort beginnt mit ↪ und der Frage, an die sie anschließt. **✕** vergisst sie. **Der KI antworten:** Nach einer Antwort der KI knüpft eine kurze Antwort wie *ja gerne* oder *nein danke* an diese Antwort an, und die KI tut, was sie angeboten hat. Eine kurze Nachricht, die sich auf eine Antwort davor stützt, ob von der KI oder vom Code, geht mit dieser Antwort samt Liste an die KI: *warum?*, *erzähl mehr*, *sortier sie nach Uhrzeit*, *nur die überfälligen*, *die zweite*, *kürzer bitte*, *auf Englisch*. Es zählt nur, wie sie anfängt, also bekommt eine Frage, die alles nennt, weiter ihre genaue Antwort. Jede andere Frage, die die KI in diesen 10 Minuten beantwortet, darf ebenfalls auf der Antwort davor aufbauen. Ein *ja* ohne etwas davor bittet dich um eine ganze Frage. Die KI soll gleich die ganze Antwort geben, schon sortiert, statt zu fragen, ob du mehr willst. Eine Frage, die alles nennt, steht wie bisher für sich. Ist die KI aus, funktionieren alle anderen Bildschirme weiter.

## Zwei Sprachen

Ein Haushalt nutzt zwei Sprachen. Die **Hauptsprache** kommt vom Land (Deutschland: Deutsch, Frankreich: Französisch; Anderes Land: Englisch) und ist die Sprache, in der Kassenbons gelesen werden. Die **zweite Sprache** wählst du aus den vier anderen (Englisch, Deutsch, Französisch, Spanisch, Arabisch). Yusri übersetzt Namen aus der Hauptsprache in die zweite. Willst du nur einen Namen pro Produkt und gar keine Übersetzung, wähle **Keine (nur eine Sprache)**: Dann gibt es kein zweites Feld, keine Übersetzung und keine Namen-Seite. Beide Entscheidungen sind ab dem Anlegen des Haushalts fest, damit gespeicherte Wörter nie unter der falschen Sprache erscheinen. Zum Neubeginnen siehe [Neu beginnen](#neu-beginnen) weiter unten: In der App lässt sich kein Haushalt löschen.

Alle sehen Produktnamen in ihrer eigenen Sprache, einstellbar unter **Mehr → Einstellungen → Aussehen und Sprache**. Eine Person sieht „Milch“, eine andere auf derselben Liste „milk“. Du kannst in beiden Sprachen schreiben, und Yusri findet dasselbe Produkt.

- Neue Namen werden wenige Sekunden nach dem Speichern übersetzt. Bis dahin stehen sie so da, wie sie eingegeben wurden.
- **Namen** (Mehr → Produkte, früher Vorrat-Übersetzung): Auf dem Handy sind die Namen eine Liste; tippe auf einen, um ihn zu öffnen und zu korrigieren. Auf einem breiten Bildschirm sind sie eine Tabelle. Filter hat auch **Nicht verwendet**: Namen, die kein Produkt, keine Kassenbon-Zeile und kein offener Listeneintrag nutzt, sie können also weg. **Kassenbon** zeigt jede Art, wie ein Produkt auf deinen Kassenbons stand, nie übersetzt. Tippe einen Text an, um einen Lesefehler zu korrigieren, und drücke Enter: Der Kassenbon behält, was gelesen wurde, die Seite zeigt deine Korrektur, und der nächste Kassenbon findet das Produkt unter beiden Schreibweisen. Ein Name, der nur der Text eines Kassenbons ist, etwa SULANINEN, gilt als verwendet.
- **Auf dem Kassenbon:** Oben in jeder Zeile steht die Zeile, wie die KI sie vom Papier gelesen hat. Daran erkennt Yusri den nächsten Kassenbon, und Trainingsdaten lernen daraus, deshalb sollte sie genau dem Papier entsprechen, Abkürzungen eingeschlossen. Ist sie falsch gelesen (Sehrkiye statt Sehriye), tippe auf den **Stift** und schreib sie wie gedruckt; das **ⓘ** erklärt es. Der Lesefehler wird ebenfalls gemerkt.
- **Kassenbon prüfen:** Die Zeilen stehen in einer kurzen Liste mit Name, Kategorie und Preis. Tippe auf eine, um sie zu öffnen, und noch einmal, um sie zu schließen; Getipptes bleibt. Eine Zeile mit **?** wurde unsicher gelesen, einer mit **!** fehlt etwas, etwa ein Preis. Fehlt beim Speichern etwas, öffnet Yusri diese Zeile. Eine offene Zeile hat **Produkt auf Deutsch** (die Sprache des Kassenbons, egal welche Sprache du nutzt) und **Produkt auf Englisch**. Änderst du eins, zieht das andere kurz danach nach; tippst du selbst in ein Feld, ändert das andere es nicht mehr. Solange ein Name übersetzt wird, steht es in der Zeile, und **Erneut versuchen**, wenn es nicht ging. Eine aus Versehen entfernte Zeile kommt mit **Zurück** im Hinweis unten wieder. Beide bleiben änderbar, weil Übersetzungen falsch sein können, und **Speichern** behält beide so, wie du sie gelassen hast.
- **Beide Schreibweisen siehst du,** wenn du auf einen Artikel tippst, oder unter **Mehr → Produkte → Namen** mit der Suche.
- **Eure eigenen Kategorien stehen auch in dieser Liste,** als eigene markiert. Das sind die Wörter, die eure Kassenbons mitgebracht haben, etwa „Blumen“ oder „School“, die vorher in beiden Sprachen gleich zu lesen waren. Korrigiere oder übersetze sie wie einen Namen. Eine Kategorie behält das Wort, unter dem sie gespeichert wurde, weil jedes Produkt und jede Kassenbon-Zeile darauf zeigt: Nur was du liest, ändert sich, und in ihrer Zeile gibt es keinen Mülleimer. Die sechs eingebauten Kategorien (Lebensmittel, Getränke, Haushalt, Medikamente, Hygiene, Sonstiges) übersetzt Yusri selbst; sie stehen auch in der Liste, als Yusri-Kategorie markiert, mit Feldern nur zum Lesen und ohne Übersetzen-Schaltfläche, damit jede Kategorie dort steht, egal wie sie hereinkam. Eine ältere Kassenbon-Zeile behält das gespeicherte Wort, damit die Statistik es weiter zeigen kann.
- **Namen prüfen:** Unter **Filter** im Tab Namen filtern **Alle** und **Gleich** die Liste, jeweils mit Anzahl. **Gleich** zeigt Namen, die in beiden Sprachen gleich geschrieben sind, etwa „Fool | Fool“; sie stehen oben. Jeder Name hat nach seinem Hinweis eine Übersetzen-Schaltfläche. Sie übersetzt, was jetzt in den Feldern steht, auch ungespeichert Getipptes: zuerst sofort einen fast gleichen gespeicherten Namen, etwa „Zwiebeln“ für „Zwieblen“, sonst die KI, in etwa einer Sekunde. **✓** nimmt ihn, und ein falsch geschriebenes Doppel wird mit dem richtigen Namen zusammengeführt. **✕** lehnt ihn ab. Nichts wird gespeichert: Jedes Tippen übersetzt neu, und ein zweites Tippen fragt nach einer anderen Formulierung, die die abgelehnten meidet. Passt der Name schon, steht **Passt so** da. Beim Speichern eines Namens bleiben deine Suche und deine Stelle auf der Seite. Der Mülleimer entfernt nur die Übersetzung.
- Übersetzungen können falsch sein, besonders bei langen oder technischen Zeilen. Korrigiere sie an beiden Stellen. Yusri behält deine Fassung.

**Schreib beide Namen, dann übersetzt Yusri nicht.** Wenn du ein Produkt hinzufügst oder änderst, trag den Namen in beiden Sprachen ein. Beide bleiben genau so, wie du sie schreibst. Das ist ideal für Markennamen.

Unter **Mehr → Produkte → Namen** entfernst du einen Eintrag mit ✕. Verwendet ein Produkt den Namen noch, übersetzt Yusri ihn neu. Einträge, die nichts verwendet, sind markiert.

Titel von Terminen und Aufgaben werden nicht übersetzt.

### Neu beginnen

In der App lässt sich kein Haushalt löschen, also kann es auch kein Tipp aus Versehen tun. Zum Neubeginnen machst du es auf dem Computer, auf dem Yusri läuft: Yusri stoppen, den Datenordner beiseiteschieben und Yusri neu starten. Es legt einen neuen, leeren Haushalt an, und deine alten Daten bleiben im verschobenen Ordner (schiebe ihn zurück, um sie wieder zu nutzen). Nichts wird gelöscht. Führe das in Yusris eigenem Ordner aus; der Ordner heißt `data`, außer du hast `HOUSEHOLD_DATA` gesetzt.

Mit dem Startskript (vorher mit Strg+C stoppen):

```bash
mv data data-old
./start.sh
```

Mit Docker (unter Linux `sudo` vor `docker`):

```bash
docker compose down
mv data data-old
mkdir -p data
docker compose up -d
```

Ein Admin sieht unter **Mehr → Einstellungen → Über Yusri**, wo der Datenordner liegt.

## Erinnerungen

Jedes Produkt mit Ablaufdatum bekommt eine Erinnerung, solange noch etwas da ist. Erinnerungen erscheinen im Tab **Start** unter **Bitte ansehen**, mit einer Zahl am Tab. Jede hat einen Knopf: **Verbraucht**, oder **Weggeworfen**, wenn das Produkt schon abgelaufen ist. Die drei Punkte daneben enthalten den Rest: das andere von beiden, **Später** (3 Tage) und **Ausblenden**.

Medikamente sind normale Produkte: Wähle bei jedem Kassenbon die Kategorie **Medikamente**, dann ist das Ablaufdatum Pflicht. Ist eines abgelaufen, erinnert Yusri dich daran, es sicher zu entsorgen. Yusri gibt nie medizinische Ratschläge.

Wie früh du gewarnt wirst, änderst du unter **Mehr → Einstellungen → Mitteilungen**. Erinnerungen erscheinen in der App. Für eine Nachricht auf dem Handy, während Yusri zu ist, gibt es zwei Wege: den Kalender des Handys ([Kalender auf den Handys](#kalender-auf-den-handys)) oder Mitteilungen über HTTPS ([Online-Funktionen](#online-funktionen)).

## Einkaufen

```mermaid
flowchart LR
  A["📦 Vorrat und wie schnell<br/>ihr ihn braucht"] --> B["Liste füllen"]
  C["🗓️ Eure Einkaufstage"] --> B
  B --> D["🛒 Eine Liste,<br/>jeder Artikel mit Grund"]
  D --> E["✔️ Im Laden<br/>abhaken"]
  E --> F["Kassenbon scannen<br/>ergänzt den Vorrat"]
  F --> A
```

Der Tab **Einkauf** führt eine Liste für die ganze Familie. Sie aktualisiert sich selbst, so können zwei Personen gleichzeitig danach einkaufen.

**Nach Markt.** Jeder Artikel zeigt einen Markt: wo ihr ihn meistens kauft, gezählt aus euren Kassenbons, oder den, den ihr gewählt habt. Ändern geht mit dem kleinen Menü am Artikel (**Anderer…** fügt einen neuen Namen hinzu); Yusri merkt ihn sich für dieses Produkt. Die Liste ist nach Markt gruppiert, und **Filter** neben der Suche zeigt einen Markt auf einmal: Wähle **Lidl**, um nur zu sehen, was du dort kaufst, dazu alles ohne Markt, und werde dort fertig, bevor du zum nächsten Laden gehst. **Alle** zeigt wieder alles.

**Schnell öffnen** (mit HTTPS): Das Handy behält Yusris eigene Dateien und öffnet aus ihnen, also wartet es unterwegs nur auf eure Daten. Eine neue Version von Yusri wird im Hintergrund geladen, wenige Dateien auf einmal und nach der Seite, auf die du wartest, und beim nächsten Öffnen benutzt. Bilder kommen, wenn sie zum ersten Mal gezeigt werden. **Mehr → Einstellungen → Über Yusri** zeigt die Version, die dieses Handy nutzt; hat der Computer eine neuere, steht es dort, und **Jetzt aktualisieren** lädt sie sofort. Auf dem iPhone hat das Symbol auf dem Home-Bildschirm eine eigene Kopie, getrennt von Safari.

**Bei einer langsamen Verbindung**, etwa über ein VPN: Eine Seite, die du schon offen hattest, zeigt nach einem Moment, was sie weiß, und wird neu gezeichnet, wenn etwas Neueres kommt. Geht eine Anfrage verloren, fragt Yusri von selbst noch einmal; dass es nicht erreichbar ist, sagt es erst, wenn es noch zweimal gefragt hat. Was du speicherst, wird nie von selbst ein zweites Mal gesendet.

**Im Laden ohne Verbindung** (braucht [HTTPS](#https-optional)): Das Handy behält die letzte Liste. Öffne Yusri wie immer, auch wenn weder WLAN noch mobile Daten nach Hause reichen; die Liste sagt, von wann sie ist. Mit mobilen Daten antwortet die Adresse zu Hause nicht, darum fragt Yusri zweimal, das dauert etwa 6 Sekunden, zeigt **Yusri zu Hause wird gesucht** und fragt etwa 3 Sekunden länger, dann zeigt es die gespeicherte Liste. Das zweite Nachsehen ist fürs Öffnen vom Home-Bildschirm zu Hause, wenn das WLAN des Handys noch aufwacht: Antwortet das Zuhause in der nächsten Minute, während du noch auf dieser Liste bist, öffnet sich Start von selbst. Unterwegs warten Häkchen sofort auf dem Handy und rutschen wie gewohnt nach unten. Unterwegs geht nur die Einkaufsliste: Die anderen Tabs sind ausgegraut, bis das Handy Yusri wieder erreicht, und das prüft es alle paar Sekunden von selbst. Die gespeicherte Liste liegt im Browser-Speicher dieses Handys für Yusri und sonst nirgends; dafür braucht es HTTPS, weil Handys einer Webseite nur über eine sichere Adresse erlauben, Dateien für unterwegs zu behalten. Häkchen werden auf dem Handy gespeichert und übertragen, sobald es Yusri wieder erreicht, jedes genau einmal, auch wenn es doppelt ankommt. Über HTTPS liest die Barcode-Schaltfläche Barcodes auch live mit der Kamera.

**Kommst du an einem Markt vorbei?** Tippe auf **Liste füllen**. Yusri ergänzt sofort, was du bis zum nächsten Einkaufstag brauchst. Bei jedem Artikel steht der Grund, zum Beispiel „Geht aus am 07.11.“. Das geht ohne Chat und funktioniert auch, wenn die KI aus ist.

Für alles andere tippst du auf **+** neben dem Suchfeld. Beim Tippen werden gespeicherte Produkte vorgeschlagen: Tippe auf eines, damit es zu diesem Produkt gehört und kein neues entsteht. Das Suchfeld findet eine Zeile auf einer langen Liste. Mit **−** und **+** änderst du die Menge. Ein Tipp auf den Namen öffnet die eigene Seite des Produkts, der Kreis hakt ab. Dort änderst du Name, Angaben oder **Auf die Liste, wenn nur noch**. Danach bist du wieder an derselben Stelle der Liste. Bei etwas Eingetipptem, das noch kein Produkt ist, änderst du mit einem Tipp auf den Namen Name, Menge, Einheit oder Notiz. Zum Entfernen tippe auf die drei Punkte, dann auf **Entfernen**. Ein Immer-da-haben-Artikel, der noch knapp ist, kommt beim nächsten Tippen auf **Einkaufsliste jetzt erstellen** zurück. Um ihn dauerhaft zu stoppen, tippe auf seinen Namen und wähle **Nur einmal**.

**Liste mitnehmen.** Yusri öffnet sich nur in deinem WLAN zu Hause. Tippe also vor dem Losgehen im Tab Einkauf auf **Liste kopieren**. Das öffnet das Teilen-Fenster des Handys, wenn der Browser eines hat, und kopiert sonst eine Liste mit dem heutigen Datum im Titel und einer Zeile pro Artikel mit Menge.

- **iPhone, wenn sie kopiert wurde:** Öffne Notizen, erstelle eine neue Notiz und füge die Liste ein. Zum Abhaken markiere die Zeilen und tippe auf die Schaltfläche für Checklisten.
- **Android:** Das Teilen-Menü öffnet sich, wähle Keep oder eine andere Notizen-App. Öffnet es sich nicht, füge den kopierten Text selbst ein. In Keep schaltest du Kästchen im Menü der Notiz ein.

Es ist eine Kopie, Häkchen in deinen Notizen erreichen Yusri also nicht. Wenn du zu Hause den Kassenbon scannst, verschwinden die Artikel wie gewohnt von der Liste.

**Du entscheidest, was wiederkommt.** Jedes Produkt ist eins von beiden:

| Auswahl | Beispiel | Was passiert |
|---|---|---|
| **Immer da haben** | Brot, Milch | Kommt auf die Liste, sobald es knapp wird |
| **Nur einmal** | Schlauch, Schleifpapier | Kommt nie wieder |

Wenn etwas aufgebraucht ist, das du noch nicht entschieden hast, fragt der Tab Einkauf einmal: **Braucht ihr das wieder?** Um früher zu entscheiden oder es zu ändern, tippe im Vorrat auf den Artikel. Bei Immer da haben stellst du **Auf die Liste, wenn nur noch** ein. Der Wert beginnt bei 1. Tippe bei einem Vorschlag auf **Nur einmal**, um ihn dauerhaft zu stoppen. Medikamente und Pfand kommen nie auf die Liste.

**Im Laden** hakst du die Artikel ab. Das Abhaken ändert deinen Vorrat nicht. Scanne zu Hause den Kassenbon: Das ergänzt den Vorrat und nimmt die Artikel von der Liste. Kein Kassenbon? Tippe auf **Kein Kassenbon? Abgehaktes zum Vorrat hinzufügen**.

**Seltener einkaufen:** Hake deine Einkaufstage unter **Mehr → Einstellungen → Einkaufstage** an, einen oder mehrere. Die Liste deckt alles bis zum nächsten davon ab. Die **Reserve** gibt genug für etwas länger dazu, falls ihr an dem Tag nicht könnt: 1,5 Tage, wenn du nichts änderst. Die Seite sagt in einem Satz, was deine Wahl bedeutet. Geht etwas früher aus, sagt Yusri dir Bescheid.

**Wie viel vorrätig** auf derselben Seite wählt, wie die Liste plant: **Eine feste Reserve** (der Verbrauch der letzten vier Wochen und für alles dieselben Extratage, wie bisher) oder **Wie sicher es reicht**: genug, dass jedes Produkt 9 von 10 Mal bis zum nächsten Einkaufstag reicht, aus seinen eigenen Gewohnheiten der letzten vier Monate. Gleichmäßiges bekommt dann wenig extra und Unregelmäßiges mehr, und jede Zeile sagt warum, etwa „Etwa 3 pro Woche, zu 90 % sicher bis Mi. 18. Nov.“. Ein Produkt mit zu wenig Verlauf wird wie bisher geplant.

> **Tippe auf −, wenn du etwas verbrauchst.** So stimmt der Vorrat, und Immer-da-haben-Artikel kommen rechtzeitig auf die Liste. Ab 3 Einträgen über eine Woche listet Yusri sie auch früher, wenn sie nicht bis zum nächsten Einkaufstag reichen.

## Kalender und Aufgaben

**Start mit Kalender oben und Darstellung:** Unter Mehr → Einstellungen → Aussehen und Sprache kannst du eine von sieben Farbpaletten wählen: Burgunderrot, Terrakotta, Olivgrün, Wald, Honig, Rosé oder Graphit. Jede Palette zeigt helle und dunkle Farben und färbt das Baumpapier passend ein. Das Baumbild selbst bleibt unverändert. Hell/Dunkel kann dem Gerät folgen; Rosenholz oder Weiß ändert nur den hellen Hintergrund (Dunkel nutzt den dunklen Hintergrund der Palette). Reduzierte Bewegung folgt dem Betriebssystem. Wähle aus elf Schriftfamilien; die Auswahl gilt auf allen Seiten, in Dialogen und Popups. Text lässt sich in 5%-Schritten von 90% bis 125% anpassen oder auf 100% zurücksetzen; Karten und Symbole behalten ihre Größe. Die Farben der Familientafel kennzeichnen Kalendereinträge und Aufgaben und sind unabhängig von der Oberflächenpalette. Deine persönliche Farbe und dein Symbol erscheinen auf der Kontoauswahl. Gespeicherte Einstellungen aus Klar wechseln zu Familie und behalten Palette und weitere Darstellungswahlen. **Thema** zeigt große Bildkacheln, die gewählte mit Häkchen, und schaltet mit einem Tipp einen Look ein: **Schnee** (ein heller Schneetag, nachts ein dunkler, mit Flocken, die hinter den Karten fallen), **Laternen** (dunkle petrolfarbene Tafel, Laternen, die beim Öffnen kurz leuchten, und ein Halbmond) oder einen von fünf weiteren: **Entdecker**, **Spielplatz**, **Frühlingsgarten**, **Stickerclub** und **Winterwald**. Jedes bringt eigene Farben, Bilder und Routinenbilder (fehlt eins für eine Routine, erscheint das übliche; hochgeladene Bilder ändern sich nie). Die Anmeldeseite zeigt das Thema der Person, die sich zuletzt auf dem Gerät angemeldet hat, ohne Bilder. Die Anmeldeseite zeigt nur die schlichte Farbe des Themas. Jedes Thema gibt es hell und dunkel, und es folgt Hell, Dunkel oder dem Gerät, wie du es gewählt hast. Solange es an ist, sind Farben, Hintergrund und Dekoration fest (diese Wahlen sind ausgegraut); Hell oder Dunkel, Schrift, Textgröße und Bewegung gehen weiter. **Standard** bringt genau das zurück, was du hattest. Ein Thema ändert nur das Aussehen, nie, was ein Knopf tut.

**Deine Einstellungen kommen mit:** Darstellung, Startkarten und ihre Reihenfolge, die Spalten der Karte Routinen, die Seitenleiste unten, die Sortierung im Vorrat und der Markt der Einkaufsliste werden in deinem Profil gespeichert. So sieht jedes Handy und jeder Computer, auf dem du angemeldet bist, gleich aus. Wer angemeldet ist, der Foto-Bildschirmschoner, die Seitenleiste am Computer und Entwürfe bleiben auf dem jeweiligen Gerät.

Mit einem neuen Stil zeigt Start zuerst **Als Nächstes**: den nächsten Termin mit Uhrzeit, den die angemeldete Person sehen darf, in der Familienzeitzone. Die Anzeige aktualisiert sich jede Minute, solange Start offen ist. Ganztägige Termine erhalten keine erfundene Uhrzeit. Gibt es keinen kommenden Termin mit Uhrzeit oder ist der Kalender nicht erreichbar, steht das ausdrücklich da. Danach folgen die heutige Übersicht, Zusammenfassungen, Frag Yusri und Scannen. Die Karte **Beleg** enthält **Foto** und **Hochladen** nebeneinander; der Stift verschiebt oder versteckt sie als eine Karte. **Kleine Erfolge** zeigt die Sterne jedes Kindes und wie nah die nächste Belohnung ist, nur für Personen mit einer Routine, die Sterne bringt; ein Kind sieht nur seine eigenen.

Im Kalender verwaltest du Termine und Aufgaben; es gibt keine separate Aufgabenseite. Die Wochenansicht zeigt sieben Tagesspalten; die Uhrzeit steht unter dem Titel. Die Tagesansicht zeigt eine Spalte pro Familienkonto. Aufgaben können eine optionale Uhrzeit haben; Einträge mit Uhrzeit stehen chronologisch vor den Einträgen ohne Uhrzeit. Der Monat zeigt ein Kalender­raster. Die gleich großen Filter für Alle und Personen stehen in einer Zeile; weitere Filter liegen unter **Filter**. Zurück und Weiter wechseln den Zeitraum; tippe auf das Datum, um direkt zu einem beliebigen Tag zu gehen. **Heute** erscheint, sobald der heutige Tag nicht zu sehen ist (auf einem breiten Bildschirm bleibt es grau an seinem Platz). Beim Suchen stehen die Treffer zuerst, der Rest tritt zur Seite. Ein Tipp auf einen Termin öffnet seine Details mit **Bearbeiten** und **Entfernen** darunter; Entfernen wird bestätigt. Beim Speichern werden doppelte Eingaben blockiert; bei einem Fehler bleibt das Formular erhalten.

**In der bisherigen Darstellung** beginnt Start mit einem Gruß und bis zu drei Karten für heute: deine **Aufgaben** (und wie viele überfällig sind), die **Tonne**, die heute Abend oder als Nächstes raus muss, und wie viel bald **ausgeht**, mit der Zahl der Dinge auf der Liste, und **was auffällt**, wenn die Statistik etwas Neues findet. Ein Tipp auf eine Karte öffnet ihre Seite. Der Stift neben dem Gruß wählt, welche dieser Karten dieses Handy zeigt. Jeder Bereich der App hat seine eigene Farbe in der oberen Leiste, am Tab und in den runden Symbolen (Einkauf himbeerrot, Vorrat orange, Kalender rot, Routinen lila, Kinder blau, Tonnen gelb); Schaltflächen behalten die Farbe, die du unter **Sprache, Farben, Währung** gewählt hast.

Ein neues Zuhause zeigt einem Admin auf Start die **Ersten Schritte** (Familie hinzufügen, erster Termin, Müllkalender), bis es etwas zu sehen gibt oder du die Karte schließt. Der Tab **Start** zeigt, was **heute** und **morgen** ansteht und was überfällig ist: deines, das der ganzen Familie und das der Kinder. Alles für ein Kind, ob Aufgaben, Termine, Routinen oder die Seite Kinder, ist für beide Eltern gleich. Start, Kalender, Routinen und Kinder aktualisieren sich selbst, so erscheint eine Änderung auf einem Handy in etwa 10 Sekunden auf dem anderen. Während du tippst oder ein Formular offen ist, wird nichts neu geladen. Der Tab **Kalender** zeigt deinen **Tag**, deine **Woche** oder deinen **Monat**, für alle oder eine Person. Jede Person hat eine Farbe, und ein Tipp auf einen Tag im Monat öffnet ihn.

Tippe auf **+** und wähle oben im Formular; was du getippt hast, bleibt beim Wechseln stehen.

| Oben | Braucht | Gut für |
|---|---|---|
| **Termin** | Titel und Datum | Termine, Schulausflüge, Geburtstage |
| **Aufgabe** | Einen Titel | Aufgaben für jemanden, mit oder ohne Datum |

Bei einem Termin folgt das Ende dem Beginn um eine Stunde, bis du es selbst setzt, und **Bis** erscheint, sobald er sich wiederholt. Ein Feld ohne Zeit zeigt **Keine Uhrzeit**; tippe darauf und wähle sie auf der Uhr. Gib einer Aufgabe optional eine Uhrzeit, damit sie an der passenden Stelle im Kalendertag erscheint; Aufgaben ohne Uhrzeit folgen den Einträgen mit Uhrzeit. Der Tag zeigt eine Spalte pro Konto; die Woche zeigt sieben Tagesspalten mit der Uhrzeit unter dem Titel. Tippe bei einer erledigten Aufgabe auf den runden Haken. Lass **Für wen** für Familienpläne auf **Alle**. Beides lässt sich täglich, wöchentlich, monatlich oder jährlich wiederholen. Ist eine wiederkehrende Aufgabe erledigt, rückt sie auf ihr nächstes Datum, auch wenn du sie vor ihrem Tag abhakst. Eine wiederkehrende Aufgabe braucht ein Fälligkeitsdatum, ab dem sie zählt. Ihre späteren Daten stehen auch da, mit einem gestrichelten Wiederholungszeichen statt des Hakens: Abhaken geht, sobald das Datum fällig ist. Eine abgehakte Aufgabe bleibt blass an ihrem Tag stehen, mit wer sie abgehakt hat; aus Versehen? Tippe ihren Haken noch einmal an, oder gleich danach unten im Hinweis auf **Zurück**. **Entfernen**, hinter den drei Punkten daneben, löscht sie endgültig. **Erinnerung am Handy** im Formular wählt, wann der Kalender des Handys für diesen Eintrag klingelt (siehe unten). Wenn du einen wiederkehrenden Termin bearbeitest, ändern sich alle Daten der Serie.

**Monat** zeigt zuerst das Raster mit den Wochentagen oben, dann die überfälligen Aufgaben. Die Woche beginnt am Montag, außer ein Admin wählt unter **Mehr → Einstellungen → Land und Währung → Woche beginnt am** einen anderen Tag; das gilt auch für Woche, für alle.

**Suche:** Tippe ein oder zwei Wörter in das Feld mit der Lupe unter **Tag / Woche / Monat**, um einen Eintrag nach Titel, Person, Ort oder Notiz zu finden, egal von wann, nicht nur aus den Tagen auf dem Bildschirm. Abgehakte Aufgaben werden auch gefunden, unter **Früher**, blass, mit Tag und wer sie abgehakt hat. Jedes Wort muss passen, Groß- und Kleinschreibung ist egal. Der Name eines Familienmitglieds findet auch, was für die ganze Familie ist, denn das gilt auch für diese Person. Die Treffer stehen unter **Demnächst** (das Nächste zuerst), **Noch kein Datum** und **Früher** (das Letzte zuerst), jeweils mit Datum. Ein wiederkehrender Termin zeigt sein nächstes Datum. Tippe auf einen, um ihn zu öffnen; leere das Feld (x), um wieder den Kalender zu sehen. **Für wen** und **Sortieren nach** stehen als zwei kleine Menüs unter dem Suchfeld und bleiben beim Suchen sichtbar; steht **Für wen** auf einer Person, sucht die Suche nur in dem, was diese Person sieht.

**Einen Termin buchen:** Yusri kann nicht telefonieren. Lege also eine Aufgabe wie „Zahnarzt für Mia buchen“ ohne Datum an. Sobald du gebucht hast, tippe bei der Aufgabe auf **Gebucht** und gib das Datum ein. Daraus wird ein Kalendertermin für dieselbe Person.

**Priorität:** Gib einem Termin oder einer Aufgabe im Formular die Priorität Hoch, Normal oder Niedrig. Hoch zeigt eine Fahne. Unter **Sortieren nach** im Tab Start, oder unter **Filter** im Kalender, wählst du Datum, Priorität oder Person. **Filter** im Kalender zeigt auch die Einträge einer Person. Das sortiert überfällige Aufgaben, jeden Tag und Aufgaben ohne Datum, und der Tab **Start** folgt auf diesem Gerät derselben Wahl. Nur Aufgaben können überfällig sein, weil Termine keine Schaltfläche für Erledigt haben.

Familienmitglieder fügst du unter **Mehr → Einstellungen → Personen** hinzu. Den Kalender lädst du unter **Mehr → Einstellungen → Daten und Backup** als Datei herunter; **Kalenderdatei importieren** dort öffnet **Plan importieren** unten.

### Kalender auf den Handys

Jede Person kann Yusris Kalender in der eigenen Kalender-App ihres Handys haben, mit dessen Erinnerungen. Tippe unter **Kalender → Yusris Kalender auf meinem Handy** auf **Kalender-Links zeigen**, wähle, was hineinkommt, und tippe auf **Link erstellen**. Jede Person erstellt ihren eigenen, auch Kinder; ein Admin kann für alle einen erstellen und sieht alle Links, alle anderen nur ihren eigenen.

- Der Link enthält, was diese Person in Yusri sieht: ihre eigenen Einträge, die der ganzen Familie und, für Erwachsene, die der Kinder. Offene Aufgaben mit Datum kommen als **Zu tun:**-Einträge. Abholtage der Müllabfuhr und Einträge aus importierten Plänen lassen sich weglassen.
- Erinnerungen klingeln in der Kalender-App des Handys, nie aus Yusri selbst. Zuerst zählt die eigene **Erinnerung am Handy** eines Eintrags: zum Beginn, 15 Minuten, 1 Stunde oder 1 Tag vorher bei einem Termin mit Uhrzeit; am Morgen um 8 Uhr, am Abend davor um 18 Uhr oder zwei Tage vorher bei einem ganzen Tag oder einer Aufgabe. **Eigene Zeit** wählt den Tag (bis zu 7 Tage vorher) und die Uhrzeit. **Keine Erinnerung** lässt ihn still. **Standard** folgt **Erinnerungen** des Links: eine Stunde vor einem Eintrag mit Uhrzeit und um 18 Uhr am Abend vor einem ganzen Tag.
- Der Link eines Kindes enthält nur, was Eltern es sehen lassen: keine Einträge, wenn sein Kalender versteckt ist, keine Abholtage, wenn Müll versteckt ist. Ein Kind erstellt seinen Link selbst unter **Kalender → Yusris Kalender auf meinem Handy**.
- Nur in eine Richtung: Was auf dem Handy eingetragen wird, kommt nicht zu Yusri zurück. Das Handy liest den Link etwa einmal pro Stunde, solange es im WLAN zu Hause ist, und behält unterwegs, was es zuletzt gelesen hat.
- **Der Link und sein QR-Code werden nur einmal gezeigt**, direkt nach dem Tippen auf **Erstellen**. Yusri speichert
  keine Kopie des Links, nur einen Fingerabdruck davon, deshalb enthält ein Backup eurer Daten keinen
  funktionierenden Kalender-Link. Füge ihn dem Handy hinzu, solange er auf dem Bildschirm steht; danach steht in der
  Liste nur noch *Einmal gezeigt, beim Erstellen*.
- **Neuer Link** gibt einer Person einen frischen — für ein zweites Handy oder einen Link, den niemand mehr hat. Der
  alte funktioniert ab diesem Moment nicht mehr, das Handy davor braucht also den neuen.
- **Widerrufen** beendet einen Link: Das Handy bekommt keine Änderungen mehr.

| Handy | So fügst du den Link hinzu |
|---|---|
| iPhone und iPad | Kopiere den Link, dann **Einstellungen → Kalender** (auf neueren iPhones **Einstellungen → Apps → Kalender**) **→ Kalenderaccounts → Account hinzufügen → Andere → Kalenderabo hinzufügen**, und füge ihn ein. Klingeln seine Erinnerungen nicht, schalte dort **Hinweise entfernen** aus |
| Android | Installiere die kostenlose App **ICSx⁵** und füge ein Abo mit dem Link oder durch Scannen des QR-Codes hinzu |
| Jeder Eintrag | Hat einen Link **In Yusri öffnen**: Er öffnet den Tag in Yusri, und eine Aufgabe dort zum Abhaken mit einem Tipp. Eine Erinnerung auf dem Handy wegzutippen ändert in Yusri nichts |
| Nicht „Per URL“ in Google Kalender | Google holt den Link von seinen eigenen Servern im Internet. Die erreichen euer Zuhause nicht, und es würde den Familienkalender hinausschicken |

### Plan importieren

```mermaid
flowchart LR
  A["📄 CSV, Kalenderdatei,<br/>PDF oder Foto"] --> B["Yusri liest ihn<br/>Seite für Seite"]
  B --> C["Code prüft jedes Datum<br/>gegen die Datei"]
  C --> D["✏️ Du wählst, was aus<br/>jeder Zeile wird"]
  D --> E["💾 Speichern"]
  E --> F["🗓️ Kalender, Aufgaben,<br/>Routinen"]
```

Der Saisonplan des Vereins, das Kita-Jahr oder der Export eines Handykalenders werden zu Kalendereinträgen. Tippe im Tab Kalender auf **Import** oder auf der Seite eines Kindes auf **Plan importieren**.

1. Gib dem Plan einen Namen, etwa *Fußballverein*, wähle, für wen (jeweils eine Person, etwa beide Eltern; keine gewählt heißt alle), und wähle die Datei: eine CSV- oder TSV-Tabelle mit einer Datumsspalte, eine `.ics`-Kalenderdatei oder eine `.zip` davon, gern mehrere auf einmal; oder ein PDF oder Foto.
2. Jede Zeile steht mit der Zeile aus der Datei da. Wähle für jede **Termin**, **Aufgabe**, **Erinnerung**, **Routine**, **Termin und Erinnerung** oder **Überspringen**, und für wen. Yusri wählt vor, je nachdem, wie die Zeile aussieht:

| Zeile | Wie vorgeschlagen |
|---|---|
| Schließtage, Ferien | Termin und Erinnerung: der Termin und 14 Tage vorher eine Erinnerung, die Betreuung zu organisieren |
| Etwas mitbringen | Eine Erinnerung am Abend davor |
| Fristen, Anmeldungen | Eine Aufgabe an dem Tag |
| Jede Woche | Eine Routine |
| Alles andere | Ein Termin |

3. **Für alle einer Art wählen** ändert jede Zeile einer Art auf einmal und stellt bei einer Erinnerung ein, wie viele **Tage vorher**. Jede Zeile zeigt, für wen sie ist: Tippe auf den Stift, um nur für diesen Termin andere Personen zu wählen. Eine Routine ist für eine Person oder alle, wähle bei einer Routine-Zeile also eine, oder mach einen Termin daraus. Beim nächsten Mal öffnet derselbe Plan mit dieser Wahl und diesen Personen. Eine Zeile ohne lesbares Datum ist markiert und wird übersprungen, bis du ihr eines gibst.
4. Nichts wird gespeichert, bis du auf **Speichern** tippst, und dann alles zusammen.

Importierst du denselben Plan wieder unter seinem Namen, kennt Yusri seine Person und deine Wahl und markiert jede Zeile als **Neu**, **Geändert** oder **Schon gespeichert**. Zeilen, die die Datei nicht mehr hat, stehen in einer Liste, und angehakte werden mit ihren Erinnerungen entfernt. Im Kalender zeigt **Aus einem Plan** nur, was ein Plan gebracht hat. Nichts wird abgerufen: Du bringst die Datei.

**Aus einem PDF oder Foto.** Wähle das Kita-Jahr als PDF, die Ferienliste der Schule, einen Vereinsplan oder ein Foto eines Briefs, allein. Yusri liest Seite für Seite und zeigt **Lese Seite 2 von 4**.

- Ein PDF mit Text: Der Code findet jedes Datum, jeden Zeitraum und jede Uhrzeit selbst (`23.12.–02.01.`, `Mo 14.10.`, `14.–18.10.`, `14. Oktober`, `KW 42`, deutsche und englische Monate). Ein Datum ohne Jahr bekommt es aus dem Plan: Ein gedrucktes Jahr gilt, und ein Schul- oder Kita-Jahr wie `2026/27` läuft von August bis Juli. Die KI schreibt dann aus jeder Seite die Zeilen mit diesen Daten.
- Jede Zeile prüft der Code. Ein Datum der KI, das nicht in der Datei steht, ist mit **Datum nicht in der Datei** markiert und auf Überspringen gestellt. Ein Wochentag neben einem Datum, der nicht passt, ist mit **Wochentag passt nicht** markiert. Ein Datum, das der Code fand und die KI ausließ, kommt als eigene Zeile, **Nur vom Code gefunden**, ebenfalls auf Überspringen. Bei etwas über mehrere Tage, etwa einer Ferienwoche, kommt das Enddatum aus der Datei, auch wenn die KI nur den ersten Tag liest: Die Zeile ist mit **Enddatum aus der Datei** markiert und nicht auf Überspringen, weil das Datum jetzt von deinem Papier kommt.
- Ohne KI (ausgeschaltet oder der KI-Server ist weg) gibt ein PDF mit Text trotzdem eine Zeile pro Datum, mit ihrer Zeile als Titel: Korrigiere die Titel vor dem Speichern.
- Ein gescanntes PDF oder ein Foto braucht die KI. Seine Zeilen sind mit **Vom Foto: prüfen** markiert: Vergleiche jedes Datum mit dem Papier.

Die Datei wird nur im Arbeitsspeicher gelesen und nie behalten.

**Aus einem Handykalender.** Bring den Kalender als Datei mit; **Aus einem Handykalender** auf der Seite Importieren zeigt die Schritte auch.

| Kalender | So bekommst du die Datei |
|---|---|
| Google Kalender und die meisten Android-Handys | Öffne an einem Computer calendar.google.com, dann **Einstellungen → Importieren und exportieren → Exportieren**. Das speichert eine `.zip` mit einer Datei pro Kalender: Wähle die `.zip` so, wie sie ist |
| iPhone und iPad | Das Handy selbst kann keine Kalenderdatei speichern. Öffne an einem Mac mit demselben iCloud-Konto Kalender, wähle den Kalender, dann **Ablage → Exportieren → Exportieren** |
| Outlook unter Windows | Öffne den Kalender, dann **Datei → Kalender speichern** |

Was Yusri damit macht:

- Einträge, die vor mehr als einem Monat endeten, bleiben weg, und die Seite sagt, wie viele. Hake **Das letzte Jahr mitnehmen** an, bevor du die Datei wählst, um auch das letzte Jahr zu holen. Vergangene Einträge werden bei einem späteren Import nie zum Entfernen angeboten.
- Bei mehreren Kalendern, etwa in Googles `.zip`, zeigt **Kalender in der Datei** jeden mit der Zahl seiner Einträge und stellt **Für wen** und **Speichern als** für einen ganzen Kalender auf einmal.
- Uhrzeiten aus einer anderen Zeitzone kommen in deiner Zeit. Ein ganztägiger Eintrag über mehrere Tage steht an jedem seiner Tage.
- Wiederholungen kommen mit: jeden Tag, jede Woche, jeden Monat oder jedes Jahr bleibt ein wiederkehrender Eintrag, und „jeden Montag und Mittwoch“ wird ein wöchentlicher Eintrag pro Tag. Eine Wiederholung, die Yusri nicht genau halten kann, etwa jede zweite Woche, der zweite Dienstag oder eine Serie mit ausgelassenen oder verschobenen Tagen, kommt als ihre einzelnen Daten, von vor einem Monat bis ein Jahr voraus, jedes mit **Ein Datum einer Wiederholung** markiert. Eine Regel, die Yusri gar nicht kennt, behält ihr erstes Datum und ist mit **Nur das erste Datum** markiert.
- Abgesagte Einträge und Alarme bleiben weg. Ein Eintrag, der in zwei Dateien steht, kommt einmal.
- Nur eine tägliche oder wöchentliche Wiederholung ist als Routine vorgewählt. Ein Geburtstag jedes Jahr bleibt ein Termin.

## Routinen

Verfolge, was du regelmäßig tust, zum Beispiel Fitnessstudio. Öffne **Mehr → Routinen**, tippe auf **+** und wähle **Eigene Routine**.

| Auswahl | Beispiel |
|---|---|
| Name und Tage | Fitnessstudio, Montag, Donnerstag und Freitag; **Alle Tage** wählt die ganze Woche auf einmal |
| Wochen | Jede Woche, jede zweite Woche oder bestimmte Wochen im Monat |
| Mehrmals am Tag, falls gewünscht | Tippe für jedes Mal auf **Zeit hinzufügen**, mit eigenem Namen und eigener Uhrzeit |
| Uhrzeit und Dauer, falls gewünscht | 18:00, 60 Minuten |
| Beginn und Ende, falls gewünscht | Ab 2. November |

**Sterne für Kinder:** Eine Routine von Yusri beginnt mit 1 Stern pro Haken, eine selbst angelegte Routine ohne. Ändere **Sterne pro Haken** in der Routine; 0 heißt keine. Eine neue Sternzahl gilt für Haken, die noch nicht gemacht sind; erledigte behalten ihre Sterne. Wird ein Haken zurückgenommen, gehen seine Sterne mit, und Sterne zählen ab dem Tag, an dem es sie in Yusri gibt, nicht für frühere Haken. Die **Sternkarte** jedes Kindes steht unten bei **Routinen** unter **Sterne und Belohnungen** und auf **Start**, mit einem Balken bis zur nächsten Belohnung. Tippe darauf, um die **Belohnungen** des Kindes zu öffnen: eine hinzufügen (*Kino, 20 Sterne*), **Eingelöst** tippen, sobald das Kind sie bekommen hat (ihre Sterne gehen ab), oder unter der Belohnungstabelle auf **Bearbeiten** tippen, um Namen, Sterne oder **Feiereffekt** zu ändern, dann einmal auf **Speichern**; **✕** in einer Zeile entfernt diese Belohnung (schon eingelöste behalten im Verlauf Namen und Sterne); der **Verlauf** zeigt, was Sterne gebracht und gekostet hat. Jede Belohnung hat einen **Feiereffekt** (Sterne, Feuerwerk, Luftballons, Konfetti, Herzen, Schnee, Seifenblasen, Blütenblätter oder Funkeln): Bringt ein Haken Sterne, zeigt jeder Haken den Feiereffekt der größten Belohnung, deren Sternzahl das Kind gerade wieder erreicht, in Schritten dieser Belohnung gezählt. Bei Belohnungen für 1, 2 und 5 Sterne zeigen die Haken 1, 2, 1, 2, 5, 2 und so weiter: 4 Sterne sind zwei Schritte zu 2, und der fünfte Stern erreicht zum ersten Mal 5. Ein Haken, der keine Belohnung erreicht, zeigt die einfachen Sterne. Ist am Handy „Bewegung reduzieren“ an, wird kein Effekt gezeigt. Ein Kind sieht nur seine eigenen Sterne und kann Belohnungen nicht ändern. Die Start-Karte lässt sich unter **Karten auf Start** ausblenden. Nur Erwachsene legen Sterne und Belohnungen fest. Jeder erledigte Haken behält sein ursprüngliches Kind, den Routinenamen und seine Sterne, auch wenn die Routine geändert wird. Zurücknehmen entfernt diese Sterne, erneutes Abhaken stellt sie wieder her. Wird ein Haken nach einer eingelösten Belohnung zurückgenommen, zeigt die Karte 0, und neue Sterne gleichen den Unterschied aus, bevor die nächste Belohnung eingelöst werden kann.

**Yusris Routinen:** Auf der Routinen-Seite ist jede Aktivität für jedes Kind ohne Altersfilter verfügbar. Erwachsene können außerdem allgemeine Haushaltsaktivitäten für jedes Konto wählen. Öffne **Routinen nach Person verwalten**, um Routinen und – bei Kindern – Belohnungen anzusehen und zu bearbeiten. Wähle pro Person grüne, rosa oder blaue Routinebilder über kleine runde Symbole neben den Routineaktionen; unabhängig von Geschlecht, Kontosymbol und Kalenderfarbe. Putzen mit einer Reinigungsbürste, Duschen und Aufstehen (ein Wecker) sind ebenfalls Yusris Routinen für alle Konten. Auf Start gibt es nur die optionale Spaltenkarte **Routinen**. Sie zeigt scrollbare Spalten für ausgewählte Personen mit heute fälligen Routinen. Weitere Routinen werden standardmäßig angezeigt. Tippe auf das Sonnensymbol neben den Personensymbolen, um Yusris Routinen hinzuzufügen; tippe erneut, um sie auszublenden. Ein Dropdown gibt es nicht. Das erste Personensymbol bleibt bei schmalen Karten sichtbar. Tippe auf eine Kachel, um sie ohne Kästchen als erledigt zu markieren; sie wird hervorgehoben und zeigt „Erledigt“. Die Spalten teilen sich die Breite gleichmäßig; passen sie nicht, werden sie gleichmäßig schmaler, aber nie schmaler als ihr längstes Wort oder Bild, und erst dann lässt sich die Karte seitlich scrollen. **Überfällig** auf Start hat dieselben Personen-Symbole, nur für Personen mit Überfälligem. Die Taste oben rechts öffnet die Vollbildansicht; dort scrollt jede Personenliste einzeln nach unten.

**Abhaken:** Tippe auf **Start** auf eine Routine-Kachel, um sie zu erledigen oder rückgängig zu machen; sie wird ohne Kästchen hervorgehoben. Die Seite **Routinen** öffnet sich mit dem heutigen Tag und zeigt für jedes Mal ein Kästchen: Wähle mit den Pfeilen ein anderes Datum und sieh, was geplant ist und wie der Stand ist. Künftige Tage kannst du ansehen, aber nicht abhaken. In der Monatsansicht einer Routine tippst du auf einen Tag, um ihn abzuhaken oder ihn zu öffnen, wenn er mehrere Zeiten hat. Du kannst auch einen ungeplanten Tag abhaken, der als zusätzlich zählt, oder ein Häkchen entfernen.

**Suchen, filtern und ordnen:** Wähle auf der Routinen-Seite jeweils eine Person, den Typ **Yusris Routinen** oder **Weitere Routinen**, oder suche nach Namen. In den Personendetails bleiben eigene und weitere Routinen immer sichtbar; die einzelne Taste **Yusris Routinen** fügt die vorgegebenen Aktivitäten hinzu oder blendet sie aus. Die Suche steht über den gleich breiten Tasten Auswählen, Bearbeiten und Yusris. Tippe auf eine Routinen-Karte, um sie zu bearbeiten; zieh sie an ihren sechs Punkten an eine andere Stelle, oder nutze die Schritte hinter ihren drei Punkten. Die Karte Routinen auf Start zeigt die Routinen jeder Person in dieser Reihenfolge. Die Reihenfolge wird für die ganze Familie gespeichert und ist auf jedem Handy und Computer gleich. Hinter dem **+** steht **Eigene Routine**; dort kannst du einer selbst angelegten Routine unter dem Namen ein eigenes Bild geben (ein PNG bis 10 MB; größere Bilder werden auf 312 × 312 Pixel verkleinert; Yusris Routinen behalten ihre Bilder). Das Bild wird mit den Daten der Familie gespeichert und ist in jedem Backup. **Familien-Routinen**, auch hinter dem **+**, speichern eine Routine einmal mit Name, Sternen und Bild: Wähle sie aus der Liste (Suche oben) und füge sie für jede Person hinzu. Das Bild wird nur einmal gespeichert, nicht pro Person; ✕ nimmt sie von der Liste, und wer sie hat, behält sie. Der Stift (nur für Erwachsene) ändert Name, Sterne oder Bild für alle, die sie haben, auf einmal: Tage, Zeiten und Reihenfolge bleiben, und niemand muss sie neu hinzufügen. Wer die eigene Kopie umbenannt oder ihr andere Sterne gegeben hat, behält das. Schon verdiente Sterne bleiben. Die Seite beginnt mit dem gewählten Tag, dann kommt der Fortschritt nach Monat. Unten klappen Routinen nach Person verwalten und Sterne und Belohnungen mit ihrem Pfeil auf und bleiben so, wie du sie verlassen hast, auch wenn du die Seite wechselst. Auf Start kannst du mehrere Personensymbole und einen Routine-Typ wählen. Zieh einen geplanten Eintrag an seinen sechs Punkten oder nutze seine drei Punkte, um die Reihenfolge für den Tag festzulegen; sie gilt für das Datum auf jedem Gerät.

**Fortschritt ansehen:** Jede Routine zeigt erledigt von geplant, Prozent, zusätzliche Tage, aufgewendete Zeit und geplante Tage in Folge. Bei mehreren Zeiten am Tag zählt jede einzeln, ein teilweise erledigter Tag erscheint halb gefüllt, und ein Tag zählt nur dann für geplante Tage in Folge, wenn alle erledigt sind. Auch **Mehr → Statistik** zeigt sie.

**Frag Yusri** antwortet auch, zum Beispiel: „Wie war mein Fortschritt letzte Woche beim Fitnessstudio?“ Nutze den Namen, den du der Routine gegeben hast. Auf „Was habe ich für jeden Tag eingestellt?“ listet Yusri jede Routine, die für alle Tage eingestellt ist, mit ihrer Uhrzeit.

**Routinen sichern:** Unter **Mehr → Einstellungen → Daten und Backup** führt Yusri eine Routinen-Datei mit allen Routinen und Häkchen, die nach jeder Änderung aktualisiert wird. **Routinen-Datei herunterladen** gibt dir eine Kopie, und **Routinen herunterladen (CSV)** ist für eine Tabelle. Die Datei auf diesem Computer geht mit dem Computer verloren, bewahre also eine Kopie woanders auf, zum Beispiel auf dem Handy oder einem USB-Stick. **Routinen-Datei wiederherstellen** fügt sie wieder ein und löscht nie etwas.

## Kinder

```mermaid
flowchart LR
  A["👶 Kind hinzufügen<br/>mit Geburtsdatum"] --> B["Vorsorge, Zahnarzt,<br/>Impfungen aufgelistet"]
  B --> C["🔔 Eine Aufgabe zum Buchen,<br/>bevor die Zeit beginnt"]
  C --> D["Gebucht"]
  D --> E["🗓️ Der Termin<br/>im Kalender"]
  E --> F["✔️ Erledigt, mit Datum"]
```

Halte für jedes Kind Vorsorge, Zahnarzt, Impfungen und eigene Termine an einem Ort fest, mit einer Erinnerung zum Buchen. Öffne **Mehr → Kinder** und tippe auf **Kind hinzufügen**. Tippe den Namen des Kindes und gib das Geburtsdatum an. **Aus einem Heftfoto ausfüllen** erledigt das mit dem Etikett des Kinderhefts, der Teilnahmekarte oder dem Impfpass-Deckblatt und bietet die Daten der Seite an, sobald das Kind gespeichert ist. Hake die Listen an, die du willst: **U-Untersuchungen**, **Zahnarzt** und **Impfungen**.

**Ihr prüft die Daten.** Hake vor dem Speichern **Ich prüfe alle Daten selbst** an (das ⓘ daneben sagt, warum). Yusri zählt die Daten aus dem üblichen Plan eures Landes, wo er einen hat, oder liest sie von einem Foto, und sie können falsch sein oder fehlen. Ihr Eltern seid dafür verantwortlich: Vergleicht sie mit den Vorsorge- und Impfheften eures Kindes (in Deutschland Kinderheft, Zahnärztlicher Kinderpass und Impfpass) und mit dem, was eure Ärztin oder euer Arzt sagt, und ändert oder ergänzt Daten auf der Seite des Kindes. Ein entferntes Kind, das du mit demselben Namen wieder hinzufügst, kommt mit seinen Zeilen zurück.

**Ein Kind komplett löschen.** Hinter den drei Punkten oben auf der Seite des Kindes findet ein Admin **Kind komplett löschen**; dort stehen auch Geburtsdatum, Listen und das Entfernen der Liste. Zuerst steht da, was endgültig gelöscht wird: das Profil (Name, Geburtsdatum, PIN, Farbe, Symbol), alle Zeilen für Vorsorge, Zahnarzt und Impfungen mit ihren Erledigt-Daten, Aufgaben, Termine und Routinen nur für dieses Kind, was das Kind Yusri gefragt hat, und seine Anmeldungen, Mitteilungen und der Kalender-Link. Einträge mit anderen bleiben und verlieren nur das Kind; Kassenbons, Vorrat und Listeneinträge des Kindes bleiben ohne Namen, damit eure Zahlen stimmen. Ältere Backup-Dateien enthalten das Kind noch, bis neuere sie ersetzen. Tippe zur Bestätigung den Namen des Kindes. **Liste dieses Kindes entfernen** darunter entfernt nur die Listen, die Person bleibt.

Wo Yusri den Plan eures Landes kennt, trägt er ihn ein, ab dem Geburtsdatum gerechnet. Jede Zeile kann geändert oder entfernt werden, denn es entscheidet eure Ärztin oder euer Arzt. **Bisher gibt es nur für Deutschland einen fertigen Plan.** In jedem anderen Land wird nichts vorausgefüllt: Die Listen eines Kindes starten leer, denn der Plan eines Landes wäre im anderen falsch. Dann legt ihr eigene Zeilen an oder scannt eine Heftseite und bestätigt, was Yusri gefunden hat. Ein Kind behält das Land, aus dem seine Zeilen kommen: Zieht ihr ins Ausland, wird sein Heft weiter so gelesen wie bisher. Euer Land steht unter **Mehr → Einstellungen → Land und Währung**.

Der deutsche Plan, ab dem Geburtsdatum gerechnet:

| Liste | Zeilen |
|---|---|
| U-Untersuchungen | U1 bis U9 und J1 aus dem Kinder-Untersuchungsheft, dazu U10, U11 und J2, die nicht jede Kasse zahlt |
| Zahnarzt | FU1a (6 bis 9 Monate), FU1b, FU1c, drei FU2 bis 6 Jahre, danach alle 6 Monate eine Kontrolle. Hefte, die sie UZ1 bis UZ6 oder Z1 bis Z6 nennen, werden genauso gelesen |
| Impfungen | Eine Zeile pro Impfung, wie in der Tabelle im Heft: 6-fach, Pneumokokken und Meningokokken B mit 2, 4 und 11 bis 12 Monaten, Rotaviren, Masern-Mumps-Röteln und Windpocken je zweimal, Meningokokken C, die Auffrischungen und HPV. Impfungen für denselben Termin teilen sich eine Erinnerung |
| Eigene Termine | Alles andere, etwa ein Schwimmkurs oder die Schulanmeldung, nach Datum oder Alter |

Jede Zeile zeigt, wann sie fällig ist, ihren Stand (**Termin buchen**, **Jetzt fällig**, **Erledigt**, **Verpasst** oder ein kommendes Datum) und ihre Erinnerung.

**Erinnerungen:** Jede Zeile bekommt eine Aufgabe, etwa „U7 Untersuchung für Mia beim Kinderarzt buchen“, einige Tage bevor ihr Zeitraum beginnt. Das sind 90 Tage, etwa 3 Monate, außer du änderst **Tage vorher erinnern** auf der Seite Kinder. Jede Zeile kann eine eigene Zahl haben: Tippe auf die Zeile. Die Aufgabe steht bei allen auf **Start**, nicht nur beim Kind, und im **Kalender**, und **Gebucht** macht daraus den Termin.

**Erledigt:** Tippe auf ✓ und wähle das Datum. Eine wiederkehrende Zeile, wie der Zahnarzt alle 6 Monate, beginnt ab diesem Datum neu, mit einer neuen Erinnerung. **Nicht erledigt** im selben Fenster nimmt einen Haken zurück. Ein gespeichertes Datum korrigierst du mit einem Tipp auf die Zeile: Ändere **Erledigt am** (**Zuletzt erledigt am** bei einer wiederkehrenden Zeile) oder leere es, wenn es nicht erledigt wurde. Eine Korrektur zählt nicht als weiteres Mal.

**Zeile entfernen:** Tippe auf die drei Punkte, dann auf **Entfernen**, und bestätige. Ihre Erinnerung geht mit. Nach dem Ändern oder Entfernen einer Zeile bleibt die Liste, wo du warst.

**Zeile zurückholen:** Entfernte Zeilen liegen zugeklappt unter **Entfernte Zeilen** unten auf der Seite des Kindes. **Zurückholen** stellt eine wieder in ihre Liste, mit ihrem Erledigt-Datum und ihrer Erinnerung, wenn sie noch zu buchen ist. Der Papierkorb daneben löscht eine Zeile endgültig, mit ihren Erledigt-Daten, nachdem du bestätigt hast, etwa einen Testeintrag; das lässt sich nicht rückgängig machen. Eine schon erledigte Untersuchung musst du nicht entfernen: Hake sie mit ihrem Datum ab oder scanne das Heft.

**Nicht geplant:** Eine Zeile, die ihr nicht macht, etwa eine Impfung, von der die Ärztin abrät, oder eine im Ausland, musst du nicht entfernen. Tippe auf ihre drei Punkte, dann auf **Nicht geplant**, gern mit Grund. Sie bleibt grau in ihrer Liste, ohne Erinnerung, und zählt nicht als verpasst. **Wieder planen** an der Zeile macht es rückgängig. Ein später gespeichertes Datum, von Hand oder aus einem Scan, markiert sie als erledigt.

**Ein Heft zu scannen ist freiwillig.** Yusri listet die üblichen U-Untersuchungen, Zahnarzttermine und Impfungen schon ab dem Geburtsdatum auf, jeweils mit einer Erinnerung zum Buchen. Ein Scan spart nur das Eintippen von Daten, die schon eingetragen sind, etwa Untersuchungen und Impfungen von vor der Zeit mit Yusri. Nichts wird von selbst hinzugefügt oder gelöscht: Eine Impfung aus dem Impfpass wird der passenden aufgelisteten Dosis zugeordnet (der ersten offenen ihrer Reihe), und beim Speichern gilt diese Dosis am Datum aus dem Pass als erledigt, und ihre Erinnerung zum Buchen verschwindet. Eine Impfung ohne passende Zeile kannst du als neue Zeile hinzufügen oder überspringen, und Dosen, die nicht im Pass stehen, bleiben offen, mit ihren Erinnerungen. Das ⓘ neben dem Knopf sagt dasselbe.

**Eine Seite scannen:** Tippe auf **Heft scannen** und fotografiere eine Seite aus dem Vorsorge- oder Impfheft eures Kindes (in Deutschland Kinderheft, Zahnarzt-Kinderpass oder Impfpass). Außerhalb Deutschlands kennt Yusri den Aufbau des Hefts nicht und übernimmt jede Zeile mit Datum genau so, wie sie gedruckt ist, in ihrer eigenen Sprache; du sagst dann, zu welcher Zeile sie gehört, oder legst sie als neue Zeile an. Das Lesen dauert etwa eine halbe Minute, eine Impfpass-Seite etwa eine Minute. Du kannst inzwischen zu einer anderen Seite oder App wechseln: Yusri liest weiter, die Zeile des Kindes unter Kinder zeigt *Heftseite wird gelesen…*, und die gelesene Seite öffnet sich, wenn du zum Kind zurückkommst. Yusri liest:

- Name und Geburtsdatum, und warnt dich, wenn sie zu einem anderen Kind gehören;
- die geplanten Daten vom Arzt auf dem Etikett des Kinderhefts, die die gerechneten ersetzen;
- die Daten in den Termin-Feldern der Teilnahmekarte;
- Datum und Impfstoff-Aufkleber jeder Zeile im Impfpass. Der Code weiß, wogegen jeder Impfstoff schützt, etwa Hexyon für die 6-fach-Impfung oder Priorix-Tetra für Masern-Mumps-Röteln und Windpocken, und gibt jedes Datum der nächsten offenen Impfung. Eine Impfpass-Seite wird zweimal gelesen, beim zweiten Mal nur die linke Seite, das findet mehr Aufkleber, und dauert deshalb etwa eine Minute. Ein Aufkleber auf der rechten Seite, etwa Rotarix, kann trotzdem fehlen: Trag ihn bei **Gehört zu** nach.

Du prüfst jede Zeile, nimmst den Haken weg oder änderst sie und tippst auf **Daten speichern**. Ein Datum vor der Geburt oder in der Zukunft wird markiert und nicht angehakt, etwa bei einem falsch geschriebenen Jahr. Ebenso eine Impfpass-Zeile, für die beide Lesungen verschiedene Daten ergaben (beide werden gezeigt), oder ein Aufkleber, der in zwei Zeilen gelesen wurde. Vorher wird nichts gespeichert, und das Foto wird nicht behalten. Ein schon gespeichertes Datum wird nicht noch einmal angeboten, also schadet es nicht, dieselbe Seite zweimal zu lesen. Ein Datum für eine Zeile, die du entfernt hast, oder aus einer Liste, die du nicht gewählt hast, bietet **Zurückholen:** mit dem Namen der Zeile an, etwa *Zurückholen: U5 Untersuchung*, schon ausgewählt: Beim Speichern steht die Zeile wieder in ihrer Liste, als erledigt.

Bei einem Kind, das später hinzukommt, stehen vergangene Zeilen auf **Verpasst**, bis du sie abhakst oder das Heft scannst.

## Müllabfuhr

Yusri liest einmal im Jahr den Kalender eurer Entsorgungsfirma und erinnert am Abend vor jeder Abholung, nur für die Tonnen, die du wählst.

**Einrichten:** Öffne **Mehr → Müllabfuhr** und tippe auf **Tonnen und Erinnerungen** (die Einstellungs-Taste neben dem **+**, sobald Termine da sind).

| Einstellung | Was sie tut |
|---|---|
| **Entsorgungsfirma** | **ALBA** nimmt die Farben von ALBA: grau Restmüll, gelb Gelbe Tonne, grün Biotonne, blau Papier. **Andere Firma** beginnt mit üblichen Farben zum Anpassen |
| **Wer stellt die Tonnen raus** | Eine oder mehrere Personen oder **Alle**. Sie bekommen die Erinnerung, und nur ihre Kalender-Links auf den Handys bekommen die Abholtage |
| **Erinnerung am Handy** | Wann die Handys für alle Abholtage auf einmal klingeln: **Standard** (am Abend davor), am Morgen, zwei Tage vorher, eine **Eigene Zeit** oder **Keine**. Es klingelt nur in der Kalender-App des Handys |
| **Tonnen** | Hake die Tonnen an, an die du erinnert werden willst. Jede hat einen Namen und eine Farbe. Die Farbe muss zum Tonnen-Bild im Kalender eurer Firma passen, denn Yusri ordnet jedes Bild der nächsten Farbe zu. Füge eine Tonne hinzu, etwa Glas, oder entferne eine |

**Abfallkalender einlesen:** Tippe auf **+**, dann auf **Abfallkalender einlesen** (PDF oder Foto). Solange noch kein Termin da ist, steht die Taste auf der Seite selbst.

- **Das PDF der Firma**, etwa der Entsorgungskalender von ALBA, wird per Code gelesen, nicht von der KI: jedes Tonnen-Bild an seinem Tag, genau, in etwa einer Sekunde.
- **Ein Foto** liest die KI. Am besten klappt ein Monat pro Foto. Ein ganzes Jahr auf einem Foto wird oft falsch gelesen.

Du siehst jede gefundene Abholung nach Monaten, mit Datum und Tonne. Nimm den Haken bei einer falschen Zeile weg oder ändere Datum oder Tonne. Ein Bild in einer Farbe, die Yusri nicht kennt, bleibt ohne Haken: Wähle seine Tonne. Tonnen ohne Erinnerung werden auch gespeichert, markiert mit **ohne Erinnerung**, so musst du nichts neu lesen, wenn du eine später einschaltest. Nur angehakte Zeilen werden gespeichert, wenn du auf **Abholungen speichern** tippst. Die Datei wird nicht behalten.

**Mit der KI gegenprüfen:** Bei einem PDF schaut die KI mit dieser Schaltfläche jeden Monat durch, das dauert etwa 2 Minuten. Der Code bleibt maßgeblich: Eine Zeile, die die KI nicht gesehen hat, wird markiert, bleibt aber angehakt, und ein Tag, den nur die KI gesehen hat, kommt ohne Haken dazu, zum Prüfen im Kalender.

**Nächstes Jahr:** Lies den neuen Kalender mit **Kommende Abholungen in denselben Monaten ersetzen**, dann übernimmt er die kommenden Tage.

**Erinnerungen:** Jeder Abholtag mit einer gewählten Tonne bekommt eine Aufgabe am Tag davor, etwa „Gelbe Tonne und Biotonne raus (Abholung Do 3.12.)“. Sie steht auf **Start** und im **Kalender**. Abhaken macht sie erledigt. Wählst du andere Tonnen oder eine andere Person, ändern sich die kommenden Erinnerungen, und eine abgehakte bleibt erledigt.

**Später ändern:** Auf der Seite **Müllabfuhr** ändert ein Tipp auf eine Abholung Datum oder Tonne; hinter ihren drei Punkten steht **Entfernen**, das auch ihre Erinnerung mitnimmt. **+**, dann **Abholung hinzufügen** trägt eine selbst ein, etwa eine Sperrmüllabholung.

## Verträge

Öffne **Mehr → Verträge** (du kannst sie auch unter **Mehr → Einstellungen → Menüleiste** auf die Leiste legen). Oben steht, was die laufenden Verträge **pro Monat** und **pro Jahr** kosten.

- **+** fügt etwas hinzu: **Eintippen** nimmt einen Vertrag auf (Fitnessstudio, Internet, Handy, Streaming, Strom, Versicherung, Krankenkasse), ein Papier (Personalausweis, Reisepass, Führerschein, Aufenthaltstitel, TÜV) oder eine Garantie. Übernimm die Daten aus dem Vertrag: Preis und wie oft ihr zahlt, Beginn, wann die aktuelle Laufzeit endet, um wie viele Monate er sich verlängert und die Kündigungsfrist. Jeder Eintrag hat ein Feld **Notiz** für alles Weitere.
- **Scannen**, auch hinter dem **+**, liest ein Foto oder PDF des Vertrags mit der lokalen KI. Sie trägt nur ein, was sie auf der Seite findet; prüfe jedes Feld vor dem Sichern. Die Datei wird nicht aufbewahrt.
- Yusri rechnet den **letzten Tag zum Kündigen** aus: Laufzeitende minus Frist. Fehlt etwas, bittet es darum, statt zu raten. Sagt dein Vertrag etwas anderes? Trag den letzten Tag selbst ein.
- 30 Tage vorher wird die Zeile rot, auf **Start** erscheint eine Karte, und der Tag steht im Kalender deines Handys, wenn du ihn abonniert hast.
- In einem Vertrag: **Preis** sichert einen neuen Preis ab einem Datum (die alten bleiben im Verlauf), **Gekündigt** hält Tag, Weg, Ende und die Bestätigung des Anbieters fest, **Bearbeiten** ändert die Angaben, und **Mehr** beendet oder entfernt ihn. Papiere und Garantien haben **Bearbeiten** und **Mehr** an derselben Stelle. Ein gekündigter Vertrag zählt bis zu seinem Ende.
- Frag Yusri, etwa *Welche Verträge haben wir?*: Die Antwort listet sie mit Preis und letztem Tag zum Kündigen, aus euren Einträgen. *Was kostet das Fitnessstudio?* oder *Was kostet uns das Internet?* nennt den Preis dieses einen.
- **Kosten pro Jahr**, unter den Summen, zeigt, was jeder Vertrag in einem Jahr gekostet hat, mit einer CSV für eure Unterlagen.
- **Garantie:** Öffne einen Kassenbon unter **Einkäufe**, tippe auf **Für Garantie merken** und wähle die Zeile.

Yusri kennt keine Gesetze und berät nicht: Es sagt nie, ob oder wie ihr kündigt, und schreibt keine Briefe, denn jeder Anbieter hat seinen eigenen Weg. Kinder sehen diese Seite nie. Vertragskosten stehen in der **Statistik** getrennt vom Einkauf, so zählt nichts doppelt.

## Statistik

<img src="../images/statistics.jpg" alt="Statistik-Ansichten" width="220">

<sub>Ansichten einer Beispielfamilie, auf Englisch.</sub>

Öffne **Mehr → Statistik**. Du wählst einmal oben, und alle Bereiche folgen:

**Was auffällt** steht oben im Überblick, vom Code aus euren eigenen Kassenbons und dem Vorrat berechnet, ohne KI:

- **Ein Preissprung:** Ein Produkt kostete bei einem Geschäft deutlich mehr oder weniger als die 5 oder mehr Male davor (mindestens 10 % und ungewöhnlich für dieses Produkt).
- **Vielleicht doppelt:** Zwei Kassenbons vom selben Geschäft mit derselben Summe, höchstens einen Tag auseinander, von verschiedenen Fotos. Prüfe es unter **Einkäufe** und lösche einen, wenn er doppelt gescannt wurde.
- **Oft weggeworfen:** Ein Produkt, das mindestens zweimal und zu 30 % oder mehr von dem, was ihr in einem halben Jahr gekauft habt, weggeworfen wurde, mit „Eine kleinere Packung kaufen?“.

Neues erscheint zwei Wochen lang als Karte auf **Start**. **✕** blendet etwas für immer aus. Yusri lernt auch, wie lange ein Produkt meist hält: Hatten 3 frühere Packungen ein Mindesthaltbarkeitsdatum, füllt ein gescannter Kassenbon eines aus und sagt es dazu. Prüfe die Packung.

Oben wählt das Menü einen Bereich, und **Filter** daneben grenzt ihn ein. Der Filter bietet nur, was den offenen Bereich ändert:

| Bereich | Filter |
|---|---|
| Überblick, Erkunden | Zeitraum (dieser Monat, letzter Monat, die letzten 3, 6 oder 12 Monate, dieses Jahr, gesamt oder eigene Daten mit **Daten wählen**), Geschäft, Kategorie, Person |
| Preise | Geschäft und Kategorie: welche Produkte aufgeführt sind |
| Verbrauch & Abfall | Zeitraum, Kategorie und die Person, die es aus dem Vorrat genommen hat |
| Routinen & Aufgaben | Zeitraum, Person, Typen, Wie oft, Sterne und Sortieren; über der Liste die Routinensuche |

Die Bereiche:

| Bereich | Zeigt |
|---|---|
| Überblick | Ausgaben, Kassenbons, Durchschnittsbon, Ersparnis durch Coupons und Rabatte, Weggeworfenes und gekaufte Artikel, jeweils mit der Änderung zum Zeitraum davor. Ein Tipp zeigt, was gezählt wurde: Ausgaben und gekaufte Artikel öffnen Einkäufe pro Artikel, Kassenbons und Durchschnittsbon pro Kassenbon, mit demselben Zeitraum und Filter, und der Pfeil zurück führt hierher. Darunter, was auffällt, und die Ausgaben im Zeitverlauf |
| Auswerten | Jede Zahl, beliebig gruppiert. Siehe unten |
| Preise | Der Preis eines Produkts über die Zeit, pro Kilo oder Liter, wenn du die Größe eines Artikels eingegeben hast |
| Verbrauch & Abfall | Was du verbrauchst und wegwirfst, Medikamente, die in den nächsten 3 Monaten ablaufen, und Preise außerhalb der Summen |
| Routinen & Aufgaben | Wie deine Routinen diesen Monat laufen und wer welche Aufgaben erledigt hat |

**Auswerten** beantwortet deine eigenen Fragen. Wähle, was du **anzeigen** möchtest (Ausgaben, Ersparnis, gekaufte Artikel oder Kassenbons) und **wonach** gruppiert wird (Kategorie, Geschäft, Produkt, Monat, Woche, Wochentag oder Person). Zum Beispiel Ersparnis nach Geschäft oder Ausgaben nach Wochentag.

Tippe auf eine Zeile, um hineinzuschauen: Eine Kategorie öffnet ihre Produkte, ein Geschäft seine Kategorien, ein Monat oder eine Woche die Kategorien. Tippe auf das x eines Chips unter den Filtern, um zurückzugehen. **Diese Ansicht herunterladen** speichert genau das, was du siehst, als CSV-Datei.

**So funktioniert der Vergleich:** Ein Zeitraum, der am 1. beginnt, wird mit denselben Tagen des Vormonats verglichen, also der 1. bis 7. November mit dem 1. bis 7. Oktober. Andere Daten werden mit gleich vielen Tagen direkt davor verglichen. Ein Pfeil und eine Prozentzahl zeigen die Änderung, und Gesamt hat keinen Vergleich. Wochen beginnen am Montag.

**Als Tabelle anzeigen** liefert die genauen Zahlen. Die Ausgaben zählen nur Kassenbons. Artikel ohne Kassenbon stehen getrennt unter **Nicht in diesen Summen**, weil ihre Preise nicht belegt sind. Beim Filtern nach Geschäft oder Person wird der Wert des Weggeworfenen nicht angezeigt, weil der Vorrat nicht festhält, woher er stammt oder wer ihn gekauft hat.

## Einkäufe

**Einkäufe** findest du unter **Mehr**; der zweite Tab, **Preise**, ist der Preisvergleich. Das ist eine Liste von allem, was du gekauft hast, wie die CSV-Datei, aber in der App: Datum, Geschäft, Produkt, Kategorie, Menge, Preis, Ablaufdatum und Notiz, die neuesten zuerst. Artikel ohne Kassenbon sind dabei, ein geschätzter Preis trägt ein ≈. Die Seite beginnt mit den neuesten 2.000 Zeilen; eine Suche, ein Filter, ein älterer Monat oder **weitere zeigen** holt die älteren, und die Summe zählt von Anfang an alle.

Suche nach Produkt, Geschäft oder Notiz. Eine lange Liste kommt in Teilen: Die Schaltfläche an ihrem Ende bringt die nächsten 300. **Filter** zeigt **Artikel** oder **Kassenbons** (eine Zeile pro Kassenbon, mit wie vielen seiner Zeilen passen und was sie ergeben; ein Tipp öffnet ihn) und grenzt nach Monat, Geschäft, Kategorie, Kassenbon oder ohne Kassenbon und wer es eingetragen hat ein. Die Zeile oben zählt, was angezeigt wird, und summiert die bekannten Preise.

**Tippe auf eine Zeile, um sie zu ändern.** Eine Zeile von einem Kassenbon öffnet ihn. Ein Artikel ohne Kassenbon öffnet ein Formular zum Ändern oder Löschen.

**Fehler entdeckt?** Öffne den Kassenbon und tippe auf die falsche Zeile: Die Korrektur öffnet sich bei dieser Zeile. **Kassenbon korrigieren** öffnet sie oben. Ändere, was nötig ist, Felder mit * bleiben Pflicht. Summen, Vorrat und Erinnerungen richten sich dann nach der korrigierten Fassung. Was du schon als verbraucht markiert hast, bleibt verbraucht.

**Doppelt gespeichert?** Tippe auf **Kassenbon löschen**. Er zählt dann nicht mehr zu deinen Summen, und sein Vorrat wird zurückgenommen.

## Marktdaten importieren

<img src="../images/prices.jpg" alt="Einkauf mit Marktpreisen vergleichen" width="220">

**Marktdaten importieren** findest du unter **Mehr → Einstellungen → Daten und Backup**. Hier bringst du Produkt- und Preislisten als Datei mit und vergleichst deine Einkäufe damit. Yusri lädt nichts aus dem Internet: Woher die Dateien kommen, entscheidest du.

**Datei mitbringen.** Tippe auf **Datei wählen**, oder lege die Datei zum Beispiel per USB in den Import-Ordner auf dem Computer, auf dem Yusri läuft. Die Seite zeigt, wo der Ordner liegt, und listet seine Dateien. CSV-, TSV-, JSON- und Excel-Dateien (`.xlsx`) gehen. Aus Excel liest Yusri die gespeicherten Werte eines Blatts (des ersten, oder des unter **Blatt** gewählten); Formeln werden nicht neu gerechnet, und Makros laufen nie. Eine ältere `.xls` speicherst du vorher als `.xlsx` oder CSV. Ein Download von Open Food Facts (openfoodfacts.org) funktioniert so, wie er kommt: Seine Namen pro Sprache werden zu einem **Namen**, Deutsch oder die am meisten gefüllte Sprache, und ein Produkt, dessen Text über mehrere Zeilen geht, bleibt eine Zeile.

**Es kommt keine Liste mit Yusri.** Bis Version 0.1.173 war eine deutsche Produktliste in der App, und ein neuer Haushalt importierte sie beim ersten Start von selbst. Seit 0.1.174 liefert Yusri keine Daten mehr, und seit 0.1.245 kann Yusri überhaupt nichts mehr von selbst importieren: ein neuer Haushalt fängt mit leerer Produktbasis an, nichts wird gelesen oder importiert, bis du auf Importieren tippst, und die Liste, die du möchtest, bringst du selbst mit, wie jede andere Datei. Marktdaten zeigt die Adresse, unter der es kostenlose Produkt- und Preislisten gibt, jede neben ihrer eigenen Lizenz und ihren Quellen, mit einem Knopf, der sie kopiert. Öffne sie im eigenen Browser, lade eine Datei herunter, wähle sie hier aus und importiere sie. Yusri lädt weiterhin selbst nichts herunter: nur dieser eine Schritt braucht Internet.

**Sehen, wie vollständig sie ist.** Yusri zeigt einen Balken pro Feld: Barcode, Name, Marke, Packungsgröße, Kategorie und Preis. Hake die Felder an, die importiert werden. **Zeilen ohne Namen auslassen** und **Nur vollständige Zeilen** lassen schwache Zeilen weg. Unter **Spalten** korrigierst du, welche Spalte was ist. Hat eine Preisliste keine Markt-Spalte, nenne den Markt unter **Markt für alle Zeilen**.

**Zahlen prüfen, dann importieren.** Bevor etwas gespeichert wird, siehst du, wie viele Zeilen neu, geändert, gleich und ausgelassen sind, und warum Zeilen ausgelassen werden. Eine Datei mit 400.000 Produkten braucht etwa 15 Sekunden zum Lesen und noch einmal 15 zum Importieren.

**Jeder Artikel steht nur einmal da.**

- Der Barcode sagt, welcher Artikel es ist. Zeilen ohne Barcode werden über Name, Marke und Packungsgröße zugeordnet, das ist weniger sicher; die Seite sagt, wie viele es sind.
- Eine neuere Datei ersetzt den Eintrag. Ein leeres Feld löscht nie einen Wert. Eine ältere Datei ändert nichts, und dieselbe Datei zweimal ändert nichts.
- Ein Artikel, der in einer neueren Datei fehlt, bleibt, mit dem Datum seiner Daten.
- Barcodes mit falscher Prüfziffer, Codes für Wiegeware und unlesbare Preise werden ausgelassen. Ein Preis, der mehr als dreimal so hoch ist wie der gespeicherte oder weniger als ein Drittel, wartet, bis du **Auch Preise nehmen, die stark abweichen** anhakst.
- Ein Preis wird pro Artikel, Markt und Art geführt. Ein Angebot endet mit seinem Datum und ersetzt nie den normalen Preis. Eine Datei ohne Angebotsspalte kann ein Angebot in der Kategorie kennzeichnen (*Angebot · Obst*); ein Angebot ohne Enddatum gilt eine Woche ab seinem Datum, so wird ein altes Prospektangebot nicht als Preis übernommen. Eine Zeile, deren Preis nicht nutzbar ist (ein beendetes Angebot, ein unlesbarer Preis, kein Markt), bringt trotzdem ihr Produkt mit Barcode, Name und Größe mit: Die Seite zeigt sie unter **Ohne Preis behalten**, und **Diese ganz weglassen** überspringt stattdessen die ganze Zeile. Eine Barcode-Spalte darf alles heißen, was *ean*, *gtin* oder *barcode* enthält, etwa `ean_barcode`.

Unter **Warum Zeilen ausgelassen werden** hat jeder Grund ein ⓘ, das ihn in einfachen Worten erklärt.

**Namen auf** sagt, in welcher Sprache die Namen der Datei sind, **Deutsch** oder **Englisch**. Eine Open-Food-Facts-Datei sagt es durch ihre Spalten (`product_name_de`, `product_name_en`); bei jeder anderen Datei erkennt Yusri es an den Wörtern und nimmt die Sprache der App, wenn die Wörter nichts sagen. Ändere es vor dem Import, wenn es nicht stimmt.

**Rückgängig machen und Entfernen.** Unter **Letzte Importe** nimmt **Rückgängig machen** den neuesten Import genau zurück: Neues wird entfernt, Geändertes wird wiederhergestellt. Jeder ältere Import hat **Entfernen**: Was nur diese Datei gebracht hat, wird entfernt, also Einträge und Preise, die keine spätere Datei geändert und niemand von Hand korrigiert hat; der Rest bleibt. Der Import steht danach als *entfernt* da. Yusri fragt vorher, denn beides lässt sich nicht zurücknehmen. Nur ein Admin kann das. Deine Kassenbons, dein Vorrat und deine Ausgaben werden durch einen Import, Rückgängig machen oder Entfernen nie verändert. Werte, die du von Hand eingetragen hast, bleiben, wie du sie eingetragen hast.

**Scannen unter Vorrat.** Scannst du unter **Vorrat → +** einen Barcode, der in euren Marktdaten steht, werden Name, Marke und Packungsgröße zum Prüfen ausgefüllt (*Aus euren Marktdaten ausgefüllt*). Der Name kommt in das Feld seiner Sprache: Auf einer deutschen Seite kommt ein englischer Name in **Name auf Englisch**, das Hauptfeld bleibt leer, und du kannst so speichern; Yusri ergänzt den deutschen Namen danach. Unter den Preisfeldern zeigen kleine Chips die Preise aus euren Marktdaten, jeweils der Preis einer Packung, etwa *EDEKA 0,65 € / Packung · 07.03.2026*, die neuesten zuerst, ohne abgelaufene Angebote. Tippe einen an, um ihn zu nehmen: Bei Stück oder Packungen steht er in **Preis pro …**; nach Gewicht oder Volumen wird daraus der Preis pro kg oder Liter, wenn die Liste die Packungsgröße kennt, sonst steht er als eine Packung in **Gesamtpreis**. Das andere Feld folgt, und die Schätzung *Preis unbekannt* verschwindet, sobald ein Preis eingetragen ist. Nichts wird von selbst ausgefüllt. Kinder sehen diese Preise nicht.

**Einen Eintrag von Hand korrigieren.** Tippe unter **Gespeicherte Daten** auf **Einträge**. Suche nach Name, Marke oder Barcode; **Filter** zeigt nur Einträge, die **Von Hand korrigiert** sind, **Ohne Name** oder **Ohne Größe**. Tippe auf einen Eintrag, um seine Preise zu sehen, und korrigiere als Admin Name, Marke, Packungsgröße oder Kategorie, dann **Speichern**. Was du geändert hast, ist mit **Von Hand** markiert: Ein späterer Import ändert es nie, und **Rückgängig machen** oder **Entfernen** lässt es in Ruhe. **Dateien wieder erlauben** nimmt die Markierung weg, sodass die nächste neuere Datei wieder ihre eigenen Werte bringen kann. Der Stift neben einem bekannten Eintrag unter **Einkauf vergleichen** öffnet dasselbe Formular. Deine Antworten **Gleich** und **Nicht gleich** bleiben, wie sie sind.

**Einen gescannten Artikel ausfüllen.** Unter Vorrat → **+** füllt ein Barcode, den keines eurer eigenen Produkte hat, eine importierte Produktliste aber schon, Name, Marke und Packungsgröße aus, mit einem Hinweis, aus welcher Datei und von wann sie stammen. Prüf sie, ändere, was nötig ist, dann hinzufügen. Eure eigenen Produkte gehen immer vor, und nichts verlässt den Computer.

**Preisvergleich.** Der Tab **Preise** unter **Einkäufe**, für Admins: Tippe in **Mehr** auf **Einkäufe**, dann auf **Preise**, leg ihn unter **Menüleiste** in die Menüleiste (am Computer steht er im Seitenmenü), oder öffne ihn unter Marktdaten importieren bei **Gespeicherte Daten**. Du kannst Yusri auch fragen: *Wo können wir günstiger einkaufen?* Zuerst kommt **Ist das derselbe Artikel?** Kassenbon und Preisliste schreiben einen Namen selten gleich (*Kaesaufs.* und *Käseaufschnitt*), deshalb fragt Yusri nach ähnlichen Namen, höchstens drei je Produkt, das meistgekaufte zuerst. Tippe auf **Gleich** oder **Nicht gleich**; eine andere Packungsgröße steht dabei. Nichts zählt, bevor du gleich sagst. Deine Antwort gilt auch für spätere Kassenbons und neue Listen, und **Rückgängig machen** nimmt sie zurück, dort oder auf der Seite des Produkts. Eine leere Seite sagt, warum sie leer ist und was du tun kannst.

Darunter zeigt er jedes gekaufte Produkt, das die Marktdaten kennen, in drei Gruppen:

- **Günstiger woanders**: Ein Markt listet es günstiger, als du üblicherweise zahlst, mit einer kleinen Linie deiner eigenen Preise und rechts der Ersparnis im Jahr (*≈ 7 € im Jahr*), oder *Ersparnis noch offen*, wenn es zu wenige Einkäufe sind.
- **Du kaufst schon günstig**: Kein Markt in deinen Daten ist günstiger.
- **Noch nicht vergleichbar**: Die Packungsgröße ist unbekannt oder in einer anderen Einheit, deshalb stehen die Preise nebeneinander, ohne Ersparnis. Die Zeile nennt den Laden, in dem du es gekauft hast (*ROSSMANN 4,18 € · dm 6,95 € · Packungsgröße unbekannt*).

Eine Karte oben sagt **Möglich im Jahr: etwa N €**, die Summe dieser Ersparnisse, wenn die Preise noch so gelten. Jede vergleichbare Zeile zeigt zusätzlich den Preisunterschied auf Packungs- oder Einheitenbasis, wie viele aktuelle Einkäufe den üblichen Preis stützen und das Datum der Marktdaten; Daten, die älter als acht Wochen sind, werden gekennzeichnet. Reicht die Einkaufshistorie nicht für eine Jahresersparnis, sagt die Zeile das ausdrücklich statt eine Zahl zu erfinden. Suche und **Filter** (welche Gruppe) stehen oben. Produkte, die die Marktdaten nicht kennen, werden nur gezählt (*12 gekaufte Produkte ohne Marktdaten*), und die letzte Zeile nennt die Marktdateien mit ihrem Datum.

Tippe ein Produkt an für **Du zahlst** und **Günstigst**, dann bis zu drei Sätze: wo es günstiger ist (ein Angebot mit seinem letzten Tag, und die Ersparnis im Jahr), wie sich dein Preis verändert hat (*Seit März um 20 % gestiegen*) und dein günstigster Laden mit der Zahl deiner Einkäufe dort. Dann ein Diagramm über 12 Monate: deine Preise als Punkte in der Farbe des Ladens, eine dünne Linie dazwischen, der Preis jedes Marktes als gestrichelte Linie (ein Angebot gepunktet bis zu seinem letzten Tag). Dann alle Preise mit Datum, und dein eigener letzter Preis mit Laden und Packungsgröße. **Günstigst** nennt deinen eigenen Laden (*ROSSMANN · dein Preis*), wenn du schon am wenigsten zahlst.

**Packungsgröße unbekannt?** Tippe auf **Packungsgröße eintragen** oder auf den Stift neben deinem eigenen Preis und trag ein, was eine Packung enthält, mit Einheit (ml, l, g, kg oder Stück); die Größe aus den Marktdaten steht als Hinweis dabei. Sie wird beim Produkt gespeichert, deine Kassenbons bleiben, wie sie sind, und ab dann werden Einkäufe ohne eigene Größe mit dieser Größe verglichen. Ein Admin korrigiert die Packungsgröße eines Markteintrags genauso mit **Korrigieren** (dem Stift): eine Zahl und eine Einheit, kein freier Text.

**Zum Bestätigen scannen** liest den Barcode der Packung in deiner Hand. Steht er in der Liste, sind die beiden **identisch**. Kennt die Liste ihn unter einem anderen Namen, fragt Yusri. Steht er nicht darin oder kommt er von der Waage im Laden, bestätigt er nichts, und du antwortest nach dem Namen.

**Eine Eigenmarke** (*ja!*, *Milbona*) hat einen eigenen Barcode, und ein anderer Laden verkauft etwas Vergleichbares, nie dasselbe. Der Knopf heißt dann **Ähnlich** statt Gleich, und verglichen wird nur pro kg, Liter oder Stück. Ein ähnliches Produkt ohne Packungsgröße in der Liste wird gar nicht verglichen.

**Nach Gleich** übernimmt ein Tipp die Packungsgröße der Liste, wenn deine unbekannt ist (*500 g als Packungsgröße*). Rückgängig machen oder **Nicht gleich** nimmt auch sie zurück, auch später und auf einem anderen Gerät, außer jemand hat sie seitdem geändert.

**Gleiches Produkt** (zugeklappt) zeigt, wie sicher jeder Treffer ist (identisch, von euch bestätigt, ähnlich, wahrscheinlich gleich), und die Markteinträge, die als dieses Produkt gelten, mit **Nicht gleich**, und fragt bei einem ähnlichen Namen **Ist das derselbe Artikel?**.

So werden die Zahlen berechnet, alle von Code:

- Üblicherweise zahlst du den mittleren deiner letzten 3 Preise. Verglichen wird pro kg, Liter oder Stück, oder pro Packung, wenn jede gekaufte Packung gleich groß war (mit dieser Größe, etwa *1,79 €/250 g*). Ein Packungspreis wird nie mit einer anderen oder unbekannten Größe verglichen. Einkäufe ohne Größe stehen im Verlauf, markiert mit *Packungsgröße unbekannt*, zählen aber nicht mit (*auf Basis von 3 von 4 Einkäufen*).
- Gruppen, Reihenfolge und Ersparnis im Jahr kommen nur aus Normalpreisen. Ein günstigeres Angebot wird genannt (*Angebot: Rewe 1,00 € bis …*), nie gezählt, und die Ersparnis sagt, worauf sie beruht: *Etwa 3 € im Jahr weniger, wenn du bei Lidl zum Normalpreis 2,99 € kaufst (du zahlst typisch 3,19 €).*
- Es zählen nur Kassenbon-Zeilen in Euro mit Preis und von Hand hinzugefügte Artikel mit eingetipptem Preis; nie Schätzungen, Erstattungen oder Flaschenpfand.
- Eine Ersparnis im Jahr braucht mindestens 3 Einkäufe über 60 Tage oder mehr im letzten Jahr (ein jüngeres Produkt wird auf ein Jahr hochgerechnet) und wird unter 2 € nicht genannt (*unter 2 € im Jahr*).
- Ein Marktpreis, der älter als 26 Wochen ist, steht grau als *alt* da und zählt nicht; älter als 8 Wochen ist er *evtl. veraltet*. Ein abgelaufenes Angebot wird nie gezeigt; eines ohne Enddatum zählt 14 Tage ab seinem Datum. Unter 3 Einkäufen steht *auf Basis von N Einkäufen* dabei.
- Kinder sehen den Preisvergleich nie.

## Mehr

**Mehr** ist ein Menü. **Einstellungen** steht zuerst, dann die Seiten, die nicht in deiner Leiste stehen, nach Themen:
**Familie**, **Vorrat und Einkauf** und **Geld**.

| Zeile | Was dort ist |
|---|---|
| Kinder, Statistik | Deine Daten. Unter Kinder stellst du auch ein, wie früh Erinnerungen an Vorsorgen kommen |
| Produkte | Zwei Tabs: die Produkte (jedes gesicherte Produkt, um seine Angaben zu korrigieren) und **Namen** (jedes Produkt und jede Kategorie in den beiden Sprachen eures Zuhauses, früher Vorrat-Übersetzung) |
| Einkäufe | Zwei Tabs: die Einkäufe (alles Gekaufte) und **Preise**, der Preisvergleich (Admins, außer sie geben ihn frei). Ein Kind sieht diese Zeile nie |

### Einstellungen

**Mehr → Einstellungen** ist eine einzige Liste, sortiert danach, worum es geht, und jede Einstellung steht einmal darin. Die
Suche oben findet auch eine Einstellung innerhalb einer Seite: *PIN*, *Woche* oder *Pfand* führen jeweils zur richtigen. Auf
einem breiten Bildschirm bleibt die Liste neben der geöffneten Seite stehen. **Haushalt** und fast alles unter **Yusri** sind
nur für Admins; ein Kind sieht nur seine eigenen.

| Gruppe | Zeile | Was dort ist |
|---|---|---|
| Du | Dein Name | Deine Farbe, dein Symbol, deine PIN und die Geräte, auf denen du angemeldet bist |
| Dieses Gerät | Aussehen und Sprache | Thema, Farben, hell oder dunkel, Schriftstil und Größe, Bewegung und deine Sprache |
| Dieses Gerät | Menüleiste | Hake bis zu 4 Seiten für die Leiste ab, zum Beispiel Routinen. Zieh eine Seite an ihren Punkten oder nutze die Pfeile: So bestimmst du die Reihenfolge auf der Leiste und unter Mehr. Am Computer zeigt das Seitenmenü links auch die nächsten Seiten in dieser Reihenfolge, so viele in die Fensterhöhe passen. Das wird pro Person gespeichert |
| Dieses Gerät | Mitteilungen | Was dieses Gerät meldet, während Yusri geschlossen ist, für alle Erwachsenen; wie früh Yusri alle erinnert (Admins) |
| Haushalt | Personen | Familienmitglieder, was wer darf, und diesem Gerät für die Kinder vertrauen |
| Haushalt | Land und Währung | Das Land, die zweite Sprache und der erste Tag der Woche |
| Haushalt | Einkaufstage | Ein oder mehrere Einkaufstage und die Reserve |
| Haushalt | Pfand | Welche Wörter Pfand bedeuten, und ob Pfand und Leergut als Ausgaben zählen |
| Haushalt | Zusatzfunktionen | Kleine Funktionen ohne Internet, jede mit einem Schalter |
| Haushalt | Foto-Bildschirmschoner | Fotos, Alben und die Anzeige, während ein Tablet ruht |
| Yusri | KI-Modell | Sehen, was zu diesem Computer passt, Modelle installieren oder wechseln, freier Speicher und auf Wunsch ein KI-Server im Netzwerk |
| Yusri | Online-Funktionen | Die wenigen Funktionen, die Internet brauchen, jede mit einem Schalter |
| Yusri | Daten und Backup | Zuerst das Backup, dann zweite Kopie, Umzug, Speicher, Listen zum Herunterladen, Datenqualität, Marktdaten und Trainingsdaten |
| Yusri | Wo deine Daten liegen | Welcher Computer euer Zuhause aufbewahrt, und die Adressen für die anderen Geräte |
| Yusri | Über Yusri | Die Version und wie viel Platz Yusri auf dem Computer braucht, Teil für Teil: deine Daten, Marktdaten, Backups, mitgebrachte Dateien, Exporte und die App selbst. Dazu der freie Platz auf der Festplatte und die Größe des KI-Modells, die Lizenz, die Open-Source-Pakete, mit denen Yusri gebaut ist, und **Doku öffnen** (auf GitHub, braucht also Internet). Den Ordner, in dem eure Daten auf dem Computer liegen, und wie viele Kassenbons, Produkte, Personen und Marktpreise ihr habt, sieht nur ein Admin |

### Personen und der Admin

Der erste Erwachsene, der zur Familie hinzugefügt wird, ist der **Admin**. Wenn ein Admin unter **Mehr → Einstellungen → Personen** jemanden hinzufügt, fragt das Formular nach vollständigem Namen, einem eindeutigen Spitznamen mit höchstens 8 Zeichen und optional nach dem Geburtsdatum. Yusri verwendet überall im Programm den Spitznamen; der vollständige Name bleibt für die Kontoverwaltung gespeichert. Mit Geburtsdatum wird ein Kinderprofil mit dem üblichen Vorsorgeplan angelegt. Tippe auf eine Person, um vollständigen Namen, Spitznamen oder Sprache zu ändern, sie zum Admin zu machen, das Geburtsdatum des Kindes zu ändern oder das **Profil zu entfernen**. Alle anderen sehen Spitznamen und wer Admin ist.

- Es gibt immer einen Admin. Zum Übergeben mache zuerst jemand anderen zum Admin.
- Ein Kind kann kein Admin sein.
- Dein eigenes Profil kannst du nicht entfernen.
- Ein entferntes Profil verschwindet von der Anmeldeseite. Alles Gespeicherte bleibt. Offene Aufgaben, kommende Termine und Routinen gehen an die ganze Familie. Derselbe vollständige Name bringt das Profil wieder zurück.

Yusri hat keine Passwörter. Wer seinen Spitznamen wählt, meldet das Handy als sich selbst an; eine persönliche PIN (unten) sorgt dafür, dass nur du dich wählen kannst.

### Persönliche PIN und Kinder (optional)

Wer einen Namen wählt, meldet das Handy, den Browser oder Laptop als diese Person an. Unter **Mehr → Einstellungen → Mein Profil → Deine PIN**
kann jeder Erwachsene eine PIN mit 4 bis 8 Ziffern setzen, zweimal eingegeben, mit einem Auge, das die Eingabe zeigt; Ändern oder Entfernen fragt nach der jetzigen,
meldet deine anderen Geräte ab und stoppt dort deine Erinnerungen; dieses Gerät bleibt so lange angemeldet wie bisher. Dann
fragt die Wahl deines Namens **einmal auf jedem Gerät** danach, und es bleibt 30 Tage angemeldet (auf einem fremden Handy
**Angemeldet bleiben** abhaken: Es meldet sich ab, wenn der Browser schließt). Zehn Minuten bevor die Anmeldung endet, fragt Yusri, ob es speichern soll, was auf der Seite noch nicht gespeichert ist. Danach bleibt davon nichts auf dem Gerät. Dich selbst auf deinem Handy neu zu wählen,
fragt nie. Ein privates Fenster oder
ein anderer Browser fragt wieder.

| Sobald jemand eine PIN hat | |
|---|---|
| Ein nicht angemeldetes Gerät | Sieht nur die Liste der Namen, sonst nichts |
| Nur Admins öffnen | Personen-Einstellungen, Daten und Backup, KI-Modell, Online-Funktionen, Zusatzfunktionen, Wo deine Daten liegen, die Einstellungen des Haushalts, jeden Download |
| Kinder (eine Person mit Geburtsdatum, die kein Admin ist) | Sehen nie Geld (Statistik, Einkäufe, Marktdaten), die Kinderseiten oder Einstellungen, auch nicht über Frag Yusri, und können nichts löschen |

- **Was ein Kind darf:** Unter **Mehr → Einstellungen → Personen → das Kind** wählt ein Admin eine Stufe pro Seite. Kalender: Versteckt, Sehen, Aufgaben abhaken, Hinzufügen oder Hinzufügen, ändern, löschen. Routinen: Versteckt, Sehen, Erledigt abhaken oder Alles. Einkaufsliste: Versteckt, Sehen, Abhaken, Hinzufügen und abhaken oder Alles. Vorrat, Tonnen, Produkte und Vorrat-Übersetzung: Versteckt, Sehen oder Ändern. Yusri fragen und Kassenbons scannen: An oder Aus. Eine versteckte Seite verschwindet aus der Menüleiste und unter Mehr, und ihre Schaltflächen zum Ändern verschwinden unterhalb der Stufe, die sie erlaubt. Zuerst: Kalender Sehen, Routinen Erledigt abhaken, Einkauf Hinzufügen und abhaken, Vorrat und Tonnen Sehen, Produkte und Namen Versteckt, Fragen An, Scannen Aus.
- **Was ein anderer Erwachsener darf:** Dieselbe Karte hat bei einem Standardprofil drei Zeilen mehr: Verträge und Unterlagen (Versteckt, Sehen, Alles), Statistiken (Versteckt, Sehen) und Preisvergleich (Versteckt, Sehen). Verträge und Statistiken sind für Erwachsene wie bisher offen, der Preisvergleich bleibt versteckt, bis ein Admin ihn öffnet. Kinder erreichen diese drei Seiten nie, darum stehen die Zeilen bei einem Kind nicht da.
- **Wessen Einträge eine Person sieht:** Unter den Stufen zeigt die Karte alle im Zuhause, je ein Symbol. Eine hervorgehobene Person heißt, dieses Konto erreicht ihre Einträge: was ihr zugewiesen ist, ihre Termine und alles für mehrere Personen, das sie nennt. Tippe eine Person an, um sie ein- oder auszuschalten; es wird sofort gespeichert, und was nicht mehr erreichbar ist, verschwindet mit der nächsten Seite aus Kalender, Routinen und Start dieses Kontos. Das eigene Symbol bleibt immer an und lässt sich nicht ausschalten, und ein Admin-Profil hat keine Liste, denn ein Admin erreicht das ganze Zuhause. Am Anfang hat ein Erwachsener die Kinder an, ein Kind nur sich selbst. Was die ganze Familie teilt, ohne genannte Person, erreicht immer alle und steht nicht in der Liste. Nur ein Admin kann das ändern.
- **Ein Eintrag für mehrere Personen:** Tippe in einem Termin oder einer Aufgabe unter **Für wen** auf einen oder mehrere Namen, etwa beide Eltern für den Zahnarzttermin eines Kindes. Nur sie sehen ihn, das Kind nicht. Keiner gewählt heißt alle.
- Ein Kind sieht nur seine eigenen Pläne und die der Familie, nie die einer anderen Person, und auf Start keine, wenn sein Kalender versteckt ist.
- **Vertraute Geräte:** Sobald jemand eine PIN hat, lässt sich ein Profil ohne PIN (ein Kind oder ein Erwachsener ohne PIN) nur auf einem Handy oder Tablet wählen, dem ein Admin unter **Mehr → Einstellungen → Personen → Dieses Gerät** vertraut hat. Auf jedem anderen Handy ist es ausgegraut, also kann ein Handy im WLAN nicht einfach ein Kind wählen und sich umsehen.
- **Auf diesem Gerät abmelden** (am Ende von Mein Profil unter **Deine Geräte**, und auf der Seite, die sich öffnet, wenn du oben auf deinen Namen tippst): Die nächste Person wählt ihren Namen neu. Wartende Häkchen von dir werden vorher gesendet, und dieses Gerät bekommt keine Erinnerungen mehr für dich.
- **Auf anderen Geräten abmelden** (Mein Profil → Deine Geräte): sagt, auf wie vielen anderen Geräten du angemeldet bist, und beendet diese, etwa ein Handy, das du bei Freunden benutzt hast. Dieses Handy bleibt angemeldet. Eine offene Seite von dir schließt sich dort nach etwa zehn Sekunden, auch mit halb Getipptem, und deine Erinnerungen hören auf diesen Geräten auf. Ein Gerät ohne Verbindung merkt es, sobald es Yusri wieder erreicht. Ein Admin kann jede Person unter **Mehr → Einstellungen → Personen → diese Person** überall abmelden.
- **Ein verlorenes Handy:** Ist es als jemand ohne PIN angemeldet, bleibt es angemeldet, auch wenn andere eine PIN setzen, bis ein Admin unter **Mehr → Einstellungen → Personen → diese Person** auf **… überall abmelden** tippt.
- **Gib jedem Admin eine PIN.** Sonst kann jeder weiterhin einen Admin wählen.
- Nach 5 falschen Versuchen warten alle eine Minute. Für die PIN, die probiert wurde, verdoppeln je 5 weitere falsche Versuche die Wartezeit (2, 4, 8 … Minuten, höchstens eine Stunde), so kann niemand eine PIN durch Ausprobieren erraten. Erst die richtige PIN dieser Person setzt sie wieder auf eine Minute; falsche Versuche bei anderen löscht sie nicht.
- Vergessen? Ein anderer Admin öffnet deine Zeile unter Personen und entfernt deine PIN. Weiß kein Admin seine mehr: Stoppe Yusri auf dem Computer, auf dem es läuft, führe `.venv/bin/python -m household reset-pin` aus (unter Windows `.venv\Scripts\python -m household reset-pin`), das entfernt jede PIN, und starte es wieder.

Eine PIN hält neugierige Gäste und Kinder fern. Sie schützt nicht vor einem Angreifer: Einfaches HTTP im WLAN zu Hause kann jemand darin mit passenden Werkzeugen mitlesen (HTTPS unten schließt das), und wer den Computer hat, hat die Daten.

### HTTPS (optional)

Einfaches HTTP im WLAN zu Hause funktioniert weiter, und nichts muss eingerichtet werden. Mit HTTPS können Handys Yusri außerdem auf den Home-Bildschirm legen, die Einkaufsliste im Laden behalten, Barcodes live mit der Kamera lesen und Mitteilungen bekommen. **Mehr → Einstellungen → Wo deine Daten liegen** zeigt jede Adresse, die geht, die beste zuerst, jede mit **Kopieren**, und markiert die richtige mit **Diese auf den Handys nutzen**:

| Adresse | Was es braucht | Internet |
|---|---|---|
| **Überall** (`https://<name>.ts.net`) | Ein Tailscale-Konto, die Tailscale-App auf diesem Computer und jedem Handy, und **Fernzugriff** an unter [Online-Funktionen](#online-funktionen) | **Ja**, eine Online-Funktion |
| **Zu Hause · sicher** (`https://<Adresse>:8443`) | [Caddy](https://caddyserver.com/docs/install), einmal installiert. Yusris eigenes Zertifikat, auf diesem Computer erstellt, keine Konten | **Nein**, es funktioniert auch auf einem Computer, der nie online ist |
| **Zu Hause · einfach** (`http://<Adresse>:8080`) | Nichts. Geht immer, aber ohne App auf dem Home-Bildschirm, Liste im Laden und Mitteilungen | Nein |

Mit dem Startskript schaltet ein Admin dort **Zu Hause · sicher** ein; es gilt ab dem nächsten Start, und das Startskript startet dann Caddy (Port 8443), und Tailscale Serve, solange Fernzugriff an ist, neben einfachem HTTP. Mit Docker: `docker compose --profile https up -d`, mit gesetztem `HOUSEHOLD_ADDRESS`; die Seite zeigt es, sobald Caddy sein Zertifikat gemacht hat.

**Fernzugriff ein und aus, ohne den Computer anzufassen.** Richte Tailscale Serve einmal auf dem Computer ein: `sudo tailscale set --operator=$USER`, dann `tailscale serve --bg 8080`; es bleibt nach Neustarts an. Ab dann entscheidet **Fernzugriff** unter Online-Funktionen sofort: Ist er aus, antwortet Yusri nicht auf seine Tailscale-Adresse, also kommt so niemand hinein; eingeschaltet geht es sofort, ohne Neustart. Mit Docker trage den Tailscale-Namen des Computers in `HOUSEHOLD_TAILSCALE_NAME` ein (`tailscale status` zeigt ihn), weil der Container Tailscale nicht selbst fragen kann.

Mit Caddy vertraut jedes Handy Yusris Zertifikat einmal. Öffne **Wo deine Daten liegen** auf diesem Gerät und tippe auf **Zertifikat herunterladen** (es erscheint nach dem ersten Start mit HTTPS). **Auf dem Handy vertrauen** zeigt diese Schritte dort auch:

- **iPhone:** Einstellungen → Allgemein → VPN und Geräteverwaltung → *Yusri at home* → Installieren. Dann Einstellungen → Allgemein → Info → Zertifikatsvertrauenseinstellungen → *Yusri at home* einschalten.
- **Android:** Einstellungen → Sicherheit → Verschlüsselung und Anmeldedaten → Zertifikat installieren → CA-Zertifikat → `yusri-root.crt` wählen (die Menünamen sind je nach Hersteller etwas anders).

Dann `https://<Adresse des Computers>:8443` öffnen. Das Schloss zeigt, dass die Verbindung sicher ist. Lädt es auf einem Linux-Computer endlos (Yusris Caddy nutzt nur TCP, nie HTTP/3 über UDP, also reicht eine TCP-Regel), lässt seine Firewall den üblichen Port durch, aber nicht 8443: Gib ihn nur fürs Heimnetz frei, zum Beispiel `sudo ufw allow from 192.168.1.0/24 to any port 8443 proto tcp`. Nimm euer Netz so, wie `ip -4 addr` es auf dem Computer zeigt: `192.168.8.64/22` heißt `192.168.8.0/22`.

**Geht im privaten Tab, aber nicht im normalen Safari?** Safari hat noch alte Daten zu dieser Adresse von einem früheren Besuch. Auf dem iPhone: Einstellungen → Apps → Safari → Erweitert → **Websitedaten**, nach der Adresse des Computers suchen (etwa `192.168.1.20`), nach links wischen und **Löschen** tippen. Safari ganz schließen und die Adresse wieder öffnen. Das löscht nur Safaris Daten für Yusri; das Symbol auf dem Home-Bildschirm behält seine eigenen.

Mit HTTPS kann ein Handy außerdem:

- **Yusri auf den Home-Bildschirm legen**: auf dem iPhone Teilen in Safari → Zum Home-Bildschirm; unter Android das Menü in Chrome → App installieren. Es öffnet sich wie eine App.
- **Teilen → Yusri** (nur Android, wenn Yusri installiert ist; iPhones bieten Web-Apps nicht im Teilen-Menü an, dort also Yusris eigene Foto- und Datei-Knöpfe nutzen): ein Kassenbon-Foto, ein PDF oder eine Kalenderdatei aus einer anderen App direkt an Yusri teilen. Yusri fragt, ob es ein Kassenbon oder ein Plan ist, und öffnet die passende Seite. Bis dahin bleibt die Datei auf dem Handy.
- **Mitteilungen bekommen**, während Yusri geschlossen ist, wenn ein Admin [Web Push](#online-funktionen) eingeschaltet hat. Ohne das erinnert der Kalender des Handys ([Kalender auf den Handys](#kalender-auf-den-handys)).

### Online-Funktionen

Yusri arbeitet offline: Alles außer den Funktionen auf dieser Seite funktioniert ohne Internet, und nichts verlässt euer Zuhause, bis ein Admin eine davon einschaltet. **Mehr → Einstellungen → Online-Funktionen** listet die wenigen optionalen Funktionen, die Internet brauchen. Jede ist aus, bis ein Admin sie einschaltet, dort und nirgends sonst. Ihr ⓘ sagt in einfachen Worten:

- was gesendet wird,
- wer es sieht,
- was sie lesen können und was nicht,
- wie man sie ausschaltet (was sie eingerichtet hat, wird rückgängig gemacht).

**Internet prüfen** testet nur, ob dieser Computer das Internet erreicht: Es öffnet eine Verbindung zum Push-Server von Google (von Apple, wenn Google nicht antwortet), sendet keine Daten, legt wieder auf und läuft nur, wenn du tippst. Eine Verbindung heißt nicht, dass Yusri sie nutzt: Yusri schlägt nie Wetter, Nachrichten oder Preise nach, und nur die hier eingeschalteten Funktionen gehen online. Ohne Internet warten diese Funktionen, alles andere funktioniert weiter.

| Funktion | Was gesendet wird | Wer es sieht |
|---|---|---|
| **Fernzugriff (Tailscale)** | Die Internet-Adressen und Namen des Computers und der Handys, um sie zu verbinden; die Anfrage für das Zertifikat | Tailscale, und Let's Encrypt für das Zertifikat (der Tailscale-Name des Computers steht in einem öffentlichen Zertifikatsprotokoll). Yusris Seiten und Daten gehen Ende-zu-Ende verschlüsselt, das können sie nicht lesen |
| **Push-Mitteilungen (Web Push)** | Eine Nachricht an das Handy über den Push-Dienst seines Herstellers: mit **Ohne Inhalt** gar nichts (das Handy zeigt *Yusri hat eine Erinnerung für dich*), mit **Mit Erinnerungstext** der Titel der Aufgabe oder des Termins, für dieses Handy verschlüsselt | Apple, Google oder Mozilla sehen, dass eine Nachricht an ein Handy ging, und wann. Den Text können sie nicht lesen: Nur das Handy kann ihn öffnen |

Mit **Push-Mitteilungen** wählt ein Admin den Inhalt der Mitteilungen, und jede Person tippt auf jedem Handy auf **Mitteilungen auf diesem Gerät** (über HTTPS; auf dem iPhone Yusri zuerst vom Home-Bildschirm öffnen). Unter **Was eine sendet** wählt jedes Handy, mindestens eins: **Tagesliste** (einmal am Morgen), **Aufgaben-Erinnerungen** und **Termine** zur Erinnerungszeit von jedem (ein Termin mit Uhrzeit ohne eigene: eine Stunde vorher) und **Tonnen** zur Erinnerungszeit in den Tonnen-Einstellungen. Alles außer Tonnen ist am Anfang an. Hat das Handy auch den Kalender-Link, erinnert sein Kalender an dasselbe; lass dann eins davon aus. Mitteilungen kommen auch unterwegs an. Auf einem Gerät, das mehrere benutzen, bekommt nur Erinnerungen, wer angemeldet ist; deine kommen wieder, wenn du dich dort wieder anmeldest. **Test senden** zeigt, wie es aussieht. **Auf diesem Gerät aus** stoppt sie nur auf diesem Gerät; andere Geräte behalten ihre. Sind Mitteilungen für Yusri in den Einstellungen des Handys aus, oder wurde die Funktion aus- und wieder eingeschaltet, sagt die Seite das und zeigt wieder **Mitteilungen auf diesem Gerät**. Ist deine Anmeldung auf einem Gerät abgelaufen, sagt eine Mitteilung dort nur noch, dass es eine Erinnerung gibt und du dich anmelden sollst; nach 30 Tagen kommt nichts mehr. Abmelden stoppt sie sofort.

### Zusatzfunktionen

**Mehr → Einstellungen → Zusatzfunktionen** hat fünf kleine Funktionen, die eine Familie einschalten kann. Jede ist aus, bis ein Admin sie einschaltet, und Yusri funktioniert ohne sie genauso. Keine braucht Internet, deshalb ist keine davon eine Online-Funktion.

| Funktion | Was sie tut |
|---|---|
| **Home Assistant** | Home Assistant liest mit einem Token eine kurze Übersicht von Yusri: die Tonnen für heute Abend und morgen, wie viel in 3 Tagen abläuft (nur Namen von Lebensmitteln), heute fällige Aufgaben pro Person, die nächste Vorsorge zum Buchen, importierte Pläne für morgen, die Zahl auf der Liste und den Wochenrückblick, wenn er an ist. Keine Preise, Namen von Medikamenten, Notizen oder Kassenbons. Yusri ruft Home Assistant nie auf und wartet nie darauf |
| **Bald verbrauchen** | Eine Karte auf Start zeigt die Lebensmittel, die in 3 Tagen ablaufen (nie ein Medikament). Tippe auf **Ideen**, und die KI schlägt zwei Gerichte damit vor. Eine Antwort mit einer Zahl, die nicht zu den Lebensmitteln passt, wird nicht gezeigt, und nichts wird gespeichert |
| **Günstigster Laden** | Unter Statistik → **Preise**: welcher Laden für euren üblichen Einkauf (was ihr in 90 Tagen mindestens zweimal gekauft habt) am günstigsten gewesen wäre, pro kg, Liter oder Stück, nur bei den Produkten verglichen, die jeder Laden hatte. Nur Code |
| **Wochenrückblick** | Eine Karte auf Start am Sonntag: Ausgaben, Weggeworfenes und Routinen der Woche, die nächsten Vorsorgen der Kinder, und Tonnen und importierte Pläne der nächsten Woche. Jede Zahl zählt der Code |
| **Kinderansicht** | Start bekommt für ein Kind zusätzlich die Karte Meine Sticker: seine Routinen als Sticker, einen pro geplantem Tag der letzten Woche, mit der Zahl der Tage in Folge. Start behält das gleiche Layout wie bei allen; ein Kind sieht nur, was seine Rechte erlauben, Hochladen bleibt weg, und nie Geld |

**Home Assistant verbinden.** Schalte Home Assistant ein. Die Karte zeigt die Zeilen für die `configuration.yaml` von Home Assistant mit dem Token und eine Schaltfläche **Kopieren**. Füge sie ein und starte Home Assistant neu: Ein Sensor *Yusri bins tonight* erscheint, und die Automation schickt um 19:00 eine Mitteilung, wenn heute Abend Tonnen rausmüssen.

- **Die Adresse auf der Karte** ist die Heimadresse dieses Computers über einfaches HTTP (nie `localhost`, das im eigenen Docker-Container von Home Assistant dieser Container wäre, und nie die HTTPS-Adresse, deren lokalem Zertifikat Home Assistant nicht traut). Sie passt, ob Home Assistant auf diesem Computer, in Docker oder auf einem anderen Computer zu Hause läuft.
- **Ans Ende der Datei einfügen.** Der Automationsteil beginnt mit `automation yusri:`, so steht er neben der Zeile `automation: !include automations.yaml`, die die meisten schon haben. Hat die Datei schon eine Zeile `rest:`, füge nur die Zeilen darunter dort an.

**Eine Karte für dein Dashboard.** Unter den Zeilen gibt die Karte einen zweiten Block: eine Markdown-Karte in deiner Sprache, die alles zeigt, was Home Assistant bekommt. Öffne in Home Assistant dein Dashboard, tippe auf ✎, dann **Karte hinzufügen → Markdown → Code-Editor anzeigen**, ersetze den Inhalt durch den Block und tippe auf **Speichern**. Der eigene Wert des Sensors ist nur die Zahl der Tonnen für heute Abend, eine einfache Entitätskarte zeigt also nur diese Zahl.

Die Karte zeigt, wann Home Assistant zuletzt gelesen hat. **Neuer Token** schaltet den alten sofort ab; beim Ausschalten wird der Token gelöscht.

```yaml
rest:
  - resource: http://192.168.1.20:8080/api/ha/summary   # this computer's address, as on the page
    scan_interval: 300
    headers:
      Authorization: Bearer <the token from the page>
    sensor:
      - name: Yusri bins tonight
        unique_id: yusri_bins_tonight
        value_template: "{{ value_json.state }}"
        json_attributes: [bins_tonight, bins_tomorrow, expiring_3_days, expiring_items, tasks_today, next_checkup, plans_tomorrow, on_list, digest]

automation yusri:
  - alias: Yusri bins tonight
    triggers:
      - trigger: time
        at: "19:00:00"
    conditions:
      - condition: numeric_state
        entity_id: sensor.yusri_bins_tonight
        above: 0
    actions:
      - action: notify.notify
        data:
          message: "Bins tonight: {{ state_attr('sensor.yusri_bins_tonight', 'bins_tonight')['en'] | join(', ') }}"
```

### Farben

Yusri startet in **Burgunderrot**. Die Farben der Seiten kommen aus **Mehr → Einstellungen → Aussehen und Sprache** (siehe *Start mit Kalender oben und Darstellung* oben): sieben Paletten, und hell, dunkel oder wie dein Gerät. Deine **persönliche Farbe** (eine von 17) wird in deinem Profil gespeichert und erscheint hinter deinem Symbol auf der Anmeldeseite; sie färbt weder Seiten noch Kalendereinträge, die ihre eigenen **Farben auf der Familientafel** haben. Beim Hinzufügen zum Home-Bildschirm nimmt Yusri die auf diesem Gerät gewählte Farbe; ein Symbol, das schon dort liegt, behält seine Farbe: Zum Ändern entferne die Verknüpfung und füge sie neu hinzu. **Dein Symbol** (eins von 145 in Gruppen: Gesichter, Tiere, Vögel, Autos und Reisen, Natur, Essen, Sport und Spaß, Zeichen) setzt ein Tier oder Zeichen neben deinen Namen auf der Anmeldeseite statt deines Anfangsbuchstabens, in deiner Farbe.

Die Seiten sind ruhig: ein stiller Hintergrund und schlichte Karten. Deine Palette färbt die Schaltflächen und was hervorgehoben ist, und unter Mehr hat jede Seite ein kleines Symbol in ihrer eigenen Farbe. Die Themen behalten ihre Bilder. Start, jede andere Seite und jede Seite, die sich nach einem Tipp oder einer neuen Woche neu aufbaut, sind sofort da. Ist auf deinem Handy **Bewegung reduzieren** eingeschaltet, bewegt sich nichts, und Sprünge zu einem Abschnitt gleiten nicht. Jede Farbe, hell oder dunkel, hält Text mindestens 4,5-mal heller oder dunkler als seinen Hintergrund, und jede Schaltfläche, die nur ein Symbol zeigt, hat einen Namen, den ein Bildschirmleser vorliest.

### Land (Währung und Kassenbons)

Wähle das **Land** deines Haushalts, wenn du die erste Person anlegst, oder später unter **Mehr → Einstellungen → Land und Währung** (Admins). Es bestimmt zwei Dinge auf einmal: das **Geld** und die **Sprache, in der Kassenbons gelesen werden**. Wähle, wo ihr einkauft, nicht die Sprache der App: Eine Familie in Deutschland mit Yusri auf Englisch wählt **Deutschland**, dann werden Kassenbons als deutsche Kassenbons gelesen, in €, mit dem Tag zuerst im Datum, und jeder Name bekommt auch sein englisches Wort.

| Land | Kassenbons | Geld |
|---|---|---|
| Deutschland, Österreich | Deutsch | € |
| Schweiz | Deutsch | CHF |
| Vereinigtes Königreich | Englisch | £ |
| Irland | Englisch | € |
| USA | Englisch (Monat zuerst im Datum) | $ |
| Australien | Englisch | A$ |
| Frankreich | Französisch | € |
| Spanien | Spanisch | € |
| Saudi-Arabien, VAE, Ägypten, Kuwait, Katar, Bahrain, Oman, Jordanien, Marokko, Tunesien, Libanon, Irak | Arabisch (von rechts nach links) | jeweils eigene |
| Anderes Land | wie gedruckt | du wählst |

Land später ändern: Die Währung ist gesperrt, sobald ein Preis gespeichert ist, und Haupt- und zweite Sprache sind ab dem Anlegen des Haushalts fest. Nur ein Land mit derselben Hauptsprache (Österreich oder die Schweiz für einen deutschen Haushalt) lässt sich danach noch wählen. Die Länderkarte sagt es dazu.

**Anderes Land** deckt jeden Ort ab, der nicht auf der Liste steht: Englisch als Hauptsprache, Kassenbons wie gedruckt (Monat zuerst im Datum), kein Vorsorgeplan vorausgefüllt, und die Währung wählst du aus der ganzen Liste (rund 150, auch Yen ohne Nachkommastellen und Dinar mit dreien). Beträge werden genau in der kleinsten Einheit der Währung gespeichert; Yusri wurde auf Kassenbons in diesen Währungen noch nicht gemessen, prüfe also jeden Betrag vor dem Speichern. Unter **Zweite Sprache** wählst du die Sprache, in die Namen übersetzt werden. Mehr als zwei Sprachen hat ein Haushalt nie. Die französischen und spanischen Seiten hat noch niemand mit dieser Muttersprache ganz gelesen: Klingt ein Wort falsch, sag es uns bitte.

Die anderen sehen das Land unter **Mehr → Einstellungen → Aussehen und Sprache**. Sobald ein Preis gespeichert ist, steht die Währung fest, damit alte Beträge ihre Bedeutung behalten: Dann stehen nur Länder mit derselben Währung zur Wahl. Yusri rechnet nichts um, trage einen ausländischen Kassenbon also in deiner Haushaltswährung ein.

## KI-Modell

**Mehr → Einstellungen → KI-Modell** zeigt den Arbeitsspeicher deines Computers und alle Modelle, die Kassenbons lesen können.

**Für diesen Computer** nennt das Modell, das zum Arbeitsspeicher dieses Computers passt, und sagt, warum. Ein neuer
Haushalt beginnt damit: auf einem Computer mit 16 GB oder einer Grafikkarte `qwen3.5:4b`, das beste getestete Modell;
auf einem Laptop mit 8 GB ein kleineres, `qwen3.5:2b`, damit der Rest des Computers Platz behält. Jedes Modell zeigt
außerdem, wie lange ein Kassenbon auf so einem Computer etwa dauert, gemessen oder als geschätzt markiert, bis es
gemessen ist. Ein bestehender Haushalt behält sein Modell. Ohne Grafikchip dauert ein Kassenbon Minuten (etwa 6 mit
`qwen3.5:2b` auf einem Laptop mit 8 GB); die Seite sagt das dann und schlägt einen KI-Server vor (unten), und Yusri
wartet bis zu 10 Minuten auf jeden Schritt statt 3.

**Arbeitsspeicher** zeigt, was gerade frei ist, und zwei Einstellungen:

- **Frei lassen für andere Programme** (2 GB, auf Computern mit 8 GB oder weniger 1 GB, wenn du nichts änderst): Die KI startet nicht, wenn dann weniger frei
  bliebe, und der Bildschirm sagt das, statt den ganzen Computer zu bremsen. Schließe andere Programme, wähle ein
  kleineres Modell oder lass weniger frei.
- **Modell nach Gebrauch geladen lassen** (10, 30 oder 60 Minuten, 10, wenn du nichts änderst): Nach der letzten
  Antwort bleibt das Modell so lange im Arbeitsspeicher, damit die nächste schnell kommt. Es ist nie kürzer als ein
  ganzes Lesen: Während ein Kassenbon gelesen wird, bleibt das Modell geladen, bis sein letzter Schritt fertig ist.

| Anzeige | Bedeutung |
|---|---|
| Passt gut | Läuft problemlos |
| Passt, aber knapp | Läuft, andere Apps werden aber vielleicht langsamer |
| Zu groß für diesen Computer | Lässt sich hier nicht installieren. Das entscheidet der Arbeitsspeicher, nicht der Festplattenplatz |

Das aktive Modell steht ganz oben. **Speicher freigeben** nimmt ein Modell aus dem Arbeitsspeicher, ohne es zu löschen; bei Bedarf wird es neu geladen. **Entfernen** löscht es von der Festplatte. Jedes Modell zeigt sein Ergebnis mit Testkassenbons und mit deinen. Ein Modell mit „Noch nicht mit Kassenbons getestet“ liest vielleicht schlechter, prüfe seine Ergebnisse also anfangs genau.

### Jedes Modell, hier getestet

Die Liste ist nur ein Vorschlag. Unter **Anderes Modell** gibst du jeden Modellnamen von [ollama.com](https://ollama.com/search?c=vision) ein, etwa `llava:13b`, und tippst auf **Installieren**: Es lädt mit Fortschritt herunter, und Yusri prüft, ob es Bilder lesen kann. Ein Modell, das das nicht kann, wird mit „Dieses Modell kann keine Bilder lesen“ markiert und nie vorgeschlagen.

**Testen** liest mit einem Modell 5 Beispiel-Kassenbons (nie eure Fotos), auf diesem Computer oder dem KI-Server, und merkt sich, wie viele Zeilen stimmten und die Sekunden pro Kassenbon: „Hier getestet: 35 von 38 Zeilen richtig, 29 s pro Kassenbon“. Teste auch das Modell, das ihr nutzt. Nur wenn ein getestetes Modell im selben Test besser ist, schlägt die Seite den Wechsel vor, etwa „qwen3.5:4b hat im selben Test 4 Zeilen mehr richtig gelesen und war 12 s pro Kassenbon schneller“, mit **Nutzen**. Du entscheidest. Jedes Ergebnis bleibt, damit ein späteres Modell mit demselben Test verglichen wird. Läuft ein Test, während jemand einen Kassenbon scannt, geht der Scan vor, jeweils nach einem Testkassenbon.

### Kassenbon-Fotos vorbereiten (optional)

Unter **Mehr → Einstellungen → KI-Modell → Kassenbon-Fotos vorbereiten** kann ein Admin Schritte einschalten, die laufen, bevor die KI ein Foto liest: **Kassenbon finden** (den Tisch wegschneiden), **Gerade richten**, **Blasse Schrift schärfen** und **Lange Kassenbons in Stücken**. Am Anfang sind alle aus: Schalte nur die ein, die bei der Messung auf deinem Computer geholfen haben. **Zweimal lesen, wenn es nicht aufgeht** liest einen zweifelhaften Kassenbon noch einmal; die Prüfung markiert dann nur die Zeilen, die unterschiedlich erkannt wurden, etwa „Ein zweiter Durchgang erkannte 2,79 €: Prüfe den Preis“.

**Wenn es nicht aufgeht, ein größeres Modell fragen** nennt ein größeres Modell, auf diesem Computer oder dem KI-Server installiert (etwa `qwen3.5:9b`). Nur ein Kassenbon, dessen Zeilen nach allem anderen immer noch nicht aufgehen, geht dorthin, es kostet also nur dann Zeit. Sein Ergebnis wird nur behalten, wenn der Kassenbon dann aufgeht; die Prüfung sagt, welches Modell gelesen hat, oder dass es das auch nicht beheben konnte. Leer bleibt es aus.

### Aus euren Kassenbons gelernt (optional)

Das Foto liest weiterhin das KI-Modell; danach lernen zwei kleine Helfer aus euren gespeicherten Kassenbons, auf diesem Computer, ohne KI, und schauen nur auf den gedruckten Text jeder Zeile. **Gelernter Produkt-Abgleich** schlägt für eine Kassenbon-Zeile, die etwas anders gedruckt ist als bisher („BIO VOLLM. 1,5% 1L“ ist eure „Bio-Vollmilch“), das Produkt als ersten Vorschlag vor, mit Grund: „Wahrscheinlich Bio-Vollmilch: aus 6 früheren Kassenbons von REWE“. Du tippst ihn trotzdem an. **Gelernte Kategorien** sortiert die Zeilen, die eure Kassenbons schon klären, so wird die KI zu weniger Zeilen gefragt oder gar nicht. Das Flaschenpfand wird weiter an seinen Wörtern erkannt.

Beide sind aus, bis ein Admin sie unter **Mehr → Einstellungen → KI-Modell → Erweiterte Einstellungen → Aus euren Kassenbons gelernt** einschaltet. Tippe zuerst auf **An unseren Bons testen**: Es lernt aus euren älteren Kassenbon-Zeilen, prüft an dem neuesten Fünftel und zeigt, wie viele jede Art richtig hatte und wie viele sie trotz hoher Sicherheit falsch hatte. Schalte einen Helfer ein, wenn er besser ist als der heutige Abgleich.

Woraus Yusri lernt, kurz: nur aus dem, was ihr bestätigt habt (gespeicherte Kassenbons, Vorrat, Mindesthaltbarkeitsdaten), nie aus Fotos, die gelesen und verworfen werden. Es lernt auf diesem Computer, und nichts davon verlässt euer Zuhause. Die Einzelheiten stehen (auf Englisch) in [How Yusri learns](../LEARNING.md).

### Welches Modell, und ein eigenes Feintuning (optional)

Frag **Welches Modell bist du?** oder **Wo läuft die KI?**, und Yusri nennt das Modell und den Computer, auf dem es läuft, direkt aus den Einstellungen dieser Seite.

Yusri trainiert selbst nie ein KI-Modell. Wenn dasselbe offene Modell die eigenen Worte oder Kassenbons eurer Familie lernen soll, kannst du das von Hand zu Hause machen: Frag Yusri **Wie mache ich ein Feintuning mit unseren Daten?**, oder folge [Fine-tuning by hand](../FINE_TUNING.md), mit jedem Schritt für Mac, Linux oder Windows.

### Trainingsdaten (optional)

**Aus, bis ein Admin es einschaltet.** Die meisten Familien brauchen das nie; bleibt es aus, ändert sich nichts. Es
ist für eine Familie, die später ihr eigenes Modell feintunen will. Öffne **Mehr → Einstellungen → Daten und Backup → Trainingsdaten**.
Jede Karte sagt eine kurze Zeile; ihr **ⓘ** neben dem Titel erklärt den Rest:

- **Trainingsdaten sammeln** → **Einschalten**. Frag Yusri zeigt dann **✓** und **✗** unter jeder Antwort. Tippe ✓,
  wenn Yusri dich verstanden hat. Tippe ✗, wähle aus der kurzen Liste, was du gemeint hast, und dann **Speichern**
  (oder *Unsicher*). Das ist alles: An euren Daten ändert sich nichts. Nur eigene Fragen von Erwachsenen werden
  behalten; **die Fragen eines Kindes werden nie gesammelt**.
- **Kassenbon-Fotos fürs Training behalten** → **Einschalten** (eine eigene Wahl, mit Rückfrage). Ab dann behält jeder
  Kassenbon, den du **bestätigst**, sein Foto mit dem Gespeicherten: Laden, Datum, Summe und Artikel. Ein verworfener
  Scan wird nie behalten, PDFs und Scans eines Kindes auch nicht.
- **Bisher gesammelt** zählt die geprüften Fragen (etwa 200 lohnen sich fürs Training) und die Kassenbons mit Foto
  (100 bis 200) und zeigt, wie viel Platz sie belegen. **Alles Gesammelte löschen** entfernt nach einer Rückfrage
  jedes ✓ / ✗ und jedes behaltene Foto. Deine Fragen und Kassenbons selbst bleiben.

**Was privat bleibt.** Alles bleibt auf Yusris Computer, im Datenordner (`training/receipts`). Behaltene Fotos sind
**nie** in Backups, der Umzugsdatei, CSV-Exporten oder einem Upload, und Yusri sendet sie nirgendwohin.
Kassenbon-Fotos können Kartenziffern, eine Kundennummer oder eure Adresse zeigen: Behandle den Ordner wie die Fotos
auf deinem Handy. Weil sie nicht im Backup sind, bleiben sie beim Umziehen mit dem Zuhause zurück:
Kopiere den Ordner `training` selbst, wenn du sie dort haben willst. Die ✓ / ✗ sind in der Datenbank und ziehen mit
der Sicherung um. Wenn es genug ist, zeigt [Fine-tuning by hand](../FINE_TUNING.md), wie du es aus einer Kopie
exportierst und trainierst, und wie jemand **ein Kassenbon-Modell für sein Land** sicher teilen kann.

### Ein KI-Server im Netzwerk (optional)

Yusri und seine KI laufen auf einem Computer, und mehr braucht eine Familie nicht. Auf einem Computer ohne Grafikchip
dauert ein Kassenbon aber Minuten (etwa 6 auf einem Laptop mit 8 GB). Wenn du ein stärkeres Gerät hast, das immer
läuft, etwa einen Server, einen PC mit Grafikkarte oder einen Mac, kann es die KI-Arbeit übernehmen: Yusri bleibt, wo
es ist, und nur das Lesen von Kassenbons, Heften und getippten Fragen geht an den KI-Server. Der braucht nur Ollama.

**Den KI-Server einrichten**

Öffne in Yusri **Mehr → Einstellungen → KI-Modell → KI-Server einrichten** und wähle das System des KI-Servers. Mit Yusri unter
`192.168.1.5` als Beispiel zeigt die Seite:

1. **Ollama auf dem KI-Server installieren.** Auf einem Mac oder unter Windows lade es von
   [ollama.com/download](https://ollama.com/download) und öffne es einmal. Unter Linux erledigt das der nächste Schritt.
2. **Einrichtung auf dem KI-Server starten.** Öffne dort das Terminal (auf dem Mac: Cmd+Leertaste, Terminal eingeben),
   füge die eine Zeile von der Seite ein und drücke Enter. Die Zeile holt das Einrichtungsskript direkt von Yusri, du
   musst also nichts von Hand kopieren:

   ```bash
   curl -fsSL http://192.168.1.5:8080/api/ai-server/script.sh | sh -s -- 192.168.1.5
   ```

   Unter Windows ist es eine PowerShell-Zeile, als Administrator. Das Skript fragt vor jedem Schritt: Ollama im Netzwerk
   lauschen lassen (auf dem Mac startet es Ollama dafür neu), nur Yusris Computer durch die Firewall lassen und das
   Modell laden, falls es noch fehlt. Es lehnt eine Adresse ab, die nicht in einem Heimnetz liegt, merkt sich, was
   vorher eingestellt war, und zeigt am Ende **die eigene Adresse des KI-Servers**. **Skript herunterladen** auf der
   Seite holt dieselbe Datei.
3. **Yusri damit verbinden.** Tippe auf **KI-Server suchen**: Yusri klopft einmal an Ollamas Port bei jeder Adresse in
   eurem Heimnetz, nur wenn du darauf tippst, und listet, was antwortet. Yusri liest, wie groß euer Netz wirklich ist,
   und sucht so ein `/22` vom Mesh-Router ganz ab; ist euer Netz zu groß, um Adresse für Adresse anzuklopfen, sucht
   Yusri den Teil um diesen Computer und sagt das, und du gibst die Adresse selbst ein. Tippe auf einen, um ihn zu
   prüfen. Oder gib die
   Adresse ein, die das Skript gezeigt hat, und tippe auf **Prüfen**. Adresse vergessen? Auf dem Mac:
   Systemeinstellungen → WLAN → Details. Unter Linux: `hostname -I`. Unter Windows: `ipconfig`, die IPv4-Adresse.
4. **Wieder abschalten.** Tippe auf der Seite KI-Modell auf **Dieser Computer** und füge dann die Zeile unter
   **Wieder abschalten** auf dem KI-Server ein (`… | sh -s -- --off`, unter Windows `-Off`). Ollama lauscht wieder nur
   auf diesem Gerät, die Firewall-Regel verschwindet, und ein früheres `OLLAMA_HOST` kommt zurück, außer es war schon für das ganze Netz offen: dann wird es entfernt.

Yusri installiert nie selbst etwas auf einem anderen Computer: Du fügst die Zeile ein, und das Skript fragt vorher.

**Stattdessen von Hand** (auf derselben Seite eingeklappt), mit Yusri unter `192.168.1.5`:

| Schritt | macOS | Linux | Windows |
|---|---|---|---|
| Ollama installieren | [ollama.com/download](https://ollama.com/download), einmal öffnen | `curl -fsSL https://ollama.com/install.sh \| sh` | [ollama.com/download](https://ollama.com/download) |
| Im Netzwerk lauschen | Die App-Einstellung **Expose Ollama to the network** oder `launchctl setenv OLLAMA_HOST 0.0.0.0:11434`, dann Ollama beenden und öffnen | Eine Einstellungsdatei für den Dienst `ollama` (`systemctl edit ollama`, `Environment="OLLAMA_HOST=0.0.0.0:11434"`), dann neu starten | `[Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:11434", "User")`, dann Ollama beenden und öffnen |
| Nur Yusris Computer herein | Eine Paketfilter-Regel für Port 11434 (die macOS-Firewall selbst kennt nur Apps) | `sudo ufw allow from 192.168.1.5 to any port 11434 proto tcp` | `New-NetFirewallRule ... -LocalPort 11434 -RemoteAddress 192.168.1.5 -Action Allow` (als Administrator) |
| Ein Modell | `ollama pull qwen3.5:4b` | `ollama pull qwen3.5:4b` | `ollama pull qwen3.5:4b` |

Ollama hat kein Passwort: Jeder im Netz, der Port 11434 erreicht, kann es benutzen. Deshalb ist der Firewall-Schritt
wichtig. Auf einem Mac gelten die Lausch-Einstellung und die Firewall-Regel bis zum Neustart; füge die Zeile danach
erneut ein oder nutze die App-Einstellung **Expose Ollama to the network**, die bleibt.

**In Yusri wählen:** Ein Admin öffnet **Mehr → Einstellungen → KI-Modell → Wo die KI läuft**, tippt auf **KI-Server im Netzwerk**,
gibt die Adresse ein und tippt auf **Prüfen**. Yusri probiert sie zuerst und speichert sie erst, wenn der Server
antwortet; antwortet er nicht, ändert sich nichts, und die Seite sagt das. Nur Adressen im Heimnetz sind erlaubt, etwa
`192.168.1.20`, `10.0.0.5`, ein Name mit `.local` am Ende oder der Name, den der Router einem Gerät gibt; eine Adresse
im Internet wird abgelehnt, damit ein Tippfehler keine Familiendaten aus dem Haus schicken kann.

- **Das Modell dort** richtet sich danach, was auf dem Server installiert ist: das beste getestete, das er hat, etwa
  `qwen3.5:4b`, auch wenn dieser Computer für sich ein kleineres nutzt. Dieser Computer behält sein eigenes Modell als
  Ersatz.
- **Prüfen** zeigt, ob er antwortet, seine Ollama-Version, wie viele Modelle er hat, ob das Modell Bilder liest, und
  einen kurzen Geschwindigkeitstest von höchstens 10 Sekunden. Yusri prüft ihn außerdem jede Minute selbst.
- **Modelle auf** schaltet die Modellliste zwischen diesem Computer und dem Server um: Modelle dort installieren,
  wählen, freigeben und entfernen wie hier. Den Arbeitsspeicher dort kennt Yusri nicht, Modelle dort zeigen also
  „Speicher dort unbekannt“.
- **Wenn er nicht antwortet** (aus, im Ruhezustand, Netz weg), übernimmt das Modell dieses Computers, und der
  Bildschirm sagt „Der KI-Server hat nicht geantwortet, also liest dieser Computer, langsamer“. Sobald er wieder
  antwortet, wird er wieder benutzt. Hat auch dieser Computer kein Modell, funktioniert jeder Bildschirm ohne KI weiter.
- **Wenn das gewählte Modell dort nicht installiert ist**, sagt Yusri das, statt still ein anderes Modell zu nehmen.
- **Letzte Antwort** zeigt, welches Gerät und welches Modell den letzten Kassenbon oder die letzte Frage beantwortet
  haben, damit du sie vergleichen kannst.

**Datenschutz:** Fotos von Kassenbons und Heften und getippte Fragen gehen dann unverschlüsselt durch dein Heimnetz,
weil Ollama einfaches HTTP spricht. Nutze das nur in einem Netz, dem du vertraust. Nichts geht ins Internet.

## Backups, und mit dem Zuhause umziehen

Deine Daten liegen auf diesem Computer, bewahre also eine aktuelle Kopie woanders auf.

### Wie viel Platz Yusri belegt, und wo

**Mehr → Einstellungen → Daten und Backup → Speicher** (Admins) zeigt, wie viel Yusri auf diesem Computer belegt: eure Daten (die Datenbank), die Backups, die Kopien vor Updates und andere Dateien, und wie viel auf der Festplatte noch frei ist. Das **ⓘ** der Seite zeigt, wo jeder Teil liegt, mit dem ganzen Pfad und einer Taste zum Kopieren. Die Pfade kommen aus der laufenden App und stimmen so auf jedem Computer; in Docker nennt es den Ordner auf dem Server (und `/data` in Docker). KI-Modelle hält Ollama, nicht dieser Ordner. Du kannst auch Yusri fragen: „Wie viel Speicher braucht Yusri?" oder „Wo liegen die Backups?" Ist die Festplatte voll, sagt das jedes Speichern, und nichts Getipptes geht verloren: Schaffe Platz auf dem Computer und speichere noch einmal.

### Backups, die Yusri selbst erstellt

- **Jeden Tag:** Wenn jemand Yusri an einem neuen Tag zum ersten Mal öffnet, erstellt es das Backup des Tages. Es behält die letzten 10 Backups, deine und die täglichen zusammen; ein Admin kann stattdessen 3, 5, 20 oder 30 unter **Mehr → Einstellungen → Daten und Backup → Speicher → Backups behalten** wählen (weniger löscht die ältesten sofort, nach einer Rückfrage). **Mehr → Einstellungen → Daten und Backup** zeigt, wann das letzte automatische erstellt wurde.
- **Vor einem Update, das es braucht:** Wenn eine neue Version ändert, wie die Daten gespeichert sind, sichert Yusri zuerst `before-migration-v<alt>-to-v<neu>-<Zeit>.db` in `data/backups`. Diese werden nie von selbst gelöscht. Andere Updates machen keins, tippe also vor dem Update selbst auf **Backup erstellen**. Wenn ein Update gut lief, behält **Speicher → Backups aufräumen** nur das neueste Backup und die neueste Kopie vor einem Update und löscht die älteren (es sagt vorher, wie viele und wie viel Platz; eure Daten und die zweite Kopie bleiben).
- **Eine zweite Kopie:** All das liegt auf derselben Festplatte wie deine Daten, eine kaputte Festplatte nimmt also beides mit. Unter **Mehr → Einstellungen → Daten und Backup → Zweite Kopie** kann ein Admin einen Ordner eintragen: einen USB-Stick (etwa `/media/usb` unter Linux, `/Volumes/USB` auf dem Mac, `E:\` unter Windows), eine zweite Festplatte oder einen Ordner, den ein anderer Computer synchronisiert. Jedes Backup wird dann auch dorthin kopiert, so viele wie unter Backups behalten. Die Seite zeigt die letzte Kopie oder warum sie fehlschlug, etwa wenn das Laufwerk nicht eingesteckt ist. Der Ordner muss schon existieren; Yusri legt ihn nie an, damit ein fehlender USB-Stick nicht stattdessen die eigene Festplatte füllt.

**Eine wöchentliche Kopie auf einem anderen Computer:** Gib auf diesem Computer einen Ordner frei oder synchronisiere ihn (ein Netzwerkordner, Syncthing oder ein Cloud-Ordner, den dieser Computer synchronisiert) und wähle ihn als zweite Kopie. Oder tippe einmal pro Woche im Browser dieses Computers auf **Letztes Backup herunterladen** und bewahre die Datei auf.

**Aus einem Backup wiederherstellen:** Beende Yusri, lege die Backup-Datei in den Ordner `data`, benannt als `household.db` (sie ersetzt die alte; lösche daneben liegende `household.db-wal` und `household.db-shm`), und starte Yusri wieder. Eine Datei aus dem Ordner der zweiten Kopie oder eine `before-migration-*`-Datei funktioniert genauso.

### Den ganzen Haushalt umziehen

1. Unter **Mehr → Einstellungen → Daten und Backup → Mit dem Zuhause umziehen** tippt ein Admin auf **Umzugs-Backup erstellen**.
   Es lädt eine Datei mit allem herunter.
2. [Installiere Yusri](#yusri-installieren) auf dem neuen Computer und starte es (mit dem Startskript oder Docker).
3. Tippe dort auf der ersten Seite auf **Mit einem Backup beginnen** und wähle diese Datei. Ein Backup von
   den iPhones der Familie geht auch. Wurde es dort mit einem Passwort gesperrt (eine `.yusribox`-Datei), fragt Yusri
   danach; ohne das Passwort kann niemand die Datei öffnen. Von Hand in den Ordner `data` legen lässt sie sich nicht. Das geht nur, solange der
   neue Haushalt noch leer ist, damit nichts verloren geht, was dort eingetippt wurde. Ein älteres Backup wird von
   selbst auf die neue Version gebracht. Land, Hauptsprache, zweite Sprache und Geld kommen genau so zurück, wie sie
   waren, und bleiben festgelegt: für andere beginne einen neuen Haushalt. Dasselbe gilt für einen Haushalt, der in der
   Handy-App begann und auf den Computer umzieht, und umgekehrt.
4. Alles ist zurück, denn das Backup ist die ganze Datenbank: Vorrat, Produkte und Namen, Kassenbons und Ausgaben, die Einkaufsliste, Kalender und Aufgaben, Routinen und ihre Haken, die Listen der Kinder, die Müllabfuhr-Termine und ihre Erinnerungen, die Personen und alle Einstellungen der Familie.

Ein Backup reicht: Du musst nichts Seite für Seite sichern. Nicht darin ist:

- **Was jedes Gerät selbst wählt:** Wer angemeldet ist und der Foto-Bildschirmschoner liegen auf jedem Handy oder Browser. Stell sie dort einmal neu ein. Sprache, Aussehen, Menüleiste und Startseiten-Karten gehören zur Person und kommen mit.
- **Die neue Adresse:** Der neue Computer zeigt beim Start seine eigene Adresse. Öffne diese auf den Handys.
- **Das KI-Modell:** Das Startskript lädt es auf dem neuen Computer neu herunter, etwa 3 GB.
- **Kassenbon-Fotos fürs Training** (nur wenn ein Admin das eingeschaltet hat, siehe [Trainingsdaten](#trainingsdaten-optional)):
  Kein Backup enthält sie. Kopiere den Ordner `training` aus Yusris Datenordner selbst in den Datenordner des neuen
  Computers; **Mehr → Einstellungen → Daten und Backup → ⓘ** zeigt, wo er liegt, und die Umzugskarte erinnert dich daran, wenn es
  welche gibt. Die ✓ und ✗ sind in der Datenbank und ziehen mit dem Backup um.

**Nie zwei laufende Kopien:** Nach dem Umzugs-Backup (auch nach einem, das lange vor einem Update entstand) sagt der alte Computer bei jedem Öffnen „Die Familie ist
umgezogen“, und man kann ihn nur noch lesen: Jede Änderung wird abgelehnt. Ein verlorenes Handy lässt sich dort trotzdem abmelden und eine PIN ändern. Nur einem Admin wird **Diesen weiter
nutzen** angeboten, mit dem Hinweis, dass die zwei Kopien ab dann auseinanderlaufen; nutze es nur, wenn der Umzug
schiefgegangen ist. Um den Umzug zu prüfen, vergleiche die Zahlen (Personen,
Produkte, Kassenbons, Aufgaben, Routinen-Haken, Zeilen der Kinder, Abfuhrtermine) des Backups und des neuen Computers:
`.venv/bin/python proof/compare_db.py <Backup>.db http://<neuer Computer>:8080`. Jede Zeile sollte `same` sagen.

Von Hand umziehen geht weiterhin: Lege das Backup vor dem ersten Start in den Ordner `data` des neuen Computers,
benannt als `household.db`.

Der Ordner `backups` enthält nur ältere Kopien (nimm ihn mit, wenn du sie behalten willst), und `exports` wird beim Start neu geschrieben, beide musst du also nicht mitnehmen.

Hast du nur eine Routinen-Datei, nimm stattdessen **Routinen-Datei wiederherstellen**.

## Wenn etwas nicht klappt

| Problem | Versuche |
|---|---|
| Das Handy öffnet die Seite nicht | Prüfe, ob es im selben WLAN ist und Yusri auf dem Computer läuft. Erlaube eingehende Verbindungen, wenn danach gefragt wird. Wähle unter Windows private Netzwerke. Unter Linux muss eventuell Port 8080 in der Firewall geöffnet werden |
| Die Seite zeigt nur `unknown_host` | Yusri antwortet nur auf Adressen zu Hause, damit keine andere Website es über einen eigenen Namen erreicht. Öffne die Adresse bei **On phones and tablets** (Zahlen), `localhost` auf dem Computer selbst, den Namen des Computers oder einen Namen mit `.local` am Ende. Für einen anderen Namen, etwa einen vom Router (`laptop.fritz.box`), starte Yusri mit `HOUSEHOLD_HOSTS=laptop.fritz.box ./start.sh` (unter Windows erst `set HOUSEHOLD_HOSTS=laptop.fritz.box`, dann `start.bat`); mehrere Namen trennst du mit Kommas, und `*.fritz.box` erlaubt jeden Namen mit diesem Ende |
| „KI-Modell ist aus“ erscheint beim Tippen auf Foto, Hochladen oder eine andere Taste, die mit der KI liest, oder bei einer Frage an Yusri, die sie braucht (deine Worte bleiben im Feld) | Öffne die Ollama-App oder starte das Startskript neu. Alles andere funktioniert weiter, auch Fragen zu Yusri selbst |
| Das Startskript meldet, dass etwas fehlt | Installiere, was es nennt, öffne ein neues Fenster und starte es erneut |
| Zeilen fehlen | Mach ein schärferes, glattes Foto oder ergänze sie von Hand |
| Die Kamera öffnet sich nicht | Öffne am iPhone die **Einstellungen**, suche deinen Browser (zum Beispiel **Safari**) und schalte **Kamera** ein. Öffne auf Android **Einstellungen → Apps**, wähle deinen Browser, dann **Berechtigungen → Kamera**. Oder tippe auf **Foto**, um ein gespeichertes Foto zu nutzen. Am Handy über einfaches HTTP gibt es kein Live-Bild: Die Kamera-App öffnet sich und macht ein Foto. Live-Scannen geht am Computer, auf dem Yusri läuft, unter `localhost:8080`, und auf Handys über [HTTPS](#https-optional) |
| „Kein Barcode gefunden“ | Geh näher ran, sorge für mehr Licht oder tippe die Nummer ein |

Beim vollständigen Löschen eines Kindes werden auch seine Belohnungen, eingelösten Belohnungen und verdienten Sterne gelöscht, einschließlich früherer Sterne bei inzwischen anders zugeordneten Routinen. Die Bestätigung zählt Belohnungen und Einlösungen. Ältere Backups behalten ihre Kopien.

Kinder sehen in Vorrat und Einkaufsliste keine Preisschätzungen und ändern keine früheren Zugänge. Ihre Bedienelemente folgen der erlaubten Stufe.


## Foto-Bildschirmschoner

Öffne als Admin **Mehr → Einstellungen → Foto-Bildschirmschoner**. **Fotos hochladen** wählt mehrere Fotos vom Handy oder Computer, **Neues Album** erstellt ein Album. Die Fotos bleiben auf deinem Yusri-Server und werden nie für KI-Training verwendet.

Wähle ein Album über dem Raster; **Album ⋯** benennt es um oder löscht es, wobei seine Fotos erhalten bleiben. Wähle Fotos aus: die Auswahlleiste erscheint mit **Ausgewählte zum Album**, **Mehr ⋯** und **Auswahl aufheben**. Unter Mehr zeigst/versteckst du Fotos, entfernst sie aus dem aktuellen Album oder löschst sie nach Bestätigung. **Alle Fotos löschen** steht direkt in der Werkzeugleiste und verlangt Bestätigung.

**Filter** sortiert nach Name, neuesten Fotos oder manuell. **Reihenfolge ändern** zeigt Ziehgriffe und **Nach oben/unten** für Handy und Tastatur; **Sortieren beenden** blendet sie aus.

Klappe **Anzeige einstellen und Vorschau** auf, um dieses Gerät zu aktivieren, Zeiten, Alben und Zufallsfolge zu wählen. Die Vorschau startet sofort. Automatisch startet die Anzeige beim ruhenden Kalender eines angemeldeten Erwachsenen. Berühren oder eine Taste beendet sie. Das Gerät bestimmt den Bildschirmruhezustand. Fotos sind in Backups enthalten; ältere Backups können gelöschte Fotos behalten. Unter **Speicher und Datenschutz** stehen Grenzen und Details.


## Popups schließen

Klicke oder tippe außerhalb eines Popups, um es am Computer, Tablet oder Handy zu schließen. Escape und Abbrechen funktionieren weiterhin. Hast du etwas eingegeben oder geändert, fragt Yusri zuerst, ob du ohne Speichern verlassen willst: **Weiter bearbeiten** oder **Verwerfen**. Das gilt auch für den Zurück-Pfeil, das Menü und die Zurück-Taste des Browsers auf einer Seite mit einem Formular. Eine unbestätigte Aktion wird abgebrochen, eine Löschung so nie bestätigt. Kann eine Seite nicht geladen werden, sagt sie warum und bietet **Erneut versuchen** an. Bereits gespeicherte Einstellungen oder abgeschickte Aktionen werden nicht rückgängig gemacht. Der erste Tipp schließt das Popup; tippe erneut, um eine Registerkarte oder Schaltfläche darunter zu benutzen.

Wähle am Computer den Pfeil unten in der Seitenleiste, um zwischen Beschriftungen und Symbolen zu wechseln. Die Einstellung bleibt auf diesem Gerät gespeichert.

In der Kalenderansicht Woche oder Monat findest du die Vollbild-Schaltfläche neben der Ansichtsauswahl. Tippe auf einen Eintrag, um ihn zu öffnen. Auf dem Handy steht Hinzufügen neben den Kontosymbolen.
