# -*- coding: utf-8 -*-
"""OLIVE — 5 boules · maquette de Maeva du 01/12/2026 (« olive_16_A4 »), reprise TELLE QUELLE.

16 cartons par feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : en-tête avec le rameau d'olivier et « O L I V E » dans son cadre
arrondi, le N° à droite, puis le tableau de 5 colonnes x 2 rangées avec le DAMIER
de croix en pointillés (son dessin, posé en pochoir), et « UNE CRÉATION TUKEA ·
89 22 23 05 » sous le carton.

LA REGLE (inchangée, confirmée par Maeva le 02/10) : CINQ numéros, UN par colonne —
   O 1-15 · L 16-30 · I 31-45 · V 46-60 · E 61-75.  Le crieur sort 1-75.
   Le numéro se pose dans la case VIDE de sa colonne (damier : O en bas, L en
   haut, I en bas, V en haut, E en bas).  Même graine qu'avant : la série N° 1
   garde ses numéros.  15^5 = 759 375 cartons différents ; garde-fou : tous
   différents dans un même document.

CHIFFRES : Latin Modern (l'écriture du POL, celle de sa maquette), NOIRS, grossis au
   maximum sans toucher les traits de la case.
COULEUR : le dessin (rameau, cadres, tableau, croix) prend la couleur du carton ;
   les chiffres restent noirs.
IMPRESSION : marges de sa maquette (plus de 6 mm) ; numéro de page juste au-dessus
   de la grille, à droite.
"""
import io
import os as _os
import random
import base64 as _b64
import zlib as _zlib
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics, pdfdoc as _pdfdoc
from reportlab.pdfbase.ttfonts import TTFont

try:
    from generators import securite as _sec
except Exception:
    try:
        import securite as _sec
    except Exception:
        _sec = None

try:
    if "PolChiffres" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("PolChiffres", _os.path.join(
            _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "PolChiffres"
except Exception:
    POLICE_NUM = "Helvetica"
POLICE = "Helvetica"

RAINBOW = [
    "#E53935", "#FB8C00", "#F9A825", "#43A047", "#00ACC1",
    "#1E88E5", "#3949AB", "#8E24AA", "#D81B60", "#6D4C41",
]
NOIR = colors.black
GRIS_DESSIN = colors.Color(35 / 255.0, 35 / 255.0, 35 / 255.0)
GRIS_CROIX = colors.Color(0.55, 0.55, 0.55)
GRIS_TXT = colors.Color(0.40, 0.40, 0.40)
GRIS_COUPE = colors.Color(0.60, 0.60, 0.60)

PAGE_W, PAGE_H = landscape(A4)
LETTRES = ["O", "L", "I", "V", "E"]
PLAGES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]   # 1 numero par colonne
CARTES_PAGE = 16
COLS, RANGS = 4, 4

# --- sa maquette (points ; origine : bas du tableau du carton) ---
_X0, _PAS_X = 22.67717, 201.2598         # bord gauche du 1er carton, pas entre cartons
_Y0, _PAS_Y = 438.2362, 132.6614         # bas du tableau du 1er rang, pas entre rangs
_W = 197.2913
_TAB_H = 87.96872                        # tableau (image du bas)
_TETE_Y, _TETE_H = 87.62372, 31.43147    # en-tête (image du haut)
_COL_X = [0.31, 39.62, 79.24, 118.10, 157.16, 195.65]   # traits verticaux du tableau
_RANG_Y = [1.68, 45.88, 88.20]                          # traits horizontaux (bas, milieu, haut)
_VIDE_EN_HAUT = [False, True, False, True, False]       # O bas, L haut, I bas, V haut, E bas
_T_NUM = 36.0   # le plus gros qui laisse ~2 pt de blanc dans la case
_COUPE_X = [221.9528, 423.2126, 624.4724]
_COUPE_Y = [431.4331, 298.7717, 166.1102]


class _Masque(_pdfdoc.PDFImageXObject):
    def format(self, document):
        S = _pdfdoc.PDFStream(content=self.streamContent)
        d = S.dictionary
        d["Type"] = _pdfdoc.PDFName("XObject")
        d["Subtype"] = _pdfdoc.PDFName("Image")
        d["Width"] = self.width
        d["Height"] = self.height
        d["ImageMask"] = b"true"
        d["BitsPerComponent"] = 1
        d["Filter"] = _pdfdoc.PDFArray([_pdfdoc.PDFName("FlateDecode")])
        d["Length"] = len(self.streamContent)
        return S.format(document)


def _pochoir(c, nom, png):
    reg = c._doc.getXObjectName(nom)
    if not c._doc.idToObject.get(reg, None):
        from PIL import Image
        m = Image.open(io.BytesIO(_b64.b64decode(png))).convert("1", dither=Image.NONE)
        obj = _Masque(nom)
        obj.width, obj.height = m.size
        obj.streamContent = _zlib.compress(m.tobytes(), 9)
        obj.mask = None
        obj.name = nom
        c._setXObjects(obj)
        c._doc.Reference(obj, reg)
        c._doc.addForm(nom, obj)
    return reg


def _poser(c, nom, png, x, y, w, h):
    _poser_teinte(c, png, c._fillColorObj, x, y, w, h)


# ⭐ 01/12 (Gina : « les nouveautés ne passent pas sur la machine ») : le dessin n'est plus posé en
#    « pochoir » (ImageMask, que l'impression directe de la Konica refuse) mais en IMAGE ordinaire,
#    déjà teintée (gris en N&B, couleur du billet en couleur), fond blanc — comme les autres jeux.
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


def _poser_teinte(c, png_b64, couleur, x, y, w, h):
    c.drawImage(_image_teinte(png_b64, couleur), x, y, w, h)


def _gen_grille(rng):
    """CINQ numeros : un par colonne (O 1-15, L 16-30, I 31-45, V 46-60,
    E 61-75). Rendus dans l'ordre des colonnes."""
    return [rng.randint(lo, hi) for lo, hi in PLAGES]


def _tirer(rng, deja):
    for _ in range(400):
        g = _gen_grille(rng)
        cle = tuple(g)
        if cle not in deja:
            deja.add(cle)
            return g
    return g


def _case(k, en_haut):
    x0, x1 = _COL_X[k], _COL_X[k + 1]
    y0, y1 = (_RANG_Y[1], _RANG_Y[2]) if en_haut else (_RANG_Y[0], _RANG_Y[1])
    return x0, x1, y0, y1


def _carton_decor(c, ox, oy, teinte):
    c.saveState()
    c.translate(ox, oy)
    c.setFillColor(teinte)
    _poser(c, "OLIVE_TETE", _PNG_TETE, 0, _TETE_Y, _W, _TETE_H)
    _poser(c, "OLIVE_TABLEAU", _PNG_TABLEAU, 0, 0, _W, _TAB_H)
    # les croix en pointillés dans les cases pleines (damier)
    c.setStrokeColor(GRIS_CROIX if teinte == GRIS_DESSIN else teinte)
    c.setLineWidth(0.25)
    c.setDash(1.2, 1.2)
    for k in range(5):
        x0, x1, y0, y1 = _case(k, not _VIDE_EN_HAUT[k])
        c.line(x0 + 1.85, y1 - 1.6, x1 - 1.85, y0 + 1.6)
        c.line(x0 + 1.85, y0 + 1.6, x1 - 1.85, y1 - 1.6)
    c.setDash()
    c.restoreState()


def _carton_texte(c, ox, oy, grille, serie, telephone=""):
    c.saveState()
    c.translate(ox, oy)
    for k in range(5):
        x0, x1, y0, y1 = _case(k, _VIDE_EN_HAUT[k])
        s = str(grille[k])
        w = c.stringWidth(s, POLICE_NUM, _T_NUM)
        # objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
        to = c.beginText((x0 + x1) / 2.0 - w / 2.0, (y0 + y1) / 2.0 - 0.33 * _T_NUM)
        to.setFont(POLICE_NUM, _T_NUM)
        to.setFillColor(NOIR)
        to.textOut(s)
        c.drawText(to)
    t = c.beginText(104.1356, 97.7995)
    t.setFont(POLICE, 15)
    t.setCharSpace(3.4)
    t.setFillColor(NOIR)
    t.textOut("OLIVE")
    t.setCharSpace(0)
    c.drawText(t)
    c.setFillColor(GRIS_TXT)
    c.setFont(POLICE, 4.4)
    c.drawString(169.7398, 88.6587, "N° %06d" % serie)
    c.setFont(POLICE, 3.4)
    c.drawString(0, -4.5354, "UNE CRÉATION TUKEA · " + ((telephone or "").strip() or "89 22 23 05"))
    if _sec:
        try:
            _sec.cadre_micro(c, 0, 0, _W, _TETE_Y + _TETE_H, serie, retrait=0.6 * mm)
        except Exception:
            pass
    c.restoreState()


def generer_pdf(nb_cartes=16, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", style="eco", evenement_id="", motif="",
                page_start=1, **_):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=1)
    c.setTitle("OLIVE")
    nb_cartes = max(1, min(int(nb_cartes), 10000))
    nb_pages = (nb_cartes + CARTES_PAGE - 1) // CARTES_PAGE
    rng = random.Random(751500 + int(serie_start))
    serie = int(serie_start)
    try:
        no_page = max(1, int(page_start))
    except Exception:
        no_page = 1
    _deja = set()
    haut = _Y0 + _TETE_Y + _TETE_H
    faites = 0
    for _p in range(nb_pages):
        # numéro de page juste au-dessus de la grille, à droite
        c.setFillColor(GRIS_TXT)
        c.setFont(POLICE, 7)
        c.drawRightString(_X0 + 3 * _PAS_X + _W, haut + 3, "%03d" % no_page)
        entete = "  ·  ".join(x for x in ((nom_evenement or "").strip(),
                                               (date_lieu or "").strip(),
                                               (titre_jeu or "").strip()) if x)
        if entete:
            c.setFillColor(NOIR)
            c.setFont("Helvetica-Bold", 8)
            c.drawCentredString(PAGE_W / 2.0, haut + 3, entete)
        grilles = [_tirer(rng, _deja) for _k in range(CARTES_PAGE)]
        lot = []
        for idx in range(CARTES_PAGE):
            if faites >= nb_cartes:
                break
            s = serie + idx
            if couleur:
                teinte = colors.HexColor(couleur_perso or RAINBOW[(s - 1) % len(RAINBOW)])
            else:
                teinte = GRIS_DESSIN
            ox = _X0 + (idx % COLS) * _PAS_X
            oy = _Y0 - (idx // COLS) * _PAS_Y
            lot.append((ox, oy, grilles[idx], s, teinte))
            faites += 1
        for ox, oy, g, s, teinte in lot:          # d'abord le dessin…
            _carton_decor(c, ox, oy, teinte)
        for ox, oy, g, s, teinte in lot:          # …puis les textes et chiffres
            _carton_texte(c, ox, oy, g, s, telephone)
        c.setStrokeColor(GRIS_COUPE)
        c.setLineWidth(0.4)
        c.setDash(2, 2)
        for x in _COUPE_X:
            c.line(x, 0, x, PAGE_H)
        for y in _COUPE_Y:
            c.line(0, y, PAGE_W, y)
        c.setDash()
        serie += CARTES_PAGE
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


_PNG_TETE = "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"
_PNG_TABLEAU = "iVBORw0KGgoAAAANSUhEUgAAB4cAAAJzAQAAAAAkOygCAAAD7ElEQVR42u3dzWoTURgG4Deng81CaMFNd82V6OBVuZEEvLFABbe9hOjKZRQXFcIcF2nagkUYqNbMeb7VEE5+Ht4zkzNn/vKhjqtPI9tvR7Y/G9d8txzZfChpq9YpXWPktJZxUnYyJiY+enEvY2JiYmJiYuJ/W72MiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJ/4547cwXvZqYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmPiPNZcxMTExMTExMTExMTExMTExMTExMTExMTExMTExMTEx8STFNzImJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiZuSryTMTExMfHkxHPPGnj2WrfVp5eD9bgB8UkdV1cj229Htr8c1/xmOar57vgz7vTqpxd3tlzEzY+59GpiYmJiYuLjE29lTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTOx6JxnHGeV6tV5NTExMTExMTExMTExMTExMTExMTExM/FTitYyJiYmJ/3txJ2PiyYl7GRMTExMTExMTExMTE5u9lTExsVkfGRMTExMTExM/gXgnY2JicyAyJiY2IyBjYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiV9XLmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJiYmJjYfQRccS1j6zExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMbGnHenVxMTExM5ElTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMTExMfHR167JjIfmxAvr8bRr1Zr4JilnejXxpOpbUuYrGU+5viSlW8t4yvUxKWXT1gCktYznSZltGwLX86TkXUPiIUlJUzeLWCQlr1uaAumTksuWdp322+qGhpnbJCXnDQ26PicpmW/GzgYeb71NUtJ9befvuEtSWrqX0XCRpGT2vhnxj8V+36nvWxFf90m6ZHHdiriv+4wvvjcC/nlyOyPwop43sqv4cr/FrrWZQdebWuuQWmsze8j1IK6NgM/uxbWukpP9Ut3l1d3S/asPa//Wfa2TnN4u/zZcXdYHx2of+6TDd+fwkZvZJkku65i6ul88/ITT1WP51lrrMGsl4Du5407ExMTExMTPX78ADxjO5IZsOEgAAAAASUVORK5CYII="
