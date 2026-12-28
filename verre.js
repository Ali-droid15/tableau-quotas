// Dessine le fond, le verre et le liquide derrière la page. Safari ne sait pas déformer ce qui passe derrière une vitre en CSS, d'où WebGL.
// Rien ne tourne en continu : une image au changement, plus le remplissage à l'ouverture.
const NUANCEUR = `#version 300 es
precision highp float;
uniform vec2 taille; uniform float echelle, temps, montee, sombre; uniform int n;
uniform vec4 boite[16];    // centre et demi-côtés, en pixels CSS
uniform vec4 reglage[16];  // arrondi, niveau (-1 : pas de liquide), opacité du verre
uniform vec3 liquide[16], profond[16], fond[4];
out vec4 sortie;

float distance_(vec2 p, vec2 demi, float r) { vec2 q = abs(p) - demi + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
vec2 normale(vec2 p, vec2 demi, float r) {
  vec2 e = vec2(1., 0.);
  return normalize(vec2(distance_(p + e, demi, r) - distance_(p - e, demi, r), distance_(p + e.yx, demi, r) - distance_(p - e.yx, demi, r)) + 1e-5);
}

// De grands voiles superposés, chacun net d'un côté et fondu de l'autre
vec3 papier(vec2 p) {
  float x = p.x / 1100., y = p.y / 1100.;
  vec3 c = mix(fond[0], fond[1], smoothstep(0., 1.6, y + .25 * sin(x * 2.1)));
  for (int i = 0; i < 9; i++) {
    float f = float(i);
    float pli = f * .27 - .22 + (.13 + .05 * sin(f * 2.3)) * sin(x * (2.1 + .35 * sin(f * 1.7)) + f * 1.9) + .16 * (x - .5) * cos(f * 2.6);
    float d = y - pli;
    vec3 voile = mix(fond[1 + i % 3], fond[1 + (i + 1) % 3], .5 + .5 * sin(x * 1.7 + f));
    c = mix(c, voile, smoothstep(-.002, .004, d) * exp(-max(d, 0.) * 3.6) * .72);
    c += (sombre > .5 ? .05 : .09) * exp(-abs(d) * 260.) * smoothstep(-.004, .002, d);
  }
  return c;
}

// ecart : déviation de la lumière par le verre. Le liquide touche la paroi, il est donc à peine dévié.
vec3 contenu(int i, vec2 lieu, vec2 ecart, vec2 centre, vec2 demi) {
  vec2 p = lieu + ecart * .2;
  float niveau = reglage[i].y;
  vec3 verre = sombre > .5 ? vec3(.045, .075, .115) : vec3(1.);
  vec3 c = mix(papier(lieu + ecart), verre, reglage[i].z);
  if (niveau < 0.) return c;
  float bas = centre.y + demi.y, haut = 2. * demi.y, x = p.x - centre.x, ampleur = min(7., haut * .025) * smoothstep(0., .04, niveau) * smoothstep(1.02, .97, niveau) * (1. + 2.5 * (1. - montee));
  float surface = bas - haut * niveau * montee + ampleur * sin(x * .017 + temps * 2.3 + float(i));
  float arriere = surface - ampleur * .9 + ampleur * sin(x * .012 - temps * 1.7 + 2. + float(i));
  vec3 l = liquide[i];
  float fondDuVase = clamp((p.y - surface) / haut, 0., 1.);
  float reflets = pow(.5 + .5 * sin((p.x * .6 + p.y) * .012 + 2.2 * sin(p.x * .006 + float(i) * 1.3) + temps * .6), 3.);
  vec3 eau = mix(l, profond[i], smoothstep(0., 1., fondDuVase)) + reflets * (sombre > .5 ? .08 : .12);
  c = mix(c, mix(c, l, .45), smoothstep(-.7, .7, p.y - arriere));
  c = mix(c, eau, smoothstep(-.7, .7, p.y - surface) * .94);
  c += .35 * exp(-abs(p.y - surface - 1.) * .9) * step(.004, niveau);
  return c;
}

void main() {
  vec2 p = vec2(gl_FragCoord.x, taille.y - gl_FragCoord.y) / echelle;
  vec3 c = papier(p);
  for (int i = 0; i < n; i++) {
    vec2 centre = boite[i].xy, demi = boite[i].zw, q = p - centre;
    float r = reglage[i].x, d = distance_(q, demi, r);
    if (d > 60.) continue;
    float ombre = distance_(q - vec2(0., 12.), demi, r);
    if (d > 0.) c *= 1. - (sombre > .5 ? .34 : .13) * exp(-max(ombre, 0.) / 17.);
    if (d > 1.) continue;
    float biseau = min(26., min(demi.x, demi.y) * .55), t = clamp(1. + d / biseau, 0., 1.);
    vec2 nrm = normale(q, demi, r);
    // Une lentille bombée : plus on approche du bord, plus l'image est tirée vers l'intérieur
    vec2 ecart = -nrm * biseau * 1.9 * (1. - sqrt(max(1. - t * t, 0.)));
    vec3 v = vec3(contenu(i, p, ecart * .9, centre, demi).r, contenu(i, p, ecart, centre, demi).g, contenu(i, p, ecart * 1.1, centre, demi).b);
    float lumiere = dot(nrm, normalize(vec2(-.55, -.83)));
    float arete = exp(d / 1.3), halo = exp(d / 9.);
    v += arete * (.16 + .75 * pow(max(lumiere, 0.), 2.) + .5 * pow(max(-lumiere, 0.), 4.)) * (sombre > .5 ? .75 : 1.);
    v += halo * .16 * max(lumiere, 0.);
    v *= 1. - halo * .12 * max(-lumiere, 0.);
    c = mix(c, v, smoothstep(.6, -.6, d));
  }
  // Un grain infime évite les bandes dans les dégradés
  c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5) / 255.;
  sortie = vec4(c, 1.);
}`;

function preparerVerre(toile) {
  if (matchMedia('(prefers-reduced-transparency: reduce)').matches) return null;
  const gl = toile.getContext('webgl2', { alpha: false, antialias: false, preserveDrawingBuffer: true });
  if (!gl) return null;
  const programme = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, '#version 300 es\nlayout(location = 0) in vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }'], [gl.FRAGMENT_SHADER, NUANCEUR]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(s)); return null; }
    gl.attachShader(programme, s);
  }
  gl.linkProgram(programme);
  gl.useProgram(programme);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const u = nom => gl.getUniformLocation(programme, nom);

  // Le navigateur convertit lui-même ses couleurs : un pixel peint puis relu
  const pinceau = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const rvb = couleur => { pinceau.fillStyle = couleur; pinceau.fillRect(0, 0, 1, 1); return [...pinceau.getImageData(0, 0, 1, 1).data].slice(0, 3).map(v => v / 255); };

  return function dessiner({ formes, couleurs, sombre, montee, temps, hauteur, zone }) {
    const largeur = document.documentElement.clientWidth, echelle = Math.min(devicePixelRatio, 2), L = Math.round(largeur * echelle), H = Math.round(hauteur * echelle);
    if (toile.width !== L || toile.height !== H) { toile.width = L; toile.height = H; toile.style.height = hauteur + 'px'; zone = null; }
    gl.viewport(0, 0, L, H);
    gl.uniform2f(u('taille'), L, H);
    for (const [nom, v] of Object.entries({ echelle, temps, montee, sombre: +sombre })) gl.uniform1f(u(nom), v);
    gl.uniform1i(u('n'), formes.length);
    gl.uniform4fv(u('boite'), formes.flatMap(f => [f.x + f.l / 2, f.y + f.h / 2, f.l / 2, f.h / 2]));
    gl.uniform4fv(u('reglage'), formes.flatMap(f => [Math.min(f.rayon, f.h / 2, f.l / 2), f.niveau, f.opacite, 0]));
    gl.uniform3fv(u('liquide'), formes.flatMap(f => rvb(f.couleur)));
    gl.uniform3fv(u('profond'), formes.flatMap(f => rvb(f.profond)));
    gl.uniform3fv(u('fond'), couleurs.flatMap(rvb));
    // Pendant le remplissage, seule la zone des réservoirs est repeinte
    if (zone) { gl.enable(gl.SCISSOR_TEST); gl.scissor(0, H - Math.round(zone * echelle), L, Math.round(zone * echelle)); } else gl.disable(gl.SCISSOR_TEST);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}
