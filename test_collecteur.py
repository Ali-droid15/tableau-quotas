"""Tests du collecteur : une fausse maison, de fausses réponses, aucun vrai fichier lu."""
import contextlib, io, json, os, sqlite3, tempfile, time, unittest, unittest.mock
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import collecteur as c

MAINTENANT = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
MAIL = "quelquun@exemple.fr"
CODEXBAR = {  # réponses enregistrées le 27 décembre 2026, adresse remplacée
    "claude": [{"provider": "claude", "account": MAIL, "usage": {"accountEmail": MAIL, "updatedAt": "2026-12-27T20:59:00Z",
        "primary": {"usedPercent": 3, "resetsAt": "2026-12-28T02:20:00Z", "windowMinutes": 300},
        "secondary": {"usedPercent": 81, "resetsAt": "2027-01-03T21:00:00Z", "windowMinutes": 10080}}}],
    "antigravity": [{"provider": "antigravity", "usage": {"updatedAt": "2026-12-27T20:59:00Z",
        "primary": {"usedPercent": 5.2483, "windowMinutes": 300},
        "extraRateWindows": [
            {"id": "antigravity-quota-summary-gemini-5h", "window": {"usedPercent": 5.2483, "resetsAt": "2026-12-27T21:26:56Z", "windowMinutes": 300}},
            {"id": "antigravity-quota-summary-gemini-weekly", "window": {"usedPercent": 2.06, "resetsAt": "2027-01-03T16:26:56Z", "windowMinutes": 10080}},
            {"id": "antigravity-quota-summary-3p-5h", "window": {"usedPercent": 0, "windowMinutes": 300}},
            {"id": "antigravity-quota-summary-3p-weekly", "window": {"usedPercent": 0, "windowMinutes": 10080}}]}}],
    "copilot": [{"provider": "copilot", "account": "un-pseudo", "usage": {"updatedAt": "2026-12-27T20:59:00Z", "accountEmail": "un-pseudo",
        "primary": {"usedPercent": 0, "resetsAt": "2027-01-01T00:00:00Z"}}}],
}


def reponse(id, dossier="Desktop/Projet A", modele="claude-opus-5-6", quand="2026-12-27T10:00:00.000Z", session="s1", cote=False, **jetons):
    return {"type": "assistant", "timestamp": quand, "cwd": dossier, "sessionId": session, "isSidechain": cote,
            "message": {"id": id, "model": modele, "usage": jetons}}


class Maison(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.maison = Path(t.name) / "maison"
        self.sortie = Path(t.name) / "sortie"
        self.sortie.mkdir()

    def ecrire(self, chemin, *lignes, mode="a"):
        f = self.maison / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, mode) as s:
            for l in lignes:
                if isinstance(l, dict) and "cwd" in l:
                    l["cwd"] = str(self.maison / l["cwd"])
                s.write(l if isinstance(l, str) else json.dumps(l) + "\n")
        os.utime(f, (MAINTENANT.timestamp(),) * 2)

    def claude(self, *lignes, fichier="s1", **k):
        self.ecrire(f".claude/projects/p/{fichier}.jsonl", *lignes, **k)

    def collecter(self, codexbar=CODEXBAR):
        return c.collecter(self.maison, self.sortie, codexbar, MAINTENANT)


class Quotas(Maison):
    def test_le_reste_est_le_complement_de_codexbar(self):
        q = {x["id"]: x for x in self.collecter()["quotas"]}
        self.assertEqual({k: v["reste"] for k, v in q.items()}, {
            "claude-5h": 97, "claude-semaine": 19, "gemini-5h": 94.8, "gemini-semaine": 97.9,
            "antigravity-claude-5h": 100, "antigravity-claude-semaine": 100, "copilot-mois": 100})
        self.assertEqual(q["claude-semaine"]["revient"], "2027-01-03T21:00:00Z")
        self.assertIsNone(q["antigravity-claude-5h"]["revient"])

    def test_une_panne_garde_le_dernier_chiffre_connu_et_le_signale(self):
        self.collecter()
        d = self.collecter({**CODEXBAR, "claude": None, "copilot": [{"provider": "copilot", "error": {"message": MAIL}}]})
        self.assertEqual([x["reste"] for x in d["quotas"] if x["ia"] == "Claude"], [97, 19])
        self.assertEqual(d["pannes"], ["Claude", "Copilot"])

    def test_une_panne_des_le_premier_jour_ne_casse_rien(self):
        d = self.collecter({"claude": None, "antigravity": None, "copilot": None})
        self.assertEqual((d["quotas"], d["pannes"]), ([], []))

    def test_une_ia_jamais_vue_n_est_pas_en_panne(self):
        d1 = self.collecter({"claude": CODEXBAR["claude"], "antigravity": None, "copilot": None})
        self.assertEqual(d1["pannes"], [])
        d2 = self.collecter({"claude": None, "antigravity": None, "copilot": None})
        self.assertEqual(d2["pannes"], ["Claude"])
        self.assertEqual([x["reste"] for x in d2["quotas"] if x["ia"] == "Claude"], [97, 19])

    def test_un_quota_qui_disparait_est_signale(self):
        self.collecter()
        d = self.collecter({**CODEXBAR, "claude": [{"usage": {**CODEXBAR["claude"][0]["usage"], "secondary": None}}]})
        self.assertEqual(d["pannes"], ["Claude"])
        self.assertIn(19, [x["reste"] for x in d["quotas"]])

    def test_un_journal_au_format_inconnu_ne_bloque_rien(self):
        self.ecrire(".claude/projects/x/a.jsonl", {"type": "assistant", "message": "texte", "usage": 1}, {"type": "assistant", "message": {"id": "m", "usage": "texte", "model": "claude-opus-5-6"}, "timestamp": "2026-12-27T10:00:00Z"})
        self.ecrire(".copilot/session-state/x/events.jsonl", {"data": "modelMetrics", "modelMetrics": 1})
        with contextlib.redirect_stderr(io.StringIO()) as journal:
            d = self.collecter()
        self.assertEqual((len(d["quotas"]), d["lignes"]), (7, []))
        self.assertIn("lire_copilot", journal.getvalue())


class Prix(unittest.TestCase):
    def test_exemple_de_la_page_des_prix(self):
        # Exemple chiffré d'Anthropic : 0,04 + 0,008 + 0,30
        self.assertAlmostEqual(c.prix("claude-opus-5-6", neuf=10_000, relu=40_000, sortie=15_000), 0.348)

    def test_ecriture_en_memoire_cinq_minutes_et_une_heure(self):
        self.assertAlmostEqual(c.prix("claude-opus-5-6", memoire=2_000_000, une_heure=1_000_000), 5 + 8)

    def test_chaque_modele_a_son_prix(self):
        for modele, sortie, relu in (("claude-opus-4-8", 25, .5), ("claude-opus-5", 25, .5), ("claude-opus-5-5-high", 20, .2), ("claude-sonnet-5", 10, .2), ("claude-sonnet-5-5", 10, .1), ("claude-sonnet-4-6", 15, .3),
                                     ("claude-haiku-4-5-20251001", 5, .1), ("claude-fable-5", 50, 1), ("claude-fable-5-2", 40, .2), ("gemini-4-neon-medium", 15, .15), ("gpt-5.3-codex", 14, .175), ("deepseek-v4.1-flash-free", 0, 0)):
            self.assertAlmostEqual(c.prix(modele, sortie=1_000_000), sortie, msg=modele)
            self.assertAlmostEqual(c.prix(modele, relu=1_000_000), relu, msg=modele)

    def test_haiku_coute_cinq_fois_plus_au_dela_de_cent_mille(self):
        self.assertAlmostEqual(c.prix("claude-haiku-5-5", relu=100_000), .001)
        self.assertAlmostEqual(c.prix("claude-haiku-5-5", relu=200_000), .01)

    def test_un_modele_inconnu_n_a_pas_de_prix_invente(self):
        self.assertIsNone(c.prix("gpt-9-mystere", sortie=1_000))

    def test_noms_lisibles(self):
        for brut, nom in (("claude-opus-5-6", "Opus 5.6"), ("claude-opus-5", "Opus 5"), ("claude-haiku-4-5-20251001", "Haiku 4.5"), ("claude-opus-5-5-high", "Opus 5.5"),
                          ("gemini-4-neon-medium", "Gemini 4 Neon"), ("gpt-5.3-codex", "GPT 5.3 Codex"), ("deepseek-v4.1-flash-free", "DeepSeek V4.1 Flash"), ("claude-opus-5-6[1m]", "Opus 5.6")):
            self.assertEqual(c.nom_modele(brut), nom)


class Utilisation(Maison):
    def lignes(self):
        return [dict(zip(("heure", "ia", "projet", "modele", "reponses", "neuf", "relu", "memoire", "sortie", "prix", "conversation"), l)) for l in self.collecter()["lignes"]]

    def nombre(self):
        return sum(l["reponses"] for l in self.lignes())

    def test_une_reponse_ecrite_sur_plusieurs_lignes_compte_une_fois(self):
        self.claude(reponse("m1", input_tokens=10, cache_read_input_tokens=1000, output_tokens=1), reponse("m1", input_tokens=10, cache_read_input_tokens=1000, output_tokens=100),
                    reponse("m2", dossier="Desktop/Projet B/site", output_tokens=300, cache_creation_input_tokens=7))
        a, b = self.lignes()
        heure = datetime(2026, 12, 27, 10, tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%dT%H")
        self.assertEqual(a, {"heure": heure, "ia": "Claude", "projet": "Projet A", "modele": "Opus 5.6", "reponses": 1, "neuf": 10, "relu": 1000, "memoire": 0, "sortie": 100, "prix": 0.00224, "conversation": 0})
        self.assertEqual((b["projet"], b["sortie"], b["memoire"]), ("Projet B", 300, 7))

    def test_les_reponses_d_une_meme_heure_sont_regroupees(self):
        self.claude(reponse("m1", quand="2026-12-27T10:01:00Z", output_tokens=1), reponse("m2", quand="2026-12-27T10:59:00Z", output_tokens=2), reponse("m3", quand="2026-12-27T11:00:00Z", output_tokens=4))
        self.assertEqual([(l["reponses"], l["sortie"]) for l in self.lignes()], [(2, 3), (1, 4)])

    def test_une_conversation_copiee_reste_au_premier_projet(self):
        self.claude(reponse("m1", output_tokens=100))
        self.collecter()
        self.claude(reponse("m1", dossier="Desktop/Copie", session="s2", output_tokens=100), fichier="s2")
        self.assertEqual([(l["projet"], l["sortie"]) for l in self.lignes()], [("Projet A", 100)])

    def test_une_ligne_en_cours_d_ecriture_est_reprise_plus_tard(self):
        ligne = json.dumps(reponse("m2", output_tokens=1)) + "\n"
        self.claude(reponse("m1", output_tokens=1), ligne[:60])
        self.assertEqual(self.nombre(), 1)
        self.claude(ligne[60:])
        self.assertEqual(self.nombre(), 2)

    def test_un_fichier_raccourci_est_relu_depuis_le_debut(self):
        self.claude(reponse("m1", output_tokens=1), reponse("m2", output_tokens=1))
        self.collecter()
        self.claude(reponse("m3", output_tokens=1), mode="w")
        self.assertEqual(self.nombre(), 3)

    def test_un_journal_supprime_entre_stat_et_open_est_ignore(self):
        self.claude(reponse("m1", output_tokens=1))
        journal = self.maison / ".claude/projects/p/s1.jsonl"
        vrai_open = open
        def ouvrir_apres_suppression(chemin, *a, **k):
            if Path(chemin) == journal:
                journal.unlink(missing_ok=True)
            return vrai_open(chemin, *a, **k)
        with unittest.mock.patch("builtins.open", side_effect=ouvrir_apres_suppression):
            self.assertEqual(self.collecter()["lignes"], [])

    def test_les_vieilles_reponses_restent_et_les_lignes_illisibles_sont_ignorees(self):
        self.claude('{"type":"assistant","usage" cassé\n', reponse("vieux", quand="2026-07-01T10:00:00Z", output_tokens=9),
                    reponse("faux", modele="<synthetic>", output_tokens=9), {"type": "user", "message": {"content": '"usage" "assistant"'}},
                    reponse("m1", output_tokens=1))
        self.assertEqual([l["heure"][:7] for l in self.lignes()], ["2026-07", "2026-12"])

    def test_une_ligne_abimee_ne_bloque_pas_les_releves(self):
        self.claude(reponse("m1", quand="hier", output_tokens=1), reponse("m2", output_tokens=1))
        self.ecrire(".copilot/session-state/z/events.jsonl", {"type": "session.shutdown", "timestamp": "2026-12-21T10:00:00Z", "data": {"modelMetrics": {"gpt-4.1": {}}}})
        casse = json.loads(json.dumps(CODEXBAR))
        casse["claude"][0]["usage"]["primary"] = {"windowMinutes": 300}
        self.assertEqual([q["id"] for q in self.collecter(casse)["quotas"]][:2], ["claude-semaine", "gemini-5h"])
        self.assertEqual([l["reponses"] for l in self.lignes() if l["ia"] == "Claude"], [1])

    def test_un_modele_sans_prix_connu_garde_ses_tokens(self):
        self.claude(reponse("m1", modele="claude-nouveau-7", output_tokens=5))
        self.assertEqual([(l["modele"], l["sortie"], l["prix"]) for l in self.lignes()], [("Nouveau 7", 5, None)])

    def test_un_mac_sans_aucune_ia(self):
        self.assertEqual(self.collecter()["lignes"], [])

    def test_le_nom_du_projet_est_le_dossier_du_bureau(self):
        for dossier, nom in (("Desktop/Alpha/a/b", "Alpha"), ("Desktop/Alpha/.claude/worktrees/x", "Alpha"), ("Downloads/Cours", "Cours"), ("code", "code"),
                             ("", "Sans dossier"), ("Desktop", "Sans dossier"), ("Library/Application Support/Claude/scratch", "Sans dossier"), (".claude", "Sans dossier")):
            self.assertEqual(c.projet(str(self.maison / dossier), self.maison), nom)
        self.assertEqual(c.projet("/tmp/essai", self.maison), "essai")
        self.assertEqual(c.projet(None, self.maison), "Sans dossier")

    def test_les_autres_ia(self):
        self.ecrire(".gemini/antigravity/brain/a/.system_generated/logs/transcript.jsonl",
                    {"type": "PLANNER_RESPONSE", "created_at": "2026-12-20T10:00:00Z", "model": "gemini-4-neon-high", "input_tokens": 1_000_000, "cache_read_tokens": 1_000_000, "output_tokens": 1_000_000},
                    {"type": "PLANNER_RESPONSE", "created_at": "2026-12-20T10:01:00Z"})
        # Copilot compte les tokens relus dans inputTokens
        self.ecrire(".copilot/session-state/z/events.jsonl", {"type": "session.shutdown", "timestamp": "2026-12-21T10:00:00.000Z", "data": {"modelMetrics": {"gpt-5.3-codex": {
            "requests": {"count": 3}, "usage": {"inputTokens": 3_000_000, "cacheReadTokens": 2_000_000, "cacheWriteTokens": 0, "outputTokens": 1_000_000}}}}})
        base = self.maison / ".local/share/opencode/opencode.db"
        base.parent.mkdir(parents=True)
        b = sqlite3.connect(base)
        b.executescript("create table session_message(id text, session_id text, type text, time_created integer, data text); create table session_v2(id text, directory text)")
        b.execute("insert into session_v2 values('x', ?)", (str(self.maison / "Desktop/Projet C"),))
        b.executemany("insert into session_message values(?,'x',?,?,?)", [
            ("a", "assistant", 1798200000000, json.dumps({"model": {"id": "deepseek-v4.1-flash-free"}, "tokens": {"input": 5, "output": 2, "reasoning": 1, "cache": {"read": 7, "write": 0}}})),
            ("b", "user", 1798200000000, "{}"), ("c", "assistant", 1798200000000, "{}")])
        b.commit(); b.close()
        attendu = [("Antigravity", None, "Gemini 4 Neon", 1, 1_000_000, 1_000_000, 0, 1_000_000, 18.15), ("Copilot", None, "GPT 5.3 Codex", 3, 1_000_000, 2_000_000, 0, 1_000_000, 16.1),
                   ("OpenCode", "Projet C", "DeepSeek V4.1 Flash", 1, 5, 7, 0, 3, 0)]
        self.assertEqual([tuple(l.values())[1:-1] for l in self.lignes()], attendu)
        self.assertEqual([tuple(l.values())[1:-1] for l in self.lignes()], attendu, "relire ne doit rien compter deux fois")


def quota(id="claude-semaine", reste=50, revient="2027-01-03T21:00:00Z", minutes=10080, **k):
    nom = {q[0]: q[3] for q in c.QUOTAS}[id]
    return {"id": id, "ia": "Claude", "nom": nom, "reste": reste, "revient": revient, "minutes": minutes, **k}


def le(jour, heure=21, mois=12, annee=2026):
    return datetime(annee, mois, jour, heure, tzinfo=timezone.utc)


class Conseils(unittest.TestCase):
    """La semaine de Claude va du dimanche 27 décembre 22 h au dimanche 3 janvier 22 h, heure de Paris."""

    def setUp(self):
        heure = unittest.mock.patch.dict(os.environ, {"TZ": "Europe/Paris"})
        heure.start()
        time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(heure.stop)

    def test_prevision(self):
        # Moitié partie en deux jours : l'autre moitié part en deux jours, donc jeudi 31 à 22 h
        self.assertEqual(c.prevoir(quota(reste=50), le(29)), (le(31), "À ce rythme, vide jeudi vers 22 h"))
        # 10 % en deux jours : 35 % en une semaine
        self.assertEqual(c.prevoir(quota(reste=90), le(29)), (None, "À ce rythme, tu tiens jusqu’à la recharge"))
        self.assertEqual(c.prevoir(quota(reste=100), le(29)), (None, "À ce rythme, tu tiens jusqu’à la recharge"))

    def test_prevision_le_jour_meme(self):
        # 5 heures qui finissent à 3 h 20 : à 0 h 20, 2 h de passées et 80 % partis, il reste une demi-heure
        q = quota("claude-5h", reste=20, revient="2026-12-28T02:20:00Z", minutes=300)
        fin, texte = c.prevoir(q, datetime(2026, 12, 27, 23, 20, tzinfo=timezone.utc))
        self.assertEqual((fin, texte), (datetime(2026, 12, 27, 23, 50, tzinfo=timezone.utc), "À ce rythme, vide vers 1 h"))

    def test_pas_de_prevision_sans_recul(self):
        self.assertEqual(c.prevoir(quota(reste=95), le(28, 1)), (None, None), "quatre heures sur une semaine : trop tôt")
        self.assertEqual(c.prevoir(quota(revient=None), le(29)), (None, None))
        self.assertEqual(c.prevoir(quota(reste=0), le(29)), (None, None), "déjà vide")
        self.assertEqual(c.prevoir(quota(revient="2026-12-28T21:00:00Z"), le(29)), (None, None), "déjà rechargé")

    def conseil(self, cinq=100, semaine=100, gemini=90, copilot=50, maintenant=le(29)):
        q = [quota("claude-5h", cinq, "2026-12-29T23:00:00Z", 300), quota(reste=semaine), quota("gemini-5h", 100), quota("gemini-semaine", gemini), quota("copilot-mois", copilot, None, None)]
        x = c.conseiller(q, maintenant)
        return x["etat"], x["texte"]

    def test_tout_va_bien(self):
        self.assertEqual(self.conseil(), ("ok", "Tu as de la marge : continue avec Claude."))

    def test_claude_vide_sans_aucune_autre_ia(self):
        self.assertEqual(c.conseiller([quota("claude-5h", 0, "2026-12-29T23:00:00Z", 300)], le(29))["texte"], "Claude est vide jusqu’à minuit. C’est le moment d’une pause.")

    def test_claude_vide_envoie_vers_le_plus_plein(self):
        self.assertEqual(self.conseil(cinq=0), ("stop", "Claude est vide jusqu’à minuit. Passe à Gemini, il lui reste 90 %."))
        self.assertEqual(self.conseil(semaine=0.4, gemini=10), ("stop", "Claude est vide jusqu’à dimanche 22 h. Passe à Copilot, il lui reste 50 %."))
        self.assertEqual(self.conseil(cinq=0, gemini=3, copilot=0), ("stop", "Claude est vide jusqu’à minuit, et les autres IA aussi. C’est le moment d’une pause."))

    def test_claude_sur_la_reserve(self):
        self.assertEqual(self.conseil(cinq=19), ("attention", "Claude est sur la réserve. Garde-le pour l’important et confie le reste à Gemini (90 %)."))

    def test_rythme_trop_rapide(self):
        self.assertEqual(self.conseil(semaine=50), ("attention", "À ce rythme, ta semaine de Claude sera vide jeudi vers 22 h. Confie les petites tâches à Gemini (90 %)."))

    def test_un_quota_vide_juste_avant_sa_recharge_n_inquiete_pas(self):
        # 22 h à Paris, recharge à minuit, 3 h écoulées : 65 % partis, vide vers 23 h 37. Pas la peine de changer d'IA.
        self.assertEqual(self.conseil(cinq=35), ("ok", "Tu as de la marge : continue avec Claude."))
        # 75 % partis : vide à 23 h, une heure trop tôt
        self.assertEqual(self.conseil(cinq=25), ("attention", "À ce rythme, Claude sera vide vers 23 h. Confie les petites tâches à Gemini (90 %)."))

    def test_semaine_bientot_rechargee(self):
        self.assertEqual(self.conseil(semaine=60, maintenant=le(3, 8, 1, 2027)), ("ok", "Ta semaine de Claude se recharge à 22 h et il te reste 60 %. C’est le moment des gros travaux."))

    def test_un_quota_deja_recharge_compte_comme_plein(self):
        self.assertEqual(self.conseil(cinq=0, maintenant=le(29, 23))[0], "ok")

    def test_sans_quota_de_claude(self):
        self.assertIsNone(c.conseiller([quota("gemini-5h")], le(29)))

    def test_trop_d_opus(self):
        self.assertEqual(c.conseil_modele({"Opus 5.6": 99, "Sonnet 5.5": 1})["texte"], "Sur 7 jours, 99 % du poids de Claude vient d’Opus. Sonnet pèse deux fois moins et suffit pour les petites tâches.")
        self.assertIsNone(c.conseil_modele({"Opus 5.6": 50, "Sonnet 5.5": 50}))
        self.assertIsNone(c.conseil_modele({}))


class Alertes(Maison):
    def alertes(self, reste):
        x = json.loads(json.dumps(CODEXBAR))
        x["claude"][0]["usage"]["primary"]["usedPercent"] = 100 - reste
        x["claude"][0]["usage"]["secondary"]["usedPercent"] = 10
        return [titre for titre, _ in self.collecter(x)["alertes"]]

    def test_une_seule_alerte_a_la_descente_et_une_a_la_recharge(self):
        bas, plein = ["Claude, 5 heures : plus que 19 %"], ["Claude, 5 heures : c’est rechargé"]
        self.assertEqual([self.alertes(r) for r in (60, 20, 19, 12, 25, 18, 97, 96)], [[], [], bas, [], [], [], plein, []])

    def test_l_application_du_bureau_recoit_les_alertes_mais_pas_l_iphone(self):
        self.alertes(12)
        lire = lambda f: json.loads((self.sortie / f).read_text())
        self.assertEqual(lire("bureau.json")["alertes"], [["Claude, 5 heures : plus que 12 %", lire("bureau.json")["alertes"][0][1]]])
        self.assertTrue(lire("bureau.json")["alertes"][0][1].startswith("Se recharge "))
        self.assertNotIn("alertes", lire("iphone.json"))

    def test_un_quota_sans_duree_ne_bloque_pas_le_conseil(self):
        maintenant = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
        q = {"id": "claude-5h", "nom": "Claude, 5 heures", "reste": 30, "revient": "2027-01-11T12:00:00Z", "minutes": None}
        self.assertEqual(c.conseiller([q], maintenant)["etat"], "attention")

    def test_une_conversation_supprimee_pendant_le_releve_est_ignoree(self):
        with closing(sqlite3.connect(":memory:")) as base:
            base.execute("create table fichiers(chemin text, position integer)")
            self.assertEqual(list(c.lignes_nouvelles(base, Path("/nulle/part.jsonl"))), [])

    def test_une_panne_ne_declenche_rien(self):
        self.alertes(10)
        self.assertEqual(self.collecter({**CODEXBAR, "claude": None})["alertes"], [])


class Gourmandes(Maison):
    def test_chaque_ligne_connait_sa_conversation_et_son_dernier_titre(self):
        self.claude({"type": "custom-title", "customTitle": "Ancien", "sessionId": "s1"}, reponse("m1", output_tokens=5), {"type": "custom-title", "customTitle": "Nouveau", "sessionId": "s1"},
                    reponse("m2", session="s2", output_tokens=6))
        d = self.collecter()
        self.assertEqual([(l[8], d["titres"][l[10]]) for l in d["lignes"]], [(5, "Nouveau"), (6, None)])

    def test_une_fausse_ligne_custom_title_n_efface_pas_le_titre_et_reste_comptee(self):
        self.claude({"type": "custom-title", "customTitle": "Vrai titre", "sessionId": "s1"},
                    reponse("m1", output_tokens=5),
                    {"type": "custom-title", "sessionId": "s1"},
                    {"type": "custom-title", "customTitle": "", "sessionId": "s1"},
                    {"type": "custom-title", "customTitle": "Sans session"},
                    {"type": "custom-title", "customTitle": ["liste"], "sessionId": "s1"},
                    {"note": "custom-title", **reponse("m2", session="s1", output_tokens=7)})
        d = self.collecter()
        self.assertEqual([(l[8], d["titres"][l[10]]) for l in d["lignes"]], [(12, "Vrai titre")])


class Couleurs(unittest.TestCase):
    def test_conversion_oklch(self):  # valeurs de la norme CSS Color 4
        self.assertEqual([c.hexa(.62796, .25768, 29.2339), c.hexa(1, 0, 0), c.hexa(0, 0, 0), c.hexa(.51975, .17686, 142.495)], ["#ff0000", "#ffffff", "#000000", "#008000"])

    def test_meme_teinte_que_la_page(self):
        self.assertEqual([c.teinte(r) for r in (0, 20, 55, 100, 130, -5)], [25, 60, 128, 195, 195, 25])


class ViePrivee(Maison):
    def test_rien_de_prive_dans_le_fichier_de_l_iphone(self):
        self.claude(reponse("m1", dossier="Desktop/Projet Secret", session="conv-secrete", output_tokens=1),
                    {"type": "custom-title", "customTitle": "Titre Secret", "sessionId": "conv-secrete"})
        self.collecter()
        page, iphone = (self.sortie / "donnees.js").read_text(), (self.sortie / "iphone.json").read_text()
        self.assertIn("Projet Secret", page)
        self.assertIn("Titre Secret", page)
        for prive in ("ecret", MAIL, "@", "un-pseudo", str(self.maison)):
            self.assertNotIn(prive, iphone)
        for prive in (MAIL, "@", "un-pseudo"):
            self.assertNotIn(prive, page)
        self.assertEqual(set(json.loads(iphone)), {"releve", "quotas", "pannes", "conseil", "ciel"})
        self.assertEqual(len(json.loads(iphone)["quotas"]), 7)

    def test_le_bureau_recoit_sept_jours_de_totaux_sans_aucun_nom(self):
        self.claude(reponse("m1", dossier="Desktop/Projet Secret", output_tokens=1_000_000), reponse("m2", quand="2026-12-21T10:00:00Z", output_tokens=500_000), reponse("m3", quand="2026-12-20T10:00:00Z", output_tokens=9))
        self.collecter()
        texte = (self.sortie / "bureau.json").read_text()
        jours = json.loads(texte)["jours"]
        self.assertEqual([(j["jour"], j["tokens"], j["prix"]) for j in jours if j["tokens"]], [("2026-12-21", 500_000, 10), ("2026-12-27", 1_000_000, 20)])
        self.assertEqual(len(jours), 7)
        self.assertNotIn("ecret", texte)
        self.assertNotIn("@", texte)

    def test_la_page_recoit_du_javascript_valide(self):
        self.claude(reponse("m1", dossier="Desktop/a</script>b", output_tokens=1))
        d = self.collecter()
        texte = (self.sortie / "donnees.js").read_text()
        self.assertTrue(texte.startswith("DONNEES = ") and texte.endswith(";\n"))
        self.assertEqual(json.loads(texte[10:-2]), d)


class Ecriture(Maison):
    def test_chaque_processus_a_son_brouillon_et_aucun_ne_reste_si_echec(self):
        cible = self.sortie / "donnees.js"
        brouillons = []
        vrai_replace = os.replace
        def noter_replace(src, dst):
            brouillons.append(Path(src))
            return vrai_replace(src, dst)
        with unittest.mock.patch("os.replace", side_effect=noter_replace):
            with unittest.mock.patch("os.getpid", return_value=1001):
                c.ecrire(cible, "un")
            with unittest.mock.patch("os.getpid", return_value=1002):
                c.ecrire(cible, "deux")
        self.assertEqual(cible.read_text(), "deux")
        self.assertNotEqual(brouillons[0], brouillons[1])
        self.assertEqual(list(self.sortie.iterdir()), [cible])

        dossier = self.sortie / "bloque"
        dossier.mkdir()
        with self.assertRaises(OSError):
            c.ecrire(dossier, "impossible")
        self.assertEqual(sorted(self.sortie.iterdir()), sorted([cible, dossier]))


if __name__ == "__main__":
    unittest.main()
