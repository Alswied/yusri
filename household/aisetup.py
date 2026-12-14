# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The steps for setting up an AI server, per system, with this computer's address filled in (AI4).

Yusri never installs anything on another computer. It serves the setup scripts (`scripts/ai-server.sh` for macOS and
Linux, `scripts/ai-server.ps1` for Windows) so the AI server needs only one line pasted into its terminal; the script
asks before each step, shows the AI server's own address at the end, and the same line with --off undoes it all. The
steps by hand stay listed for anyone who prefers them.
"""

from pathlib import Path

from . import hosts, models

SYSTEMS = ("macos", "linux", "windows")
PORT = 11434
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

TEXT = {
    "en": {
        "install_title": "Install Ollama on the AI server",
        "install_mac": "Download Ollama from ollama.com/download on the AI server, open it once and let it run in the menu bar.",
        "install_linux": "Nothing to do: the setup line below installs Ollama if it is missing.",
        "install_windows": "Download Ollama from ollama.com/download on the AI server, install it and let it run in the tray.",
        "run_title": "Run the setup on the AI server",
        "run_mac": "On the AI server, open Terminal (press Cmd+Space, type Terminal), paste this line and press Enter. It asks before each step, may ask for the Mac's password, and shows the AI server's address at the end.",
        "run_linux": "On the AI server, open a terminal, paste this line and press Enter. It asks before each step, may ask for your password, and shows the AI server's address at the end.",
        "run_windows": "On the AI server, open PowerShell as administrator (right-click Start, Terminal (Admin)), paste this line and press Enter. It asks before each step and shows the AI server's address at the end.",
        "connect_title": "Connect Yusri to it",
        "connect_text": "On this page tap Find AI servers, or type the address the setup showed and tap Check. It is saved once it answers.",
        "where_mac": "Lost the address? On the AI server: System Settings, Wi-Fi, Details, IP address.",
        "where_linux": "Lost the address? On the AI server run: hostname -I (the first number).",
        "where_windows": "Lost the address? On the AI server run ipconfig and take the IPv4 address.",
        "off_title": "Switch it off again",
        "off_text": "On this page tap This computer. Then paste this line on the AI server: it removes the network setting and the firewall rule and puts back what was there before.",
        "listen_title": "Let it listen on the network",
        "listen_mac": "In the Ollama app, turn on Expose Ollama to the network, then quit and open Ollama again. If your version has no such setting, run this in Terminal and then quit and open Ollama again (it lasts until the Mac restarts).",
        "listen_linux": "This adds a small setting for the Ollama service and restarts it.",
        "listen_windows": "Run this in PowerShell, then quit Ollama in the tray and open it again.",
        "firewall_title": "Let only Yusri's computer in",
        "firewall_mac": "Ollama has no password. The macOS firewall allows or blocks apps, not addresses, so this rule lets only Yusri's computer ({yusri}) reach port {port}. It lasts until the Mac restarts; the setup line can set it again.",
        "firewall_linux": "Ollama has no password, so only Yusri's computer ({yusri}) may reach port {port}. If ufw isn't on yet, turn it on with sudo ufw enable after allowing ssh if you use it.",
        "firewall_windows": "Ollama has no password, so only Yusri's computer ({yusri}) may reach port {port}. Run this in PowerShell as administrator. If Windows asks whether Ollama may use the network, choose Cancel: this rule already lets Yusri in.",
        "model_title": "Download a model",
        "model_text": "{model} is the best tested model. The AI server's own memory decides what fits there.",
    },
    "de": {
        "install_title": "Ollama auf dem KI-Server installieren",
        "install_mac": "Lade Ollama auf dem KI-Server von ollama.com/download, öffne es einmal und lass es in der Menüleiste laufen.",
        "install_linux": "Nichts zu tun: Die Zeile unten installiert Ollama, falls es fehlt.",
        "install_windows": "Lade Ollama auf dem KI-Server von ollama.com/download, installiere es und lass es im Infobereich laufen.",
        "run_title": "Einrichtung auf dem KI-Server starten",
        "run_mac": "Öffne auf dem KI-Server das Terminal (Cmd+Leertaste, Terminal eingeben), füge diese Zeile ein und drücke Enter. Sie fragt vor jedem Schritt, fragt eventuell nach dem Passwort des Mac und zeigt am Ende die Adresse des KI-Servers.",
        "run_linux": "Öffne auf dem KI-Server ein Terminal, füge diese Zeile ein und drücke Enter. Sie fragt vor jedem Schritt, fragt eventuell nach deinem Passwort und zeigt am Ende die Adresse des KI-Servers.",
        "run_windows": "Öffne auf dem KI-Server PowerShell als Administrator (Rechtsklick auf Start, Terminal (Administrator)), füge diese Zeile ein und drücke Enter. Sie fragt vor jedem Schritt und zeigt am Ende die Adresse des KI-Servers.",
        "connect_title": "Yusri damit verbinden",
        "connect_text": "Tippe auf dieser Seite auf KI-Server suchen, oder gib die Adresse ein, die die Einrichtung gezeigt hat, und tippe auf Prüfen. Sie wird gespeichert, sobald er antwortet.",
        "where_mac": "Adresse vergessen? Auf dem KI-Server: Systemeinstellungen, WLAN, Details, IP-Adresse.",
        "where_linux": "Adresse vergessen? Führe auf dem KI-Server hostname -I aus (die erste Zahl).",
        "where_windows": "Adresse vergessen? Führe auf dem KI-Server ipconfig aus und nimm die IPv4-Adresse.",
        "off_title": "Wieder abschalten",
        "off_text": "Tippe auf dieser Seite auf Dieser Computer. Füge dann diese Zeile auf dem KI-Server ein: Sie entfernt die Netzwerk-Einstellung und die Firewall-Regel und stellt den vorherigen Zustand wieder her.",
        "listen_title": "Im Netzwerk lauschen lassen",
        "listen_mac": "Schalte in der Ollama-App „Expose Ollama to the network“ ein, beende Ollama und öffne es wieder. Hat deine Version diese Einstellung nicht, führe das im Terminal aus und beende und öffne Ollama danach wieder (gilt bis zum Neustart des Mac).",
        "listen_linux": "Das legt eine kleine Einstellung für den Ollama-Dienst an und startet ihn neu.",
        "listen_windows": "Führe das in PowerShell aus, beende Ollama im Infobereich und öffne es wieder.",
        "firewall_title": "Nur Yusris Computer hereinlassen",
        "firewall_mac": "Ollama hat kein Passwort. Die macOS-Firewall erlaubt oder sperrt Apps, keine Adressen, deshalb lässt diese Regel nur Yusris Computer ({yusri}) an Port {port}. Sie gilt bis zum Neustart des Mac; die Einrichtungszeile kann sie wieder setzen.",
        "firewall_linux": "Ollama hat kein Passwort, deshalb darf nur Yusris Computer ({yusri}) an Port {port}. Ist ufw noch aus, schalte es mit sudo ufw enable ein, nachdem du ssh erlaubt hast, falls du es nutzt.",
        "firewall_windows": "Ollama hat kein Passwort, deshalb darf nur Yusris Computer ({yusri}) an Port {port}. Führe das in PowerShell als Administrator aus. Fragt Windows, ob Ollama das Netzwerk nutzen darf, wähle Abbrechen: Diese Regel lässt Yusri schon herein.",
        "model_title": "Ein Modell laden",
        "model_text": "{model} ist das beste getestete Modell. Was dort passt, entscheidet der Arbeitsspeicher des KI-Servers.",
    },
}


def script_url(system: str, base: str) -> str:
    """Where the AI server fetches the setup script from Yusri, on the home network."""
    return f"{base}/api/ai-server/script.{'ps1' if system == 'windows' else 'sh'}"


def one_line(system: str, yusri: str, base: str, off: bool = False) -> str:
    """The single line to paste on the AI server: fetch the script from Yusri and run it (or, with off, undo it)."""
    url = script_url(system, base)
    if system == "windows":
        arg = "-Off" if off else yusri
        return (f'irm {url} -OutFile "$env:TEMP\\ai-server.ps1"; '
                f'powershell -ExecutionPolicy Bypass -File "$env:TEMP\\ai-server.ps1" {arg}')
    return f"curl -fsSL {url} | sh -s -- {'--off' if off else yusri}"


def commands(system: str, yusri: str, model: str) -> dict:
    """The commands for doing it by hand, per step. `yusri` is this computer's address on the home network."""
    if system == "macos":
        return {
            "listen": "launchctl setenv OLLAMA_HOST 0.0.0.0:11434",
            "firewall": (f'printf "pass in quick proto tcp from {yusri} to any port {PORT}\\n'
                         f'block in quick proto tcp from ! 127.0.0.1 to any port {PORT}\\n" '
                         f"| sudo pfctl -a com.apple/yusri -f - && sudo pfctl -E"),
            "model": f"ollama pull {model}",
        }
    if system == "linux":
        return {
            "install": "curl -fsSL https://ollama.com/install.sh | sh",
            "listen": ("sudo mkdir -p /etc/systemd/system/ollama.service.d && printf '[Service]\\nEnvironment=\"OLLAMA_HOST=0.0.0.0:11434\"\\n' "
                       "| sudo tee /etc/systemd/system/ollama.service.d/yusri.conf && sudo systemctl daemon-reload && sudo systemctl restart ollama"),
            "firewall": f"sudo ufw allow from {yusri} to any port {PORT} proto tcp",
            "model": f"ollama pull {model}",
        }
    return {
        "listen": '[Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:11434", "User")',
        "firewall": (f'New-NetFirewallRule -DisplayName "Ollama for Yusri" -Direction Inbound -Protocol TCP '
                     f"-LocalPort {PORT} -RemoteAddress {yusri} -Action Allow"),
        "model": f"ollama pull {model}",
    }


def steps(system: str, yusri: str, lang: str = "en", model: str | None = None, base: str | None = None) -> dict:
    """The short way (install, one line, connect, off) and the steps by hand, each as a title, a plain sentence and,
    where there is one, a command with the addresses filled in. `base` is how the AI server reaches Yusri."""
    if system not in SYSTEMS:
        raise ValueError("bad_system")
    if not hosts.is_home_address(yusri):
        raise ValueError("not_home")  # a server must only ever let a home address in
    text, model = TEXT["de" if lang == "de" else "en"], model or models.PICK_ORDER[0]
    base = base or f"http://{yusri}:8080"
    cmd = commands(system, yusri, model)
    short = {"macos": "mac", "linux": "linux", "windows": "windows"}[system]
    fill = {"yusri": yusri, "port": PORT, "model": model}
    return {
        "script": script_url(system, base),
        "steps": [
            {"key": "install", "title": text["install_title"], "text": text["install_" + short], "command": None},
            {"key": "run", "title": text["run_title"], "text": text["run_" + short], "command": one_line(system, yusri, base)},
            {"key": "connect", "title": text["connect_title"], "text": text["connect_text"] + " " + text["where_" + short], "command": None},
            {"key": "off", "title": text["off_title"], "text": text["off_text"], "command": one_line(system, yusri, base, off=True)},
        ],
        "manual": [
            *([{"key": "install", "title": text["install_title"], "text": "", "command": cmd["install"]}] if "install" in cmd else []),
            {"key": "listen", "title": text["listen_title"], "text": text["listen_" + short], "command": cmd["listen"]},
            {"key": "firewall", "title": text["firewall_title"], "text": text["firewall_" + short].format(**fill), "command": cmd["firewall"]},
            {"key": "model", "title": text["model_title"], "text": text["model_text"].format(**fill), "command": cmd["model"]},
        ],
    }
