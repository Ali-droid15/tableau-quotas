"""Rassemble les quotas et l'utilisation des IA. Lit des compteurs, des dates et des noms de dossiers, jamais le texte des conversations.

Écrit dans son propre dossier : donnees.js (pour la page du Mac), iphone.json (sans aucun nom), bureau.json (le même, plus les alertes à envoyer et sept jours de totaux) et memoire.db (ce qui est déjà lu).
"""
import json, math, os, re, sqlite3, subprocess, traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

RESERVE = 20  # sous ce pourcentage, alerte
CODEXBAR = "/Applications/CodexBar.app/Contents/Helpers/CodexBarCLI"
FOURNISSEURS = {"claude": "Claude", "antigravity": "Antigravity", "copilot": "Copilot"}
# Où trouver chaque quota dans la réponse de CodexBar. Seuls les compteurs cités ici sont recopiés : jamais le compte ni l'adresse.
QUOTAS = [
    ("claude-5h", "claude", "primary", "Claude, 5 heures"),
    ("claude-semaine", "claude", "secondary", "Claude, semaine"),
    ("gemini-5h", "antigravity", "antigravity-quota-summary-gemini-5h", "Gemini, 5 heures"),
    ("gemini-semaine", "antigravity", "antigravity-quota-summary-gemini-weekly", "Gemini, semaine"),
    ("antigravity-claude-5h", "antigravity", "antigravity-quota-summary-3p-5h", "Claude dans Antigravity, 5 heures"),
    ("antigravity-claude-semaine", "antigravity", "antigravity-quota-summary-3p-weekly", "Claude dans Antigravity, semaine"),
    ("copilot-mois", "copilot", "primary", "Copilot, mois"),
]
# Prix publics du 27 décembre 2026, en dollars par million de tokens : entrée, relecture de mémoire, sortie.
# Le premier nom contenu dans celui du modèle gagne. Après un changement ici, effacer memoire.db pour tout recalculer.
# Sources : platform.claude.com (Pricing), ai.google.dev (Pricing), developers.openai.com (Models).
PRIX = [
    ("-free", 0, 0, 0),
    ("opus-5-5", 4, .2, 20), ("opus-5-6", 4, .2, 20), ("opus-5", 5, .5, 25), ("opus-4-", 5, .5, 25),
    ("sonnet-5-5", 2, .1, 10), ("sonnet-5-6", 2, .1, 10), ("sonnet-5", 2, .2, 10), ("sonnet-4", 3, .3, 15),
    ("haiku-5-5", .1, .01, .5), ("haiku-4-5", 1, .1, 5),
    ("fable-5-2", 8, .2, 40), ("fable-5-1", 10, .25, 50), ("fable-5", 10, 1, 50),
    ("gemini-4-neon", 3, .15, 15), ("gpt-5.3-codex", 1.75, .175, 14), ("gpt-4.1", 2, .5, 8),
]


def prix(modele, neuf=0, relu=0, memoire=0, sortie=0, une_heure=0):
    """Ce que la réponse aurait coûté avec l'API, ou None si le prix du modèle est inconnu."""
    ligne = next((p for p in PRIX if p[0] in modele), None)
    if not ligne:
        return None
    nom, p_neuf, p_relu, p_sortie = ligne
    # Écrire en mémoire coûte 1,25 fois l'entrée, ou 2 fois pour une heure. Seul Claude le facture.
    total = p_neuf * (neuf + (memoire - une_heure) * 1.25 + une_heure * 2) + p_relu * relu + p_sortie * sortie
    if nom == "haiku-5-5" and neuf + relu + memoire > 100_000:
        total *= 5
    return total / 1e6


def nom_modele(brut):
    """claude-haiku-4-5-20251001 devient Haiku 4.5."""
    court = re.sub(r"^claude-|\[.*|-(free|high|medium|low|\d{8})$", "", re.sub(r"\[.*", "", brut))
    return re.sub(r"(\d)-(\d)", r"\1.\2", court).replace("-", " ").title().replace("Gpt", "GPT").replace("Deepseek", "DeepSeek")


def projet(dossier, maison):
    """Le dossier posé sur le Bureau, même si la conversation travaillait dans un sous-dossier."""
    if not dossier:
        return "Sans dossier"
    try:
        morceaux = Path(dossier).relative_to(maison).parts
    except ValueError:
        return Path(dossier).name or "Sans dossier"
    if morceaux and morceaux[0] in ("Desktop", "Documents", "Downloads"):
        morceaux = morceaux[1:]
    return morceaux[0] if morceaux and morceaux[0] != "Library" and morceaux[0][0] != "." else "Sans dossier"


def secondes(date):
    try:
        return int(datetime.fromisoformat(date.replace("Z", "+00:00")).timestamp())
    except (ValueError, AttributeError):
        return None


def heure(d):
    return {0: "minuit", 12: "midi"}.get(d.hour, f"{d.hour} h") if not d.minute else f"{d.hour} h {d.minute:02}"


def moment(date, maintenant, lien="à "):
    """« à 22 h », « jeudi à 22 h » ou « le 1er janvier ». La nuit qui vient compte comme aujourd'hui."""
    d, ici = date.astimezone(), maintenant.astimezone()
    jours = (d.date() - ici.date()).days
    if jours == 0 or (jours == 1 and d.hour < 6):
        return lien + heure(d)
    if jours < 7:
        return f"{('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')[d.weekday()]} {lien}{heure(d)}"
    mois = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
    return f"le {'1er' if d.day == 1 else d.day} {mois[d.month - 1]}"


def recharge(q):
    return datetime.fromisoformat(q["revient"].replace("Z", "+00:00")) if q["revient"] else None


def prevoir(q, maintenant):
    """À quel moment le quota sera vide si le rythme moyen depuis la dernière recharge continue. Rend (date ou None, phrase ou None)."""
    fin = recharge(q)
    if not fin or fin <= maintenant or q["reste"] <= 0:
        return None, None
    duree = timedelta(minutes=q["minutes"] or 30 * 1440)  # Copilot ne donne pas sa durée : un mois
    ecoule = duree - (fin - maintenant)
    if ecoule < duree / 10:
        return None, None  # trop tôt pour connaître le rythme
    utilise = 100 - q["reste"]
    vide = maintenant + ecoule * (q["reste"] / utilise) if utilise > 0 else fin
    if vide >= fin:
        return None, "À ce rythme, tu tiens jusqu’à la recharge"
    return vide, "À ce rythme, vide " + moment(vide + timedelta(minutes=30) - timedelta(minutes=(vide.minute + 30) % 60, seconds=vide.second, microseconds=vide.microsecond), maintenant, "vers ")


def conseiller(quotas, maintenant):
    """Une phrase, d'après les quotas seulement : elle part aussi sur l'iPhone, donc jamais de nom de projet."""
    groupes = {}
    for q in quotas:
        fin = recharge(q)
        plein = fin and fin <= maintenant  # rechargé depuis le dernier relevé
        groupes.setdefault(q["nom"].split(", ")[0], []).append({**q, "reste": 100 if plein else q["reste"]})
    claude = groupes.pop("Claude", None)
    if not claude:
        return None
    niveaux = {nom: min(q["reste"] for q in g) for nom, g in groupes.items()}
    relais = max(niveaux, key=niveaux.get, default=None)
    reste_relais = math.floor(niveaux[relais]) if relais else 0
    vers = f"{relais} ({reste_relais} %)" if reste_relais >= 5 else None
    vides = [q for q in claude if q["reste"] < 1]
    if vides:
        retour = max((recharge(q) for q in vides if q["revient"]), default=None)
        debut = f"Claude est vide jusqu’à {moment(retour, maintenant, '')}" if retour else "Claude est vide"
        aussi = ", et les autres IA aussi" if relais else ""
        return {"etat": "stop", "texte": f"{debut}. Passe à {relais}, il lui reste {reste_relais} %." if vers else f"{debut}{aussi}. C’est le moment d’une pause."}
    if min(q["reste"] for q in claude) < RESERVE:
        return {"etat": "attention", "texte": "Claude est sur la réserve. Garde-le pour l’important" + (f" et confie le reste à {vers}." if vers else ".")}
    for q in reversed(claude):  # la semaine d'abord : c'est elle qui bloque le plus longtemps
        vide, phrase = prevoir(q, maintenant)
        if vide and recharge(q) - vide >= timedelta(minutes=(q["minutes"] or 30 * 1440) / 5):  # vide juste avant la recharge : sans importance
            sujet = "ta semaine de Claude sera vide" if q["id"] == "claude-semaine" else "Claude sera vide"
            return {"etat": "attention", "texte": phrase.replace("vide", sujet, 1) + (f". Confie les petites tâches à {vers}." if vers else ".")}
    semaine = claude[-1]
    if semaine["id"] == "claude-semaine" and semaine["reste"] >= 40 and semaine["revient"] and timedelta(0) < recharge(semaine) - maintenant < timedelta(days=1):
        return {"etat": "ok", "texte": f"Ta semaine de Claude se recharge {moment(recharge(semaine), maintenant)} et il te reste {math.floor(semaine['reste'])} %. C’est le moment des gros travaux."}
    return {"etat": "ok", "texte": "Tu as de la marge : continue avec Claude."}


def conseil_modele(prix_par_modele):
    total = sum(prix_par_modele.values())
    part = 100 * sum(p for m, p in prix_par_modele.items() if m.startswith("Opus")) / total if total else 0
    if part < 90:
        return None
    return {"etat": "ok", "texte": f"Sur 7 jours, {math.floor(part)} % du poids de Claude vient d’Opus. Sonnet pèse deux fois moins et suffit pour les petites tâches."}


# Mêmes couleurs que la page (teinte() dans calculs.js), calculées ici pour le fond d'écran et l'iPhone, qui ne connaissent pas oklch.
TEINTES = [(0, 25), (10, 40), (20, 60), (35, 86), (55, 128), (80, 163), (100, 195)]


def teinte(reste):
    p = min(100, max(0, reste))
    (p0, t0), (p1, t1) = next((a, b) for a, b in zip(TEINTES, TEINTES[1:]) if p <= b[0])
    return t0 + (t1 - t0) * (p - p0) / (p1 - p0)


def hexa(l, c, h):
    """oklch vers #rrvvbb, formules de la norme CSS Color 4."""
    a, b = c * math.cos(math.radians(h)), c * math.sin(math.radians(h))
    x, y, z = (l + .3963377774 * a + .2158037573 * b) ** 3, (l - .1055613458 * a - .0638541728 * b) ** 3, (l - .0894841775 * a - 1.291485548 * b) ** 3
    lineaire = (4.0767416621 * x - 3.3077115913 * y + .2309699292 * z, -1.2684380046 * x + 2.6097574011 * y - .3413193965 * z, -.0041960863 * x - .7034186147 * y + 1.707614701 * z)
    return "#" + "".join(f"{round(255 * min(1, max(0, 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))):02x}" for v in lineaire)


def couleurs(reste):
    t = teinte(reste)
    p = t + (13 if t > 110 else -18)
    return {"clair": [hexa(.88, .115, t), hexa(.77, .13, p)], "sombre": [hexa(.56, .14, t), hexa(.41, .12, p)]}


def ciel(quotas):
    """Le fond de l'iPhone : bleu quand Claude est plein, coucher de soleil quand il se vide, comme la page."""
    s = 1.6 * (100 - min((q["reste"] for q in quotas if q["ia"] == "Claude"), default=100))
    return [hexa(.95, .035, 225 + s), hexa(.88, .08, 220 + s), hexa(.82, .11, 262 + s)]


def interroger_codexbar():
    def un(f):
        try:
            return json.loads(subprocess.run([CODEXBAR, "usage", "--provider", f, "--format", "json"], capture_output=True, timeout=90).stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
    with ThreadPoolExecutor() as ex:
        return dict(zip(FOURNISSEURS, ex.map(un, FOURNISSEURS)))


def lire_quotas(base, reponses, maintenant):
    """Met à jour les quotas connus. Rend aussi les IA qui n'ont pas répondu (leur dernier chiffre reste affiché) et les alertes à envoyer."""
    pannes, alertes = [], []
    connus = {id: json.loads(contenu) for id, contenu in base.execute("select id, contenu from quotas")}
    for f, ia in FOURNISSEURS.items():
        usage = next((r["usage"] for r in reponses.get(f) or [] if isinstance(r, dict) and r.get("usage")), None)
        if not usage:
            if any(q["ia"] == ia for q in connus.values()):
                pannes.append(ia)
            continue
        fenetres = {**usage, **{x["id"]: x["window"] for x in usage.get("extraRateWindows") or []}}
        for id, fournisseur, cle, nom in QUOTAS:
            w = fenetres.get(cle)
            if fournisseur != f:
                continue
            if not w or w.get("usedPercent") is None:
                if id in connus and ia not in pannes:
                    pannes.append(ia)  # l'ancien chiffre reste affiché : il faut le dire
                continue
            reste, avant = max(0, round(100 - w["usedPercent"], 1)), connus.get(id, {}).get("bas", False)
            # Une fois sur la réserve, on attend 80 % pour dire « rechargé » : pas d'alerte à chaque aller-retour autour de 20 %
            bas = reste < RESERVE or (avant and reste < 80)
            q = {"id": id, "ia": ia, "nom": nom, "reste": reste, "revient": w.get("resetsAt"), "minutes": w.get("windowMinutes"), "releve": usage.get("updatedAt"), "bas": bas}
            if bas and not avant:
                alertes.append([f"{nom} : plus que {math.floor(reste)} %", f"Se recharge {moment(recharge(q), maintenant)}." if q["revient"] else ""])
            elif avant and not bas:
                alertes.append([f"{nom} : c’est rechargé", f"Il te reste {math.floor(reste)} %."])
            connus[id] = q
            base.execute("replace into quotas values(?,?)", (id, json.dumps(q)))
    quotas = [{**connus[q[0]], "prevision": prevoir(connus[q[0]], maintenant)[1], "couleurs": couleurs(connus[q[0]]["reste"])} for q in QUOTAS if q[0] in connus]
    return quotas, pannes, alertes


def lignes_nouvelles(base, fichier):
    """Les lignes ajoutées depuis la dernière lecture, avec leur position. Une ligne pas encore finie attend la prochaine fois."""
    chemin = str(fichier)
    debut = (base.execute("select position from fichiers where chemin=?", (chemin,)).fetchone() or [0])[0]
    try:
        taille = fichier.stat().st_size
    except FileNotFoundError:
        return
    if taille == debut:
        return
    position = debut if taille > debut else 0
    try:
        f = open(fichier, "rb")
    except FileNotFoundError:
        return
    with f:
        f.seek(position)
        for ligne in f:
            if not ligne.endswith(b"\n"):
                break
            yield position, ligne
            position += len(ligne)
    base.execute("replace into fichiers values(?,?)", (chemin, position))


def en_json(ligne):
    try:
        o = json.loads(ligne)
        return o if isinstance(o, dict) else {}
    except ValueError:
        return {}


def noter(base, id, quand, ia, projet, modele, conversation, reponses=1, une_heure=0, **jetons):
    """La même réponse peut être écrite plusieurs fois, avec des compteurs qui montent : on garde le plus haut."""
    if quand is None:
        return
    neuf, relu, memoire, sortie = (jetons.get(k) or 0 for k in ("neuf", "relu", "memoire", "sortie"))
    base.execute("""insert into reponses values(?,?,?,?,?,?,?,?,?,?,?,?) on conflict(id) do update set neuf=max(neuf, excluded.neuf), relu=max(relu, excluded.relu),
        memoire=max(memoire, excluded.memoire), sortie=max(sortie, excluded.sortie), prix=max(prix, excluded.prix)""",
                 (id, quand, ia, projet, nom_modele(modele), conversation, reponses, neuf, relu, memoire, sortie, prix(modele, neuf, relu, memoire, sortie, une_heure)))


def lire_claude(base, maison):
    # les plus anciens d'abord : une conversation copiée garde le projet de l'original
    def naissance(f):
        try:
            s = f.stat()
            return getattr(s, "st_birthtime", s.st_ctime)  # Linux, où tournent les tests en ligne, n'a pas la date de création
        except FileNotFoundError:  # conversation supprimée pendant le relevé
            return 0
    for f in sorted(maison.glob(".claude/projects/**/*.jsonl"), key=naissance):
        for _, l in lignes_nouvelles(base, f):
            if b'"custom-title"' in l[:200]:  # le titre donné à la conversation, seule exception à « jamais de texte »
                o = en_json(l)
                if o.get("type") == "custom-title" and all(o.get(c) and isinstance(o[c], str) for c in ("customTitle", "sessionId")):
                    base.execute("replace into titres values(?,?)", (o["sessionId"], o["customTitle"]))
                    continue
            if b'"usage"' not in l or b'"assistant"' not in l:
                continue
            o = en_json(l)
            m = o.get("message")
            if not isinstance(m, dict):
                continue
            u, modele = m.get("usage"), m.get("model") or ""
            if o.get("type") == "assistant" and isinstance(u, dict) and m.get("id") and o.get("timestamp") and modele.startswith("claude-"):
                noter(base, m["id"], secondes(o["timestamp"]), "Claude", projet(o.get("cwd"), maison), modele, o.get("sessionId") or f.stem,
                      neuf=u.get("input_tokens"), relu=u.get("cache_read_input_tokens"), memoire=u.get("cache_creation_input_tokens"), sortie=u.get("output_tokens"),
                      une_heure=(u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0)


def lire_antigravity(base, maison):
    for f in maison.glob(".gemini/antigravity*/brain/*/.system_generated/logs/transcript.jsonl"):
        for position, l in lignes_nouvelles(base, f):
            o = en_json(l) if b'"output_tokens"' in l else {}
            if o.get("model") and o.get("created_at"):
                noter(base, f"{f}:{position}", secondes(o["created_at"]), "Antigravity", None, o["model"], str(f), neuf=o.get("input_tokens"), relu=o.get("cache_read_tokens"), sortie=o.get("output_tokens"))


def lire_copilot(base, maison):
    for f in maison.glob(".copilot/session-state/*/events.jsonl"):
        for position, l in lignes_nouvelles(base, f):
            o = en_json(l) if b'"modelMetrics"' in l else {}
            for modele, x in ((o.get("data") or {}).get("modelMetrics") or {}).items():
                u = x.get("usage") or {}
                relu = u.get("cacheReadTokens") or 0
                noter(base, f"{f}:{position}:{modele}", secondes(o.get("timestamp")), "Copilot", None, modele, str(f), (x.get("requests") or {}).get("count") or 0,
                      neuf=(u.get("inputTokens") or 0) - relu, relu=relu, memoire=u.get("cacheWriteTokens"), sortie=u.get("outputTokens"))


def lire_opencode(base, maison):
    champs = ", ".join(f"json_extract(m.data, '$.{c}')" for c in ("model.id", "tokens.input", "tokens.cache.read", "tokens.cache.write", "tokens.output", "tokens.reasoning"))
    try:
        with closing(sqlite3.connect(f"file:{maison}/.local/share/opencode/opencode.db?mode=ro", uri=True)) as b:
            lignes = b.execute(f"select m.id, m.session_id, m.time_created, s.directory, {champs} from session_message m join session_v2 s on s.id = m.session_id where m.type = 'assistant'").fetchall()
    except sqlite3.Error:
        return  # OpenCode absent, ou sa base a changé de forme
    for id, conversation, quand, dossier, modele, neuf, relu, memoire, sortie, reflexion in lignes:
        if modele:
            noter(base, id, quand // 1000, "OpenCode", projet(dossier, maison), modele, conversation, neuf=neuf, relu=relu, memoire=memoire, sortie=(sortie or 0) + (reflexion or 0))


def par_heure(base):
    """Une ligne par heure, IA, projet, modèle et conversation : la page additionne ensuite la période choisie.
    La dernière colonne est le numéro de la conversation dans la liste des titres, seulement pour Claude."""
    numeros, lignes = {}, []
    for *debut, cout, conversation in base.execute("""
            select strftime('%Y-%m-%dT%H', quand, 'unixepoch', 'localtime'), ia, projet, modele, sum(reponses), sum(neuf), sum(relu), sum(memoire), sum(sortie), sum(prix), case ia when 'Claude' then conversation end
            from reponses group by 1, 2, 3, 4, 11 order by 1, 2, 3, 4, min(quand)"""):
        lignes.append(debut + [cout if cout is None else round(cout, 6), None if conversation is None else numeros.setdefault(conversation, len(numeros))])
    titres = dict(base.execute("select conversation, titre from titres"))
    return lignes, [titres.get(c) for c in numeros]


def insecable(conseil):
    """« 62 % » et « 22 h » ne se coupent pas en fin de ligne."""
    return conseil and {**conseil, "texte": re.sub(r"(\d) (?=%|h\b)", "\\1\u00a0", conseil["texte"])}


def pour_iphone(donnees):
    """Seulement ce qui peut sortir du Mac. Toute nouvelle clé s'ajoute ici à la main, jamais par recopie."""
    return {k: donnees[k] for k in ("releve", "quotas", "pannes", "conseil", "ciel")}


def sept_jours(lignes, maintenant):
    """Tokens et prix des sept derniers jours, pour le résumé du Bureau."""
    midi = maintenant.astimezone().replace(hour=12)
    jours = {(midi - timedelta(days=n)).strftime("%Y-%m-%d"): [0, 0] for n in reversed(range(7))}
    for heure, _, _, _, _, neuf, relu, memoire, sortie, cout, _ in lignes:
        if heure[:10] in jours:
            jours[heure[:10]][0] += neuf + relu + memoire + sortie
            jours[heure[:10]][1] += cout or 0
    return [{"jour": j, "tokens": t, "prix": round(p, 2)} for j, (t, p) in jours.items()]


def ecrire(fichier, texte):
    """D'un seul coup : la page ne doit jamais lire un fichier à moitié écrit."""
    brouillon = fichier.with_name(f"{fichier.name}.{os.getpid()}.tmp")
    try:
        brouillon.write_text(texte, encoding="utf-8")
        os.replace(brouillon, fichier)
    except BaseException:
        brouillon.unlink(missing_ok=True)
        raise


def collecter(maison, sortie, codexbar, maintenant):
    base = sqlite3.connect(sortie / "memoire.db", timeout=60)  # deux relevés en même temps s'attendent
    try:
        with base:
            base.executescript("""create table if not exists quotas(id text primary key, contenu text);
                create table if not exists titres(conversation text primary key, titre text);
                create table if not exists fichiers(chemin text primary key, position integer);
                create table if not exists reponses(id text primary key, quand integer, ia text, projet text, modele text, conversation text,
                    reponses integer, neuf integer, relu integer, memoire integer, sortie integer, prix real);""")
            quotas, pannes, alertes = lire_quotas(base, codexbar, maintenant)
            for lire in (lire_claude, lire_antigravity, lire_copilot, lire_opencode):
                try:
                    lire(base, maison)
                except (AttributeError, KeyError, TypeError, ValueError):  # une IA a changé son journal : les quotas et les autres IA continuent
                    traceback.print_exc()
            lignes, titres = par_heure(base)
            semaine = dict(base.execute("select modele, sum(prix) from reponses where ia='Claude' and prix is not null and quand>? group by 1", (maintenant.timestamp() - 7 * 86400,)))
    finally:
        base.close()
    donnees = {"releve": maintenant.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "quotas": quotas, "pannes": pannes, "alertes": alertes, "ciel": ciel(quotas), "conseil": insecable(conseiller(quotas, maintenant)),
               "conseil_modele": insecable(conseil_modele(semaine)), "lignes": lignes, "titres": titres}
    ecrire(sortie / "donnees.js", "DONNEES = " + json.dumps(donnees, ensure_ascii=False) + ";\n")
    ecrire(sortie / "iphone.json", json.dumps(pour_iphone(donnees), ensure_ascii=False))
    ecrire(sortie / "bureau.json", json.dumps({**pour_iphone(donnees), "alertes": alertes, "jours": sept_jours(lignes, maintenant)}, ensure_ascii=False))
    return donnees


if __name__ == "__main__":
    collecter(Path.home(), Path(__file__).resolve().parent, interroger_codexbar(), datetime.now(timezone.utc))
