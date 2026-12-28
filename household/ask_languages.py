# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ask Yusri's answers and the written help in French, Spanish and Arabic (Hadi, 13 Dec 2026).

First drafts written with the local model and not yet read by a native speaker. A key or step missing here reads
English, never an error. ask.py adds TEXT_EXTRA to its answer texts and help.py adds HELP_EXTRA to the help topics."""

TEXT_EXTRA = {'fr': {'bare_reply': "Avec plaisir ! Que souhaitez-vous ? Posez une question complète, par exemple : qu'y a-t-il "
                      'cette semaine ? Ou : que faut-il acheter ?',
        'hello': "Bonjour ! Je suis Yusri, l'assistant de votre famille à la maison. Demandez-moi, par exemple : "
                 "qu'est-ce qui expire cette semaine ? Ou : qu'y a-t-il aujourd'hui ?",
        'hello_named': "Bonjour {name} ! Je suis Yusri, l'assistant de votre famille à la maison. Demandez-moi, par "
                       "exemple : qu'est-ce qui expire cette semaine ? Ou : qu'y a-t-il aujourd'hui ?",
        'out': 'Je ne peux pas répondre aux questions médicales ni à cette demande.',
        'chat_note': "Réponse de l'IA, à partir de vos données et de ses propres connaissances, sans internet. Elle "
                     'peut se tromper.',
        'advice_note': "Idées de l'IA, d'après vos données. Vérifiez-les.",
        'advice_unsure': 'Je ne peux pas y répondre de façon fiable avec vos données. Essayez de demander quelque '
                         'chose de plus précis.',
        'add_stock': 'Ajouter au stock',
        'used': 'Marquer comme utilisé',
        'thrown': 'Marquer comme jeté',
        'add_shopping': 'Ajouter à la liste de courses',
        'add_task': 'Ajouter une tâche',
        'add_event': 'Ajouter au calendrier',
        'set_note': 'Enregistrer une note',
        'check': 'Vérifiez, puis confirmez.',
        'check_each': 'Vérifiez chacun, puis confirmez.',
        'which': 'Lequel voulez-vous dire ?',
        'which_product': 'De quel produit parlez-vous ?',
        'not_found': 'Je ne trouve pas {name} en stock.',
        'left': '{q} en stock',
        'no_prices': 'Aucun ticket ne montre encore de prix pour {name}.',
        'expiring': "Expire d'ici le {d} :",
        'expiring_none': "Rien n'expire d'ici le {d}.",
        'expired': 'Périmé :',
        'expired_none': "Rien n'est périmé.",
        'low': 'Bientôt épuisé :',
        'low_none': 'Rien ne va bientôt manquer.',
        'has': 'Vous avez {q} {name}.',
        'stock': 'En stock :',
        'stock_none': 'Le stock est vide.',
        'list': 'Sur la liste :',
        'list_none': 'La liste de courses est vide.',
        'list_at': 'Chez {m} :',
        'list_at_none': 'Rien sur la liste pour {m}.',
        'suggest': 'Probablement nécessaire :',
        'next': 'Prochain jour de courses : {d} (dans {n} jours).',
        'next_one': 'Prochain jour de courses : {d} (demain).',
        'runs_out': 'Sera épuisé vers le {d}',
        'country': "Le pays de votre foyer est {n} : les tickets sont lus en {l}, et l'argent est en {s}. Un "
                   'administrateur peut le modifier sous Plus, Réglages, Pays et devise.',
        'country_other': "Votre foyer est réglé sur un autre pays : les tickets sont lus tels qu'imprimés, et "
                         "l'argent est en {s}. Un administrateur peut le modifier sous Plus, Réglages, Pays et devise.",
        'lang_de': 'Allemand',
        'lang_en': 'Anglais',
        'lang_fr': 'Français',
        'lang_es': 'Espagnol',
        'lang_ar': 'Arabe',
        'devices_none': "Cet appareil n'est pas connecté en tant que personne. Touchez votre nom en haut pour "
                        'choisir qui vous êtes.',
        'devices_here': 'Vous êtes connecté uniquement sur cet appareil.',
        'devices_one': 'Vous êtes connecté sur cet appareil et sur 1 autre. Pour y mettre fin, ouvrez Plus, Réglages, Mon '
                       'profil, Vos appareils, Se déconnecter des autres appareils.',
        'devices_many': 'Vous êtes connecté sur cet appareil et sur {n} autres. Pour y mettre fin, ouvrez Plus, Réglages, Mon '
                        'profil, Vos appareils, Se déconnecter des autres appareils.',
        'storage_head': 'Yusri utilise {total} sur cet ordinateur. {free} de {disk} sont toujours libres sur son '
                        'disque.',
        'storage_head_only': 'Yusri utilise {total} sur cet ordinateur.',
        'storage_admin': 'Seul un administrateur voit la place que prend Yusri, sous Plus, Réglages, Données et sauvegardes.',
        'storage_folder': 'Dossier de données',
        'storage_p_database': 'Vos données (base de données)',
        'storage_p_market': "Données du marché, à l'intérieur de la base de données",
        'storage_p_backups': 'Sauvegardes : {n}, les {k} dernières sont conservées',
        'storage_p_before_update': 'Copies avant les mises à jour : {n}',
        'storage_p_import': 'Fichiers que vous avez apportés',
        'storage_p_exports': 'Exports',
        'storage_p_training': "Données d'entraînement",
        'training_is_off': "Les données d'entraînement sont désactivées : Yusri ne collecte rien pour l'affinage et "
                           'ne conserve aucune photo de ticket. Un administrateur peut les activer sous Plus, '
                           "Réglages, Données et sauvegardes, Données d'entraînement.",
        'training_is_on': "Les données d'entraînement sont activées : {q} questions vérifiées d'environ {w}, {r} "
                          'photos de tickets conservées ({s}). Elles restent sur cet ordinateur, jamais dans les '
                          'sauvegardes ni les exports.',
        'storage_p_other': 'Autres fichiers',
        'storage_p_app': "L'application elle-même",
        'storage_copy': 'Deuxième copie des sauvegardes',
        'con_head': "Vos contrats coûtent {m} par mois, {y} par an. D'après vos propres saisies, sans conseil :",
        'con_none': "Aucun contrat enregistré pour l'instant. Ajoutez-en sous Plus, Contrats.",
        'con_child': 'Les contrats sont réservés aux adultes.',
        'pc_ask_head': 'Vous pourriez économiser environ {n} € par an, si les prix se maintiennent. Moins cher '
                       'ailleurs :',
        'pc_ask_head_small': 'Moins cher ailleurs, mais de peu :',
        'pc_ask_year': 'environ {n} € par an',
        'pc_ask_none': 'Vous achetez déjà à bon prix ce que les données du marché connaissent.',
        'pc_ask_maybe': "Rien de sûr à comparer pour l'instant, mais {n} de vos produits figurent peut-être dans la liste de prix sous un nom un peu différent. Ouvrez Comparaison des prix et répondez : Est-ce le même article ?",
        'pc_ask_euro': "La comparaison des prix ne prend que les tickets en euros, et il n'y en a pas ici. Les tickets "
                       "dans une autre monnaie ne peuvent pas être comparés.",
        'pc_ask_empty': "Rien à comparer pour l'instant. Importez une liste de prix sous Plus, Réglages, Données et "
                        'sauvegardes, Données du marché, et scannez vos tickets.',
        'con_by': 'dernier jour pour résilier : {d}',
        'con_missing': 'dernier jour inconnu : ajoutez la fin de la durée et le préavis',
        'con_cancelled': 'résilié, se termine le {d}',
        'con_cancelled_open': 'résilié, pas de date de fin enregistrée',
        'con_expires': 'expire le {d}',
        'con_month': 'un mois',
        'con_quarter': 'un trimestre',
        'con_half': 'tous les 6 mois',
        'con_year': 'un an',
        'child_never': "C'est réservé aux adultes. Demandez à un parent.",
        'ran_out': 'Épuisé',
        'low_item': 'Bientôt épuisé',
        'sure_until': "environ {n} par semaine, sûr à 90 % que cela dure jusqu'au {d}",
        'routine_none': "Aucune routine pour l'instant. Ajoutez-en une sous Plus, Routines.",
        'waste_none': "Aucune date de collecte enregistrée pour l'instant. Lisez le calendrier de votre service de "
                      'collecte sous Plus, Collecte des poubelles.',
        'waste_next': 'Prochaine collecte : {d}, {b}.',
        'waste_next_bin': '{b} sera collecté le {d}.',
        'waste_on': 'Collecté du {first} au {last} :',
        'waste_on_one': 'Collecté le {first} :',
        'waste_on_none': 'Aucune collecte de {b} du {first} au {last}.',
        'waste_on_none_one': 'Aucune collecte de {b} le {first}.',
        'waste_any': "n'importe quelle poubelle",
        'waste_then': 'Ensuite :',
        'waste_next_each': 'Prochaines collectes :',
        'model_is': "Je suis Yusri. Mon modèle d'IA est {model}, qui tourne sur {where}. Il ne fait que lire les "
                    'photos et comprendre vos mots ; le code calcule chaque réponse à partir de vos données. Vous pouvez le changer sous Plus, Réglages, Modèle IA.',
        'model_here': 'cet ordinateur',
        'model_on_server': 'le serveur IA à {a}',
        'missed': 'Toujours en attente du {first} au {last} :',
        'missed_none': "Rien n'a été oublié du {first} au {last}.",
        'missed_older': '{n} tâches plus anciennes sont aussi toujours en attente.',
        'missed_older_one': '1 tâche plus ancienne est aussi toujours en attente.',
        'missed_all': 'Tâches dont le jour est passé, toujours en attente :',
        'missed_all_none': "Aucune tâche n'a dépassé son jour.",
        'stores_top': 'Vous faites le plus de courses chez {store} : {n}, {period}.',
        'stores_none': "Aucun ticket enregistré pour l'instant.",
        'receipts_n': '{n} tickets',
        'receipts_one': '1 ticket',
        'last_trip': 'Vos dernières courses : le {d} chez {store}, {money}.',
        'before_that': 'Avant cela :',
        'kids_span': 'Pour les enfants, du {first} au {last} :',
        'is_today': "aujourd'hui",
        'is_tomorrow': 'demain',
        'and': 'et',
        'guide_more': "Plus dans l'aide de Yusri",
        'guide_note': "Rédigé par l'IA d'après le guide de Yusri. Affiche ce que dit le guide",
        'features': 'Voici tout ce que Yusri sait faire. Demandez comment fonctionne chaque chose, par exemple : '
                    'comment fonctionne la collecte des poubelles ?',
        'kids_not_listed': "{n} n'a pas de liste sur la page Enfants. Ajoutez-en une sous Plus, Enfants.",
        'waste_who': '{n} sort les poubelles.',
        'waste_who_many': '{n} sortent les poubelles.',
        'waste_who_family': 'Toute la famille sort les poubelles : choisissez qui sous Plus, Collecte des poubelles, '
                            'Réglages.',
        'kids_none_saved': "Pas encore de liste d'enfant. Ajoutez-en une sous Plus, Enfants.",
        'kids_head': "D'après la page Enfants. C'est votre médecin qui décide :",
        'kids_nothing': 'Rien à faire ni à venir',
        'kid_due': 'À faire maintenant',
        'kid_book': 'Moment de prendre rendez-vous',
        'kid_later': 'À venir',
        'routine_word': 'Routine',
        'routine_done': 'fait',
        'routine_open': 'pas encore fait',
        'routine_part': '{a} sur {b} faites',
        'routine_days': '{n} jours prévus, {a} faits',
        'bins_out': 'Collecte des poubelles : {b}',
        'routine_head': 'Vos routines, de {first} à {last} :',
        'routine_of': '{a} sur {b} jours planifiés faits',
        'routine_of_times': '{a} fois sur {b} prévues faites',
        'routine_no_plan': "Rien n'était prévu",
        'routine_plus': 'plus {n} en plus',
        'routine_unknown': 'Je ne trouve aucune routine nommée {name}.',
        'daily_head': 'Réglé pour tous les jours ({n}) :',
        'daily_head_for': 'Réglé pour {name} tous les jours ({n}) :',
        'daily_none': "Rien n'est réglé pour tous les jours. Choisissez Tous les jours sur une routine sous Plus, "
                      'Routines.',
        'daily_none_for': "Rien n'est réglé pour {name} tous les jours.",
        'hours': 'h',
        'minutes': 'min',
        'on_list': 'Ouvrir la liste de courses',
        'tasks': 'Tâches en cours :',
        'tasks_none': 'Aucune tâche en cours.',
        'plan': '{first} à {last} :',
        'plan_one': '{first} :',
        'plan_none': 'Rien de prévu.',
        'overdue': 'En retard',
        'no_date': 'Pas encore de date',
        'open_calendar': 'Ouvrir le calendrier',
        'everyone': 'Tout le monde',
        'spent': '{what} : {money} sur {n} tickets.',
        'spent_one': '{what} : {money} sur 1 ticket.',
        'spent_none': '{what} : rien sur aucun ticket.',
        'spending': 'Dépenses',
        'at': 'à {store}',
        'by_category': 'Dépenses par catégorie, {period} :',
        'price': 'Prix payés pour {name} :',
        'all_time': 'depuis le début',
        'open_stats': 'Ouvrir les statistiques',
        'cat_food': 'alimentation',
        'cat_drinks': 'boissons',
        'cat_household': 'maison',
        'cat_medicine': 'médicaments',
        'cat_hygiene': 'hygiène',
        'photos_count': '{count} photos dans {albums} albums ; {featured} mises en avant.',
        'no_timed': "Aucun rendez-vous à heure fixe n'est à venir.",
        'next_event': 'Prochainement : {title} le {day} à {time} pour {owners}.'},
 'es': {'bare_reply': '¡Con gusto! ¿Qué quieres? Haz una pregunta completa, por ejemplo: ¿qué hay esta semana? O: '
                      '¿qué tenemos que comprar?',
        'hello': '¡Hola! Soy Yusri, tu asistente para el hogar familiar. Pídeme, por ejemplo: ¿qué caduca esta '
                 'semana? O: ¿qué hay hoy?',
        'hello_named': '¡Hola {name}! Soy Yusri, tu asistente para el hogar familiar. Pídeme, por ejemplo: ¿qué '
                       'caduca esta semana? O: ¿qué hay hoy?',
        'out': 'No puedo ayudar con preguntas médicas ni con esa solicitud.',
        'chat_note': 'De la IA, con tus datos y su propio conocimiento, sin internet. Puede equivocarse.',
        'advice_note': 'Ideas de la IA, basadas en tus datos. Compruébalas.',
        'advice_unsure': 'No puedo responder a eso con fiabilidad a partir de tus datos. Prueba a preguntar algo más '
                         'concreto.',
        'add_stock': 'Añadir a existencias',
        'used': 'Marcar como usado',
        'thrown': 'Marcar como tirado',
        'add_shopping': 'Añadir a la lista de la compra',
        'add_task': 'Añadir una tarea',
        'add_event': 'Añadir al calendario',
        'set_note': 'Guardar una nota',
        'check': 'Comprueba esto y luego confirma.',
        'check_each': 'Comprueba cada uno y luego confírmalo.',
        'which': '¿A cuál te refieres?',
        'which_product': '¿A qué producto te refieres?',
        'not_found': 'No encuentro {name} en existencias.',
        'left': '{q} en existencias',
        'no_prices': 'Aún no hay tickets con precio para {name}.',
        'expiring': 'Caduca antes del {d}:',
        'expiring_none': 'No caduca nada antes del {d}.',
        'expired': 'Caducados:',
        'expired_none': 'Nada ha caducado.',
        'low': 'Queda poco de:',
        'low_none': 'No queda poco de nada.',
        'has': 'Tienes {q} {name}.',
        'stock': 'En existencias:',
        'stock_none': 'Las existencias están vacías.',
        'list': 'En la lista:',
        'list_none': 'La lista de la compra está vacía.',
        'list_at': 'En {m}:',
        'list_at_none': 'No hay nada en la lista para {m}.',
        'suggest': 'Probablemente necesario:',
        'next': 'Próximo día de compra: {d} (dentro de {n} días).',
        'next_one': 'Próximo día de compra: {d} (mañana).',
        'runs_out': 'Se agota hacia el {d}',
        'country': 'El país de tu hogar es {n}: los tickets se leen en {l}, y el dinero está en {s}. Un '
                   'administrador lo cambia en Más, Ajustes, País y moneda.',
        'country_other': 'Tu hogar está ajustado a otro país: los tickets se leen tal como están impresos, y el '
                         'dinero está en {s}. Un administrador lo cambia en Más, Ajustes, País y moneda.',
        'lang_de': 'Alemán',
        'lang_en': 'Inglés',
        'lang_fr': 'Francés',
        'lang_es': 'Español',
        'lang_ar': 'Árabe',
        'devices_none': 'Este dispositivo no tiene ninguna sesión iniciada. Toca tu nombre arriba para elegir quién '
                        'eres.',
        'devices_here': 'Solo tienes la sesión iniciada en este dispositivo.',
        'devices_one': 'Tienes la sesión iniciada en este dispositivo y en 1 más. Para cerrarla, abre Más, Ajustes, Mi '
                       'perfil, Tus dispositivos, Cerrar sesión en otros dispositivos.',
        'devices_many': 'Tienes la sesión iniciada en este dispositivo y en {n} más. Para cerrarlas, abre Más, Ajustes, Mi '
                        'perfil, Tus dispositivos, Cerrar sesión en otros dispositivos.',
        'storage_head': 'Yusri usa {total} en este ordenador. {free} de {disk} siguen libres en su disco.',
        'storage_head_only': 'Yusri usa {total} en este ordenador.',
        'storage_admin': 'Solo un administrador ve cuánto espacio ocupa Yusri, en Más, Ajustes, Datos y copias de seguridad.',
        'storage_folder': 'Carpeta de datos',
        'storage_p_database': 'Tus datos (base de datos)',
        'storage_p_market': 'Datos del mercado, dentro de la base de datos',
        'storage_p_backups': 'Copias de seguridad: {n}, se conservan las últimas {k}',
        'storage_p_before_update': 'Copias antes de actualizaciones: {n}',
        'storage_p_import': 'Archivos que has traído',
        'storage_p_exports': 'Exportaciones',
        'storage_p_training': 'Datos de entrenamiento',
        'training_is_off': 'Los datos de entrenamiento están desactivados: Yusri no recoge nada para el ajuste fino '
                           'y no guarda fotos de tickets. Un administrador puede activarlos en Más, Ajustes, Datos y copias '
                           'de seguridad, Datos de entrenamiento.',
        'training_is_on': 'Los datos de entrenamiento están activados: {q} preguntas revisadas de unas {w}, {r} '
                          'fotos de tickets guardadas ({s}). Se quedan en este ordenador, nunca en copias de '
                          'seguridad ni exportaciones.',
        'storage_p_other': 'Otros archivos',
        'storage_p_app': 'La propia aplicación',
        'storage_copy': 'Segunda copia de las copias de seguridad',
        'con_head': 'Tus contratos cuestan {m} al mes, {y} al año. Según lo que has anotado, sin consejos:',
        'con_none': 'Aún no hay contratos guardados. Añádelos en Más, Contratos.',
        'con_child': 'Los contratos son solo para adultos.',
        'pc_ask_head': 'Podrías ahorrar unos {n} € al año, si los precios se mantienen. Más barato en otro sitio:',
        'pc_ask_head_small': 'Más barato en otro sitio, aunque por poco:',
        'pc_ask_year': 'unas {n} € al año',
        'pc_ask_none': 'Ya compras barato lo que conocen los datos del mercado.',
        'pc_ask_maybe': 'Aún no hay nada seguro que comparar, pero {n} de tus productos quizá estén en la lista de precios con un nombre algo distinto. Abre Comparación de precios y responde: ¿Es el mismo artículo?',
        'pc_ask_euro': "La comparación de precios solo compara tickets en euros, y aquí no hay ninguno. Los tickets en "
                       "otra moneda no se pueden comparar.",
        'pc_ask_empty': 'Aún no hay nada que comparar. Importa una lista de precios en Más, Ajustes, Datos y copias de '
                        'seguridad, Datos del mercado, y escanea tus tickets.',
        'con_by': 'último día para cancelar: {d}',
        'con_missing': 'último día desconocido: añade el fin del plazo y el preaviso',
        'con_cancelled': 'cancelado, termina el {d}',
        'con_cancelled_open': 'cancelado, sin fecha de fin guardada',
        'con_expires': 'caduca el {d}',
        'con_month': 'un mes',
        'con_quarter': 'un trimestre',
        'con_half': 'cada seis meses',
        'con_year': 'un año',
        'child_never': 'Eso es solo para adultos. Pregúntale a un padre o una madre.',
        'ran_out': 'Agotado',
        'low_item': 'Queda poco',
        'sure_until': 'unas {n} por semana, con un 90 % de certeza de que dura hasta el {d}',
        'routine_none': 'Aún no hay rutinas. Añade una en Más, Rutinas.',
        'waste_none': 'Aún no hay fechas de recogida guardadas. Lee el calendario de tu empresa de recogida en Más, '
                      'Recogida de los contenedores.',
        'waste_next': 'Próxima recogida: {d}, {b}.',
        'waste_next_bin': '{b} se recoge el {d}.',
        'waste_on': 'Recogida del {first} al {last}:',
        'waste_on_one': 'Recogida el {first}:',
        'waste_on_none': 'Sin recogida de {b} del {first} al {last}.',
        'waste_on_none_one': 'Sin recogida de {b} el {first}.',
        'waste_any': 'cualquier contenedor',
        'waste_then': 'Luego:',
        'waste_next_each': 'Próximas recogidas:',
        'model_is': 'Soy Yusri. Mi modelo de IA es {model}, y se ejecuta en {where}. Solo lee fotos y entiende tus '
                    'palabras; el código calcula cada respuesta con tus datos. Puedes cambiarlo en Más, Ajustes, Modelo de '
                    'IA.',
        'model_here': 'este ordenador',
        'model_on_server': 'el servidor de IA en {a}',
        'missed': 'Aún pendiente del {first} al {last}:',
        'missed_none': 'No se ha dejado nada del {first} al {last}.',
        'missed_older': 'También siguen pendientes {n} tareas más antiguas.',
        'missed_older_one': 'También sigue pendiente 1 tarea más antigua.',
        'missed_all': 'Tareas cuyo día ya pasó y siguen pendientes:',
        'missed_all_none': 'Ninguna tarea ha pasado de su día.',
        'stores_top': 'Donde más compras es {store}: {n}, {period}.',
        'stores_none': 'Aún no hay tickets guardados.',
        'receipts_n': '{n} tickets',
        'receipts_one': '1 ticket',
        'last_trip': 'Tu última compra: el {d} en {store}, {money}.',
        'before_that': 'Antes de eso:',
        'kids_span': 'Para los niños, del {first} al {last}:',
        'is_today': 'hoy',
        'is_tomorrow': 'mañana',
        'and': 'y',
        'guide_more': "Más en la ayuda de Yusri",
        'guide_note': 'Redactado por la IA a partir de la guía de Yusri. Muestra lo que dice la guía',
        'features': 'Esto es todo lo que Yusri sabe hacer. Pregunta cómo funciona cualquier cosa, por ejemplo: ¿cómo '
                    'funciona la recogida de los contenedores?',
        'kids_not_listed': '{n} no tiene lista en la página Niños. Añade una en Más, Niños.',
        'waste_who': '{n} saca los contenedores.',
        'waste_who_many': '{n} sacan los contenedores.',
        'waste_who_family': 'Toda la familia saca los contenedores: elige quién en Más, Contenedores, '
                            'Ajustes.',
        'kids_none_saved': 'Aún no hay lista de ningún niño. Añade una en Más, Niños.',
        'kids_head': 'De la página Niños. Decide tu médico:',
        'kids_nothing': 'Nada pendiente ni próximo',
        'kid_due': 'Toca ahora',
        'kid_book': 'Hora de reservar',
        'kid_later': 'Próximo',
        'routine_word': 'Rutina',
        'routine_done': 'hecha',
        'routine_open': 'aún sin hacer',
        'routine_part': '{a} de {b} hechas',
        'routine_days': '{n} días planificados, {a} realizados',
        'bins_out': 'Recogida de los contenedores: {b}',
        'routine_head': 'Tus rutinas, del {first} al {last}:',
        'routine_of': '{a} de {b} días previstos hechos',
        'routine_of_times': '{a} de {b} veces previstas hechas',
        'routine_no_plan': 'No había nada previsto',
        'routine_plus': 'más {n} extras',
        'routine_unknown': 'No encuentro ninguna rutina llamada {name}.',
        'daily_head': 'Configurado para todos los días ({n}):',
        'daily_head_for': 'Configurado para {name} todos los días ({n}):',
        'daily_none': 'No hay nada configurado para todos los días. Elige Todos los días en una rutina, en Más, '
                      'Rutinas.',
        'daily_none_for': 'No hay nada configurado para {name} todos los días.',
        'hours': 'h',
        'minutes': 'min',
        'on_list': 'Abrir la lista de la compra',
        'tasks': 'Tareas pendientes:',
        'tasks_none': 'No hay tareas pendientes.',
        'plan': '{first} a {last}:',
        'plan_one': '{first}:',
        'plan_none': 'No hay nada previsto.',
        'overdue': 'Atrasado',
        'no_date': 'Sin fecha aún',
        'open_calendar': 'Abrir el calendario',
        'everyone': 'Todos',
        'spent': '{what}: {money} en {n} tickets.',
        'spent_one': '{what}: {money} en 1 ticket.',
        'spent_none': '{what}: nada en ningún ticket.',
        'spending': 'Gastos',
        'at': 'en {store}',
        'by_category': 'Gastos por categoría, {period}:',
        'price': 'Precios pagados para {name}:',
        'all_time': 'desde siempre',
        'open_stats': 'Abrir estadísticas',
        'cat_food': 'alimentos',
        'cat_drinks': 'bebidas',
        'cat_household': 'hogar',
        'cat_medicine': 'medicamentos',
        'cat_hygiene': 'higiene',
        'photos_count': '{count} fotos en {albums} álbumes; {featured} destacadas.',
        'no_timed': 'No hay citas con hora próximas.',
        'next_event': 'Próximamente: {title} el {day} a las {time} para {owners}.'},
 'ar': {'bare_reply': 'بكل سرور! ماذا تريد؟ اطرح سؤالاً كاملاً، مثلاً: ماذا عندنا هذا الأسبوع؟ أو: ماذا نحتاج أن '
                      'نشتري؟',
        'hello': 'مرحباً! أنا يُسري، مساعد بيت عائلتك. اسألني مثلاً: ما الذي تنتهي صلاحيته هذا الأسبوع؟ أو: ماذا '
                 'عندنا اليوم؟',
        'hello_named': 'مرحباً {name}! أنا يُسري، مساعد بيت عائلتك. اسألني مثلاً: ما الذي تنتهي صلاحيته هذا الأسبوع؟ '
                       'أو: ماذا عندنا اليوم؟',
        'out': 'لا أستطيع المساعدة في الأسئلة الطبية أو في هذا الطلب.',
        'chat_note': 'من الذكاء الاصطناعي، اعتماداً على بياناتك ومعرفته الخاصة، دون إنترنت. وقد يخطئ.',
        'advice_note': 'أفكار من الذكاء الاصطناعي بناءً على بياناتك. يُرجى التحقق منها.',
        'advice_unsure': 'لا أستطيع الإجابة عن ذلك بشكل موثوق من بياناتك. جرّب أن تسأل عن شيء أكثر تحديداً.',
        'add_stock': 'إضافة إلى المخزون',
        'used': 'تعليم كمستهلك',
        'thrown': 'تعليم كمرمي',
        'add_shopping': 'إضافة إلى قائمة التسوق',
        'add_task': 'إضافة مهمة',
        'add_event': 'إضافة إلى التقويم',
        'set_note': 'حفظ ملاحظة',
        'check': 'راجع هذا ثم أكّد.',
        'check_each': 'راجع كل واحد ثم أكّده.',
        'which': 'أيها تقصد؟',
        'which_product': 'أي منتج تقصد؟',
        'not_found': 'لا أجد {name} في المخزون.',
        'left': '{q} في المخزون',
        'no_prices': 'لا توجد إيصالات تُظهر سعراً لـ {name} بعد.',
        'expiring': 'تنتهي صلاحيتها حتى {d}:',
        'expiring_none': 'لا شيء تنتهي صلاحيته حتى {d}.',
        'expired': 'منتهية الصلاحية:',
        'expired_none': 'لا شيء منتهي الصلاحية.',
        'low': 'على وشك النفاد:',
        'low_none': 'لا شيء على وشك النفاد.',
        'has': 'لديك {q} من {name}.',
        'stock': 'في المخزون:',
        'stock_none': 'المخزون فارغ.',
        'list': 'في القائمة:',
        'list_none': 'قائمة التسوق فارغة.',
        'list_at': 'في {m}:',
        'list_at_none': 'لا شيء في القائمة لـ {m}.',
        'suggest': 'المطلوب غالباً:',
        'next': 'يوم التسوق القادم: {d} (بعد {n} أيام).',
        'next_one': 'يوم التسوق القادم: {d} (غداً).',
        'runs_out': 'ينفد تقريباً في {d}',
        'country': 'دولة بيتك هي {n}: تُقرأ الإيصالات بلغة {l}، والمال بـ {s}. ويغيّرها المشرف من المزيد ← الإعدادات ← البلد والعملة.',
        'country_other': 'بيتك مضبوط على دولة أخرى: تُقرأ الإيصالات كما هي مطبوعة، والمال بـ {s}. ويغيّرها المشرف من '
                         'المزيد ← الإعدادات ← البلد والعملة.',
        'lang_de': 'الألمانية',
        'lang_en': 'الإنجليزية',
        'lang_fr': 'الفرنسية',
        'lang_es': 'الإسبانية',
        'lang_ar': 'العربية',
        'devices_none': 'هذا الجهاز غير مسجّل الدخول باسم أحد. اضغط على اسمك في الأعلى لتختار من أنت.',
        'devices_here': 'أنت مسجّل الدخول على هذا الجهاز فقط.',
        'devices_one': 'أنت مسجّل الدخول على هذا الجهاز وعلى جهاز آخر. لإنهاء ذلك افتح المزيد ← الإعدادات ← ملفي الشخصي ← أجهزتك '
                       '← تسجيل الخروج على الأجهزة الأخرى.',
        'devices_many': 'أنت مسجّل الدخول على هذا الجهاز وعلى {n} أجهزة أخرى. لإنهاء ذلك افتح المزيد ← الإعدادات ← ملفي الشخصي ← '
                        'أجهزتك ← تسجيل الخروج على الأجهزة الأخرى.',
        'storage_head': 'يستخدم يُسري {total} على هذا الحاسوب. وما زال {free} من {disk} متاحاً على قرصه.',
        'storage_head_only': 'يستخدم يُسري {total} على هذا الحاسوب.',
        'storage_admin': 'لا يرى المساحة التي يشغلها يُسري إلا المشرف، من المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي.',
        'storage_folder': 'مجلد البيانات',
        'storage_p_database': 'بياناتك (قاعدة البيانات)',
        'storage_p_market': 'بيانات السوق، داخل قاعدة البيانات',
        'storage_p_backups': 'النسخ الاحتياطية: {n}، ويُحتفظ بآخر {k}',
        'storage_p_before_update': 'نسخ ما قبل التحديث: {n}',
        'storage_p_import': 'ملفات أحضرتها',
        'storage_p_exports': 'التصديرات',
        'storage_p_training': 'بيانات التدريب',
        'training_is_off': 'بيانات التدريب متوقفة: لا يجمع يُسري شيئاً للتدريب الدقيق ولا يحتفظ بصور الإيصالات. '
                           'ويستطيع المشرف تفعيلها من المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي ← بيانات التدريب.',
        'training_is_on': 'بيانات التدريب مفعّلة: {q} سؤالاً مراجَعاً من نحو {w}، و{r} صورة إيصال محفوظة ({s}). '
                          'وتبقى على هذا الحاسوب، ولا تدخل أبداً في النسخ الاحتياطية أو التصديرات.',
        'storage_p_other': 'ملفات أخرى',
        'storage_p_app': 'التطبيق نفسه',
        'storage_copy': 'نسخة ثانية من النسخ الاحتياطية',
        'con_head': 'تكلّفك عقودك {m} في الشهر، و{y} في السنة. من إدخالاتك أنت، دون نصيحة:',
        'con_none': 'لم تُحفظ عقود بعد. أضفها من المزيد ← العقود.',
        'con_child': 'العقود للبالغين فقط.',
        'pc_ask_head': 'يمكنك توفير نحو {n} € في السنة، إذا بقيت الأسعار كما هي. أرخص في مكان آخر:',
        'pc_ask_head_small': 'أرخص في مكان آخر، بفارق بسيط:',
        'pc_ask_year': 'نحو {n} € في السنة',
        'pc_ask_none': 'أنت تشتري بالفعل بسعر جيد ما تعرفه بيانات السوق.',
        'pc_ask_maybe': 'لا يوجد بعد ما يُقارن بيقين، لكن {n} من منتجاتك قد تكون في قائمة الأسعار باسم مختلف قليلاً. افتح مقارنة الأسعار وأجب: هل هذا هو الصنف نفسه؟',
        'pc_ask_euro': "مقارنة الأسعار تشمل الإيصالات باليورو فقط، ولا يوجد منها شيء هنا. لا يمكن مقارنة إيصالات بعملة "
                       "أخرى.",
        'pc_ask_empty': 'لا يوجد ما يُقارن بعد. استورد قائمة أسعار من المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي ← بيانات '
                        'السوق، وصوّر إيصالاتك.',
        'con_by': 'آخر يوم للإلغاء {d}',
        'con_missing': 'آخر يوم غير معروف: أضف تاريخ انتهاء المدة ومدة الإشعار',
        'con_cancelled': 'ملغى، وينتهي {d}',
        'con_cancelled_open': 'ملغى، ولم يُحفظ تاريخ انتهاء',
        'con_expires': 'ينتهي {d}',
        'con_month': 'شهرياً',
        'con_quarter': 'كل ثلاثة أشهر',
        'con_half': 'كل 6 أشهر',
        'con_year': 'سنوياً',
        'child_never': 'هذا للبالغين فقط. اسأل أحد الوالدين.',
        'ran_out': 'نفد',
        'low_item': 'على وشك النفاد',
        'sure_until': 'نحو {n} في الأسبوع، وبثقة 90٪ أنه يكفي حتى {d}',
        'routine_none': 'لا توجد روتينات بعد. أضف واحداً من المزيد ← الروتينات.',
        'waste_none': 'لم تُحفظ مواعيد جمع بعد. اقرأ تقويم شركة النفايات من المزيد ← الحاويات.',
        'waste_next': 'الجمع القادم: {d}، {b}.',
        'waste_next_bin': 'يُجمع {b} في المرة القادمة يوم {d}.',
        'waste_on': 'الجمع من {first} إلى {last}:',
        'waste_on_one': 'الجمع يوم {first}:',
        'waste_on_none': 'لا جمع لـ {b} من {first} إلى {last}.',
        'waste_on_none_one': 'لا جمع لـ {b} يوم {first}.',
        'waste_any': 'أي حاوية',
        'waste_then': 'ثم:',
        'waste_next_each': 'مواعيد الجمع القادمة:',
        'model_is': 'أنا يُسري. نموذج الذكاء الاصطناعي لدي هو {model}، ويعمل على {where}. وهو يقرأ الصور ويفهم كلامك '
                    'فقط؛ أما الكود فيحسب كل إجابة من بياناتك. ويمكنك تغييره من المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي.',
        'model_here': 'هذا الحاسوب',
        'model_on_server': 'خادم الذكاء الاصطناعي على {a}',
        'missed': 'ما زال مفتوحاً من {first} إلى {last}:',
        'missed_none': 'لم يفتك شيء من {first} إلى {last}.',
        'missed_older': 'وهناك {n} مهام أقدم ما زالت مفتوحة أيضاً.',
        'missed_older_one': 'وهناك مهمة أقدم واحدة ما زالت مفتوحة أيضاً.',
        'missed_all': 'مهام تجاوزت يومها وما زالت مفتوحة:',
        'missed_all_none': 'لا توجد مهمة تجاوزت يومها.',
        'stores_top': 'تتسوق أكثر من {store}: {n}، {period}.',
        'stores_none': 'لم تُحفظ إيصالات بعد.',
        'receipts_n': '{n} إيصالات',
        'receipts_one': 'إيصال واحد',
        'last_trip': 'آخر تسوق لك: {d} من {store}، {money}.',
        'before_that': 'قبل ذلك:',
        'kids_span': 'للأطفال، من {first} إلى {last}:',
        'is_today': 'اليوم',
        'is_tomorrow': 'غداً',
        'and': 'و',
        'guide_more': "المزيد من مساعدة يُسري",
        'guide_note': 'صاغه الذكاء الاصطناعي من دليل يُسري. اعرض ما يقوله الدليل',
        'features': 'هذا كل ما يستطيع يُسري فعله. اسأل كيف يعمل أي منه، مثلاً: كيف يعمل جمع الحاويات؟',
        'kids_not_listed': 'ليس لـ {n} قائمة في صفحة الأطفال. أضف واحدة من المزيد ← الأطفال.',
        'waste_who': '{n} يُخرج الحاويات.',
        'waste_who_many': '{n} يُخرجون الحاويات.',
        'waste_who_family': 'العائلة كلها تُخرج الحاويات: اختر من المزيد ← الحاويات ← الإعدادات.',
        'kids_none_saved': 'لا توجد قائمة لأي طفل بعد. أضف واحدة من المزيد ← الأطفال.',
        'kids_head': 'من صفحة الأطفال. وطبيبك هو من يقرر:',
        'kids_nothing': 'لا شيء مستحق أو قادم',
        'kid_due': 'مستحق الآن',
        'kid_book': 'حان وقت الحجز',
        'kid_later': 'التالي',
        'routine_word': 'الروتين',
        'routine_done': 'منجز',
        'routine_open': 'لم يُنجز بعد',
        'routine_part': 'أُنجز {a} من {b}',
        'routine_days': '{n} أيام مخططة، أُنجز {a}',
        'bins_out': 'جمع الحاويات: {b}',
        'routine_head': 'روتيناتك، من {first} إلى {last}:',
        'routine_of': 'أُنجز {a} من {b} أيام مخططة',
        'routine_of_times': 'أُنجز {a} من {b} مرات مخططة',
        'routine_no_plan': 'لم يكن هناك شيء مخطط',
        'routine_plus': 'وإضافة {n} أخرى',
        'routine_unknown': 'لا أجد روتيناً اسمه {name}.',
        'daily_head': 'المضبوط لكل يوم ({n}):',
        'daily_head_for': 'المضبوط لـ {name} كل يوم ({n}):',
        'daily_none': 'لا شيء مضبوط لكل يوم. اختر «كل الأيام» على روتين من المزيد ← الروتينات.',
        'daily_none_for': 'لا شيء مضبوط لـ {name} كل يوم.',
        'hours': 'س',
        'minutes': 'د',
        'on_list': 'فتح قائمة التسوق',
        'tasks': 'المهام المفتوحة:',
        'tasks_none': 'لا توجد مهام مفتوحة.',
        'plan': 'من {first} إلى {last}:',
        'plan_one': '{first}:',
        'plan_none': 'لا شيء مخطط.',
        'overdue': 'متأخرة',
        'no_date': 'بدون تاريخ بعد',
        'open_calendar': 'فتح التقويم',
        'everyone': 'الجميع',
        'spent': '{what}: {money} في {n} إيصالات.',
        'spent_one': '{what}: {money} في إيصال واحد.',
        'spent_none': '{what}: لا شيء في أي إيصال.',
        'spending': 'الإنفاق',
        'at': 'في {store}',
        'by_category': 'الإنفاق حسب الفئة، {period}:',
        'price': 'الأسعار المدفوعة لـ {name}:',
        'all_time': 'كل الأوقات',
        'open_stats': 'فتح الإحصائيات',
        'cat_food': 'الطعام',
        'cat_drinks': 'المشروبات',
        'cat_household': 'مستلزمات المنزل',
        'cat_medicine': 'الأدوية',
        'cat_hygiene': 'النظافة الشخصية',
        'photos_count': '{count} صور في {albums} ألبومات؛ منها {featured} مميّزة.',
        'no_timed': 'لا توجد مواعيد قادمة محددة الوقت.',
        'next_event': 'التالي: {title} يوم {day} الساعة {time} لـ {owners}.'}}

HELP_EXTRA = {'fr': {'photos': ("L'écran de veille photo affiche vos photos préférées quand le calendrier est inactif.",
                   ['Un administrateur ouvre Plus → Réglages → Écran de veille photo. Importer des photos est le bouton '
                    "principal de la barre d'outils ; Nouvel album crée un album. JPEG, PNG, WebP et HEIC sont "
                    "acceptés, jusqu'à 25 Mo et 60 mégapixels par image, avec 1 000 photos et 512 Mo au maximum "
                    'après redimensionnement. Les copies normalisées restent sur votre serveur, sans métadonnées '
                    "d'origine et sans servir à l'entraînement de l'IA ; les doublons ne sont gardés qu'une fois.",
                    "Choisissez un album au-dessus de la grille ; changer d'album vide la sélection. Album ⋯ propose "
                    'Renommer et Supprimer ; supprimer un album garde ses photos. Sélectionnez des photos une à une '
                    'ou touchez Sélectionner les photos affichées : la barre de sélection apparaît avec Ajouter à '
                    "l'album, Plus et Effacer la sélection. Plus permet d'afficher ou de masquer les photos choisies "
                    "dans l'écran de veille, de les retirer de l'album en cours ou de les supprimer après "
                    "confirmation. Supprimer toutes les photos se trouve directement dans la barre d'outils et "
                    'demande une confirmation.',
                    "Le filtre trie par nom, par plus récent d'abord ou selon un ordre manuel. Réorganiser active "
                    "l'ordre manuel et fait apparaître des poignées : déposez une poignée sur une autre photo pour "
                    'la déplacer à cet endroit. Monter et Descendre donnent le même ordre enregistré avec un clavier '
                    "ou sur un téléphone. Terminer la réorganisation masque les commandes. Le choix d'album et de "
                    'tri est conservé pendant que vous gérez les photos.',
                    "Ouvrez Réglages de lecture et aperçu pour activer l'écran de veille sur cet appareil, puis "
                    "choisissez les minutes d'inactivité, les secondes par photo, le mode aléatoire et les albums "
                    "mis en avant. Utiliser toutes les photos mises en avant efface le choix d'album. L'aperçu "
                    "démarre aussitôt ; l'affichage automatique ne démarre que sur un calendrier inactif, avec un "
                    'adulte connecté et sans boîte de dialogue ni champ actif. Un toucher ou une touche le quitte. '
                    "C'est votre appareil qui gère la mise en veille de l'écran.",
                    'Les sauvegardes, y compris celles que vous déplacez, contiennent les photos et les albums. '
                    'Supprimer des photos ne réécrit pas les anciennes sauvegardes. Les scans de tickets et de '
                    "documents n'entrent jamais tout seuls dans cette bibliothèque. Les enfants et les appareils "
                    "déconnectés n'ont pas accès aux photos ; seuls les administrateurs gèrent la bibliothèque."]),
        'imports': ('Importer un planning transforme un fichier que vous apportez en entrées du calendrier : le '
                    "planning de saison d'un club, l'année de la crèche, l'export d'un calendrier de téléphone.",
                    ["Ouvrez Calendrier puis Importer, ou Importer un planning sur la page d'un enfant. Choisissez "
                     'un fichier CSV ou TSV (un tableau avec une colonne de dates), un fichier de calendrier .ics ou '
                     'un .zip de ces fichiers, plusieurs à la fois si vous voulez, et donnez un nom au planning, par '
                     'exemple Club de football.',
                     'Depuis un téléphone : Google Agenda (et la plupart des téléphones Android) exporte un .zip sur '
                     "calendar.google.com, sous Paramètres, Importer et exporter ; un calendrier iPhone s'exporte "
                     'depuis un Mac dans Calendrier, Fichier, Exporter ; Outlook sous Windows utilise Fichier, '
                     "Enregistrer le calendrier. Les entrées terminées depuis plus d'un mois sont écartées, les "
                     "heures d'autres fuseaux sont converties à votre heure, et les répétitions suivent. Une "
                     'répétition que Yusri ne peut pas garder telle quelle, comme une semaine sur deux, arrive sous '
                     "forme de dates pour l'année à venir. Inclure l'année passée apporte aussi la dernière année, "
                     "et avec plusieurs calendriers vous choisissez la personne et ce qu'ils deviennent, calendrier "
                     'par calendrier.',
                     "Chaque ligne est affichée avec la ligne d'origine. Pour chacune, choisissez Événement, Tâche, "
                     "Rappel, Routine, Événement et rappel, ou Sauter, et pour qui. Yusri propose un choix d'après "
                     "l'allure de la ligne : un jour de fermeture devient un événement avec un rappel 14 jours avant "
                     'pour organiser la garde, une chose à apporter un rappel la veille au soir, une échéance une '
                     'tâche due ce jour-là.',
                     "Choisir pour tous d'un même type change toutes les lignes de ce type d'un coup, et pour un "
                     "rappel combien de jours avant. Rien n'est enregistré avant que vous touchiez Enregistrer ; "
                     'tout est alors enregistré ensemble.',
                     'Pour qui accepte une ou plusieurs personnes, par exemple les deux parents pour un planning '
                     "scolaire ; sans choix, c'est tout le monde. Chaque date indique pour qui elle est : touchez le "
                     "crayon à côté pour choisir d'autres personnes pour cette date seulement. Une routine est pour "
                     "une personne ou pour tous : une ligne de routine avec plusieurs personnes n'est donc pas "
                     "enregistrée tant que vous n'en choisissez pas une seule ou que vous n'en faites pas un "
                     'événement.',
                     'La prochaine fois que vous importez le même planning sous le même nom, Yusri se souvient de '
                     'ses personnes et de vos choix, et montre ce qui est nouveau, ce qui a changé et ce qui a '
                     'disparu. Les lignes identiques sont ignorées, et celles qui ont disparu peuvent être retirées '
                     'avec leurs rappels.',
                     "Dans le calendrier, Issu d'un planning montre seulement ce qu'un planning a apporté.",
                     'Un PDF ou une photo, choisi seul, est lu page par page. Dans un PDF avec du texte, le code '
                     "trouve chaque date et l'IA écrit les lignes ; une date donnée par l'IA qui ne figure pas dans "
                     'le fichier est signalée et ignorée, tout comme un jour de la semaine qui ne correspond pas. '
                     'Sur plusieurs jours, comme une semaine de vacances, la date de fin vient du fichier même si '
                     "l'IA ne lit que le premier jour, et la ligne indique Date de fin tirée du fichier. Sans l'IA, "
                     'un PDF avec du texte donne quand même une ligne par date. Un scan ou une photo a besoin de '
                     "l'IA : vérifiez chaque date sur le papier.",
                     "Rien n'est récupéré sur internet : vous apportez le fichier, et il n'est jamais conservé."]),
        'kids': ('Enfants liste, pour chaque enfant, les bilans, les contrôles dentaires, les vaccins et ses propres '
                 'activités, avec un rappel pour prendre chaque rendez-vous.',
                 ['Ouvrez Plus, puis Enfants, et touchez Ajouter un enfant. Saisissez son prénom et sa date de '
                  'naissance. Cochez Je vérifierai moi-même toutes les dates : les dates sont calculées ou lues et '
                  'peuvent être fausses ou manquer ; vous, les parents, les comparez donc avec le Kinderheft, le '
                  "Kinderpass du dentiste et l'Impfpass, et vous les corrigez.",
                  "Un administrateur peut supprimer un enfant entièrement avec "
                  "Supprimer entièrement l'enfant, derrière les trois points en haut de sa page"
                  " : la liste de ce qui disparaît pour de bon et de ce qui reste s'affiche, et le prénom de "
                  "l'enfant est demandé. Retirer la liste de cet enfant ne retire que ses listes.",
                  'Quand Yusri connaît le calendrier du pays du foyer, il le remplit à partir de la date de '
                  "naissance. Pour l'Allemagne, cela va de U1 à J2, avec les contrôles dentaires FU puis tous les 6 "
                  "mois, et une ligne par dose de vaccin ; les doses d'une même visite partagent un rappel. "
                  "L'Allemagne est pour l'instant le seul pays avec un calendrier prêt : ailleurs rien n'est rempli, "
                  "car appliquer les dates d'un pays à un autre serait faux. L'enfant commence alors avec des listes "
                  'vides, et la famille ajoute ses propres lignes ou scanne une page de carnet et confirme ce qui a '
                  "été trouvé. Chaque ligne peut être modifiée ou retirée : c'est votre médecin qui décide.",
                  'Chaque ligne reçoit une tâche pour prendre rendez-vous, quelques jours avant le début de sa '
                  'période : 90 jours, sauf si vous le changez sur la page Enfants. Chaque ligne peut avoir son '
                  "propre nombre. Elle apparaît sur l'Accueil de tout le monde, pas seulement celui de l'enfant.",
                  "Touchez la coche quand c'est fait et choisissez la date. Une ligne qui se répète, comme le "
                  'dentiste tous les 6 mois, repart de cette date. '
                  "Pour corriger une date enregistrée, touchez la ligne et modifiez ou videz Fait le. Supprimer est derrière ses trois points."
                  ' Les lignes retirées sont rangées sous '
                  "Lignes retirées en bas de la page de l'enfant : Remettre en remet une, avec sa date de "
                  'réalisation, et la corbeille en supprime une définitivement, avec ses dates. Une date scannée '
                  "pour une ligne retirée propose aussi Remettre, pour qu'elle retrouve sa propre liste. Une ligne "
                  "que vous ne ferez pas, comme un vaccin déconseillé par le médecin ou fait à l'étranger, peut "
                  'rester sur la liste en Non planifié : choisissez Non planifié derrière ses trois points, avec un '
                  "motif si vous voulez. Elle est grisée, n'a pas de rappel et n'est pas comptée comme manquée. "
                  'Planifier à nouveau annule cela, et une date de réalisation enregistrée plus tard pour elle '
                  'compte comme faite.',
                  'Scanner un carnet est facultatif : Yusri liste déjà les bilans habituels, les contrôles dentaires '
                  'et les vaccins à partir de la date de naissance, avec des rappels. Un scan évite seulement de '
                  "recopier des dates déjà écrites, par exemple celles d'avant que vous commenciez avec Yusri. Rien "
                  "n'est ajouté ni supprimé tout seul : un vaccin lu dans l'Impfpass va à la dose listée à laquelle "
                  'il correspond, la première ouverte de sa série, et quand vous enregistrez, cette dose est faite à '
                  'la date du carnet et son rappel de rendez-vous disparaît. Un vaccin sans ligne correspondante '
                  'peut être ajouté comme nouvelle ligne ou ignoré ; les doses absentes du carnet restent ouvertes '
                  'avec leurs rappels.',
                  "Scanner le carnet, sur la page de l'enfant, lit le prénom, la date de naissance et les dates du "
                  "Kinderheft, du Kinderpass du dentiste ou de l'Impfpass, ainsi que les vignettes de vaccin. Cela "
                  "prend environ une demi-minute, une page d'Impfpass environ une minute, et vous pouvez passer à "
                  "une autre page ou application entre-temps : Yusri continue de lire, et la page s'ouvre quand vous "
                  "revenez sur l'enfant. Une page d'Impfpass est lue deux fois, la seconde seulement sur sa page de "
                  'gauche, ce qui retrouve davantage de vignettes ; une ligne sur laquelle les deux lectures '
                  'divergent est marquée à vérifier. Le code attribue chaque vaccin à la prochaine dose ouverte. '
                  "Vous vérifiez chaque ligne avant l'enregistrement, et la photo n'est pas conservée.",
                  "Ajouter un enfant peut remplir le prénom et la date de naissance à partir d'une photo du carnet.",
                  'Ajouter une activité propre sert pour tout le reste, comme un cours de natation ou une '
                  "inscription à l'école, par date ou par âge.",
                  'Réservé permet de transformer la tâche de rappel en rendez-vous dans le calendrier.']),
        'waste': ('La collecte des poubelles lit le calendrier de votre service de collecte et vous rappelle la '
                  'veille au soir.',
                  ["Ouvrez Plus, puis Poubelles. "
                  "Touchez d'abord Poubelles et rappels, le bouton de réglages à côté du + :"
                  " choisissez votre service, "
                   'cochez les poubelles pour lesquelles vous voulez un rappel, et qui les sort : une ou plusieurs '
                   "personnes, ou tout le monde. L'alerte sur le téléphone y règle l'heure à laquelle les téléphones "
                   'sonnent pour tous les jours de collecte à la fois, et seuls les liens de calendrier des '
                   'personnes choisies reçoivent les jours de collecte.',
                   "Touchez + puis Lire un calendrier (tant qu'il n'y a aucune date, le bouton est sur la page) et choisissez"
                   " le PDF du service, comme l'Entsorgungskalender d'ALBA. "
                   "Le code lit exactement chaque image de poubelle. Une photo est lue par l'IA et fonctionne mieux "
                   'avec un mois par photo.',
                   "Vous vérifiez chaque ligne avant d'enregistrer : décochez-la, ou changez la date ou la poubelle. "
                   "Revérifier avec l'IA examine un PDF mois par mois et marque les endroits où elle voit autre "
                   'chose.',
                   'Chaque jour de collecte avec une poubelle choisie reçoit une tâche la veille, par exemple Sortir '
                   "les déchets organiques et la poubelle jaune. Elle apparaît sur l'Accueil et dans le Calendrier.",
                   "Chaque couleur doit correspondre à l'image de la poubelle dans le calendrier de votre service. "
                   'Changez les couleurs et les noms, ou ajoutez une poubelle, sous Poubelles et rappels.',
                   "Touchez une collecte pour la modifier ; Supprimer est derrière ses trois points. Lire le calendrier de "
                   "l'année suivante avec Remplacer coché remplace les jours à venir."]),
        'contracts': ("Contrats garde ce que vous payez régulièrement, jusqu'à quand, et si vous avez résilié, ainsi "
                      'que les papiers qui expirent et les garanties.',
                      ['Ouvrez Plus, puis Contrats. En haut, vous voyez ce que coûtent vos contrats en cours par '
                       'mois et par an.',
                       "Touchez + puis Saisir pour ajouter un contrat de salle de sport, d'internet, de mobile, de "
                       "streaming, d'énergie, d'assurance ou de caisse maladie : le prix et la fréquence de "
                       'paiement, le début, la fin de la période en cours, le nombre de mois de renouvellement et le '
                       "préavis, tels qu'ils figurent dans votre contrat.",
                       "Ou touchez + puis Scanner et choisissez une photo ou un PDF du contrat. L'IA ne remplit que ce "
                       "qu'elle trouve sur la page ; vérifiez chaque champ avant d'enregistrer. Le fichier n'est pas "
                       'conservé.',
                       'Yusri calcule le dernier jour pour résilier à partir de vos propres dates : la fin de la '
                       "période moins le préavis. S'il manque quelque chose, il vous demande de l'ajouter au lieu de "
                       'deviner. Vous pouvez aussi saisir vous-même le dernier jour.',
                       'Yusri ne connaît aucune règle juridique et ne donne aucun conseil : il ne dit ni si ni '
                       "comment résilier, et il n'écrit aucun courrier. Chaque fournisseur a sa façon de faire, par "
                       'téléphone, e-mail, courrier ou en ligne.',
                       "À moins de 30 jours d'un dernier jour, le contrat s'affiche en rouge, sur l'Accueil et dans "
                       'le calendrier de votre téléphone si vous vous y êtes abonné.',
                       "Sur un contrat, Prix enregistre un nouveau prix à partir d'une date ; les anciens restent "
                       "dans l'historique. Résilié note le jour, la façon, la date de fin et si le fournisseur l'a "
                       'confirmé. Modifier change ce que vous avez enregistré, pour les contrats comme pour les papiers et les garanties. Plus le termine ou le supprime.',
                       "Les papiers (carte d'identité, passeport, permis de conduire, titre de séjour, contrôle "
                       "technique) s'ajoutent avec Saisir, avec leur date d'expiration et le nombre de mois avant "
                       'lequel vous voulez un rappel.',
                       "Une garantie part d'un ticket : ouvrez Achats, ouvrez le ticket, touchez Garder pour la "
                       'garantie et choisissez la ligne. Sa date de fin est remplie à deux ans après la date du '
                       'ticket et peut être modifiée.',
                       'Coûts par an, tout en haut, montre ce que chaque contrat a coûté sur un an, avec un CSV pour vos propres papiers. '
                       "Statistiques montre les coûts des contrats à part des courses : rien n'est compté deux fois.",
                       'Demandez-moi, par exemple : quels contrats avons-nous ? ou quand puis-je résilier la salle '
                       "de sport ? Je réponds d'après ce que vous avez enregistré, jamais avec un conseil juridique.",
                       'Les enfants ne voient jamais les contrats, les papiers ni les prix.']),
        'names': ('Produits, sous Plus, a deux onglets : les produits, tous ceux déjà enregistrés, et Noms '
                  '(autrefois Traduction du stock), '
                  "qui garde chaque produit et chaque catégorie dans les deux langues de votre foyer, pour"
                  ' que chacun lise dans sa propre langue.',
                  ["Ouvrez Plus, puis Produits, puis l'onglet Noms. "
                  "Sur un écran étroit, touchez un nom pour l'ouvrir. Saisissez dans l'une ou l'autre case pour le corriger ; Yusri garde votre version.",
                   'Vos propres catégories sont dans la même liste, marquées Votre propre catégorie, et fonctionnent '
                   "pareil. Ce sont les mots que vos tickets ont apportés, comme Blumen ou École, qui s'écrivaient "
                   'autrefois de la même façon dans les deux langues. Une catégorie garde le mot sous lequel elle a '
                   'été enregistrée, car chaque produit et chaque ligne de ticket y renvoie : seul ce que vous lisez '
                   "change, et il n'y a pas de corbeille sur sa ligne.",
                   'Toutes les catégories sont listées, quelle que soit la façon dont elles sont arrivées. Les six '
                   'propres à Yusri (Alimentation, Boissons, Maison, Médicaments, Hygiène, Autre) sont marquées '
                   'Catégorie propre à Yusri : ce sont les mots de Yusri dans les deux langues, leurs cases sont '
                   "donc en lecture seule et n'ont pas de bouton de traduction.",
                   'Sous Filtrer, Tout, Produits, Catégories, Identique et Non utilisé filtrent la liste. Identique '
                   'montre les noms écrits pareil dans les deux langues, comme Fool | Fool ; ils viennent en '
                   "premier. Non utilisé montre les noms qu'aucun produit, aucune ligne de ticket ni aucun article "
                   "de liste ouverte n'utilise plus, pour qu'ils puissent disparaître.",
                   'Sous Ticket, vous voyez toutes les façons dont chaque produit a été imprimé sur vos '
                   'tickets, avec les mots du ticket, jamais traduits. Touchez un texte pour corriger une mauvaise '
                   'lecture et appuyez sur Entrée : le ticket garde ce qui a été lu, la page montre votre '
                   "correction, et le prochain ticket retrouve le produit avec l'une ou l'autre orthographe. Un nom "
                   "qui n'est que le texte d'un ticket, comme SULANINEN, compte comme utilisé.",
                   'Chaque nom a un bouton de traduction à côté de sa note. Il traduit ce qui se trouve dans les '
                   "cases à l'instant, même une saisie non enregistrée : d'abord un nom enregistré presque "
                   "identique, comme Zwiebeln pour Zwieblen, sinon l'IA. Si cela convient déjà, il indique Convient "
                   'tel quel.',
                   'La coche accepte la suggestion ; un doublon mal orthographié rejoint le bon nom. Le x la refuse. '
                   "Rien n'est enregistré : chaque toucher traduit donc de nouveau, et un second toucher demande une "
                   'autre formulation. Enregistrer un nom conserve votre recherche et votre position.',
                   'La corbeille ne retire que la traduction, et un nom encore utilisé est traduit de nouveau.']),
        'routines': ('Routines suit ce que vous faites régulièrement, comme le sport ou la lecture.',
                     ['Ouvrez Plus, puis Routines, touchez + et choisissez Votre propre routine. Tous les jours choisit toute la '
                      "semaine d'un coup. Sur l'Accueil, Petites victoires montre les étoiles de chaque enfant et la "
                      "distance qui reste jusqu'à la prochaine récompense, seulement pour les enfants qui ont une "
                      'routine rapportant des étoiles.',
                      "Donnez-lui un nom et choisissez les jours. Les semaines, l'heure et la durée sont "
                      'facultatives.',
                      'Une routine de Yusri démarre avec 1 étoile par coche, une routine que vous créez vous-même '
                      'avec 0. Changez Étoiles par coche dans la routine ; 0 veut dire aucune. Un nouveau nombre '
                      'compte pour les coches pas encore faites ; celles déjà faites gardent leurs étoiles.',
                      'Si cela arrive plusieurs fois par jour, touchez Ajouter une heure pour chacune.',
                      "Une routine d'enfant apparaît sur l'Accueil de chaque parent, et l'un ou l'autre peut la "
                      'cocher.',
                      'Chaque activité illustrée, y compris Nettoyage, Douche et Se lever, est disponible pour '
                      "chaque personne, sans filtre d'âge ; les adultes peuvent aussi choisir des activités "
                      "ménagères générales pour n'importe quel compte. Ouvrez la carte Routines d'une personne pour "
                      'choisir des illustrations vertes, roses ou bleues avec les petits boutons ronds à côté des '
                      'actions de la routine, gérer ses routines et voir les récompenses des enfants. Le choix de '
                      "l'illustration est indépendant du genre, de l'icône du compte et de la couleur du calendrier.",
                      "L'Accueil a une carte Routines facultative avec des colonnes défilantes pour les personnes "
                      "choisies qui ont quelque chose à faire ce jour-là. Les autres routines s'affichent par "
                      'défaut. Touchez le soleil à côté des icônes de compte pour ajouter les routines de Yusri ; '
                      "touchez de nouveau pour les masquer. Il n'y a pas de liste déroulante. La carte défile sur le "
                      'côté quand les colonnes ne tiennent pas ; la liste de chaque personne défile verticalement '
                      'toute seule. Touchez une tuile pour la marquer comme faite ; elle se met en évidence et '
                      'affiche Terminé, sans case à cocher. Un petit bouton ouvre la carte en plein écran.',
                      "Sur l'Accueil, sélectionnez une ou plusieurs icônes de personne. Les autres routines "
                      "s'affichent par défaut ; touchez le soleil pour ajouter les routines de Yusri, et touchez de "
                      'nouveau pour les masquer. Sur la page Routines, cherchez à gauche et choisissez une personne '
                      'avec les icônes à droite ; le soleil ajoute les routines de Yusri aux routines personnelles '
                      'et aux autres, toujours visibles. '
                      "La journée d'aujourd'hui y vient en premier. Glissez une entrée par ses six points pour ordonner la journée, ou déplacez-la depuis ses trois points ; cet ordre"
                      " est le même sur chaque "
                      "appareil. Les détails d'une personne ont un seul bouton Routines de Yusri, pas de bouton "
                      "Autre séparé. L'ordre que vous y fixez est enregistré pour toute la famille : le même sur "
                      "chaque appareil et sur la carte Routines de l'Accueil. Touchez la carte d'une routine pour la "
                      "modifier ; le + en ajoute une. Sur la carte Routines de l'Accueil, les "
                      'colonnes se partagent la largeur de la carte à parts égales ; quand elles ne tiennent pas, '
                      'elles rétrécissent à parts égales sans jamais descendre sous leur mot ou leur image le plus '
                      "long, et ce n'est qu'ensuite que la carte défile sur le côté. En retard, sur l'Accueil, a les "
                      'mêmes icônes de personne, seulement pour les personnes qui ont quelque chose en retard. Une '
                      "routine que vous créez peut avoir sa propre image : un PNG jusqu'à 10 Mo, choisi sous le nom "
                      '; une image plus grande est réduite pour tenir dans 312 × 312 px en gardant sa forme (les '
                      'routines de Yusri gardent leurs images). Elle est enregistrée avec les données de la famille, '
                      'donc elle suit chaque sauvegarde. Routines familiales (derrière le +) '
                      'garde une routine une seule fois avec son nom, ses étoiles et son image : choisissez-la dans '
                      "la liste, avec une recherche en haut, et ajoutez-la à qui vous voulez. L'image n'est stockée "
                      "qu'une fois, pas une fois par personne ; ✕ la retire de la liste, et tous ceux qui l'ont la "
                      'gardent. Le crayon (adultes seulement) change son nom, ses étoiles ou son image pour tous '
                      "ceux qui l'ont, d'un seul coup : leurs jours, heures et ordre restent, et personne n'a besoin "
                      "de la rajouter. Quelqu'un qui a renommé sa propre copie ou lui a donné d'autres étoiles garde "
                      'son choix. Les étoiles déjà gagnées restent. '
                      "Votre propre routine, Routines de Yusri et Routines familiales se trouvent derrière le +. En bas de la page Routines, Gérer"
                      ' les routines par personne et Étoiles et récompenses se déplient avec leur '
                      'flèche et restent comme vous les avez laissés quand vous changez de page. La recherche reste '
                      "au-dessus des commandes Sélectionner, Modifier et Yusri. Demandez à Yusri « Qu'ai-je réglé "
                      'pour tous les jours ? » pour lister chaque routine réglée pour tous les jours.',
                      "Étoiles : chaque coche d'une routine d'enfant lui rapporte des étoiles selon Étoiles par "
                      'coche (une routine de Yusri démarre à 1, une routine que vous créez sans rien) ; retirer une '
                      'coche les retire. Les étoiles comptent à partir du jour où elles sont arrivées, pas pour les '
                      "coches antérieures. "
                      "La carte d'étoiles de chaque enfant est en bas de Routines, sous Étoiles et récompenses, et sur l'Accueil."
                      " Touchez-la pour fixer des récompenses, comme Cinéma = 20 étoiles ; les récompenses "
                      'sont dans un tableau (Récompense, Étoiles nécessaires, Célébration) ; un adulte touche '
                      "Modifier pour changer le nom, les étoiles ou la célébration de n'importe laquelle, puis "
                      'Enregistrer une seule fois, et ✕ sur une ligne retire cette récompense. Les récompenses déjà '
                      "remises gardent leur nom et leurs étoiles dans l'historique. Touchez Remise une fois que "
                      "l'enfant l'a reçue : ses étoiles sont retirées. Chaque récompense a une Célébration (étoiles, "
                      "feux d'artifice, ballons, confettis, cœurs, neige, bulles, pétales ou étincelles) : quand une "
                      'coche rapporte des étoiles, chaque coche joue la célébration de la plus grande récompense que '
                      "les étoiles de l'enfant viennent d'atteindre de nouveau, comptée par paliers de cette "
                      'récompense. Avec des récompenses à 1, 2 et 5 étoiles, les coches jouent 1, 2, 1, 2, 5, 2 et '
                      'ainsi de suite : 4 étoiles font deux paliers de 2, et la cinquième étoile est la première '
                      "fois que 5 est atteint. Une coche qui n'atteint aucune récompense montre de simples étoiles. "
                      'Si le téléphone est réglé pour réduire les animations, aucune célébration ne se joue. Un '
                      'enfant ne voit que ses propres étoiles et ne peut pas changer les étoiles ni les récompenses. '
                      'Seuls les adultes fixent les étoiles et les récompenses. Chaque coche terminée garde '
                      "l'enfant, le nom de la routine et les étoiles d'origine quand une routine change. Annuler "
                      "retire cette récompense d'origine, et rétablir la coche la rétablit. Si une coche est annulée "
                      "après la remise d'une récompense, la carte affiche 0 et les nouvelles étoiles comblent "
                      "d'abord la différence avant qu'une autre récompense puisse être remise.",
                      "Une image à vous : Yusri en retire un simple fond clair, pour qu'elle se pose sur la carte au "
                      "lieu d'apparaître comme une tuile blanche. Le blanc à l'intérieur du dessin, un drap de lit "
                      'ou un évier, reste. Les images enregistrées avant cet ajout ont été nettoyées une fois, au '
                      'premier démarrage après la mise à jour.',
                      "Cochez-la sur l'onglet Accueil chaque jour où vous la faites. Oublié ? Choisissez la date sur "
                      'la page Routines.',
                      'Routines montre votre progression par mois, ou demandez-moi, par exemple : comment était ma '
                      'progression au sport la semaine dernière ?',
                      "Pour l'avoir sous la main, ajoutez Routines à la barre sous Plus, Réglages, Barre de menu.",
                      'Vos routines sont aussi gardées dans un fichier que vous pouvez télécharger sous Plus, '
                      'Réglages, Données et sauvegardes.',
                      "Pas d'étoiles pour une coche ? Le formulaire de la routine et son mois disent pourquoi : "
                      "elle est pour tout le monde, la personne n'a pas de date de naissance enregistrée ou est "
                      "administrateur, ou la routine donne 0 étoile."]),
        'receipts': ('Les tickets alimentent votre stock et vos dépenses.',
                     ['Une ligne de ticket enregistrée ne peut jamais être modifiée : Yusri refuse de la changer ou '
                      'de la supprimer, pour que vos dépenses et statistiques correspondent toujours aux tickets '
                      "enregistrés. Corrigez une erreur en ouvrant le ticket sous Plus, Achats et en l'enregistrant "
                      "de nouveau ; l'ancien est annulé et conservé, et le nouveau compte. C'est aussi pourquoi une "
                      'ancienne ligne garde le mot de catégorie sous lequel elle a été enregistrée, même après que '
                      'vous avez traduit cette catégorie.',
                      "Sur l'Accueil, la carte Ticket a Capturer (prendre un ticket en photo) et Importer (choisir "
                      'une photo ou un PDF) côte à côte ; le crayon la déplace ou la masque comme une seule carte.',
                      "Patientez pendant la lecture. L'écran indique à peu près combien de temps cela prend sur "
                      "l'ordinateur qui lit, d'après le temps de vos derniers tickets, et, si le serveur d'IA n'a "
                      'pas répondu, que cet ordinateur le lit à la place, plus lentement. Si la lecture échoue, la '
                      "raison reste affichée avec votre photo : touchez Réessayer. L'IA lit une chose à la fois ; "
                      "pendant qu'on lit la photo d'un autre téléphone, la vôtre indique En attente d'une autre "
                      'tâche.',
                      "Vérifiez les lignes avec le ticket. Touchez une ligne pour l'ouvrir et la corriger. Une ligne marquée est douteuse ou incomplète. Touchez ensuite Enregistrer.",
                      "Chaque ligne a deux cases de nom : Produit dans la langue du ticket (l'allemand pour un foyer "
                      'en Allemagne), quelle que soit la langue dans laquelle vous utilisez Yusri, pour que vous '
                      "corrigiez une mauvaise lecture d'après le papier, et Produit dans l'autre langue. Changez "
                      "l'une et l'autre suit un instant plus tard ; une fois que vous avez saisi vous-même dans une "
                      "case, l'autre ne la modifie plus. Videz une case et elle se remplit de nouveau à partir de "
                      "l'autre. Les traductions peuvent être fausses : les deux cases restent donc modifiables, et "
                      'Enregistrer garde les deux comme vous les avez laissées. Au-dessus, Sur le ticket montre la '
                      "ligne telle que l'IA l'a lue sur le papier. Yusri s'en sert pour reconnaître le prochain "
                      "ticket, et les données d'entraînement en apprennent : elle doit donc correspondre au papier "
                      "lettre pour lettre, mots abrégés compris. Si l'IA l'a mal lue (Sehrkiye pour Sehriye), "
                      "touchez le crayon et saisissez-la telle qu'imprimée ; le ⓘ à côté l'explique. La mauvaise "
                      'lecture est aussi mémorisée : une même erreur de lecture retrouvera donc le produit.',
                      "Combien est le nombre d'articles, Prix total est ce que vous avez payé pour l'ensemble, et "
                      'les coupons sont retirés des articles auxquels ils appartiennent. Une remise que la lecture n\'a pas trouvée, '
                      'vous l\'ajoutez vous-même : touchez Remise sous les lignes, écrivez un pourcentage ou un montant et choisissez tous les '
                      'articles ou certains. Yusri la répartit selon les prix, au centime près, montre les nouveaux prix avant que vous '
                      'touchiez Ajouter, et n\'en ajoute jamais une de lui-même. La consigne n\'a jamais de remise. Touchez la ligne '
                      'Remise pour la modifier ou la retirer.',
                      'Les codes-barres ne sont remplis que si le ticket les imprime sur au moins la moitié de ses '
                      'lignes.',
                      "Un nombre sur sa propre ligne, comme 2 x 0,39 au-dessus ou en dessous d'un article, n'est "
                      "utilisé que s'il correspond au prix de cette ligne.",
                      'Si les lignes ne donnent pas le total, Yusri regarde une seconde fois une image plus nette, '
                      'qui trouve les petites lignes et les lignes imprimées très serrées. Cela ne compte que si le '
                      'total tombe alors exactement juste.',
                      'Fruits et légumes vendus au poids : un poids comme 0,610 kg * 3,99 €/kg sous ou à côté de '
                      "l'article est rempli comme Vendu au poids, 0,61 kg, seulement si poids × prix au kg donne le "
                      'prix de la ligne. Sinon la ligne indique 1 pièce : vérifiez donc les articles pesés.',
                      'Déjà enregistré sous un nom liste les produits au nom presque identique. Touchez-en un si '
                      "c'est le même, pour qu'il ne soit pas enregistré deux fois.",
                      'Quand vous saisissez un magasin ou une adresse, Yusri propose les magasins des tickets '
                      'enregistrés, avec leur adresse. Un toucher remplit les deux.',
                      "Les lignes avec Pfand ou Leergut reçoivent la catégorie Consigne. Elles n'entrent jamais dans "
                      'le stock ni sur la liste de courses, et par défaut elles sont exclues des dépenses. Plus, '
                      'Réglages, Consigne change les mots et indique si elles comptent.',
                      'Les erreurs se corrigent ensuite sous Plus, Achats. Son Filtrer montre des articles ou des '
                      'tickets entiers (Afficher, Tickets : une ligne par ticket avec son total), seulement avec ou '
                      "sans ticket, par mois, magasin, catégorie ou personne qui l'a ajouté.",
                      'Avec HTTPS, partagez une photo ou un PDF de ticket depuis une autre application vers Yusri : '
                      "il demande s'il s'agit d'un ticket ou d'un planning."]),
        'stock': ("L'onglet Stock montre ce que vous avez. Les enfants ne voient ni prix ni estimations dans le "
                  "stock, la recherche de produit ou les courses. Leurs ajouts au stock n'ont pas de prix saisi ; "
                  "seuls les adultes corrigent les anciens enregistrements d'ajout.",
                  ['Touchez − quand vous en utilisez un, et + seulement pour corriger un compte faux.',
                   'Chaque article montre son nombre avec une unité courte (6 pièces, 1 emb., 1,25 kg), et un '
                   "emballage montre ce qu'il contient. Quand vous ajoutez ou modifiez un article, Vendu en indique "
                   'comment le magasin le vend : à la pièce, en emballages (sachet, boîte, bouteille), au poids ou '
                   'au volume ; un emballage demande aussi ce que contient un exemplaire, comme 5 pièces. Prix par … '
                   "et Prix total se remplissent l'un l'autre. "
                   "Toucher le nom d'un article le modifie. Jeté, derrière ses trois points, sert à ce qui s'est abîmé : Yusri demande la quantité, et la compte comme gaspillage, pas comme utilisé."
                   " Les quantités s'affichent avec deux décimales au plus, et "
                   'les unités se choisissent dans une liste : pièces, g, kg, ml, cl ou l. Prix et quantités '
                   'prennent un point comme séparateur décimal ; une virgule saisie en devient un.',
                   'Ajoutez un article avec Scanner ou Photo, ou à la main avec le + rond à côté de la recherche. Pour des courses entières, photographiez le '
                   "ticket sur l'Accueil.",
                   'Un code-barres scanné qui figure dans vos données de marché remplit le nom, la marque et la '
                   "taille d'emballage, le nom dans la case de sa langue, et montre les prix des marchés sous forme "
                   "de petites pastilles sous les cases de prix : touchez-en une pour l'utiliser. Rien n'est rempli "
                   'tout seul.',
                   'La recherche trouve un article par nom, marque, code-barres ou catégorie. Le bouton Filtrer '
                   'contient tous les choix qui restreignent et trient la liste, les mêmes sur chaque liste ; un '
                   "toucher à côté le referme. Sélectionner permet d'appliquer une action à plusieurs articles.",
                   "Bonnes pratiques pour les noms : appelez un produit comme vous l'écririez sur une liste de "
                   'courses, par exemple Milch 1,5 %, et non BIO VOLLM 1,5% 1L du ticket, que Yusri garde à part. '
                   'Gardez un seul produit par chose que vous achetez, quels que soient le magasin ou la marque, '
                   'pour que le stock, la liste de courses, les statistiques et les comparaisons de prix le voient '
                   "comme un seul. N'en faites deux que si la différence compte pour vous, comme le lait à 1,5 % et "
                   'à 3,5 %.',
                   "Codes-barres : le même produit d'un autre magasin a souvent un autre code-barres. Choisissez "
                   'votre produit une fois, et dès lors un scan ou une ligne de ticket avec ce code-barres le '
                   'retrouve aussi. Chaque achat garde le code-barres avec lequel il a été acheté.',
                   'Le i dans la barre du haut explique la page et ses boutons, avec ces conseils de nommage.']),
        'shopping': ("L'onglet Courses garde une seule liste pour la famille.",
                     ['Touchez le plus à côté de la recherche pour ajouter un article : les produits enregistrés '
                      'sont proposés pendant la saisie. Ou touchez Remplir ma liste. La recherche trouve une ligne '
                      'de la liste.',
                      'Les articles marqués À toujours avoir vont sur la liste quand le stock baisse.',
                      'Ouvrez un article du stock pour régler cela, et cochez vos jours de courses, un ou '
                      "plusieurs, sous Plus, Réglages, Jours de courses. La réserve qui s'y trouve ajoute de quoi tenir un peu "
                      'plus longtemps, au cas où vous ne pourriez pas y aller le jour prévu. Ou choisissez Niveau de '
                      "certitude : chaque produit reçoit de quoi durer jusqu'au prochain passage 9 fois sur 10, "
                      "d'après ses propres habitudes.",
                      'Moins et plus changent la quantité. Le cercle coche. Toucher le nom ouvre le produit, où vous pouvez changer le '
                      'moment où il passe sur la liste.',
                      "Copier la liste emporte la liste au magasin : la fenêtre de partage du téléphone s'ouvre s\'il y en a une, sinon la liste est copiée pour vos notes. Une ligne supprimée par erreur revient avec Annuler dans le message en bas.",
                      "Avec HTTPS (Plus, Réglages, Où vivent vos données), Yusri s'ouvre vite : le téléphone garde les propres "
                      'fichiers de Yusri, et une nouvelle version est récupérée en arrière-plan et utilisée la fois '
                      'suivante. Plus, Réglages, À propos de Yusri montre la version qui tourne sur cet appareil, et Mettre à jour '
                      "maintenant quand l'ordinateur en a une plus récente. Le téléphone garde aussi la dernière "
                      'liste pour le magasin sans connexion. Les coches attendent sur le téléphone et sont envoyées '
                      "dès qu'il rejoint Yusri, une seule fois chacune.",
                      'Hors de la maison, seule la liste de courses fonctionne, et les autres onglets sont grisés '
                      "jusqu'à ce que le téléphone rejoigne Yusri. Quand Yusri s'ouvre et que la maison ne répond "
                      'pas tout de suite, il affiche Recherche de Yusri à la maison et réessaie pendant quelques '
                      "secondes avant d'afficher la liste conservée ; si la maison répond dans la minute qui suit "
                      "alors que vous êtes encore sur cette liste, l'Accueil s'ouvre tout seul. La liste conservée "
                      "est celle de la dernière fois où le téléphone l'a ouverte à la maison : ouvrez-la donc une "
                      'fois avant de partir ; pour voir ce que les autres ajoutent pendant que vous êtes dehors, '
                      'activez Accès distant (Tailscale) sous Fonctionnalités connectées.',
                      "Chaque article montre son marché : là où vous l'achetez le plus, d'après vos tickets, ou le "
                      "marché que vous avez choisi dans le petit menu de l'article (Autre ajoute un nouveau nom). "
                      'Yusri retient votre choix pour ce produit. La liste est groupée par marché, et Filtrer à côté '
                      'de la recherche montre un marché à la fois, plus les articles sans marché, pour que vous '
                      'finissiez un magasin avant le suivant. Tous montre tout.']),
        'calendar': ("L'onglet Calendrier contient les événements et les tâches.",
                     ["En haut de l'Accueil, Prochainement montre le prochain rendez-vous à heure fixe dans le "
                      'fuseau horaire du foyer, pour tout le monde ou pour la personne choisie sur cet appareil. Il '
                      "se met à jour chaque minute tant que l'Accueil est ouvert. Les événements sur toute la "
                      "journée ne reçoivent pas d'heure inventée. Si le calendrier est indisponible, l'Accueil le "
                      "dit ; s'il n'y a aucun rendez-vous à heure fixe, il le dit clairement.",
                      "Sur l'Accueil et dans le Calendrier, "
                      "touchez + pour ajouter quelque chose à la date sélectionnée, puis choisissez Événement ou Tâche en haut du formulaire ; ce que vous avez saisi reste quand vous changez. La fin suit le début d'une heure tant que vous ne la fixez pas vous-même. Touchez un rendez-vous pour lire ses détails, le modifier ou le supprimer, avec confirmation."
                      ' Enregistrer indique quand il travaille, empêche un '
                      "second envoi et garde le formulaire si l'enregistrement échoue.",
                      'Jour montre une colonne par compte de la famille. Semaine montre sept colonnes de jours au '
                      "lieu d'un tableau horaire, avec l'heure de chaque élément sous son titre ; Mois montre la "
                      'grille du calendrier. Les commandes Tout le monde / personne, de taille égale, tiennent sur '
                      "une ligne et choisissent les entrées à afficher. "
                      "Précédent et suivant parcourent la période choisie, toucher la date mène directement à n'importe quel jour, et Aujourd'hui apparaît dès que ce jour n'est plus visible."
                      ' En Semaine ou en Mois, choisissez Calendrier plein écran pour agrandir la '
                      "grille, ou touchez une entrée pour l'ouvrir. Petites victoires montre la progression des "
                      'récompenses des enfants concernés, et son titre ouvre Routines.',
                      "Choisissez dans le formulaire pour qui c'est et une priorité : tout le monde, ou une ou "
                      "plusieurs personnes, par exemple les deux parents pour un rendez-vous d'enfant, afin que "
                      "l'enfant ne le voie pas.",
                      "Une tâche peut avoir une heure facultative. Les tâches avec heure apparaissent dans l'ordre "
                      "de l'heure ; celles sans heure suivent. Les tâches restent cochables en Jour et en Semaine et "
                      "utilisent les mêmes couleurs de compte que les événements. Faites défiler à l'intérieur d'une "
                      "colonne chargée pour voir davantage d'entrées pendant que son titre reste visible.",
                      "Une tâche répétée a besoin d'une date d'échéance. Quand elle est faite, elle passe à sa date "
                      "suivante ; ses dates ultérieures s'affichent avec un signe de répétition en pointillés et "
                      'peuvent être cochées une fois échues.',
                      "Touchez la coche ronde d'une tâche quand elle est terminée. Les tâches en retard restent sur "
                      "l'Accueil jusque-là. Une tâche cochée reste sur son jour, estompée, avec qui l'a cochée et "
                      'quand. Coché par erreur ? '
                      "Touchez encore une fois sa coche, ou Annuler sur la note qui apparaît en bas, et elle est de nouveau ouverte. Supprimer, derrière les trois points à côté, efface la tâche définitivement.",
                      'Un champ sans heure indique « Pas d\'heure » ; touchez-le pour en choisir une sur l\'horloge. '
                      'Alerte du téléphone, dans le formulaire, choisit quand le téléphone sonne pour cette entrée : '
                      'pour un événement avec heure, à son début ou 15 minutes, 1 heure ou 1 jour avant ; pour une '
                      'journée entière ou une tâche, le matin même, la veille au soir ou deux jours avant ; Heure '
                      "personnalisée choisit le jour (jusqu'à 7 jours avant) et l'heure, par exemple 2 jours avant à "
                      "20 h. Aucune alerte la garde silencieuse. Standard, c'est 1 heure avant pour une heure fixe "
                      'et 18 h la veille pour une journée entière, sauf si Alertes a été décoché quand le lien du '
                      "calendrier a été créé. Elle sonne dans l'application calendrier du téléphone, sur les "
                      'téléphones où le calendrier de Yusri a été ajouté (Calendrier, Calendrier de Yusri sur mon '
                      'téléphone), et, avec les notifications push activées, sous forme de notification push sur les '
                      "téléphones qui ont choisi Alertes de tâche ou Rendez-vous. Un téléphone sans l'un ni l'autre "
                      'ne sonne jamais.',
                      "Filtrer trie les listes par date, priorité ou personne, et montre les entrées d'une seule "
                      'personne.',
                      "Saisissez dans la recherche pour trouver une entrée par son titre, sa personne, son lieu ou sa note, à n'importe quelle date. Le nom d'un membre de la famille trouve aussi ce qui est pour toute la famille. Les résultats montrent ce qui arrive, ce qui n'a pas de date et ce qui était avant, y compris les tâches cochées comme faites, estompées, sur leur jour. Videz la recherche pour revoir le calendrier."]),
        'medicines': ('Les médicaments sont du stock avec la catégorie Médicaments.',
                      ["Ajoutez-en un avec Scanner, Photo ou Ajouter sur l'onglet Stock, ou à partir d'un ticket. "
                       'Une date de péremption est obligatoire.',
                       "Les rappels sur l'Accueil vous disent quand l'un d'eux expire.",
                       'Je ne donne aucun conseil sur les doses ni sur le médicament à prendre.']),
        'reminders': ("Les rappels apparaissent sur l'onglet Accueil.",
                      ["Les produits avec une date de péremption donnent lieu à un rappel tant qu'il en reste.",
                       'Plus, Produits liste tous les produits jamais enregistrés ; son Filtrer montre En stock, '
                       'Épuisé ou Pas de code-barres, et une catégorie.',
                       'Un rappel a un seul bouton, Utilisé, ou Jeté une fois la date passée. Les trois points à côté contiennent le reste, avec Plus tard et Ignorer.',
                       "Un administrateur change l'avance avec laquelle Yusri prévient sous Plus, Réglages, Notifications.",
                       'Quand Yusri est fermé, le calendrier du téléphone vous rappelle les choses grâce à son lien '
                       'de calendrier (Calendrier, Calendrier de Yusri sur mon téléphone). Chaque entrée y a un lien '
                       "Ouvrir dans Yusri pour la cocher d'un toucher. Avec HTTPS, un administrateur peut aussi "
                       'activer les notifications push sous Plus, Réglages, Fonctionnalités connectées. Chaque téléphone choisit alors sous Plus, Réglages, Notifications, dans'
                       ' Ce qui en envoie : Liste du jour, Alertes de tâche, Rendez-vous '
                       'et Poubelles, au moins une ; les tâches, rendez-vous et poubelles sonnent à leur propre '
                       "heure d'alerte. Avec le lien du calendrier en plus, vous seriez prévenu deux fois : "
                       'laissez-en un désactivé.']),
        'statistics': ('Statistiques montre les dépenses, les prix, le gaspillage, les routines et les tâches, pour '
                       'les dates de votre choix.',
                       ['Ouvrez Plus, puis Statistiques. Le menu du haut choisit une section ; Filtrer à côté ne '
                        'propose que ce qui change cette section : la période (ou vos propres dates avec Choisir des '
                        'dates), le magasin, la catégorie ou la personne.',
                        "Vue d'ensemble montre les chiffres principaux, chacun avec son évolution par rapport à la "
                        "période précédente, et ce qui ressort. Touchez un chiffre pour voir ce qu'il compte : "
                        "Achats s'ouvre par article ou par ticket, avec la même période et le même filtre.",
                        'Ce qui ressort est calculé par le code, sans IA : une hausse de prix par rapport à 5 prix '
                        'antérieurs ou plus dans le même magasin, un ticket qui a peut-être été scanné deux fois, et '
                        "un produit souvent jeté, avec le conseil d'acheter un emballage plus petit. Les nouveautés "
                        "apparaissent sur l'Accueil pendant deux semaines ; ✕ en masque une. Un produit scanné qui "
                        "s'est conservé un nombre de jours connu 3 fois reçoit sa date limite de consommation "
                        'pré-remplie, à vérifier.',
                        'Explorer : choisissez quoi afficher et comment le grouper, par exemple les économies par '
                        'magasin ou les dépenses par semaine.',
                        "Touchez une ligne pour regarder à l'intérieur. Télécharger cette vue vous donne les mêmes "
                        'chiffres dans un fichier CSV.',
                        'Prix, Usage et gaspillage, et Routines et tâches sont les autres sections.',
                        'Routines et tâches : cherchez des routines par nom au-dessus de la liste. Filtrer ajoute la '
                        'personne (toute la famille), Types (routines de Yusri ou Autre), À quelle fréquence (tous '
                        'les jours, certains jours ou pas chaque semaine), Étoiles (avec ou sans) et Trier (nom, '
                        'plus faites, moins faites).',
                        'Vous pouvez aussi me demander, par exemple : combien avons-nous dépensé ce mois-ci ?']),
        'market': ("Données du marché vous permet d'apporter des listes de produits et de prix sous forme de "
                   "fichiers et d'y comparer vos achats. Yusri ne télécharge rien lui-même.",
                   ['Ouvrez Plus, puis Réglages, puis Données et sauvegardes, puis Importer des données de marché. Choisissez un '
                    "fichier CSV, TSV, JSON ou Excel (.xlsx), ou déposez-le dans le dossier d'import de l'ordinateur "
                    'sur lequel tourne Yusri, par exemple par USB ; la page indique ce dossier.',
                    "Aucune liste de produits n'est fournie avec Yusri. Jusqu'à la version 0.1.173, une liste était "
                    "livrée avec l'application et un nouveau foyer l'importait tout seul ; depuis la 0.1.174, "
                    "l'application ne livre aucune donnée, et depuis la 0.1.245, plus rien ne peut s'importer tout "
                    "seul : un nouveau foyer commence avec une base de produits vide, rien n'est lu ni importé tant "
                    'que vous ne touchez pas Importer, et vous apportez vous-même le fichier. Données du marché '
                    "affiche l'adresse où des listes de produits et de prix libres sont publiées, avec leur licence "
                    "et leurs sources, et un bouton qui la copie, pour que vous ouvriez l'adresse vous-même et "
                    'récupériez le fichier. Yusri ne télécharge jamais rien lui-même : vous déposez le fichier '
                    "récupéré dans le dossier de l'ordinateur, ou vous le choisissez sur la page, et vous l'importez "
                    "comme n'importe quel autre. Retirer, sous Dernières importations, l'enlève définitivement.",
                    'Dans un fichier Excel, Yusri ne lit que les valeurs enregistrées : les formules ne sont pas '
                    "recalculées et les macros ne s'exécutent jamais. Avec plusieurs feuilles, Feuille choisit "
                    "laquelle ; la première est lue tant que vous n'en choisissez pas une autre. Un ancien fichier "
                    ".xls doit d'abord être enregistré en .xlsx ou en CSV.",
                    'Yusri montre à quel point chaque champ est rempli : code-barres, nom, marque, taille '
                    "d'emballage, catégorie et prix. Cochez ce qu'il faut importer. Sous Colonnes, vous pouvez "
                    'corriger quelle colonne est quoi.',
                    'Avant que quoi que ce soit soit enregistré, vous voyez les totaux : nouveaux, mis à jour, '
                    'inchangés et ignorés, et pourquoi des lignes sont ignorées. Touchez ensuite Importer.',
                    "Chaque article n'est gardé qu'une fois. Un fichier plus récent remplace l'entrée, un champ vide "
                    "n'efface jamais une valeur, et un fichier plus ancien ne change rien. Le même fichier deux fois "
                    'ne change rien.',
                    'Les codes-barres faux, les codes de magasin pour les produits pesés et les prix impossibles '
                    'sont écartés. Les offres se terminent à leur date et ne remplacent jamais le prix normal.',
                    'Noms en indique dans quelle langue sont les noms du fichier, allemand ou anglais : un fichier '
                    "Open Food Facts l'indique, sinon Yusri devine d'après les mots, et vous pouvez le changer avant "
                    "d'importer.",
                    'Sous Dernières importations, Annuler reprend exactement la plus récente. Retirer, sur une '
                    'importation plus ancienne, enlève ce que seul ce fichier a apporté : les entrées et prix '
                    "qu'aucun fichier ultérieur n'a changés et que personne n'a corrigés ; le reste demeure. Yusri "
                    "demande d'abord, car cela ne peut pas être annulé. Seul un administrateur peut faire l'un ou "
                    "l'autre. Vos tickets, votre stock et vos dépenses ne sont jamais modifiés par une importation, "
                    'un Annuler ou un Retirer.',
                    "Scanner un code-barres sous Stock, Ajouter remplit le nom, la marque et la taille d'emballage à "
                    'partir de vos données de marché. Le nom va dans la case de sa langue : un nom allemand sur une '
                    'page en anglais va dans Nom en allemand, la case principale reste vide, et Yusri ajoute le nom '
                    "anglais après l'enregistrement. De petites pastilles de prix sous les cases de prix montrent le "
                    "prix de chaque marché pour un emballage, avec sa date ; touchez-en une pour l'utiliser. Vendu à "
                    'la pièce ou en emballages, il va dans Prix par ; au poids ou au volume, il devient le prix au '
                    "kg ou au litre quand la liste connaît la taille d'emballage, sinon le Prix total d'un "
                    "emballage. Rien n'est rempli tout seul.",
                    "Comparaison des prix est l'onglet Prix de Achats, pour les administrateurs : sous Plus, Achats, puis Prix, ou sur la barre de menu si vous l'y avez mis sous Barre de menu (sur un ordinateur, il est dans le menu latéral), et sous Importer des données de marché, Données stockées. Demandez aussi à Yusri où vous pourriez acheter moins cher. Elle liste chaque produit que vous avez acheté et que les données du marché connaissent, en trois groupes : Moins cher ailleurs, Vous achetez déjà bon marché, et Pas encore comparable (la taille d'emballage est inconnue ou différente) ; une ligne nomme le magasin où vous l'avez acheté et son prix. Quand la taille d'emballage est inconnue, ouvrez le produit et touchez Ajouter la taille de l'emballage, ou le crayon à côté de votre prix : saisissez ce que contient un emballage et choisissez ml, l, g, kg ou pièce. Elle est gardée sur le produit, vos tickets restent comme ils sont, et le produit est comparé dès lors. Le moins cher nomme le magasin le moins cher, le vôtre quand vous payez déjà le moins. La taille d'emballage d'une entrée du marché se corrige de la même façon : un nombre et une unité. Une carte en haut indique à peu près combien vous pourriez économiser par an, si les prix se maintiennent. Recherche et Filtrer sont en haut ; les produits que les données du marché ne connaissent pas sont seulement comptés. D'abord vient Est-ce le même article ? : le ticket et la liste écrivent rarement un nom de la même façon, Yusri demande donc pour les noms proches, trois au plus par produit, les plus achetés d'abord. Touchez Le même ou Pas le même ; une autre taille est indiquée. Rien ne compte avant votre réponse, elle vaut aussi pour les tickets suivants et les nouvelles listes, et Annuler la reprend, là ou sur la page du produit. Si la page est vide, elle dit pourquoi et quoi faire. Scanner pour confirmer lit le code-barres du paquet : le même que dans la liste veut dire identique. Quand une marque de magasin est d'un côté, le bouton dit Semblable au lieu de Le même : un autre magasin vend quelque chose de comparable, comparé seulement au kg, au litre ou à la pièce. Après Le même, une touche reprend la taille d'emballage de la liste si la vôtre est inconnue.",
                    "Touchez un produit pour voir Vous payez et Le moins cher, puis jusqu'à trois phrases : où c'est "
                    'moins cher (une offre avec son dernier jour), comment votre prix a évolué, et votre magasin le '
                    'moins cher. Dessous figurent un graphique sur 12 mois de vos prix, des points colorés par '
                    'magasin, avec le prix de chaque marché en ligne pointillée (une offre en pointillés fins '
                    "jusqu'à son dernier jour), et chaque prix avec sa date. La vérification du même produit est "
                    'repliée sous Même produit.',
                    "Les règles, toutes calculées par le code : ce que vous payez d'habitude est la valeur médiane "
                    'de vos 3 derniers prix, comparée par kg, litre ou pièce (par emballage, avec sa taille, quand '
                    "tous les emballages avaient la même taille). Les achats sans taille restent dans l'historique "
                    "mais hors des chiffres. Les groupes, l'ordre et l'économie par an viennent des prix normaux "
                    'seulement : une offre est nommée, jamais comptée. Une économie par an demande au moins 3 achats '
                    "sur 60 jours ou plus et n'est pas nommée en dessous de 2 € ; la phrase dit sur quel prix normal "
                    'elle repose. Les prix du marché de plus de 26 semaines sont grisés comme anciens et ne comptent '
                    "pas ; au-delà de 8 semaines, ils peuvent être périmés. Une offre terminée n'est jamais "
                    'affichée, et une offre sans date de fin compte pour 14 jours. Les enfants ne la voient jamais.',
                    "Le même code-barres, c'est le même article. Pour un nom proche, Yusri ne fait que demander, et "
                    'vous touchez Même ou Pas le même.',
                    'Pour corriger une entrée à la main, touchez Entrées sous Données stockées. Cherchez par nom, '
                    'marque ou code-barres ; Filtrer ne montre que les entrées corrigées à la main, sans nom ou sans '
                    "taille d'emballage. Un administrateur touche une entrée et change son nom, sa marque, sa taille "
                    "d'emballage ou sa catégorie, puis Enregistrer. Ce qui a été saisi est marqué À la main : aucune "
                    "importation ultérieure ne le change, et Annuler ou Retirer n'y touche pas. Laisser les fichiers "
                    "le modifier retire la marque. Le crayon à côté d'une entrée connue sous Comparer un achat ouvre "
                    'le même formulaire.']),
        'ask': ('Je réponds aux questions sur votre foyer, et plus encore.',
                ['Réponses exactes : stock, péremption, courses, dépenses, tâches, routines, collecte des poubelles '
                 "et bilans des enfants. Qu'ai-je aujourd'hui ? montre ensemble les tâches, rendez-vous, routines et "
                 'poubelles. Je dis aussi quelles tâches vous avez manquées, où vous faites le plus de courses, '
                 'quand vous en avez fait pour la dernière fois, ce que les enfants ont cette semaine et ce qui est '
                 'le plus important maintenant.',
                 "Comment mes réponses sont fabriquées : le modèle d'IA de cet ordinateur ne fait que comprendre ce "
                 "que vous voulez dire et de quelle page il s'agit. Le code lit ensuite vos données enregistrées et "
                 "écrit la réponse : les dates, montants et nombres viennent donc de l'application, pas de l'IA. "
                 "Seules les idées et les questions hors de vos données sont écrites par l'IA elle-même, d'après ce "
                 "qu'elle a appris avant, sans internet ; elles peuvent donc être fausses, et je le dis.",
                 "Une coche et une croix sous une réponse n'apparaissent que si un administrateur a activé Données "
                 "d'entraînement sous Plus, Réglages, Données et sauvegardes. La coche dit que je vous ai compris ; la croix "
                 'vous laisse choisir ce que vous vouliez dire. Cela ne change rien à vos données : cela ne fait que '
                 'recueillir des exemples pour une famille qui affinera plus tard son propre modèle, et jamais les '
                 "questions d'un enfant.",
                 'Pourquoi une IA locale sans internet : elle lit les photos de tickets et les carnets des enfants, '
                 'et comprend vos propres mots en allemand ou en anglais. Tout reste à la maison : ce que vous '
                 "demandez et enregistrez n'est jamais envoyé nulle part.",
                 "Des idées à partir de vos données, par exemple : que puis-je cuisiner avec ce que j'ai ? "
                 'Vérifiez-les.',
                 'Des questions du type comment et pourquoi sur Yusri lui-même, par exemple : comment régler mon '
                 "code PIN ? ou pourquoi la lecture est-elle lente ? Je réponds uniquement d'après ce guide, et "
                 "j'affiche ses paragraphes sous ma réponse pour que vous puissiez la vérifier.",
                 "Aux questions sur Yusri lui-même, je réponds aussitôt avec un texte fixe, sans l'IA : si le serveur est connecté, comment connecter un autre téléphone, comment cela marche sans serveur, comment changer le modèle IA, comment passer à l'iPhone ou pourquoi une page est lente. Un administrateur reçoit un bouton vers la page. Je n'ai pas de météo.",
                 "Tout le reste est répondu par l'IA à partir de tout ce qui est enregistré dans l'application et de "
                 'ses propres connaissances, sans internet ; ces réponses peuvent donc être fausses. Je ne réponds pas aux questions médicales. Si c\'est peut-être une urgence, par exemple un produit toxique avalé, je dis tout de suite d\'appeler les secours, même quand l\'IA est arrêtée ; je peux en manquer une, alors ne m\'attendez jamais. Ensuite, mon rappel d\'appeler les secours reste affiché jusqu\'à ce que vous parliez d\'autre chose.',
                 "Ma réponse reste sur l'Accueil jusqu'à ce que vous l'effaciez : vous pouvez ainsi suivre ses "
                 "étapes sur d'autres pages et revenir. Si vous partez pendant que je réfléchis, l'Accueil me montre "
                 'en train de réfléchir, puis la réponse. La flèche la replie sur une ligne et la rouvre, le x '
                 'efface la question et la réponse, et une nouvelle question les remplace.',
                 "Dites-moi ce qu'il faut changer, par exemple : il nous faut du lait et des œufs, ou : n'oublie pas le lait. Rien ne change "
                 'tant que vous ne touchez pas Confirmer.',
                 'Demandez que peux-tu faire ? ou une liste des fonctionnalités, et je liste toutes les '
                 'fonctionnalités.',
                 "Les questions de suivi courtes fonctionnent : après Qu'y a-t-il aujourd'hui ?, demandez et demain "
                 '? ; après Quand passe la poubelle organique ?, demandez et la poubelle papier ? ; après Avons-nous '
                 'du lait ?, demandez et du beurre ?. Je garde votre dernière question 10 minutes, seulement pour '
                 "vous sur cet appareil. La réponse dit à quelle question elle fait suite ; le x l'oublie. Une "
                 "question qui nomme tout se suffit à elle-même, comme avant. Après une réponse de l'IA, une réponse "
                 "courte comme oui, s'il te plaît ou non, merci reprend à partir de cette réponse. Il en va de même "
                 "pour les messages courts qui s'appuient sur la réponse précédente, comme pourquoi ?, dis-m'en "
                 'plus, trie-les par heure ou seulement ceux en retard.',
                 "Plus, puis Réglages, puis Modèle IA montre quel modèle fait tourner l'IA. Un nouveau foyer démarre avec celui qui "
                 'convient à la mémoire de cet ordinateur, et la page explique pourquoi et combien de temps prend un '
                 'ticket ici. Sans puce graphique, un ticket prend des minutes, et la page le dit. Elle garde aussi '
                 'de la mémoire libre pour les autres programmes, 2 Go (1 Go sur les ordinateurs de 8 Go ou moins) '
                 "sauf si vous changez cela : si démarrer l'IA en laisserait moins, elle ne démarre pas et le dit. "
                 'Le temps pendant lequel le modèle reste chargé après usage se règle aussi là, au moins 10 minutes, '
                 "pour qu'il ne soit jamais déchargé au milieu d'une lecture.",
                 "Où tourne l'IA : un administrateur peut choisir un serveur d'IA sur votre réseau pour faire le "
                 "travail d'IA, comme un serveur, un PC ou un Mac toujours allumé. Il lui suffit d'Ollama, à "
                 "l'écoute sur le réseau, avec son pare-feu ne laissant passer que cet ordinateur. Seules les "
                 'adresses de la maison sont acceptées. Saisissez son adresse et touchez Vérifier : elle est '
                 "enregistrée dès qu'il répond, et il utilise le meilleur modèle installé là-bas. S'il ne répond "
                 'plus plus tard, cet ordinateur lit à sa place, plus lentement, et le dit. Les photos traversent '
                 "alors le réseau de la maison sans chiffrement : n'utilisez cela que sur un réseau de confiance.",
                 "Préparation des photos de tickets, sur la page Modèle IA, regroupe des étapes avant que l'IA lise "
                 ': trouver le ticket, le redresser, accentuer une impression pâle, découper les longs tickets en '
                 'morceaux, et lire deux fois quand le total ne tombe pas juste, ce qui ne marque que les champs lus '
                 'différemment. Tout est désactivé tant que le test ne montre pas que cela aide. Quand le total ne '
                 "tombe toujours pas juste, elle peut se tourner, seule, vers un modèle plus grand qu'un "
                 "administrateur y nomme ; sa lecture n'est gardée que si le total tombe juste, et la vérification "
                 'le dit.',
                 "Appris de vos tickets se trouve sous Plus, Réglages, Modèle IA, Paramètres avancés. Le modèle d'IA lit "
                 'toujours chaque photo de ticket ; ensuite, deux aides facultatives sans IA regardent seulement le '
                 "texte imprimé de chaque ligne : un outil d'association de produits qui suggère de quel produit il "
                 "s'agit, avec la raison, et des catégories apprises pour qu'on sollicite moins l'IA. Elles "
                 "apprennent des tickets que vous avez enregistrés. Test sur nos tickets les compare à l'association "
                 "actuelle sur vos tickets les plus récents ; n'en activez une que si elle fait mieux. Une "
                 "suggestion reste confirmée d'un toucher.",
                 "Un autre modèle, sur la page Modèle IA, accepte n'importe quel nom de modèle d'ollama.com. Yusri "
                 "le télécharge en montrant l'avancement et vérifie qu'il sait lire des images. Tester lit 5 tickets "
                 "inventés avec un modèle, jamais les vôtres, ici ou sur le serveur d'IA, et garde le nombre de "
                 "lignes justes et les secondes par ticket. Ce n'est que lorsqu'un modèle testé bat celui utilisé "
                 "sur le même test que la page le suggère, et c'est vous qui décidez. Un modèle qui a échoué au test "
                 "n'est jamais suggéré.",
                 "Configurer un serveur d'IA, sur la page Modèle IA : choisissez macOS, Linux ou Windows, installez "
                 "Ollama sur le serveur d'IA, puis collez la ligne unique de la page dans son terminal. La ligne "
                 "récupère le script d'installation auprès de Yusri avec l'adresse de cet ordinateur déjà remplie ; "
                 'elle demande avant chaque étape (écouter sur le réseau, ne laisser passer que cet ordinateur dans '
                 "le pare-feu, télécharger le modèle) et montre l'adresse du serveur d'IA à la fin. Touchez ensuite "
                 'Trouver des serveurs IA, ou saisissez cette adresse et touchez Vérifier. Pour annuler, touchez Cet '
                 "ordinateur et collez la ligne Désactiver à nouveau sur le serveur d'IA. Les étapes à la main sont "
                 "repliées sur la même page. Yusri n'installe jamais rien tout seul sur un autre ordinateur."]),
        'settings': ('Sous Plus, Réglages est une seule liste triée par sujet : votre nom, Cet appareil, Foyer et Yusri. Chaque réglage n\'y figure qu\'une fois ; Foyer et presque tout Yusri sont réservés aux administrateurs.'
                     '',
                     ["Sous Plus → Réglages → Apparence et langue, choisissez l'une des sept palettes de couleurs : "
                      'Bordeaux, Terracotta, Olive, Forêt, Miel, Rose ou Graphite. Chacune se prévisualise en clair '
                      "et en sombre. Famille est la seule apparence ; la palette colore l'interface et teinte le "
                      "papier de l'arbre sans changer son dessin. Palissandre ou Blanc n'affecte que le fond clair ; "
                      "Sombre utilise toujours le fond sombre de la palette. Choisissez l'apparence claire, sombre "
                      "ou celle de l'appareil, la décoration, le mouvement et l'un des onze styles de texte. Les "
                      "petits ensembles d'options utilisent des choix directs ; la longue liste de polices reste un "
                      "menu. Les couleurs de tableau de la famille se choisissent dans la liste de l'Accueil et "
                      'identifient les entrées du calendrier et les tâches mises en évidence, séparément de la '
                      "palette de la page. Votre couleur personnelle se trouve derrière votre icône sur l'écran de "
                      'choix du compte. Les choix sont enregistrés dans votre profil et vous suivent sur chaque '
                      "appareil où vous vous connectez, et la réduction des animations demandée par l'appareil est "
                      'prioritaire. Les préférences Simple enregistrées passent à Famille en gardant la palette '
                      "choisie et les autres choix d'apparence. Taille du texte : − et + changent le texte par pas "
                      'de 5 % de 90 % à 125 %, tandis que les cartes, les bordures et les icônes gardent leur taille '
                      '; Réinitialiser le texte ne remet que le texte à 100 %. Réinitialiser tout rechoisit '
                      'Famille/appareil/Bordeaux/Botanique. Thème : sept styles, un toucher chacun : '
                      "Neige (un jour de neige lumineux, sombre la nuit, avec des flocons"
                      ' qui tombent derrière les cartes) et Lanternes (tableau sarcelle '
                      'foncé, lanternes, bords dorés brillants), et cinq autres : Explorateurs, Aire de jeux, Jardin '
                      'de printemps, Club de stickers et Forêt hivernale. Neige a ses propres images de routine '
                      "tricotées et c'est le seul thème qui en a une pour se lever. Ses flocons tombent tout seuls ; "
                      'si votre téléphone ou votre Mac est réglé sur moins de mouvement, ils restent immobiles. '
                      "Chacun apporte ses couleurs, ses images et ses images de routine ; quand un thème n'a pas "
                      "d'image pour une routine, l'image habituelle s'affiche, et les images que vous avez importées "
                      'ne changent jamais. La page de connexion montre le thème de la dernière personne connectée '
                      "sur cet appareil, sans images. "
                      "Chaque thème a une version claire et une version sombre et suit Clair, Sombre ou l'appareil, selon votre choix. Tant qu'un thème est actif, ses couleurs, son fond et sa décoration sont fixes : palette, fond et décoration sont donc grisés ; clair ou sombre, la police,"
                      ' la taille du texte et le mouvement fonctionnent toujours. Standard '
                      "rétablit exactement ce que vous aviez avant. Le thème ne change que l'aspect, jamais ce que "
                      "fait un bouton. Le bouton de profil dans l'en-tête change d'utilisateur.",
                      'La recherche en haut des Réglages trouve aussi un réglage à l\'intérieur d\'une page et le nomme.'
                      " Combien de jours avant le bilan d'un enfant son rappel arrive se règle sur "
                      'la page Enfants.',
                      'Le pays, sous Plus, Réglages, Pays et devise (administrateurs), commande la devise, la langue dans laquelle les '
                      'tickets sont lus et le calendrier de bilans des enfants à remplir, pas la langue de '
                      "l'application : réglé sur l'Allemagne, les tickets sont lus comme des tickets allemands en €, "
                      'avec le jour en premier dans les dates et les noms aussi remplis en anglais, et les enfants '
                      'reçoivent le calendrier de bilans allemand. Les autres voient le pays sous Apparence et langue. « '
                      "Autre pays » garde l'anglais, lit les tickets tels qu'imprimés (mois en premier dans les "
                      'dates), ne remplit aucun calendrier de bilans et vous laisse choisir la devise dans toute la '
                      "liste (yen et dinars compris, gardés exactement) ; il couvre tout pays pour lequel Yusri n'a "
                      "pas de mots. Sous Langue locale, vous choisissez la seule langue en plus de l'anglais dans "
                      'laquelle viennent les noms, les rappels et les pages (allemand, français, espagnol ou arabe) '
                      "; un foyer n'a jamais plus de ces deux langues.",
                      "Barre de menu choisit les onglets en bas de l'écran. Sur un ordinateur, le menu latéral à "
                      'gauche montre aussi les pages suivantes, autant que la fenêtre peut en contenir. Mon profil a '
                      'aussi Votre icône : un animal ou un symbole à côté de votre nom sur la page de connexion, de '
                      'la couleur que vous avez choisie, qui vous suit sur chaque téléphone. Yusri démarre en '
                      "Bordeaux ; le logo de l'onglet du navigateur prend votre couleur, et l'icône de l'écran "
                      "d'accueil aussi quand vous y ajoutez Yusri (une icône déjà présente garde sa couleur : "
                      'retirez-la et ajoutez-la de nouveau).',
                      "Personnes liste la famille. Le premier adulte est l'administrateur, et seul un administrateur "
                      "peut changer le nom complet ou le surnom d'une personne, nommer un autre administrateur, "
                      'marquer un enfant ou retirer un profil. Yusri utilise le surnom partout. Un profil retiré '
                      "garde ce qu'il avait enregistré et revient quand le même nom complet est ajouté.",
                      "L'onglet Calendrier propose le calendrier de Yusri sur mon téléphone : un lien privé par "
                      "personne pour l'application calendrier du téléphone, avec des alertes, à sens unique. iPhone "
                      ': Réglages, Calendrier, Comptes, Ajouter un calendrier avec abonnement. Android : '
                      "l'application ICSx⁵. Pas le De l'URL de Google Agenda, qui ne peut pas atteindre une maison.",
                      'Choisir votre nom connecte cet appareil comme vous. Mon profil a Votre code PIN : tout adulte '
                      'peut ajouter 4 à 8 chiffres, saisis deux fois, avec un œil pour les voir ; vous choisir '
                      'demande alors le code une fois sur chaque téléphone ou navigateur, qui reste connecté 30 '
                      "jours. Dix minutes avant la fin de la session, Yusri demande s'il faut enregistrer ce qui ne l'est pas encore sur "
                      "la page. Dès que quelqu'un a un code PIN, un téléphone non connecté ne voit rien, seuls les "
                      'administrateurs ouvrent les réglages de Personnes, Données et sauvegardes, Modèle IA, '
                      "Fonctionnalités connectées et Extras de la maison, et les enfants ne voient jamais l'argent "
                      'ni les pages Enfants, pas même dans ce que sait Demander à Yusri. Sur la ligne de toute '
                      "personne qui n'est pas administrateur, enfant ou adulte, un administrateur choisit un niveau "
                      'par page, comme Calendrier : Voir, ou Liste de courses : Ajouter et cocher ; une page masquée '
                      'disparaît. Contrats, Statistiques et Comparaison des prix y figurent aussi : un adulte y '
                      'accède sauf si un administrateur les masque, la Comparaison des prix reste à un '
                      "administrateur tant qu'un administrateur ne l'ouvre pas, et un enfant n'accède jamais à aucun "
                      'des trois, quel que soit le réglage. La ligne montre aussi chaque personne du foyer sous '
                      "forme d'icônes, et un administrateur les touche pour dire de qui ce compte peut voir les "
                      "données : une personne allumée signifie qu'il atteint ce qui lui est attribué, ses "
                      'rendez-vous et les entrées à plusieurs personnes qui la nomment. Les siennes restent toujours '
                      "allumées, le profil d'un administrateur n'a pas de liste, et au départ un adulte a les "
                      'enfants allumés et un enfant seulement lui-même. Ce que toute la famille partage, sans que '
                      'personne soit nommé, atteint toujours tout le monde. Un enfant, ou toute personne sans code '
                      "PIN, ne peut être choisi que sur un appareil qu'un administrateur a déclaré de confiance sous "
                      'Personnes, Cet appareil. Se déconnecter de cet appareil est à la fin de Mon profil, sous Vos '
                      "appareils, et sur la page où l'on arrive en touchant son nom en haut. Vos appareils indique "
                      "aussi sur combien d'autres appareils vous êtes connecté, et Se déconnecter des autres "
                      'appareils y met fin, par exemple pour un téléphone utilisé chez un ami ; celui-ci reste '
                      "connecté. Une page à vous restée ouverte s'y ferme en une dizaine de secondes, et vos rappels "
                      "s'y arrêtent. Un administrateur peut déconnecter n'importe qui partout sous Plus, Réglages, Personnes, "
                      'cette personne. Un téléphone perdu, connecté au nom d\'une personne sans code PIN, reste connecté, même si d\'autres en ajoutent un, jusqu\'à ce qu\'un administrateur ouvre Plus, Réglages, Personnes, cette personne, et touche Déconnecter … partout. Changer ou retirer votre code PIN déconnecte vos autres appareils et y arrête vos rappels ; celui-ci reste connecté. Code PIN oublié : un autre administrateur le retire sur votre ligne, ou '
                      "python -m household reset-pin sur l'ordinateur retire tous les codes PIN.",
                      "À propos de Yusri dit en quelques lignes ce qu'est Yusri et qui l'a fait, et montre la "
                      "version et la place que Yusri prend sur l'ordinateur, partie par partie, sa licence et les "
                      'paquets open source avec lesquels il est construit, Ouvrir la documentation, qui ouvre les '
                      'guides sur GitHub, et Ouvrir le code source, qui ouvre là le propre code de Yusri : toute '
                      'personne qui reçoit Yusri peut le lire, le modifier et le partager.',
                      "Données et sauvegardes contient la sauvegarde, l'export CSV, le fichier des routines et les "
                      'fichiers de calendrier.']),
        'backup': ('Vos données vivent sur cet ordinateur : gardez donc une copie ailleurs.',
                   ["Les photos volontairement importées dans l'Écran de veille photo sont incluses dans les "
                    'sauvegardes. Supprimer une photo ne réécrit pas les anciennes sauvegardes.',
                    'Ouvrez Plus, puis Réglages, puis Données et sauvegardes, touchez Faire une sauvegarde. Télécharger la dernière sauvegarde en fait d\'abord une nouvelle et la télécharge, pour que le fichier contienne tout jusqu\'à maintenant.'
                    '',
                    'Gardez ce fichier sur votre téléphone, une clé USB ou un autre ordinateur, et recommencez de '
                    'temps en temps.',
                    'Yusri fait aussi une sauvegarde tout seul chaque jour et garde les dernières avec les vôtres : '
                    "10 au début, ou 3, 5, 20 ou 30 selon le choix d'un administrateur sous Données et sauvegardes, "
                    'Stockage, Sauvegardes à conserver. Moins en retire aussitôt les plus anciennes, après avoir '
                    "demandé. Avant une mise à jour qui change la façon de conserver les données, il en garde une de plus, qui n'est jamais retirée toute "
                    'seule. Nettoyer les sauvegardes, sous Stockage, ne garde que la sauvegarde la plus récente et '
                    'la copie la plus récente avant une mise à jour et supprime les plus anciennes, après avoir dit '
                    'combien et combien de place cela libère ; vos données elles-mêmes et la deuxième copie restent. '
                    'Données et sauvegardes montre la dernière sauvegarde automatique.',
                    'Stockage, sur Données et sauvegardes, montre la place que Yusri prend sur cet ordinateur : vos '
                    'données (la base de données), les sauvegardes, les copies avant les mises à jour et les autres '
                    "fichiers, et ce qu'il reste de libre sur le disque. Son ⓘ indique où se trouve chaque partie, "
                    "avec le chemin complet et un bouton pour le copier, lu depuis l'application en marche, donc "
                    "exact sur n'importe quel ordinateur. Dans Docker, il nomme le dossier sur le serveur, et /data "
                    "dans Docker. Les modèles d'IA sont gardés par Ollama, pas dans ce dossier. Demander à Yusri "
                    'répond combien de place il prend et où sont les données, pour les administrateurs.',
                    'Deuxième copie : un administrateur peut y choisir un dossier, comme une clé USB ou un dossier '
                    'synchronisé par un autre ordinateur. Chaque sauvegarde y est aussi copiée, et la page montre la '
                    'dernière copie ou pourquoi elle a échoué, par exemple quand le disque est débranché.',
                    'Vos routines peuvent aussi y être téléchargées séparément, et restaurées sans rien supprimer.',
                    'La sauvegarde contient tout : stock, tickets, calendrier, routines, enfants, collecte des '
                    "poubelles, personnes et réglages. Rien n'est à enregistrer page par page. L'apparence, la langue et la barre de menu de chaque personne y sont aussi. Seuls la connexion et l'écran de veille photo sont à régler de nouveau sur chaque appareil."
                     '',
                    "Nouvel ordinateur : sur l'ancien, un administrateur touche Créer la sauvegarde de déménagement sous Données et sauvegardes, Emmener votre foyer ailleurs. Vers les iPhone de la famille, cela se passe de la même façon : le fichier va sur un iPhone, et la première page de l'app Yusri le restaure. Installez Yusri sur le nouveau, démarrez-le et, sur sa première page, touchez Repartir d'une sauvegarde et choisissez ce fichier. Une sauvegarde faite sur les iPhone de la famille convient aussi ; si elle y a été verrouillée par un mot de passe, Yusri le demande, et sans lui personne ne peut ouvrir le fichier. L'ancien ordinateur indique alors à chaque ouverture que la famille a déménagé, pour que vous n'utilisiez jamais deux copies par erreur : il n'est plus qu'en lecture, et seul un administrateur peut continuer à l'utiliser, après un avertissement que les deux copies divergent alors. À la main fonctionne aussi : placez la sauvegarde dans le dossier de données du nouvel ordinateur, nommée household.db, avant son premier démarrage.",
                    "Ouvrez ensuite l'adresse du nouvel ordinateur sur les téléphones. Le modèle d'IA est téléchargé "
                    'de nouveau par le script de démarrage.',
                    "Les photos de tickets conservées pour l'entraînement (seulement si un administrateur l'a activé "
                    "sous Données et sauvegardes, Données d'entraînement) ne sont dans aucune sauvegarde : la "
                    'sauvegarde de déménagement les laisse donc derrière. Les coches et les croix sont dans la base '
                    "de données et déménagent bien. Pour emporter les photos, copiez le dossier d'entraînement du "
                    'dossier de données de Yusri vers le dossier de données du nouvel ordinateur ; le ⓘ de Données '
                    'et sauvegardes indique où il se trouve.']),
        'online': ('Yusri fonctionne sans internet. Les fonctionnalités connectées sont les quelques fonctionnalités '
                   "facultatives qui en ont besoin, chacune désactivée jusqu'à ce qu'un administrateur l'active.",
                   ["Ouvrez Plus, puis Réglages, puis Fonctionnalités connectées. Chacune dit ce qu'elle fait, ce qui quitte la "
                    "maison, qui le voit, ce qu'ils peuvent lire ou non, et comment la désactiver.",
                    'Seul un administrateur peut en activer une, et seulement sur cette page. La désactiver défait '
                    "ce qu'elle avait mis en place.",
                    "Accès distant (Tailscale) : Yusri via Tailscale avec un vrai certificat, de n'importe où. Il "
                    "faut un compte Tailscale et l'application sur chaque téléphone. Où vivent vos données montre alors "
                    "son adresse sous Partout. Une fois Tailscale configuré sur l'ordinateur, le changement est "
                    'instantané : décoché, Yusri ne répond pas à son adresse Tailscale ; activé, il répond, sans '
                    'redémarrage.',
                    'Notifications push : des rappels sur le téléphone même quand Yusri est fermé. Elles passent par '
                    "le service push d'Apple ou de Google. Choisissez des messages sans contenu, ou le texte du "
                    'rappel chiffré pour que le service push ne puisse pas le lire. Chaque téléphone les active '
                    'ensuite pour lui-même avec Me notifier sur cet appareil, choisit ce qui en envoie (Liste du '
                    'jour, Alertes de tâche, Rendez-vous, Poubelles) et les arrête avec Arrêter sur cet appareil ; '
                    'les autres téléphones gardent les leurs. Elles arrivent aussi hors de la maison. Si les '
                    'notifications de Yusri sont désactivées dans les réglages du téléphone, la page le dit.'
                    " Sur un appareil partagé, seule la personne connectée reçoit des rappels. Les vôtres "
                    "reviennent quand vous vous reconnectez ici. Quand votre connexion sur cet appareil a expiré, un message dit seulement qu'il y a un rappel et qu'il faut se connecter. Après 30 jours, plus rien n'arrive.",
                    'Vérifier internet teste seulement si cet ordinateur peut joindre internet : une connexion vers '
                    "le serveur push de Google (ou d'Apple), sans donnée, seulement quand vous la touchez. Une "
                    "connexion ne veut pas dire que Yusri s'en sert : Yusri ne cherche jamais la météo, les "
                    'actualités ni les prix. Sans elle, ces fonctionnalités attendent et tout le reste continue de '
                    'fonctionner.',
                    "HTTPS à la maison (Caddy, À la maison · sécurisé sous Où vivent vos données) n'est pas une "
                    "fonctionnalité connectée : il n'a besoin d'aucun internet."]),
        'extras': ("Les extras de la maison sont de petites fonctionnalités qu'une famille peut activer : chacune "
                   "est désactivée tant qu'un administrateur ne l'active pas, et Yusri fonctionne pareil sans elle. "
                   "Aucune n'a besoin d'internet.",
                   ["Ouvrez Plus, puis Réglages, puis Extras de la maison. Chacune dit ce qu'elle fait ; un administrateur l'active ou la désactive avec son interrupteur."
                    '',
                    'Home Assistant : Home Assistant lit un court résumé (poubelles de ce soir et de demain, ce qui '
                    'expire dans les 3 jours, tâches du jour, prochain bilan, plans importés de demain, nombre de '
                    "lignes de la liste). Yusri n'appelle jamais Home Assistant. La page montre les lignes pour "
                    "configuration.yaml avec le jeton, et Nouveau jeton arrête l'ancien. Dessous, Une carte pour "
                    'votre tableau de bord donne une carte Markdown qui montre tout cela : dans Home Assistant, '
                    "Tableau de bord, ✎, Ajouter une carte, Markdown, Afficher l'éditeur de code, collez.",
                    "À utiliser bientôt : une carte de l'Accueil liste les aliments qui expirent dans les 3 jours. "
                    "Touchez Idées et l'IA suggère deux plats. Rien n'est enregistré.",
                    'Magasin le moins cher : sous Statistiques, Prix, quel magasin aurait été le moins cher pour ce '
                    "que vous achetez au moins deux fois, d'après vos tickets des 90 derniers jours, par kg, litre "
                    'ou pièce.',
                    "Résumé hebdomadaire : une carte de l'Accueil le dimanche avec les dépenses, le gaspillage et "
                    'les routines de la semaine, les prochains bilans des enfants, et les poubelles et plans de la '
                    'semaine suivante.',
                    "Mode enfants : l'Accueil d'un enfant reçoit aussi une carte Mes autocollants avec ses routines "
                    "sous forme d'autocollants et le nombre de jours d'affilée. L'Accueil garde la même disposition "
                    "que pour tous ; un enfant ne voit que ce que ses autorisations permettent, et rien sur l'argent "
                    'ni les médicaments.']),
        'inside': ('Comment Yusri fonctionne en interne : une petite IA lit et comprend, le code vérifie et calcule, '
                   'et vous confirmez.',
                   ["Qui fait quoi : le modèle d'IA (Ollama sur cet ordinateur, par défaut qwen3.5:4b) ne fait que "
                    'lire les photos et comprendre vos mots. Le code vérifie chaque lecture et calcule chaque fait, '
                    "date, montant et nombre. Rien n'est enregistré tant que vous ne touchez pas Enregistrer ou "
                    'Confirmer.',
                    "Un ticket, étape par étape : vous prenez ou choisissez une photo ou un PDF. L'IA lit le "
                    'magasin, la date, le texte imprimé de chaque ligne, le montant et le prix, et le total. Le code '
                    'vérifie ensuite les chiffres de contrôle des codes-barres et si les lignes donnent le total, et '
                    'marque ce qui ne va pas. Vous vérifiez sur la page de contrôle et touchez Enregistrer. '
                    'Facultatif, désactivé au départ : Préparation des photos de tickets peut découper, redresser ou '
                    "accentuer la photo avant que l'IA la lise.",
                    "Associer chaque ligne de ticket à vos produits : d'abord le texte imprimé exact que vous avez "
                    'déjà enregistré, par exemple BIO VOLLM 1,5% est votre Milch ; puis un code-barres déjà vu ; '
                    "puis un produit enregistré au nom presque identique ; puis, si un administrateur l'a activé, "
                    "l'outil d'association appris. Vous voyez chaque suggestion sur la page de contrôle et vous la "
                    "changez d'un toucher.",
                    'Après Enregistrer : chaque ligne devient un achat avec son texte imprimé, son code-barres, son '
                    'prix et sa catégorie. Le stock augmente, les dépenses sont comptées, et la photo est supprimée '
                    ': Yusri ne la garde jamais, seulement une empreinte pour repérer deux fois le même ticket. La '
                    'seule exception : quand un administrateur a activé Conserver les photos de tickets pour l\'entraînement'
                     " (Plus, Réglages, Données et sauvegardes, Données d'entraînement), la photo d'un ticket "
                    "confirmé reste dans le dossier d'entraînement de cet ordinateur.",
                    'Le stock est un journal, pas un nombre : acheté, utilisé et jeté sont chacun une entrée, et la '
                    'quantité est leur somme. Une erreur se corrige par une nouvelle entrée, si bien que '
                    "l'historique reste complet pour les statistiques et les prévisions.",
                    'Où tout est gardé : un seul fichier SQLite sur cet ordinateur, data/household.db, et rien '
                    'ailleurs. Un ticket est une ligne avec son magasin, sa date et son total, et ses lignes sont '
                    'des achats, chacun pointant vers un produit ; un produit porte le nom, la marque, le '
                    "code-barres, la taille d'emballage et la catégorie. Les entrées de stock pointent aussi vers un "
                    'produit, tout comme la liste de courses. Les personnes portent la famille, leur langue, leur '
                    "code PIN et ce que chacune peut atteindre ; tout ce qu'une personne ne fait que voir, comme "
                    "l'apparence et les cartes de l'Accueil, se trouve dans ses propres réglages. Le calendrier "
                    'contient les tâches, les routines ont leurs coches et leurs étoiles, les enfants ont leurs '
                    'bilans, les poubelles ont leurs jours de collecte, et les contrats et papiers sont tenus à part '
                    "des dépenses. Les photos de l'écran de veille vivent dans le même fichier : une sauvegarde est "
                    'donc une copie complète.',
                    'Ce qui ne peut jamais être modifié : une ligne de ticket enregistrée. Yusri refuse de la '
                    'changer ou de la supprimer, pour que les dépenses et les statistiques correspondent toujours '
                    'aux tickets enregistrés. Une erreur se corrige en annulant le ticket entier et en '
                    "l'enregistrant de nouveau, et seule la suppression d'un enfant retire des lignes pour de bon. "
                    "C'est aussi pourquoi une catégorie garde le mot sous lequel elle a été enregistrée, et seul ce "
                    'que vous en lisez peut être traduit.',
                    "Le plan de courses : le code calcule à quelle vitesse vous utilisez chaque produit d'après vos "
                    'achats et votre consommation, quand il sera épuisé, et le prochain jour de courses. Les '
                    'articles probablement nécessaires en découlent, avec la raison, comme épuisé ou bientôt épuisé.',
                    'Calendrier, poubelles et enfants : les jours de collecte viennent du PDF de votre service de '
                    "collecte, lu par le code (une photo est lue par l'IA). Les bilans des enfants suivent le "
                    "calendrier du pays du foyer là où Yusri en a un (l'Allemagne pour l'instant), calculé par le "
                    "code à partir de la date de naissance ; une photo de carnet est lue par l'IA, et vous confirmez "
                    'chaque date avec le carnet.',
                    "Demander à Yusri : l'IA choisit ce que vous voulez et remplit un court formulaire. Pour le "
                    'stock, les courses, les dépenses, les tâches, les routines, les poubelles et les bilans, le '
                    "code répond à partir de vos données. Les questions du type comment faire sont répondues d'après "
                    "ce guide. Seules les idées et les questions générales sont écrites par l'IA elle-même, et elles "
                    'le disent.',
                    "Ce que Yusri apprend de vos corrections, et ce qu'il n'apprend pas : oui, chaque correction que "
                    'vous confirmez sur un ticket est mémorisée. Le nom imprimé que vous avez associé à un produit '
                    "correspond tout seul sur le ticket suivant. Deux petits outils, l'association de produits et "
                    'les catégories apprises, se réentraînent en quelques millisecondes après chaque ticket '
                    'enregistré, sans IA. Les prévisions de courses apprennent à quelle vitesse vous utilisez les '
                    "choses. Chacun reste désactivé tant qu'il ne fait pas mieux que la méthode actuelle sur votre "
                    'propre historique.',
                    "Affinage : Yusri ne réentraîne pas lui-même le modèle d'IA, mais vous le pouvez, à la main et à "
                    'la maison : demandez comment affiner pour connaître les étapes. Cela demande un ordinateur '
                    "puissant et beaucoup de questions ou de tickets vérifiés. Pour mieux lire dès aujourd'hui, "
                    'choisissez un modèle plus grand sous Plus, Réglages, Modèle IA, ou laissez un ticket douteux passer à un '
                    'plus grand.',
                    "Tester un outil avant de l'activer : sous Plus, Réglages, Modèle IA, Paramètres avancés, Appris de vos "
                    'tickets, Test sur nos tickets apprend à partir de vos tickets plus anciens et teste sur le '
                    'cinquième le plus récent. Il montre combien chacun a trouvé de justes et à quelle fréquence il '
                    "s'est trompé en étant sûr. Il faut au moins 20 lignes enregistrées, et vos lignes les plus "
                    "récentes doivent contenir au moins un produit que les plus anciennes ont déjà appris ; s'il n'y "
                    "en a aucun, il n'y a rien à reconnaître et Yusri dit qu'aucun test n'était possible au lieu de "
                    'montrer un score.',
                    "Où tout se trouve : la base de données est sur cet ordinateur. L'IA tourne ici, ou sur un "
                    "serveur d'IA de votre maison que vous choisissez. Rien n'est envoyé sur internet tant qu'un "
                    "administrateur n'active pas une fonctionnalité connectée, et chacune est listée sous Plus, "
                    'Réglages, Fonctionnalités connectées.',
                    'Pourquoi une IA locale sans internet : elle lit les photos de tickets et les carnets des '
                    'enfants et comprend vos propres mots en allemand ou en anglais, et tout reste à la maison. Elle '
                    "peut être plus lente qu'une IA dans le cloud, et elle peut mal lire : c'est pourquoi le code la "
                    'vérifie et pourquoi vous confirmez.']),
        'finetune': ("L'affinage apprend au même modèle d'IA ouvert les mots ou les tickets de votre famille. Vous "
                     "le faites à la main sur votre propre ordinateur ; Yusri n'entraîne jamais lui-même un modèle, "
                     'et rien ne quitte votre maison.',
                     ['Quand cela vaut la peine : pour Demander, avec 200 questions ou plus vérifiées par une '
                      'personne ; pour les tickets, avec 100 à 200 photos de tickets accompagnées de fichiers de '
                      "réponses, venant de nombreux magasins. Avec moins, il n'apprend rien d'utile. Essayez d'abord "
                      "un modèle plus grand sous Plus, Réglages, Modèle IA : c'est bien moins de travail.",
                      'Les étapes, de bout en bout : choisir le modèle de base, exporter et vérifier les données, '
                      'entraîner un petit complément (un adaptateur LoRA), le transformer en modèle Ollama, le '
                      "mesurer face au modèle actuel, et seulement s'il est meilleur le choisir sous Plus, Réglages, Modèle "
                      "IA. Le guide d'affinage dans la documentation de Yusri (docs/FINE_TUNING.md) donne chaque "
                      'commande.',
                      "Choisir le modèle : entraînez le même modèle que Yusri utilise aujourd'hui, par défaut "
                      "qwen3.5:4b, à partir de ses poids d'origine sur Hugging Face (sa page ollama.com indique où "
                      "ils sont), pour que la comparaison soit loyale. Vérifiez sa licence, et que l'outil "
                      "d'entraînement, llama.cpp et Ollama le prennent tous en charge.",
                      'Quel ordinateur : un Mac avec puce Apple et 16 Go peut entraîner un modèle 4B pour Demander '
                      'avec MLX ; les tickets, qui sont des photos, demandent 32 Go. Sous Linux ou Windows, il faut '
                      'une carte graphique NVIDIA de 12 à 16 Go, avec Unsloth. Un ordinateur sans puce graphique, '
                      'comme un petit serveur domestique, mettrait des jours.',
                      "Collecter pendant l'usage normal : c'est désactivé tant qu'un administrateur n'active pas "
                      "Collecter des données d'entraînement sous Plus, Réglages, Données et sauvegardes, Données "
                      "d'entraînement. Demander montre alors une coche et une croix sous chaque réponse : la coche "
                      "dit que j'ai compris la question, la croix vous laisse choisir ce que vous vouliez dire dans "
                      "une courte liste. Seules les questions d'un adulte sont gardées, jamais celles d'un enfant. "
                      "La page montre combien il y en a par rapport aux 200 qui valent la peine d'être utilisées "
                      "pour l'entraînement, et Supprimer tout ce qui a été collecté efface tout.",
                      'Emmener votre foyer ailleurs : la sauvegarde de déménagement contient les coches et '
                      "les croix, mais pas les photos de tickets conservées, car aucune sauvegarde n'en contient "
                      "jamais. Copiez vous-même le dossier d'entraînement du dossier de données de Yusri vers le "
                      'dossier de données du nouvel ordinateur ; le ⓘ de Données et sauvegardes indique où il se '
                      "trouve. Supprimez ensuite tout ce qui a été collecté sur l'ancien ordinateur si vous n'en "
                      'avez plus besoin là.',
                      "Conserver les photos de tickets est un choix distinct d'administrateur, sur la même page. Chaque "
                      'ticket que vous confirmez garde alors sa photo avec un fichier de réponses fait de ce que '
                      'vous avez enregistré après correction (magasin, date, total, articles avec nom et prix). Un '
                      "scan que vous jetez n'est jamais conservé, pas plus qu'un PDF ou un scan d'enfant. Les photos "
                      'restent dans data/training/receipts sur cet ordinateur, jamais dans les sauvegardes, les '
                      "exports, git ni aucun envoi, et la page montre la place qu'elles prennent. Elles peuvent "
                      'montrer des chiffres de carte, un numéro de fidélité ou une adresse.',
                      'Sortir les données : sur une copie de la base de données, jamais la vraie, '
                      'scripts/export_training.py ask avec --checked construit train.jsonl et valid.jsonl à partir '
                      "des questions marquées d'une coche ou d'une croix, sans rien à modifier. Sans --checked, il "
                      'écrit chaque question dans un CSV à corriger à la main, comme avant. Pour les tickets, il '
                      'prend data/training/receipts, ou tout dossier de photos chacune avec un fichier de réponses, '
                      'comme proof/receipts. Les fichiers vont dans data/training, qui ne va jamais dans git.',
                      'Entraîner sur un Mac : installez mlx-lm dans son propre environnement Python, lancez '
                      'mlx_lm.lora avec le nom Hugging Face du modèle et le dossier de données, et regardez la perte '
                      "baisser sur les questions mises de côté. Ensuite mlx_lm.fuse fusionne l'adaptateur dans un "
                      'modèle complet.',
                      'Entraîner sous Linux ou Windows : avec une carte NVIDIA, installez Unsloth et suivez son '
                      'notebook pour votre modèle : chargez-le en 4 bits, ajoutez un adaptateur LoRA, entraînez sur '
                      'train.jsonl et enregistrez-le directement en fichier GGUF. Sous Windows, faites cela dans '
                      'WSL2 avec Ubuntu.',
                      'Vers Ollama : convertissez le modèle fusionné en GGUF avec llama.cpp et réduisez-le en '
                      "Q4_K_M, sauf si Unsloth l'a déjà fait. Copiez le modèle de conversation avec ollama show "
                      'qwen3.5:4b --modelfile, faites pointer sa ligne FROM vers votre fichier et lancez ollama '
                      'create yusri-family:4b. Un modèle qui lit des photos demande aussi de convertir sa partie '
                      "image, l'étape la plus difficile.",
                      'Mesurer avant de changer : lancez proof/typed.py et proof/bench_receipts.py avec le nouveau '
                      "modèle et comparez avec les résultats de votre modèle actuel. Ne changez que s'il est meilleur pour ce que vous lui avez "
                      'appris et pas moins bon pour le reste. Votre ancien modèle reste installé : vous pouvez donc '
                      'revenir en arrière sous Plus, Réglages, Modèle IA.',
                      "À garder en tête : un adaptateur ne convient qu'à un modèle de base précis, donc un nouveau "
                      'modèle de base veut dire réentraîner. Seules les lignes vérifiées par une personne sont de '
                      'bons professeurs. Supprimez la copie et data/training quand vous avez fini.',
                      "Partager un modèle pour votre pays : quelqu'un qui a le matériel peut affiner sur des tickets "
                      'de magasins de son pays, le mesurer et le publier, par exemple sur ollama.com, pour que '
                      "d'autres familles Yusri de ce pays lisent mieux les tickets en choisissant ce modèle sous "
                      "Plus, Réglages, Modèle IA. Ne partagez qu'un modèle entraîné sur des photos que vous avez vous-même "
                      "vérifiées : les tickets peuvent montrer l'adresse du magasin, des chiffres de carte et des "
                      "numéros de fidélité, et un modèle peut retenir une partie de ce qu'il a vu : recadrez ou "
                      "masquez donc d'abord les parties personnelles. Ne l'entraînez jamais sur les photos d'une "
                      'autre famille. Yusri ne téléverse jamais rien lui-même : partager est toujours votre propre '
                      'démarche.']),
        'ai': ('La page Modèle IA, sous Plus, Réglages, choisit quelle IA lit les tickets et répond aux questions, et quel '
               'ordinateur la fait tourner.',
               ["Où tourne l'IA : Cet ordinateur, ou un serveur d'IA de votre réseau, qui peut être n'importe quel "
                "Mac, PC ou ordinateur Linux resté allumé et ayant Ollama. Sous Configurer un serveur d'IA, "
                "choisissez son système, collez la ligne unique qui s'y trouve ou téléchargez le script, puis "
                'touchez Trouver des serveurs IA ou saisissez son adresse et touchez Vérifier. Pour désactiver de '
                "nouveau le serveur d'IA, lancez la ligne de désactivation de la même page sur le serveur d'IA "
                "lui-même : elle ferme Ollama au réseau. Si le serveur d'IA ne répond pas, cet ordinateur lit à sa "
                'place, plus lentement.',
                'Pourquoi la lecture peut être lente : un ordinateur sans puce graphique, comme un petit serveur '
                'Linux, met des minutes par ticket ; un Mac avec puce Apple ou un PC avec carte graphique met bien '
                "moins d'une minute. La page montre le temps par ticket sur cet ordinateur, et un serveur d'IA sur "
                "un ordinateur plus rapide est la solution. Yusri continue de lire quand l'écran d'un téléphone "
                "s'éteint, et le ticket s'ouvre quand c'est fini.",
                'Choisir un modèle : Pour cet ordinateur nomme le meilleur modèle testé qui tient dans sa mémoire. '
                'Installer télécharge un modèle, Utiliser bascule dessus, Tester lit 5 tickets inventés, jamais les '
                'vôtres, pour que les modèles puissent être comparés, Libérer le sort de la mémoire et Retirer le '
                'supprime. Les modèles plus grands lisent mieux mais demandent plus de mémoire et de temps.',
                "C'est la mémoire qui décide de ce qui peut tourner, pas l'espace disque. Yusri ne démarre l'IA que "
                "s'il reste assez de mémoire libre pour les autres programmes : Garder libre pour les autres "
                "programmes vaut 1 Go sur un ordinateur de 8 Go ou moins, sinon 2 Go. S'il dit qu'il n'y a pas assez "
                "de mémoire libre, fermez d'autres programmes, choisissez un modèle plus petit ou utilisez un "
                "serveur d'IA. Garder le modèle chargé après usage fait démarrer la lecture suivante plus vite mais "
                'garde la mémoire occupée.',
                "Paramètres avancés, la dernière ligne de Où tourne l'IA, ouvre une page pour essayer des choses, et "
                "tout y est désactivé tant que quelqu'un ne l'active pas. Appris de vos tickets teste deux petits "
                'outils, sans IA, sur vos propres tickets avant que vous en activiez un. Préparation des photos de '
                'tickets peut découper le tableau, redresser le ticket, foncer une impression pâle ou lire un long '
                'ticket en plusieurs parties, lire deux fois quand les lignes ne donnent pas le total, ou envoyer un '
                'ticket dont le total ne tombe toujours pas juste vers un modèle plus grand. Chaque étape coûte du '
                "temps : n'en activez une que si les tickets sont souvent mal lus, scannez-en quelques-uns et "
                'comparez ; son i explique chaque étape.',
                "Quand le modèle d'IA ne tourne pas, tout le reste fonctionne. Un bouton qui en a besoin, comme Capturer, Importer, ou la lecture d'un carnet d'enfant, d'un calendrier de poubelles, d'un contrat ou d'un planning, le dit dans une fenêtre quand vous le touchez, et refonctionne dès que le modèle tourne. Demander à Yusri s'ouvre quand même et répond aux questions sur Yusri lui-même ; si une question a besoin de l'IA, il le dit alors, et vos mots restent dans le champ.",
                "Seul un administrateur peut changer les réglages de l'IA."]),
        'setup': ('Yusri tourne sur un seul ordinateur Mac, Windows ou Linux à la maison. Un ordinateur suffit ; '
                  'tout le reste est facultatif.',
                  ["Cet ordinateur a d'abord besoin d'Ollama et d'uv installés. S'il manque l'un des deux, le script "
                   "de démarrage dit comment l'obtenir.",
                   'Sur Mac ou Linux, lancez ./start.sh. Sous Windows, lancez start.bat.',
                   "Le premier démarrage télécharge le modèle d'IA qui convient à cet ordinateur, environ 3 Go, ce "
                   "qui prend un moment. Le script numérote ses étapes et montre l'avancement de chacune des étapes "
                   'lentes.',
                   "Sous Linux, si un pare-feu empêche les téléphones d'entrer, Yusri affiche au démarrage la "
                   'commande unique qui ne laisse entrer que le réseau de la maison.',
                   "Docker est une autre façon d'installer, si l'ordinateur fait déjà tourner des conteneurs : "
                   "compose.yaml fait tourner Yusri seul, et son IA peut être l'Ollama de l'ordinateur, un second "
                   "conteneur ou un serveur d'IA.",
                   "Les téléphones et tablettes n'ont rien à installer. Ouvrez l'adresse que l'ordinateur affiche, "
                   "sur le même Wi-Fi. Yusri ne répond qu'aux adresses de la maison : les chiffres qu'il affiche, le "
                   "nom de l'ordinateur ou un nom se terminant par .local. Un autre nom affiche unknown_host tant "
                   "qu'il n'est pas ajouté à HOUSEHOLD_HOSTS.",
                   'La première page demande qui vous êtes : touchez votre nom. Une personne ayant un code PIN '
                   'personnel le saisit une fois sur chaque téléphone. Le téléphone se souvient de vous. Pour '
                   'changer, touchez votre nom en haut. Pour vous déconnecter, Plus, Réglages, Mon profil, Se déconnecter de '
                   "cet appareil. Si la page dit qu'elle ne peut pas joindre Yusri, vérifiez que l'ordinateur est "
                   'allumé et que le téléphone est sur le Wi-Fi de la maison, puis touchez Réessayer.',
                   'Plus, Réglages, Où vivent vos données liste chaque adresse qui fonctionne, la meilleure en premier, avec '
                   "Utilisez celle-ci sur vos téléphones sur la meilleure : Partout (Tailscale, tant que l'Accès "
                   'distant est activé), À la maison · sécurisé (Caddy, le propre certificat de Yusri créé sur cet '
                   'ordinateur, sans internet ni compte) et À la maison · simple (HTTP simple, toujours). Chacune a '
                   'un bouton Copier. La page montre comment faire confiance au certificat sur un iPhone et sur un '
                   'téléphone Android. Sur un iPhone, cela marche dans un onglet privé mais pas dans Safari normal ? Supprimez les '
                   'anciennes données de Safari pour cette adresse : Réglages, Apps, Safari, Avancé, Données de '
                   "sites web, cherchez l'adresse, balayez vers la gauche, Supprimer, puis rouvrez-la. Avec le "
                   'script de démarrage, un administrateur y active À la maison · sécurisé, et il démarre au '
                   'prochain démarrage de Yusri.',
                   "Le guide de l'utilisateur détaille chaque étape sous Installer Yusri."]),
        'general': ('Yusri garde votre foyer au même endroit.',
                    ['Chaque fenêtre contextuelle se ferme quand vous cliquez ou touchez en dehors de son panneau, '
                     'sur ordinateur, tablette ou téléphone. Échap et Annuler fonctionnent aussi. Si vous avez saisi ou modifié quelque chose, Yusri demande d\'abord s\'il faut quitter sans enregistrer : Rester ici ou Abandonner. C\'est pareil pour la flèche de retour et le menu sur une page avec un formulaire. Une action non confirmée est annulée, et une suppression n\'est jamais approuvée ainsi. Les modifications déjà enregistrées ne sont pas annulées. Le premier '
                     "toucher en dehors ferme seulement la fenêtre, sans activer la page ni l'onglet en dessous.",
                     'Sur un ordinateur, touchez la flèche en bas de la barre latérale pour la faire passer de '
                     "libellés à icônes. Cet appareil retient votre choix. L'Accueil commence par un message de "
                     'bienvenue et vos cartes du foyer. Touchez un résumé pour ouvrir sa page. Le crayon choisit et '
                     "ordonne les cartes dans chaque section de l'Accueil Famille ; votre choix vous suit sur chaque "
                     'appareil. Le bouton Demander à Yusri ouvre la zone de texte en bas à droite.',
                     'Dans les listes sous Plus, chaque page a une icône ronde dans sa propre couleur. La page elle-même et ses cartes restent sobres, et les boutons et les mises en évidence prennent la couleur de votre palette, choisie sous Réglages, Apparence et langue.',
                     'Stock : ce que vous avez. Courses : votre liste de courses. Calendrier : événements et tâches.',
                     'Plus : routines, enfants, collecte des poubelles, statistiques, achats, produits et réglages. '
                     'Barre de menu, là, règle vos onglets.',
                     'Chaque zone de texte a un x gris qui la vide. Chaque zone de nom de produit propose les '
                     "produits enregistrés pendant la saisie : touchez-en un pour l'utiliser.",
                     'Tout ce qui concerne un enfant, comme les tâches, rendez-vous, routines et la page Enfants, '
                     "s'affiche pour chaque parent. Un changement sur un téléphone apparaît sur l'autre en une "
                     'dizaine de secondes.',
                     'Chaque page montre son titre dans la barre du haut, avec une flèche de retour sur les pages '
                     "intérieures et un i : il dit à quoi sert la page, et Demander à Yusri y montre l'aide "
                     'complète.',
                     "Toucher l'onglet où vous êtes déjà garde la page telle quelle, y compris une question en cours "
                     'de saisie ou ma réponse, et remonte en haut. Sur une page intérieure, cela revient au début de '
                     "l'onglet.",
                     "Demandez-moi comment utiliser n'importe lequel de ces éléments, ou des idées d'après vos "
                     'données.'])},
 'es': {'photos': ('El salvapantallas de fotos muestra tus fotos favoritas cuando el calendario está inactivo.',
                   ['Un administrador abre Más → Ajustes → Salvapantallas de fotos. Subir fotos es el botón principal de la '
                    'barra de herramientas; Nuevo álbum crea un álbum. Se admiten JPEG, PNG, WebP y HEIC de hasta 25 '
                    'MB y 60 megapíxeles por imagen, con un máximo de 1 000 fotos y 512 MB tras el cambio de tamaño. '
                    'Las copias normalizadas se quedan en tu servidor, sin metadatos de origen y sin usarse para '
                    'entrenar la IA; los duplicados se guardan una sola vez.',
                    'Elige un álbum encima de la cuadrícula; al cambiar de álbum se borra la selección. Álbum ⋯ '
                    'ofrece Renombrar y Eliminar; eliminar un álbum conserva sus fotos. Selecciona fotos una a una o '
                    'toca Seleccionar las fotos mostradas: aparece la barra de selección con Añadir al álbum, Más y '
                    'Borrar selección. Más permite mostrar u ocultar las fotos elegidas en el salvapantallas, '
                    'quitarlas del álbum elegido o eliminarlas tras confirmar. Eliminar todas las fotos está '
                    'directamente en la barra de herramientas y pide confirmación.',
                    'El filtro ordena por nombre, por las más recientes primero o con un orden manual. Reordenar '
                    'activa el orden manual y muestra unos tiradores: suelta un tirador sobre otra foto para moverla '
                    'ahí. Subir y Bajar dan el mismo orden guardado con un teclado o en un teléfono. Finalizar '
                    'ordenación oculta los controles. El álbum y el orden elegidos se mantienen mientras gestionas '
                    'las fotos.',
                    'Abre Ajustes de reproducción y vista previa para activar el salvapantallas en este dispositivo, '
                    'y elige los minutos de inactividad, los segundos por foto, el orden aleatorio y los álbumes '
                    'destacados. Usar todas las fotos destacadas borra la elección de álbum. La vista previa empieza '
                    'al instante; la visualización automática solo empieza con el calendario inactivo, con un adulto '
                    'con la sesión iniciada y sin ningún cuadro de diálogo ni campo activo. Un toque o una tecla la '
                    'cierra. Tu dispositivo controla cuándo se apaga la pantalla.',
                    'Las copias de seguridad, también las que mueves, incluyen las fotos y los álbumes. Eliminar '
                    'fotos no reescribe las copias antiguas. Los escaneos de tickets y documentos nunca entran solos '
                    'en esta biblioteca. Los niños y los dispositivos sin sesión no pueden acceder a las fotos; solo '
                    'los administradores gestionan la biblioteca.']),
        'imports': ('Importar un plan convierte un archivo que traes en entradas del calendario: el plan de '
                    'temporada de un club, el año de la guardería, la exportación de un calendario del teléfono.',
                    ['Abre Calendario y luego Importar, o Importar un plan en la página de un niño. Elige un archivo '
                     'CSV o TSV (una tabla con una columna de fechas), un archivo de calendario .ics o un .zip de '
                     'ellos, varios a la vez si quieres, y ponle un nombre al plan, por ejemplo Club de fútbol.',
                     'Desde un teléfono: Google Calendar (y la mayoría de los teléfonos Android) exporta un .zip en '
                     'calendar.google.com, en Configuración, Importar y exportar; un calendario del iPhone se '
                     'exporta desde un Mac en Calendario, Archivo, Exportar; Outlook en Windows usa Archivo, Guardar '
                     'calendario. Se dejan fuera las entradas terminadas hace más de un mes, las horas de otras '
                     'zonas se convierten a tu hora y las repeticiones se incluyen. Una repetición que Yusri no '
                     'puede conservar tal cual, como una semana sí y otra no, llega como sus fechas del próximo año. '
                     'Incluir el año pasado trae también el último año, y con varios calendarios eliges la persona y '
                     'en qué se convierten, calendario por calendario.',
                     'Cada fila se muestra con la línea de la que viene. Para cada una elige Evento, Tarea, '
                     'Recordatorio, Rutina, Evento y recordatorio u Omitir, y para quién. Yusri propone una opción '
                     'según el aspecto de la fila: los días de cierre se convierten en un evento con un recordatorio '
                     '14 días antes para organizar el cuidado, las cosas que hay que llevar en un recordatorio la '
                     'tarde anterior, y los plazos en una tarea para ese día.',
                     'Elegir para todos los de un tipo cambia de golpe todas las filas de ese tipo, y para un '
                     'recordatorio cuántos días antes. No se guarda nada hasta que toques Guardar, y entonces se '
                     'guarda todo junto.',
                     'Para quién admite una o varias personas, por ejemplo los dos padres para un plan escolar; si '
                     'no eliges ninguna, es para todos. Cada fecha indica para quién es: toca el lápiz de al lado '
                     'para elegir otras personas solo para esa fecha. Una rutina es para una persona o para todos, '
                     'así que una fila de rutina con varias personas no se guarda hasta que elijas una sola o la '
                     'conviertas en un evento.',
                     'La próxima vez que importes el mismo plan con el mismo nombre, Yusri recuerda sus personas y '
                     'tus elecciones, y muestra qué es nuevo, qué ha cambiado y qué ha desaparecido. Las filas '
                     'iguales se omiten, y las desaparecidas se pueden quitar junto con sus recordatorios.',
                     'En el calendario, De un plan muestra solo lo que ha traído un plan.',
                     'Un PDF o una foto, elegidos solos, se leen página por página. En un PDF con texto, el código '
                     'encuentra cada fecha y la IA escribe las filas; una fecha que da la IA y que no está en el '
                     'archivo se marca y se omite, igual que un día de la semana que no coincide. En varios días, '
                     'como una semana de vacaciones, la fecha de fin sale del archivo aunque la IA lea solo el '
                     'primer día, y la fila dice Fecha de fin del archivo. Sin la IA, un PDF con texto sigue dando '
                     'una fila por fecha. Un escaneo o una foto necesita la IA: comprueba cada fecha con el papel.',
                     'No se descarga nada de internet: tú traes el archivo y nunca se conserva.']),
        'kids': ('Niños lista, para cada niño, las revisiones, los controles dentales, las vacunas y sus propias '
                 'actividades, con un recordatorio para pedir cada cita.',
                 ['Abre Más, luego Niños, y toca Añadir un niño. Escribe su nombre y la fecha de nacimiento. Marca '
                  'Comprobaré yo mismo todas las fechas: las fechas se calculan o se leen y pueden estar mal o '
                  'faltar, así que vosotros, los padres, las comparáis con el Kinderheft, el Kinderpass del dentista '
                  'y el Impfpass, y las corregís.',
                  'Un administrador puede eliminar a un niño por completo con '
                  "Eliminar al niño por completo, tras los tres puntos arriba en su página"
                  ': muestra lo que se borra para siempre y lo que se queda, y pide el nombre del niño. Quitar '
                  'la lista de este niño solo quita las listas.',
                  'Cuando Yusri conoce el calendario del país del hogar, lo rellena a partir de la fecha de '
                  'nacimiento. Para Alemania va de la U1 a la J2, con los controles dentales FU y luego cada 6 '
                  'meses, y una línea por dosis de vacuna; las dosis de la misma visita comparten un recordatorio. '
                  'Alemania es por ahora el único país con un calendario preparado: en cualquier otro sitio no se '
                  'rellena nada, porque aplicar las fechas de un país a otro sería un error. Entonces el niño '
                  'empieza con listas vacías, y la familia añade sus propias líneas o escanea una página de la '
                  'cartilla y confirma lo que se encontró. Cada línea se puede cambiar o quitar: decide tu médico.',
                  'Cada línea recibe una tarea para pedir cita, unos días antes de que empiece su plazo: 90 días, '
                  'salvo que lo cambies en la página Niños. Cada línea puede tener su propio número. Aparece en el '
                  'Inicio de todos, no solo en el del niño.',
                  'Toca la marca cuando esté hecho y elige la fecha. Una línea que se repite, como el dentista cada '
                  '6 meses, vuelve a empezar desde esa fecha. '
                  "Para corregir una fecha guardada, toca la línea y cambia o vacía Hecha el. Eliminar está tras sus tres puntos."
                  ' Las líneas quitadas se guardan plegadas en Líneas '
                  'quitadas, al final de la página del niño: Recuperar devuelve una, con su fecha de realización, y '
                  'la papelera elimina una para siempre, con sus fechas. Una fecha escaneada para una línea quitada '
                  'también ofrece Recuperar, para que vuelva a su propia lista. Una línea que no vas a hacer, como '
                  'una vacuna desaconsejada por el médico o puesta en el extranjero, puede quedarse en la lista como '
                  'No planificado: elige No planificado tras sus tres puntos, con un motivo si quieres. Aparece en '
                  'gris, no tiene recordatorio y no cuenta como pendiente perdida. Planificar de nuevo lo deshace, y '
                  'una fecha de realización guardada después para ella cuenta como hecha.',
                  'Escanear la cartilla es opcional: Yusri ya lista las revisiones habituales, los controles '
                  'dentales y las vacunas a partir de la fecha de nacimiento, con recordatorios. Un escaneo solo '
                  'ahorra copiar fechas ya escritas, por ejemplo las de antes de empezar con Yusri. No se añade ni '
                  'se elimina nada por sí solo: una vacuna leída del Impfpass va a la dosis listada a la que '
                  'corresponde, la primera abierta de su serie, y al guardar, esa dosis queda hecha en la fecha del '
                  'carnet y desaparece su recordatorio de cita. Una vacuna sin línea correspondiente se puede añadir '
                  'como línea nueva u omitir; las dosis que no están en el carnet siguen abiertas con sus '
                  'recordatorios.',
                  'Escanear la cartilla, en la página del niño, lee el nombre, la fecha de nacimiento y las fechas '
                  'del Kinderheft, del Kinderpass del dentista o del Impfpass, y las pegatinas de las vacunas. Tarda '
                  'unos treinta segundos, una página del Impfpass cerca de un minuto, y puedes pasar a otra página o '
                  'app mientras tanto: Yusri sigue leyendo, y la página se abre cuando vuelves al niño. Una página '
                  'del Impfpass se lee dos veces, la segunda solo su página izquierda, lo que encuentra más '
                  'pegatinas; una línea en la que las dos lecturas no coinciden se marca para revisar. El código '
                  'asigna cada vacuna a la siguiente dosis abierta. Compruebas cada fila antes de guardar, y la foto '
                  'no se conserva.',
                  'Añadir un niño puede rellenar el nombre y la fecha de nacimiento a partir de una foto de la '
                  'cartilla.',
                  'Añadir una actividad propia sirve para cualquier otra cosa, como un curso de natación o la '
                  'matrícula escolar, por fecha o por edad.',
                  'Con cita permite convertir la tarea de recordatorio en la cita del calendario.']),
        'waste': ('La recogida de los contenedores lee el calendario de tu empresa de recogida y te avisa la tarde anterior.',
                  ['Abre Más y luego Contenedores. Toca primero Contenedores y recordatorios, el botón de ajustes junto al +: elige tu empresa, '
                   'marca los contenedores de los que quieres un recordatorio, y quién los saca: una o varias '
                   'personas, o todos. La alerta del teléfono, ahí mismo, fija cuándo suenan los teléfonos para '
                   'todos los días de recogida a la vez, y solo los enlaces de calendario de las personas elegidas '
                   'reciben los días de recogida.',
                   'Toca + y Leer un calendario (mientras no haya fechas, el botón está en la página) y elige el PDF de la empresa, como el Entsorgungskalender de ALBA. El '
                   'código lee exactamente cada dibujo de contenedor. Una foto la lee la IA y funciona mejor con un '
                   'mes por foto.',
                   'Compruebas cada fila antes de guardar: desmárcala, o cambia la fecha o el contenedor. Volver a '
                   'comprobar con la IA revisa un PDF mes a mes y marca dónde ve otra cosa.',
                   'Cada día de recogida con un contenedor elegido recibe una tarea el día anterior, por ejemplo '
                   'Sacar los residuos orgánicos y el contenedor amarillo. Aparece en Inicio y en el Calendario.',
                   'Cada color debe coincidir con el dibujo del contenedor en el calendario de tu empresa. Cambia '
                   'los colores y los nombres, o añade un contenedor, en Contenedores y recordatorios.',
                   'Toca una recogida para cambiarla; Eliminar está tras sus tres puntos. Leer el calendario del año siguiente con '
                   'Reemplazar marcado sustituye los días que vienen.']),
        'contracts': ('Contratos guarda lo que pagas con regularidad, hasta cuándo, y si lo has cancelado, además de '
                      'los documentos que caducan y las garantías.',
                      ['Abre Más y luego Contratos. Arriba ves lo que cuestan tus contratos en vigor al mes y al '
                       'año.',
                       'Toca + y Escribir a mano para añadir un gimnasio, internet, móvil, streaming, energía, seguro o '
                       'mutua de salud: el precio y cada cuánto pagas, el inicio, cuándo termina el plazo actual, '
                       'cuántos meses se renueva y el preaviso, tal como figura en tu contrato.',
                       'O toca + y Escanear, y elige una foto o un PDF del contrato. La IA solo rellena lo que encuentra '
                       'en la página; comprueba cada campo antes de guardar. El archivo no se conserva.',
                       'Yusri calcula el último día para cancelar a partir de tus propias fechas: el fin del plazo '
                       'menos el preaviso. Si falta algo, te pide que lo añadas en lugar de adivinar. También puedes '
                       'escribir tú el último día.',
                       'Yusri no conoce ninguna norma legal y no da consejos: no dice si hay que cancelar ni cómo, y '
                       'no escribe cartas. Cada proveedor tiene su manera, por teléfono, correo electrónico, correo '
                       'postal o en línea.',
                       'A menos de 30 días de un último día, el contrato aparece en rojo, en Inicio y en el '
                       'calendario de tu teléfono si te has suscrito a él.',
                       'En un contrato, Precio guarda un precio nuevo desde una fecha; los anteriores quedan en su '
                       'historial. Cancelado anota el día, cómo, la fecha de fin y si el proveedor lo confirmó. Editar cambia lo que guardaste, en contratos, papeles y garantías por igual. Más lo finaliza o lo elimina.',
                       'Los documentos (DNI, pasaporte, carné de conducir, permiso de residencia, ITV) se añaden con '
                       'Escribir a mano, con su fecha de caducidad y con cuántos meses antes quieres un '
                       'recordatorio.',
                       'Una garantía parte de un ticket: abre Compras, abre el ticket, toca Mantener para garantía y '
                       'elige la línea. Su fecha de fin se rellena dos años después de la fecha del ticket y se '
                       'puede cambiar.',
                       'Costes por año, arriba del todo, muestra lo que costó cada contrato en un año, con un CSV para tus propios papeles. '
                       'Estadísticas muestra los costes de los contratos aparte de la compra, así que nada se cuenta '
                       'dos veces.',
                       'Pregúntame, por ejemplo: ¿qué contratos tenemos? o ¿cuándo puedo cancelar el gimnasio? '
                       'Respondo con lo que has guardado, nunca con consejos legales.',
                       'Los niños nunca ven los contratos, los documentos ni los precios.']),
        'names': ('Productos, en Más, tiene dos pestañas: los productos, todos los que se han guardado, y Nombres '
                  '(antes Traducción de existencias), '
                  "que guarda cada producto y cada categoría en los dos idiomas de tu hogar, para"
                  ' que cada persona lea en su propio idioma.',
                  ['Abre Más, luego Productos y después la pestaña Nombres. '
                  "En una pantalla estrecha, toca un nombre para abrirlo. Escribe en cualquiera de las dos casillas para corregirlo; Yusri conserva tu versión.",
                   'Tus propias categorías están en la misma lista, marcadas Tu categoría propia, y funcionan igual. '
                   'Son las palabras que trajeron tus tickets, como Blumen o Colegio, que antes se leían igual en '
                   'los dos idiomas. Una categoría conserva la palabra con la que se guardó, porque cada producto y '
                   'cada línea de ticket apunta a ella: solo cambia lo que lees, y su fila no tiene papelera.',
                   'Se listan todas las categorías, vengan como vengan. Las seis propias de Yusri (Alimentos, '
                   'Bebidas, Hogar, Medicamentos, Higiene, Otros) están marcadas Categoría propia de Yusri: son '
                   'palabras de Yusri en los dos idiomas, así que sus casillas son solo de lectura y no tienen botón '
                   'de traducción.',
                   'En Filtrar, Todo, Productos, Categorías, Igual y No usado filtran la lista. Igual muestra los '
                   'nombres escritos igual en los dos idiomas, como Fool | Fool; salen primero. No usado muestra los '
                   'nombres que ya no usa ningún producto, línea de ticket ni artículo de una lista abierta, para '
                   'que puedan desaparecer.',
                   'En Ticket ves todas las formas en que se imprimió cada producto en tus '
                   'tickets, con las palabras del propio ticket, sin traducir. Toca un texto para corregir una mala '
                   'lectura y pulsa Intro: el ticket conserva lo que se leyó, la página muestra tu corrección y el '
                   'siguiente ticket encuentra el producto con cualquiera de las dos grafías. Un nombre que es solo '
                   'el texto de un ticket, como SULANINEN, cuenta como usado.',
                   'Cada nombre tiene un botón de traducción junto a su nota. Traduce lo que hay ahora en las '
                   'casillas, incluso lo escrito sin guardar: primero un nombre guardado casi idéntico, como '
                   'Zwiebeln para Zwieblen, y si no, la IA. Si ya encaja, dice Está bien así.',
                   'La marca acepta la sugerencia; un duplicado mal escrito se une al nombre correcto. La x la '
                   'rechaza. No se guarda nada, así que cada toque traduce de nuevo, y un segundo toque pide otra '
                   'formulación. Guardar un nombre conserva tu búsqueda y tu posición.',
                   'La papelera quita solo la traducción, y un nombre que aún se usa se traduce de nuevo.']),
        'routines': ('Rutinas registra lo que haces con regularidad, como deporte o lectura.',
                     ['Abre Más, luego Rutinas, toca + y elige Una rutina propia. Todos los días elige toda la semana de '
                      'golpe. En Inicio, Pequeñas victorias muestra las estrellas de cada niño y cuánto falta para '
                      'la próxima recompensa, solo para los niños que tienen una rutina que da estrellas.',
                      'Ponle un nombre y elige los días. Las semanas, la hora y la duración son opcionales.',
                      'Una rutina de Yusri empieza con 1 estrella por marca; una rutina que creas tú, con 0. Cambia '
                      'Estrellas por marca en la rutina; 0 significa ninguna. Un número nuevo cuenta para las marcas '
                      'aún no hechas; las ya hechas conservan sus estrellas.',
                      'Si ocurre varias veces al día, toca Añadir un momento para cada una.',
                      'Una rutina de un niño aparece en el Inicio de cada padre, y cualquiera de los dos puede '
                      'marcarla.',
                      'Cada actividad ilustrada, incluidas Limpieza, Ducha y Despertarse, está disponible para cada '
                      'persona, sin filtro de edad; los adultos también pueden elegir actividades domésticas '
                      'generales para cualquier cuenta. Abre la tarjeta Rutinas de una persona para elegir '
                      'ilustraciones verdes, rosas o azules con los pequeños botones redondos junto a las acciones '
                      'de la rutina, gestionar sus rutinas y ver las recompensas de los niños. La elección de la '
                      'ilustración es independiente del género, del icono de la cuenta y del color del calendario.',
                      'Inicio tiene una tarjeta Rutinas opcional con columnas desplazables para las personas '
                      'elegidas que tienen algo pendiente ese día. Las otras rutinas se muestran por defecto. Toca '
                      'el sol junto a los iconos de cuenta para añadir las rutinas de Yusri; toca de nuevo para '
                      'ocultarlas. No hay lista desplegable. La tarjeta se desplaza hacia los lados cuando las '
                      'columnas no caben; la lista de cada persona se desplaza en vertical por sí sola. Toca un '
                      'recuadro para marcarlo como hecho; se resalta y muestra Hecho, sin casilla. Un botón pequeño '
                      'abre la tarjeta a pantalla completa.',
                      'En Inicio, selecciona uno o varios iconos de persona. Las otras rutinas se muestran por '
                      'defecto; toca el sol para añadir las rutinas de Yusri, y toca de nuevo para ocultarlas. En la '
                      'página Rutinas, busca a la izquierda y elige una persona con los iconos de la derecha; el sol '
                      'añade las rutinas de Yusri a las rutinas propias y a las otras, siempre visibles. '
                      "El día de hoy va primero. Arrastra una entrada por sus seis puntos para ordenar el día, o muévela desde sus tres puntos; ese orden"
                      ' es el mismo en todos los dispositivos. Los detalles de una '
                      'persona tienen un solo botón Rutinas de Yusri, no un botón Otro aparte. El orden que fijas '
                      'ahí se guarda para toda la familia: el mismo en todos los dispositivos y en la tarjeta '
                      'Rutinas de Inicio. Toca la tarjeta de una rutina para editarla; '
                      "El + añade una."
                      ' En la tarjeta Rutinas de Inicio, las columnas se reparten el ancho de la tarjeta '
                      'a partes iguales; cuando no caben, se encogen por igual sin bajar nunca de su palabra o '
                      'imagen más larga, y solo entonces la tarjeta se desplaza hacia los lados. Atrasado, en '
                      'Inicio, tiene los mismos iconos de persona, solo para quienes tienen algo atrasado. Una '
                      'rutina que creas tú puede tener su propia imagen: un PNG de hasta 10 MB, elegido bajo el '
                      'nombre; una imagen más grande se reduce para caber en 312 × 312 px manteniendo su forma (las '
                      'rutinas de Yusri conservan sus imágenes). Se guarda con los datos de la familia, así que '
                      'viaja con cada copia de seguridad. Rutinas familiares (tras el +) guarda '
                      'una rutina una sola vez con su nombre, sus estrellas y su imagen: elígela de la lista, con un '
                      'cuadro de búsqueda arriba, y añádela a quien quieras. La imagen se guarda una sola vez, no '
                      'una por persona; ✕ la quita de la lista, y todos los que la tienen la conservan. El lápiz '
                      '(solo adultos) cambia su nombre, sus estrellas o su imagen para todos los que la tienen, de '
                      'una vez: sus días, horas y orden se mantienen, y nadie tiene que añadirla de nuevo. Quien '
                      'haya renombrado su propia copia o le haya dado otras estrellas conserva su elección. Las '
                      'estrellas ya ganadas se mantienen. '
                      "Una rutina propia, Rutinas de Yusri y Rutinas familiares están tras el +. Al final de la página Rutinas, Gestionar"
                      ' rutinas por persona y Estrellas y '
                      'recompensas se despliegan con su flecha y se quedan como los dejaste al cambiar de página. La '
                      'búsqueda queda encima de los controles Seleccionar, Editar y Yusri. Pregunta a Yusri «¿Qué '
                      'tengo configurado para todos los días?» para listar cada rutina configurada para todos los '
                      'días.',
                      'Estrellas: cada marca de una rutina de un niño le da estrellas según Estrellas por marca (una '
                      'rutina de Yusri empieza con 1, una rutina que creas tú con ninguna); quitar una marca se las '
                      'quita. Las estrellas cuentan desde el día en que llegaron, no para marcas anteriores. '
                      "La tarjeta de estrellas de cada niño está al final de Rutinas, en Estrellas y recompensas, y en Inicio."
                      ' Tócala para fijar '
                      'recompensas, como Cine = 20 estrellas; las recompensas están en una tabla (Recompensa, '
                      'Estrellas necesarias, Celebración); un adulto toca Editar para cambiar el nombre, las '
                      'estrellas o la celebración de cualquiera de ellas, y luego Guardar una sola vez, y ✕ en una '
                      'fila quita esa recompensa. Las recompensas ya entregadas conservan su nombre y sus estrellas '
                      'en el historial. Toca Entregada cuando el niño la haya recibido: se le restan sus estrellas. '
                      'Cada recompensa tiene una Celebración (estrellas, fuegos artificiales, globos, confeti, '
                      'corazones, nieve, burbujas, pétalos o destellos): cuando una marca da estrellas, cada marca '
                      'reproduce la celebración de la mayor recompensa que las estrellas del niño acaban de alcanzar '
                      'de nuevo, contada en pasos de esa recompensa. Con recompensas a 1, 2 y 5 estrellas, las '
                      'marcas reproducen 1, 2, 1, 2, 5, 2 y así sucesivamente: 4 estrellas son dos pasos de 2, y la '
                      'quinta estrella es la primera vez que se alcanza 5. Una marca que no alcanza ninguna '
                      'recompensa muestra simples estrellas. Si el teléfono está configurado para reducir el '
                      'movimiento, no se reproduce ninguna celebración. Un niño solo ve sus propias estrellas y no '
                      'puede cambiar estrellas ni recompensas. Solo los adultos fijan estrellas y recompensas. Cada '
                      'marca completada conserva el niño, el nombre de la rutina y las estrellas originales cuando '
                      'una rutina cambia. Deshacer retira ese premio original, y restaurar la marca lo restaura. Si '
                      'una marca se deshace después de entregar una recompensa, la tarjeta muestra 0 y las estrellas '
                      'nuevas compensan primero la diferencia antes de que se pueda entregar otra recompensa.',
                      'Una imagen tuya: Yusri le quita un fondo claro liso, para que quede sobre la tarjeta en vez '
                      'de verse como un recuadro blanco. El blanco dentro del dibujo, una sábana o un lavabo, se '
                      'queda. Las imágenes guardadas antes de añadir esto se limpiaron una vez, en el primer '
                      'arranque tras la actualización.',
                      'Márcala en la pestaña Inicio cada día que la hagas. ¿Se te olvidó? Elige la fecha en la '
                      'página Rutinas.',
                      'Rutinas muestra tu progreso por mes, o pregúntame, por ejemplo: ¿cómo fue mi progreso en el '
                      'gimnasio la semana pasada?',
                      'Para tenerla a mano, añade Rutinas a la barra en Más, Ajustes, Barra de menú.',
                      'Tus rutinas también se guardan en un archivo que puedes descargar en Más, Ajustes, Datos y copias de '
                      'seguridad.',
                      "¿Una marca no da estrellas? El formulario de la rutina y su mes dicen por qué: es para "
                      "todos, la persona no tiene fecha de nacimiento guardada o es administradora, o la rutina da "
                      "0 estrellas."]),
        'receipts': ('Los tickets llenan tus existencias y tus gastos.',
                     ['Una línea de ticket guardada nunca se puede cambiar: Yusri se niega a editarla o borrarla, '
                      'para que tus gastos y estadísticas coincidan siempre con los tickets guardados. Corrige un '
                      'error abriendo el ticket en Más, Compras y guardándolo de nuevo; el antiguo se anula y se '
                      'conserva, y el nuevo cuenta. Por eso también una línea antigua conserva la palabra de '
                      'categoría con la que se guardó, incluso después de traducir esa categoría.',
                      'En Inicio, la tarjeta Ticket tiene Capturar (hacer una foto de un ticket) y Subir (elegir una '
                      'foto o un PDF) lado a lado; el lápiz la mueve o la oculta como una sola tarjeta.',
                      'Espera mientras se lee. La pantalla indica más o menos cuánto tarda en el ordenador que lo '
                      'lee, según lo que tardaron tus últimos tickets allí, y, si el servidor de IA no respondió, '
                      'que este ordenador lo lee en su lugar, más despacio. Si la lectura falla, el motivo queda en '
                      'pantalla con tu foto: toca Intentar de nuevo. La IA lee una cosa a la vez; mientras se lee la '
                      'foto de otro teléfono, la tuya dice Esperando otro trabajo.',
                      'Comprueba las líneas con el ticket. Toca una línea para abrirla y corregirla. Una línea marcada es dudosa o le falta algo. Luego toca Guardar.',
                      'Cada línea tiene dos casillas de nombre: Producto en el idioma del ticket (alemán para un '
                      'hogar en Alemania), sea cual sea el idioma en que uses Yusri, para que corrijas una mala '
                      'lectura con el papel, y Producto en el otro idioma. Cambia una y la otra la sigue un momento '
                      'después; una vez que has escrito tú en una casilla, la otra ya no la cambia. Vacía una '
                      'casilla y se rellena de nuevo desde la otra. Las traducciones pueden estar mal, así que las '
                      'dos casillas siguen siendo editables, y Guardar conserva las dos como las dejaste. Encima, En '
                      'el ticket muestra la línea tal como la leyó la IA del papel. Yusri usa eso para reconocer el '
                      'siguiente ticket, y los datos de entrenamiento aprenden de ello, así que debe coincidir con '
                      'el papel letra por letra, con las palabras abreviadas incluidas. Si la IA la leyó mal '
                      '(Sehrkiye por Sehriye), toca el lápiz y escríbela tal como está impresa; el ⓘ de al lado lo '
                      'explica. La mala lectura también se recuerda, así que el mismo error de lectura seguirá '
                      'encontrando el producto.',
                      'Cuántos es el número de artículos, Precio total es lo que pagaste por todos ellos, y los '
                      'cupones se restan de los artículos a los que pertenecen. Un descuento que la lectura no encontró lo añades tú: '
                      'toca Descuento debajo de las líneas, escribe un porcentaje o un importe y elige todos los artículos o algunos. '
                      'Yusri lo reparte según el precio, exacto al céntimo, muestra los precios nuevos antes de que toques Añadir y '
                      'nunca añade uno por su cuenta. El depósito de envases nunca lleva descuento. Toca la línea Descuento para '
                      'cambiarlo o quitarlo.',
                      'Los códigos de barras solo se rellenan si el ticket los imprime en al menos la mitad de sus '
                      'líneas.',
                      'Un número en su propia línea, como 2 x 0,39 encima o debajo de un artículo, solo se usa si '
                      'cuadra con el precio de esa línea.',
                      'Si las líneas no suman el total, Yusri mira una segunda vez una imagen más nítida, que '
                      'encuentra líneas pequeñas y líneas impresas muy juntas. Eso solo cuenta si entonces la suma '
                      'sale exacta.',
                      'Frutas y verduras vendidas por peso: un peso como 0,610 kg * 3,99 €/kg debajo o junto al '
                      'artículo se rellena como Vendido por peso, 0,61 kg, solo si peso × precio por kg da el precio '
                      'de la línea. Si no, la línea dice 1 unidad, así que comprueba los artículos pesados.',
                      'Ya guardado con un nombre lista los productos con un nombre casi igual. Toca uno si es el '
                      'mismo, para que no se guarde dos veces.',
                      'Al escribir una tienda o una dirección, Yusri ofrece las tiendas de los tickets guardados, '
                      'con su dirección. Un toque rellena las dos cosas.',
                      'Las líneas con Pfand o Leergut reciben la categoría Depósito de envases. Nunca entran en las '
                      'existencias ni en la lista de la compra, y por defecto quedan fuera de los gastos. Más, '
                      'Ajustes, Depósito de envases cambia las palabras y si cuentan.',
                      'Los errores se corrigen después en Más, Compras. Su Filtrar muestra artículos o tickets '
                      'enteros (Mostrar, Tickets: una línea por ticket con lo que suma), solo con o sin ticket, por '
                      'mes, tienda, categoría o quién lo añadió.',
                      'Con HTTPS, comparte una foto o un PDF de un ticket desde otra app con Yusri: te pregunta si '
                      'es un ticket o un plan.']),
        'stock': ('La pestaña Existencias muestra lo que tienes. Los niños no ven precios ni estimaciones en las '
                  'existencias, la búsqueda de productos ni la compra. Sus altas en las existencias no llevan precio '
                  'escrito; solo los adultos corrigen los registros de altas anteriores.',
                  ['Toca − cuando uses uno, y + solo para corregir una cuenta equivocada.',
                   'Cada artículo muestra su cantidad con una unidad corta (6 ud., 1 env., 1,25 kg), y un envase '
                   'muestra lo que contiene. Al añadir o cambiar un artículo, Vendido como indica cómo lo vende la '
                   'tienda: por unidades, en envases (bolsa, caja, botella), por peso o por volumen; un envase '
                   'también necesita lo que hay en uno, como 5 ud. Precio por … y Precio total se rellenan entre sí. '
                   "Tocar el nombre cambia un artículo. Tirado, tras sus tres puntos, es para lo que se estropeó: pregunta cuánto, y lo cuenta como desperdicio, no como usado."
                   ' Las cantidades se muestran '
                   'con dos decimales como máximo, y las unidades se eligen de una lista: ud., g, kg, ml, cl o l. '
                   'Los precios y las cantidades usan un punto como separador decimal; una coma escrita se convierte '
                   'en uno.',
                   'Añade un artículo con Escanear o Foto, o a mano con el + redondo junto a la búsqueda. Para una compra entera, fotografía el ticket en '
                   'Inicio.',
                   'Un código de barras escaneado que está en tus datos de mercado rellena el nombre, la marca y el '
                   'tamaño del envase, el nombre en la casilla de su idioma, y muestra los precios de los mercados '
                   'como pequeñas fichas bajo las casillas de precio: toca una para usarla. No se rellena nada por '
                   'sí solo.',
                   'El cuadro de búsqueda encuentra un artículo por nombre, marca, código de barras o categoría. El '
                   'botón Filtrar contiene todas las opciones que reducen y ordenan la lista, las mismas en cada '
                   'lista; un toque al lado lo cierra. Seleccionar permite aplicar una acción a varios artículos.',
                   'Buenas prácticas para los nombres: llama a un producto como lo escribirías en una lista de la '
                   'compra, por ejemplo Milch 1,5 %, y no BIO VOLLM 1,5% 1L del ticket, que Yusri guarda aparte. '
                   'Mantén un solo producto por cada cosa que compras, sea cual sea la tienda o la marca, para que '
                   'las existencias, la lista de la compra, las estadísticas y las comparaciones de precios lo vean '
                   'como uno solo. Haz dos solo cuando la diferencia te importe, como la leche al 1,5 % y al 3,5 %.',
                   'Códigos de barras: el mismo producto de otra tienda suele tener otro código de barras. Elige tu '
                   'producto una vez, y desde entonces un escaneo o una línea de ticket con ese código de barras '
                   'también lo encuentra. Cada compra conserva el código de barras con el que se compró.',
                   'La i de la barra superior explica la página y sus botones, con estos consejos para los '
                   'nombres.']),
        'shopping': ('La pestaña Compra guarda una sola lista para la familia.',
                     ['Toca el más junto al cuadro de búsqueda para añadir un artículo: mientras escribes se ofrecen '
                      'los productos guardados. O toca Rellenar mi lista. El cuadro de búsqueda encuentra una línea '
                      'de la lista.',
                      'Los artículos marcados Tener siempre pasan a la lista cuando se están acabando.',
                      'Abre un artículo de las existencias para ajustarlo, y marca tus días de compra, uno o '
                      'varios, en Más, Ajustes, Días de compra. La reserva que hay allí añade lo suficiente para un poco más '
                      'de tiempo, por si no puedes ir ese día. O elige Con qué seguridad alcanza: cada producto '
                      'recibe lo suficiente para durar hasta la próxima compra 9 veces de cada 10, según sus propios '
                      'hábitos.',
                      'Menos y más cambian la cantidad. El círculo marca. Tocar el nombre abre el producto, donde puedes cambiar cuándo pasa '
                      'a la lista.',
                      'Copiar lista lleva la lista a la tienda: abre la ventana de compartir del teléfono si la hay y, si no, copia la lista para tus notas. Una línea quitada por error vuelve con Deshacer en el aviso de abajo.',
                      'Con HTTPS (Más, Ajustes, Dónde viven tus datos), Yusri se abre rápido: el teléfono guarda los propios '
                      'archivos de Yusri, y una versión nueva se descarga en segundo plano y se usa la vez '
                      'siguiente. Más, Ajustes, Sobre Yusri muestra la versión que ejecuta este dispositivo, y Actualizar ahora '
                      'cuando el ordenador tiene una más reciente. El teléfono también guarda la última lista para '
                      'la tienda sin conexión. Las marcas esperan en el teléfono y se envían en cuanto vuelve a '
                      'llegar a Yusri, una sola vez cada una.',
                      'Fuera de casa solo funciona la lista de la compra, y las demás pestañas aparecen en gris '
                      'hasta que el teléfono vuelva a llegar a Yusri. Cuando Yusri se abre y casa no responde '
                      'enseguida, dice Buscando a Yusri en casa y vuelve a preguntar durante unos segundos antes de '
                      'mostrar la lista guardada; si casa responde en el minuto siguiente mientras sigues en esa '
                      'lista, Inicio se abre solo. La lista guardada es la de la última vez que el teléfono la abrió '
                      'en casa, así que ábrela una vez antes de salir; para ver lo que añaden los demás mientras '
                      'estás fuera, activa Acceso remoto (Tailscale) en Características conectadas.',
                      'Cada artículo muestra su mercado: donde más lo compras, según tus tickets, o el mercado que '
                      'elegiste en el pequeño menú del artículo (Otro añade un nombre nuevo). Yusri recuerda tu '
                      'elección para ese producto. La lista se agrupa por mercado, y Filtrar junto a la búsqueda '
                      'muestra un mercado cada vez, más los artículos sin mercado, para que termines una tienda '
                      'antes de la siguiente. Todos muestra todo.']),
        'calendar': ('La pestaña Calendario contiene los eventos y las tareas.',
                     ['Arriba en Inicio, Próximamente muestra la próxima cita con hora en la zona horaria del hogar, '
                      'para todos o para la persona seleccionada en este dispositivo. Se actualiza cada minuto '
                      'mientras Inicio está abierto. A los eventos de todo el día no se les inventa una hora. Si el '
                      'calendario no está disponible, Inicio lo dice; si no hay ninguna cita con hora, lo dice '
                      'claramente.',
                      'En Inicio y en Calendario, '
                      "toca + para añadir algo en la fecha seleccionada y elige Evento o Tarea arriba en el formulario; lo que has escrito se queda al cambiar. El final sigue al inicio una hora después hasta que lo pongas tú. Toca una cita para leer sus detalles, editarla o eliminarla, con confirmación."
                      ' Guardar indica cuándo está trabajando, impide un segundo envío y conserva el '
                      'formulario si falla el guardado.',
                      'Día muestra una columna por cada cuenta de la familia. Semana muestra siete columnas de días '
                      'en lugar de una tabla por horas, con la hora de cada elemento debajo de su título; Mes '
                      'muestra la cuadrícula del calendario. Los controles Todos / persona, de igual tamaño, caben '
                      'en una fila y eligen las entradas que se muestran. '
                      "Anterior y siguiente recorren el periodo elegido, un toque en la fecha lleva directamente a cualquier día, y Hoy aparece cuando el día de hoy no está a la vista."
                      ' En Semana o Mes, elige Calendario completo para ampliar la cuadrícula, o '
                      'toca una entrada para abrirla. Pequeñas victorias muestra el progreso de recompensas de los '
                      'niños que corresponda, y su título abre Rutinas.',
                      'En el formulario, elige para quién es y una prioridad: todos, o una o varias personas, por '
                      'ejemplo los dos padres para una cita de un niño, para que el niño no la vea.',
                      'Una tarea puede tener una hora opcional. Las tareas con hora aparecen por orden de hora; las '
                      'que no la tienen van después. Las tareas se pueden marcar en Día y en Semana y usan los '
                      'mismos colores de cuenta que los eventos. Desplázate dentro de una columna llena para ver más '
                      'entradas mientras su encabezado sigue visible.',
                      'Una tarea repetida necesita una fecha límite. Cuando se hace, pasa a su fecha siguiente; sus '
                      'fechas posteriores se muestran con un signo de repetición discontinuo y se pueden marcar '
                      'cuando les toque.',
                      'Toca la marca redonda de una tarea cuando esté terminada. Las tareas atrasadas se quedan en '
                      'Inicio hasta entonces. Una tarea marcada se queda en su día, atenuada, con quién la marcó y '
                      'cuándo. ¿Marcada por error? '
                      "Toca su marca otra vez, o Deshacer en la nota que aparece abajo, y vuelve a estar abierta. Eliminar, tras los tres puntos de al lado, borra la tarea para siempre.",
                      'Una casilla sin hora dice «Sin hora»; tócala para elegirla en el reloj. '
                      'Alerta del teléfono, en el formulario, elige cuándo suena el teléfono para esa entrada: para '
                      'un evento con hora, cuando empieza o 15 minutos, 1 hora o 1 día antes; para un día entero o '
                      'una tarea, esa mañana, la tarde anterior o dos días antes; Hora propia elige el día (hasta 7 '
                      'días antes) y la hora, por ejemplo 2 días antes a las 20:00. Sin alerta la deja en silencio. '
                      'Estándar es 1 hora antes para una hora y las 18:00 de la víspera para un día entero, salvo '
                      'que Alertas estuviera desmarcado al crear el enlace del calendario. Suena en la app de '
                      'calendario del propio teléfono, en los teléfonos donde se añadió el calendario de Yusri '
                      '(Calendario, Calendario de Yusri en mi teléfono) y, con las notificaciones push activadas, '
                      'como notificación push en los teléfonos que eligieron Alertas de tareas o Citas. Un teléfono '
                      'sin ninguna de las dos no suena nunca.',
                      'Filtrar ordena las listas por fecha, prioridad o persona, y muestra las entradas de una sola '
                      'persona.',
                      'Escribe en el cuadro de búsqueda para encontrar una entrada por su título, persona, lugar o nota, de cualquier fecha. El nombre de un miembro de la familia también encuentra lo que es para toda la familia. Los resultados muestran lo que viene, lo que no tiene fecha y lo que fue antes, incluidas las tareas marcadas como hechas, atenuadas, en su día. Vacía el cuadro para volver a ver el calendario.']),
        'medicines': ('Los medicamentos son existencias con la categoría Medicamentos.',
                      ['Añade uno con Escanear, Foto o Añadir en la pestaña Existencias, o desde un ticket. Es '
                       'obligatoria una fecha de caducidad.',
                       'Los recordatorios en Inicio te avisan cuando uno caduca.',
                       'No doy consejos sobre dosis ni sobre qué medicamento tomar.']),
        'reminders': ('Los recordatorios aparecen en la pestaña Inicio.',
                      ['De los productos con fecha de caducidad se avisa mientras quede algo.',
                       'Más, Productos lista todos los productos guardados alguna vez; su Filtrar muestra En '
                       'existencias, Agotado o Sin código de barras, y una categoría.',
                       'Un recordatorio tiene un solo botón, Usado, o Tirado si ya ha caducado. Los tres puntos de al lado guardan el resto, con Más tarde y Cerrar.',
                       'Un administrador cambia con cuánta antelación avisa Yusri en Más, Ajustes, Notificaciones.',
                       'Mientras Yusri está cerrado, el calendario del propio teléfono te avisa mediante su enlace '
                       'de calendario (Calendario, Calendario de Yusri en mi teléfono). Cada entrada tiene allí un '
                       'enlace Abrir en Yusri para marcarla con un toque. Con HTTPS, un administrador también puede '
                       'activar las notificaciones push en Más, Ajustes, Características conectadas. Cada teléfono elige entonces en Más, Ajustes, Notificaciones, en'
                       ' Qué las envía: Lista de hoy, Alertas de tareas, Citas y '
                       'Contenedores, al menos una; las tareas, citas y contenedores suenan a su propia hora de '
                       'alerta. Con el enlace del calendario además, te avisaría dos veces, así que deja uno '
                       'desactivado.']),
        'statistics': ('Estadísticas muestra gastos, precios, desperdicio, rutinas y tareas, para las fechas que '
                       'elijas.',
                       ['Abre Más y luego Estadísticas. El menú de arriba elige una sección; Filtrar a su lado '
                        'ofrece solo lo que cambia esa sección: el periodo (o tus propias fechas con Elegir fechas), '
                        'la tienda, la categoría o la persona.',
                        'Vista general muestra las cifras principales, cada una con su cambio respecto al periodo '
                        'anterior, y lo que llama la atención. Toca una cifra para ver qué cuenta: Compras se abre '
                        'por artículo o por ticket, con el mismo periodo y filtro.',
                        'Lo que llama la atención lo calcula el código, sin IA: una subida de precio frente a 5 o '
                        'más precios anteriores en la misma tienda, un ticket que puede haberse escaneado dos veces, '
                        'y un producto que se tira a menudo, con el consejo de comprar un envase más pequeño. Las '
                        'novedades aparecen en Inicio durante dos semanas; ✕ oculta una. Un producto escaneado que '
                        'duró un número conocido de días 3 veces recibe su fecha de consumo preferente rellenada, '
                        'para que la compruebes.',
                        'Explorar: elige qué mostrar y cómo agruparlo, por ejemplo los ahorros por tienda o el gasto '
                        'por semana.',
                        'Toca una línea para ver su interior. Descargar esta vista te da las mismas cifras en un '
                        'archivo CSV.',
                        'Precios, Uso y desperdicio, y Rutinas y tareas son las otras secciones.',
                        'Rutinas y tareas: busca rutinas por nombre encima de la lista. Filtrar añade la persona '
                        '(toda la familia), Tipos (rutinas de Yusri u Otro), Con qué frecuencia (todos los días, '
                        'algunos días o no todas las semanas), Estrellas (con o sin) y Ordenar (nombre, más hechas, '
                        'menos hechas).',
                        'También puedes preguntarme, por ejemplo: ¿cuánto hemos gastado este mes?']),
        'market': ('Datos del mercado te permite traer listas de productos y de precios como archivos y comparar con '
                   'ellas tus compras. Yusri no descarga nada por sí mismo.',
                   ['Abre Más, luego Ajustes, luego Datos y copias de seguridad y después Importar datos del mercado. Elige un '
                    'archivo CSV, TSV, JSON o Excel (.xlsx), o déjalo en la carpeta de importación del ordenador '
                    'donde se ejecuta Yusri, por ejemplo por USB; la página muestra esa carpeta.',
                    'Yusri no incluye ninguna lista de productos. Hasta la versión 0.1.173 se incluía una con la app '
                    'y un hogar nuevo la importaba solo; desde la 0.1.174 la app no incluye datos, y desde la '
                    '0.1.245 no se puede importar nada por sí solo: un hogar nuevo empieza con una base de productos '
                    'vacía, no se lee ni se importa nada hasta que toques Importar, y traes tú el archivo. Datos del '
                    'mercado muestra la dirección donde se publican listas libres de productos y precios, con su '
                    'licencia y sus fuentes, y un botón que la copia, para que abras tú la dirección y consigas el '
                    'archivo. Yusri nunca descarga nada por sí mismo: dejas el archivo que conseguiste en la carpeta '
                    'del ordenador, o lo eliges en la página, y lo importas como cualquier otro. Eliminar, en '
                    'Últimas importaciones, lo quita para siempre.',
                    'De un archivo Excel, Yusri lee solo los valores guardados: las fórmulas no se recalculan y las '
                    'macros nunca se ejecutan. Con varias hojas, Hoja elige cuál; se lee la primera hasta que elijas '
                    'otra. Un archivo .xls antiguo hay que guardarlo antes como .xlsx o CSV.',
                    'Yusri muestra cuánto está rellenado cada campo: código de barras, nombre, marca, tamaño del '
                    'envase, categoría y precio. Marca lo que quieres importar. En Columnas puedes corregir qué '
                    'columna es qué.',
                    'Antes de guardar nada ves los recuentos: nuevos, actualizados, sin cambios y omitidos, y por '
                    'qué se omiten filas. Luego toca Importar.',
                    'Cada artículo se guarda una sola vez. Un archivo más reciente sustituye la entrada, un campo '
                    'vacío nunca borra un valor, y un archivo más antiguo no cambia nada. El mismo archivo dos veces '
                    'no cambia nada.',
                    'Se dejan fuera los códigos de barras erróneos, los códigos de tienda de los productos pesados y '
                    'los precios que no pueden ser correctos. Las ofertas terminan en su fecha y nunca sustituyen el '
                    'precio normal.',
                    'Nombres en indica en qué idioma están los nombres del archivo, alemán o inglés: un archivo de '
                    'Open Food Facts lo dice, y si no, Yusri lo adivina por las palabras, y puedes cambiarlo antes '
                    'de importar.',
                    'En Últimas importaciones, Deshacer revierte exactamente la más reciente. Eliminar, en una '
                    'importación más antigua, quita lo que solo trajo ese archivo: las entradas y los precios que '
                    'ningún archivo posterior cambió y que nadie corrigió; lo demás se queda. Yusri pregunta antes, '
                    'porque no se puede deshacer. Solo un administrador puede hacer una cosa u otra. Tus tickets, '
                    'existencias y gastos nunca cambian por una importación, un Deshacer o un Eliminar.',
                    'Escanear un código de barras en Existencias, Añadir rellena el nombre, la marca y el tamaño del '
                    'envase a partir de tus datos del mercado. El nombre va a la casilla de su idioma: un nombre '
                    'alemán en una página en inglés va a Nombre en alemán, la casilla principal queda vacía, y Yusri '
                    'añade el nombre en inglés después de guardar. Unas pequeñas fichas de precio bajo las casillas '
                    'de precio muestran el precio de cada mercado para un envase, con su fecha; toca una para '
                    'usarla. Vendido por unidades o en envases, va a Precio por; por peso o volumen, se convierte en '
                    'el precio por kg o litro cuando la lista conoce el tamaño del envase, y si no, en el Precio '
                    'total de un envase. No se rellena nada por sí solo.',
                    'Comparación de precios es la pestaña Precios de Compras, para administradores: en Más, Compras, luego Precios, o en la barra de menú si la pusiste allí en Barra de menú (en un ordenador está en el menú lateral), y en Importar datos del mercado, Datos almacenados. Pregunta también a Yusri dónde podrías comprar más barato. Lista cada producto que compraste y que conocen los datos del mercado, en tres grupos: Más barato en otro lugar, Ya compras barato y Aún no comparable (el tamaño del envase es desconocido o distinto); una fila nombra la tienda donde lo compraste y su precio. Cuando se desconoce el tamaño del envase, abre el producto y toca Añadir tamaño del envase, o el lápiz junto a tu precio: escribe lo que contiene un envase y elige ml, l, g, kg o unidad. Se guarda en el producto, tus tickets se quedan como están, y el producto se compara a partir de entonces. Más barato nombra la tienda más barata, la tuya cuando ya pagas lo menos. El tamaño del envase de una entrada del mercado se corrige igual: un número y una unidad. Una tarjeta arriba indica cuánto podrías ahorrar al año, más o menos, si los precios se mantienen. Búsqueda y Filtrar están arriba; los productos que los datos del mercado no conocen solo se cuentan. Primero viene ¿Es el mismo artículo?: el ticket y la lista rara vez escriben un nombre igual, así que Yusri pregunta por los parecidos, tres como mucho por producto, los más comprados primero. Toca Igual o No es el mismo; se indica si el tamaño es otro. Nada cuenta antes de tu respuesta, que vale también para tickets posteriores y listas nuevas, y Deshacer la retira, allí o en la página del producto. Si la página está vacía, dice por qué y qué hacer. Escanear para confirmar lee el código de barras del envase: el mismo que en la lista significa idéntico. Cuando hay una marca de tienda en un lado, el botón dice Parecido en vez de Igual: otra tienda vende algo comparable, comparado solo por kg, litro o pieza. Después de Igual, un toque toma el tamaño del envase de la lista si el tuyo no se conoce.',
                    'Toca un producto para ver Tú pagas y Más barato, y luego hasta tres frases: dónde es más barato '
                    '(una oferta con su último día), cómo cambió tu precio y tu tienda más barata. Debajo hay un '
                    'gráfico de 12 meses de tus precios, con puntos coloreados por tienda, con el precio de cada '
                    'mercado como una línea discontinua (una oferta punteada hasta su último día), y cada precio con '
                    'su fecha. La comprobación de mismo producto está plegada en Mismo producto.',
                    'Las reglas, todas calculadas por el código: lo que pagas normalmente es el valor central de tus '
                    'últimos 3 precios, comparado por kg, litro o unidad (por envase, con su tamaño, cuando todos '
                    'los envases tenían el mismo tamaño). Las compras sin tamaño se quedan en el historial pero '
                    'fuera de las cifras. Los grupos, el orden y el ahorro al año salen solo de precios normales: '
                    'una oferta se nombra, nunca se cuenta. Un ahorro al año necesita al menos 3 compras en 60 días '
                    'o más y no se nombra por debajo de 2 €; la frase dice en qué precio normal se basa. Los precios '
                    'del mercado de más de 26 semanas se ponen en gris como antiguos y no cuentan; los de más de 8 '
                    'semanas pueden estar desactualizados. Una oferta que terminó nunca se muestra, y una sin fecha '
                    'de fin cuenta durante 14 días. Los niños nunca la ven.',
                    'El mismo código de barras es el mismo artículo. Para un nombre parecido, Yusri solo pregunta, y '
                    'tú tocas Mismo o No es el mismo.',
                    'Para corregir una entrada a mano, toca Entradas en Datos almacenados. Busca por nombre, marca o '
                    'código de barras; Filtrar muestra solo las entradas corregidas a mano, sin nombre o sin tamaño '
                    'de envase. Un administrador toca una entrada y cambia su nombre, marca, tamaño del envase o '
                    'categoría, y luego Guardar. Lo escrito se marca A mano: ninguna importación posterior lo '
                    'cambia, y Deshacer o Eliminar no lo tocan. Dejar que los archivos la cambien quita la marca. El '
                    'lápiz junto a una entrada conocida en Comparar una compra abre el mismo formulario.']),
        'ask': ('Respondo a preguntas sobre tu hogar y más.',
                ['Respuestas exactas: existencias, caducidad, compra, gastos, tareas, rutinas, recogida de los contenedores y '
                 'revisiones de los niños. ¿Qué tengo hoy? muestra juntas las tareas, citas, rutinas y recogidas. '
                 'También digo qué tareas se te pasaron, dónde compras más, cuándo compraste por última vez, qué '
                 'tienen los niños esta semana y qué es lo más importante ahora.',
                 'Cómo se hacen mis respuestas: el modelo de IA de este ordenador solo averigua lo que quieres decir '
                 'y de qué página se trata. Después el código lee tus datos guardados y escribe la respuesta, así '
                 'que las fechas, los importes y los números vienen de la app, no de la IA. Solo las ideas y las '
                 'preguntas fuera de tus datos las escribe la propia IA, con lo que aprendió antes, sin internet, '
                 'así que pueden estar equivocadas y lo digo.',
                 'Una marca y una cruz bajo una respuesta aparecen solo si un administrador activó Datos de '
                 'entrenamiento en Más, Ajustes, Datos y copias de seguridad. La marca dice que te entendí; la cruz te deja '
                 'elegir lo que querías decir. No cambia nada de tus datos: solo recoge ejemplos para una familia '
                 'que más adelante afine su propio modelo, y nunca las preguntas de un niño.',
                 'Por qué una IA local sin internet: lee fotos de tickets y cartillas de los niños, y entiende tus '
                 'propias palabras en alemán o inglés. Todo se queda en casa: lo que preguntas y guardas nunca se '
                 'envía a ningún sitio.',
                 'Ideas a partir de tus datos, por ejemplo: ¿qué puedo cocinar con lo que tengo? Compruébalas.',
                 'Preguntas de cómo y por qué sobre Yusri mismo, por ejemplo: ¿cómo pongo mi PIN? o ¿por qué la '
                 'lectura es lenta? Respondo solo con esta guía, y muestro sus párrafos bajo mi respuesta para que '
                 'puedas comprobarla.',
                 'A las preguntas sobre Yusri mismo respondo al momento con un texto fijo, sin la IA: si el servidor está conectado, cómo conectar otro móvil, cómo funciona sin servidor, cómo cambiar el modelo de IA, cómo pasar al iPhone o por qué una página va lenta. Un administrador recibe un botón a la página. No tengo el pronóstico del tiempo.',
                 'Todo lo demás lo responde la IA con todo lo guardado en la app y con su propio conocimiento sin '
                 'internet, así que puede estar equivocado. No respondo preguntas médicas. Si puede ser una emergencia, como algo tóxico que alguien ha tragado, digo enseguida que pidas ayuda, también con la IA apagada; puede escapárseme alguna, así que nunca esperes por mí. Después, mi aviso de pedir ayuda sigue ahí hasta que preguntes por otra cosa.',
                 'Mi respuesta se queda en Inicio hasta que la borres, para que puedas seguir sus pasos en otras '
                 'páginas y volver. Si te vas mientras pienso, Inicio me muestra todavía pensando, y luego la '
                 'respuesta. La flecha la pliega a una línea y la vuelve a abrir, la x borra la pregunta y la '
                 'respuesta, y una pregunta nueva las sustituye.',
                 'Dime lo que hay que cambiar, por ejemplo: necesitamos leche y huevos, o: no olvides la leche. No cambia nada hasta que '
                 'toques Confirmar.',
                 'Pregunta ¿qué puedes hacer? o por una lista de funciones, y listo todas las funciones.',
                 'Las preguntas de seguimiento cortas funcionan: tras ¿Qué hay hoy?, pregunta ¿y mañana?; tras '
                 '¿Cuándo se recoge el contenedor orgánico?, pregunta ¿y el de papel?; tras ¿Tenemos leche?, '
                 'pregunta ¿y mantequilla? Guardo tu última pregunta 10 minutos, solo para ti en este dispositivo. La '
                 'respuesta dice a qué pregunta sigue; la x la olvida. Una pregunta que nombra todo se sostiene '
                 'sola, como antes. Tras una respuesta de la IA, una respuesta corta como sí, por favor o no, '
                 'gracias continúa a partir de esa respuesta. Lo mismo pasa con los mensajes cortos que se apoyan en '
                 'la respuesta anterior, como ¿por qué?, cuéntame más, ordénalos por hora o solo los atrasados.',
                 'Más, luego Ajustes, luego Modelo de IA muestra qué modelo ejecuta la IA. Un hogar nuevo empieza con el que cabe '
                 'en la memoria de este ordenador, y la página explica por qué y cuánto tarda aquí un ticket. Sin '
                 'chip gráfico un ticket tarda minutos, y la página lo dice. También deja memoria libre para otros '
                 'programas, 2 GB (1 GB en ordenadores de 8 GB o menos) salvo que lo cambies: si arrancar la IA '
                 'dejaría menos, no arranca y lo dice. El tiempo que el modelo se queda cargado tras usarse también '
                 'se ajusta ahí, mínimo 10 minutos, para que nunca se descargue a mitad de una lectura.',
                 'Dónde se ejecuta la IA: un administrador puede elegir un servidor de IA de tu red para hacer el '
                 'trabajo de IA, como un servidor, un PC o un Mac que esté siempre encendido. Solo necesita Ollama, '
                 'escuchando en la red, con su cortafuegos dejando pasar solo a este ordenador. Solo se aceptan '
                 'direcciones de casa. Escribe su dirección y toca Comprobar: se guarda en cuanto responde, y usa el '
                 'mejor modelo instalado allí. Si más tarde no responde, este ordenador lee en su lugar, más '
                 'despacio, y lo dice. Las fotos cruzan entonces la red de casa sin cifrar, así que úsalo solo en '
                 'una red de confianza.',
                 'Preparación de las fotos de tickets, en la página Modelo de IA, reúne pasos antes de que la IA '
                 'lea: encontrar el ticket, enderezarlo, reforzar una impresión desvaída, dividir los tickets largos '
                 'en trozos, y leer dos veces cuando no cuadra, lo que marca solo los campos leídos de forma '
                 'distinta. Todo está desactivado hasta que la prueba demuestre que ayuda. Cuando aún no cuadra, '
                 'puede recurrir, solo, a un modelo más grande que un administrador nombra allí; su lectura solo se '
                 'conserva si cuadra, y la revisión lo dice.',
                 'Aprendido de tus tickets está en Más, Ajustes, Modelo de IA, Ajustes avanzados. El modelo de IA sigue '
                 'leyendo cada foto de ticket; después, dos ayudas opcionales sin IA miran solo el texto impreso de '
                 'cada línea: un buscador de productos que sugiere cuál de tus productos es, con el motivo, y '
                 'categorías aprendidas para preguntar menos a la IA. Aprenden de los tickets que has guardado. '
                 'Prueba en nuestros tickets las compara con la coincidencia actual en tus tickets más recientes; '
                 'activa una solo cuando lo haga mejor. Una sugerencia sigue confirmándose con un toque.',
                 'Otro modelo, en la página Modelo de IA, acepta cualquier nombre de modelo de ollama.com. Yusri lo '
                 'descarga mostrando el progreso y comprueba que sabe leer imágenes. Probar lee 5 tickets inventados '
                 'con un modelo, nunca los tuyos, aquí o en el servidor de IA, y guarda cuántas líneas acertó y los '
                 'segundos por ticket. Solo cuando un modelo probado supera al que se usa en la misma prueba, la '
                 'página lo sugiere, y decides tú. Un modelo que falló la prueba nunca se sugiere.',
                 'Configurar un servidor de IA, en la página Modelo de IA: elige macOS, Linux o Windows, instala '
                 'Ollama en el servidor de IA y pega la línea única de la página en su terminal. La línea descarga '
                 'el script de instalación de Yusri con la dirección de este ordenador ya rellenada; pregunta antes '
                 'de cada paso (escuchar en la red, dejar pasar solo a este ordenador por el cortafuegos, descargar '
                 'el modelo) y muestra la dirección del servidor de IA al final. Luego toca Buscar servidores de IA, '
                 'o escribe esa dirección y toca Comprobar. Para deshacerlo, toca Este ordenador y pega la línea '
                 'Desactivar de nuevo en el servidor de IA. Los pasos a mano están plegados en la misma página. '
                 'Yusri nunca instala nada por sí solo en otro ordenador.']),
        'settings': ('En Más, Ajustes es una sola lista ordenada por temas: tu nombre, Este dispositivo, Hogar y Yusri. Cada ajuste está una sola vez; Hogar y casi todo Yusri son solo para administradores.'
                     '',
                     ['En Más → Ajustes → Apariencia e idioma, elige una de las siete paletas de color: Burdeos, Terracota, '
                      'Oliva, Bosque, Miel, Rosa o Grafito. Cada una se previsualiza en claro y en oscuro. Familia '
                      'es la única apariencia; la paleta colorea la interfaz y tiñe el papel del árbol sin cambiar '
                      'su dibujo. Palisandro o Blanco afecta solo al fondo claro; Oscuro usa siempre el fondo oscuro '
                      'de la paleta. Elige la apariencia clara, oscura o la del dispositivo, la decoración, el '
                      'movimiento y uno de once estilos de texto. Los conjuntos cortos de opciones usan elecciones '
                      'directas; la larga lista de fuentes sigue siendo un menú. Los colores de tablero de la '
                      'familia se eligen en la lista de Inicio e identifican las entradas del calendario y las '
                      'tareas destacadas, aparte de la paleta de la página. Tu color personal está detrás de tu '
                      'icono en la pantalla de elección de cuenta. Las elecciones se guardan en tu perfil y te '
                      'siguen a cada dispositivo en el que inicias sesión, y la reducción de movimiento que pida el '
                      'dispositivo tiene prioridad. Las preferencias Sencillo guardadas pasan a Familia conservando '
                      'la paleta elegida y las demás elecciones de apariencia. Tamaño de texto: − y + cambian el '
                      'texto en pasos del 5 % de 90 % a 125 %, mientras que las tarjetas, los bordes y los iconos '
                      'mantienen su tamaño; Restablecer texto solo devuelve el texto al 100 %. Restablecer todo '
                      'vuelve a elegir Familia/dispositivo/Burdeos/Botánico. Tema: siete estilos, un toque cada uno: '
                      'Nieve (un día claro de nieve, oscuro de noche, con copos que caen detrás de las tarjetas) y Faroles (tablero verde '
                      'azulado oscuro, faroles, bordes dorados brillantes), y cinco más: Exploradores, Parque de '
                      'juegos, Jardín de primavera, Club de pegatinas y Bosque invernal. Nieve tiene sus propias '
                      'imágenes de rutina de punto y es el único tema con una para despertarse. Sus copos caen '
                      'solos; si tu teléfono o tu Mac están ajustados para menos movimiento, se quedan quietos. Cada '
                      'uno trae sus colores, imágenes e imágenes de rutina; cuando un tema no tiene imagen para una '
                      'rutina, se muestra la de siempre, y las imágenes que subiste nunca cambian. La página de '
                      'inicio de sesión muestra el tema de la última persona que inició sesión en ese dispositivo, '
                      'sin imágenes. '
                      "Cada tema tiene una versión clara y otra oscura y sigue Claro, Oscuro o el dispositivo, según lo que elegiste. Mientras un tema está activo, sus colores, su fondo y su decoración son fijos: la paleta, el fondo y la decoración aparecen en gris; claro u oscuro, la fuente,"
                      ' el tamaño del texto y el movimiento siguen funcionando. Estándar devuelve '
                      'exactamente lo que tenías antes. El tema solo cambia el aspecto, nunca lo que hace un botón. '
                      'El botón de perfil de la cabecera cambia de usuario.',
                      'La búsqueda en la parte de arriba de Ajustes también encuentra un ajuste dentro de una página y dice cuál es.'
                      ' Cuántos días antes de la revisión de un niño llega '
                      'su recordatorio está en la página Niños.',
                      'El país, en Más, Ajustes, País y moneda (administradores), controla la moneda, el idioma en que se leen los '
                      'tickets y qué calendario de revisiones infantiles se rellena, no el idioma de la app: con '
                      'Alemania, los tickets se leen como tickets alemanes en €, con el día primero en las fechas y '
                      'los nombres también rellenados en inglés, y los niños reciben el calendario de revisiones '
                      'alemán. Los demás ven el país en Apariencia e idioma. «Otro país» mantiene el inglés, lee los tickets tal '
                      'como están impresos (mes primero en las fechas), no rellena ningún calendario de revisiones y '
                      'te deja elegir la moneda de toda la lista (yenes y dinares incluidos, guardados exactamente); '
                      'cubre cualquier país para el que Yusri no tenga palabras. En Idioma local eliges el único '
                      'idioma, además del inglés, en que vienen los nombres, recordatorios y páginas (alemán, '
                      'francés, español o árabe); un hogar nunca tiene más que esos dos.',
                      'Barra de menú elige las pestañas de la parte inferior de la pantalla. En un ordenador, el '
                      'menú lateral de la izquierda muestra también las páginas siguientes, tantas como quepan en la '
                      'ventana. Mi perfil tiene además Tu icono: un animal o símbolo junto a tu nombre en la página '
                      'de inicio de sesión, del color que elegiste, que te sigue a cada teléfono. Yusri empieza en '
                      'Burdeos; el logotipo de la pestaña del navegador toma tu color, y también el icono de la '
                      'pantalla de inicio cuando añades Yusri allí (un icono que ya está conserva su color: quítalo '
                      'y vuelve a añadirlo).',
                      'Personas lista a la familia. El primer adulto es el administrador, y solo un administrador '
                      'puede cambiar el nombre completo o el apodo de una persona, nombrar a otro administrador, '
                      'marcar a un niño o quitar un perfil. Yusri usa el apodo en todas partes. Un perfil quitado '
                      'conserva lo que guardó y vuelve cuando se añade el mismo nombre completo.',
                      'La pestaña Calendario tiene Calendario de Yusri en mi teléfono: un enlace privado por persona '
                      'para la app de calendario del propio teléfono, con alertas, en un solo sentido. iPhone: '
                      'Ajustes, Calendario, Cuentas, Añadir calendario suscrito. Android: la app ICSx⁵. No el Desde '
                      'URL de Google Calendar, que no puede llegar a una casa.',
                      'Elegir tu nombre inicia sesión en este dispositivo como tú. Mi perfil tiene Tu PIN: cualquier '
                      'adulto puede añadir de 4 a 8 dígitos, escritos dos veces, con un ojo para verlos; elegirte '
                      'pide entonces el PIN una vez en cada teléfono o navegador, que sigue con la sesión iniciada '
                      '30 días. Diez minutos antes de que termine la sesión, Yusri pregunta si guardar lo que aún no está guardado en '
                      'la página. En cuanto alguien tiene un PIN, un teléfono sin sesión no ve nada, solo los '
                      'administradores abren los ajustes de Personas, Datos y copias de seguridad, Modelo de IA, '
                      'Características conectadas y Extras del hogar, y los niños nunca ven el dinero ni las páginas '
                      'de Niños, ni siquiera en lo que sabe Preguntar a Yusri. En la fila de cualquier persona que '
                      'no sea administrador, niño o adulto, un administrador elige un nivel por página, como '
                      'Calendario: Ver, o Lista de la compra: Añadir y marcar; una página oculta desaparece. '
                      'Contratos, Estadísticas y Comparación de precios también están ahí: un adulto llega a ellos '
                      'salvo que un administrador los oculte, la Comparación de precios sigue siendo de un '
                      'administrador hasta que un administrador la abre, y un niño nunca llega a ninguno de los '
                      'tres, sea lo que sea lo que se ajuste. La fila también muestra a todos los del hogar como '
                      'iconos, y un administrador los toca para decir de quién puede ver datos esa cuenta: una '
                      'persona iluminada significa que llega a lo que se le ha asignado, sus citas y las entradas de '
                      'varias personas que la nombran. Los suyos se quedan siempre iluminados, el perfil de un '
                      'administrador no tiene lista, y al principio un adulto tiene a los niños iluminados y un niño '
                      'solo a sí mismo. Lo que toda la familia comparte, sin nombrar a nadie, siempre llega a todos. '
                      'Un niño, o cualquiera sin PIN, solo se puede elegir en un dispositivo que un administrador '
                      'haya marcado como de confianza en Personas, Este dispositivo. Cerrar sesión en este dispositivo '
                      'está al final de Mi perfil, en Tus dispositivos, y en la página a la que llegas al tocar tu '
                      'nombre arriba. Tus dispositivos también dice en cuántos otros dispositivos tienes la sesión '
                      'iniciada, y Cerrar sesión en otros dispositivos las cierra, por ejemplo en un teléfono que '
                      'usaste en casa de un amigo; este se queda con la sesión iniciada. Una página tuya que siga '
                      'abierta allí se cierra en unos diez segundos, y tus recordatorios se detienen allí. Un administrador puede '
                      'cerrar la sesión de cualquiera en todas partes en Más, Ajustes, Personas, esa persona. Un teléfono perdido con la sesión de alguien sin PIN sigue con la sesión iniciada, aunque otros pongan un PIN, hasta que un administrador abre Más, Ajustes, Personas, esa persona, y toca Cerrar la sesión de … en todas partes. Cambiar o quitar tu PIN cierra la sesión en tus otros dispositivos y detiene allí tus recordatorios; en este sigue iniciada. PIN olvidado: '
                      'otro administrador lo quita en tu fila, o python -m household reset-pin en el ordenador quita '
                      'todos los PIN.',
                      'Sobre Yusri dice en pocas líneas qué es Yusri y quién lo hizo, y muestra la versión y cuánto '
                      'espacio ocupa Yusri en el ordenador, parte por parte, su licencia y los paquetes de código '
                      'abierto con los que está construido, Abrir la documentación, que abre las guías en GitHub, y '
                      'Abrir el código fuente, que abre allí el propio código de Yusri: cualquiera que reciba Yusri '
                      'puede leerlo, cambiarlo y compartirlo.',
                      'Datos y copias de seguridad tiene la copia de seguridad, la exportación CSV, el archivo de '
                      'rutinas y los archivos de calendario.']),
        'backup': ('Tus datos viven en este ordenador, así que guarda una copia en otro sitio.',
                   ['Las fotos subidas a propósito al Salvapantallas de fotos se incluyen en las copias de '
                    'seguridad. Eliminar una foto no reescribe las copias antiguas.',
                    'Abre Más, luego Ajustes, luego Datos y copias de seguridad, toca Hacer una copia de seguridad. Descargar última copia de seguridad hace antes una nueva y la descarga, para que el archivo contenga todo hasta ahora.'
                    '',
                    'Guarda ese archivo en tu teléfono, un lápiz USB u otro ordenador, y repítelo de vez en cuando.',
                    'Yusri también hace una copia por sí solo cada día y conserva las últimas junto con las tuyas: '
                    '10 al principio, o 3, 5, 20 o 30 según elija un administrador en Datos y copias de seguridad, '
                    'Almacenamiento, Copias de seguridad que conservar. Menos quita enseguida las más antiguas, tras '
                    'preguntar. Antes de una actualización que cambia cómo se guardan los datos, guarda una más, que nunca se quita sola. Limpiar copias '
                    'de seguridad, en Almacenamiento, conserva solo la copia más reciente y la copia más reciente '
                    'anterior a una actualización y borra las más antiguas, después de decir cuántas y cuánto '
                    'espacio libera; tus datos y la segunda copia se quedan. Datos y copias de seguridad muestra la '
                    'última automática.',
                    'Almacenamiento, en Datos y copias de seguridad, muestra cuánto espacio ocupa Yusri en este '
                    'ordenador: tus datos (la base de datos), las copias de seguridad, las copias previas a '
                    'actualizaciones y otros archivos, y cuánto queda libre en el disco. Su ⓘ muestra dónde está '
                    'cada parte, con la ruta completa y un botón para copiarla, leída de la app en ejecución, así '
                    'que es correcta en cualquier ordenador. En Docker nombra la carpeta del servidor, y /data '
                    'dentro de Docker. Los modelos de IA los guarda Ollama, no esta carpeta. Preguntar a Yusri '
                    'responde cuánto espacio ocupa y dónde están los datos, para administradores.',
                    'Segunda copia: un administrador puede elegir allí una carpeta, como una unidad USB o una '
                    'carpeta que sincronice otro ordenador. Cada copia de seguridad también se copia allí, y la '
                    'página muestra la última copia o por qué falló, por ejemplo cuando la unidad está desconectada.',
                    'Tus rutinas también se pueden descargar por separado allí, y restaurar sin borrar nada.',
                    'La copia de seguridad contiene todo: existencias, tickets, calendario, rutinas, niños, los '
                    'contenedores, personas y ajustes. No hace falta guardar nada página por página. También lleva la apariencia, el idioma y la barra de menú de cada persona. Solo el inicio de sesión y el salvapantallas de fotos se vuelven a ajustar en cada dispositivo.',
                    'Ordenador nuevo: en el antiguo, un administrador toca Crear la copia para la mudanza en Datos y copias de seguridad, Llevar tu hogar a otro sitio. A los iPhone de la familia se va igual: el archivo se pasa a un iPhone y la primera página de la app Yusri lo restaura. Instala Yusri en el nuevo, arráncalo y, en su primera página, toca Empezar desde una copia y elige ese archivo. También sirve una copia hecha en los iPhone de la familia; si allí se bloqueó con una contraseña, Yusri la pide, y sin ella nadie puede abrir el archivo. El ordenador antiguo dirá entonces cada vez que se abra que la familia se mudó, para que nunca uses dos copias por error: ya solo se puede leer, y solo un administrador puede seguir usándolo, tras un aviso de que las dos copias se separan desde entonces. A mano también sirve: pon la copia en la carpeta de datos del ordenador nuevo, con el nombre household.db, antes de su primer arranque.',
                    'Luego abre la dirección del ordenador nuevo en los teléfonos. El modelo de IA se descarga de '
                    'nuevo con el script de inicio.',
                    'Las fotos de tickets guardadas para el entrenamiento (solo si un administrador lo activó en '
                    'Datos y copias de seguridad, Datos de entrenamiento) no están en ninguna copia de seguridad, '
                    'así que la copia para la mudanza las deja atrás. Las marcas y cruces están en la base de datos '
                    'y sí se mudan. Para llevarte las fotos, copia la carpeta de entrenamiento de la carpeta de '
                    'datos de Yusri a la carpeta de datos del ordenador nuevo; el ⓘ de Datos y copias de seguridad '
                    'muestra dónde está.']),
        'online': ('Yusri funciona sin internet. Las características conectadas son las pocas funciones opcionales '
                   'que lo necesitan, cada una desactivada hasta que un administrador la activa.',
                   ['Abre Más, luego Ajustes, luego Características conectadas. Cada una dice qué hace, qué sale de casa, quién lo '
                    've, qué pueden y qué no pueden leer, y cómo desactivarla.',
                    'Solo un administrador puede activar una, y solo en esa página. Desactivarla deshace lo que '
                    'había configurado.',
                    'Acceso remoto (Tailscale): Yusri a través de Tailscale con un certificado real, desde cualquier '
                    'sitio. Necesita una cuenta de Tailscale y la app en cada teléfono. Dónde viven tus datos muestra entonces'
                    ' su dirección en Desde cualquier lugar. Una vez configurado Tailscale en el ordenador, '
                    'el cambio es instantáneo: desmarcado, Yusri no responde a su dirección de Tailscale; activado, '
                    'responde, sin reiniciar.',
                    'Notificaciones push: recordatorios en el teléfono aunque Yusri esté cerrado. Pasan por el '
                    'servicio push de Apple o de Google. Elige mensajes sin contenido, o el texto del recordatorio '
                    'cifrado para que el servicio push no pueda leerlo. Cada teléfono las activa después por sí '
                    'mismo con Notificarme en este dispositivo, elige qué las envía (Lista de hoy, Alertas de tareas, '
                    'Citas, Contenedores) y las detiene con Detener en este dispositivo; los demás teléfonos conservan '
                    'las suyas. También llegan fuera de casa. Si las notificaciones de Yusri están desactivadas en '
                    'los ajustes del teléfono, la página lo dice.'
                    " En un dispositivo compartido solo recibe recordatorios quien ha iniciado sesión. Los tuyos "
                    "vuelven cuando inicias sesión aquí de nuevo. Cuando tu sesión en este dispositivo ha caducado, un aviso solo dice que hay un recordatorio y que inicies sesión. A los 30 días ya no llega nada.",
                    'Comprobar internet solo prueba si este ordenador puede llegar a internet: una conexión al '
                    'servidor push de Google (o de Apple), sin datos, solo cuando la tocas. Una conexión no '
                    'significa que Yusri la use: Yusri nunca busca el tiempo, las noticias ni los precios. Sin ella, '
                    'estas funciones esperan y todo lo demás sigue funcionando.',
                    'HTTPS en casa (Caddy, En casa · seguro en Dónde viven tus datos) no es una característica '
                    'conectada: no necesita nada de internet.']),
        'extras': ('Los extras del hogar son pequeñas funciones que una familia puede activar: cada una está '
                   'desactivada hasta que un administrador la activa, y Yusri funciona igual sin ella. Ninguna '
                   'necesita internet.',
                   ['Abre Más, luego Ajustes, luego Extras del hogar. Cada uno dice qué hace; un administrador lo activa o desactiva con su interruptor.'
                    '',
                    'Home Assistant: Home Assistant lee un breve resumen (contenedores de esta noche y de mañana, lo '
                    'que caduca en los próximos 3 días, tareas de hoy, la próxima revisión, planes importados de '
                    'mañana, el número de líneas de la lista). Yusri nunca llama a Home Assistant. La página muestra '
                    'las líneas para configuration.yaml con el token, y Nuevo token detiene el anterior. Debajo, Una '
                    'tarjeta para tu panel da una tarjeta Markdown que lo muestra todo: en Home Assistant, Panel, ✎, '
                    'Añadir tarjeta, Markdown, Mostrar el editor de código, pega.',
                    'Usar pronto: una tarjeta de Inicio lista los alimentos que caducan en los próximos 3 días. Toca '
                    'Ideas y la IA sugiere dos platos. No se guarda nada.',
                    'Tienda más barata: en Estadísticas, Precios, qué tienda habría sido la más barata para lo que '
                    'compras al menos dos veces, según tus tickets de 90 días, por kg, litro o unidad.',
                    'Resumen semanal: una tarjeta de Inicio los domingos con el gasto, el desperdicio y las rutinas '
                    'de la semana, las próximas revisiones de los niños, y los contenedores y planes de la semana '
                    'siguiente.',
                    'Modo niños: el Inicio de un niño recibe además una tarjeta Mis pegatinas con sus rutinas como '
                    'pegatinas y cuántos días seguidos. Inicio mantiene el mismo diseño que para todos; un niño solo '
                    've lo que le permiten sus permisos, y nada sobre dinero ni medicamentos.']),
        'inside': ('Cómo funciona Yusri por dentro: una pequeña IA lee y entiende, el código comprueba y calcula, y '
                   'tú confirmas.',
                   ['Quién hace qué: el modelo de IA (Ollama en este ordenador, por defecto qwen3.5:4b) solo lee '
                    'fotos y entiende tus palabras. El código comprueba cada lectura y calcula cada hecho, fecha, '
                    'importe y número. No se guarda nada hasta que toques Guardar o Confirmar.',
                    'Un ticket, paso a paso: haces o eliges una foto o un PDF. La IA lee la tienda, la fecha, el '
                    'texto impreso de cada línea, el importe y el precio, y el total. Luego el código comprueba los '
                    'dígitos de control de los códigos de barras y si las líneas suman el total, y marca lo que no '
                    'cuadra. Tú lo compruebas en la página de revisión y tocas Guardar. Opcional, desactivado al '
                    'principio: Preparación de las fotos de tickets puede recortar, enderezar o reforzar la foto '
                    'antes de que la IA la lea.',
                    'Asociar cada línea de ticket a tus productos: primero el texto impreso exacto que guardaste '
                    'antes, por ejemplo BIO VOLLM 1,5% es tu Milch; luego un código de barras visto antes; luego un '
                    'producto guardado con un nombre casi idéntico; y después, si un administrador lo activó, el '
                    'buscador de productos aprendido. Ves cada sugerencia en la página de revisión y la cambias con '
                    'un toque.',
                    'Después de Guardar: cada línea se convierte en una compra con su texto impreso, código de '
                    'barras, precio y categoría. Las existencias suben, el gasto se cuenta y la foto se descarta: '
                    'Yusri nunca la guarda, solo una huella para detectar el mismo ticket dos veces. La única '
                    'excepción: cuando un administrador activó Guardar fotos de tickets para el entrenamiento '
                    '(Más, Ajustes, Datos y copias de seguridad, Datos de entrenamiento), la foto de un ticket confirmado se '
                    'queda en la carpeta de entrenamiento de este ordenador.',
                    'Las existencias son un registro, no un número: comprado, usado y tirado son cada uno una '
                    'entrada, y la cantidad es su suma. Un error se corrige con una entrada nueva, así que el '
                    'historial queda completo para las estadísticas y las previsiones.',
                    'Dónde se guarda todo: un solo archivo SQLite en este ordenador, data/household.db, y nada en '
                    'ningún otro sitio. Un ticket es una fila con su tienda, fecha y total, y sus líneas son '
                    'compras, cada una apuntando a un producto; un producto lleva el nombre, la marca, el código de '
                    'barras, el tamaño del envase y la categoría. Las entradas de existencias también apuntan a un '
                    'producto, y la lista de la compra también. Las personas contienen a la familia, su idioma, su '
                    'PIN y a qué puede acceder cada una; todo lo que una persona solo ve, como la apariencia y las '
                    'tarjetas de Inicio, está en sus propios ajustes. El calendario tiene las tareas, las rutinas '
                    'tienen sus marcas y estrellas, los niños tienen sus revisiones, los contenedores tienen sus '
                    'días de recogida, y los contratos y documentos se guardan aparte de los gastos. Las fotos del '
                    'salvapantallas viven en el mismo archivo, así que una copia de seguridad es una copia completa.',
                    'Lo que nunca se puede cambiar: una línea de ticket guardada. Yusri se niega a editarla o '
                    'borrarla, para que los gastos y las estadísticas coincidan siempre con los tickets guardados. '
                    'Un error se arregla anulando el ticket entero y guardándolo de nuevo, y solo eliminar a un niño '
                    'quita filas para siempre. Por eso también una categoría conserva la palabra con la que se '
                    'guardó, y solo se puede traducir lo que lees de ella.',
                    'El plan de compra: el código calcula a qué ritmo usas cada producto a partir de tus compras y '
                    'tu consumo, cuándo se acabará y el próximo día de compra. Los artículos probablemente '
                    'necesarios salen de ahí, con el motivo, como agotado o queda poco.',
                    'Calendario, contenedores y niños: los días de recogida salen del PDF de tu empresa de recogida, '
                    'leído por el código (una foto la lee la IA). Las revisiones de los niños siguen el calendario '
                    'del país del hogar donde Yusri tiene uno (por ahora Alemania), calculado por el código a partir '
                    'de la fecha de nacimiento; una foto de la cartilla la lee la IA, y tú confirmas cada fecha con '
                    'la cartilla.',
                    'Preguntar a Yusri: la IA elige lo que quieres y rellena un breve formulario. Para existencias, '
                    'compra, gastos, tareas, rutinas, contenedores y revisiones, responde el código con tus datos. '
                    'Las preguntas de cómo se hace se responden con esta guía. Solo las ideas y las preguntas '
                    'generales las escribe la propia IA, y lo dicen.',
                    'Lo que Yusri aprende de tus correcciones, y lo que no: sí, se recuerda cada corrección que '
                    'confirmas en un ticket. El nombre impreso que asociaste a un producto coincide solo en el '
                    'siguiente ticket. Dos pequeñas ayudas, el buscador de productos y las categorías aprendidas, se '
                    'reentrenan en milisegundos tras cada ticket guardado, sin IA. Las previsiones de compra '
                    'aprenden a qué ritmo usas las cosas. Cada una se queda desactivada hasta que supere el método '
                    'actual con tu propio historial.',
                    'Ajuste fino: Yusri no reentrena él mismo el modelo de IA, pero tú sí puedes, a mano y en casa: '
                    'pregunta cómo hacer el ajuste fino para ver los pasos. Hace falta un ordenador potente y muchas '
                    'preguntas o tickets revisados. Para leer mejor hoy, elige un modelo más grande en Más, Ajustes, Modelo '
                    'de IA, o deja que un ticket dudoso pase a uno más grande.',
                    'Probar una ayuda antes de activarla: en Más, Ajustes, Modelo de IA, Ajustes avanzados, Aprendido de tus '
                    'tickets, Prueba en nuestros tickets aprende de tus tickets más antiguos y prueba con el quinto '
                    'más reciente. Muestra cuántos acertó cada una y con qué frecuencia se equivocó estando segura. '
                    'Necesita al menos 20 líneas guardadas, y tus líneas más recientes tienen que contener al menos '
                    'un producto que las más antiguas ya enseñaron; si no hay ninguno, no hay nada que reconocer y '
                    'Yusri dice que no fue posible ninguna prueba en lugar de mostrar una puntuación.',
                    'Dónde está todo: la base de datos está en este ordenador. La IA se ejecuta aquí, o en un '
                    'servidor de IA de tu casa que tú eliges. No se envía nada a internet salvo que un administrador '
                    'active una característica conectada, y cada una figura en Más, Ajustes, Características '
                    'conectadas.',
                    'Por qué una IA local sin internet: lee fotos de tickets y cartillas de los niños y entiende tus '
                    'propias palabras en alemán o inglés, y todo se queda en casa. Puede ser más lenta que una IA en '
                    'la nube, y puede leer mal, por eso la comprueba el código y tú confirmas.']),
        'finetune': ('El ajuste fino enseña al mismo modelo de IA abierto las palabras o los tickets de tu familia. '
                     'Lo haces a mano en tu propio ordenador; Yusri nunca entrena él mismo un modelo, y nada sale de '
                     'tu casa.',
                     ['Cuándo merece la pena: para Preguntar, con 200 o más preguntas revisadas por una persona; '
                      'para tickets, con 100 a 200 fotos de tickets con archivos de respuestas, de muchas tiendas. '
                      'Con menos no aprende nada útil. Prueba antes con un modelo más grande en Más, Ajustes, Modelo de IA: '
                      'es mucho menos trabajo.',
                      'Los pasos, de principio a fin: elegir el modelo base, exportar y comprobar los datos, '
                      'entrenar un pequeño complemento (un adaptador LoRA), convertirlo en un modelo de Ollama, '
                      'medirlo frente al modelo actual, y solo si es mejor elegirlo en Más, Ajustes, Modelo de IA. La guía de '
                      'ajuste fino de la documentación de Yusri (docs/FINE_TUNING.md) tiene todos los comandos.',
                      'Elegir el modelo: entrena el mismo modelo que Yusri usa hoy, por defecto qwen3.5:4b, a partir '
                      'de sus pesos originales en Hugging Face (su página de ollama.com dice dónde están), para que '
                      'la comparación sea justa. Comprueba su licencia, y que el entrenador, llama.cpp y Ollama lo '
                      'admitan todos.',
                      'Qué ordenador: un Mac con chip Apple y 16 GB puede entrenar un modelo de 4B para Preguntar '
                      'con MLX; los tickets, que son fotos, necesitan 32 GB. En Linux o Windows hace falta una '
                      'tarjeta gráfica NVIDIA de 12 a 16 GB, con Unsloth. Un ordenador sin chip gráfico, como un '
                      'pequeño servidor doméstico, tardaría días.',
                      'Recogerlo durante el uso normal: está desactivado salvo que un administrador active Recopilar datos de entrenamiento en Más, Ajustes, Datos y copias de seguridad, Datos de entrenamiento. Entonces '
                      'Preguntar muestra una marca y una cruz bajo cada respuesta: la marca dice que entendí la '
                      'pregunta, la cruz te deja elegir lo que querías decir en una lista corta. Solo se guardan las '
                      'preguntas de un adulto, nunca las de un niño. La página muestra cuántas hay frente a las 200 '
                      'que merece la pena para entrenar, y Borrar todo lo recogido lo elimina todo.',
                      'Llevar tu hogar a otro sitio: la copia para la mudanza contiene las marcas y cruces, pero no '
                      'las fotos de tickets guardadas, porque ninguna copia de seguridad las contiene nunca. Copia '
                      'tú mismo la carpeta de entrenamiento de la carpeta de datos de Yusri a la carpeta de datos '
                      'del ordenador nuevo; el ⓘ de Datos y copias de seguridad muestra dónde está. Borra después '
                      'todo lo recogido en el ordenador antiguo si ya no lo necesitas allí.',
                      'Guardar fotos de tickets es una elección aparte de un administrador, en la misma página. '
                      'Entonces cada ticket que confirmas conserva su foto con un archivo de respuestas hecho con lo '
                      'que guardaste tras corregir (tienda, fecha, total, artículos con nombre y precio). Un escaneo '
                      'que descartas nunca se guarda, ni tampoco un PDF ni el escaneo de un niño. Las fotos se '
                      'quedan en data/training/receipts en este ordenador, nunca en copias de seguridad, '
                      'exportaciones, git ni ninguna subida, y la página muestra cuánto espacio ocupan. Pueden '
                      'mostrar dígitos de tarjeta, un número de fidelidad o una dirección.',
                      'Sacar los datos: sobre una copia de la base de datos, nunca la real, '
                      'scripts/export_training.py ask con --checked construye train.jsonl y valid.jsonl a partir de '
                      'las preguntas marcadas con una marca o una cruz, sin nada que editar. Sin --checked escribe '
                      'todas las preguntas en un CSV para corregir a mano, como antes. Para tickets toma '
                      'data/training/receipts, o cualquier carpeta de fotos cada una con un archivo de respuestas, '
                      'como proof/receipts. Los archivos van a data/training, que nunca va a git.',
                      'Entrenar en un Mac: instala mlx-lm en su propio entorno de Python, ejecuta mlx_lm.lora con el '
                      'nombre del modelo en Hugging Face y la carpeta de datos, y observa cómo baja la pérdida en '
                      'las preguntas reservadas. Después mlx_lm.fuse funde el adaptador en un modelo completo.',
                      'Entrenar en Linux o Windows: con una tarjeta NVIDIA, instala Unsloth y sigue su notebook para '
                      'tu modelo: cárgalo en 4 bits, añade un adaptador LoRA, entrena con train.jsonl y guárdalo '
                      'directamente en un archivo GGUF. En Windows, hazlo dentro de WSL2 con Ubuntu.',
                      'Hacia Ollama: convierte el modelo fusionado a GGUF con llama.cpp y reduce su tamaño a Q4_K_M, '
                      'salvo que Unsloth ya lo haya hecho. Copia la plantilla de chat con ollama show qwen3.5:4b '
                      '--modelfile, apunta su línea FROM a tu archivo y ejecuta ollama create yusri-family:4b. Un '
                      'modelo que lee fotos también necesita convertir su parte de imagen, el paso más difícil.',
                      'Mide antes de cambiar: ejecuta proof/typed.py y proof/bench_receipts.py con el modelo nuevo y '
                      'compara con los resultados de tu modelo actual. Cambia solo si es mejor en aquello para lo que lo entrenaste y no peor '
                      'en el resto. Tu modelo antiguo sigue instalado, así que puedes volver atrás en Más, Ajustes, Modelo de '
                      'IA.',
                      'Ten en cuenta: un adaptador encaja con un modelo base exacto, así que un modelo base nuevo '
                      'significa entrenar de nuevo. Solo las filas revisadas por una persona son buenas maestras. '
                      'Borra la copia y data/training cuando termines.',
                      'Compartir un modelo para tu país: quien tenga el equipo puede hacer el ajuste fino con '
                      'tickets de tiendas de su país, medirlo y publicarlo, por ejemplo en ollama.com, para que '
                      'otras familias Yusri de allí lean mejor los tickets eligiendo ese modelo en Más, Ajustes, Modelo de '
                      'IA. Comparte solo un modelo entrenado con fotos que hayas revisado tú mismo: los tickets '
                      'pueden mostrar la dirección de la tienda, dígitos de tarjeta y números de fidelidad, y un '
                      'modelo puede recordar parte de lo que vio, así que recorta o tapa antes las partes '
                      'personales. Nunca lo entrenes con fotos de otra familia. Yusri nunca sube nada por sí mismo: '
                      'compartir es siempre un paso tuyo.']),
        'ai': ('La página Modelo de IA, en Más, Ajustes, elige qué IA lee los tickets y responde a las preguntas, y qué '
               'ordenador la ejecuta.',
               ['Dónde se ejecuta la IA: Este ordenador, o un servidor de IA de tu red, que puede ser cualquier Mac, '
                'PC u ordenador Linux que se quede encendido y tenga Ollama. En Configurar un servidor de IA, elige '
                'su sistema, pega la línea única que hay allí o descarga el script, y luego toca Buscar servidores '
                'de IA o escribe su dirección y toca Comprobar. Para volver a desactivar el servidor de IA, ejecuta '
                'la línea de desactivación de la misma página en el propio servidor de IA: cierra Ollama a la red. '
                'Si el servidor de IA no responde, este ordenador lee en su lugar, más despacio.',
                'Por qué la lectura puede ser lenta: un ordenador sin chip gráfico, como un pequeño servidor Linux, '
                'necesita minutos por ticket; un Mac con chip Apple o un PC con tarjeta gráfica necesita bastante '
                'menos de un minuto. La página muestra el tiempo por ticket en este ordenador, y un servidor de IA '
                'en un ordenador más rápido es la solución. Yusri sigue leyendo cuando la pantalla de un teléfono se '
                'apaga, y el ticket se abre cuando termina.',
                'Elegir un modelo: Para este ordenador nombra el mejor modelo probado que cabe en su memoria. '
                'Instalar descarga un modelo, Usar cambia a él, Probar lee 5 tickets inventados, nunca los tuyos, '
                'para poder comparar modelos, Liberar lo saca de la memoria y Eliminar lo borra. Los modelos más '
                'grandes leen mejor pero necesitan más memoria y tiempo.',
                'La memoria decide qué puede ejecutarse, no el espacio en disco. Yusri solo arranca la IA si queda '
                'libre suficiente memoria para otros programas: Mantener libre para otros programas es 1 GB en un '
                'ordenador de 8 GB o menos, y si no 2 GB. Si dice que no hay suficiente memoria libre, cierra otros '
                'programas, elige un modelo más pequeño o usa un servidor de IA. Mantener el modelo cargado tras el '
                'uso hace que la siguiente lectura empiece antes pero retiene la memoria.',
                'Ajustes avanzados, la última fila de Dónde se ejecuta la IA, abre una página para probar cosas, y '
                'todo lo que hay en ella está desactivado hasta que alguien lo active. Aprendido de tus tickets '
                'prueba dos pequeñas ayudas, sin IA, con tus propios tickets antes de que actives una. Preparación '
                'de las fotos de tickets puede recortar la mesa, enderezar el ticket, oscurecer una impresión '
                'desvaída o leer un ticket largo por partes, leer dos veces cuando las líneas no suman, o enviar un '
                'ticket que sigue sin cuadrar a un modelo más grande. Cada paso cuesta tiempo, así que activa uno '
                'solo si los tickets se leen mal a menudo, escanea unos cuantos y compara; su i explica cada paso.',
                'Cuando el modelo de IA no está funcionando, todo lo demás funciona. Un botón que lo necesita, como Capturar, Subir, o la lectura de una cartilla de niño, un calendario de contenedores, un contrato o un plan, lo dice en una ventana al tocarlo, y vuelve a funcionar en cuanto el modelo se ejecuta. Preguntar a Yusri se abre igualmente y responde preguntas sobre Yusri mismo; si una pregunta necesita la IA, lo dice entonces, y tus palabras se quedan en el cuadro.',
                'Solo un administrador puede cambiar los ajustes de la IA.']),
        'setup': ('Yusri se ejecuta en un solo ordenador Mac, Windows o Linux en casa. Con un ordenador basta; todo '
                  'lo demás es opcional.',
                  ['Ese ordenador necesita tener instalados antes Ollama y uv. Si falta alguno, el script de inicio '
                   'dice cómo conseguirlo.',
                   'En un Mac o Linux, ejecuta ./start.sh. En Windows, ejecuta start.bat.',
                   'El primer arranque descarga el modelo de IA que cabe en este ordenador, unos 3 GB, lo que tarda '
                   'un rato. El script numera sus pasos y muestra el progreso de cada uno de los lentos.',
                   'En Linux, si un cortafuegos deja fuera a los teléfonos, Yusri imprime al arrancar el único '
                   'comando que deja entrar solo a la red de casa.',
                   'Docker es otra forma de instalar, si el ordenador ya ejecuta contenedores: compose.yaml ejecuta '
                   'Yusri por sí solo, y su IA puede ser el Ollama del ordenador, un segundo contenedor o un '
                   'servidor de IA.',
                   'Los teléfonos y las tabletas no necesitan instalar nada. Abre la dirección que muestra el '
                   'ordenador, en el mismo Wi-Fi. Yusri solo responde a direcciones de casa: los números que '
                   'muestra, el nombre del ordenador o un nombre que termine en .local. Otro nombre muestra '
                   'unknown_host hasta que se añada a HOUSEHOLD_HOSTS.',
                   'La primera página pregunta quién eres: toca tu nombre. Quien tenga un PIN personal lo introduce '
                   'una vez en cada teléfono. El teléfono te recuerda. Para cambiar, toca tu nombre arriba. Para '
                   'cerrar sesión, Más, Ajustes, Mi perfil, Cerrar sesión en este dispositivo. Si la página dice que no puede '
                   'llegar a Yusri, comprueba que el ordenador está encendido y que el teléfono está en el Wi-Fi de '
                   'casa, y luego toca Intentar de nuevo.',
                   'Más, Ajustes, Dónde viven tus datos lista todas las direcciones que funcionan, la mejor primero, con Usa '
                   'esta en tus teléfonos en la mejor: Desde cualquier lugar (Tailscale, mientras el Acceso remoto '
                   'está activado), En casa · seguro (Caddy, el certificado propio de Yusri creado en este ordenador '
                   'sin internet ni cuentas) y En casa · sencillo (HTTP simple, siempre). Cada una tiene un botón '
                   'Copiar. La página muestra cómo confiar en el certificado en un iPhone y en un teléfono Android. '
                   '¿En un iPhone funciona en una pestaña privada pero no en Safari normal? Borra los datos antiguos de Safari '
                   'para esa dirección: Ajustes, Apps, Safari, Avanzado, Datos de sitios web, busca la dirección, '
                   'desliza a la izquierda, Eliminar, y ábrela de nuevo. Con el script de inicio, un administrador '
                   'activa allí En casa · seguro, y arranca la próxima vez que arranque Yusri.',
                   'La guía de usuario tiene cada paso en Instalar Yusri.']),
        'general': ('Yusri guarda tu hogar en un solo sitio.',
                    ['Cada ventana emergente se cierra cuando haces clic o tocas fuera de su panel, en un ordenador, '
                     'una tableta o un teléfono. Escape y Cancelar también funcionan. Si has escrito o cambiado algo, Yusri pregunta antes si quieres salir sin guardar: Seguir editando o Descartar. Lo mismo vale para la flecha de atrás y el menú en una página con un formulario. Una acción no confirmada se cancela, y un borrado nunca se aprueba así. Los '
                     'cambios ya guardados no se deshacen. El primer toque fuera solo cierra la ventana, sin activar '
                     'la página ni la pestaña de debajo.',
                     'En un ordenador, toca la flecha de la parte inferior de la barra lateral para cambiarla entre '
                     'etiquetas e iconos. Este dispositivo recuerda tu elección. Inicio empieza con un saludo y tus '
                     'tarjetas del hogar. Toca un resumen para abrir su página. El lápiz elige y ordena las tarjetas '
                     'dentro de cada sección del Inicio Familia; tu elección te sigue a cada dispositivo. El botón '
                     'Preguntar a Yusri abre el cuadro de texto abajo a la derecha.',
                     'En las listas de Más, cada página tiene un icono redondo de su propio color. La página y sus tarjetas se ven tranquilas, y los botones y lo resaltado llevan el color de tu paleta, elegida en Ajustes, Apariencia e idioma.',
                     'Existencias: lo que tienes. Compra: tu lista de la compra. Calendario: eventos y tareas.',
                     'Más: rutinas, niños, recogida de los contenedores, estadísticas, compras, productos y ajustes. Barra de '
                     'menú, allí, fija tus pestañas.',
                     'Cada cuadro de texto tiene una x gris que lo vacía. Cada cuadro del nombre de un producto '
                     'ofrece los productos guardados mientras escribes: toca uno para usarlo.',
                     'Todo lo de un niño, como tareas, citas, rutinas y la página Niños, se muestra a cada padre. Un '
                     'cambio en un teléfono aparece en el otro en unos 10 segundos.',
                     'Cada página muestra su título en la barra superior, con una flecha de retroceso en las páginas '
                     'interiores y una i: dice para qué sirve la página, y Preguntar a Yusri ahí muestra la ayuda '
                     'completa.',
                     'Tocar la pestaña en la que ya estás mantiene la página tal cual, incluida una pregunta que '
                     'estés escribiendo o mi respuesta, y sube arriba del todo. En una página interior vuelve al '
                     'inicio de la pestaña.',
                     'Pregúntame cómo usar cualquiera de estas cosas, o por ideas a partir de tus datos.'])},
 'ar': {'photos': ('تعرض شاشة توقف الصور صورك المفضلة عندما يكون التقويم خاملاً.',
                   ['يفتح المشرف المزيد ← الإعدادات ← شاشة توقف الصور. «رفع الصور» هو الزر الرئيسي في شريط الأدوات؛ و«ألبوم '
                    'جديد» ينشئ ألبوماً. تُدعم صيغ JPEG وPNG وWebP وHEIC حتى 25 ميغابايت و60 ميغابكسل للصورة، مع '
                    '1000 صورة و512 ميغابايت بعد تصغير الحجم. تبقى النسخ المعالَجة على خادمك، بدون بيانات المصدر '
                    'الوصفية ودون استخدامها في تدريب الذكاء الاصطناعي؛ وتُحفظ الصور المتطابقة مرة واحدة.',
                    'اختر ألبوماً فوق الشبكة؛ وتبديل الألبومات يمسح التحديد. «الألبوم ⋯» يقدم «إعادة التسمية» '
                    'و«الحذف»؛ وحذف الألبوم يُبقي صوره. حدّد صوراً فردية أو «تحديد الصور المعروضة»: فيظهر شريط '
                    'التحديد مع «إضافة إلى ألبوم» و«المزيد» و«إلغاء التحديد». ويمكن لـ«المزيد» إظهار الصور المحددة '
                    'في شاشة التوقف أو إخفاءها، أو إزالتها من الألبوم المختار حالياً، أو حذفها بعد التأكيد. و«حذف كل '
                    'الصور» موجود مباشرة في شريط الأدوات ويتطلب تأكيداً.',
                    '«تصفية» تختار الاسم أو الأحدث أولاً أو الترتيب اليدوي. و«إعادة الترتيب» تفعّل الترتيب اليدوي '
                    'وتُظهر مقابض السحب؛ أسقط مقبضاً على صورة أخرى لنقل الصورة إلى هناك. ويوفر «نقل للأعلى/للأسفل» '
                    'الترتيب المحفوظ نفسه مع لوحة المفاتيح أو على الهاتف. و«إنهاء الترتيب» يخفي عناصر التحكم. وتبقى '
                    'خيارات الألبوم والفرز أثناء إدارتك للصور.',
                    'وسّع «إعدادات العرض والمعاينة» لتفعيل هذا الجهاز واختيار دقائق الخمول وثواني كل صورة والترتيب '
                    'العشوائي والألبومات المميّزة. «استخدام كل الصور المميّزة» يمسح اختيار الألبومات. وتبدأ المعاينة '
                    'فوراً؛ أما العرض التلقائي فيبدأ فقط عندما يكون التقويم خاملاً وبالغ مسجّل الدخول ولا توجد نافذة '
                    'أو حقل إدخال نشط. ويخرج اللمس أو الضغط على مفتاح من العرض. وجهازك هو الذي يتحكم في إطفاء '
                    'الشاشة.',
                    'تتضمن النسخ الاحتياطية ونسخ الانتقال الصور والألبومات. وحذف الصور لا يعيد كتابة النسخ الأقدم. '
                    'ولا تدخل مسوحات الإيصالات والمستندات هذه المكتبة تلقائياً أبداً. ولا يستطيع الأطفال والأجهزة '
                    'غير المسجّلة الدخول الوصول إلى الصور؛ ولا يدير المكتبة إلا المشرفون.']),
        'imports': ('«استيراد خطة» يحوّل ملفاً تحضره إلى عناصر في التقويم: خطة موسم نادٍ، أو سنة الحضانة، أو تصدير '
                    'تقويم من هاتف.',
                    ['افتح التقويم ثم «استيراد»، أو «استيراد خطة» في صفحة طفل. اختر ملف CSV أو TSV (جدول فيه عمود '
                     'للتاريخ)، أو ملف تقويم ics أو ملف zip منها، ويمكن عدة ملفات دفعة واحدة، وأعطِ الخطة اسماً، مثل '
                     '«نادي كرة القدم».',
                     'من الهاتف: يصدّر تقويم Google (ومعظم هواتف أندرويد) ملف zip من calendar.google.com ضمن '
                     'الإعدادات ← استيراد وتصدير؛ ويُصدَّر تقويم الآيفون على جهاز ماك من التقويم ← ملف ← تصدير؛ '
                     'ويستخدم Outlook على ويندوز ملف ← حفظ التقويم. تُستبعد العناصر التي انتهت منذ أكثر من شهر، '
                     'وتأتي الأوقات من مناطق زمنية أخرى بتوقيتك، وتأتي التكرارات. أما التكرار الذي لا يستطيع يُسري '
                     'حفظه بدقة، مثل «كل أسبوعين»، فيأتي كتواريخه للسنة القادمة. و«تضمين السنة الماضية» يجلب السنة '
                     'الأخيرة أيضاً، ومع عدة تقاويم تختار الشخص وما تصبح عليه لكل تقويم.',
                     'يُعرض كل صف مع السطر الذي جاء منه. اختر لكل صف: موعد، أو مهمة، أو تذكير، أو روتين، أو موعد '
                     'وتذكير، أو تخطّي، ولمن. ويحدد يُسري الاختيار مسبقاً بحسب شكل الصف: أيام الإغلاق تحصل على موعد '
                     'وتذكير قبلها بـ 14 يوماً لترتيب الرعاية، والأشياء المطلوب إحضارها على تذكير مساء اليوم السابق، '
                     'والمواعيد النهائية على مهمة مستحقة في ذلك اليوم.',
                     '«اختيار لكل عناصر نوع واحد» يغيّر كل صفوف نوع واحد دفعة واحدة، وللتذكير كم يوماً قبله. ولا '
                     'يُحفظ شيء حتى تضغط «حفظ»، وعندها يُحفظ كل شيء معاً.',
                     '«لمن» تقبل شخصاً واحداً أو أكثر، مثل الوالدين معاً لخطة مدرسية؛ وعدم اختيار أحد يعني الجميع. '
                     'ويعرض كل تاريخ لمن هو: اضغط القلم بجانبه لاختيار أشخاص آخرين لذلك التاريخ فقط. والروتين لشخص '
                     'واحد أو للجميع، لذلك لا يُحفظ صف روتين فيه عدة أشخاص حتى تختار شخصاً أو تجعله موعداً.',
                     'في المرة القادمة التي تستورد فيها الخطة نفسها بالاسم نفسه، يتذكر يُسري أشخاصها واختياراتك، '
                     'ويعرض ما هو جديد وما تغيّر وما اختفى. تُتخطّى الصفوف المتطابقة، ويمكن حذف الصفوف المختفية مع '
                     'تذكيراتها.',
                     'في التقويم، «من خطة» يعرض فقط ما جاءت به خطة واحدة.',
                     'يُقرأ ملف PDF أو الصورة، المختار وحده، صفحة صفحة. وفي ملف PDF فيه نص يجد الكود كل تاريخ ويكتب '
                     'الذكاء الاصطناعي الصفوف؛ ويُعلَّم التاريخ الذي يعطيه الذكاء الاصطناعي وليس في الملف ويُتخطّى، '
                     'ويُعلَّم يوم الأسبوع الذي لا يطابق. وعلى مدى عدة أيام، مثل أسبوع عطلة، يأتي تاريخ الانتهاء من '
                     'الملف حتى لو قرأ الذكاء الاصطناعي اليوم الأول فقط، ويكتب الصف «تاريخ الانتهاء من الملف». وبدون '
                     'الذكاء الاصطناعي يعطي ملف PDF فيه نص صفاً لكل تاريخ. أما المسح أو الصورة فيحتاجان إلى الذكاء '
                     'الاصطناعي: راجع كل تاريخ مقابل الورقة.',
                     'لا يُجلب شيء: أنت تحضر الملف، ولا يُحفظ أبداً.']),
        'names': ('«المنتجات» ضمن المزيد فيها تبويبان: المنتجات، أي كل منتج حُفظ يوماً، و«الأسماء» (كانت تسمى ترجمة '
                  'المخزون)، وتحتفظ بكل منتج وكل فئة بلغتي بيتك، ليقرأ كل شخص بلغته.',
                  ['افتح المزيد ← المنتجات ← تبويب «الأسماء». على الشاشة الضيقة اضغط على اسم لفتحه. ثم اكتب في أي خانة لتصحيحه؛ ويحتفظ يُسري بصيغتك.',
                   'فئاتك الخاصة في القائمة نفسها، معلَّمة «فئتك الخاصة»، وتعمل بالطريقة نفسها. وهي الكلمات التي '
                   'جاءت بها إيصالاتك، مثل Blumen أو School، والتي كانت تُقرأ بالشكل نفسه في اللغتين. وتحتفظ الفئة '
                   'بالكلمة التي حُفظت بها، لأن كل منتج وكل سطر إيصال يشير إليها، فلا يتغير إلا ما تقرؤه، ولا توجد '
                   'سلة مهملات في صفها.',
                   'كل فئة مدرجة، مهما كانت طريقة دخولها. وفئات يُسري الست (طعام، مشروبات، مستلزمات المنزل، أدوية، '
                   'نظافة شخصية، أخرى) معلَّمة «فئة يُسري نفسه»: فهي كلمات يُسري في اللغتين، لذلك خاناتها للقراءة فقط '
                   'وليس فيها زر ترجمة.',
                   'تحت «تصفية»، تصفّي القائمةَ الخيارات: الكل، المنتجات، الفئات، المتطابق، غير المستخدم. ويعرض '
                   '«المتطابق» الأسماء المكتوبة بالشكل نفسه في اللغتين، مثل Fool | Fool؛ وتأتي أولاً. ويعرض «غير '
                   'المستخدم» الأسماء التي لم يعد يستخدمها أي منتج أو سطر إيصال أو عنصر قائمة مفتوحة، فيمكن حذفها.',
                   'تحت «الإيصال» ترى كل طريقة طُبع بها كل منتج على إيصالاتك، بكلمات الإيصال نفسها، دون '
                   'ترجمة. اضغط على نص لتصحيح قراءة خاطئة ثم اضغط Enter: يحتفظ الإيصال بما قُرئ، وتعرض الصفحة '
                   'تصحيحك، ويجد الإيصال التالي المنتج بأي من الكتابتين. والاسم الذي ليس إلا نص إيصال، مثل '
                   'SULANINEN، يُعدّ مستخدماً.',
                   'لكل اسم زر ترجمة بجانب ملاحظته. يترجم ما في الخانات الآن، حتى المكتوب غير المحفوظ: أولاً اسم '
                   'محفوظ شبه متطابق، مثل Zwiebeln لـ Zwieblen، وإلا الذكاء الاصطناعي. وإذا كان مناسباً بالفعل فيقول '
                   '«مناسب كما هو».',
                   'علامة الصح تأخذ الاقتراح؛ والمكرر المكتوب خطأً ينضم إلى الاسم الصحيح. وعلامة × ترفضه. ولا '
                   'يُخزَّن شيء، فكل ضغطة تترجم من جديد، والضغطة الثانية تطلب صياغة أخرى. وحفظ اسم يُبقي بحثك '
                   'ومكانك.',
                   'سلة المهملات تحذف الترجمة فقط، والاسم الذي ما زال مستخدماً يُترجم من جديد.']),
        'waste': ('يقرأ «الحاويات» تقويم شركة النفايات لديك ويذكّرك مساء اليوم السابق.',
                  ['افتح المزيد ← الحاويات. اضغط أولاً «الحاويات والتذكيرات»، زر الإعدادات بجانب +: اختر شركتك، وحدّد الحاويات التي '
                   'تريد تذكيراً بها، ومن يُخرجها: شخصاً أو أكثر، أو الجميع. «تنبيه الهاتف» هناك يحدد متى ترنّ '
                   'الهواتف لكل أيام الحاويات دفعة واحدة، ولا تحصل على أيام الحاويات إلا روابط تقويم الأشخاص '
                   'المختارين.',
                   'اضغط + ثم «قراءة تقويم» (وما دامت لا توجد مواعيد فالزر في الصفحة نفسها) واختر ملف PDF الخاص بالشركة، مثل Entsorgungskalender الخاص بـ ALBA. يقرأ '
                   'الكود كل صورة حاوية بدقة تامة. أما الصورة فيقرؤها الذكاء الاصطناعي وتعمل بأفضل شكل مع شهر واحد '
                   'في كل صورة.',
                   'تراجع كل صف قبل الحفظ: ألغِ تحديده، أو غيّر التاريخ أو الحاوية. و«تحقق مزدوج بالذكاء الاصطناعي» '
                   'يراجع ملف PDF شهراً بشهر ويُعلّم حيث يرى شيئاً آخر.',
                   'كل يوم جمع فيه حاوية مختارة يحصل على مهمة واحدة في اليوم السابق، مثل «أخرج النفايات العضوية '
                   'والحاوية الصفراء». وتظهر في الرئيسية وفي التقويم.',
                   'يجب أن يطابق كل لون صورة الحاوية في تقويم شركتك. غيّر الألوان والأسماء، أو أضف حاوية، من '
                   '«الحاويات والتذكيرات».',
                   'اضغط على موعد جمع لتغييره؛ والحذف خلف نقاطه الثلاث. وقراءة تقويم السنة القادمة مع تحديد «استبدال» تحل '
                   'محل الأيام القادمة.']),
        'kids': ('تعرض صفحة «الأطفال» لكل طفل فحوصاته وفحوص الأسنان وتطعيماته وأنشطته الخاصة، مع تذكير بحجز كل واحد '
                 'منها.',
                 ['افتح المزيد ← الأطفال، واضغط «إضافة طفل». اكتب اسم الطفل وتاريخ ميلاده. وحدّد «سأراجع كل التواريخ '
                  'بنفسي»: فالتواريخ محسوبة أو مقروءة وقد تكون خاطئة أو ناقصة، فتقارنها أنتما الوالدان بدفتر الطفل '
                  '(Kinderheft) وجواز أسنانه (Kinderpass) وبطاقة التطعيم (Impfpass)، وتصححانها.',
                  'يستطيع المشرف حذف طفل نهائياً بزر «حذف الطفل نهائياً» خلف النقاط الثلاث في أعلى صفحته: يعرض ما سيزول نهائياً وما سيبقى، '
                  'ويطلب اسم الطفل. أما «إزالة قائمة هذا الطفل فقط» فيزيل القوائم وحدها.',
                  'حيث يملك يُسري جدولاً لدولة البيت، يملؤه من تاريخ الميلاد. وفي ألمانيا هو من U1 إلى J2، وفحوص '
                  'الأسنان FU ثم كل 6 أشهر، وسطر لكل جرعة تطعيم؛ والجرعات التي تكون في الزيارة نفسها تشترك في تذكير '
                  'واحد. وألمانيا هي الدولة الوحيدة التي لها جدول جاهز حتى الآن: وفي أي مكان آخر لا يُملأ شيء، لأن '
                  'تخمين تواريخ دولة لدولة أخرى خطأ. فيبدأ الطفل بقوائم فارغة، وتضيف العائلة أسطرها أو تصوّر صفحة من '
                  'الدفتر وتؤكد ما وُجد. ويمكن تغيير كل سطر أو حذفه: فطبيبك هو من يقرر.',
                  'يحصل كل سطر على مهمة لحجزه، قبل بدء وقته بعدة أيام: 90 يوماً ما لم تغيّرها في صفحة الأطفال. ويمكن '
                  'أن يكون لكل سطر رقمه الخاص. وتظهر في رئيسية الجميع، لا طفلها فقط.',
                  'اضغط علامة الصح عند الإنجاز واختر التاريخ. والسطر المتكرر، مثل طبيب الأسنان كل 6 أشهر، يبدأ من '
                  'جديد من ذلك التاريخ. '
                  "ولتصحيح تاريخ محفوظ اضغط على السطر وغيّر «أُنجز في» أو أفرغه. والحذف خلف نقاطه الثلاث."
                  ' وتُطوى الأسطر المزالة تحت «الأسطر المزالة» في أسفل صفحة الطفل: «استرجاع» يعيد سطراً مع '
                  'تاريخ إنجازه، وسلة المهملات تحذف سطراً نهائياً مع تواريخ إنجازه. والتاريخ الممسوح لسطر مزال يعرض '
                  '«استرجاع» أيضاً، فيستقر في قائمته. والسطر الذي لن تفعله، مثل تطعيم نصح الطبيب بعدم إعطائه أو '
                  'أُعطي في الخارج، يمكن أن يبقى في القائمة كـ«غير مخطط»: اختر «غير مخطط» خلف نقاطه الثلاث، مع سبب إن '
                  'أردت. يظهر بلون رمادي، وليس له تذكير ولا يُحسب فائتاً. و«التخطيط من جديد» يلغي ذلك، وتاريخ إنجاز '
                  'يُحفظ له لاحقاً يُحسب منجزاً.',
                  'مسح الدفتر اختياري: فيُسري يسرد بالفعل الفحوص المعتادة وفحوص الأسنان والتطعيمات من تاريخ الميلاد، '
                  'مع تذكيرات. والمسح لا يوفر إلا الكتابة للتواريخ المدوّنة سلفاً، مثل ما قبل بدئك مع يُسري. ولا '
                  'يُضاف شيء ولا يُحذف من تلقاء نفسه: فالتطعيم المقروء من Impfpass يذهب إلى الجرعة المدرجة التي '
                  'يخصها، أي أول جرعة مفتوحة في سلسلته، وعند الحفظ تصبح تلك الجرعة منجزة بالتاريخ المكتوب في البطاقة '
                  'ويزول تذكير حجزها. والتطعيم الذي لا يطابقه سطر يمكن إضافته كسطر جديد أو تخطّيه؛ والجرعات غير '
                  'الموجودة في البطاقة تبقى مفتوحة مع تذكيراتها.',
                  '«مسح الدفتر» في صفحة الطفل يقرأ الاسم وتاريخ الميلاد والتواريخ في Kinderheft أو Kinderpass أو '
                  'Impfpass، وملصقات اللقاحات. يستغرق نحو نصف دقيقة، وصفحة Impfpass نحو دقيقة، ويمكنك الانتقال إلى '
                  'صفحة أو تطبيق آخر في هذه الأثناء: يواصل يُسري القراءة وتُفتح الصفحة عندما تعود إلى الطفل. وتُقرأ '
                  'صفحة Impfpass مرتين، الثانية للصفحة اليسرى فقط، فتجد ملصقات أكثر؛ والسطر الذي تختلف فيه القراءتان '
                  'يُعلَّم للمراجعة. ويعطي الكود كل تطعيم لأقرب جرعة مفتوحة. وتراجع كل صف قبل حفظه، ولا تُحفظ '
                  'الصورة.',
                  '«إضافة طفل» يستطيع ملء الاسم وتاريخ الميلاد من صورة دفتر.',
                  '«إضافة نشاط خاص» لأي شيء آخر، مثل دورة سباحة أو تسجيل مدرسي، بالتاريخ أو بالعمر.',
                  '«تم الحجز» يتيح لك تحويل مهمة التذكير إلى موعد في التقويم.']),
        'contracts': ('تحتفظ صفحة «العقود» بما تدفعه بانتظام، وحتى متى، وهل ألغيته، إضافة إلى الأوراق التي تنتهي '
                      'صلاحيتها والضمانات.',
                      ['افتح المزيد ← العقود. في الأعلى ترى كم تكلّفك عقودك السارية في الشهر وفي السنة.',
                       'اضغط + ثم «إدخال يدوي» لإضافة عقد نادٍ رياضي أو إنترنت أو جوال أو بث أو طاقة أو تأمين أو صندوق صحي: '
                       'السعر وكم مرة تدفع، والبداية، ومتى تنتهي المدة الحالية، وبكم شهراً تتجدد، ومدة الإشعار، كلها '
                       'كما هي مكتوبة في عقدك.',
                       'أو اضغط + ثم «مسح» واختر صورة أو ملف PDF للعقد. يملأ الذكاء الاصطناعي ما يجده في الصفحة فقط؛ راجع '
                       'كل حقل قبل الحفظ. ولا يُحفظ الملف.',
                       'يحسب يُسري آخر يوم للإلغاء من تواريخك أنت: نهاية المدة ناقص مدة الإشعار. وإذا كان شيء ناقصاً '
                       'فيطلب منك إضافته بدلاً من التخمين. ويمكنك كتابة آخر يوم بنفسك أيضاً.',
                       'لا يعرف يُسري أي قواعد قانونية ولا يقدّم نصائح: فلا يقول هل تلغي أو كيف، ولا يكتب رسائل. فلكل '
                       'مزوّد طريقته، بالهاتف أو البريد الإلكتروني أو البريد العادي أو عبر الإنترنت.',
                       'خلال 30 يوماً من آخر يوم، يظهر باللون الأحمر، في الرئيسية وفي تقويم هاتفك إن كنت مشتركاً '
                       'فيه.',
                       'على العقد، «السعر» يحفظ سعراً جديداً من تاريخ معيّن؛ وتبقى القديمة في سجله. و«ملغى» يسجّل '
                       'اليوم والطريقة وتاريخ الانتهاء وهل أكّد المزوّد ذلك. و«تعديل» يغيّر ما حفظته، في العقود والأوراق والضمانات على السواء. و«المزيد» ينهيه أو يحذفه.',
                       'تُضاف الأوراق (بطاقة الهوية، جواز السفر، رخصة القيادة، تصريح الإقامة، فحص السيارة) '
                       'بـ«إدخال يدوي»، مع تاريخ انتهائها وقبل كم شهراً تريد تذكيراً.',
                       'يبدأ الضمان من إيصال: افتح «المشتريات»، ثم افتح الإيصال، واضغط «الاحتفاظ للضمان» واختر '
                       'السطر. يُملأ تاريخ انتهائه بعد سنتين من تاريخ الإيصال، ويمكن تغييره.',
                       '«التكاليف السنوية» في الأعلى تعرض كم كلّف كل عقد في سنة، مع ملف CSV لأوراقك الخاصة. وتعرض «الإحصائيات» تكاليف '
                       'العقود بمعزل عن التسوق، فلا يُحسب شيء مرتين.',
                       'اسألني، مثلاً: ما العقود التي لدينا؟ أو: متى أستطيع إلغاء النادي؟ أجيب مما حفظته، ولا أقدّم '
                       'أبداً نصيحة قانونية.',
                       'لا يرى الأطفال العقود ولا الأوراق ولا الأسعار أبداً.']),
        'routines': ('تتابع «الروتينات» ما تفعله بانتظام، مثل الرياضة أو القراءة.',
                     ['افتح المزيد ← الروتينات، واضغط + واختر «روتين خاص بك». «كل الأيام» يختار الأسبوع كله دفعة واحدة. وفي '
                      'الرئيسية، «إنجازات صغيرة» تعرض نجوم كل طفل ومدى قربه من المكافأة التالية، فقط للأطفال الذين '
                      'لهم روتين يكسب نجوماً.',
                      'أعطه اسماً واختر الأيام. الأسابيع والوقت والمدة اختيارية.',
                      'أحد روتينات يُسري يبدأ بنجمة واحدة لكل علامة، والروتين الذي تصنعه بنفسك بصفر. غيّر «نجوم كل '
                      'علامة» في الروتين؛ والصفر يعني بلا نجوم. ويُحتسب الرقم الجديد للعلامات التي لم توضع بعد؛ أما '
                      'العلامات الموضوعة فتحتفظ بنجومها.',
                      'إذا كان يحدث عدة مرات في اليوم فاضغط «إضافة وقت» لكل مرة.',
                      'يظهر روتين الطفل في رئيسية كل والد، ويستطيع أي منهما وضع علامة عليه.',
                      'كل نشاط مصوَّر، بما فيه التنظيف والاستحمام والاستيقاظ، متاح لكل شخص، دون ترشيح بالعمر؛ '
                      'ويستطيع البالغون أيضاً اختيار أنشطة منزلية عامة لأي حساب. افتح بطاقة «روتينات» شخص لاختيار '
                      'رسوم خضراء أو وردية أو زرقاء بأزرار الأيقونات الدائرية الصغيرة بجانب إجراءات الروتين، وإدارة '
                      'روتيناته ورؤية مكافآت الطفل. واختيار الرسوم مستقل عن الجنس وأيقونة الحساب ولون التقويم.',
                      'في الرئيسية بطاقة «روتينات» اختيارية واحدة بأعمدة قابلة للتمرير للأشخاص المختارين الذين لديهم '
                      'شيء مستحق في ذلك اليوم. وتظهر الروتينات الأخرى افتراضياً. اضغط أيقونة الشمس بجانب أيقونات '
                      'الحسابات لإضافة روتينات يُسري؛ واضغطها مرة أخرى لإخفائها. لا توجد قائمة منسدلة. وتتمرر البطاقة '
                      'جانبياً عندما لا تتسع الأعمدة؛ وتتمرر قائمة كل شخص عمودياً بمفردها. اضغط بلاطة لتعليمها '
                      'منجزة؛ فتُظلَّل وتعرض «تم» دون خانة اختيار. وزر صغير يفتح البطاقة بملء الشاشة.',
                      'في الرئيسية اختر أيقونة شخص أو أكثر. وتظهر الروتينات الأخرى افتراضياً؛ اضغط أيقونة الشمس '
                      'لإضافة روتينات يُسري، واضغطها مرة أخرى لإخفائها. وفي صفحة «الروتينات» ابحث على اليسار واختر '
                      'شخصاً بالأيقونات على اليمين؛ وأيقونة الشمس تضيف روتينات يُسري إلى الروتينات المخصصة والأخرى '
                      'الظاهرة دائماً. '
                      "ويأتي اليوم الحالي أولاً في تلك الصفحة. اسحب عنصراً من نقاطه الست لترتيب اليوم، أو انقله من نقاطه الثلاث؛ وهذا الترتيب"
                      ' نفسه على كل جهاز. وفي تفاصيل الشخص مفتاح واحد «روتينات '
                      'يُسري»، لا زر «أخرى» منفصل. والترتيب الذي تضعه هناك يُحفظ للعائلة كلها: نفسه على كل جهاز وفي '
                      'بطاقة الروتينات في الرئيسية. اضغط بطاقة روتين لتعديله؛ وعلامة + تضيف روتيناً. وفي بطاقة '
                      'الروتينات في الرئيسية تتقاسم الأعمدة عرض البطاقة بالتساوي؛ وإذا لم تتسع تنكمش بالتساوي لكن '
                      'ليس دون أطول كلمة أو صورة فيها، وعندها فقط تتمرر البطاقة جانبياً. و«المتأخرة» في الرئيسية '
                      'فيها أيقونات الأشخاص نفسها، للأشخاص الذين لديهم شيء متأخر فقط. وللروتين الذي تصنعه بنفسك صورة '
                      'خاصة به: ملف PNG حتى 10 ميغابايت، يُختار تحت الاسم؛ والصورة الأكبر تُصغَّر لتناسب 312 × 312 '
                      'بكسل مع الحفاظ على شكلها (وتحتفظ روتينات يُسري بصورها). وتُحفظ مع بيانات العائلة، فتنتقل مع كل '
                      'نسخة احتياطية. «روتينات العائلة» (خلف علامة +) تحتفظ بروتين مرة واحدة باسمه '
                      'ونجومه وصورته: اخترْه من القائمة، وفوقها مربع بحث، وأضفه لأي شخص. وتُخزَّن الصورة مرة واحدة، '
                      'لا مرة لكل شخص؛ وعلامة ✕ تزيله من القائمة، ويحتفظ به كل من لديه. والقلم (للبالغين فقط) يغيّر '
                      'اسمه أو نجومه أو صورته لكل من لديه دفعة واحدة: وتبقى أيامهم وأوقاتهم وترتيبهم، ولا يحتاج أحد '
                      'إلى إضافته من جديد. ومن أعاد تسمية نسخته أو أعطاها نجوماً أخرى يحتفظ باختياره. والنجوم '
                      'المكتسبة تبقى. '
                      "روتينك الخاص و«روتينات يُسري» و«روتينات العائلة» كلها خلف علامة +. وفي أسفل صفحة الروتينات يُفتح"
                      ' «إدارة الروتينات حسب الشخص» و«النجوم والمكافآت» بسهمهما ويبقيان كما تركتهما '
                      'عند تبديل الصفحات. ويبقى البحث فوق «تحديد» و«تعديل» وعناصر تحكم روتينات يُسري. اسأل يُسري: '
                      '«ماذا ضبطت لكل يوم؟» ليسرد كل روتين مضبوط لكل الأيام.',
                      'النجوم: كل علامة على روتين طفل تكسبه نجوماً بحسب «نجوم كل علامة» (روتين يُسري يبدأ بنجمة '
                      'واحدة، والروتين الذي تصنعه بنفسك بلا نجوم)؛ وسحب علامة يسحب نجومها. تُحتسب النجوم من يوم '
                      'ظهورها، لا للعلامات الأقدم. وبطاقة نجوم كل طفل في أسفل الروتينات تحت «النجوم والمكافآت» وفي الرئيسية. اضغطها لضبط '
                      'المكافآت، مثل السينما = 20 نجمة؛ وتُعرض المكافآت في جدول (المكافأة، النجوم المطلوبة، '
                      'الاحتفال)؛ ويضغط البالغ «تعديل» لتغيير اسم أي منها أو نجومها أو احتفالها، ثم «حفظ» مرة واحدة، '
                      'وتزيل ✕ في الصف تلك المكافأة. والمكافآت التي مُنحت تحتفظ باسمها ونجومها في السجل. اضغط '
                      '«مُنحت» عندما يحصل الطفل عليها: فتُخصم نجومها. ولكل مكافأة «احتفال» (نجوم، ألعاب نارية، '
                      'بالونات، قصاصات ملونة، قلوب، ثلج، فقاعات، بتلات أو بريق): وعندما تكسب علامة نجوماً، تشغّل كل '
                      'علامة احتفال أكبر مكافأة وصلت إليها نجوم الطفل للتو من جديد، محسوباً بخطوات تلك المكافأة. فمع '
                      'مكافآت عند 1 و2 و5 نجوم، تشغّل العلامات 1، 2، 1، 2، 5، 2 وهكذا: 4 نجوم خطوتان من 2، والنجمة '
                      'الخامسة هي أول مرة يُبلغ فيها 5. والعلامة التي لا تبلغ مكافأة تعرض النجوم العادية. وإذا ضُبط '
                      'الهاتف على تقليل الحركة فلا يُشغَّل احتفال. ولا يرى الطفل إلا نجومه ولا يستطيع تغيير النجوم '
                      'أو المكافآت. والبالغون وحدهم يضبطون النجوم والمكافآت. وتحتفظ كل علامة مكتملة بطفلها الأصلي '
                      'واسم روتينها ونجومها عند تغيّر الروتين. و«تراجع» يزيل ذلك المنح الأصلي، واستعادة العلامة '
                      'تعيده. وإذا تُرجع علامة بعد منح مكافأة تعرض البطاقة 0، وتسدّ النجوم الجديدة الفرق أولاً قبل '
                      'أن يمكن منح مكافأة أخرى.',
                      'صورة خاصة بك: يزيل يُسري منها خلفية فاتحة عادية، فتستقر على البطاقة بدل أن تظهر كمربع أبيض. '
                      'أما الأبيض داخل الرسمة، مثل ملاءة سرير أو حوض، فيبقى. والصور المحفوظة قبل إضافة هذا نُظّفت '
                      'مرة واحدة، عند أول تشغيل بعد التحديث.',
                      'ضع العلامة في تبويب الرئيسية كل يوم تفعله. نسيت؟ اختر التاريخ في صفحة الروتينات.',
                      'تعرض «الروتينات» تقدمك بحسب الشهر، أو اسألني، مثلاً: كيف كان تقدمي في النادي الأسبوع الماضي؟',
                      'لتبقيها قريبة، أضف «الروتينات» إلى الشريط من المزيد ← الإعدادات ← شريط القائمة.',
                      'تُحفظ روتيناتك أيضاً في ملف يمكنك تنزيله من المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي.',
                      "علامة بلا نجوم؟ يوضّح نموذج الروتين وصفحة شهره السبب: إما أنه للجميع، أو أن تاريخ ميلاد "
                      "الشخص غير محفوظ أو أنه مشرف، أو أن الروتين يمنح 0 نجمة."]),
        'receipts': ('الإيصالات تملأ مخزونك وإنفاقك.',
                     ['لا يمكن تغيير سطر إيصال محفوظ أبداً: يرفض يُسري تعديله أو حذفه، فيطابق إنفاقك وإحصاءاتك دائماً '
                      'الإيصالات التي حفظتها. وتُصحَّح الأخطاء بفتح الإيصال من المزيد ← المشتريات وحفظه من جديد؛ '
                      'فيُبطَل القديم ويُحتفظ به، ويُحتسب الجديد. ولهذا أيضاً يحتفظ السطر القديم بكلمة الفئة التي '
                      'حُفظ بها، حتى بعد ترجمة تلك الفئة.',
                      'في الرئيسية، بطاقة الإيصال فيها «تصوير» (صوّر إيصالاً) و«رفع» (اختر صورة أو ملف PDF) جنباً '
                      'إلى جنب؛ ويحرّك القلمُ البطاقةَ أو يخفيها كبطاقة واحدة.',
                      'انتظر أثناء القراءة. تذكر الشاشة كم تستغرق تقريباً على الحاسوب الذي يقرأ، بحسب المدة التي '
                      'استغرقتها إيصالاتك الأخيرة هناك، وإذا لم يجب خادم الذكاء الاصطناعي فتذكر أن هذا الحاسوب يقرؤه '
                      'بدلاً منه، وببطء أكبر. وإذا فشلت القراءة يبقى السبب على الشاشة مع صورتك: اضغط «حاول مجدداً». '
                      'ويقرأ الذكاء الاصطناعي شيئاً واحداً في كل مرة، فبينما تُقرأ صورة هاتف آخر تقول شاشتك «بانتظار '
                      'مهمة أخرى».',
                      'قارن الأسطر بالإيصال. اضغط على سطر لفتحه وتصحيحه. والسطر المعلَّم مشكوك فيه أو ينقصه شيء. ثم اضغط «حفظ».',
                      'لكل سطر خانتا اسم: «المنتج» بلغة الإيصال (الألمانية لبيت في ألمانيا)، أياً كانت اللغة التي '
                      'تستخدم بها يُسري، لتصحح قراءة خاطئة مقابل الورقة، و«المنتج» باللغة الأخرى. غيّر إحداهما '
                      'فتتبعها الأخرى بعد لحظة؛ وبعد أن تكتب أنت في خانة لا تغيّرها الأخرى بعد ذلك. أفرغ خانة فتُملأ '
                      'من جديد من الأخرى. وقد تكون الترجمات خاطئة، لذا تبقى الخانتان قابلتين للتحرير، ويحفظ «حفظ» '
                      'كلتيهما كما تركتهما. وفوقهما يعرض «على الإيصال» السطر كما قرأه الذكاء الاصطناعي من الورقة. '
                      'يطابق يُسري الإيصال التالي به، وتتعلم منه بيانات التدريب، لذلك ينبغي أن يطابق الورقة حرفاً '
                      'بحرف، بما فيه الكلمات المختصرة. وإذا أخطأ الذكاء الاصطناعي في قراءته (Sehrkiye بدل Sehriye) '
                      'فاضغط القلم واكتبه كما هو مطبوع؛ وتشرح ⓘ بجانبه ذلك. وتُحفظ القراءة الخاطئة أيضاً، فيجد الخطأ '
                      'نفسه المنتج مع ذلك.',
                      '«كم العدد» هو عدد الأصناف، و«السعر الإجمالي» هو ما دفعته عن كلها، وتُخصم القسائم من الأصناف '
                      'التي تخصها. والخصم الذي لم يجده المسح تضيفه بنفسك: اضغط «خصم» تحت الأسطر، واكتب نسبة أو مبلغاً، واختر كل الأصناف أو بعضها. '
                      'يوزّعه يُسري حسب السعر بدقة السنت، ويعرض الأسعار الجديدة قبل أن تضغط «إضافة»، ولا يضيف خصماً من تلقاء نفسه أبداً. '
                      'ولا خصم على عربون القناني. اضغط سطر «خصم» لتغييره أو إزالته.',
                      'لا تُملأ الباركودات إلا إذا طبعها الإيصال على نصف أسطره على الأقل.',
                      'العدد المكتوب في سطر وحده، مثل 2 x 0,39 فوق صنف أو تحته، لا يُستخدم إلا إذا طابق سعر ذلك '
                      'السطر.',
                      'إذا لم يطابق مجموع الأسطر الإجمالي، ينظر يُسري نظرة ثانية إلى صورة أوضح، تجد الأسطر الصغيرة '
                      'والأسطر المطبوعة متقاربة. ولا يُعتمد ذلك إلا إذا طابق بعدها تماماً.',
                      'الفواكه والخضار المباعة بالوزن: الوزن مثل 0,610 kg * 3,99 €/kg تحت الصنف أو بجانبه يُملأ على '
                      'أنه «مباع بالوزن، 0.61 كغ» فقط إذا كان الوزن × سعر الكيلو يساوي سعر السطر. وإلا يكتب السطر '
                      '«قطعة واحدة»، فراجع الأصناف الموزونة.',
                      '«محفوظ بالفعل باسم» يسرد منتجات باسم قريب جداً. اضغط على واحد إذا كان المنتج نفسه، حتى لا '
                      'يُحفظ مرتين.',
                      'عند كتابة متجر أو عنوان تُعرض متاجر من إيصالات محفوظة مع عناوينها. وضغطة واحدة تملأهما معاً.',
                      'الأسطر التي فيها Pfand أو Leergut تحصل على فئة «عربون القناني». لا تدخل المخزون ولا قائمة '
                      'التسوق أبداً، وتُستبعد من الإنفاق افتراضياً. ويغيّر المزيد ← الإعدادات ← عربون القناني الكلمات '
                      'وهل تُحتسب.',
                      'تُصحَّح الأخطاء لاحقاً من المزيد ← المشتريات. وتعرض «تصفيته» الأصناف أو الإيصالات كاملة (عرض، '
                      'إيصالات: سطر لكل إيصال مع مجموعه)، وفقط مع إيصال أو بدونه، وبحسب الشهر أو المتجر أو الفئة أو '
                      'من أضافها.',
                      'مع HTTPS، شارك صورة إيصال أو ملف PDF من تطبيق آخر إلى يُسري: فيسأل هل هو إيصال أم خطة.']),
        'stock': ('يعرض تبويب «المخزون» ما لديك. لا يرى الأطفال أسعاراً ولا تقديرات في المخزون أو البحث عن المنتجات '
                  'أو التسوق. وإضافاتهم إلى المخزون ليس لها سعر مُدخَل؛ والبالغون وحدهم يصححون سجلات الإضافة '
                  'السابقة.',
                  ['اضغط − عندما تستخدم واحداً، و+ فقط لتصحيح عدّ خاطئ.',
                   'يعرض كل صنف عدده مع وحدة قصيرة (6 قطع، 1 عبوة، 1.25 كغ)، وتعرض العبوة ما بداخلها. وعند إضافة صنف '
                   'أو تغييره، «يُباع كـ» يبيّن كيف يبيعه المتجر: قطعاً مفردة، أو عبوات (كيس، علبة، قنينة)، أو '
                   'بالوزن أو بالحجم؛ والعبوة تحتاج أيضاً إلى ما في الواحدة، مثل 5 قطع. و«السعر لكل …» و«السعر '
                   'الإجمالي» يملأ كل منهما الآخر. '
                   "والضغط على اسم الصنف يغيّره. و«مرمي» خلف نقاطه الثلاث لما فسد: يسأل كم، ويحسبه هدراً لا مستهلكاً."
                   ' وتظهر الكميات بمنزلتين عشريتين على الأكثر، وتُختار الوحدات من '
                   'قائمة: قطع أو غ أو كغ أو مل أو سل أو ل. وتقبل الأسعار والكميات النقطة علامة عشرية؛ والفاصلة '
                   'المكتوبة تتحول إلى نقطة.',
                   'أضف صنفاً واحداً بـ«مسح» أو «صورة»، أو يدوياً بعلامة + المستديرة بجانب البحث. ولتسوق كامل صوّر الإيصال في الرئيسية.',
                   'الباركود الممسوح الموجود في بيانات السوق لديك يملأ الاسم والعلامة التجارية وحجم العبوة، والاسم '
                   'في خانة لغته، ويعرض أسعار الأسواق كرقائق صغيرة تحت خانات السعر: اضغط واحدة لاستخدامها. ولا يُملأ '
                   'شيء من تلقاء نفسه.',
                   'مربع البحث يجد صنفاً بالاسم أو العلامة التجارية أو الباركود أو الفئة. وزر «تصفية» يضم كل خيار '
                   'يضيّق القائمة ويرتبها، نفسه في كل قائمة؛ وضغطة بجانبه تغلقه. و«تحديد» يتيح إجراءً واحداً لعدة '
                   'أصناف.',
                   'ممارسة جيدة للأسماء: سمِّ المنتج بما كنت ستكتبه في قائمة تسوق، مثل Milch 1,5%، لا بما في الإيصال '
                   'BIO VOLLM 1,5% 1L، فيحتفظ به يُسري على حدة. وأبقِ منتجاً واحداً لكل شيء تشتريه، أياً كان المتجر '
                   'أو العلامة، ليراه المخزون وقائمة التسوق والإحصائيات ومقارنات الأسعار شيئاً واحداً. وأنشئ اثنين '
                   'فقط عندما يهمك الفرق، مثل حليب 1,5% و3,5%.',
                   'الباركودات: كثيراً ما يكون للمنتج نفسه من متجر آخر باركود آخر. اختر منتجك مرة واحدة، ومن ثم يجده '
                   'المسح أو سطر الإيصال الذي فيه ذلك الباركود أيضاً. وتحتفظ كل عملية شراء بالباركود الذي اشتريت به.',
                   'علامة ⓘ في الشريط العلوي تشرح الصفحة وأزرارها، مع هذه النصائح للأسماء.']),
        'shopping': ('يحتفظ تبويب «التسوق» بقائمة واحدة للعائلة.',
                     ['اضغط علامة + بجانب مربع البحث لإضافة صنف: وأثناء الكتابة تُعرض منتجات محفوظة. أو اضغط «املأ '
                      'قائمتي». ومربع البحث يجد سطراً في القائمة.',
                      'الأصناف المعلَّمة «احتفظ دائماً» تدخل القائمة عندما توشك على النفاد.',
                      'افتح صنفاً في المخزون لضبط هذا، وحدّد أيام تسوقك، يوماً أو أكثر، من المزيد ← الإعدادات ← أيام التسوق'
                      '. والاحتياطي هناك يضيف ما يكفي لوقت أطول قليلاً، تحسباً لعدم قدرتك على الذهاب في اليوم. '
                      'أو اختر «مدى الثقة بأنه يكفي»: فيحصل كل منتج على ما يكفي حتى الرحلة التالية 9 مرات من 10، من '
                      'عاداته الخاصة.',
                      'الناقص والزائد يغيّران العدد. والدائرة تضع العلامة. والضغط على الاسم يفتح المنتج، حيث يمكنك تغيير متى يدخل القائمة.',
                      '«نسخ القائمة» يأخذ القائمة معك إلى المتجر: يفتح نافذة المشاركة في الهاتف إن كانت متوفرة، وإلا ينسخها لملاحظاتك. والسطر المحذوف بالخطأ يعود بـ«تراجع» في الرسالة أسفل الشاشة.',
                      'مع HTTPS (المزيد ← الإعدادات ← أين تعيش بياناتك) يفتح يُسري بسرعة: يحتفظ الهاتف بملفات يُسري نفسها، وتُجلب '
                      'النسخة الجديدة في الخلفية وتُستخدم في المرة التالية. وتعرض «المزيد ← الإعدادات ← حول يُسري» النسخة التي يشغّلها '
                      'هذا الجهاز، و«التحديث الآن» عندما يكون لدى الحاسوب نسخة أحدث. ويحتفظ الهاتف أيضاً بآخر قائمة '
                      'للمتجر دون اتصال. وتنتظر العلامات على الهاتف وتُرسل عندما يصل إلى يُسري من جديد، كل واحدة مرة '
                      'واحدة.',
                      'خارج البيت لا تعمل إلا قائمة التسوق، وتكون التبويبات الأخرى رمادية حتى يصل الهاتف إلى يُسري من '
                      'جديد. وعندما يُفتح يُسري ولا يجيب البيت فوراً يقول «جارٍ البحث عن يُسري في البيت» ويسأل من جديد '
                      'لبضع ثوانٍ قبل عرض القائمة المحفوظة؛ وإذا أجاب البيت خلال الدقيقة التالية وأنت ما زلت على تلك '
                      'القائمة، تُفتح الرئيسية من تلقاء نفسها. والقائمة المحفوظة هي من آخر مرة فتح فيها الهاتف '
                      'القائمة في البيت، لذا افتحها مرة قبل أن تخرج؛ ولترى ما يضيفه الآخرون أثناء غيابك فعّل «الوصول '
                      'عن بُعد (Tailscale)» من «الميزات المتصلة».',
                      'يعرض كل صنف سوقه: حيث تشتريه أكثر، محسوباً من إيصالاتك، أو السوق الذي اخترته في القائمة '
                      'الصغيرة على الصنف («أخرى» تضيف اسماً جديداً). ويتذكر يُسري اختيارك لذلك المنتج. وتُجمَّع '
                      'القائمة بحسب السوق، و«تصفية» بجانب البحث تعرض سوقاً واحداً في كل مرة، مع الأصناف التي لا سوق '
                      'لها بعد، لتنهي متجراً قبل التالي. و«الكل» يعرض كل شيء.']),
        'calendar': ('يضم تبويب «التقويم» المواعيد والمهام.',
                     ['في أعلى الرئيسية، «التالي» يعرض أقرب موعد محدد الوقت بتوقيت منطقة البيت، للجميع أو للشخص '
                      'المحدد على هذا الجهاز. ويتحدّث كل دقيقة ما دامت الرئيسية مفتوحة. ولا تُعطى أحداث اليوم كله '
                      'وقتاً مختلقاً. وإذا كان التقويم غير متاح فتقول الرئيسية ذلك؛ وإذا لم يكن هناك موعد محدد الوقت '
                      'فتقول ذلك بوضوح.',
                      'في الرئيسية والتقويم، '
                      "اضغط + لتضيف شيئاً في التاريخ المحدد، ثم اختر «موعد» أو «مهمة» في أعلى النموذج؛ ويبقى ما كتبته عند التبديل. وتأتي النهاية بعد البداية بساعة إلى أن تحددها بنفسك. واضغط موعداً لقراءة تفاصيله أو لتعديله أو حذفه، بعد تأكيد."
                      ' و«حفظ» يبيّن أنه يعمل، ويمنع إرسالاً ثانياً، '
                      'ويُبقي النموذج إذا فشل الحفظ.',
                      '«اليوم» يعرض عموداً لكل حساب في العائلة. و«الأسبوع» يعرض سبعة أعمدة أيام بدلاً من جدول '
                      'بالساعات، ووقت كل عنصر تحت عنوانه؛ و«الشهر» يعرض شبكة التقويم. وأزرار «الجميع»/الشخص '
                      'المتساوية الحجم تتسع في سطر واحد وتحدد المدخلات المعروضة. '
                      "و«السابق» و«التالي» تنتقلان خلال الفترة المحددة، والضغط على التاريخ يأخذك مباشرة إلى أي يوم، ويظهر «اليوم» عندما لا يكون اليوم الحالي ظاهراً."
                      ' وفي «الأسبوع» أو «الشهر» اختر «تقويم بملء الشاشة» لتوسيع الشبكة، أو اضغط '
                      'مدخلاً لفتحه. و«إنجازات صغيرة» تعرض تقدم مكافآت الأطفال المؤهلين، وعنوانها يفتح «الروتينات».',
                      'اختر في النموذج لمن هو والأولوية: للجميع، أو لشخص أو أكثر، مثل الوالدين معاً لموعد طفل، فلا '
                      'يراه الطفل.',
                      'قد يكون للمهمة وقت اختياري. وتظهر المهام ذات الوقت بترتيب الوقت؛ وتتبعها المهام بلا وقت. '
                      'وتبقى المهام قابلة لوضع العلامة في «اليوم» و«الأسبوع» وتستخدم ألوان الحسابات نفسها للمواعيد. '
                      'وتمرّر داخل عمود مزدحم لترى مدخلات أكثر بينما يبقى عنوانه ظاهراً.',
                      'تحتاج المهمة المتكررة إلى تاريخ استحقاق. وعند إنجازها تنتقل إلى تاريخها التالي؛ وتظهر '
                      'تواريخها اللاحقة بعلامة تكرار متقطعة ويمكن وضع علامة عليها عند حلول موعدها.',
                      'اضغط علامة الصح الدائرية على مهمة عند انتهائها. وتبقى المهام المتأخرة في الرئيسية حتى ذلك '
                      'الحين. وتبقى المهمة المنجزة في يومها باهتة، مع من وضع العلامة ومتى. وضعت العلامة بالخطأ؟ '
                      "اضغط علامتها مرة أخرى، أو «تراجع» في الملاحظة التي تظهر في الأسفل، فتعود مفتوحة. و«حذف» خلف النقاط الثلاث بجانبها يحذف المهمة نهائياً.",
                      'الخانة التي لا وقت فيها تقول «بدون وقت»؛ اضغط عليها لتختاره على الساعة. '
                      '«تنبيه الهاتف» في النموذج يختار متى يرنّ الهاتف لتلك المدخلة: لموعد له وقت، عند بدايته أو '
                      'قبله بـ 15 دقيقة أو ساعة أو يوم؛ ولليوم كله أو لمهمة، في صباح ذلك اليوم أو مساء اليوم السابق '
                      'أو قبل يومين؛ و«وقت خاص» يختار اليوم (حتى 7 أيام قبله) وساعة الوقت، مثل قبل يومين في الساعة '
                      '20:00. و«بدون تنبيه» يُبقيه صامتاً. والمعتاد ساعة قبل الوقت والساعة 18:00 مساء اليوم السابق '
                      'لليوم كله، ما لم يُلغَ تحديد «التنبيهات» عند إنشاء رابط التقويم. ويرنّ في تطبيق التقويم الخاص '
                      'بالهاتف، على الهواتف التي أُضيف إليها تقويم يُسري (التقويم ← تقويم يُسري على هاتفي)، ومع تفعيل '
                      'الإشعارات الفورية، كإشعار على الهواتف التي اختارت «تنبيهات المهام» أو «المواعيد». والهاتف '
                      'الذي ليس فيه أي منهما لا يرنّ أبداً.',
                      '«تصفية» ترتب القوائم بحسب التاريخ أو الأولوية أو الشخص، وتعرض مدخلات شخص واحد.',
                      'اكتب في مربع البحث لتجد مدخلة بعنوانها أو شخصها أو مكانها أو ملاحظتها، من أي تاريخ. واسم فرد من العائلة يجد أيضاً ما هو للعائلة كلها. وتعرض النتائج ما هو قادم وما لا تاريخ له وما كان أقدم، بما فيه المهام المنجزة، باهتة، في يومها. وامسح المربع لترى التقويم من جديد.']),
        'medicines': ('الأدوية مخزون من فئة «أدوية».',
                      ['أضف دواءً بـ«مسح» أو «صورة» أو «إضافة» في تبويب المخزون، أو من إيصال. وتاريخ الانتهاء مطلوب.',
                       'تنبّهك التذكيرات في الرئيسية متى تنتهي صلاحية واحد.',
                       'لا أقدّم نصائح عن الجرعات أو أي دواء تتناول.']),
        'reminders': ('تظهر التذكيرات في تبويب الرئيسية.',
                      ['المنتجات التي لها تاريخ انتهاء يُذكَّر بها ما دام منها شيء متبقٍّ.',
                       '«المزيد ← المنتجات» يسرد كل منتج حُفظ يوماً؛ وتعرض «تصفيته» «في المخزون» أو «انتهى» أو «بدون '
                       'باركود»، وفئة.',
                       'للتذكير زر واحد: «مستهلك»، أو «مرمي» إذا انتهت الصلاحية. والنقاط الثلاث بجانبه فيها الباقي، ومنه «لاحقاً» و«إلغاء».',
                       'يغيّر المشرف مدى التحذير المبكر من المزيد ← الإعدادات ← الإشعارات.',
                       'عندما يكون يُسري مغلقاً، يذكّرك تقويم الهاتف نفسه عبر رابط تقويمه (التقويم ← تقويم يُسري على '
                       'هاتفي). وفي كل مدخلة هناك رابط «افتح في يُسري» لوضع العلامة بضغطة واحدة. ومع HTTPS يستطيع '
                       'المشرف أيضاً تفعيل الإشعارات الفورية من المزيد ← الإعدادات ← الميزات المتصلة. ثم يختار كل هاتف من المزيد ← الإعدادات ← الإشعارات تحت «ما يرسل إشعاراً»'
                       ': قائمة اليوم، وتنبيهات المهام، والمواعيد، والحاويات، واحداً منها '
                       'على الأقل؛ وترنّ المهام والمواعيد والحاويات في وقت تنبيه كل منها. ومع رابط التقويم أيضاً '
                       'ستسمع بها مرتين، فأبقِ أحدهما متوقفاً.']),
        'statistics': ('تعرض «الإحصائيات» الإنفاق والأسعار والهدر والروتينات والمهام، لأي تواريخ تختارها.',
                       ['افتح المزيد ← الإحصائيات. تختار القائمة في الأعلى قسماً؛ و«تصفية» بجانبها تعرض فقط ما يغيّر '
                        'ذلك القسم: الفترة (أو تواريخك بـ«اختيار تواريخ»)، أو المتجر، أو الفئة، أو الشخص.',
                        '«نظرة عامة» تعرض الأرقام الرئيسية، لكل منها تغيّره عن الفترة السابقة، وما يلفت النظر. اضغط '
                        'رقماً لترى ما يحصيه: «المشتريات» يفتح لكل صنف أو لكل إيصال بالفترة والتصفية نفسهما.',
                        'ما يلفت النظر يُحسب بالكود، دون ذكاء اصطناعي: قفزة سعر مقابل 5 أسعار سابقة أو أكثر في '
                        'المتجر نفسه، وإيصال قد يكون ممسوحاً مرتين، ومنتج كثيراً ما يُرمى، مع اقتراح عبوة أصغر. '
                        'وتظهر الجديدة في الرئيسية لأسبوعين؛ و✕ تخفي واحدة. والمنتج الممسوح الذي بقي عدداً معروفاً '
                        'من الأيام 3 مرات يُملأ تاريخ صلاحيته الأفضل، للمراجعة.',
                        '«استكشاف»: اختر ما تعرضه وكيف تجمّعه، مثل التوفير حسب المتجر أو الإنفاق حسب الأسبوع.',
                        'اضغط سطراً لتنظر داخله. و«تنزيل هذا العرض» يعطيك الأرقام نفسها كملف CSV.',
                        '«الأسعار» و«الاستهلاك والهدر» و«الروتينات والمهام» هي الأقسام الأخرى.',
                        'الروتينات والمهام: ابحث عن الروتينات بالاسم فوق القائمة. و«تصفية» تضيف الشخص (كل العائلة)، '
                        'والأنواع (روتينات يُسري أو أخرى)، والتكرار (كل يوم، بعض الأيام، أو ليس كل أسبوع)، والنجوم '
                        '(مع أو بدون)، والترتيب (الاسم، الأكثر إنجازاً، الأقل إنجازاً).',
                        'ويمكنك أيضاً أن تسألني، مثلاً: كم أنفقنا هذا الشهر؟']),
        'ask': ('أجيب عن أسئلة تخص بيتك وغير ذلك.',
                ['إجابات دقيقة: المخزون وتواريخ الانتهاء والتسوق والإنفاق والمهام والروتينات وجمع الحاويات وفحوص '
                 'الأطفال. «ماذا عندي اليوم؟» يعرض المهام والمواعيد والروتينات والحاويات معاً. وأقول أيضاً أي المهام '
                 'فاتتك، ومن أين تتسوق أكثر، ومتى تسوقت آخر مرة، وماذا عند الأطفال هذا الأسبوع، وما الأهم الآن.',
                 'كيف تُصنع إجاباتي: نموذج الذكاء الاصطناعي على هذا الحاسوب يفهم فقط ما تقصده وأي صفحة يخصها. ثم '
                 'يقرأ الكود بياناتك المحفوظة ويكتب الإجابة، فالتواريخ والمبالغ والأرقام تأتي من التطبيق لا من '
                 'الذكاء الاصطناعي. والأفكار والأسئلة خارج بياناتك وحدها هي التي يكتبها الذكاء الاصطناعي بنفسه، مما '
                 'تعلّمه سابقاً، دون إنترنت، فقد تكون خاطئة وأقول ذلك.',
                 'لا تظهر علامة الصح وعلامة × تحت الإجابة إلا إذا فعّل المشرف «بيانات التدريب» من المزيد ← الإعدادات ← البيانات '
                 'والنسخ الاحتياطي. تقول علامة الصح إنني فهمتك؛ وتتيح لك × اختيار ما قصدته. وهي لا تغيّر شيئاً في '
                 'بياناتك: بل تجمع أمثلة فقط لعائلة تضبط نموذجها بدقة لاحقاً، ولا تجمع أسئلة الأطفال أبداً.',
                 'لماذا ذكاء اصطناعي محلي بلا إنترنت: يقرأ صور الإيصالات ودفاتر الأطفال، ويفهم كلماتك أنت بالألمانية '
                 'أو الإنجليزية. ويبقى كل شيء في البيت: ما تسأل عنه وما تحفظه لا يُرسل إلى أي مكان.',
                 'أفكار من بياناتك، مثل: ماذا أستطيع أن أطبخ بما عندي؟ يُرجى التحقق منها.',
                 'أسئلة «كيف» و«لماذا» عن يُسري نفسه، مثل: كيف أضبط رمز PIN؟ أو لماذا القراءة بطيئة؟ أجيب من هذا '
                 'الدليل فقط، وأعرض فقراته تحت إجابتي لتتحقق منها.',
                 'أسئلة عن يُسري نفسه أجيب عنها فوراً بنص ثابت دون الذكاء الاصطناعي: هل الخادم متصل، وكيف توصل هاتفاً آخر، وكيف يعمل دون خادم، وكيف تغيّر نموذج الذكاء الاصطناعي، وكيف تنتقل إلى الآيفون، ولماذا صفحة ما بطيئة. ويظهر للمشرف زر إلى الصفحة. ولا توجد عندي نشرة للطقس.',
                 'أي شيء آخر يجيب عنه الذكاء الاصطناعي مما هو محفوظ في التطبيق كله، ومن معرفته هو دون إنترنت، فقد '
                 'تكون خاطئة. ولا أجيب عن الأسئلة الطبية. وإن كانت حالة طارئة محتملة، كابتلاع مادة سامة، أقول فوراً أن تطلب المساعدة، حتى والذكاء الاصطناعي متوقف؛ وقد تفوتني حالة، فلا تنتظرني أبداً. وبعدها يبقى تنبيهي بطلب المساعدة ظاهراً حتى تسأل عن شيء آخر.',
                 'تبقى إجابتي في الرئيسية حتى تمسحها، فتستطيع اتباع خطواتها في صفحات أخرى والعودة. وإذا غادرت أثناء '
                 'تفكيري تعرض الرئيسية أنني ما زلت أفكر، ثم الإجابة. والسهم يطويها إلى سطر واحد ويفتحها من جديد، و× '
                 'تمسح السؤال والإجابة، والسؤال الجديد يحل محلهما.',
                 'قل لي أشياء لتغييرها، مثل: نحتاج حليباً وبيضاً، أو: لا تنسَ الحليب. ولا يتغير شيء حتى تضغط «تأكيد».',
                 'اسأل: ماذا تستطيع أن تفعل؟ أو اطلب قائمة بالميزات، فأسرد كل ميزة.',
                 'المتابعات القصيرة تعمل: بعد «ماذا عندنا اليوم؟» اسأل «وغداً؟»، وبعد «متى تُجمع حاوية العضوي؟» اسأل '
                 '«وحاوية الورق؟»، وبعد «هل عندنا حليب؟» اسأل «وزبدة؟». أحتفظ بآخر سؤال لك 10 دقائق، لك أنت فقط على '
                 'هذا الجهاز. وتذكر الإجابة أي سؤال تتابعه؛ و× تنسى. والسؤال الذي يسمّي كل شيء يقف بنفسه كما كان. '
                 'وبعد إجابة من الذكاء الاصطناعي يكمل رد قصير مثل «نعم من فضلك» أو «لا شكراً» من تلك الإجابة. وكذلك '
                 'الرسائل القصيرة المعتمدة على الإجابة السابقة، مثل «لماذا؟» أو «أخبرني أكثر» أو «رتّبها حسب الوقت» '
                 'أو «المتأخرة فقط».',
                 '«المزيد» ثم «الإعدادات» ثم «نموذج الذكاء الاصطناعي» يبيّن أي نموذج يشغّل الذكاء الاصطناعي. ويبدأ البيت الجديد '
                 'بالنموذج الذي يناسب ذاكرة هذا الحاسوب، وتقول الصفحة لماذا وكم يستغرق الإيصال هنا تقريباً. وبدون '
                 'شريحة رسوميات يستغرق الإيصال دقائق، وتقول الصفحة ذلك. وتُبقي أيضاً ذاكرة حرة لبرامج أخرى، 2 '
                 'غيغابايت (1 غيغابايت على حواسيب بذاكرة 8 غيغابايت أو أقل) ما لم تغيّرها: وإذا كان تشغيل الذكاء '
                 'الاصطناعي سيترك أقل من ذلك فلا يبدأ ويقول ذلك. ومدة بقاء النموذج محمّلاً بعد الاستخدام تُضبط هناك '
                 'أيضاً، 10 دقائق على الأقل، فلا يُفرَّغ أبداً في منتصف القراءة.',
                 'أين يعمل الذكاء الاصطناعي: يستطيع المشرف اختيار خادم ذكاء اصطناعي على شبكتك للقيام بعمله، مثل خادم '
                 'أو حاسوب شخصي أو ماك يعمل دائماً. ولا يحتاج إلا إلى Ollama، يستمع على الشبكة، وجدار حمايته لا يسمح '
                 'إلا لهذا الحاسوب. ولا تُقبل إلا عناوين البيت. اكتب عنوانه واضغط «فحص»: يُحفظ عندما يجيب، ويستخدم '
                 'أفضل نموذج مثبّت هناك. وإذا لم يجب لاحقاً فهذا الحاسوب يقرأ بدلاً منه، ببطء أكبر، ويقول ذلك. وتعبر '
                 'الصور حينها شبكة البيت دون تشفير، فاستخدمه على شبكة موثوقة فقط.',
                 '«تجهيز صور الإيصالات»، في صفحة نموذج الذكاء الاصطناعي، فيه خطوات قبل أن يقرأ الذكاء الاصطناعي: '
                 'إيجاد الإيصال، وتعديل استقامته، وتوضيح الطباعة الباهتة، والإيصالات الطويلة على قطع، والقراءة مرتين '
                 'عندما لا يطابق المجموع، فتُعلَّم الحقول المقروءة بشكل مختلف فقط. وكلها متوقفة حتى يُظهر الاختبار '
                 'المعياري أنها تفيد. وعندما لا يطابق المجموع بعد ذلك، يمكنه الانتقال وحده إلى نموذج أكبر يسميه '
                 'المشرف هناك؛ ولا تُحفظ قراءته إلا إذا طابق المجموع، وتقول المراجعة ذلك.',
                 '«ما تعلّمه من إيصالاتك» في المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي ← إعدادات متقدمة. ما زال نموذج '
                 'الذكاء الاصطناعي يقرأ كل صورة إيصال؛ وبعد ذلك مساعدان اختياريان بلا ذكاء اصطناعي ينظران في النص '
                 'المطبوع لكل سطر فقط: مطابق منتجات يقترح أي منتجاتك هو، مع السبب، وفئات متعلَّمة ليُسأل الذكاء '
                 'الاصطناعي أقل. وهما يتعلمان من إيصالات حفظتها. و«اختبار على إيصالاتنا» يقارنهما بالمطابقة الحالية '
                 'على أحدث إيصالاتك؛ ولا تفعّل واحداً إلا عندما يكون أفضل. ويبقى الاقتراح بحاجة إلى تأكيد بضغطة.',
                 '«نموذج آخر»، في صفحة نموذج الذكاء الاصطناعي، يقبل أي اسم نموذج من ollama.com. ينزّله يُسري مع '
                 'تقدّمه ويتحقق من أنه يستطيع قراءة الصور. و«اختبار» يقرأ 5 إيصالات مصطنعة بنموذج، لا إيصالاتك '
                 'أبداً، هنا أو على خادم الذكاء الاصطناعي، ويحتفظ بعدد الأسطر الصحيحة والثواني لكل إيصال. ولا تقترح '
                 'الصفحة نموذجاً مُختبَراً إلا عندما يتفوق على المستخدم في الاختبار نفسه، وأنت تقرر. والنموذج الذي '
                 'رسب في الاختبار لا يُقترح أبداً.',
                 '«إعداد خادم ذكاء اصطناعي»، في صفحة نموذج الذكاء الاصطناعي: اختر macOS أو Linux أو Windows، وثبّت '
                 'Ollama على خادم الذكاء الاصطناعي، ثم الصق السطر الواحد من الصفحة في طرفيته. يجلب السطر سكربت '
                 'الإعداد من يُسري مع عنوان هذا الحاسوب مملوءاً؛ ويسأل قبل كل خطوة (الاستماع على الشبكة، وعدم السماح '
                 'عبر جدار الحماية إلا لهذا الحاسوب، وتنزيل النموذج)، ويعرض عنوان خادم الذكاء الاصطناعي في النهاية. '
                 'ثم اضغط «البحث عن خوادم الذكاء الاصطناعي»، أو اكتب ذلك العنوان واضغط «فحص». وللتراجع اضغط «هذا '
                 'الحاسوب» والصق سطر «أوقفه من جديد» على خادم الذكاء الاصطناعي. والخطوات اليدوية مطوية في الصفحة '
                 'نفسها. ولا يثبّت يُسري شيئاً على حاسوب آخر من تلقاء نفسه.']),
        'settings': ('تحت المزيد، «الإعدادات» قائمة واحدة مرتبة حسب الموضوع: اسمك، وهذا الجهاز، والمنزل، ويُسري. كل إعداد فيها مرة واحدة؛ والمنزل ومعظم ما تحت يُسري للمشرفين فقط.'
                     '',
                     ['تحت المزيد ← الإعدادات ← المظهر واللغة، اختر إحدى سبع لوحات ألوان: عنابي وطيني وزيتوني وغابي وعسلي '
                      'ووردي ورمادي داكن. تعرض كل منها معاينة فاتحة وداكنة. «العائلة» هو المظهر الوحيد؛ وتلوّن '
                      'اللوحةُ الواجهة وتصبغ ورق الشجرة دون تغيير رسمه. و«خشب الورد» أو «الأبيض» يؤثر في اللوحة '
                      'الفاتحة فقط؛ والداكن يستخدم دائماً اللوحة الداكنة للوحة الألوان. اختر الفاتح أو الداكن أو '
                      'مظهر الجهاز، والزخرفة، والحركة، وأحد أحد عشر نمط نص. وفي مجموعات الخيارات القصيرة اختيارات '
                      'مباشرة؛ وتبقى قائمة الخطوط الطويلة قائمة منسدلة. تُختار ألوان لوحة العائلة من قائمة الرئيسية '
                      'وتحدد مدخلات التقويم وتمييز المهام بمعزل عن لوحة الصفحة. ولونك الشخصي خلف أيقونتك في شاشة '
                      'اختيار الحساب. وتُحفظ الاختيارات في ملفك الشخصي وتتبعك إلى كل جهاز تسجل الدخول فيه، ويتقدّم '
                      'تقليل الحركة الذي يطلبه الجهاز. وتنتقل التفضيلات المحفوظة لمظهر «عادي» إلى «العائلة» مع بقاء '
                      'اللوحة وباقي خيارات المظهر. حجم النص: − و+ يغيّران النص بخطوات 5٪ من 90٪ إلى 125٪ بينما تبقى '
                      'البطاقات والحدود والأيقونات بحجمها؛ و«إعادة ضبط النص» تعيد النص وحده إلى 100٪. و«إعادة ضبط '
                      'الكل» يختار العائلة/الجهاز/العنابي/النباتي من جديد. السمة: سبعة مظاهر، كل واحد بضغطة: «الثلج» '
                      '(يوم ثلجي مشرق، وداكن ليلاً، تتساقط رقائقه خلف البطاقات) و«الفوانيس» (لوحة داكنة فيروزية، وفوانيس، وحواف '
                      'ذهبية لامعة)، وخمسة أخرى: المستكشفون، والملعب، وحديقة الربيع، ونادي الملصقات، وغابة الشتاء. '
                      'وللثلج صور روتين منسوجة خاصة به وهو السمة الوحيدة التي لها صورة للاستيقاظ. وتتساقط رقائقه من '
                      'تلقاء نفسها؛ وإذا كان هاتفك أو ماكك مضبوطاً على حركة أقل فإنها تقف ساكنة. وتأتي كل سمة '
                      'بألوانها وصورها وصور روتينها؛ وحيث لا تملك سمة صورة لروتين تظهر الصورة المعتادة، والصور التي '
                      'رفعتها لا تتغير أبداً. '
                      "ولكل سمة نسخة فاتحة وأخرى داكنة، وتتبع الفاتح أو الداكن أو الجهاز كما اخترت. وعندما تكون سمة مفعّلة تكون ألوانها وخلفيتها وزخرفتها ثابتة، فتكون اللوحة والخلفية والزخرفة رمادية؛ ويعمل الفاتح أو الداكن والخط"
                      ' وحجم النص والحركة. '
                      'و«معتاد» يعيد بالضبط ما كان لديك قبل ذلك. وتغيّر السمة المظهر فقط، لا ما يفعله زر. وزر الملف '
                      'الشخصي في الرأس يبدّل المستخدمين.',
                      'ويجد البحث في أعلى الإعدادات أيضاً الإعداد الموجود داخل صفحة ويذكر اسمه. وقبل كم يوماً من '
                      'فحص الطفل يأتي تذكيره موجود في صفحة الأطفال.',
                      'البلد، في المزيد ← الإعدادات ← البلد والعملة (للمشرفين). يتحكم في العملة ولغة قراءة الإيصالات وأي جدول فحوص '
                      'للأطفال يُملأ، لا في لغة التطبيق: فإذا ضُبطت على ألمانيا تُقرأ الإيصالات كإيصالات ألمانية '
                      'باليورو، واليوم أولاً في التواريخ، وتُملأ الأسماء بالإنجليزية أيضاً، ويحصل الأطفال على جدول '
                      'الفحوص الألماني. ويرى الآخرون الدولة تحت المظهر واللغة. و«دولة أخرى» يُبقي الإنجليزية، ويقرأ '
                      'الإيصالات كما هي مطبوعة (الشهر أولاً في التواريخ)، ولا يملأ جدول فحوص، ويتيح لك اختيار العملة '
                      'من القائمة كلها (الين والدينار أيضاً، محفوظة بدقة)؛ وهي تغطي أي دولة ليس لدى يُسري كلمات لها. '
                      'وتحت «اللغة المحلية» تختار اللغة الواحدة غير الإنجليزية التي تأتي بها الأسماء والتذكيرات '
                      'والصفحات (الألمانية أو الفرنسية أو الإسبانية أو العربية)؛ ولا يكون للبيت أكثر من هاتين '
                      'اللغتين.',
                      '«شريط القائمة» يختار التبويبات في أسفل الشاشة. وعلى الحاسوب تعرض القائمة الجانبية الصفحات '
                      'التالية أيضاً، بقدر ما يتسع للنافذة. وفي «ملفي الشخصي» أيضاً «أيقونتك»: حيوان أو رمز بجانب '
                      'اسمك في صفحة تسجيل الدخول، باللون الذي اخترته، يتبعك إلى كل هاتف. ويبدأ يُسري بالعنابي؛ ويأخذ '
                      'الشعار في تبويب المتصفح لونك، وكذلك أيقونة الشاشة الرئيسية عند إضافة يُسري إليها (والأيقونة '
                      'الموجودة بالفعل تحتفظ بلونها: أزلها وأضفها من جديد).',
                      '«الأشخاص» يسرد العائلة. أول بالغ هو المشرف، ولا يغيّر الاسم الكامل أو الكنية لشخص، أو يجعل '
                      'شخصاً آخر مشرفاً، أو يعلّم طفلاً، أو يزيل ملفاً، إلا المشرف. ويستخدم يُسري الكنية في كل مكان. '
                      'والملف المزال يحتفظ بما حفظه ويعود عندما يُضاف الاسم الكامل نفسه.',
                      'في تبويب التقويم «تقويم يُسري على هاتفي»: رابط خاص لكل شخص لتطبيق التقويم في الهاتف نفسه، مع '
                      'تنبيهات، في اتجاه واحد. آيفون: الإعدادات ← التقويم ← الحسابات ← إضافة تقويم مشترَك به. '
                      'أندرويد: تطبيق ICSx⁵. وليس خيار «من عنوان URL» في Google Calendar، فلا يصل إلى بيت.',
                      'اختيار اسمك يسجّل هذا الجهاز باسمك. وفي «ملفي الشخصي» «رمز PIN الخاص بك»: يستطيع أي بالغ '
                      'إضافة 4 إلى 8 أرقام، تُكتب مرتين، مع عين لرؤيتها؛ ثم اختيارك يطلبه مرة على كل هاتف أو متصفح، '
                      'ويبقى مسجّل الدخول 30 يوماً. وقبل عشر دقائق من انتهاء تسجيل الدخول يسأل يُسري هل يحفظ ما لم يُحفظ بعد في الصفحة. وبعد أن يكون لأي شخص PIN، لا يرى الهاتف غير المسجّل الدخول '
                      'شيئاً، ولا يفتح إعدادات الأشخاص والبيانات والنسخ الاحتياطي ونموذج الذكاء الاصطناعي والميزات '
                      'المتصلة وإضافات البيت إلا المشرفون، ولا يرى الأطفال المال أو صفحات الأطفال أبداً، حتى فيما '
                      'يعرفه «اسأل يُسري». وعلى صف أي شخص ليس مشرفاً، طفلاً أو بالغاً، يختار المشرف مستوى واحداً لكل '
                      'صفحة، مثل التقويم: عرض، أو قائمة التسوق: إضافة ووضع علامة؛ والصفحة المخفية تختفي. والعقود '
                      'والإحصائيات ومقارنة الأسعار هناك أيضاً: يصل إليها البالغ ما لم يخفها المشرف، وتبقى مقارنة الأسعار '
                      'للمشرف حتى يفتحها، ولا يصل الطفل إلى أي من الثلاثة، مهما ضُبط. ويعرض الصف أيضاً كل من في البيت '
                      'كأيقونات، ويضغطها المشرف ليحدد بيانات من يستطيع هذا الحساب رؤيتها: الشخص المضاء يعني أنه يصل '
                      'إلى ما أُسند إليه، ومواعيده والمدخلات متعددة الأشخاص التي تسميه. وبياناته هو مضاءة دائماً، '
                      'وليس لملف المشرف قائمة، وفي البداية يكون الأطفال مضاءين عند البالغ، والطفل نفسه فقط عند '
                      'الطفل. وما تتشاركه العائلة كلها دون تسمية أحد يصل إلى الجميع دائماً. ولا يمكن اختيار طفل، أو '
                      'أي شخص بلا PIN، إلا على جهاز وثق به مشرف من الأشخاص ← هذا الجهاز. و«تسجيل الخروج على هذا '
                      'الهاتف» في نهاية ملفي الشخصي، تحت «أجهزتك»، وفي الصفحة التي تصل إليها بالضغط على اسمك في '
                      'الأعلى. وتقول «أجهزتك» أيضاً على كم جهاز آخر أنت مسجّل الدخول، و«تسجيل الخروج على الأجهزة '
                      'الأخرى» ينهيها، مثلاً هاتف استخدمته عند صديق؛ ويبقى هذا مسجّلاً. وتُغلق صفحتك '
                      'المفتوحة هناك خلال نحو عشر ثوانٍ، وتتوقف تذكيراتك هناك. ويستطيع المشرف إخراج أي شخص '
                      'من كل مكان من المزيد ← الإعدادات ← الأشخاص ← ذلك الشخص. والهاتف الضائع المسجّل باسم شخص بلا PIN يبقى مسجّلاً، حتى لو أضاف غيره PIN، إلى أن يفتح المشرف المزيد ← الإعدادات ← الأشخاص ← ذلك الشخص ويضغط «تسجيل خروج … من كل مكان». وتغيير رمز PIN أو إزالته يسجّل خروجك من أجهزتك الأخرى ويوقف تذكيراتك عليها، ويبقى هذا الجهاز مسجّلاً. وعند نسيان PIN: يزيله مشرف آخر على صفك، أو يزيل '
                      'الأمر python -m household reset-pin على الحاسوب كل رموز PIN.',
                      '«حول يُسري» يقول في بضعة أسطر ما هو يُسري ومن صنعه، ويعرض النسخة وكم من المساحة يشغل يُسري على '
                      'الحاسوب، جزءاً جزءاً، وترخيصه والحزم المفتوحة المصدر التي بُني بها، و«فتح الوثائق»، الذي يفتح '
                      'الأدلة على GitHub، و«فتح الشيفرة المصدرية»، الذي يفتح كود يُسري نفسه هناك: لكل من يُفتح عنده '
                      'يُسري أن يقرأه ويغيّره ويشاركه.',
                      '«البيانات والنسخ الاحتياطي» فيه النسخة الاحتياطية وتصدير CSV وملف الروتينات وملفات التقويم.']),
        'market': ('تتيح لك «بيانات السوق» إحضار قوائم المنتجات والأسعار كملفات ومقارنة مشترياتك بها. ولا يجلب يُسري '
                   'شيئاً بنفسه.',
                   ['افتح المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي ← «استيراد بيانات السوق». اختر ملف CSV أو TSV أو JSON '
                    'أو Excel (.xlsx)، أو ضعه في مجلد الاستيراد على الحاسوب الذي يشغّل يُسري، مثلاً بـ USB؛ '
                    'وتعرض الصفحة ذلك المجلد.',
                    'لا تأتي مع يُسري أي قائمة منتجات. حتى النسخة 0.1.173 كانت قائمة تأتي مع التطبيق ويستوردها البيت '
                    'الجديد تلقائياً؛ ومنذ 0.1.174 لا يأتي التطبيق بأي بيانات، ومنذ 0.1.245 لا يمكن استيراد شيء '
                    'تلقائياً إطلاقاً: يبدأ البيت الجديد بقاعدة منتجات فارغة، ولا يُقرأ أو يُستورد شيء حتى تضغط '
                    '«استيراد»، وتحضر الملف بنفسك. وتعرض «بيانات السوق» العنوان الذي تُنشر فيه قوائم منتجات وأسعار '
                    'مجانية، مع ترخيصها ومصادرها، وزراً ينسخه، فتفتح العنوان بنفسك وتجلب الملف. ولا ينزّل يُسري شيئاً '
                    'بنفسه أبداً: تضع الملف الذي جلبته في المجلد على الحاسوب، أو تختاره في الصفحة، وتستورده كأي ملف '
                    'آخر. و«حذف» تحت «آخر الاستيرادات» يزيله نهائياً.',
                    'من ملف Excel يقرأ يُسري القيم المحفوظة فقط: فلا تُحسب المعادلات من جديد ولا تعمل الماكرو أبداً. '
                    'ومع عدة أوراق يختار «الورقة» أيها؛ وتُقرأ الأولى حتى تختار. أما ملف \u200e.xls الأقدم فيحتاج إلى حفظه '
                    'أولاً بصيغة \u200e.xlsx أو CSV.',
                    'يعرض يُسري مدى امتلاء كل حقل: الباركود والاسم والعلامة التجارية وحجم العبوة والفئة والسعر. حدّد '
                    'ما تستورده. وتحت «الأعمدة» يمكنك تصحيح أي عمود هو ماذا.',
                    'قبل أن يُحفظ أي شيء ترى الأعداد: جديد ومحدّث وغير متغيّر ومتخطّى، ولماذا تُتخطّى الصفوف. ثم '
                    'اضغط «استيراد».',
                    'يُحفظ كل صنف مرة واحدة. والملف الأحدث يستبدل المدخلة، والحقل الفارغ لا يمحو قيمة أبداً، والملف '
                    'الأقدم لا يغيّر شيئاً. والملف نفسه مرتين لا يغيّر شيئاً.',
                    'تُستبعد الباركودات الخاطئة، ورموز المتاجر للسلع الموزونة، والأسعار التي لا يمكن أن تكون صحيحة. '
                    'وتنتهي العروض بتاريخها ولا تحل أبداً محل السعر العادي.',
                    '«الأسماء بلغة» تبيّن بأي لغة أسماء الملف، الألمانية أو الإنجليزية: ملف Open Food Facts يخبر '
                    'بذلك، وإلا يخمّن يُسري من الكلمات، ويمكنك تغييرها قبل الاستيراد.',
                    'تحت «آخر الاستيرادات»، «تراجع» يسحب أحدث استيراد بالضبط. و«حذف»، على استيراد أقدم، يزيل ما جاء '
                    'به ذلك الملف وحده: مدخلات وأسعاراً لم يغيّرها ملف لاحق ولم يصححها أحد؛ والباقي يبقى. ويسأل يُسري '
                    'أولاً، لأنه لا يمكن التراجع عنه. ولا يستطيع أي منهما إلا المشرف. وإيصالاتك ومخزونك وإنفاقك لا '
                    'يغيّرها استيراد أو تراجع أو حذف أبداً.',
                    'مسح باركود تحت «المخزون» ← «إضافة» يملأ الاسم والعلامة التجارية وحجم العبوة من بيانات السوق '
                    'لديك. ويذهب الاسم إلى خانة لغته: فالاسم الألماني في صفحة إنجليزية يذهب إلى «الاسم بالألمانية»، '
                    'وتبقى الخانة الرئيسية فارغة، ويضيف يُسري الاسم الإنجليزي بعد الحفظ. وتعرض رقائق أسعار صغيرة تحت '
                    'خانات السعر سعر كل سوق للعبوة الواحدة، مع تاريخه؛ اضغط واحدة لاستخدامها. وإذا كان المباع قطعاً '
                    'أو عبوات تذهب إلى «السعر لكل»؛ وبالوزن أو الحجم تصبح سعر الكيلوغرام أو اللتر عندما تعرف القائمة '
                    'حجم العبوة، وإلا «السعر الإجمالي» للعبوة الواحدة. ولا يُملأ شيء من تلقاء نفسه.',
                    '«مقارنة الأسعار» هو تبويب «الأسعار» في «المشتريات»، للمشرفين: تحت المزيد ← المشتريات ← الأسعار، أو في شريط القائمة إن وضعته هناك من «شريط القائمة» (وعلى الحاسوب يكون في القائمة الجانبية)، وتحت «استيراد بيانات السوق» ← «البيانات المخزّنة». واسأل «اسأل يُسري» أين تستطيع الشراء بأرخص أيضاً. يسرد كل منتج اشتريته وتعرفه بيانات السوق، في ثلاث مجموعات: «أرخص في مكان آخر» و«تشتريه بسعر جيد بالفعل» و«غير قابل للمقارنة بعد» (حجم العبوة مجهول أو مختلف)؛ ويذكر الصف المتجر الذي اشتريت منه وسعره. وعندما يكون حجم العبوة مجهولاً افتح المنتج واضغط «إضافة حجم العبوة»، أو القلم بجانب سعرك: اكتب ما تحتويه العبوة الواحدة واختر مل أو ل أو غ أو كغ أو قطعة. يُحفظ على المنتج، وتبقى إيصالاتك كما هي، ويُقارن المنتج منذ ذلك الحين. و«الأرخص» يسمّي أرخص متجر، وهو متجرك أنت عندما تدفع أقل بالفعل. ويُصحَّح حجم عبوة مدخلة في السوق بالطريقة نفسها: رقم ووحدة. وتقول بطاقة في الأعلى كم يمكنك أن توفر تقريباً في السنة، إذا بقيت الأسعار. والبحث والتصفية في الأعلى؛ والمنتجات التي لا تعرفها بيانات السوق تُحصى فقط. ويأتي أولاً «هل هذا هو الصنف نفسه؟»: نادراً ما يُكتب الاسم في الإيصال وفي القائمة بالشكل نفسه، لذلك يسأل يُسري عن الأسماء القريبة، ثلاثة على الأكثر لكل منتج، والأكثر شراءً أولاً. اضغط «نفسه» أو «ليس نفسه»؛ ويُذكر إذا كان الحجم مختلفاً. ولا يُحسب شيء قبل جوابك، ويبقى جوابك للإيصالات اللاحقة والقوائم الجديدة، و«تراجع» يلغيه، هناك أو في صفحة المنتج. وإذا كانت الصفحة فارغة تقول السبب وما العمل. و«امسح للتأكيد» يقرأ باركود العبوة: إن كان هو نفسه في القائمة فالمنتج مطابق. وإذا كانت علامة خاصة بمتجر في أحد الطرفين يقول الزر «مشابه» بدل «نفسه»: متجر آخر يبيع شيئاً مقارباً، ويُقارن بالكيلوغرام أو اللتر أو القطعة فقط. وبعد «نفسه» تأخذ ضغطة واحدة حجم العبوة من القائمة إذا كان حجم عبوتك غير معروف.',
                    'اضغط منتجاً لترى «تدفع» و«الأرخص»، ثم حتى ثلاث جمل: أين هو أرخص (عرض مع آخر يوم له)، وكيف تغيّر '
                    'سعرك، وأرخص متجر لك. وتحت ذلك مخطط لـ 12 شهراً من أسعارك، نقاط ملونة بحسب المتجر، وسعر كل سوق '
                    'كخط متقطع (والعرض منقط حتى آخر يوم له)، وكل سعر مع تاريخه. وفحص المنتج نفسه مطوي تحت «المنتج '
                    'نفسه».',
                    'القواعد، كلها محسوبة بالكود: ما تدفعه عادة هو وسط آخر 3 أسعار لك، مقارَناً لكل كيلوغرام أو لتر '
                    'أو قطعة (لكل عبوة، مع حجمها، عندما يكون لكل العبوات الحجم نفسه). والمشتريات بلا حجم تبقى في '
                    'السجل لكن خارج الأرقام. والمجموعات والترتيب والتوفير في السنة تأتي من الأسعار العادية فقط: '
                    'فالعرض يُذكر ولا يُحتسب أبداً. ويحتاج التوفير في السنة إلى 3 مشتريات على الأقل خلال 60 يوماً أو '
                    'أكثر ولا يُذكر إن كان أقل من 2 €؛ وتقول الجملة على أي سعر عادي يقوم. وتصير أسعار السوق الأقدم '
                    'من 26 أسبوعاً رمادية باعتبارها قديمة ولا تُحتسب؛ والأقدم من 8 أسابيع قد تكون منتهية. والعرض '
                    'الذي انتهى لا يُعرض أبداً، والذي بلا تاريخ انتهاء يُحتسب 14 يوماً. ولا يراه الأطفال أبداً.',
                    'الباركود نفسه هو الصنف نفسه. وللاسم المشابه يسأل يُسري فقط، وتضغط «نفسه» أو «ليس نفسه».',
                    'لتصحيح مدخلة يدوياً اضغط «المدخلات» تحت «البيانات المخزّنة». ابحث بالاسم أو العلامة التجارية أو '
                    'الباركود؛ وتعرض «تصفية» المدخلات المصحَّحة يدوياً فقط، أو بلا اسم أو بلا حجم عبوة. ويضغط المشرف '
                    'مدخلة ويغيّر اسمها أو علامتها أو حجم عبوتها أو فئتها، ثم «حفظ». وما كُتب يُعلَّم «يدوي»: فلا '
                    'يغيّره أي استيراد لاحق، ولا يمسّه «تراجع» أو «حذف». و«السماح للملفات بتغييره» يزيل العلامة. '
                    'والقلم بجانب مدخلة معروفة تحت «مقارنة مشتريات» يفتح النموذج نفسه.']),
        'backup': ('تعيش بياناتك على هذا الحاسوب، فاحتفظ بنسخة في مكان آخر.',
                   ['الصور المرفوعة عمداً إلى شاشة توقف الصور تدخل في النسخ الاحتياطية. وحذف صورة لا يعيد كتابة '
                    'النسخ الأقدم.',
                    'افتح المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي، واضغط «إنشاء نسخة احتياطية». أما «تنزيل أحدث نسخة احتياطية» فينشئ نسخة جديدة أولاً ثم ينزّلها، ليضم الملف كل شيء حتى الآن.'
                    '',
                    'احتفظ بذلك الملف على هاتفك أو فلاشة USB أو حاسوب آخر، وكرّر ذلك بين حين وآخر.',
                    'ويصنع يُسري نسخة احتياطية بنفسه كل يوم أيضاً ويحتفظ بآخرها مع نسخك: 10 في البداية، أو 3 أو 5 أو '
                    '20 أو 30 كما يختار المشرف من «البيانات والنسخ الاحتياطي» ← «التخزين» ← «النسخ المحتفَظ بها». '
                    'والأقل يزيل الأقدم فوراً، بعد السؤال. وقبل أي تحديث يغيّر طريقة حفظ البيانات يحتفظ بنسخة إضافية لا تُزال من تلقاء نفسها '
                    'أبداً. و«تنظيف النسخ الاحتياطية» تحت «التخزين» يُبقي أحدث نسخة احتياطية وأحدث نسخة قبل تحديث '
                    'فقط ويحذف الأقدم، بعد أن يقول كم عددها وكم من المساحة يحرّر؛ وتبقى بياناتك نفسها والنسخة '
                    'الثانية. وتعرض «البيانات والنسخ الاحتياطي» آخر نسخة تلقائية.',
                    '«التخزين» في «البيانات والنسخ الاحتياطي» يعرض كم من المساحة يشغل يُسري على هذا الحاسوب: بياناتك '
                    '(قاعدة البيانات)، والنسخ الاحتياطية، والنسخ قبل التحديثات، والملفات الأخرى، وكم من القرص ما زال '
                    'حراً. وتعرض ⓘ فيه مكان كل جزء، بالمسار الكامل وزر لنسخه، مقروءاً من التطبيق العامل، فيكون '
                    'صحيحاً على أي حاسوب. وفي Docker يسمّي المجلد على الخادم، وكذلك \u200e/data داخل Docker. ونماذج الذكاء '
                    'الاصطناعي يحتفظ بها Ollama، لا هذا المجلد. و«اسأل يُسري» يجيب عن المساحة التي يشغلها وأين '
                    'البيانات، للمشرفين.',
                    'نسخة ثانية: يستطيع المشرف اختيار مجلد هناك، مثل قرص USB أو مجلد يزامنه حاسوب آخر. وتُنسخ كل '
                    'نسخة احتياطية إليه أيضاً، وتعرض الصفحة آخر نسخة أو سبب فشلها، مثلاً عندما يكون القرص مفصولاً.',
                    'ويمكن أيضاً تنزيل روتيناتك وحدها هناك، واستعادتها دون حذف أي شيء.',
                    'تحتفظ النسخة الاحتياطية بكل شيء: المخزون والإيصالات والتقويم والروتينات والأطفال وجمع الحاويات '
                    'والأشخاص والإعدادات. ولا يلزم حفظ شيء صفحة صفحة. وفيها أيضاً مظهر كل شخص ولغته وشريط قائمته. ولا يُعاد على كل جهاز إلا تسجيل الدخول وشاشة توقف الصور.',
                    'حاسوب جديد: على القديم، يضغط المشرف «إنشاء نسخة الانتقال» من «البيانات والنسخ الاحتياطي» ← «نقل بيتك إلى مكان آخر». والانتقال إلى أجهزة الآيفون لدى العائلة يتم بالطريقة نفسها: يُنقل الملف إلى جهاز آيفون واحد، وتستعيده الصفحة الأولى في تطبيق يُسري. ثبّت يُسري على الجديد وشغّله، وفي صفحته الأولى اضغط «البدء من نسخة احتياطية» واختر ذلك الملف. وتصلح أيضاً نسخة أُنشئت على أجهزة الآيفون لدى العائلة؛ وإذا كانت مقفلة هناك بكلمة سر يطلبها يُسري، ولا يستطيع أحد فتح الملف من دونها. ثم يقول الحاسوب القديم إن العائلة انتقلت في كل مرة يُفتح فيها، فلا تستخدم نسختين بالخطأ أبداً: يمكن قراءته فقط، ولا يستطيع متابعة استخدامه إلا مشرف، بعد تنبيه بأن النسختين تفترقان بعد ذلك. والطريقة اليدوية تصلح أيضاً: ضع النسخة الاحتياطية في مجلد بيانات الحاسوب الجديد باسم household.db قبل أول تشغيل له.',
                    'ثم افتح عنوان الحاسوب الجديد على الهواتف. ويُنزَّل نموذج الذكاء الاصطناعي من جديد بسكربت '
                    'التشغيل.',
                    'صور الإيصالات المحفوظة للتدريب (فقط إذا فعّل المشرف ذلك من «البيانات والنسخ الاحتياطي» ← '
                    '«بيانات التدريب») ليست في أي نسخة احتياطية، فنسخة الانتقال تتركها وراءها. أما علامتا الصح و× '
                    'فهما في قاعدة البيانات وتنتقلان. ولأخذ الصور معك انسخ مجلد التدريب من مجلد بيانات يُسري إلى مجلد '
                    'بيانات الحاسوب الجديد؛ وتعرض ⓘ في «البيانات والنسخ الاحتياطي» مكانه.']),
        'extras': ('إضافات البيت ميزات صغيرة يمكن للعائلة تفعيلها: كل منها متوقفة حتى يفعّلها المشرف، ويعمل يُسري '
                   'بالطريقة نفسها بدونها. ولا تحتاج أي منها إلى الإنترنت.',
                   ['افتح المزيد ← الإعدادات ← إضافات البيت. تقول كل واحدة ما تفعله؛ ويشغّلها المشرف أو يوقفها بمفتاحها.',
                    'Home Assistant: يقرأ Home Assistant ملخصاً قصيراً (حاويات الليلة وغداً، وما تنتهي صلاحيته خلال '
                    '3 أيام، والمهام المستحقة اليوم، وأقرب فحص، والخطط المستوردة لغد، وعدد القائمة). ولا يتصل يُسري '
                    'بـ Home Assistant أبداً. وتعرض الصفحة أسطر configuration.yaml مع الرمز المميّز، و«رمز جديد» '
                    'يوقف القديم. وتحتها «بطاقة للوحتك» تعطي بطاقة Markdown تعرض كل ذلك: في Home Assistant ← اللوحة '
                    '← ✎ ← إضافة بطاقة ← Markdown ← إظهار محرر الشيفرة، ثم الصق.',
                    'للاستهلاك قريباً: بطاقة في الرئيسية تسرد الأطعمة التي تنتهي صلاحيتها خلال 3 أيام. اضغط «أفكار» '
                    'فيقترح الذكاء الاصطناعي طبقين. ولا يُحفظ شيء.',
                    'أرخص متجر: تحت «الإحصائيات» ← «الأسعار»، أي متجر كان سيكون الأرخص لما تشتريه مرتين على الأقل، '
                    'من إيصالاتك في 90 يوماً، لكل كيلوغرام أو لتر أو قطعة.',
                    'ملخص أسبوعي: بطاقة في الرئيسية أيام الأحد فيها إنفاق هذا الأسبوع وهدره وروتيناته، وأقرب فحوصات '
                    'الأطفال، وحاويات الأسبوع القادم وخططه.',
                    'وضع الأطفال: تحصل رئيسية الطفل أيضاً على بطاقة «ملصقاتي» فيها روتيناته كملصقات وعدد الأيام '
                    'المتتالية. وتحتفظ الرئيسية بالتخطيط نفسه الذي للجميع؛ ولا يرى الطفل إلا ما تسمح به صلاحياته، '
                    'ولا شيء عن المال أو الدواء.']),
        'online': ('يعمل يُسري بدون إنترنت. و«الميزات المتصلة» هي الميزات القليلة الاختيارية التي تحتاج إليه، كل منها '
                   'متوقفة حتى يفعّلها المشرف.',
                   ['افتح المزيد ← الإعدادات ← الميزات المتصلة. تقول كل واحدة ما تفعله، وما يخرج من البيت، ومن يراه، وما '
                    'يستطيعون قراءته وما لا يستطيعون، وكيف توقفها.',
                    'لا يستطيع تفعيل واحدة إلا المشرف، ولا يكون ذلك إلا في تلك الصفحة. وإيقافها يُلغي ما أعدّته.',
                    'الوصول عن بُعد (Tailscale): يُسري عبر Tailscale بشهادة حقيقية، من أي مكان. يحتاج إلى حساب '
                    'Tailscale وتطبيقه على كل هاتف. ثم تعرض «أين تعيش بياناتك» عنوانه تحت «في أي مكان». وبعد إعداد '
                    'Tailscale على الحاسوب يكون التغيير فورياً: عند إلغاء التحديد لا يجيب يُسري على عنوانه في '
                    'Tailscale؛ وعند التفعيل يجيب، دون إعادة تشغيل.',
                    'الإشعارات الفورية: تذكيرات على الهاتف حتى والتطبيق مغلق. تمرّ عبر خدمة الإشعارات لدى Apple أو '
                    'Google. اختر رسائل بلا محتوى، أو نص التذكير مشفّراً بحيث لا تستطيع خدمة الإشعارات قراءته. ثم '
                    'يفعّلها كل هاتف لنفسه بـ«أشعرني على هذا الجهاز»، ويختار ما يرسل إشعاراً (قائمة اليوم، تنبيهات '
                    'المهام، المواعيد، الحاويات)، ويوقفها بـ«الإيقاف على هذا الجهاز»؛ وتحتفظ الهواتف الأخرى '
                    'بإشعاراتها. وتصل أيضاً خارج البيت. وإذا كانت إشعارات يُسري متوقفة في إعدادات الهاتف فتقول الصفحة '
                    'ذلك.'
                    " على جهاز مشترك لا يتلقى التذكيرات إلا من سجّل الدخول. وتعود تذكيراتك عندما تسجّل الدخول هنا"
                    " من جديد. وإذا انتهى تسجيل دخولك على هذا الجهاز، تقول الرسالة فقط إن هناك تذكيراً وإن عليك تسجيل الدخول. وبعد 30 يوماً لا يصل شيء.",
                    '«فحص الإنترنت» يختبر فقط هل يستطيع هذا الحاسوب الوصول إلى الإنترنت: اتصال واحد بخادم الإشعارات '
                    'لدى Google (أو Apple)، دون بيانات، ولا يعمل إلا عندما تضغطه. ووجود اتصال لا يعني أن يُسري '
                    'يستخدمه: فلا يبحث يُسري أبداً عن الطقس أو الأخبار أو الأسعار. وبدونه تنتظر هذه الميزات ويستمر كل '
                    'شيء آخر في العمل.',
                    'HTTPS في البيت (Caddy، «في البيت · آمن» تحت «أين تعيش بياناتك») ليس ميزة متصلة: فلا يحتاج إلى أي '
                    'إنترنت.']),
        'inside': ('كيف يعمل يُسري من الداخل: ذكاء اصطناعي صغير يقرأ ويفهم، والكود يتحقق ويحسب، وأنت تؤكد.',
                   ['من يفعل ماذا: نموذج الذكاء الاصطناعي (Ollama على هذا الحاسوب، وافتراضياً qwen3.5:4b) يقرأ الصور '
                    'ويفهم كلماتك فقط. والكود يتحقق من كل قراءة ويحسب كل حقيقة وتاريخ ومبلغ ورقم. ولا يُحفظ شيء حتى '
                    'تضغط «حفظ» أو «تأكيد».',
                    'الإيصال خطوة بخطوة: تلتقط صورة أو ملف PDF أو تختاره. يقرأ الذكاء الاصطناعي المتجر والتاريخ '
                    'والنص المطبوع لكل سطر ومبلغه وسعره والإجمالي. ثم يتحقق الكود من أرقام الفحص في الباركودات وهل '
                    'يطابق مجموع الأسطر الإجمالي، ويعلّم ما لا يطابق. وتراجعه في صفحة المراجعة وتضغط «حفظ». اختياري '
                    'ومتوقف في البداية: «تجهيز صور الإيصالات» يستطيع قص الصورة وتعديل استقامتها وتوضيحها قبل أن '
                    'يقرأها الذكاء الاصطناعي.',
                    'مطابقة كل سطر إيصال بمنتجاتك: أولاً النص المطبوع نفسه الذي حفظته من قبل، مثل أن BIO VOLLM 1,5% '
                    'هو حليبك Milch؛ ثم باركود شوهد من قبل؛ ثم منتج محفوظ باسم شبه مطابق؛ ثم، إذا فعّله المشرف، '
                    'مطابق المنتجات المتعلَّم. وترى كل اقتراح في صفحة المراجعة وتغيّره بضغطة.',
                    'بعد «حفظ»: يصبح كل سطر عملية شراء بنصه المطبوع وباركوده وسعره وفئته. يزيد المخزون، ويُحتسب '
                    'الإنفاق، وتُهمل الصورة: لا يحتفظ بها يُسري أبداً، بل ببصمة فقط لاكتشاف الإيصال نفسه مرتين. '
                    'والاستثناء الوحيد: عندما يفعّل المشرف «الاحتفاظ بصور الإيصالات للتدريب» (المزيد ← الإعدادات ← البيانات '
                    'والنسخ الاحتياطي ← بيانات التدريب)، تبقى صورة الإيصال المؤكَّد في مجلد التدريب على هذا الحاسوب.',
                    'المخزون سجل لا رقم: المشترى والمستهلك والمرمي كل منها مدخلة، والكمية مجموعها. ويُصحَّح الخطأ '
                    'بمدخلة جديدة، فيبقى التاريخ كاملاً للإحصائيات والتوقعات.',
                    'أين يُحفظ كل شيء: ملف SQLite واحد على هذا الحاسوب، data/household.db، ولا شيء في أي مكان آخر. '
                    'الإيصال صف واحد بمتجره وتاريخه وإجماليه، وأسطره عمليات شراء، كل منها تشير إلى منتج؛ والمنتج '
                    'يحمل الاسم والعلامة التجارية والباركود وحجم العبوة والفئة. ومدخلات المخزون تشير إلى منتج أيضاً، '
                    'وكذلك قائمة التسوق. ويحتفظ الأشخاص بالعائلة ولغتها وPIN وما يستطيع كل منهم الوصول إليه؛ وكل ما '
                    'يعرضه الشخص فقط، مثل المظهر وبطاقات الرئيسية، يكون في إعدادات ذلك الشخص نفسه. وفي التقويم '
                    'المهام، وللروتينات علاماتها ونجومها، وللأطفال فحوصاتهم، وللحاويات أيام جمعها، وتُحفظ العقود '
                    'والأوراق بمعزل عن الإنفاق. وصور شاشة التوقف في الملف نفسه، فالنسخة الاحتياطية نسخة كاملة واحدة.',
                    'ما لا يتغير أبداً: سطر إيصال محفوظ. يرفض يُسري تعديله أو حذفه، فيطابق الإنفاق والإحصائيات دائماً '
                    'الإيصالات التي حفظتها. ويُصحَّح الخطأ بإبطال الإيصال كله وحفظه من جديد، ولا يزيل صفوفاً نهائياً '
                    'إلا حذف طفل. وهذا أيضاً سبب احتفاظ الفئة بالكلمة التي حُفظت بها، وعدم إمكان ترجمة غير ما تقرؤه '
                    'منها.',
                    'خطة التسوق: يحسب الكود مدى سرعة استخدامك لكل منتج من مشترياتك واستهلاكك، ومتى سينفد، ويوم '
                    'التسوق القادم. والأصناف المطلوبة غالباً تأتي من ذلك، مع السبب، مثل «نفد» أو «على وشك النفاد».',
                    'التقويم والحاويات والأطفال: تأتي أيام الحاويات من ملف PDF لشركة النفايات، يقرؤه الكود (والصورة '
                    'يقرؤها الذكاء الاصطناعي). وتتبع فحوص الأطفال جدول دولة البيت حيث يملك يُسري واحداً (ألمانيا حتى '
                    'الآن)، ويحسبها الكود من تاريخ الميلاد؛ وصورة الدفتر يقرؤها الذكاء الاصطناعي، وتؤكد كل تاريخ '
                    'مقابل الدفتر.',
                    'اسأل يُسري: يختار الذكاء الاصطناعي ما تريد ويملأ استمارة قصيرة. وللمخزون والتسوق والإنفاق '
                    'والمهام والروتينات والحاويات والفحوص، يجيب الكود من بياناتك. وأسئلة «كيف» تُجاب من هذا الدليل. '
                    'والأفكار والأسئلة العامة وحدها يكتبها الذكاء الاصطناعي بنفسه، وتقول ذلك.',
                    'ما يتعلمه يُسري من تصحيحاتك وما لا يتعلمه: نعم، كل تصحيح تؤكده على إيصال يُتذكَّر. والاسم '
                    'المطبوع الذي طابقته بمنتج يطابق من تلقاء نفسه في الإيصال التالي. ومساعدان صغيران، مطابق '
                    'المنتجات والفئات المتعلَّمة، يُعاد تدريبهما في أجزاء من الثانية بعد كل إيصال محفوظ، دون ذكاء '
                    'اصطناعي. وتتعلم توقعات التسوق مدى سرعة استخدامك للأشياء. ويبقى كل منها متوقفاً حتى يتفوق على '
                    'الطريقة الحالية على تاريخك أنت.',
                    'الضبط الدقيق: لا يعيد يُسري تدريب نموذج الذكاء الاصطناعي بنفسه، لكن تستطيع أنت ذلك، يدوياً وفي '
                    'البيت: اسأل «كيف أضبط بدقة» لتعرف الخطوات. يحتاج إلى حاسوب قوي وكثير من الأسئلة أو الإيصالات '
                    'المراجَعة. ولتقرأ أفضل اليوم، اختر نموذجاً أكبر من المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي، أو دع '
                    'الإيصال المشكوك فيه يذهب إلى نموذج أكبر.',
                    'اختبار مساعد قبل تفعيله: في المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي ← إعدادات متقدمة ← «ما تعلّمه '
                    'من إيصالاتك»، يتعلم «اختبار على إيصالاتنا» من إيصالاتك الأقدم ويختبر على الخُمس الأحدث. ويعرض '
                    'كم أصاب كل منهما وكم مرة أخطأ وهو واثق. ويحتاج إلى 20 سطراً محفوظاً على الأقل، ويجب أن تحوي '
                    'أسطرك الأحدث منتجاً واحداً على الأقل علّمته الأقدم؛ وإذا لم تحوِ أياً فلا يوجد ما يُتعرَّف عليه '
                    'ويقول يُسري إنه لم يكن اختبار ممكناً بدلاً من عرض درجة.',
                    'أين يعيش كل شيء: قاعدة البيانات على هذا الحاسوب. والذكاء الاصطناعي يعمل هنا، أو على خادم ذكاء '
                    'اصطناعي في بيتك تختاره. ولا يُرسل شيء إلى الإنترنت ما لم يفعّل المشرف ميزة متصلة، وكل واحدة '
                    'مسرودة تحت المزيد ← الإعدادات ← الميزات المتصلة.',
                    'لماذا ذكاء اصطناعي محلي بلا إنترنت: يقرأ صور الإيصالات ودفاتر الأطفال ويفهم كلماتك أنت '
                    'بالألمانية أو الإنجليزية، ويبقى كل شيء في البيت. وقد يكون أبطأ من ذكاء اصطناعي سحابي، وقد يخطئ '
                    'في القراءة، ولهذا يتحقق الكود منه وتؤكد أنت.']),
        'finetune': ('يعلّم الضبط الدقيق نموذج الذكاء الاصطناعي المفتوح نفسه كلمات عائلتك أو إيصالاتها. تفعله بيدك '
                     'على حاسوبك؛ ولا يدرّب يُسري نموذجاً بنفسه أبداً، ولا يخرج شيء من بيتك.',
                     ['متى يستحق ذلك: لـ«اسأل»، بـ200 سؤال أو أكثر راجعها شخص؛ وللإيصالات، بـ100 إلى 200 صورة إيصال '
                      'مع ملفات إجابات من متاجر كثيرة. وبأقل من ذلك لا يتعلم شيئاً مفيداً. جرّب نموذجاً أكبر من '
                      'المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي أولاً: فهو جهد أقل بكثير.',
                      'الخطوات، من البداية إلى النهاية: اختر النموذج الأساسي، وصدّر البيانات وافحصها، ودرّب إضافة '
                      'صغيرة (مهايئ LoRA)، وحوّلها إلى نموذج Ollama، وقِسها مقابل نموذج اليوم، ولا تختره من المزيد ← '
                      'الإعدادات ← نموذج الذكاء الاصطناعي إلا إذا كان أفضل. ويضم «دليل الضبط الدقيق» في وثائق يُسري '
                      '(docs/FINE_TUNING.md) كل أمر.',
                      'اختيار النموذج: درّب النموذج نفسه الذي يشغّله يُسري اليوم، وافتراضياً qwen3.5:4b، من أوزانه '
                      'الأصلية على Hugging Face (تقول صفحته في ollama.com أين هي)، لتكون المقارنة عادلة. وتحقق من '
                      'ترخيصه، ومن أن المدرِّب وllama.cpp وOllama تدعمه كلها.',
                      'أي حاسوب: يستطيع ماك بمعالج Apple silicon وذاكرة 16 غيغابايت تدريب نموذج 4B لـ«اسأل» باستخدام '
                      'MLX؛ أما الإيصالات، وهي صور، فتحتاج إلى 32 غيغابايت. وعلى Linux أو Windows تحتاج إلى بطاقة '
                      'رسوميات NVIDIA بذاكرة 12 إلى 16 غيغابايت، باستخدام Unsloth. وحاسوب بلا شريحة رسوميات، مثل '
                      'خادم بيتي صغير، سيحتاج إلى أيام.',
                      'الجمع أثناء الاستخدام العادي: متوقف ما لم يفعّل المشرف «جمع بيانات التدريب» من المزيد ← '
                      'الإعدادات ← البيانات والنسخ الاحتياطي ← بيانات التدريب. حينها يعرض «اسأل» علامة صح وعلامة × تحت كل إجابة: '
                      'تقول علامة الصح إنني فهمت السؤال، وتتيح لك × اختيار ما قصدته من قائمة قصيرة. وتُحفظ أسئلة '
                      'البالغ نفسه فقط، لا أسئلة الطفل أبداً. وتعرض الصفحة كم عددها مقابل 200 التي تستحق التدريب '
                      'عليها، و«حذف كل ما جُمع» يزيل كل شيء.',
                      'نقل بيتك إلى مكان آخر: تضم نسخة الانتقال علامتي الصح و×، لكن لا صور الإيصالات المحفوظة، لأن '
                      'أي نسخة احتياطية لا تضمها. انسخ مجلد التدريب من مجلد بيانات يُسري إلى مجلد بيانات الحاسوب '
                      'الجديد بنفسك؛ وتعرض ⓘ في «البيانات والنسخ الاحتياطي» مكانه. واحذف كل ما جُمع على الحاسوب '
                      'القديم بعد ذلك إذا لم تعد بحاجة إليه هناك.',
                      'الاحتفاظ بصور الإيصالات خيار منفصل للمشرف في الصفحة نفسها. حينها يحتفظ كل إيصال تؤكده بصورته '
                      'مع ملف إجابة مصنوع مما حفظته بعد التصحيح (المتجر والتاريخ والإجمالي والأصناف بالاسم والسعر). '
                      'والمسح الذي تتجاهله لا يُحفظ أبداً، وكذلك ملف PDF أو مسح طفل. وتبقى الصور في '
                      'data/training/receipts على هذا الحاسوب، لا في النسخ الاحتياطية أو التصديرات أو git أو أي رفع، '
                      'وتعرض الصفحة كم من المساحة تشغل. وقد تُظهر أرقام بطاقات أو رقم ولاء أو عنواناً.',
                      'إخراج البيانات: على نسخة من قاعدة البيانات، لا الحقيقية أبداً، يبني '
                      'scripts/export_training.py ask مع \u200e--checked الملفين train.jsonl وvalid.jsonl من الأسئلة '
                      'المعلَّمة بصح أو ×، بلا شيء لتحريره. وبدون \u200e--checked يكتب كل سؤال في ملف CSV لتصححه يدوياً، '
                      'كما كان. وللإيصالات يأخذ data/training/receipts، أو أي مجلد صور لكل منها ملف إجابة، مثل '
                      'proof/receipts. وتذهب الملفات إلى data/training، الذي لا يدخل git أبداً.',
                      'التدريب على ماك: ثبّت mlx-lm في بيئة Python خاصة بها، وشغّل mlx_lm.lora باسم النموذج على '
                      'Hugging Face ومجلد البيانات، وراقب الخسارة على الأسئلة المحجوزة تنخفض. ثم يدمج mlx_lm.fuse '
                      'المهايئ في نموذج كامل.',
                      'التدريب على Linux أو Windows: مع بطاقة NVIDIA، ثبّت Unsloth واتبع دفترها لنموذجك: حمّله بـ4 '
                      'بت، وأضف مهايئ LoRA، ودرّب على train.jsonl، واحفظه مباشرة في ملف GGUF. وعلى Windows افعل ذلك '
                      'داخل WSL2 مع Ubuntu.',
                      'إلى Ollama: حوّل النموذج المدمج إلى GGUF بـ llama.cpp وصغّره إلى Q4_K_M، ما لم يكن Unsloth قد '
                      'فعل ذلك. انسخ قالب المحادثة بـ ollama show qwen3.5:4b --modelfile، ووجّه سطر FROM فيه إلى '
                      'ملفك، وشغّل ollama create yusri-family:4b. والنموذج الذي يقرأ الصور يحتاج أيضاً إلى تحويل جزء '
                      'الصور فيه، وهي أصعب خطوة.',
                      'قِس قبل أن تبدّل: شغّل proof/typed.py وproof/bench_receipts.py بالنموذج الجديد وقارن '
                      'بنتائج نموذجك الحالي. بدّل فقط إذا كان أفضل فيما دربته عليه وليس أسوأ في الباقي. ويبقى نموذجك القديم '
                      'مثبّتاً، فتستطيع العودة من المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي.',
                      'تذكّر: المهايئ يناسب نموذجاً أساسياً واحداً بعينه، فنموذج أساسي جديد يعني تدريباً من جديد. '
                      'ولا يعلّم جيداً إلا ما راجعه شخص. واحذف النسخة وdata/training عندما تنتهي.',
                      'شارك نموذجاً لبلدك: يستطيع من يملك العتاد الضبط الدقيق على إيصالات من متاجر بلده، وقياسه، '
                      'ونشره، مثلاً على ollama.com، فتقرأ عائلات يُسري الأخرى هناك الإيصالات أفضل باختيار ذلك النموذج '
                      'من المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي. ولا تشارك إلا نموذجاً دُرّب على صور راجعتها بنفسك: فقد '
                      'تُظهر الإيصالات عنوان المتجر وأرقام البطاقات وأرقام الولاء، وقد يتذكر النموذج بعض ما رآه، '
                      'فاقتطع الأجزاء الشخصية أو غطّها أولاً. ولا تدرّبه أبداً على صور عائلة أخرى. ولا يرفع يُسري '
                      'شيئاً بنفسه أبداً: فالمشاركة خطوتك أنت دائماً.']),
        'ai': ('صفحة «نموذج الذكاء الاصطناعي»، من المزيد ← الإعدادات، تختار أي ذكاء اصطناعي يقرأ الإيصالات ويجيب عن الأسئلة، '
               'وأي حاسوب يشغّله.',
               ['أين يعمل الذكاء الاصطناعي: هذا الحاسوب، أو خادم ذكاء اصطناعي على شبكتك، وهو أي ماك أو حاسوب شخصي أو '
                'Linux يبقى مشغّلاً وعليه Ollama. تحت «إعداد خادم ذكاء اصطناعي» اختر نظامه، والصق السطر الواحد هناك '
                'أو نزّل السكربت، ثم اضغط «البحث عن خوادم الذكاء الاصطناعي» أو اكتب عنوانه واضغط «فحص». ولإيقاف خادم '
                'الذكاء الاصطناعي من جديد، شغّل سطر الإيقاف من الصفحة نفسها على خادم الذكاء الاصطناعي نفسه: فيغلق '
                'Ollama عن الشبكة. وإذا لم يجب خادم الذكاء الاصطناعي فهذا الحاسوب يقرأ بدلاً منه، ببطء أكبر.',
                'لماذا قد تكون القراءة بطيئة: الحاسوب بلا شريحة رسوميات، مثل خادم Linux صغير، يحتاج إلى دقائق '
                'للإيصال؛ أما الماك بمعالج Apple silicon أو الحاسوب الشخصي ببطاقة رسوميات فيحتاج إلى أقل بكثير من '
                'دقيقة. وتعرض الصفحة الوقت لكل إيصال على هذا الحاسوب، والحل خادم ذكاء اصطناعي على حاسوب أسرع. ويواصل '
                'يُسري القراءة عندما تنطفئ شاشة الهاتف، ويُفتح الإيصال عند انتهائه.',
                'اختيار نموذج: «لهذا الحاسوب» يسمّي أفضل نموذج مُختبَر يناسب ذاكرته. «تثبيت» ينزّل نموذجاً، '
                'و«استخدام» يبدّل إليه، و«اختبار» يقرأ 5 إيصالات مصطنعة، لا إيصالاتك أبداً، فتمكن مقارنة النماذج، '
                'و«تحرير الذاكرة» يخرجه منها، و«حذف» يمسحه. والنماذج الأكبر تقرأ أفضل لكنها تحتاج إلى ذاكرة ووقت '
                'أكثر.',
                'الذاكرة هي التي تحدد ما يمكن تشغيله، لا مساحة القرص. لا يبدأ يُسري الذكاء الاصطناعي إلا إذا بقي ما '
                'يكفي حراً لبرامج أخرى: «إبقاء حر لبرامج أخرى» 1 غيغابايت على حاسوب بذاكرة 8 غيغابايت أو أقل، وإلا 2 '
                'غيغابايت. وإذا قال إنه لا توجد ذاكرة حرة كافية، فأغلق برامج أخرى، أو اختر نموذجاً أصغر، أو استخدم '
                'خادم ذكاء اصطناعي. و«إبقاء النموذج محمّلاً بعد الاستخدام» يبدأ القراءة التالية أسرع لكنه يحتفظ '
                'بالذاكرة.',
                '«إعدادات متقدمة»، آخر صف في «أين يعمل الذكاء الاصطناعي»، يفتح صفحة للتجربة، وكل ما فيها متوقف '
                'حتى يفعّله أحد. «ما تعلّمه من إيصالاتك» يختبر مساعدين صغيرين، بلا ذكاء اصطناعي، على إيصالاتك أنت '
                'قبل أن تفعّل أحدهما. و«تجهيز صور الإيصالات» يستطيع قص الجدول وتعديل استقامة الإيصال وتغميق الطباعة '
                'الباهتة أو قراءة إيصال طويل على أجزاء، والقراءة مرتين عندما لا تطابق الأسطر المجموع، أو إرسال إيصال '
                'ما زال لا يطابق إلى نموذج أكبر. وكل خطوة تكلّف وقتاً، فلا تفعّل واحدة إلا إذا كانت الإيصالات تُقرأ '
                'خطأً كثيراً، وصوّر بضعة إيصالات وقارن؛ وتشرح ⓘ كل خطوة.',
                'عندما لا يعمل نموذج الذكاء الاصطناعي، يعمل كل شيء آخر. والزر الذي يحتاج إليه، مثل «تصوير» أو «رفع»، أو قراءة دفتر طفل أو تقويم حاويات أو عقد أو خطة، يقول ذلك في نافذة عندما تضغطه، ويعمل من جديد حالما يعمل النموذج. أما «اسأل يُسري» فيُفتح مع ذلك ويجيب عن الأسئلة المتعلقة بيُسري نفسه؛ وإذا احتاج سؤال إلى الذكاء الاصطناعي قال ذلك عندها، وتبقى كلماتك في الحقل.',
                'لا يستطيع تغيير إعدادات الذكاء الاصطناعي إلا المشرف.']),
        'setup': ('يعمل يُسري على حاسوب واحد، ماك أو ويندوز أو Linux، في البيت. حاسوب واحد يكفي؛ وكل ما عداه اختياري.',
                  ['يحتاج ذلك الحاسوب إلى تثبيت Ollama وuv أولاً. وإذا كان أي منهما ناقصاً يقول سكربت التشغيل كيف '
                   'تحصل عليه.',
                   'على ماك أو Linux شغّل \u200e./start.sh. وعلى ويندوز شغّل start.bat.',
                   'يُنزّل أول تشغيل نموذج الذكاء الاصطناعي الذي يناسب هذا الحاسوب، نحو 3 غيغابايت، ويستغرق وقتاً. '
                   'ويرقّم السكربت خطواته ويعرض تقدّم كل خطوة بطيئة.',
                   'على Linux، إذا كان جدار حماية يمنع الهواتف، يطبع يُسري عند التشغيل الأمر الواحد الذي لا يسمح إلا '
                   'لشبكة البيت.',
                   'Docker طريقة تثبيت أخرى، إذا كان الحاسوب يشغّل الحاويات بالفعل: يشغّل compose.yaml يُسري وحده، '
                   'ويمكن أن يكون ذكاؤه الاصطناعي Ollama الحاسوب نفسه، أو حاوية ثانية، أو خادم ذكاء اصطناعي.',
                   'لا تحتاج الهواتف واللوحات إلى تثبيت أي شيء. افتح العنوان الذي يعرضه الحاسوب، على شبكة الواي فاي '
                   'نفسها. ولا يجيب يُسري إلا على عناوين البيت: الأرقام التي يعرضها، أو اسم الحاسوب، أو اسم ينتهي بـ '
                   '\u200e.local. واسم آخر يعرض unknown_host حتى يُضاف إلى HOUSEHOLD_HOSTS.',
                   'تسألك الصفحة الأولى من أنت: اضغط اسمك. ومن لديه PIN شخصي يكتبه مرة واحدة على كل هاتف. ويتذكرك '
                   'الهاتف. وللتبديل اضغط اسمك في الأعلى. ولتسجيل الخروج: المزيد ← الإعدادات ← ملفي الشخصي ← تسجيل الخروج على '
                   'هذا الجهاز. وإذا قالت الصفحة إنها لا تصل إلى يُسري، فتأكد أن الحاسوب يعمل وأن الهاتف على واي فاي '
                   'البيت، ثم اضغط «حاول مجدداً».',
                   '«المزيد ← الإعدادات ← أين تعيش بياناتك» يسرد كل عنوان يعمل، الأفضل أولاً، مع «استخدم هذا على هواتفك» على '
                   'الأفضل: في أي مكان (Tailscale، ما دام «الوصول عن بُعد» مفعّلاً)، وفي البيت · آمن (Caddy، شهادة '
                   'يُسري الخاصة المُنشأة على هذا الحاسوب بلا إنترنت وبلا حسابات)، وفي البيت · بسيط (HTTP عادي، يعمل '
                   'دائماً). ولكل واحد زر «نسخ». وتعرض الصفحة كيف تثق بالشهادة على آيفون وعلى هاتف أندرويد. يعمل في '
                   'تبويب خاص على آيفون لكن ليس في Safari العادي؟ احذف بيانات Safari القديمة لذلك العنوان: الإعدادات ← '
                   'التطبيقات ← Safari ← متقدم ← بيانات المواقع، ابحث عن العنوان، مرّر لليسار، احذف، ثم افتحه من '
                   'جديد. ومع سكربت التشغيل يفعّل المشرف «في البيت · آمن» هناك، ويبدأ في المرة القادمة التي يبدأ '
                   'فيها يُسري.',
                   'في دليل المستخدم كل خطوة تحت «تثبيت يُسري».']),
        'general': ('يحتفظ يُسري ببيتك في مكان واحد.',
                    ['تُغلق كل نافذة منبثقة عند النقر أو اللمس خارج لوحتها، على الحاسوب أو اللوحة أو الهاتف. ويعمل '
                     'Escape و«إلغاء» أيضاً. وإذا كتبت شيئاً أو غيّرته يسألك يُسري أولاً هل تريد المغادرة دون حفظ: «متابعة التعديل» أو «تجاهل». وينطبق ذلك أيضاً على سهم الرجوع وعلى القائمة في صفحة فيها نموذج. ويُلغى الإجراء الذي لم يُؤكَّد، ولا يُوافَق على الحذف بهذه الطريقة أبداً. والتغييرات المحفوظة بالفعل لا تُلغى. وأول لمسة من الخارج '
                     'تغلق النافذة فقط، دون تفعيل الصفحة أو التبويب تحتها.',
                     'على الحاسوب، اختر السهم في أسفل الشريط الجانبي للتبديل بين التسميات والأيقونات. ويتذكر هذا '
                     'الجهاز اختيارك. وتبدأ الرئيسية بتحية وبطاقات بيتك. اضغط ملخصاً لفتح صفحته. ويختار القلم '
                     'البطاقات ويرتبها داخل كل قسم في رئيسية العائلة؛ ويتبعك اختيارك إلى كل جهاز. وزر «اسأل يُسري» '
                     'يفتح مربع النص في الأسفل أقصى اليمين.',
                     'في القوائم تحت «المزيد» لكل صفحة أيقونة دائرية بلونها. أما الصفحة نفسها وبطاقاتها فتبقى هادئة، وتأخذ الأزرار وما هو مميّز لون لوحة الألوان التي اخترتها من الإعدادات ← المظهر واللغة.',
                     'المخزون: ما لديك. التسوق: قائمة تسوقك. التقويم: المواعيد والمهام.',
                     'المزيد: الروتينات والأطفال وجمع الحاويات والإحصائيات والمشتريات والمنتجات والإعدادات. و«شريط '
                     'القوائم» هناك يضبط تبويباتك.',
                     'في كل مربع نص علامة × رمادية تفرغه. وكل مربع لاسم منتج يعرض منتجات محفوظة أثناء الكتابة: اضغط '
                     'واحداً لاستخدامه.',
                     'كل ما يخص طفلاً، مثل المهام والمواعيد والروتينات وصفحة الأطفال، يظهر لكل والد. والتغيير على '
                     'هاتف يظهر على الآخر خلال نحو 10 ثوانٍ.',
                     'تعرض كل صفحة عنوانها في الشريط العلوي، مع سهم رجوع في الصفحات الداخلية وعلامة ⓘ: تقول ما الغرض '
                     'من الصفحة، و«اسأل يُسري» هناك يعرض المساعدة كاملة.',
                     'الضغط على التبويب الذي أنت فيه يُبقي الصفحة كما هي، بما فيها سؤال تكتبه أو إجابتي، ويمرر إلى '
                     'الأعلى. وفي صفحة داخلية يعود إلى بداية التبويب.',
                     'اسألني كيف تستخدم أياً من هذه، أو عن أفكار من بياناتك.'])}}
