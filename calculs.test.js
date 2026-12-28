const test = require('node:test'), assert = require('node:assert/strict');
const { joursEntre, dernierJours, additionner, teinte } = require('./calculs.js');

const LIGNES = [
  ['2026-12-20T09', 'Claude', 'A', 'Opus 5.6', 1, 1, 2, 3, 4, 10, 0],
  ['2026-12-27T09', 'Claude', 'A', 'Opus 5.6', 2, 10, 20, 30, 40, 1, 0],
  ['2026-12-27T14', 'Claude', 'B', 'Haiku 5.5', 1, 0, 0, 0, 5, 3, 1],
  ['2026-12-27T14', 'Antigravity', null, 'Mystère', 1, 0, 0, 0, 7, null, null],
];

test('sept jours finissent aujourd’hui, même au changement d’heure et de mois', () => {
  assert.deepEqual(dernierJours(7, new Date(2026, 11, 27, 23, 30)), { du: '2026-12-21', au: '2026-12-27' });
  assert.deepEqual(dernierJours(1, new Date(2026, 11, 27, 0, 5)), { du: '2026-12-27', au: '2026-12-27' });
  assert.equal(joursEntre('2026-10-24', '2026-11-02').length, 10);
  assert.equal(joursEntre('2026-03-27', '2026-03-30').length, 4);
  assert.deepEqual(joursEntre('2026-12-27', '2026-12-26'), []);
});

test('la période garde ses deux bornes et rien d’autre', () => {
  const r = additionner(LIGNES, '2026-12-20', '2026-12-26');
  assert.deepEqual([r.reponses, r.tokens, r.prix, r.prixInconnu], [1, 10, 10, false]);
  assert.equal(r.colonnes.length, 7);
});

test('un seul jour se découpe en 24 heures', () => {
  const r = additionner(LIGNES, '2026-12-27', '2026-12-27');
  assert.equal(r.colonnes.length, 24);
  assert.deepEqual([r.colonnes[9].prix, r.colonnes[14].prix, r.colonnes[14].tokens], [1, 3, 12]);
  assert.deepEqual([r.neuf, r.relu, r.memoire, r.sortie, r.tokens, r.prix], [10, 20, 30, 52, 112, 4]);
});

test('modèles et projets sont classés par prix, un prix inconnu se signale', () => {
  const r = additionner(LIGNES, '2026-12-01', '2026-12-31');
  assert.deepEqual(r.modeles.map(m => [m.nom, m.prix, m.prixInconnu]), [['Opus 5.6', 11, false], ['Haiku 5.5', 3, false], ['Mystère', 0, true]]);
  assert.deepEqual(r.projets.map(p => [p.nom, p.prixInconnu]), [['A', false], ['B', false], ['Antigravity', true]]);
  assert.ok(r.prixInconnu);
});

test('les conversations gourmandes suivent la période', () => {
  const vues = (du, au) => additionner(LIGNES, du, au).conversations.map(c => [c.numero, c.projet, c.prix]);
  assert.deepEqual(vues('2026-12-01', '2026-12-31'), [[0, 'A', 11], [1, 'B', 3]]);
  assert.deepEqual(vues('2026-12-27', '2026-12-27'), [[1, 'B', 3], [0, 'A', 1]]);
});

test('une période vide ne casse rien', () => {
  const r = additionner([], '2026-12-27', '2026-12-26');
  assert.deepEqual([r.tokens, r.colonnes, r.modeles], [0, [], []]);
});

test('sans aucun prix connu, le graphique se lit en tokens', () => {
  const r = additionner(LIGNES.slice(3), '2026-12-27', '2026-12-27');
  assert.equal(r.mesure, 'tokens');
  assert.deepEqual([r.colonnes[14].tokens, { ...r.colonnes[14].jetons }], [7, { Antigravity: 7 }]);
  const piege = LIGNES.slice(3).map(l => l.with(2, 'constructor'));
  assert.equal(additionner(piege, '2026-12-27', '2026-12-27').colonnes[14].jetons.constructor, 7);
  assert.equal(additionner(LIGNES, '2026-12-27', '2026-12-27').mesure, 'prix');
});

test('la couleur va du rouge au bleu sans saut', () => {
  assert.deepEqual([0, 20, 55, 100, 130, -5].map(teinte), [25, 60, 128, 195, 195, 25]);
  for (let p = 1; p <= 100; p++) assert.ok(teinte(p) > teinte(p - 1) && teinte(p) - teinte(p - 1) < 4);
});
