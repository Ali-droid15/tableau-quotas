// Additionne les compteurs sur la période choisie. Sans affichage, pour être testé seul (node --test).
const jourISO = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

function joursEntre(du, au) {
  const jours = [], d = new Date(du + 'T12:00');  // midi : aucun changement d'heure ne fait sauter un jour
  for (; jourISO(d) <= au; d.setDate(d.getDate() + 1)) jours.push(jourISO(d));
  return jours;
}

function dernierJours(n, maintenant = new Date()) {
  const d = new Date(maintenant);
  d.setHours(12);
  d.setDate(d.getDate() - n + 1);
  return { du: jourISO(d), au: jourISO(maintenant) };
}

// lignes : [heure, ia, projet, modèle, réponses, neuf, relu, mémoire, sortie, prix, conversation], voir par_heure() dans collecteur.py
function additionner(lignes, du, au) {
  const parHeure = du === au;
  const cles = parHeure ? Array.from({ length: 24 }, (_, h) => `${du}T${String(h).padStart(2, '0')}`) : joursEntre(du, au);
  const total = { reponses: 0, neuf: 0, relu: 0, memoire: 0, sortie: 0, tokens: 0, prix: 0, prixInconnu: false };
  const colonnes = new Map(cles.map(cle => [cle, { cle, tokens: 0, prix: 0, projets: Object.create(null), jetons: Object.create(null) }])), modeles = new Map(), projets = new Map(), conversations = new Map();
  const dans = (carte, cle, base) => carte.get(cle) ?? carte.set(cle, { ...base, reponses: 0, tokens: 0, prix: 0, prixInconnu: false }).get(cle);
  for (const [heure, ia, projet, modele, reponses, neuf, relu, memoire, sortie, prix, conversation] of lignes) {
    const colonne = colonnes.get(parHeure ? heure : heure.slice(0, 10));
    if (!colonne) continue;
    const nom = projet ?? ia, tokens = neuf + relu + memoire + sortie;
    for (const [cle, n] of Object.entries({ reponses, neuf, relu, memoire, sortie, tokens, prix: prix ?? 0 })) total[cle] += n;
    if (prix === null) total.prixInconnu = true;
    const m = dans(modeles, ia + modele, { ia, nom: modele });
    const c = conversation == null ? [] : [dans(conversations, conversation, { numero: conversation, projet: nom })];
    for (const x of [m, dans(projets, nom, { nom }), ...c]) { x.reponses += reponses; x.tokens += tokens; x.prix += prix ?? 0; x.prixInconnu ||= prix === null; }
    colonne.tokens += tokens;
    colonne.prix += prix ?? 0;
    colonne.projets[nom] = (colonne.projets[nom] ?? 0) + (prix ?? 0);
    colonne.jetons[nom] = (colonne.jetons[nom] ?? 0) + tokens;
  }
  const parPrix = carte => [...carte.values()].sort((a, b) => b.prix - a.prix || b.tokens - a.tokens);
  // Sans aucun prix connu, le graphique se lit en tokens au lieu de rester vide
  return { ...total, mesure: total.prix ? 'prix' : 'tokens', modeles: parPrix(modeles), projets: parPrix(projets), conversations: parPrix(conversations), colonnes: [...colonnes.values()] };
}

// Teinte selon ce qui reste : turquoise quand c'est plein, vert, jaune vers le tiers, orange à la réserve, rouge à vide.
const TEINTES = [[0, 25], [10, 40], [20, 60], [35, 86], [55, 128], [80, 163], [100, 195]];
function teinte(reste) {
  const p = Math.min(100, Math.max(0, reste)), i = Math.max(1, TEINTES.findIndex(([seuil]) => seuil >= p));
  const [[p0, t0], [p1, t1]] = [TEINTES[i - 1], TEINTES[i]];
  return t0 + (t1 - t0) * (p - p0) / (p1 - p0);
}

if (typeof module !== 'undefined') module.exports = { joursEntre, dernierJours, additionner, teinte };
