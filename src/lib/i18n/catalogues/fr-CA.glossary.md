# French (Canada) glossary

The terms and style of JIG's French (Canada) catalogue, `fr-CA.json`, made by machine translation (docs/architecture/i18n/keys.md#french-canada). Anything added to it follows them, and a new term is added to its table. A choice still open is marked (?).

## Style

- Buttons and menu items: infinitive, sentence case (« Ajouter un nœud », « Enregistrer sous »). Never English Title Case.
- The user is « vous ». Plain, direct register; no added words.
- Typography: « guillemets » with no-break spaces (U+00A0) inside, for the English “…” and "…" around words or `{name}`. No-break space before « : ». No space before ; ! ?. Apostrophe: the one the English key uses (’ if the key has ’, else '). Ellipsis « … » as in the English.
- Menu paths keep « › »: « Préférences › IA › Ajouter un modèle ».
- Keep `backticks`, Markdown, `{values}`, `\n`, file names, extensions, code, URLs, env vars (JIG_ALLOWED_HOSTS), folder names (speech_models), formats (EXR, WebP), units (MB → Mo, GB → Go, KB → Ko, ms, kHz, px).
- Numbers: 10 000 with a no-break space for thousands in prose; decimals as in English when part of a model name (Wan 2.1, ACE-Step 1.5).
- Program and product names stay: JIG, Git, Ollama, SurrealDB, MCP, Docker, FFmpeg, MaterialX, glTF, ECharts, Hugging Face, Civitai, PyTorch, llama.cpp, OpenTimelineIO, IMAP, SMTP, JMAP, CalDAV…
- Node names (context `node`) are translated, sentence case, Blender French style: an infinitive with its article where Blender has one (« Définir la position », « Joindre la géométrie », « Charger un fichier »). What's New names nodes and editors by their French names, as their labels have them ([Node names](#node-names)).
- Socket names on nodes: short nouns, sentence case (« Décalage », « Valeur »).

## Keys

| English | fr-CA |
|---|---|
| Ctrl | Ctrl |
| Shift | Maj |
| Alt | Alt |
| Enter | Entrée |
| Delete | Suppr (the key); Supprimer (the action) |
| Backspace | Retour arrière |
| Esc / Escape | Échap |
| Space | Espace |
| Tab | Tab |
| Home / End | Origine / Fin |
| Page Up / Down | Pg préc. / Pg suiv. |
| Up / Down / Left / Right (keys) | Haut / Bas / Gauche / Droite |
| click / drag / right-click / double-click | clic / glisser / clic droit / double-clic |
| Numpad | pavé numérique |
| wheel | molette |
| Ctrl+Shift+Click | Ctrl+Maj+clic |

## Terms

| English | fr-CA | Notes |
|---|---|---|
| node | nœud | |
| socket | connecteur | as Blender French |
| link (n.) / link (v.) | lien / relier (« reliez X à Y ») | a linked group / asset: « lié » |
| unlinked, empty socket | connecteur vide | |
| group | groupe | |
| Group Input / Group Output | Entrée de groupe / Sortie de groupe | node names |
| Input / Output (nodes, sockets) | Entrée / Sortie | |
| instance | instance | |
| Make Unique | Rendre unique | |
| Make Group / Ungroup | Créer un groupe / Dissocier | |
| Make local | Rendre local | |
| workflow | flux de travail | |
| run (n.) / run (v.) / Run (button) | exécution / exécuter / Exécuter | |
| Run to Here | Exécuter jusqu'ici | |
| Run Fresh | Exécuter à neuf | |
| queue (n.) / Queue (button) | file d'attente / Mettre en file | |
| cache, cached result | cache, résultat en cache | |
| Live | En direct | |
| Mute / muted | Rendre muet / muet | as Blender French |
| Viewer (node) | Visualiseur | |
| viewer run | exécution du visualiseur | |
| preview | aperçu | Preview node: Aperçu |
| reroute | réacheminement | as Blender French |
| frame (node editor, canvas) | cadre | |
| frame (video) | image | « images par seconde » |
| zone (Repeat, State) | zone | « zone de répétition », « zone d'état »; zone body: corps de la zone |
| field (Blender field, form field) | champ | |
| property | propriété | |
| parameter | paramètre | |
| setting(s) | réglage(s) | never « paramètre », which is parameter |
| panel | panneau | |
| area (of the window) | volet | (?) Blender French says « zone », taken here by node zones |
| editor | éditeur | Editor Type: Type d'éditeur |
| Node Editor | Éditeur de nœuds | |
| Image Viewer | Visionneuse d'images | |
| 3D Viewer | Visionneuse 3D | |
| Document Viewer | Visionneuse de documents | |
| Layout Editor | Éditeur de mises en page | |
| Theme Editor | Éditeur de thèmes | |
| Text Editor | Éditeur de texte | |
| Video Sequencer | Séquenceur vidéo | |
| File Browser | Explorateur de fichiers | |
| Resource Manager | Gestionnaire de ressources | |
| Sites editor | éditeur Sites | editors named by their tab: « l'éditeur Invites » |
| Docs | Documentation | |
| What's New | Nouveautés | |
| Command Palette | Palette de commandes | |
| Quick Menu / Quick Add | Menu rapide / Ajout rapide | |
| workspace | espace de travail | |
| window / top bar | fenêtre / barre supérieure | |
| header | en-tête | |
| sidebar | barre latérale | « la barre latérale (N) › Flux de travail » |
| toolbar | barre d'outils | |
| menu, Add menu | menu, menu Ajouter | « Ajouter › 3D › Fichier » |
| tab | onglet | |
| header menus: File / Edit / View / Select / Add / Help | Fichier / Édition / Affichage / Sélection / Ajouter / Aide | Node menu: Nœud |
| `{noun}` / `{kind}` inserted words | « Fermer : {noun} », « Nouveau : {noun} » | gender unknown, so a colon form; a `model` kind is written as an adjective phrase: « de discussion », « d'image », so « Aucun modèle {kind} » reads |
| canvas / plane | canevas / plan | |
| note / text (on a canvas) | note / texte | |
| tray | zone de notification | (?) |
| toast | notification éphémère | (?) |
| asset | actif | (?) OQLF « actif numérique »; « ressource » is taken by resource |
| resource, image resource | ressource, ressource image | |
| catalogue | catalogue | |
| library | bibliothèque | |
| package | paquet | |
| import / export | importer / exporter | |
| backup | sauvegarde | |
| dashboard | tableau de bord | |
| widget | widget | |
| layout (Layout asset: slides, pages) | mise en page | |
| layout (the window's) | disposition | |
| component | composant | |
| template (web, page) | gabarit | Page Template: Gabarit de page |
| slot | emplacement | |
| automation | automatisation | |
| trigger | déclencheur | |
| schedule | horaire / planifier | |
| task / subtask / task list | tâche / sous-tâche / liste de tâches | |
| agent | agent | Assistant: Assistant |
| behaviour | comportement | Agent Input / Agent Output: Entrée d'agent / Sortie d'agent |
| tool | outil | |
| skill | compétence | |
| prompt | invite | System Prompt: Invite système |
| chat / conversation | discussion / conversation | « une discussion » for the Chat editor's items |
| message / reply / turn | message / réponse / tour | |
| model | modèle | checkpoint: point de contrôle; LoRA, VAE kept |
| model provider | fournisseur de modèles | |
| connection | connexion | |
| runtime | environnement d'exécution | |
| profile | profil | |
| approval / ask | approbation / demander | Always Ask / Never Ask: Toujours demander / Ne jamais demander |
| Read Only | Lecture seule | |
| file / folder | fichier / dossier | |
| files folder | dossier des fichiers | |
| config folder | dossier de configuration | |
| path | chemin | |
| Preferences | Préférences | |
| project / collection | projet / collection | |
| theme / palette / side (Light/Dark) | thème / palette / côté (Clair/Sombre) | |
| site / page / subpage | site / page / sous-page | |
| post / post type | billet / type de billet | |
| draft | brouillon | |
| publish / unpublish | publier / dépublier | |
| tag | étiquette | |
| feed | flux (Atom) | |
| address (web) | adresse | |
| mail / email | courriel | Mail editor: éditeur Courriel |
| inbox / mailbox | boîte de réception / boîte aux lettres | |
| contact / address book / calendar / event | contact / carnet d'adresses / calendrier / événement | |
| account | compte | |
| sign in / sign out / sign-in | se connecter / se déconnecter / connexion | |
| password / recovery key / code | mot de passe / clé de récupération / code | |
| session / token | session / jeton | |
| secret / variable | secret / variable | |
| engine | moteur | |
| wall display | affichage mural | |
| lock / unlock / locked | verrouiller / déverrouiller / verrouillé | |
| Save / Save As / Auto Save | Enregistrer / Enregistrer sous / Enregistrement auto | |
| Overwrite / Reload | Écraser / Recharger | |
| Undo / Redo | Annuler / Rétablir | Cancel is also Annuler |
| Delete / Remove | Supprimer / Retirer | |
| Clear | Effacer | |
| Reset | Réinitialiser | |
| Rename | Renommer | |
| Duplicate | Dupliquer | |
| Select / All / None | Sélectionner / Tout / Aucun | |
| Toggle X | Basculer X | |
| Collapse / Expand | Réduire / Développer | |
| Show / Hide | Afficher / Masquer | |
| Swap | Remplacer | the node menu's Swap |
| Snap | Aimanter | |
| Align | Aligner | |
| Zoom In / Out / to Fit | Zoom avant / Zoom arrière / Zoom pour ajuster | |
| Full Screen | Plein écran | |
| strip / channel / playhead / marker | bande / canal / tête de lecture / marqueur | |
| geometry / mesh / point / edge / face / corner | géométrie / maillage / point / arête / face / coin | as Blender French |
| attribute | attribut | |
| shader / material / texture | shader / matériau / texture | |
| picture / image | image | |
| side effect | effet de bord | |
| container | conteneur | |
| collection (of items) / record / table | collection / enregistrement / table | |
| licence | licence | |
| Info (editor) | Infos | « Infos dit pourquoi », « l'éditeur Infos » |
| Trusted (MCP server) / trust a signer | De confiance / approuver (un signataire approuvé) | |
| Always Allow / Allow for This Chat | Toujours autoriser / Autoriser pour cette discussion | |
| Keep Both / Delete Everything / Start Over | Garder les deux / Tout supprimer / Recommencer | |
| Default Models / Model Profiles / Model Providers / Runtimes | Modèles par défaut / Profils de modèle / Fournisseurs de modèles / Environnements d'exécution | (Preferences pages) |
| Preferences › Connections / Defaults / Save & Load / Imports | Connexions / Valeurs par défaut / Enregistrer et charger / Importations | |
| Pies (Preferences) / pie | Menus circulaires / menu circulaire | |
| memory (agent's) | souvenir | |
| wiring / wire (dashboard) / Wiring view | câblage / fil / vue Câblage | |
| placement (dashboard) / binding | placement / liaison | |
| flows (Layout page or component) | en flux, suivre le flux | |
| Edit mode | mode Édition | |
| composer (chat) | zone de rédaction | |
| fingerprint / signer / known host / host nickname | empreinte / signataire / hôte connu / surnom d'hôte | |
| shell (terminal) | interpréteur de commandes | |
| Frame All / Frame Selected | Tout cadrer / Cadrer la sélection | |
| Flip to Top / Bottom; Footer | Retourner vers le haut / bas; Pied de page | |
| Box select / Pan / Orbit | Sélection rectangulaire / Panoramique / Orbite | |
| Noodle Curving | Courbure des liens | |
| Reading / Source (Markdown modes) | Lecture / Source | Live Preview: Aperçu en direct |
| Material Preview | Aperçu du matériau | |
| Pinned / Recent (browsers) | Épinglées (discussions) / Récents, Récentes | gender follows the items: Récents for files and a browser's items (context `items`), Récentes for chats, commands, queries and notifications |
| Build (editor group; a build's id) | Construction; Révision (context `version`: About JIG, Preferences › System, runtimes) | |
| Simple Site / Web Template / Document Template | Site simple / Gabarit Web / Gabarit de document | |
| Do Not Disturb / Mute (sound) / Master volume | Ne pas déranger / Muet / Volume principal | |
| Home (dashboard, tab) | Accueil | |
| spreadsheet / workbook / sheet | feuille de calcul / classeur / feuille | Spreadsheet editor: éditeur Feuille de calcul |
| Run queue / queued | File d'exécution / en file | |
| status bar | barre d'état | |
| Timeline | Ligne de temps | |
| voice note / Voice Notes (folder, button) | note vocale / Notes vocales | |
| Go On / Stop (asks) | Continuer / Arrêter | |
| Revert (to default) | Restaurer | « Rétablir » is Redo |
| Split (area) / Vertical Split | Diviser / Division verticale | Split (strips): Scinder |
| Send Backward / Send to Back | Reculer / Mettre à l'arrière-plan | |
| reverse proxy | proxy inverse | |
| authenticator (app) | authentificateur / application d'authentification | |
| recovery code | code de récupération | |
| plain HTTP, readable | HTTP simple, en clair | |
| Sticky (component position) | Collant | |
| See-through / Solid | Transparent / Opaque | |
| Swap Sides / Swapped | Inverser les côtés / Inversés | |
| Undo (when Cancel is beside it) | une annulation (Ctrl+Z) vs le bouton Annuler | |
| shortcut key column (context `key`) | « Clic sur un X », « Double-clic sur un X », « Clic droit sur un X », « Glisser un X », « glisser avec le clic du milieu / droit / gauche », « glisser avec le bouton du milieu » (middle-mouse), Molette, Défiler, Taper, Flèches, Maj+flèches, Inser | |
| sound packs | Arcade, Cinématique, Onirique, Verre, Mécanique, Minimal, Organique, Caoutchouc, Science-fiction, Doux, Studio, Zen | |
| tokens (model) | jetons | |
| Colour Management / view transform Raw | Gestion des couleurs / Brut | |
| Greeting (agent) | Message d'accueil | |
| Written Here (prompt source) | Écrite ici | |
| Append (asset from a library) | Ajouter à la suite | |
| file (v., into a catalogue) / Unassigned | classer / Non attribués | |
| Mark as Asset / Clear Asset / Describe Asset | Marquer comme actif / Effacer l'actif / Décrire l'actif | |
| editors by tab (more) | éditeur Contact, Événement, Tâche, Compétences, Documentation, Tableau de bord, Courriel | |
| Overlap (automation, If still running) | chevauchement | the toolbars’ and sidebars’ Overlap switch is « Superposition » |
| Every (interval trigger) | Intervalle | |
| repeating event / This and following events | événement récurrent / Cet événement et les suivants | |
| subscribed calendar / Sync Now | calendrier abonné / Synchroniser maintenant | |
| Keep This X Here (pins an editor) | Garder ce X ici | |
| Allow Once / Deny / Denied | Autoriser une fois / Refuser / Refusé | |
| Temporary Chat / Read Aloud / Regenerate | Discussion temporaire / Lire à voix haute / Régénérer | |
| Thinking (model) | Réflexion | |
| Pull / Prune / Kill (containers) | Récupérer / Élaguer / Tuer | |
| Logs / Console / Stack / Dangling (images) | Journaux / Console / Pile / Orphelines | |
| socket (Docker, Unix) | socket | « connecteur » stays for node sockets |
| rootless Podman | Podman sans root | |
| Query / Execute (SurrealDB modes) | Requête / Exécuter | the modes are the nodes, named by their node names (« S’exécute comme Requête ») |
| edge (database) / statement | arête / instruction | |
| Area Widget / Workflow Form / Logic Node (dashboard) | widget de volet / formulaire de flux de travail / nœud logique | |
| Wire / Unwire Input / Cut Wires | Brancher l'entrée / Débrancher l'entrée / Couper les fils | |
| Refresh All / Author's State / viewer (dashboard) | Tout actualiser / état de l'auteur / spectateur | |
| passphrase / encrypt / decrypt / upload | phrase de passe / chiffrer / déchiffrer / téléverser | |
| bookmark (files) / Places | signet / Emplacements | |
| annotation layer / mark (image) | calque d'annotation / marque | |
| Layout components | Accordéon, Carrousel, Fiche (Card), Badge, Encadré (Callout), Alerte, Avatar, Groupe d'avatars, Fil d'Ariane, Séparateur, Groupe de boutons, Zone de dépôt, Compteur, Cases à cocher, Choix, Mois de calendrier, Colonne, Graphique, Date et heure, Répétition (Repeat), Évaluation (Rating) | |
| Layout events / bindings | Appui (Press), Changement (Change), Élément (Item), Lien, Libellé, Corps, Contenu | |
| Layout sizing / fit | Auto, Ajusté (Hug), Remplir (Fill), Fixe (Fixed); Couvrir (Cover), Contenir (Contain), Personnalisé | |
| Present / Present with Notes / Presenter View / Stop Presenting | Présenter / Présenter avec les notes / Mode présentateur / Arrêter la présentation | |
| Fit (Layout option and property) | Ajuster | Hug stays Ajusté |
| Place (Layout section) / Place on the Page / Flow in the Column | Place / Placer sur la page / Suivre le flux de la colonne | |
| Heading / Spacer / Stepper / Meter / Spinner / Stat | Titre de section / Espaceur / Incrémenteur / Jauge / Indicateur de chargement / Statistique | |
| Placeholder (field) / placeholder (prompt {var}) | Texte indicatif / espace réservé | |
| Weight / Transform (text) / Letter Spacing | Graisse / Casse / Espacement des lettres | |
| Junk / Trash / Drafts / Flag / Flagged / Bcc | Indésirable(s) / Corbeille / Brouillons / Signaler / Signalés / Cci | |
| lend / lent (SSH keys) / Rotate (SSH key) | prêter / prêtée / Rotation (button), faire tourner (verb) | |
| Due (tasks; an SSH key's badge) | Échéance; Rotation due (context `rotation`) | |
| Pacing / Spending / Crawling (Limits) | Cadence / Dépenses / Exploration | |
| quantization / projector / adapter (models) | quantification / projecteur / adaptateur | |
| Blade / Cross-dissolve / Crossfade / Movie | Lame / Fondu enchaîné / Fondu croisé / Film | |
| Affect (Language page section) | Portée | |
| post type / Index Page / Index Template / Tag Page | type de billet / page d'index / gabarit d'index / page d'étiquette | Page/Post/Tag Template: gabarit de page / de billet / d'étiquette |
| Public / Unlisted (visibility) / redirect | Public / Non répertorié / redirection | |
| Share Image / Submissions / Source Code Link | image de partage / soumissions / lien vers le code source | |
| Publish Again / Publish Changes / Unsaved / Behind (site row) | Publier à nouveau / Publier les modifications / Non enregistré / En retard | |
| task status (Edit Statuses) | statut (Modifier les statuts) | To Do, Doing, Done, Planned, On Hold, For Review, Approved, Cancelled: À faire, En cours, Terminée, Planifiée, En attente, À réviser, Approuvé, Annulée |
| Assignee / Overdue / Make Subtask | Responsable / En retard / Créer une sous-tâche | |
| proxy / Scopes / Snapping / Trim | proxy / Oscilloscopes / Aimantation / Rogner | Split (strips) stays Scinder |
| clip / In / Out / Footage (Video editor) | extrait / entrée / sortie / Métrage | |
| view labels (3D Viewer) | Orthographique avant, Perspective utilisateur… (projection first, then side: avant, arrière, gauche, droite, dessus, dessous, utilisateur) | |
| theme roles: Pointed At / Ground / Faint / Quiet / Pressed | Survolé / Fond (« Fond d'erreur ») / pâle / discret / Appuyé | |
| socket names quoted in engine messages | the French label, capitalized, as the subject: « Format est l'un de… », « Taille de lot va de 1 à 64 » | the sockets' own labels are the same; values (overwrite, rows, markdown) stay as typed |
| worker (PyTorch) / threads / draft model (speculative) | processus de travail / fils / modèle de brouillon | |
| encodings | Arabe, Balte, Europe centrale, Cyrillique, Grec, Hébreu, Japonais, Coréen, occidental (Windows-1252) | |
| task history: Set to “X” / Reopened / Unassigned | Passée à « X » / Rouverte / Désassignée | statuses in « » with their glossary names |
| tokenizer / conditioning / lazy input | tokeniseur / conditionnement / entrée paresseuse | |
| sampler / scheduler (diffusion) | échantillonneur / planificateur | |
| background / depth / segment / speech model; face detector / restorer; image encoder | modèle d'arrière-plan / de profondeur / de segmentation / de parole; détecteur / restaurateur de visages; encodeur d'image | |
| checksum / hash / refresh token / gated (repo) | somme de contrôle / hachage / jeton d'actualisation / à accès restreint | |
| build (runtime: llama.cpp, PyTorch) | version | « compilé avec » for an FFmpeg built with |
| state dict, front matter, tensors | state dict, front matter (kept), tenseurs | |
| pivot table / buffer / accessor (glTF) | tableau croisé / tampon / accesseur | |
| weekdays / weekends (trigger words) | en semaine / la fin de semaine | |
| licence restrictions | citer son auteur, pas d'usage commercial, modifications partagées sous la même licence… | |
| `{what}` / `{kind}` of unknown gender after a / isn't a | « du type {what} », « {name} existe déjà ({what}) », « {pid} n'existe pas ({kind}) » | |
| Outputs X. (node descriptions) | Renvoie X. | |
| from List X (where a value comes from) | depuis Lister les X | |
| the fields picked as sockets, and Changes, what to set | les champs choisis comme connecteurs, et Modifications, ce qu'il faut définir | field ids in the parentheses stay as typed |
| empty for none / empty uses the default | vide pour aucun(e) / vide utilise celui par défaut | |
| model value / default (of a kind) | valeur de modèle / défaut | |
| embed (v.) / embedding | plonger / plongement | the node is « Calculer le plongement » |
| summarizer / compaction / cosine similarity | résumeur / compaction / similarité cosinus | |
| sampler options | Pénalité de répétition / de fréquence / de présence, Fenêtre de répétition, Jetons max, Température dynamique, Biais des logits, Grammaire; Top K, Min P, Mirostat, XTC, DRY kept | |
| Max Steps / Tool Approval / Tell It the Date / Tool Traffic | Étapes max / Approbation des outils / Lui donner la date / Trafic d'outils | |
| Older / Recent (Split History) | Plus anciens / Récents | |
| Pinned / Not Pinned (one chat) | Épinglée / Non épinglée | |
| Discard Unsent | Abandonner les non-envoyées | |
| Writes a file / Writes files / Changes a file (side-effect tags) | Écrit un fichier / Écrit des fichiers / Modifie un fichier | present tense, as « Ajoute un agent » |
| If Exists options: Overwrite / Number / Append / Prepend / Error; Padding, Separator | Écraser / Numéroter / Ajouter à la fin / Ajouter au début / Erreur; Remplissage, Séparateur | |
| type names: Boolean / Float / Integer / String / 2D Vector | Booléen / Flottant / Entier / Chaîne / Vecteur 2D | as Blender French |
| Compare ops: Equal / Not Equal / Greater Than (or Equal) / Less Than (or Equal) | Égal / Différent / Plus grand que (Plus grand ou égal) / Plus petit que (Plus petit ou égal) | Blender French style |
| Contains / Starts With / Ends With / Is Empty / Is Not Empty | Contient / Commence par / Se termine par / Est vide / N'est pas vide | |
| chart types | Aires, Barres, Bulles, Puce (Bullet), Anneau (Donut), Gantt, Jauge, Carte de chaleur, Hexagones (Hexbin), Histogramme, Ligne, Carte, Graphe de réseau, Parallèle, Pictogramme, Secteurs (Pie), Radar, Nuage de points (Scatter), Flux empilés (Streamgraph), Rayons de soleil (Sunburst), Carte proportionnelle (Treemap), Violon, Cascade (Waterfall), Nuage de mots; Stacked « Empilé », Bins « Classes » | |
| In / Out (MaterialX's inputs; Get Related's direction; the Porter-Duff nodes) | Entrée / Sortie; Entrants / Sortants (`node-edges`); Dans / Hors (`node-compositing`) | |
| Leading / Trailing (Accumulate Field) | Inclusif / Exclusif | (?) |
| Wildcard / Exact (Pattern Mode) | Générique / Exact | |
| Clamp (socket) / Nearest / Interpolated | Limiter / Plus proche / Interpolé | |
| Given (contact name) | Prénom | Family is « Nom de famille » there (context `person`) |
| Since (date filter) | À partir de | « Depuis » is From |
| Zone (event time zone; also zone state, one key) | Zone | |
| Heading / Headings (docs) | Titre de section / Titres de section | as the Layout component |
| Legal / Letter (paper) | Légal / Lettre | |
| 90° Clockwise / Counter-Clockwise (Rotate Pages) | 90° horaire / 90° antihoraire | |
| commit (n.) / commit (v.) / Committed | commit / faire un commit, commité / Commit fait | Git's own French keeps « commit » |
| push / pull / fetch / rebase / merge / checked out / staged | pousser / tirer / fetch (kept) / rebaser / fusionner / extraite / indexé | |
| remote / upstream / Ahead / Behind / Clean / Amend / Fast-Forward Only | dépôt distant / amont / En avance / En retard / Propre / Corriger / Avance rapide seulement | |
| stops (exposure) / premultiplied / straight (alpha) | diaphs / prémultiplié / direct | |
| blend modes | Mélanger, Assombrir, Multiplier, Densité couleur +, Éclaircir, Écran, Densité couleur -, Ajouter, Incrustation, Lumière douce, Lumière linéaire, Différence, Exclusion, Soustraire, Diviser | Blender French; Overlay « Incrustation » here (the toolbars’ Overlap is « Superposition ») |
| HSV / HSL / RGB (labels) / Lightness | TSV / TSL / RVB / Clarté | ids and value lists in lowercase stay |
| Blend (Mix Image) / Factor / Denoise / Sampler / Upscale Model | Fondu / Facteur / Débruitage / Échantillonneur / Modèle d'agrandissement | |
| Strength (image generation, LoRA, ControlNet) | Force | as the socket table |
| Coat / Clearcoat / Sheen / Fuzz / thin film / flakes | Vernis / Vernis / Lustre / Duvet / couche mince / paillettes | (MaterialX, Blender French where it has them) |
| In 1, In 2… (MaterialX); in, in1, bg, fg in descriptions | Entrée 1, Entrée 2…; ids kept lowercase | following In « Entrée » |
| Floor / Ceiling (math) | Plancher / Plafond | Blender French; a floor elsewhere is « Sol » |
| mail merge / Quiet Zone / Error Correction | publipostage / Zone de silence / Correction d'erreur | |
| Skipped (a list) / Unsearched / Kinds | Ignorés / Non cherchés / Genres | an automation run's Skipped is « Sautée » |
| stream (MaterialX) / in, in1, fg, bg, which… in descriptions | flux / ids kept lowercase | |
| Interval N / ramp / Smooth, Step (ramp) | Intervalle N / dégradé / Lisse, Palier | |
| Iridescence / Thin Film / Thin Walled / Subsurface / Transmission / Metalness / Metallic | Irisation / Couche mince / Paroi mince / Sous-surface / Transmission / Métallicité / Métallique | |
| Jitter / Lacunarity / Octaves / Staggered / Tiling | Perturbation / Lacunarité / Octaves / En quinconce / Répétition | |
| glTF alpha modes OPAQUE / MASK / BLEND | kept | |
| Map Range modes: Linear / Stepped Linear / Smooth Step / Smoother Step; From Min/Max, To Min/Max | Linéaire / Linéaire par paliers / Transition douce / Transition plus douce; Depuis min/max, Vers min/max | (?) |
| Math ops: Floored / Truncated Modulo, Truncate, Wrap, Snap, Faceforward, Multiply Add, Negate, Divide Round / Floor / Ceil, Ceil, To Degrees / Radians | Modulo plancher / tronqué, Tronquer, Boucler, Aimanter, Orienter vers l'avant, Multiplier-additionner, Opposé, Diviser (arrondi) / (plancher) / (plafond), Plafond, En degrés / En radians | (?) |
| musical keys (C major, F♯ minor) | Do majeur, Fa♯ mineur (Do Ré Mi Fa Sol La Si) | pattern notes typed (C4, F#3) stay |
| audio: Attack / Decay / Sustain / Release; Threshold / Ratio / Makeup; Compressor / Limiter / Gate | Attaque / Déclin / Maintien / Relâchement; Seuil / Ratio / Compensation; Compresseur / Limiteur / Porte | |
| EQ: Low / High / Band Pass, Notch, Low / High Shelf, Peak | Passe-bas / Passe-haut / Passe-bande, Coupe-bande, Plateau grave / aigu, Crête | |
| Reverb / Room / Delay / Fade In / Fade Out / Semitones / Velocity | Réverbération / Pièce / Délai / Fondu d'entrée / Fondu de sortie / Demi-tons / Vélocité | |
| Every Nth Frame / One Frame / At a Rate | Une image sur N / Une image / À une fréquence | |
| Same as Source / From File Name / encoding speeds Good, Realtime, Slowest | Comme la source / D'après le nom du fichier / Bonne, Temps réel, La plus lente | |
| voices: (UK, male) / (US, female) | (R.-U., homme) / (É.-U., femme); character names translated where descriptive | |
| edit decision list / reel | liste de montage / bobine | |
| Matches (Match Regex's list; Inspect Package's yes or no) | Correspondances; Correspond (`node-check`) | |
| Things / Not Carried / carry (packages) | Choses / Non emportés / emporter | |
| node descriptions in the imperative ("Delete a site.") / tooltips ("Deletes a site") | infinitive (« Supprimer un site. ») / present (« Supprime un site ») | every node description in the imperative is infinitive, as Blender French |
| Still / Unlinked (Publish Page outputs) / Starter | Pas encore / Non liées / Point de départ | |
| toast / Toast Only | notification éphémère / Notification éphémère seulement | |
| sounds (Play Sound, Notify) | Accomplissement, Ajouter au panier, Paiement, Achat, Remboursement, Retirer du panier, Cocher / Décocher, Survol, Frappe, Balayage, Série, Diffusion, Récompense, Niveau supérieur, Veille / Réveil, Passer au suivant / Revenir au précédent, Activer / Désactiver; Undo « Annuler l'action » beside Cancel « Annuler » | |
| Standard Input / Output / Error; Exit Code; Fail on Error; Tail | Entrée / Sortie / Erreur standard; Code de sortie; Échouer en cas d'erreur; Dernières lignes | Stdout, Stderr kept |
| Moves / Task Moves (task statuses) | Déplacements / Déplacements de tâches | |
| Case: Upper / Lower / Title / Sentence; Chunks; Multiline; New Line; Comma and Space | Casse : Majuscules / Minuscules / Titre / Phrase; Morceaux; Multiligne; Saut de ligne; Virgule et espace | |
| Start Of / Day Of Year / Weekday Number / Hour (12-Hour) | Début de / Jour de l'année / Numéro du jour de la semaine / Heure (12 h) | |
| Past Day / Week / Month / Year; Moderate / Strict (Safe Search) | Dernier jour / Dernière semaine / Dernier mois / Dernière année; Modéré / Strict (masculine, as the shared « Désactivé ») | |
| Body Type / Content Type / Follow Redirects / Secret Headers / Max Results; Authorization, HTTP methods | Type de corps / Type de contenu / Suivre les redirections / En-têtes secrets / Résultats max; kept | |
| activity records (Get Activity) | enregistrements d'activité | « entrées » is taken by inputs |
| Link to add a variable / a secret header | Relier pour ajouter une variable / un en-tête secret | |

## Node names

| English | fr-CA |
|---|---|
| Load File / Load Folder | Charger un fichier / Charger un dossier |
| Save Text / Save Media / Save Geometry | Enregistrer le texte / Enregistrer le média / Enregistrer la géométrie |
| Load Geometry / Geometry Info | Charger la géométrie / Infos de la géométrie |
| Transform Geometry / Join Geometry / Set Position | Transformer la géométrie / Joindre la géométrie / Définir la position |
| Bounding Box / Realize Instances | Boîte englobante / Réaliser les instances |
| Translate / Rotate / Scale Instances | Translater / Pivoter / Mettre à l'échelle les instances |
| Distribute Points on Faces / Mesh to Points / Instance on Points | Distribuer des points sur les faces / Maillage vers points / Instance sur points |
| Store / Remove Named Attribute | Stocker / Retirer l'attribut nommé |
| Attribute Statistic / Domain Size | Statistique d'attribut / Taille du domaine |
| Position, Normal, Index, ID, Named Attribute | Position, Normale, Index, ID, Attribut nommé |
| Math / Vector Math / Compare / Switch / Map Range / Random Value | Math / Math vectorielle / Comparer / Commutateur / Mapper la plage / Valeur aléatoire |
| Sample Index / Sample Nearest / Geometry Proximity / Raycast | Échantillonner à l'index / Échantillonner le plus proche / Proximité de la géométrie / Lancer de rayon |
| Sample Nearest Surface / Sample UV Surface | Échantillonner la surface la plus proche / Échantillonner la surface UV |
| Evaluate at Index / Accumulate Field | Évaluer à l'index / Accumuler le champ |
| Mesh Boolean (Union, Intersect, Difference) | Booléen de maillage (Union, Intersection, Différence) |
| Cube, UV Sphere, Mesh Line, Points | Cube, Sphère UV, Ligne de maillage, Points |
| Call MCP Tool / List MCP Tools | Appeler un outil MCP / Lister les outils MCP |
| Agent / Chat / HTTP Request / Run Command | Agent / Discussion / Requête HTTP / Exécuter une commande |
| Extract Frames / Render Notes / Make PDF / Encrypt PDF | Extraire les images / Rendre les notes / Créer un PDF / Chiffrer le PDF |
| Send Mail / Save Draft / Find Messages / Save Attachments | Envoyer un courriel / Enregistrer le brouillon / Trouver des messages / Enregistrer les pièces jointes |
| Read PDF / PDF Info / Render PDF Page | Lire le PDF / Infos du PDF / Rendre une page PDF |
| Make PDF From Fountain | Créer un PDF à partir de Fountain |
| Render Layout | Rendre la mise en page |
| Publish Post / Schedule Post / List Posts | Publier le billet / Planifier le billet / Lister les billets |
| Create Record | Créer un enregistrement |
| Search Docs / Read Doc | Chercher dans la documentation / Lire la documentation |
| Show Widget in Chat | Afficher le widget dans la discussion |
| Convert Model | Convertir le modèle |
| Brightness/Contrast, Hue/Saturation/Value, Invert Colour | Luminosité/Contraste, Teinte/Saturation/Valeur, Inverser la couleur |
| Combine / Separate Colour | Combiner / Séparer la couleur |
| White Balance, Exposure, Gamma, Invert, Levels | Balance des blancs, Exposition, Gamma, Inverser, Niveaux |
| RGB Curves | Courbes RVB |
| Mix / Mix Image / Mix Shader / Alpha Over / Set Alpha | Mélanger / Mélanger les images / Mélanger les shaders / Alpha par-dessus / Définir l'alpha |
| Crop / Rotate / Flip / Scale | Recadrer / Pivoter / Retourner / Mettre à l'échelle |
| Load ControlNet / Apply ControlNet / Set Union ControlNet Type | Charger un ControlNet / Appliquer le ControlNet / Définir le type de ControlNet Union |
| Canny, Line Art, Soft Edge, Scribble, Estimate Pose, Estimate Depth | Canny, Dessin au trait, Contour doux, Gribouillis, Estimer la pose, Estimer la profondeur |
| Remove Background / Segment | Retirer l'arrière-plan / Segmenter |
| Load Music Model / Generate Music / Notes from Pattern / Load MIDI / Save MIDI | Charger un modèle de musique / Générer de la musique / Notes d'un motif / Charger un MIDI / Enregistrer en MIDI |
| Speak Text / Transcribe Audio | Lire le texte à voix haute / Transcrire l'audio |
| Load Upscale Model / Upscale Image / Restore Faces | Charger un modèle d'agrandissement / Agrandir l'image / Restaurer les visages |
| Tone / Noise / Silence / Mix Audio | Tonalité / Bruit / Silence / Mixer l'audio |
| Load 3D Model / Generate Geometry | Charger un modèle 3D / Générer une géométrie |
| Load Sequence | Charger la séquence |
| Generate Video (From Frames) / Wan VACE to Video | Générer une vidéo (À partir d'images) / Wan VACE vers vidéo |
| List Zone State / Reset Zone State / State Output | Lister l'état de zone / Réinitialiser l'état de zone / Sortie d'état |
| Seed | Graine |
| Name Chat | Nommer la discussion |
| Set Material | Définir le matériau |
| Audio steps: Equalizer, Dynamics, Echo, Modulation, Pitch | Égaliseur, Dynamique, Écho, Modulation, Hauteur |
| (, from here down) | |
| Read Page / Download File | Lire la page / Télécharger le fichier |
| Remember / Recall | Mémoriser / Rappeler |
| Append to Chat | Ajouter à la discussion |
| Tools from MCP Server / Add MCP Tool | Outils d'un serveur MCP / Ajouter un outil MCP |
| CSV to String / Filter / Extract | CSV vers chaîne / Filtrer / Extraire |
| Load Image / Save Image / Image Info | Charger une image / Enregistrer l'image / Infos de l'image |
| Load Diffusion Model / Load Checkpoint / Load Text Encoder / Load VAE / Load LoRA | Charger un modèle de diffusion / Charger un point de contrôle / Charger un encodeur de texte / Charger un VAE / Charger une LoRA |
| Encode Prompt / Sample / VAE Decode / Basic Guider / CFG Guider | Encoder l'invite / Échantillonner / Décoder le VAE / Guide de base / Guide CFG |
| For Each / Capture Attribute / Set Shade Smooth | Pour chaque / Capturer l'attribut / Définir l'ombrage lisse |
| Noise 3D / Checkerboard / Grid / Hexagon / Tiled Circles | Bruit 3D / Damier / Grille / Hexagone / Cercles en mosaïque |
| Find Node Types / Describe Node Type / Check Workflow | Trouver des types de nœuds / Décrire un type de nœud / Vérifier le flux de travail |
| List Docs / List Resources / List Models / Update | Lister la documentation / Lister les ressources / Lister les modèles / Mettre à jour |
| Get Activity / List Notifications / Notify / Play Sound / Play Media / Use Tool | Obtenir l'activité / Lister les notifications / Notifier / Jouer un son / Lire un média / Utiliser l'outil |
| Scan SSH Host / Add Known Host / Import Known Hosts / Install Public Key | Analyser un hôte SSH / Ajouter un hôte connu / Importer des hôtes connus / Installer la clé publique |
| List / Add / Remove Host Nickname | Lister les surnoms d'hôtes / Ajouter / Retirer un surnom d'hôte |
| Import File / Python Script / Create Site / Delete Tag / Complete Task | Importer un fichier / Script Python / Créer un site / Supprimer l'étiquette / Terminer la tâche |
| Boolean Math / Mail received (trigger) | Math booléenne / Courriel reçu |
| (, from here down) | |
| Read Document / Write Document / Convert Document | Lire le document / Écrire le document / Convertir le document |
| Read Spreadsheet / Write Spreadsheet / Spreadsheet Info | Lire la feuille de calcul / Écrire la feuille de calcul / Infos de la feuille de calcul |
| Set Cells / Add Sheet / Delete Sheet / Insert Rows or Columns / Delete Rows or Columns / Recalculate | Définir des cellules / Ajouter une feuille / Supprimer une feuille / Insérer des lignes ou des colonnes / Supprimer des lignes ou des colonnes / Recalculer |
| Parse CSV / Chart | Analyser le CSV / Graphique |
| System State / Show / Wait For | État du système / Afficher / Attendre |
| Index Switch / Menu Switch | Commutateur d'index / Commutateur de menu |
| Relate Records / Unrelate / Get Related | Relier des enregistrements / Délier / Obtenir les liés |
| Publish Page / Unpublish Page / Move Page | Publier la page / Dépublier la page / Déplacer la page |
| Rename Item Field / Describe Asset | Renommer le champ d'élément / Décrire l'actif |
| Rotate SSH Key / Remove Public Key | Faire tourner la clé SSH / Retirer la clé publique |
| Surface Material / Load Material / Save Material | Matériau de surface / Charger un matériau / Enregistrer le matériau |
| Evaluate on Domain / Change Transitions | Évaluer sur le domaine / Modifier les transitions |
| Draw Annotations / Read Annotations / Write Annotations | Dessiner les annotations / Lire les annotations / Écrire les annotations |
| Empty Video Latent / Summarize Text / Web Search | Latent vidéo vide / Résumer le texte / Recherche Web |
| Render with Blender / Export with Blender / Run Script in Blender (workflows) | Rendre avec Blender / Exporter avec Blender / Exécuter un script dans Blender |
| List / Get / Create / Update / Delete Theme, Duplicate Theme | Lister / Obtenir / Créer / Mettre à jour / Supprimer le thème, Dupliquer le thème |
| (, from here down) | |
| Embed | Calculer le plongement |
| (, from here down) | |
| Load Background / Depth / Segment / Speech Model | Charger un modèle d'arrière-plan / de profondeur / de segmentation / de parole |
| Load Face Detector / Load Face Restorer | Charger un détecteur de visages / Charger un restaurateur de visages |
| Empty Latent / VAE Encode / Basic Scheduler / Random Noise | Latent vide / Encoder le VAE / Planificateur de base / Bruit aléatoire |
| Pull Container Image / Get Layout / List Nodes / Find Anything | Récupérer une image de conteneur / Obtenir la mise en page / Lister les nœuds / Tout trouver |
| Images to Video (Media step) / Speed / Concatenate / Filter / Transform | Images vers vidéo / Vitesse / Concaténer / Filtre / Transformer |
| (, from here down) | |
| Add / Change / Remove / Test MCP Server; Sign In to / Sign Out of MCP Server | Ajouter un serveur MCP / Modifier le serveur MCP / Retirer le serveur MCP / Tester le serveur MCP; Se connecter au serveur MCP / Se déconnecter du serveur MCP |
| Create / Update / Delete Agent; List Agents; Agent Size; Agent Tool; Set Agent Picture | Créer un agent / Mettre à jour l'agent / Supprimer l'agent; Lister les agents; Taille de l'agent; Agent comme outil; Définir l'image de l'agent |
| Create / Get / Update / Delete Skill; List Skills; Join Skills / Join Tools | Créer une compétence / Obtenir la compétence / Mettre à jour la compétence / Supprimer la compétence; Lister les compétences; Joindre les compétences / Joindre les outils |
| Skills from Catalogue / Tools from Catalogue / Tools from Category; List MCP Servers | Compétences d'un catalogue / Outils d'un catalogue / Outils d'une catégorie; Lister les serveurs MCP |
| Describe Node / Run Node | Décrire un nœud / Exécuter un nœud |
| Add / Change / Remove / Test Connection; List Connections; Model Connection | Ajouter une connexion / Modifier la connexion / Retirer la connexion / Tester la connexion; Lister les connexions; Connexion du modèle |
| Create / Update / Delete Model Profile; List Model Profiles | Créer un profil de modèle / Mettre à jour le profil de modèle / Supprimer le profil de modèle; Lister les profils de modèle |
| Pull / Import / Load / Unload / Delete Model; Discard Download; Loaded Models; Model Files | Récupérer un modèle / Importer un modèle / Charger un modèle / Décharger le modèle / Supprimer le modèle; Abandonner le téléchargement; Modèles chargés; Fichiers de modèles |
| Model Info / Image Model Info / Model Settings / Set Model Settings / Set Model Notes / Set Default Model / Default Models | Infos du modèle / Infos du modèle d'image / Réglages du modèle / Définir les réglages du modèle / Définir les notes du modèle / Définir le modèle par défaut / Modèles par défaut |
| Install / Remove Runtime; List Runtimes | Installer l'environnement d'exécution / Retirer l'environnement d'exécution; Lister les environnements d'exécution |
| Classify / Similarity / Count Tokens / Context Window | Classer / Similarité / Compter les jetons / Fenêtre de contexte |
| History to Text / Join Messages / Last Message / Split History / Summary Message | Historique vers texte / Joindre les messages / Dernier message / Scinder l'historique / Message de résumé |
| Add Catalogue / Delete / Move / Rename Catalogue / Move to Catalogue; List Catalogues | Ajouter un catalogue / Supprimer le catalogue / Déplacer le catalogue / Renommer le catalogue / Déplacer vers un catalogue; Lister les catalogues |
| Change / Remove Asset Library; List Asset Libraries; List Assets; Append Asset | Modifier la bibliothèque d'actifs / Retirer la bibliothèque d'actifs; Lister les bibliothèques d'actifs; Lister les actifs; Ajouter l'actif à la suite |
| Get Asset Content / Set Asset Metadata / Set Asset Preview | Obtenir le contenu de l'actif / Définir les métadonnées de l'actif / Définir l'aperçu de l'actif |
| Create / Update / Delete / Enable / Run Automation; List Automations | Créer une automatisation / Mettre à jour l'automatisation / Supprimer l'automatisation / Activer l'automatisation / Exécuter l'automatisation; Lister les automatisations |
| New Chat / Get Chat / Update Chat / Delete Chat; List Chats; Send to Agent; Set Chat Picture | Nouvelle discussion / Obtenir la discussion / Mettre à jour la discussion / Supprimer la discussion; Lister les discussions; Envoyer à l'agent; Définir l'image de la discussion |
| New / Update / Delete Chat Folder; List Chat Folders; Move Chat to Folder | Nouveau dossier de discussions / Mettre à jour le dossier de discussions / Supprimer le dossier de discussions; Lister les dossiers de discussions; Déplacer la discussion dans un dossier |
| Search Chat History / Clear Old Branches / Clear Temporary Chats / Keep Widget from Chat | Chercher dans l'historique des discussions / Effacer les anciennes branches / Effacer les discussions temporaires / Garder le widget de la discussion |
| Add / Change Account; List Accounts; Sign In to Account | Ajouter un compte / Modifier le compte; Lister les comptes; Se connecter au compte |
| Create / Delete Address Book, Calendar, Contact, Event, Mail Folder | Créer un carnet d'adresses, un calendrier, un contact, un événement, un dossier de courriel / Supprimer le carnet d'adresses, le calendrier, le contact, l'événement, le dossier de courriel |
| Delete Group / Delete Messages / Export Calendar / Export Contacts / Find Contacts / Agenda | Supprimer le groupe / Supprimer les messages / Exporter le calendrier / Exporter les contacts / Trouver des contacts / Agenda |
| named in descriptions, not yet labelled: List Calendars / Address Books / Mail Folders / Events, Get Message / Contact, Update Messages, Set Variable, Search Records by Vector, List Runs / Projects, Update Layout, Set Page's Site | Lister les calendriers / les carnets d'adresses / les dossiers de courriel / les événements, Obtenir le message / le contact, Mettre à jour les messages, Définir la variable, Chercher des enregistrements par vecteur, Lister les exécutions / les projets, Mettre à jour la mise en page, Définir le site de la page |
| (, from here down) | |
| Get Contact / Event / Message; Group Contacts; Import Calendar / Contacts; Remove Account; Rename Group / Mail Folder | Obtenir le contact / l'événement / le message; Grouper les contacts; Importer un calendrier / des contacts; Retirer le compte; Renommer le groupe / le dossier de courriel |
| Sync Address Book / Calendar / Mail; Test Account; Update Address Book / Calendar / Contact / Event | Synchroniser le carnet d'adresses / le calendrier / le courriel; Tester le compte; Mettre à jour le carnet d'adresses / le calendrier / le contact / l'événement |
| Frame / Reroute; Check Dashboard Wires; Create / Delete / Get / Update Dashboard; List Dashboards; Set Dashboard Picture | Cadre / Réacheminement; Vérifier les fils du tableau de bord; Créer un tableau de bord / Supprimer le tableau de bord / Obtenir le tableau de bord / Mettre à jour le tableau de bord; Lister les tableaux de bord; Définir l'image du tableau de bord |
| JSON to String / Parse JSON / Parse List / Filter Rows / Sort Rows / Get Column / Get JSON Value / Set JSON Value / Remove JSON Value / Get List Item / List Length / Join Lists / Make List / Make Object / Merge Objects / Separate Object | JSON vers chaîne / Analyser le JSON / Analyser la liste / Filtrer les lignes / Trier les lignes / Obtenir la colonne / Obtenir la valeur JSON / Définir la valeur JSON / Retirer la valeur JSON / Obtenir l'élément de liste / Longueur de la liste / Joindre les listes / Créer une liste / Créer un objet / Fusionner les objets / Séparer l'objet |
| Create Table / Delete Record / Delete Table / Export / Import Database / Get Record / List Records / List Tables / Replace Record / Search Records / Update Record / Execute | Créer une table / Supprimer l'enregistrement / Supprimer la table / Exporter la base de données / Importer une base de données / Obtenir l'enregistrement / Lister les enregistrements / Lister les tables / Remplacer l'enregistrement / Chercher des enregistrements / Mettre à jour l'enregistrement / Exécuter |
| Add Sheet / Encrypt PDF / Extract Pages / Fill PDF Form / Read PDF Form / Merge PDFs / Rotate Pages / Set PDF Metadata / Split PDF | Ajouter une feuille / Chiffrer le PDF / Extraire des pages / Remplir le formulaire PDF / Lire le formulaire PDF / Fusionner des PDF / Pivoter les pages / Définir les métadonnées du PDF / Scinder le PDF |
| Compress / Extract / Encrypt / Decrypt / Copy, Move, Delete File or Folder / Make Folder / File Info / Hash File / Save JSON | Compresser / Extraire / Chiffrer / Déchiffrer / Copier, Déplacer, Supprimer un fichier ou un dossier / Créer un dossier / Infos du fichier / Hacher le fichier / Enregistrer le JSON |
| Add / Delete / Get / Update Font; List Fonts; Remove Font File; Get Environment Variable (named in text) | Ajouter une police / Supprimer la police / Obtenir la police / Mettre à jour la police; Lister les polices; Retirer le fichier de police; Obtenir la variable d'environnement |
| Cone / Cylinder / Grid / Ico Sphere / Mesh Circle; Set Shade Smooth's Shade Smooth; Translate Instances | Cône / Cylindre / Grille / Icosphère / Cercle de maillage; Ombrage lisse; Translater les instances |
| (, from here down) | |
| Git Clone / Commit / Diff / Log / Pull / Push / Status / Switch Branch | Git : cloner / Git : commit / Git : diff / Git : journal / Git : tirer / Git : pousser / Git : état / Git : changer de branche |
| Barcode / Read Barcode | Code-barres / Lire un code-barres |
| Create / Delete / Update Layout; List Layouts | Créer une mise en page / Supprimer la mise en page / Mettre à jour la mise en page; Lister les mises en page |
| Delete Image / Update Image | Supprimer l'image / Mettre à jour l'image |
| First Non-Empty / For Each Input / For Each Output / For Each Zone | Premier non vide / Entrée Pour chaque / Sortie Pour chaque / Zone Pour chaque |
| Repeat Input / Repeat Output / Repeat Zone; State Input / State Zone | Entrée de répétition / Sortie de répétition / Zone de répétition; Entrée d'état / Zone d'état |
| MaterialX: Colour Correct, Combine 2/3/4, HSV Adjust, HSV to RGB, Height to Normal, Hex-Tiled Image / Normal Map, Cell Noise 2D/3D, Circle, Cloverleaf, Crosshatch, Flake2d/3d, Fractal 2D/3D, If Equal / If Greater / If Greater or Equal, Disjoint Over, Burn, Dodge, Bump, Blur | Correction des couleurs, Combiner 2/3/4, Ajuster TSV, TSV vers RVB, Hauteur vers normale, Image / Carte de normales en tuiles hexagonales, Bruit cellulaire 2D/3D, Cercle, Trèfle, Hachures croisées, Paillettes 2D/3D, Fractal 2D/3D, Si égal / Si plus grand / Si plus grand ou égal, Par-dessus disjoint, Densité couleur +, Densité couleur -, Relief, Flou |
| (, from here down) | |
| MaterialX: Ramp 4 / Ramp Left Right / Ramp Top Bottom, Split Left Right / Top Bottom, Separate 2/3/4, Place 2D, Rotate 2D/3D, Transform Normal / Point / Vector, Tiled Image / Cloverleafs / Hexagons, Triplanar Projection, Unified Noise 2D/3D, Worley Noise 2D/3D, Safe Power, Premultiply / Unpremultiply, Random Colour / Float, Standard Surface, OpenPBR Surface, Surface Unlit, glTF PBR / Image / Colour Image / Normal Map | Dégradé 4 / Dégradé gauche droite / Dégradé haut bas, Séparation gauche droite / haut bas, Séparer 2/3/4, Placer en 2D, Pivoter en 2D/3D, Transformer la normale / le point / le vecteur, Image en tuiles / Trèfles en mosaïque / Hexagones en mosaïque, Projection triplanaire, Bruit unifié 2D/3D, Bruit de Worley 2D/3D, Puissance sûre, Prémultiplier / Déprémultiplier, Couleur aléatoire / Flottant aléatoire, Surface standard, Surface OpenPBR, Surface non éclairée, PBR glTF / Image glTF / Image couleur glTF / Carte de normales glTF |
| Integer Math / Combine XYZ / Separate XYZ | Math entière / Combiner XYZ / Séparer XYZ |
| Load Media / Media Info / Sequence Info / Images to Video / Replace Audio | Charger un média / Infos du média / Infos de la séquence / Images vers vidéo / Remplacer l'audio |
| Add Marker / Add Strip / Add Transition; Change Markers / Strips / Sequence; Remove Markers / Strips / Transitions; Split Strips | Ajouter un marqueur / Ajouter une bande / Ajouter une transition; Modifier les marqueurs / Modifier les bandes / Modifier la séquence (every Change node is « Modifier »); Retirer les marqueurs / les bandes / les transitions; Scinder les bandes |
| Create / Get / Update / Delete Project; List Projects; List Project Items; Add to / Remove from Project | Créer un projet / Obtenir le projet / Mettre à jour le projet / Supprimer le projet; Lister les projets; Lister les éléments du projet; Ajouter au projet / Retirer du projet |
| Create / Get / Update / Delete / Export / Fill Prompt; List Prompts; Format String (named in text) | Créer une invite / Obtenir l'invite / Mettre à jour l'invite / Supprimer l'invite / Exporter l'invite / Remplir l'invite; Lister les invites; Formater la chaîne |
| Export Backup / Share Assets / Inspect Package; List / Forget / Remove / Reset Import; List Trusted Signers / Remove Trusted Signer | Exporter une sauvegarde / Partager des actifs / Inspecter le paquet; Lister les importations / Oublier l'importation / Retirer l'importation / Réinitialiser l'importation; Lister les signataires approuvés / Retirer le signataire approuvé |
| Get Site / List Sites (named in text) | Obtenir le site / Lister les sites |
| (, from here down) | |
| Update Site / Move Post / New Page / Publish Again / Published Posts / Rename Tag / Unpublish Post / Set Page Order / Set Page's Parent / Set Visibility | Mettre à jour le site / Déplacer le billet / Nouvelle page / Publier à nouveau / Billets publiés / Renommer l'étiquette / Dépublier le billet / Définir l'ordre de la page / Définir le parent de la page / Définir la visibilité |
| About JIG / Log / Cancel Run / Run Next / Clear Cache / Container Status | À propos de JIG / Journaliser / Annuler l'exécution / Exécuter ensuite / Vider le cache / État des conteneurs |
| Create / Inspect / Remove / List Container(s), Container Image(s), Container Network(s), Container Volume(s); Prune Container Images / Volumes | Créer un conteneur / un réseau de conteneurs / un volume de conteneurs; Inspecter le conteneur / l'image de conteneur / le réseau de conteneurs / le volume de conteneurs; Retirer le conteneur / l'image de conteneur…; Lister les conteneurs / les images de conteneurs…; Élaguer les images / les volumes de conteneurs |
| Connect Container to Network / Disconnect Container from Network / Read Container Logs / Run in Container / Start / Stop Stack | Connecter le conteneur au réseau / Déconnecter le conteneur du réseau / Lire les journaux du conteneur / Exécuter dans le conteneur / Démarrer / Arrêter la pile |
| Create / Delete / Edit / Import SSH Key; List SSH Keys; Get Public Key; Add / List / Remove Known Host(s); Dismiss Notifications | Créer une clé SSH / Supprimer la clé SSH / Modifier la clé SSH / Importer une clé SSH; Lister les clés SSH; Obtenir la clé publique; Ajouter un hôte connu / Lister les hôtes connus / Retirer l'hôte connu; Ignorer les notifications |
| List / Set / Remove / Reset Environment Variable(s) | Lister les variables d'environnement / Définir / Retirer / Réinitialiser la variable d'environnement |
| Create / Get / Update / Delete / Run Task; Create / Update / Delete / Sync Task List; List Tasks / Task Lists; Update / Delete Tasks | Créer une tâche / Obtenir la tâche / Mettre à jour la tâche / Supprimer la tâche / Exécuter la tâche; Créer une liste de tâches / Mettre à jour / Supprimer / Synchroniser la liste de tâches; Lister les tâches / les listes de tâches; Mettre à jour / Supprimer les tâches |
| Change Case / Filter by Regex / Find in String / Hash Text / Join Strings / Match Regex / Repeat / Replace / Slice / Split / Trim String / Split into Chunks / Special Character / String Length / String to Value / Value to String | Modifier la casse / Filtrer par regex / Trouver dans la chaîne / Hacher le texte / Joindre les chaînes / Faire correspondre la regex / Répéter / Remplacer / Découper / Scinder / Rogner la chaîne / Scinder en morceaux / Caractère spécial / Longueur de la chaîne / Chaîne vers valeur / Valeur vers chaîne |
| Create Theme (named) | Créer un thème |
| Combine / Format / Parse / Separate Date; Current Time; Date Difference; Date Math; Utility (category) | Combiner / Formater / Analyser / Séparer la date; Heure actuelle; Différence de dates; Calcul de dates; Utilitaire |
| Get / List / Run / Delete / Export / Lock / Save Workflow(s); List Defaults; Revert to Default (node) | Obtenir le flux de travail / Lister les flux de travail / Exécuter / Supprimer / Exporter / Verrouiller / Enregistrer le flux de travail; Lister le contenu par défaut; Restaurer par défaut |
| List Saved Workspaces (and Save / Update / Rename / Delete as their labels) | Lister les espaces de travail enregistrés |

## Socket names in messages

Socket (and menu option) names the engine's messages quote, which the sockets' own labels match. Values the user types (overwrite, rows, relative) stay English.

| English | fr-CA | Node(s), where known |
|---|---|---|
| Amplitude / Frequency / Waveform / Colour (noise) | Amplitude / Fréquence / Forme d'onde / Couleur | Tone, Noise |
| Arguments / Extra Arguments | Arguments / Arguments supplémentaires | Call MCP Tool, Run Command |
| At | À | |
| Axis / Of | Axe / De | |
| Batch Size | Taille de lot | |
| Branch / Message / Mode | Branche / Message / Mode | Git nodes |
| By | Par | |
| Caption | Légende | |
| Changes / Values | Modifications / Valeurs | records |
| Channel / Channels | Canal / Canaux | |
| Compression / Quality / Format | Compression / Qualité / Format | Save Image, Save Media |
| Confidence | Confiance | Segment, face detection |
| Container / File / Video Codec / Hardware | Conteneur / Fichier / Codec vidéo / Matériel | Save Media |
| Count / Items | Nombre / Éléments | |
| Curve | Courbe | RGB Curves |
| Cutoff / Resonance | Coupure / Résonance | audio filters |
| Degrees / Operation / Interpolation | Degrés / Opération / Interpolation | image transforms |
| Delimiter / Rows | Délimiteur / Lignes | CSV, Write Spreadsheet |
| Depth / Resolution | Profondeur / Résolution | |
| Draft / To, Cc, Bcc / Subject / Text / Forward As | Brouillon / À, Cc, Cci / Objet / Texte / Transférer comme | mail nodes |
| Duration / Start / End / Time / Offset | Durée / Début / Fin / Temps / Décalage | media nodes; Time is `node-media` (Extract Frames, the Time node), Heure elsewhere |
| Error Correction / Scale | Correction d'erreur / Échelle | barcodes, rendering |
| Every / Pages Per File / Paths / More | Chaque / Pages par fichier / Chemins / Plus | PDF, frames |
| Exclude Types | Exclure des types | |
| Files | Fichiers | |
| Frame Rate / Rate / Frames | Fréquence d'images / Fréquence / Images | video |
| From / To | Depuis / Vers | Convert Document |
| Gamma | Gamma | |
| Guidance / Guider / Noise / Sigmas / Seed / Steps / Strength | Guidage / Guide / Bruit / Sigmas / Graine / Pas / Force | image generation |
| Image (Apply ControlNet) / Start Image / VAE | Image / Image de départ / VAE | |
| Headers / Query / URL | En-têtes / Requête / URL | HTTP Request |
| If Exists / Overwrite | S'il existe / Écraser | |
| Input / Inputs / List / Object / Option / Options | Entrée / Entrées / Liste / Objet / Option / Options | |
| Key (music) / BPM / Tempo / Steps per Beat / Step Length / Repeat / Length | Tonalité / BPM / Tempo / Pas par temps / Longueur de pas / Répétition / Longueur | music nodes |
| Kind | Genre | |
| Language / Voice | Langue / Voix | Transcribe Audio, Speak Text |
| Loudness / Lyrics | Sonie / Paroles | Generate Music |
| Media (and Media steps' parameters: Factor, Width, Height, Impulse) | Média (Facteur, Largeur, Hauteur, Impulsion) | Media nodes |
| Notes / Sustain | Notes / Maintien | synth |
| On | Activé | |
| On This Machine | Sur cette machine | connections |
| Order / Parameters | Ordre / Paramètres | site and layout nodes |
| Range / Sheet | Plage / Feuille | spreadsheets |
| Run (sequence strip) | Exécution | sequences |
| Safe Search / Time Range | Recherche sécurisée / Période | Web Search |
| Schema | Schéma | Chat (Format) |
| Script / Code | Script / Code | Python Script |
| Settings | Réglages | model settings |
| Shell | Shell (kept) (?) | Run in container |
| Space | Espace | image edits |
| Temperature | Température | White Balance |
| Time (Wait For) / Until a Time (option) / Which | Heure / Jusqu'à une heure / Lesquels | Wait For; event edits |
| Tools | Outils | Agent |
| Volume | Volume | |
| Weight Type / KV Cache Type / Split Mode | Type de poids / Type de cache KV / Mode de division | model loaders, llama.cpp settings |
| Width / Height / X / Y | Largeur / Hauteur / X / Y | |
| Port / Parent / Address | Port / Parent / Adresse | SSH host, folders, site |
| Background / Padding (layout) | Arrière-plan / Marge intérieure | layouts |
| Changes / Fields / Values | Modifications / Champs / Valeurs | Update and Change nodes |
| Context Length / Max Tokens / Profile / Thinking / Effort | Longueur du contexte / Jetons max / Profil / Réflexion / Effort | Chat, Agent, Agent Input |
| From (Convert Document, Context Window; Find Messages' sender) | Depuis; De (`node-mail`) | |
| Keep / Kept / Covers / Summary / Needs / Defaults | Garder / Gardé / Couvre / Résumé / Besoins / Valeurs par défaut | AI nodes |
| Scope / Meaning / Words / Both / Leave Out / Around / Limit / Age | Portée / Sens / Mots / Les deux / Exclure / Autour / Limite / Âge | chat nodes |
| Fresh / Sub Catalogues / Into / Read Only | À neuf / Sous-catalogues / Dans / Lecture seule | |
| Run (an id) / Skip / Queue (Overlap) | Exécution / Ignorer / Mettre en file | automations |
| Build (runtime, About) | Révision | the About JIG node has Version beside it |

## Settled

| English | fr-CA | Notes |
|---|---|---|
| Strength (LoRA adapter in Preferences too) | Force | was « Intensité » in one key |
| To (mail, no context) | À | was « Vers »; node To is « À » too |
| High / Medium / Low (no context: task priority, meter) | Élevé / Moyen / Faible | as the node keys; one gender in a list |
| Revert to Default (File menu and the node) | Restaurer par défaut | |
| shipped skill names (Layouts, Charts, Database…) | kept as shipped | the Skills editor shows them as SKILL.md names them |
| the Content slot (a web template's) | Content | a name matched as typed, like post fields and template parameters (Title, Body, Latest…) |
| Repeat (Layout component), Repeat zone | Répétition, zone de répétition | « Un Répéter » fixed |
| from <node> (where a value comes from) | depuis <node> | never « de Lister… » |
| Draft Description (button) | Rédiger une description | |
| typography | no space before ; ? ! (outside code and character lists); thousands with U+00A0 | |
| Family (a model's; a contact's) | Famille; Nom de famille (context `person`, and `node-person` on the contact nodes) | |
| Frames (a canvas's, the Node Editor's; video) | Cadres; Images (context `video`) | |
| Any (Generate Music's key and language) | Toutes (`node-music`); Tous elsewhere among the nodes | the key's Key is Tonalité (`node-music`) |
| Start (Create Container's switch) | Démarrer (`node-action`); Début elsewhere | |
| built-in theme names (JIG Default, Slate…) | kept as shipped | a theme is named as the user's are |
| machine-translation note (Preferences › Interface › Translation) | Cette traduction a été faite par machine… | |
