# -*- coding: utf-8 -*-
"""PLAYER 1 — 8 boules · maquette de Maeva du 04/12/2026 (« ps5_12_A4 »), reprise TELLE QUELLE.
UNE CRÉATION TUKEA · 89 22 23 05 (jeu de 2KEA & Associé).

12 cartons par feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : le cadre arrondi, le titre « P L A Y E R  1 », l'écran avec 2 rangées de 4 ronds, la
console et sa manette sur le meuble (le dessin de sa maquette, posé tel quel en image), le N° en haut à
gauche, « UNE CRÉATION TUKEA · 89 22 23 05 » en bas.

LA RÈGLE (celle de sa maquette, la plage écrite au-dessus de chaque rond) : HUIT numéros, UN par rond —
   en haut 1-11 · 12-22 · 23-33 · 34-45, en bas 46-56 · 57-67 · 68-79 · 80-90.  Crieur : 1 à 90.
   Garde-fou : tous les cartons d'un même document sont différents.

CHIFFRES : Liberation Sans Narrow (l'écriture étroite de sa maquette, embarquée ici), NOIRS,
   27 pt (26 sur la maquette) : grossis au maximum en gardant ~1,6 pt de blanc avec le rond et les plages.
COULEUR : le cadre, le dessin et les ronds prennent la couleur du carton (6 couleurs de la gamme) ;
   chiffres, titre et plages restent noirs.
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
COLS, RANGS = 3, 4
CARTES_PAGE = COLS * RANGS               # 12
PLAGES = [(1, 11), (12, 22), (23, 33), (34, 45), (46, 56), (57, 67), (68, 79), (80, 90)]

# --- sa maquette (points ; origine : bas gauche de la page) ---
_CEL_X0, _PAS_X = 0.0, 198.4252          # case du 1er carton, pas entre colonnes
_CEL_Y0, _PAS_Y = 631.4173, 210.4724     # bas de la case du 1er rang, pas entre rangs
_COUPE_X = [198.4252, 396.8504]
_COUPE_Y = [631.4173, 420.9449, 210.4724]
# --- un carton (origine : bas gauche de sa case) ---
_CADRE = (5.669291, 5.669291, 187.0866, 199.1339, 8.503937)    # x, y, l, h, arrondi
_DESSIN = (24.80315, 9.80940, 148.8189, 188.7575)              # écran, console, manette, meuble
_R_ROND = 16.546
_XS = [46.76939, 80.81231, 114.8552, 148.8981]
_YS = [162.1467, 128.1038]
_RONDS = [(x, _YS[0]) for x in _XS] + [(x, _YS[1]) for x in _XS]
_ETIQ_DY = 13.7114                        # bas du fond blanc de la plage / centre du rond
_T_NUM = 27.0                             # 26 pt sur sa maquette — grossi au max (≈ 1,6 pt de blanc)
_BASE_DY = -9.0                           # ligne de base / centre du rond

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
    # le dessin (écran, console, manette, meuble)
    dx, dy, dw, dh = _DESSIN
    c.drawImage(_image_teinte(_PNG, teinte), dx, dy, dw, dh)
    # les 8 ronds (fond blanc)
    c.setStrokeColor(teinte if en_couleur else GRIS_ROND)
    c.setLineWidth(0.6)
    c.setFillColor(BLANC)
    for cx, cy in _RONDS:
        c.circle(cx, cy, _R_ROND, stroke=1, fill=1)
    # les chiffres — objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    for (cx, cy), n in zip(_RONDS, grille):
        _txt(c, str(n), cx, cy + _BASE_DY, POLICE_NUM, _T_NUM, NOIR, centre=True)
    # les plages au-dessus des ronds (fond blanc comme sa maquette)
    for (cx, cy), (lo, hi) in zip(_RONDS, PLAGES):
        lib = "%d-%d" % (lo, hi)
        ew = 8.60498 if lo == 1 else 10.4959
        c.setFillColor(BLANC)
        c.rect(cx - ew / 2.0, cy + _ETIQ_DY, ew, 5.669291, stroke=0, fill=1)
        _txt(c, lib, cx - ew / 2.0 + 0.9, cy + _ETIQ_DY + 1.700787, POLICE, 3.4, NOIR)
    _txt(c, "PLAYER 1", 72.2912, 186.6532, POLICE, 8, NOIR, espace=1.4)
    _txt(c, "N\u00b0 %05d" % serie, 14.17323, 194.0315, POLICE, 4.2, GRIS_TXT)
    credit = "UNE CR\u00c9ATION TUKEA \u00b7 " + ((telephone or "").strip() or "89 22 23 05")
    _txt(c, credit, 96.196, 13.13763, POLICE, 4.2, GRIS_CREDIT, centre=True)
    c.restoreState()


def generer_pdf(nb_cartes=12, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", style="eco", evenement_id="", motif="",
                page_start=1, **_):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle("PLAYER 1")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    nb_pages = (nb_cartes + CARTES_PAGE - 1) // CARTES_PAGE
    rng = random.Random(550022 + int(serie_start))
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
    with open("test_player1.pdf", "wb") as f:
        f.write(generer_pdf(nb_cartes=12, couleur=False).read())


_PNG = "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"
_ETROIT = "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"

# l'écriture étroite de sa maquette (enregistrée ici, après _ETROIT)
try:
    import base64 as _b64f
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    if "Player1Etroit" not in _pm.getRegisteredFontNames():
        _pm.registerFont(_TTF("Player1Etroit", io.BytesIO(_b64f.b64decode(_ETROIT))))
    POLICE_NUM = "Player1Etroit"   # Liberation Sans Narrow (chiffres seuls), l'écriture de sa maquette
except Exception:
    POLICE_NUM = "Helvetica"
