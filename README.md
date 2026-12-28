# Tableau quotas

**Combien il te reste sur Claude, Gemini et Copilot, d'un coup d'œil. Gratuit, sans compte à créer, et tes données restent sur ton Mac.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/sombre.jpg">
  <img src="images/clair.jpg" alt="La page avec des chiffres inventés : un réservoir par quota, qui se vide et change de couleur, puis l’utilisation des trente derniers jours">
</picture>

*In English: a macOS dashboard that shows what is left of your AI coding plans (Claude, Antigravity, Copilot) and what you spent them on. No account, no telemetry: your data stays on your Mac. The interface is in French; a translation is welcome.*

## Ce que ça fait

- **Des réservoirs** qui se vident : turquoise quand c'est plein, orange sur la réserve, rouge quand c'est vide.
- **Un conseil** en une phrase : continue, ralentis, ou passe à une autre IA.
- **Une prévision** : à ce rythme, à quelle heure tu seras à sec.
- **Où c'est parti** : par jour, par projet, par modèle, et les conversations les plus gourmandes.
- **Sur le fond d'écran**, un résumé toujours visible, et une alerte quand un quota passe sous 20 %.
- **Sur l'iPhone**, un bloc pour l'écran d'accueil, avec l'app gratuite Scriptable. Pas encore essayé sur un vrai iPhone.

## Voir sans installer

Télécharge le dossier (bouton **Code**, puis **Download ZIP**), ouvre `index.html` et clique sur « Voir un exemple ».

## Installer

Il faut un Mac et deux outils gratuits :

1. Les outils d'Apple :
   ```bash
   xcode-select --install
   ```
2. [CodexBar](https://codexbar.app), qui lit les quotas. Ouvre-le une fois et connecte tes IA :
   ```bash
   brew install --cask codexbar
   ```

Puis, dans le dossier du tableau :

```bash
zsh installer.sh
```

Le résumé apparaît sur le fond d'écran. Clique dessus pour ouvrir la page. Les chiffres se mettent à jour toutes les dix minutes.

Pour tout arrêter :

```bash
zsh installer.sh --retirer
```

Tes chiffres restent dans `~/Library/Application Support/Tableau quotas`. Supprime ce dossier pour tout effacer.

## Ce qu'il lit, et ce qui sort de ton Mac

| | |
|---|---|
| **Il ouvre** | Les journaux que tes IA gardent déjà sur ton Mac, et les pourcentages donnés par CodexBar. |
| **Il en garde** | Les compteurs, les dates, le nom des modèles, le nom des dossiers et les titres que tu as donnés à tes conversations Claude. Jamais le texte des conversations. |
| **Il envoie** | Rien, sauf si tu utilises le bloc iPhone : tes pourcentages passent alors par ton iCloud, sans aucun nom de projet. |

Pour connaître tes pourcentages, il faut bien demander à Claude, Google et GitHub. C'est CodexBar qui le fait, avec les comptes que tu y connectes. C'est un autre projet open source, avec ses propres règles.

Le prix affiché n'est pas une facture. C'est ce que tu aurais payé sans abonnement, aux tarifs publics de décembre 2026.

## Quelles IA

| | Quota restant | Utilisation |
|---|---|---|
| Claude | oui | oui |
| Antigravity (Gemini et Claude) | oui | oui |
| GitHub Copilot | oui | oui |
| OpenCode | | oui |
| Codex (ChatGPT) | à faire | à faire |

## Aider

Une idée, un bug : ouvre une *issue*, même sans savoir coder. Pour proposer du code, lis d'abord le [carnet du projet](.atelier/carnet.md) : il explique les choix, les pièges et ce qui reste à faire. Aucune bibliothèque à installer, et trois commandes pour tester :

```bash
/usr/bin/python3 -m unittest
```

```bash
node --test
```

```bash
swiftc -typecheck -swift-version 5 resume.swift
```

Ce projet a été écrit avec des IA (surtout Claude), puis relu par d'autres.

## Licence

[MIT](LICENSE) : utilise, modifie et partage librement. Projet indépendant, sans lien avec Anthropic, Google, GitHub ni OpenAI.
