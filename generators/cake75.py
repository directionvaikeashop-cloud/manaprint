# -*- coding: utf-8 -*-
"""CAKE 75 — 30 boules · maquette de Maeva du 05/12/2026 (« cake30_4_A4 »), reprise TELLE QUELLE.
UNE CRÉATION TUKEA · 89 22 23 05 (jeu de 2KEA & Associé).

4 bandes par feuille A4 PAYSAGE, traits de coupe en pointillés.
Chaque bande : le cadre arrondi, « C A K E  75 », 5 gâteaux à deux étages avec leur cerise
(le dessin de sa maquette, posé tel quel en image), les lettres C · A · K · E · 75 au-dessus,
« UNE CRÉATION TUKEA / 89 22 23 05 » en bas à gauche, le N° en bas à droite.

LA RÈGLE (celle de sa maquette) : TRENTE numéros, SIX par gâteau, rangés du plus petit au plus grand
   (16/12 · règle du MISS 75 « 1-2-3 » : 1 en haut, puis 2 et 3 sur l'étage du bas) — C 1-15 · A 16-30 · K 31-45 · E 46-60 · 75 61-75.
   Crieur : 1 à 75.  Garde-fou : toutes les bandes d'un même document sont différentes.

CHIFFRES : Liberation Sans Narrow (l'écriture étroite de sa maquette, embarquée ici), NOIRS —
   30 pt sur l'étage du haut, 28 pt sur l'étage du bas (à 30 pt ils touchaient le trait de l'étage :
   règle « jamais toucher ») ; au moins 2,7 pt de blanc partout.
COULEUR : le cadre et les gâteaux prennent la couleur de la bande (6 couleurs de la gamme) ;
   chiffres, lettres et titre restent noirs.
IMPRESSION : la planche est réduite pour garder 6 mm de marge (Konica / Sharp) ; le numéro de page
   est posé juste au-dessus de la grille, à droite. Le dessin est une image ordinaire (pas de pochoir).
"""
import io
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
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

PAGE_W, PAGE_H = landscape(A4)
COLS, RANGS = 1, 4
CARTES_PAGE = COLS * RANGS               # 4 bandes
PLAGES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]
LETTRES = [("C", 90.55822), ("A", 232.0018), ("K", 373.5507), ("E", 515.5299), ("75", 654.729)]

# --- sa maquette (points ; origine : bas gauche de la page) ---
_CEL_X0, _PAS_X = 0.0, 0.0
_CEL_Y0, _PAS_Y = 450.7087, 148.8189     # bas de la 1re bande, pas entre bandes
_COUPE_X = []
_COUPE_Y = [446.4567, 297.6378, 148.8189]
# --- une bande (origine : x de la page, bas du cadre de la bande) ---
_CADRE = (22.67717, 0.0, 796.5354, 140.3149, 7.086614)        # x, y, l, h, arrondi
_DESSIN = (69.22205, 3.45820, 703.4457, 133.4551)              # les 5 gâteaux
# centres des chiffres : (haut gauche, haut droite), (bas gauche, bas droite)
_GATEAUX = [((118.946, 156.698), (117.367, 158.276)), ((260.389, 298.140), (258.810, 299.719)),
            ((401.938, 439.689), (400.359, 441.268)), ((543.641, 581.393), (542.062, 582.972)),
            ((685.067, 722.818), (683.488, 724.397))]
_T_HAUT, _BASE_HAUT = 30.0, 75.718       # étage du haut (sa maquette : 30 pt, base 78,7)
_T_BAS = 28.0                             # étage du bas (30 pt touchait le trait de l'étage)
_BASES_BAS = [41.797, 18.352]
_T_TROIS, _PAS_TROIS = 25.0, 29.0         # rang de 3 (règle MISS 75 1-2-3)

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
    """SIX numéros par gâteau, triés : C 1-15, A 16-30, K 31-45, E 46-60, 75 61-75."""
    return [sorted(rng.sample(range(lo, hi + 1), 6)) for lo, hi in PLAGES]


def _tirer(rng, deja):
    g = None
    for _ in range(500):
        g = _gen_grille(rng)
        cle = tuple(tuple(x) for x in g)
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
    # les 5 gâteaux
    dx, dy, dw, dh = _DESSIN
    c.drawImage(_image_teinte(_PNG, teinte), dx, dy, dw, dh)
    for lettre, lx in LETTRES:
        _txt(c, lettre, lx, 115.9823, "Helvetica-Bold", 10, NOIR)
    # les chiffres — objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    # RÈGLE DU MISS 75 (1-2-3, retravaillée le 16/12) : 1 numéro sur l'étage du haut, 2 puis 3 sur l'étage du bas
    for (haut, bas), six in zip(_GATEAUX, grille):
        mx = (haut[0] + haut[1]) / 2.0
        _txt(c, str(six[0]), mx, _BASE_HAUT, POLICE_NUM, _T_HAUT, NOIR, centre=True)
        _txt(c, str(six[1]), bas[0], _BASES_BAS[0], POLICE_NUM, _T_BAS, NOIR, centre=True)
        _txt(c, str(six[2]), bas[1], _BASES_BAS[0], POLICE_NUM, _T_BAS, NOIR, centre=True)
        for k in range(3):
            _txt(c, str(six[3 + k]), mx + (k - 1) * _PAS_TROIS, _BASES_BAS[1], POLICE_NUM, _T_TROIS, NOIR, centre=True)
    _txt(c, "CAKE 75", 31.1811, 125.0078, POLICE, 9, NOIR, espace=1.6)
    _txt(c, "UNE CR\u00c9ATION TUKEA", 31.1811, 10.2047, POLICE, 3.8, GRIS_TXT)
    _txt(c, ((telephone or "").strip() or "89 22 23 05"), 31.1811, 5.6693, POLICE, 3.8, GRIS_TXT)
    _txt(c, "N\u00b0 %06d" % serie, 789.8667, 5.6693, POLICE, 4.4, GRIS_TXT)
    c.restoreState()


def generer_pdf(nb_cartes=4, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", style="eco", evenement_id="", motif="",
                page_start=1, **_):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=1)
    c.setTitle("CAKE 75")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    nb_pages = (nb_cartes + CARTES_PAGE - 1) // CARTES_PAGE
    rng = random.Random(330075 + int(serie_start))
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
    with open("test_cake75.pdf", "wb") as f:
        f.write(generer_pdf(nb_cartes=4, couleur=False).read())


_PNG = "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"
_ETROIT = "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"

# l'écriture étroite de sa maquette (enregistrée ici, après _ETROIT)
try:
    import base64 as _b64f
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    if "CakeEtroit" not in _pm.getRegisteredFontNames():
        _pm.registerFont(_TTF("CakeEtroit", io.BytesIO(_b64f.b64decode(_ETROIT))))
    POLICE_NUM = "CakeEtroit"   # Liberation Sans Narrow (chiffres seuls), l'écriture de sa maquette
except Exception:
    POLICE_NUM = "Helvetica"

# 16/12 : chiffres GRAS comme le MISS 75 — Liberation Sans Narrow Bold (chiffres seuls)
_ETROIT_GRAS = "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"
try:
    if "CakeEtroitGras" not in _pm.getRegisteredFontNames():
        _pm.registerFont(_TTF("CakeEtroitGras", io.BytesIO(_b64f.b64decode(_ETROIT_GRAS))))
    POLICE_NUM = "CakeEtroitGras"
except Exception:
    pass

