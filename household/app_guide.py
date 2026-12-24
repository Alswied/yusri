# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What Ask Yusri says to somebody in the iPhone app (HELP-1): the app has a Settings list and a tab bar of its own and is
already installed, so the steps with a browser, HTTPS, Docker or a start script do not fit there. The app answers most
questions about itself; these are for the ones that reach the server, which is always a home on a server. Buttons are named
as the app names them, in the same words the app itself uses. A topic not listed here has the same steps in both."""

from .help import HELP

TEXT = {
    "en": {
        "device": "Install Yusri on it, tap Connect to our server and type the address shown under Settings, Where your data lives. Then choose who uses it.",
        "setup": "Yusri is already set up on this device. The server is looked after on the computer it runs on; its guide has the steps.",
        "backup": "The server makes a backup by itself every day. An admin can save one outside the server under Settings, Data and backup, Download latest backup: Yusri makes a new one first.",
        "restart": "Leave this home, under Settings, Where your data lives, only disconnects this device; the server keeps everything. Emptying the server is done on its computer.",
        "reminders": "Open Settings, Notifications and tap Allow reminders. Then choose what to be reminded of. Each person does this on their own device.",
        "away": "The shopping list opens without the server, and your ticks are sent when you are home again. Other pages need the server.",
        "signout": "Open Settings, tap your name, then Sign out on this device.",
        "tabs": "Open Settings, Tab bar, and choose up to three pages. All others stay under More.",
        "data": "On your family's server at home. Its address is under Settings, Where your data lives.",
        "ai": "Open Settings, AI model. The page shows where the AI runs, and an admin chooses it there.",
        "finetune": "That is done on a computer, not on this device. The steps are in the guide of the Yusri server.",
        "server": "This device is already set up for your family's server at {host}.",
        "server.1": "If its address changed, open Settings, Where your data lives and tap Change the address.",
        "server.2": "On another device install Yusri, tap Connect to our server and type the same address.",
        "server.3": "If pages do not load, check that the computer at home is on and that this device is on the home Wi-Fi.",
        "noserver": "Yusri can also run on iPhones and iPads alone. Everything is then kept on the device and works without the internet, and more devices join from the first one on the same Wi-Fi. A home works one way, chosen at the start, and yours uses a server.",
        "model": "An admin changes the AI model under Settings, AI model. Tap Use beside a model in the list. Install downloads another one first.",
        "aidata": "Your data stays where it is, on your family's server, so there is nothing to take along. An admin connects the AI server like this:",
        "aidata.1": "Open Settings, AI model. Under Where the AI runs choose AI server on your network.",
        "aidata.2": "Tap Find AI servers, or type the address and tap Check.",
        "aidata.3": "The AI server gets only the photo or question it works on, with the saved facts it needs for the answer. Yusri saves nothing there.",
        "textbox": "Yes, the box takes several lines and grows with your text; Return starts a new line. Yusri deletes nothing when you are silent: what you typed or said stays in the box. After a longer pause, tap the microphone again and go on.",
        "toiphone": "A home works one way, on a server or on your devices, and no button turns one into the other. You move by starting on the iPhone with a backup:",
        "toiphone.1": "An admin opens Settings, Data and backup, taps Download latest backup and saves the file on this device. Yusri makes a new backup for it first.",
        "toiphone.2": "Tap Leave this home under Settings, Where your data lives. The server keeps everything.",
        "toiphone.3": "On the first page tap Restore a backup and choose the file. From then on use only the iPhone, because the two copies no longer match.",
        "mismatch": "Ask Yusri explains the app you have open, here the iPhone app. The web app has some other buttons and names, so its answers differ. Tell me which page or button you mean, and I explain it as it is here. If an answer is wrong, you can report it: Settings, About Yusri, Open the source code leads to the project's page.",
        "slow": "Sorry that was slow. Pull the page down to load it again, and check that this device is on your home Wi-Fi. Pages come from your family's server, so they also wait while it is busy, for example reading a receipt.",
    },
    "de": {
        "device": "Installiere Yusri darauf, tippe auf Mit unserem Server verbinden und gib die Adresse ein, die unter Einstellungen, Wo deine Daten liegen steht. Wähle dann, wer es nutzt.",
        "setup": "Yusri ist auf diesem Gerät schon eingerichtet. Um den Server kümmert man sich auf dem Computer, auf dem er läuft; seine Anleitung hat die Schritte.",
        "backup": "Der Server macht jeden Tag von selbst ein Backup. Ein Admin kann unter Einstellungen, Daten und Backup, Letztes Backup herunterladen eines außerhalb des Servers sichern: Yusri erstellt dafür zuerst ein neues.",
        "restart": "Dieses Zuhause verlassen unter Einstellungen, Wo deine Daten liegen trennt nur dieses Gerät; der Server behält alles. Geleert wird der Server auf seinem Computer.",
        "reminders": "Öffne Einstellungen, Mitteilungen und tippe auf Mitteilungen erlauben. Wähle dann, woran du erinnert werden willst. Jede Person macht das auf ihrem eigenen Gerät.",
        "away": "Die Einkaufsliste öffnet sich ohne Server, und deine Haken werden gesendet, wenn du wieder zu Hause bist. Andere Seiten brauchen den Server.",
        "signout": "Öffne Einstellungen, tippe auf deinen Namen und dann auf Auf diesem Gerät abmelden.",
        "tabs": "Öffne Einstellungen, Tableiste, und wähle bis zu drei Seiten. Alle anderen bleiben unter Mehr.",
        "data": "Auf dem Server eurer Familie zu Hause. Seine Adresse steht unter Einstellungen, Wo deine Daten liegen.",
        "ai": "Öffne Einstellungen, KI-Modell. Die Seite zeigt, wo die KI läuft, und ein Admin wählt sie dort.",
        "finetune": "Das geschieht auf einem Computer, nicht auf diesem Gerät. Die Schritte stehen in der Anleitung des Yusri-Servers.",
        "server": "Dieses Gerät ist schon für den Server eurer Familie unter {host} eingerichtet.",
        "server.1": "Hat sich die Adresse geändert, öffne Einstellungen, Wo deine Daten liegen und tippe auf Adresse ändern.",
        "server.2": "Installiere auf einem anderen Gerät Yusri, tippe auf Mit unserem Server verbinden und gib dieselbe Adresse ein.",
        "server.3": "Laden Seiten nicht, prüfe, ob der Computer zu Hause läuft und dieses Gerät im WLAN zu Hause ist.",
        "noserver": "Yusri läuft auch nur auf iPhones und iPads. Dann liegt alles auf dem Gerät und funktioniert ohne Internet, und weitere Geräte kommen vom ersten aus im selben WLAN dazu. Ein Zuhause läuft auf eine Art, am Anfang gewählt, und eures nutzt einen Server.",
        "model": "Das KI-Modell ändert ein Admin unter Einstellungen, KI-Modell. Tippe in der Liste bei einem Modell auf Nutzen. Installieren lädt vorher ein anderes herunter.",
        "aidata": "Deine Daten bleiben, wo sie sind, auf dem Server eurer Familie. Du musst also nichts mitnehmen. So verbindet ein Admin den KI-Server:",
        "aidata.1": "Öffne Einstellungen, KI-Modell. Wähle unter Wo die KI läuft den Punkt KI-Server im Netzwerk.",
        "aidata.2": "Tippe auf KI-Server suchen, oder gib die Adresse ein und tippe auf Prüfen.",
        "aidata.3": "Der KI-Server bekommt nur das Foto oder die Frage, an der er arbeitet, mit den gespeicherten Angaben, die er für die Antwort braucht. Yusri speichert dort nichts.",
        "textbox": "Ja, das Feld nimmt mehrere Zeilen und wächst mit dem Text; die Eingabetaste beginnt eine neue Zeile. Yusri löscht nichts, wenn du still bist: Was du getippt oder gesagt hast, bleibt im Feld. Tippe nach einer längeren Pause wieder auf das Mikrofon und sprich weiter.",
        "toiphone": "Ein Zuhause läuft auf eine Art, auf einem Server oder auf euren Geräten, und keine Taste macht aus dem einen das andere. Du ziehst um, indem du auf dem iPhone mit einem Backup beginnst:",
        "toiphone.1": "Ein Admin öffnet Einstellungen, Daten und Backup, tippt auf Letztes Backup herunterladen und sichert die Datei auf diesem Gerät. Yusri erstellt dafür zuerst ein neues Backup.",
        "toiphone.2": "Tippe unter Einstellungen, Wo deine Daten liegen auf Dieses Zuhause verlassen. Der Server behält alles.",
        "toiphone.3": "Tippe auf der ersten Seite auf Backup wiederherstellen und wähle die Datei. Nutze ab dann nur noch das iPhone, denn die beiden Kopien stimmen nicht mehr überein.",
        "mismatch": "Frag Yusri erklärt die App, die du offen hast, hier die iPhone-App. Die Web-App hat einige andere Tasten und Namen, deshalb unterscheiden sich ihre Antworten. Sag mir, welche Seite oder Taste du meinst, und ich erkläre sie so, wie sie hier ist. Ist eine Antwort falsch, kannst du es melden: Einstellungen, Über Yusri, Quellcode öffnen führt zur Seite des Projekts.",
        "slow": "Tut mir leid, dass das so lange gedauert hat. Zieh die Seite nach unten, um sie neu zu laden, und prüfe, ob dieses Gerät im WLAN zu Hause ist. Die Seiten kommen vom Server eurer Familie. Ist er beschäftigt, etwa mit einem Kassenbon, dauern sie auch länger.",
    },
    "fr": {
        "device": ("Installez Yusri dessus, touchez Se connecter à notre serveur et saisissez l'adresse affichée "
            "dans Réglages, Où vivent vos données. Choisissez ensuite qui l'utilise."),
        "setup": ("Yusri est déjà installé sur cet appareil. Le serveur s'entretient sur l'ordinateur où il tourne "
            "; son guide donne les étapes."),
        "backup": ("Le serveur fait une sauvegarde tout seul chaque jour. Un administrateur peut en enregistrer une "
            "hors du serveur dans Réglages, Données et sauvegardes, Télécharger la dernière sauvegarde : "
            "Yusri en fait d'abord une nouvelle."),
        "restart": ("Quitter ce foyer, dans Réglages, Où vivent vos données, déconnecte seulement cet appareil ; le "
            "serveur garde tout. Le serveur se vide sur son ordinateur."),
        "reminders": ("Ouvrez Réglages, Notifications et touchez Autoriser les rappels. Choisissez ensuite ce qui doit "
            "vous être rappelé. Chacun le fait sur son propre appareil."),
        "away": ("La liste de courses s'ouvre sans le serveur, et vos coches sont envoyées à votre retour à la "
            "maison. Les autres pages ont besoin du serveur."),
        "signout": "Ouvrez Réglages, touchez votre nom, puis Se déconnecter de cet appareil.",
        "tabs": ("Ouvrez Réglages, Barre d’onglets, et choisissez jusqu'à trois pages. Les autres restent dans "
            "Plus."),
        "data": ("Sur le serveur de votre famille, à la maison. Son adresse se trouve dans Réglages, Où vivent vos"
            " données."),
        "ai": "Ouvrez Réglages, Modèle IA. La page montre où tourne l'IA, et un administrateur la choisit là.",
        "finetune": ("Cela se fait sur un ordinateur, pas sur cet appareil. Les étapes sont dans le guide du serveur "
            "Yusri."),
        "server": "Cet appareil est déjà configuré pour le serveur de votre famille à l'adresse {host}.",
        "server.1": "Si son adresse a changé, ouvrez Réglages, Où vivent vos données et touchez Changer l’adresse.",
        "server.2": ("Sur un autre appareil, installez Yusri, touchez Se connecter à notre serveur et saisissez la "
            "même adresse."),
        "server.3": ("Si les pages ne se chargent pas, vérifiez que l'ordinateur de la maison est allumé et que cet "
            "appareil est sur le Wi-Fi de la maison."),
        "noserver": ("Yusri peut aussi fonctionner uniquement sur des iPhone et iPad. Tout est alors gardé sur "
            "l'appareil et marche sans internet, et d'autres appareils se joignent au premier sur le même "
            "Wi-Fi. Un foyer fonctionne d'une seule façon, choisie au départ, et le vôtre utilise un serveur."),
        "model": ("Un administrateur change le modèle d'IA dans Réglages, Modèle IA. Touchez Utiliser à côté d'un "
            "modèle de la liste. Installer en télécharge d'abord un autre."),
        "aidata": ("Vos données restent où elles sont, sur le serveur de votre famille : il n'y a rien à emporter. "
            "Un administrateur connecte le serveur IA ainsi :"),
        "aidata.1": "Ouvrez Réglages, Modèle IA. Sous Où l'IA tourne, choisissez Serveur IA sur votre réseau.",
        "aidata.2": "Touchez Trouver des serveurs IA, ou saisissez l'adresse et touchez Vérifier.",
        "aidata.3": ("Le serveur IA ne reçoit que la photo ou la question qu'il traite, avec les informations "
            "enregistrées utiles à la réponse. Yusri n'y enregistre rien."),
        "textbox": ("Oui, le champ accepte plusieurs lignes et s'agrandit avec le texte ; la touche Retour commence "
            "une nouvelle ligne. Yusri n'efface rien quand vous vous taisez : ce que vous avez tapé ou dit "
            "reste dans le champ. Après une pause plus longue, touchez de nouveau le micro et continuez."),
        "toiphone": ("Un foyer fonctionne d'une seule façon, sur un serveur ou sur vos appareils, et aucun bouton ne "
            "transforme l'un en l'autre. Vous déménagez en commençant sur l'iPhone avec une sauvegarde :"),
        "toiphone.1": ("Un administrateur ouvre Réglages, Données et sauvegardes, touche Télécharger la dernière "
            "sauvegarde et enregistre le fichier sur cet appareil. Yusri fait d'abord une nouvelle "
            "sauvegarde."),
        "toiphone.2": "Touchez Quitter ce foyer dans Réglages, Où vivent vos données. Le serveur garde tout.",
        "toiphone.3": ("Sur la première page, touchez Restaurer une sauvegarde et choisissez le fichier. Ensuite, "
            "n'utilisez plus que l'iPhone, car les deux copies ne seront plus identiques."),
        "mismatch": ("Demander à Yusri explique l'app que vous avez ouverte, ici l'app iPhone. L'app web a quelques "
            "boutons et noms différents, donc ses réponses diffèrent. Dites-moi de quelle page ou de quel "
            "bouton il s'agit, et je l'explique tel qu'il est ici. Si une réponse est fausse, vous pouvez le "
            "signaler : Réglages, À propos de Yusri, Ouvrir le code source mène à la page du projet."),
        "slow": ("Désolé pour cette lenteur. Tirez la page vers le bas pour la recharger et vérifiez que cet "
            "appareil est sur le Wi-Fi de la maison. Les pages viennent du serveur de votre famille : quand "
            "il est occupé, par exemple à lire un ticket, elles attendent aussi."),
    },
    "es": {
        "device": ("Instala Yusri en él, toca Conectar con nuestro servidor y escribe la dirección que aparece en "
            "Ajustes, Dónde viven tus datos. Después elige quién lo usa."),
        "setup": ("Yusri ya está configurado en este dispositivo. El servidor se cuida en el ordenador donde "
            "funciona; su guía tiene los pasos."),
        "backup": ("El servidor hace una copia por sí solo cada día. Un administrador puede guardar una fuera del "
            "servidor en Ajustes, Datos y copias de seguridad, Descargar última copia de seguridad: Yusri "
            "hace antes una nueva."),
        "restart": ("Salir de este hogar, en Ajustes, Dónde viven tus datos, solo desconecta este dispositivo; el "
            "servidor lo guarda todo. El servidor se vacía en su ordenador."),
        "reminders": ("Abre Ajustes, Notificaciones y toca Permitir recordatorios. Después elige qué quieres que se te "
            "recuerde. Cada persona lo hace en su propio dispositivo."),
        "away": ("La lista de la compra se abre sin el servidor, y tus marcas se envían cuando vuelves a casa. Las"
            " demás páginas necesitan el servidor."),
        "signout": "Abre Ajustes, toca tu nombre y luego Cerrar sesión en este dispositivo.",
        "tabs": "Abre Ajustes, Barra de pestañas, y elige hasta tres páginas. Las demás quedan en Más.",
        "data": "En el servidor de vuestra familia, en casa. Su dirección está en Ajustes, Dónde viven tus datos.",
        "ai": ("Abre Ajustes, Modelo de IA. La página muestra dónde funciona la IA, y un administrador la elige "
            "allí."),
        "finetune": ("Eso se hace en un ordenador, no en este dispositivo. Los pasos están en la guía del servidor "
            "Yusri."),
        "server": "Este dispositivo ya está configurado para el servidor de vuestra familia en {host}.",
        "server.1": "Si cambió la dirección, abre Ajustes, Dónde viven tus datos y toca Cambiar la dirección.",
        "server.2": ("En otro dispositivo instala Yusri, toca Conectar con nuestro servidor y escribe la misma "
            "dirección."),
        "server.3": ("Si las páginas no cargan, comprueba que el ordenador de casa está encendido y que este "
            "dispositivo está en la wifi de casa."),
        "noserver": ("Yusri también funciona solo en iPhone y iPad. Entonces todo se guarda en el dispositivo y "
            "funciona sin internet, y otros dispositivos se unen desde el primero en la misma wifi. Un hogar "
            "funciona de una sola manera, elegida al principio, y el vuestro usa un servidor."),
        "model": ("Un administrador cambia el modelo de IA en Ajustes, Modelo de IA. Toca Usar junto a un modelo de"
            " la lista. Instalar descarga antes otro."),
        "aidata": ("Tus datos se quedan donde están, en el servidor de vuestra familia, así que no hay nada que "
            "llevarse. Un administrador conecta el servidor de IA así:"),
        "aidata.1": "Abre Ajustes, Modelo de IA. En Dónde se ejecuta la IA, elige Servidor IA en tu red.",
        "aidata.2": "Toca Buscar servidores de IA, o escribe la dirección y toca Comprobar.",
        "aidata.3": ("El servidor de IA solo recibe la foto o la pregunta en la que trabaja, con los datos guardados "
            "que necesita para responder. Yusri no guarda nada allí."),
        "textbox": ("Sí, el cuadro admite varias líneas y crece con el texto; la tecla Intro empieza una línea nueva."
            " Yusri no borra nada cuando te callas: lo que has escrito o dicho se queda en el cuadro. Tras "
            "una pausa más larga, toca otra vez el micrófono y sigue."),
        "toiphone": ("Un hogar funciona de una sola manera, en un servidor o en vuestros dispositivos, y ningún botón "
            "convierte uno en otro. Te mudas empezando en el iPhone con una copia de seguridad:"),
        "toiphone.1": ("Un administrador abre Ajustes, Datos y copias de seguridad, toca Descargar última copia de "
            "seguridad y guarda el archivo en este dispositivo. Yusri hace antes una copia nueva."),
        "toiphone.2": "Toca Salir de este hogar en Ajustes, Dónde viven tus datos. El servidor lo conserva todo.",
        "toiphone.3": ("En la primera página toca Restaurar una copia y elige el archivo. A partir de entonces usa solo "
            "el iPhone, porque las dos copias ya no serán iguales."),
        "mismatch": ("Preguntar a Yusri explica la app que tienes abierta, aquí la del iPhone. La app web tiene "
            "algunos botones y nombres distintos, así que sus respuestas cambian. Dime a qué página o botón "
            "te refieres y te lo explico tal como es aquí. Si una respuesta está mal, puedes avisar: Ajustes,"
            " Sobre Yusri, Abrir el código fuente lleva a la página del proyecto."),
        "slow": ("Siento que haya ido lento. Tira de la página hacia abajo para volver a cargarla y comprueba que "
            "este dispositivo está en la wifi de casa. Las páginas vienen del servidor de vuestra familia, "
            "así que también esperan cuando está ocupado, por ejemplo leyendo un ticket."),
    },
    "ar": {
        "device": ("ثبّت يُسري عليه، واضغط «اتصل بخادم بيتنا» واكتب العنوان الظاهر في «الإعدادات» ثم «أين تعيش "
            "بياناتك». ثم اختر من يستخدمه."),
        "setup": ("يُسري مُعدّ بالفعل على هذا الجهاز. ويُعتنى بالخادم على الحاسوب الذي يعمل عليه، وفي دليله "
            "الخطوات."),
        "backup": ("ينشئ الخادم نسخة احتياطية من تلقاء نفسه كل يوم. ويمكن للمشرف أن يحفظ نسخة خارج الخادم من "
            "«الإعدادات» ثم «البيانات والنسخ الاحتياطي» ثم «تنزيل أحدث نسخة احتياطية»، وينشئ يُسري نسخة جديدة"
            " أولاً."),
        "restart": ("«مغادرة هذا البيت» في «الإعدادات» ثم «أين تعيش بياناتك» يفصل هذا الجهاز وحده، ويحتفظ الخادم بكل "
            "شيء. أما إفراغ الخادم فيكون على حاسوبه."),
        "reminders": ("افتح «الإعدادات» ثم «الإشعارات» واضغط «اسمح بالتذكيرات». ثم اختر ما تريد التذكير به. ويفعل كل "
            "شخص ذلك على جهازه."),
        "away": ("تفتح قائمة التسوق دون الخادم، وتُرسل علاماتك حين تعود إلى البيت. أما الصفحات الأخرى فتحتاج إلى "
            "الخادم."),
        "signout": "افتح «الإعدادات»، واضغط اسمك، ثم «تسجيل الخروج على هذا الجهاز».",
        "tabs": "افتح «الإعدادات» ثم «شريط التبويبات»، واختر حتى ثلاث صفحات. وتبقى البقية في «المزيد».",
        "data": "على خادم عائلتك في البيت. عنوانه في «الإعدادات» ثم «أين تعيش بياناتك».",
        "ai": ("افتح «الإعدادات» ثم «نموذج الذكاء الاصطناعي». تعرض الصفحة أين يعمل الذكاء الاصطناعي، ويختاره "
            "المشرف هناك."),
        "finetune": "يتم ذلك على حاسوب، لا على هذا الجهاز. والخطوات في دليل خادم يُسري.",
        "server": "هذا الجهاز مُعدّ بالفعل لخادم عائلتك على العنوان {host}.",
        "server.1": "إذا تغيّر عنوانه فافتح «الإعدادات» ثم «أين تعيش بياناتك» واضغط «تغيير العنوان».",
        "server.2": "على جهاز آخر ثبّت يُسري واضغط «اتصل بخادم بيتنا» واكتب العنوان نفسه.",
        "server.3": "إذا لم تفتح الصفحات فتأكد أن حاسوب البيت يعمل وأن هذا الجهاز على شبكة البيت اللاسلكية.",
        "noserver": ("يمكن أن يعمل يُسري أيضاً على أجهزة الآيفون والآيباد وحدها. عندها يُحفظ كل شيء على الجهاز ويعمل "
            "دون إنترنت، وتنضم الأجهزة الأخرى من الجهاز الأول على الشبكة نفسها. ويعمل البيت بطريقة واحدة "
            "تُختار في البداية، وبيتك يستخدم خادماً."),
        "model": ("يغيّر المشرف نموذج الذكاء الاصطناعي في «الإعدادات» ثم «نموذج الذكاء الاصطناعي». اضغط «استخدام» "
            "بجانب نموذج في القائمة. وزر «تثبيت» ينزّل نموذجاً آخر أولاً."),
        "aidata": ("تبقى بياناتك في مكانها على خادم عائلتك، فلا حاجة إلى نقل شيء. ويوصل المشرف خادم الذكاء الاصطناعي"
            " هكذا:"),
        "aidata.1": ("افتح «الإعدادات» ثم «نموذج الذكاء الاصطناعي». وتحت «مكان تشغيل الذكاء الاصطناعي» اختر «خادم ذكاء"
            " اصطناعي على شبكتك»."),
        "aidata.2": "اضغط «البحث عن خوادم الذكاء الاصطناعي»، أو اكتب العنوان واضغط «فحص».",
        "aidata.3": ("لا يصل إلى خادم الذكاء الاصطناعي إلا الصورة أو السؤال الذي يعمل عليه، مع ما تحتاجه الإجابة من "
            "البيانات المحفوظة. ولا يحفظ يُسري شيئاً هناك."),
        "textbox": ("نعم، يقبل الحقل عدة أسطر ويكبر مع النص، وزر الإدخال يبدأ سطراً جديداً. ولا يحذف يُسري شيئاً "
            "عندما تسكت: ما كتبته أو قلته يبقى في الحقل. وبعد توقف أطول اضغط الميكروفون مرة أخرى وأكمل."),
        "toiphone": ("يعمل البيت بطريقة واحدة، على خادم أو على أجهزتكم، ولا يوجد زر يحوّل هذا إلى ذاك. تنتقل بأن تبدأ "
            "على الآيفون بنسخة احتياطية:"),
        "toiphone.1": ("يفتح المشرف «الإعدادات» ثم «البيانات والنسخ الاحتياطي» ويضغط «تنزيل أحدث نسخة احتياطية» ويحفظ "
            "الملف على هذا الجهاز. وينشئ يُسري قبل ذلك نسخة احتياطية جديدة."),
        "toiphone.2": "اضغط «مغادرة هذا البيت» في «الإعدادات» ثم «أين تعيش بياناتك». ويحتفظ الخادم بكل شيء.",
        "toiphone.3": ("في الصفحة الأولى اضغط «استعادة نسخة احتياطية» واختر الملف. واستخدم الآيفون وحده بعد ذلك، لأن "
            "النسختين لن تتطابقا."),
        "mismatch": ("يشرح «اسأل يُسري» التطبيق المفتوح أمامك، وهو هنا تطبيق الآيفون. وفي تطبيق الويب بعض الأزرار "
            "والأسماء المختلفة، فتختلف إجاباته. أخبرني أي صفحة أو زر تقصد، وأشرحه لك كما هو هنا. وإذا كانت "
            "إجابة خاطئة يمكنك الإبلاغ عنها: «الإعدادات» ثم «حول يُسري» ثم «فتح الشيفرة المصدرية» يقودك إلى "
            "صفحة المشروع."),
        "slow": ("نعتذر عن هذا البطء. اسحب الصفحة إلى الأسفل لتحميلها من جديد، وتأكد أن هذا الجهاز على شبكة البيت "
            "اللاسلكية. تأتي الصفحات من خادم عائلتك، فتتأخر أيضاً حين يكون مشغولاً، مثلاً بقراءة إيصال."),
    },
}

# A topic's guide in the app: the web guide's steps that hold there too, by their place, and the app's own (TEXT). The first
# entry is the line above the steps: None keeps the web guide's.
TOPICS = {
    "setup": ("setup", ["device", "server.1", "server.3", "signout", "noserver"]),
    "online": (None, [0, 1, 4, "reminders"]),
    "settings": (None, ["signout", "tabs", "data", 1, 2, 4]),
    "reminders": (None, [0, 2, "reminders"]),
    "receipts": (None, [*range(14)]),
    "shopping": (None, [*range(5), "away"]),
    "ai": (None, ["ai", "model", "slow", "finetune", 5, 6]),
    "backup": (None, ["backup", "restart", "data", 0, 7]),
    "general": (None, ["tabs", 3, 6, "mismatch", 9]),
}


def _book(lang: str) -> dict:
    """The whole guide as the app reads it: its own topics, and the web guide for the rest."""
    book = dict(HELP[lang])
    for topic, (lead, steps) in TOPICS.items():
        web_lead, web = HELP[lang][topic]
        book[topic] = (TEXT[lang][lead] if lead else web_lead, [web[s] if isinstance(s, int) else TEXT[lang][s] for s in steps])
    return book


GUIDE = {lang: _book(lang) for lang in TEXT}
# The app's answer to a question yusri_questions knows by its words, and its steps. A topic not here reads the same in both.
ANSWERS = {"connect": ("server", ["server.1", "server.2", "server.3"]), "noserver": ("noserver", []), "model": ("model", []), "slow": ("slow", []),
           "ai_data": ("aidata", ["aidata.1", "aidata.2", "aidata.3"]), "textbox": ("textbox", []), "mismatch": ("mismatch", []),
           "to_iphone": ("toiphone", ["toiphone.1", "toiphone.2", "toiphone.3"])}
