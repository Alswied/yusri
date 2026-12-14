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
    "fr": {
        "install_title": "Installer Ollama sur le serveur IA",
        "install_mac": "Téléchargez Ollama depuis ollama.com/download sur le serveur IA, ouvrez-le une fois et laissez-le dans la barre des menus.",
        "install_linux": "Rien à faire : la ligne d’installation ci-dessous installe Ollama s’il manque.",
        "install_windows": "Téléchargez Ollama depuis ollama.com/download sur le serveur IA, installez-le et laissez-le dans la zone de notification.",
        "run_title": "Lancer l’installation sur le serveur IA",
        "run_mac": "Sur le serveur IA, ouvrez le Terminal (Cmd+Espace, tapez Terminal), collez cette ligne et appuyez sur Entrée. Elle demande avant chaque étape, peut demander le mot de passe du Mac et affiche à la fin l’adresse du serveur IA.",
        "run_linux": "Sur le serveur IA, ouvrez un terminal, collez cette ligne et appuyez sur Entrée. Elle demande avant chaque étape, peut demander votre mot de passe et affiche à la fin l’adresse du serveur IA.",
        "run_windows": "Sur le serveur IA, ouvrez PowerShell en administrateur (clic droit sur Démarrer, Terminal (administrateur)), collez cette ligne et appuyez sur Entrée. Elle demande avant chaque étape et affiche à la fin l’adresse du serveur IA.",
        "connect_title": "Y connecter Yusri",
        "connect_text": "Sur cette page, touchez Trouver des serveurs IA, ou saisissez l’adresse affichée par l’installation et touchez Vérifier. Elle est enregistrée dès qu’il répond.",
        "where_mac": "Adresse perdue ? Sur le serveur IA : Réglages Système, Wi-Fi, Détails, Adresse IP.",
        "where_linux": "Adresse perdue ? Sur le serveur IA, lancez : hostname -I (le premier nombre).",
        "where_windows": "Adresse perdue ? Sur le serveur IA, lancez ipconfig et prenez l’adresse IPv4.",
        "off_title": "Désactiver à nouveau",
        "off_text": "Sur cette page, touchez Cet ordinateur. Collez ensuite cette ligne sur le serveur IA : elle retire le réglage réseau et la règle du pare-feu et rétablit l’état précédent.",
        "listen_title": "Le laisser écouter sur le réseau",
        "listen_mac": "Dans l’application Ollama, activez Expose Ollama to the network, puis quittez et rouvrez Ollama. Si votre version n’a pas ce réglage, lancez ceci dans le Terminal, puis quittez et rouvrez Ollama (valable jusqu’au redémarrage du Mac).",
        "listen_linux": "Ceci ajoute un petit réglage au service Ollama et le redémarre.",
        "listen_windows": "Lancez ceci dans PowerShell, puis quittez Ollama dans la zone de notification et rouvrez-le.",
        "firewall_title": "Ne laisser entrer que l’ordinateur de Yusri",
        "firewall_mac": "Ollama n’a pas de mot de passe. Le pare-feu de macOS autorise ou bloque des applications, pas des adresses : cette règle ne laisse donc que l’ordinateur de Yusri ({yusri}) atteindre le port {port}. Elle vaut jusqu’au redémarrage du Mac ; la ligne d’installation peut la remettre.",
        "firewall_linux": "Ollama n’a pas de mot de passe : seul l’ordinateur de Yusri ({yusri}) doit atteindre le port {port}. Si ufw n’est pas encore actif, activez-le avec sudo ufw enable après avoir autorisé ssh si vous l’utilisez.",
        "firewall_windows": "Ollama n’a pas de mot de passe : seul l’ordinateur de Yusri ({yusri}) doit atteindre le port {port}. Lancez ceci dans PowerShell en administrateur. Si Windows demande si Ollama peut utiliser le réseau, choisissez Annuler : cette règle laisse déjà entrer Yusri.",
        "model_title": "Télécharger un modèle",
        "model_text": "{model} est le meilleur modèle testé. La mémoire du serveur IA décide de ce qui y tient.",
    },
    "es": {
        "install_title": "Instalar Ollama en el servidor de IA",
        "install_mac": "Descarga Ollama desde ollama.com/download en el servidor de IA, ábrelo una vez y déjalo en la barra de menús.",
        "install_linux": "No hay que hacer nada: la línea de instalación de abajo instala Ollama si falta.",
        "install_windows": "Descarga Ollama desde ollama.com/download en el servidor de IA, instálalo y déjalo en el área de notificación.",
        "run_title": "Ejecutar la instalación en el servidor de IA",
        "run_mac": "En el servidor de IA, abre Terminal (Cmd+Espacio, escribe Terminal), pega esta línea y pulsa Intro. Pregunta antes de cada paso, puede pedir la contraseña del Mac y al final muestra la dirección del servidor de IA.",
        "run_linux": "En el servidor de IA, abre una terminal, pega esta línea y pulsa Intro. Pregunta antes de cada paso, puede pedir tu contraseña y al final muestra la dirección del servidor de IA.",
        "run_windows": "En el servidor de IA, abre PowerShell como administrador (clic derecho en Inicio, Terminal (administrador)), pega esta línea y pulsa Intro. Pregunta antes de cada paso y al final muestra la dirección del servidor de IA.",
        "connect_title": "Conectar Yusri con él",
        "connect_text": "En esta página toca Buscar servidores de IA, o escribe la dirección que mostró la instalación y toca Comprobar. Se guarda en cuanto responde.",
        "where_mac": "¿Perdiste la dirección? En el servidor de IA: Ajustes del Sistema, Wi-Fi, Detalles, Dirección IP.",
        "where_linux": "¿Perdiste la dirección? En el servidor de IA ejecuta: hostname -I (el primer número).",
        "where_windows": "¿Perdiste la dirección? En el servidor de IA ejecuta ipconfig y toma la dirección IPv4.",
        "off_title": "Volver a apagarlo",
        "off_text": "En esta página toca Este ordenador. Luego pega esta línea en el servidor de IA: quita el ajuste de red y la regla del cortafuegos y deja todo como estaba antes.",
        "listen_title": "Dejar que escuche en la red",
        "listen_mac": "En la app de Ollama, activa Expose Ollama to the network, luego sal y vuelve a abrir Ollama. Si tu versión no tiene ese ajuste, ejecuta esto en Terminal y luego sal y vuelve a abrir Ollama (dura hasta que se reinicie el Mac).",
        "listen_linux": "Esto añade un pequeño ajuste al servicio de Ollama y lo reinicia.",
        "listen_windows": "Ejecuta esto en PowerShell, luego sal de Ollama en el área de notificación y vuelve a abrirlo.",
        "firewall_title": "Dejar entrar solo al ordenador de Yusri",
        "firewall_mac": "Ollama no tiene contraseña. El cortafuegos de macOS permite o bloquea apps, no direcciones, así que esta regla solo deja que el ordenador de Yusri ({yusri}) llegue al puerto {port}. Dura hasta que se reinicie el Mac; la línea de instalación puede volver a ponerla.",
        "firewall_linux": "Ollama no tiene contraseña, así que solo el ordenador de Yusri ({yusri}) debe llegar al puerto {port}. Si ufw aún no está activo, actívalo con sudo ufw enable después de permitir ssh si lo usas.",
        "firewall_windows": "Ollama no tiene contraseña, así que solo el ordenador de Yusri ({yusri}) debe llegar al puerto {port}. Ejecuta esto en PowerShell como administrador. Si Windows pregunta si Ollama puede usar la red, elige Cancelar: esta regla ya deja entrar a Yusri.",
        "model_title": "Descargar un modelo",
        "model_text": "{model} es el mejor modelo probado. La memoria del servidor de IA decide qué cabe en él.",
    },
    "ar": {
        "install_title": "ثبّت Ollama على خادم الذكاء الاصطناعي",
        "install_mac": "نزّل Ollama من ollama.com/download على خادم الذكاء الاصطناعي، وافتحه مرة واحدة واتركه يعمل في شريط القوائم.",
        "install_linux": "لا شيء عليك: سطر الإعداد أدناه يثبّت Ollama إن لم يكن موجوداً.",
        "install_windows": "نزّل Ollama من ollama.com/download على خادم الذكاء الاصطناعي، وثبّته واتركه يعمل في منطقة الإشعارات.",
        "run_title": "شغّل الإعداد على خادم الذكاء الاصطناعي",
        "run_mac": "على خادم الذكاء الاصطناعي افتح Terminal (اضغط Cmd+المسافة واكتب Terminal)، ثم الصق هذا السطر واضغط Enter. يسألك قبل كل خطوة، وقد يطلب كلمة مرور الـ Mac، ويعرض في النهاية عنوان الخادم.",
        "run_linux": "على خادم الذكاء الاصطناعي افتح طرفية، ثم الصق هذا السطر واضغط Enter. يسألك قبل كل خطوة، وقد يطلب كلمة مرورك، ويعرض في النهاية عنوان الخادم.",
        "run_windows": "على خادم الذكاء الاصطناعي افتح PowerShell كمسؤول (انقر بالزر الأيمن على «ابدأ» ثم Terminal (Admin))، ثم الصق هذا السطر واضغط Enter. يسألك قبل كل خطوة ويعرض في النهاية عنوان الخادم.",
        "connect_title": "اربط يُسري به",
        "connect_text": "في هذه الصفحة اضغط «البحث عن خوادم الذكاء الاصطناعي»، أو اكتب العنوان الذي عرضه الإعداد واضغط «فحص». يُحفظ بمجرد أن يرد.",
        "where_mac": "أضعت العنوان؟ على خادم الذكاء الاصطناعي: إعدادات النظام، ثم Wi-Fi، ثم التفاصيل، ثم عنوان IP.",
        "where_linux": "أضعت العنوان؟ شغّل على خادم الذكاء الاصطناعي: hostname -I (الرقم الأول).",
        "where_windows": "أضعت العنوان؟ شغّل على خادم الذكاء الاصطناعي الأمر ipconfig وخذ عنوان IPv4.",
        "off_title": "أوقفه من جديد",
        "off_text": "في هذه الصفحة اضغط «هذا الحاسوب». ثم الصق هذا السطر على خادم الذكاء الاصطناعي: يزيل إعداد الشبكة وقاعدة الجدار الناري ويعيد ما كان قبلهما.",
        "listen_title": "اسمح له بالاستماع على الشبكة",
        "listen_mac": "في تطبيق Ollama فعّل Expose Ollama to the network، ثم أغلق Ollama وافتحه من جديد. إن لم يكن هذا الخيار في نسختك فشغّل هذا في Terminal ثم أغلق Ollama وافتحه (يبقى حتى إعادة تشغيل الـ Mac).",
        "listen_linux": "يضيف هذا إعداداً صغيراً لخدمة Ollama ويعيد تشغيلها.",
        "listen_windows": "شغّل هذا في PowerShell، ثم أغلق Ollama من منطقة الإشعارات وافتحه من جديد.",
        "firewall_title": "لا تسمح إلا لحاسوب يُسري بالدخول",
        "firewall_mac": "ليس في Ollama كلمة مرور. الجدار الناري في macOS يسمح بالتطبيقات أو يمنعها لا العناوين، لذلك تسمح هذه القاعدة لحاسوب يُسري وحده ({yusri}) بالوصول إلى المنفذ {port}. تبقى حتى إعادة تشغيل الـ Mac، ويمكن لسطر الإعداد وضعها من جديد.",
        "firewall_linux": "ليس في Ollama كلمة مرور، لذلك لا يصل إلى المنفذ {port} إلا حاسوب يُسري ({yusri}). إن لم يكن ufw مفعّلاً فشغّله بالأمر sudo ufw enable بعد السماح لـ ssh إن كنت تستخدمه.",
        "firewall_windows": "ليس في Ollama كلمة مرور، لذلك لا يصل إلى المنفذ {port} إلا حاسوب يُسري ({yusri}). شغّل هذا في PowerShell كمسؤول. إذا سأل Windows هل يُسمح لـ Ollama باستخدام الشبكة فاختر «إلغاء»: هذه القاعدة تسمح ليُسري أصلاً.",
        "model_title": "نزّل نموذجاً",
        "model_text": "{model} هو أفضل نموذج جُرّب. ذاكرة خادم الذكاء الاصطناعي تحدد ما يتسع فيه.",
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
    text, model = TEXT.get(lang, TEXT["en"]), model or models.PICK_ORDER[0]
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
