// Des chiffres inventés, pour voir la page sans rien installer : index.html?demo
// Calculés au chargement, pour que les dates restent fraîches. Même forme que donnees.js, voir collecter() dans collecteur.py.
DONNEES = (() => {
  const maintenant = new Date(), dans = heures => new Date(+maintenant + heures * 36e5);
  let graine = 11;
  const hasard = () => (graine = graine * 16807 % 2147483647) / 2147483647;  // toujours la même suite, donc toujours la même page
  const parmi = liste => liste[Math.floor(hasard() ** 1.5 * liste.length)];
  const vide = Math.round(maintenant.getHours() + maintenant.getMinutes() / 60 + 1.5) % 24, vers = { 0: 'minuit', 12: 'midi' }[vide] ?? `${vide}\u00a0h`;

  const quotas = [
    ['Claude', 'Claude, 5 heures', 38, 2.6, `À ce rythme, vide vers ${vers}`], ['Claude', 'Claude, semaine', 81, 100, 'À ce rythme, tu tiens jusqu’à la recharge'],
    ['Antigravity', 'Gemini, 5 heures', 94, 3.4], ['Antigravity', 'Gemini, semaine', 67, 71],
    ['Antigravity', 'Claude dans Antigravity, 5 heures', 100, null], ['Antigravity', 'Claude dans Antigravity, semaine', 52, 71], ['Copilot', 'Copilot, mois', 14, 220],
  ].map(([ia, nom, reste, h, prevision = null]) => ({ ia, nom, reste, revient: h && dans(h).toISOString(), prevision }));

  // nom du modèle, IA, puis prix en dollars par million de tokens : entrée, relecture de mémoire, sortie
  const modeles = [['Opus 5.6', 'Claude', 4, .2, 20], ['Gemini 4 Neon', 'Antigravity', 3, .15, 15], ['Sonnet 5.6', 'Claude', 2, .1, 10], ['DeepSeek V4.1 Flash', 'OpenCode', 0, 0, 0], ['Haiku 5.5', 'Claude', .1, .01, .5]];
  const projets = ['Site du BDE', 'Fiches de révision', 'Appli de covoiturage', 'Mémoire de fin d’études', 'Bot Discord', 'Carte des cantines', 'Portfolio', 'Budget colocation', 'Quiz d’anglais'];
  const sujets = ['Refaire la page d’accueil', 'Corriger le formulaire', 'Trier les trajets par heure', 'Relire le chapitre 2', 'Ajouter les notifications', 'Trouver le bug du dimanche', 'Rendre la carte plus rapide', 'Préparer la démonstration'];
  const lignes = [], titres = [];
  for (let j = 29; j >= 0; j--) {
    const jour = new Date(maintenant.getFullYear(), maintenant.getMonth(), maintenant.getDate() - j, 12), calme = [0, 6].includes(jour.getDay());
    for (let n = Math.floor(hasard() * (calme ? 3 : 7)); n >= 0; n--) {
      const [modele, ia, entree, relecture, ecriture] = parmi(modeles), h = j ? 9 + Math.floor(hasard() * 13) : Math.floor(hasard() * (maintenant.getHours() + 1));
      const reponses = 4 + Math.floor(hasard() * 40), neuf = Math.floor(reponses * 900 * hasard()), relu = Math.floor(reponses * 9e4 * (.3 + hasard())), memoire = ia === 'Claude' ? Math.floor(reponses * 5e3 * hasard()) : 0, sortie = Math.floor(reponses * 1100 * (.3 + hasard()));
      if (ia === 'Claude') titres.push(sujets[titres.length % sujets.length]);
      lignes.push([`${jourISO(jour)}T${String(h).padStart(2, '0')}`, ia, parmi(projets), modele, reponses, neuf, relu, memoire, sortie, (neuf * entree + memoire * entree * 1.25 + relu * relecture + sortie * ecriture) / 1e6, ia === 'Claude' ? titres.length - 1 : null]);
    }
  }
  return { releve: maintenant.toISOString(), quotas, pannes: [], conseil: { texte: `À ce rythme, Claude sera vide vers ${vers}. Confie les petites tâches à Gemini (67\u00a0%).` }, conseil_modele: null, lignes: lignes.sort((a, b) => a[0] < b[0] ? -1 : 1), titres };
})();
