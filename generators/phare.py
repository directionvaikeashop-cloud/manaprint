# -*- coding: utf-8 -*-
"""PHARE — 9 boules · maquette de Maeva du 04/12/2026 (« phare_8_A4 »), reprise TELLE QUELLE.
UNE CRÉATION TUKEA · 89 22 23 05 (jeu de 2KEA & Associé).

8 cartons par feuille A4 PORTRAIT (4 x 2), traits de coupe en pointillés.
Chaque carton : le cadre arrondi, le titre « P H A R E », le phare et sa lanterne, sa tour de 9 cases
posée sur les vagues (le dessin de sa maquette, posé tel quel en image), les lettres F L A S H à
gauche des cases 1, 3, 5, 7 et 9, le N° en haut à gauche, « UNE CRÉATION TUKEA / 89 22 23 05 » en bas.

LA RÈGLE (celle du FLASH QUINES DEBOUT, ses numéros) : NEUF numéros, UN par dizaine, de haut en bas —
   1-9 · 10-19 · 20-29 · 30-39 · 40-49 · 50-59 · 60-69 · 70-79 · 80-90.  Crieur : 1 à 90.
   Garde-fou : tous les cartons d'un même document sont différents.

CHIFFRES : Liberation Sans Narrow (l'écriture étroite de sa maquette, embarquée ici), NOIRS,
   30 pt (24 sur la maquette) : grossis au maximum (30 pt), ~1,7 pt de blanc avec les cases.
COULEUR : le cadre et le dessin prennent la couleur du carton (6 couleurs de la gamme) ;
   chiffres, lettres et titre restent noirs.
IMPRESSION : la planche est réduite pour garder 6 mm de marge (Konica / Sharp) ; le numéro de page
   est posé juste au-dessus de la grille, à droite. Le dessin est une image ordinaire (pas de pochoir).
"""
import io
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm

POLICE = "Helvetica"
POLICE_NUM = "Helvetica"          # remplacée plus bas par l'écriture étroite de sa maquette
NOIR = colors.black
BLANC = colors.white
GRIS_DESSIN = colors.Color(35 / 255.0, 35 / 255.0, 35 / 255.0)   # le gris du dessin de sa maquette
GRIS_ROND = colors.Color(0.14, 0.14, 0.14)
GRIS_CADRE = colors.Color(0.35, 0.35, 0.35)
GRIS_CREDIT = colors.Color(0.25, 0.25, 0.25)
GRIS_TXT = colors.Color(0.3, 0.3, 0.3)
GRIS_COUPE = colors.Color(0.6, 0.6, 0.6)
# les 6 couleurs de la gamme : rose, violet, orange, vert, bleu, rouge
RAINBOW = ["#E91E63", "#8E24AA", "#F57C00", "#2E7D32", "#1E63C8", "#D32F2F"]

PAGE_W, PAGE_H = A4                      # portrait
COLS, RANGS = 4, 2
CARTES_PAGE = COLS * RANGS               # 8
PLAGES = [(1, 9), (10, 19), (20, 29), (30, 39), (40, 49), (50, 59), (60, 69), (70, 79), (80, 90)]
FLASH = {0: "F", 2: "L", 4: "A", 6: "S", 8: "H"}

# --- sa maquette (points ; origine : bas gauche de la page) ---
_CEL_X0, _PAS_X = 0.0, 148.8189          # case du 1er carton, pas entre colonnes
_CEL_Y0, _PAS_Y = 420.9449, 420.9449     # bas de la case du 1er rang, pas entre rangs
_COUPE_X = [148.8189, 297.6378, 446.4567]
_COUPE_Y = [420.9449]
# --- un carton (origine : bas gauche de sa case) ---
_CADRE = (5.669291, 5.669291, 137.4803, 409.6063, 8.503937)    # x, y, l, h, arrondi
_DESSIN = (24.89914, 17.00790, 99.02061, 388.3465)             # le phare
_X_NUM = 74.409                                                # centre des cases
_BASES = [304.1919, 272.3197, 240.4474, 208.4204, 176.3935, 144.2118, 112.0301, 79.6936, 44.8817]
_X_LETTRE = 49.655
_T_NUM = 30.0                             # 24 pt sur sa maquette — grossi au max (≈ 1,7 pt de blanc)
_BASE_DY = -1.5                           # recalage de la ligne de base pour le 30 pt

# --- encadrement : la planche réduite pour 6 mm de marge, place pour le n° de page au-dessus ---
_BB_X0 = _CEL_X0 + _CADRE[0]
_BB_X1 = _CEL_X0 + (COLS - 1) * _PAS_X + _CADRE[0] + _CADRE[2]
_BB_Y0 = _CEL_Y0 - (RANGS - 1) * _PAS_Y + _CADRE[1]
_BB_Y1 = _CEL_Y0 + _CADRE[1] + _CADRE[3]
_MARGE = 6 * mm
_HAUT_NUM = 9.0
ECHELLE = min((PAGE_W - 2 * _MARGE) / (_BB_X1 - _BB_X0),
              (PAGE_H - 2 * _MARGE - _HAUT_NUM) / (_BB_Y1 - _BB_Y0), 1.0)
DECAL_X = (PAGE_W - (_BB_X1 - _BB_X0) * ECHELLE) / 2.0 - _BB_X0 * ECHELLE
DECAL_Y = (PAGE_H - _HAUT_NUM - (_BB_Y1 - _BB_Y0) * ECHELLE) / 2.0 - _BB_Y0 * ECHELLE


# Le dessin est posé en IMAGE ordinaire déjà teintée (gris en N&B, couleur du carton en
# couleur), fond blanc — pas en « pochoir » (ImageMask) que l'impression directe de la Konica refuse.
_IMG_TEINTE = {}


def _image_teinte(png_b64, couleur):
    import base64 as _b64t
    from PIL import Image as _ImgT
    from reportlab.lib.utils import ImageReader as _IR
    try:
        r, g, b = couleur.rgb()
    except Exception:
        r = g = b = 0.0
    cle = (hash(png_b64), round(r, 3), round(g, 3), round(b, 3))
    ir = _IMG_TEINTE.get(cle)
    if ir is None:
        m = _ImgT.open(io.BytesIO(_b64t.b64decode(png_b64))).convert("L")
        encre = m.point(lambda v: 255 if v < 128 else 0)
        if abs(r - g) < 0.01 and abs(g - b) < 0.01:
            fond = _ImgT.new("L", m.size, 255)
            teinte = _ImgT.new("L", m.size, int(round(r * 255)))
        else:
            fond = _ImgT.new("RGB", m.size, (255, 255, 255))
            teinte = _ImgT.new("RGB", m.size, (int(round(r * 255)), int(round(g * 255)), int(round(b * 255))))
        ir = _IR(_ImgT.composite(teinte, fond, encre))
        _IMG_TEINTE[cle] = ir
    return ir


def _gen_grille(rng):
    """HUIT numéros, un par rond (depuis le haut, dans le sens des aiguilles d'une montre)."""
    return [rng.randint(lo, hi) for lo, hi in PLAGES]


def _tirer(rng, deja):
    g = None
    for _ in range(500):
        g = _gen_grille(rng)
        cle = tuple(g)
        if cle not in deja:
            deja.add(cle)
            return g
    return g


def _txt(c, s, x, y, police, taille, couleur, centre=False, espace=0.0):
    w = c.stringWidth(s, police, taille) + espace * max(0, len(s) - 1)
    t = c.beginText(x - w / 2.0 if centre else x, y)
    t.setFont(police, taille)
    if espace:
        t.setCharSpace(espace)
    t.setFillColor(couleur)
    t.textOut(s)
    if espace:
        t.setCharSpace(0)
    c.drawText(t)


def _carton(c, ox, oy, grille, serie, teinte, en_couleur, telephone=""):
    c.saveState()
    c.translate(ox, oy)
    # le cadre arrondi
    x, y, w, h, r = _CADRE
    c.setStrokeColor(teinte if en_couleur else GRIS_CADRE)
    c.setLineWidth(0.5)
    c.roundRect(x, y, w, h, r, stroke=1, fill=0)
    # le phare
    dx, dy, dw, dh = _DESSIN
    c.drawImage(_image_teinte(_PNG, teinte), dx, dy, dw, dh)
    # les chiffres — objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    for k, (base, n) in enumerate(zip(_BASES, grille)):
        _txt(c, str(n), _X_NUM, base + _BASE_DY, POLICE_NUM, _T_NUM, NOIR, centre=True)
        if k in FLASH:
            _txt(c, FLASH[k], _X_LETTRE, base + 5.2384, "Helvetica-Bold", 9, NOIR, centre=True)
    _txt(c, "PHARE", 57.8282, 392.8817, POLICE, 8, NOIR, espace=1.4)
    _txt(c, "N\u00b0 %05d" % serie, 14.17323, 403.9370, POLICE, 4.0, GRIS_TXT)
    _txt(c, "UNE CR\u00c9ATION TUKEA", 74.409, 23.9702, POLICE, 3.6, GRIS_CREDIT, centre=True)
    _txt(c, ((telephone or "").strip() or "89 22 23 05"), 74.409, 19.1514, POLICE, 3.6, GRIS_CREDIT, centre=True)
    c.restoreState()


def generer_pdf(nb_cartes=8, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", style="eco", evenement_id="", motif="",
                page_start=1, **_):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle("PHARE")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    nb_pages = (nb_cartes + CARTES_PAGE - 1) // CARTES_PAGE
    rng = random.Random(440011 + int(serie_start))
    serie = int(serie_start)
    try:
        no_page = max(1, int(page_start))
    except Exception:
        no_page = 1
    deja = set()
    haut_grille = DECAL_Y + _BB_Y1 * ECHELLE
    faites = 0
    for _p in range(nb_pages):
        # numéro de page : juste au-dessus de la grille, à droite (jamais au ras du bord)
        lib = "page %d" % no_page
        _txt(c, lib, DECAL_X + _BB_X1 * ECHELLE - c.stringWidth(lib, "Helvetica-Bold", 7),
             haut_grille + 2.5, "Helvetica-Bold", 7, NOIR)
        entete = "  ·  ".join(x for x in ((nom_evenement or "").strip(),
                                               (date_lieu or "").strip()) if x)
        if entete:
            _txt(c, entete, PAGE_W / 2.0, haut_grille + 2.5, "Helvetica-Bold", 7, NOIR, centre=True)
        c.saveState()
        c.translate(DECAL_X, DECAL_Y)
        c.scale(ECHELLE, ECHELLE)
        for idx in range(CARTES_PAGE):
            if faites >= nb_cartes:
                break
            s = serie + idx
            if couleur:
                teinte = colors.HexColor(couleur_perso or RAINBOW[(s - 1) % len(RAINBOW)])
            else:
                teinte = GRIS_DESSIN
            ox = _CEL_X0 + (idx % COLS) * _PAS_X
            oy = _CEL_Y0 - (idx // COLS) * _PAS_Y
            _carton(c, ox, oy, _tirer(rng, deja), s, teinte, bool(couleur), telephone)
            faites += 1
        c.setStrokeColor(GRIS_COUPE)
        c.setLineWidth(0.4)
        c.setDash(2, 2)
        for x in _COUPE_X:
            c.line(x, _BB_Y0 - 3, x, _BB_Y1 + 3)
        for y in _COUPE_Y:
            c.line(_BB_X0 - 3, y, _BB_X1 + 3, y)
        c.setDash()
        c.restoreState()
        serie += CARTES_PAGE
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


if __name__ == "__main__":
    with open("test_phare.pdf", "wb") as f:
        f.write(generer_pdf(nb_cartes=8, couleur=False).read())


_PNG = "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"
_ETROIT = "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"

# l'écriture étroite de sa maquette (enregistrée ici, après _ETROIT)
try:
    import base64 as _b64f
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    if "PhareEtroit" not in _pm.getRegisteredFontNames():
        _pm.registerFont(_TTF("PhareEtroit", io.BytesIO(_b64f.b64decode(_ETROIT))))
    POLICE_NUM = "PhareEtroit"   # Liberation Sans Narrow (chiffres seuls), l'écriture de sa maquette
except Exception:
    POLICE_NUM = "Helvetica"
