// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: teal; icon-glyph: tint;

// Bloc iPhone du tableau des quotas. Le Mac dépose quotas.json à côté de ce fichier, dans iCloud.
// Le Mac recopie aussi ce fichier : toute retouche faite sur l'iPhone sera remplacée.
const ENCRE = new Color('#071c30'), DOUCE = new Color('#071c30', .72), ALERTE = new Color('#a33208');
const heure = d => d.getHours() + '\u00a0h' + (d.getMinutes() ? '\u00a0' + String(d.getMinutes()).padStart(2, '0') : '');

function moment(iso) {
  if (!iso) return 'pas entamé';
  const d = new Date(iso), dans = d - Date.now();
  if (dans < 0) return 'rechargé';
  if (dans < 12 * 36e5) return '↻ ' + heure(d);
  return '↻ ' + (dans < 7 * 864e5 ? ['dim.', 'lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.'][d.getDay()] + ' ' + heure(d) : d.getDate() + '/' + (d.getMonth() + 1));
}

const melange = (a, b, t) => '#' + [1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) + parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('');

// Scriptable ne sait ni découper ni faire un dégradé : le liquide est une pile de tranches qui suivent l'arrondi du verre.
function cuve(l, h, rayon, q, textes) {
  const c = new DrawContext();
  c.size = new Size(l, h);
  c.opaque = false;
  c.respectScreenScale = true;
  const verre = new Path();
  verre.addRoundedRect(new Rect(.5, .5, l - 1, h - 1), rayon, rayon);
  c.addPath(verre);
  c.setFillColor(new Color('#ffffff', .42));
  c.fillPath();
  const creux = x => { const d = Math.max(0, rayon - Math.min(x, l - x)); return rayon - Math.sqrt(Math.max(0, rayon * rayon - d * d)); };
  const ampleur = q.reste > 97 || q.reste < 4 ? 0 : Math.min(2.5, h * .03), surface = x => h * (1 - q.reste / 100) + ampleur * Math.sin(x * .06);
  const tranches = 20, debut = h * (1 - q.reste / 100) - ampleur;
  for (let k = 0; q.reste > 0 && k < tranches; k++) {
    const haut = debut + (h - debut) * k / tranches, p = new Path();
    const dessus = x => Math.min(h - creux(x), Math.max(surface(x), haut, creux(x)));
    p.move(new Point(0, dessus(0)));
    for (let x = 1; x <= l; x++) p.addLine(new Point(x, dessus(x)));
    for (let x = l; x >= 0; x--) p.addLine(new Point(x, h - creux(x)));
    p.closeSubpath();
    c.addPath(p);
    c.setFillColor(new Color(melange(q.couleurs.clair[0], q.couleurs.clair[1], k / tranches)));
    c.fillPath();
  }
  c.addPath(verre);
  c.setStrokeColor(new Color('#ffffff', .85));
  c.setLineWidth(1);
  c.strokePath();
  for (const [texte, x, y, police, couleur] of textes) {
    c.setFont(police);
    c.setTextColor(couleur ?? ENCRE);
    c.drawText(texte, new Point(x, y));
  }
  return c.getImage();
}

const reste = q => String(Math.round(q.reste));
const grande = (q, l, h) => cuve(l, h, 20, q, [[q.nom.split(', ')[1] === 'semaine' ? 'Semaine' : '5 heures', 11, 8, Font.semiboldSystemFont(12)], [reste(q) + '%', 10, h / 2 - 17, Font.boldSystemFont(30)], [moment(q.revient), 11, h - 21, Font.mediumSystemFont(11)]]);
const large = (q, l, h) => cuve(l, h, 16, q, [[q.nom.split(', ')[1] === 'semaine' ? 'Semaine' : '5 heures', 11, 7, Font.semiboldSystemFont(12)], [moment(q.revient), 11, h - 19, Font.mediumSystemFont(10)], [reste(q) + '%', l - (q.reste >= 99.5 ? 69 : q.reste >= 9.5 ? 55 : 39), h / 2 - 14, Font.boldSystemFont(24)]]);
const petite = (nom, q, l, h) => cuve(l, h, 9, q, [[nom, 8, h / 2 - 7, Font.mediumSystemFont(10)], [reste(q) + '%', l - (q.reste >= 99.5 ? 38 : q.reste >= 9.5 ? 31 : 23), h / 2 - 8, Font.boldSystemFont(12)]]);

function bloc(d, famille) {
  const w = new ListWidget(), petit = famille === 'small';
  w.setPadding(13, 14, 11, 14);
  w.refreshAfterDate = new Date(Date.now() + 10 * 6e4);
  const fond = new LinearGradient();
  fond.colors = (d?.ciel ?? ['#e4f3ff', '#b9e3f8', '#a9c6fa']).map(c => new Color(c));
  fond.locations = [0, .55, 1];
  w.backgroundGradient = fond;
  const ecrire = (texte, police, couleur) => { const t = w.addText(texte); t.font = police; t.textColor = couleur; t.minimumScaleFactor = .75; return t; };
  if (!d) {
    ecrire('Pas encore de chiffres. Laisse ton Mac allumé quelques minutes, puis touche ce bloc.', Font.semiboldSystemFont(14), ENCRE);
    return w;
  }
  ecrire(petit ? 'Claude' : d.conseil?.texte ?? 'Ce qu’il te reste', Font.semiboldSystemFont(petit ? 14 : 12), ENCRE).lineLimit = petit ? 1 : 2;
  w.addSpacer();
  const rang = w.addStack(), image = (ou, img, l, h) => { ou.addImage(img).imageSize = new Size(l, h); };
  rang.spacing = petit ? 5 : 7;
  if (petit) rang.layoutVertically();
  for (const q of d.quotas.filter(q => q.ia === 'Claude')) petit ? image(rang, large(q, 130, 43), 130, 43) : image(rang, grande(q, 90, 80), 90, 80);
  if (!petit) {
    const relais = {};  // le quota le plus bas de chaque IA
    for (const q of d.quotas) if (q.ia !== 'Claude') { const n = q.nom.split(', ')[0].replace('Claude dans ', ''); if (!relais[n] || q.reste < relais[n].reste) relais[n] = q; }
    const colonne = rang.addStack();
    colonne.layoutVertically();
    colonne.spacing = 4;
    for (const [n, q] of Object.entries(relais)) image(colonne, petite(n, q, 108, 24), 108, 24);
  }
  w.addSpacer();
  const releve = new Date(d.releve), vieux = Date.now() - releve > 2 * 36e5;
  ecrire(`Relevé à ${heure(releve)}${vieux ? (petit ? ', ancien' : ', ton Mac n’a rien envoyé depuis') : ''}`, Font.mediumSystemFont(10), vieux ? ALERTE : DOUCE).lineLimit = 1;
  return w;
}

async function lire() {
  try {
    const f = FileManager.iCloud(), chemin = f.joinPath(f.documentsDirectory(), 'quotas.json');
    await f.downloadFileFromiCloud(chemin);
    return JSON.parse(f.readString(chemin));
  } catch { return null; }
}

const w = bloc(await lire(), config.widgetFamily ?? 'medium');
if (config.runsInWidget) Script.setWidget(w);
else await w.presentMedium();
Script.complete();
