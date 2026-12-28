# Carnet du projet

Ce carnet est public. Il raconte le projet à ceux qui le reprennent, humains ou IA. N'y écris rien de personnel : ni nom, ni projet, ni chemin d'un vrai Mac.

## Le but
Montrer ce qu'il reste sur tes abonnements IA (Claude, Antigravity, Copilot) et à quoi ils ont servi. Tout reste sur ton Mac. Pour des étudiants et des curieux qui n'ouvrent jamais le terminal une fois l'installation faite.

## Choix faits, et pourquoi
- **Vie privée d'abord.** Le collecteur ouvre les journaux des IA et n'en garde que des compteurs, des dates, des noms de modèles et de dossiers. Jamais le texte des conversations. Seule exception : le titre donné à une conversation Claude. Le tableau n'envoie rien sur Internet ; c'est CodexBar qui interroge les comptes.
- **Les noms de projets restent sur le Mac.** `pour_iphone()` liste à la main ce qui peut sortir. Ne jamais y recopier tout le dictionnaire. Le fond d'écran non plus n'affiche aucun nom : tout le monde le voit.
- **Aucune dépendance.** Le Python du Mac, une page HTML, un petit programme Swift. Rien à mettre à jour.
- **CodexBar lit les quotas.** Il sait déjà le faire pour des dizaines d'IA. On ne recopie que les compteurs, jamais le compte ni l'adresse.
- **La page marche ouverte depuis le disque**, sans serveur. Elle recharge donc `donnees.js` comme un script.
- **Les couleurs disent le niveau** : turquoise plein, vert, jaune vers le tiers, orange sur la réserve, rouge vide. Le chiffre est toujours écrit à côté.

## Comment tester
`/usr/bin/python3 -m unittest` (le Python du Mac, celui de la mise à jour automatique), `node --test`, et `swiftc -typecheck -swift-version 5 resume.swift`.
En ligne : CircleCI (Linux, `ci.sh`) d'abord, GitHub en réserve. Chacun n'écoute que ses branches `ci/<service>/…`. GitHub teste aussi sur un vrai Mac à chaque demande de fusion et sur `main`.
Pour voir la page sans rien installer : ouvrir `index.html?demo` (faux chiffres de `demo.js`).

## Pièges déjà rencontrés
- macOS retient pour toujours le premier logo vu pour un identifiant d'application. Changer de logo oblige à changer d'identifiant.
- macOS protège le Bureau des programmes lancés en arrière-plan : `installer.sh` copie donc tout dans `~/Library/Application Support/Tableau quotas`.
- Deux alertes au même identifiant : la seconde remplace la première sans bannière.
- Tout texte qui change au survol du graphique doit garder une hauteur fixe, sinon les barres bougent sous la souris.
- Linux ne connaît pas la date de création d'un fichier (`st_birthtime`). Le tableau ne sert que sur Mac, mais ses tests doivent passer sous Linux aussi.
- Après un changement de prix dans `PRIX`, effacer `memoire.db` pour tout recalculer.

## En cours
Rien.

## À faire
- [ ] Ajouter Codex (ChatGPT) : CodexBar sait le lire, il manque une ligne dans `FOURNISSEURS` et deux dans `QUOTAS`, à vérifier avec un vrai compte.
- [ ] Traduire la page en anglais.
- [ ] Essayer le bloc iPhone sur un vrai iPhone.
- [ ] Si le journal d'Antigravity ou de Copilot est vidé puis réécrit au même endroit, deux réponses peuvent être confondues. Jamais vu : ces outils créent un fichier par conversation.
- [ ] Vitesse : `donnees.js` garde tout l'historique. Au bout de quelques années, il faudra regrouper les vieux mois.
- [ ] Vitesse : `lire_opencode()` relit toute la table à chaque relevé. Sans importance sous quelques milliers de messages.

## Fait
- Première version publique : exemple avec des chiffres inventés, mode d'emploi, licence, installation qui explique ce qui manque, écrans adaptés à ceux qui n'ont pas toutes les IA. Relue par Copilot, Vibe et OpenCode.
- Page complète, résumé du fond d'écran avec alertes, bloc iPhone, mise à jour toutes les dix minutes.
