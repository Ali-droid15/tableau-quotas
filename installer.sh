#!/bin/zsh
# Installe ou met à jour le tableau : relevé toutes les 10 minutes et résumé sur le fond d'écran.
# zsh installer.sh --retirer arrête tout et garde les chiffres.
# Copié hors du Bureau, car macOS en protège l'accès aux programmes lancés en arrière-plan.
set -eu
ici=${0:A:h}
la="$HOME/Library/Application Support/Tableau quotas"
agents="$HOME/Library/LaunchAgents"

arreter() { for nom in releve resume; do launchctl bootout "gui/$UID/fr.tableau-quotas.$nom" 2>/dev/null || true; done }
if [[ ${1-} == --retirer ]]; then
  arreter
  rm -f "$agents/fr.tableau-quotas.releve.plist" "$agents/fr.tableau-quotas.resume.plist"
  echo "Retiré. Les chiffres restent dans : $la"
  exit
fi

manque=0
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo "Il manque les outils de compilation Apple (swiftc). Installe-les avec : xcode-select --install" >&2
  manque=1
fi
if [[ ! -d /Applications/CodexBar.app ]]; then
  echo "Il manque CodexBar dans /Applications. Installe-le avec : brew install --cask codexbar (ou sur https://codexbar.app)" >&2
  manque=1
fi
if (( manque )); then exit 1; fi

mkdir -p "$la" "$agents"
# Compilé avant d'arrêter quoi que ce soit : si ça échoue, l'ancienne version continue de tourner
neuf=$(mktemp)
swiftc -O -swift-version 5 "$ici/resume.swift" -o "$neuf"
arreter
# Une vraie application, pour que macOS puisse demander l'accès à iCloud en son nom
app="$la/Tableau quotas.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cat > "$app/Contents/Info.plist" <<'FIN'
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>fr.tableau-quotas.bureau</string><key>CFBundleName</key><string>Tableau quotas</string><key>CFBundleExecutable</key><string>Tableau quotas</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundleIconFile</key><string>logo</string><key>LSUIElement</key><true/>
<key>NSFileProviderDomainUsageDescription</key><string>Pour déposer tes quotas dans le dossier de Scriptable et les voir sur ton iPhone. Aucun nom de projet n’est envoyé.</string>
</dict></plist>
FIN
mv "$neuf" "$app/Contents/MacOS/Tableau quotas"
cp "$ici/logo.icns" "$app/Contents/Resources/"
# Attention : macOS retient pour toujours le premier logo vu pour un CFBundleIdentifier. Changer de logo oblige à changer d'identifiant, donc à redonner les autorisations.
codesign --force --sign - "$app"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$app"
for f in collecteur.py index.html calculs.js verre.js demo.js "Quotas IA.js"; do [[ -e "$ici/$f" ]] && cp "$ici/$f" "$la/"; done

agent() {  # nom, réglages propres, puis la commande
  local nom=$1 reglages=$2; shift 2
  {
    echo '<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>'
    echo "<key>Label</key><string>fr.tableau-quotas.$nom</string><key>RunAtLoad</key><true/>$reglages<key>ProgramArguments</key><array>"
    for mot in "$@"; do echo "<string>$mot</string>"; done
    echo "</array><key>StandardErrorPath</key><string>$la/$nom.log</string></dict></plist>"
  } > "$agents/fr.tableau-quotas.$nom.plist"
  plutil -lint -s "$agents/fr.tableau-quotas.$nom.plist"
  launchctl bootstrap "gui/$UID" "$agents/fr.tableau-quotas.$nom.plist"
}
agent releve "<key>StartInterval</key><integer>600</integer><key>ProcessType</key><string>Background</string><key>LowPriorityIO</key><true/><key>EnvironmentVariables</key><dict><key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>" /usr/bin/python3 "$la/collecteur.py"
agent resume "<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>" "$app/Contents/MacOS/Tableau quotas" "$la"
echo "Installé dans : $la"
