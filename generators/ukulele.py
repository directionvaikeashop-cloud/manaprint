# -*- coding: utf-8 -*-
"""UKULÉLÉ — 10 boules · maquette de Maeva du 04/12/2026 (« ukulele_8_A4 »), reprise TELLE QUELLE — chiffres en GRAS
(choix de Maeva : « je préfère ce modèle, on va juste mettre les chiffres en gras »).
UNE CRÉATION TUKEA · 89 22 23 05 (jeu de 2KEA & Associé).

8 cartons par feuille A4 PAYSAGE (2 x 4), traits de coupe en pointillés.
Chaque carton : le ukulélé (tête et clés, manche avec le ruban « UKULÉLÉ » écrit en biais, caisse),
la fleur d'hibiscus, « UNE CRÉATION TUKEA / 89 22 23 05 », le N° en haut à gauche, et dans la caisse
5 colonnes B I N G O de 2 ronds (le dessin de sa maquette posé tel quel en image, les ronds tracés).

LA RÈGLE (celle de sa maquette) : DIX numéros, DEUX par colonne, le plus petit en haut —
   B 1-15 · I 16-30 · N 31-45 · G 46-60 · O 61-75.  Crieur : 1 à 75.
   Garde-fou : tous les cartons d'un même document sont différents.

CHIFFRES : Liberation Sans Narrow GRAS (l'écriture étroite de sa maquette, en gras, embarquée ici),
   NOIRS, 25 pt : grossis au maximum, sans jamais toucher le rond (≈ 1,3 pt de blanc).
COULEUR : le dessin prend la couleur du carton (6 couleurs de la gamme) ; chiffres et lettres noirs.
IMPRESSION : la planche est réduite pour garder 6 mm de marge (Konica / Sharp) ; le numéro de page
   est posé juste au-dessus de la grille, à droite. Le dessin est une image ordinaire (pas de pochoir).
"""
import io
try:
    from generators import securite as _sec
except Exception:
    _sec = None
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import mm

POLICE = "Helvetica"
POLICE_NUM = "Helvetica"          # remplacée plus bas par l'écriture étroite de sa maquette
NOIR = colors.black
GRIS_DESSIN = colors.Color(35 / 255.0, 35 / 255.0, 35 / 255.0)   # le gris de sa maquette
GRIS_ROND = colors.Color(0.14, 0.14, 0.14)
GRIS_CREDIT = colors.Color(0.25, 0.25, 0.25)
GRIS_TXT = colors.Color(0.3, 0.3, 0.3)
GRIS_COUPE = colors.Color(0.6, 0.6, 0.6)
# les 6 couleurs de la gamme : rose, violet, orange, vert, bleu, rouge
RAINBOW = ["#E91E63", "#8E24AA", "#F57C00", "#2E7D32", "#1E63C8", "#D32F2F"]

PAGE_W, PAGE_H = landscape(A4)
COLS, RANGS = 2, 4
CARTES_PAGE = COLS * RANGS            # 8
PLAGES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]
LETTRES = ["B", "I", "N", "G", "O"]

# --- sa maquette (points ; origine : bas gauche de la page) ---
_IMG_X0, _PAS_X = 51.59055, 420.9449          # bord gauche du 1er carton, pas entre colonnes
_IMG_Y0, _PAS_Y = 447.4946, 148.5355          # bas du carton du 1er rang, pas entre rangs
_IMG_W, _IMG_H = 317.4803, 147.2141
_COUPE_X = [420.9449]
_COUPE_Y = [446.4567, 297.6378, 148.8189]
# --- un carton (origine : bas gauche de l'image du carton) ---
_COL_X = [166.6144, 198.5679, 230.5213, 262.4747, 294.4281]   # centres des colonnes B I N G O
_RONDS_Y = [98.1427, 66.4175]                       # centres des ronds : rangée du haut, du bas
_RAYON = 15.2925                                    # ronds de sa maquette (trait 0,6)
# 04/12 (Maeva : « grossi au max les chiffres », puis « on va juste mettre les chiffres en gras ») :
#    chiffres GRAS 25 pt — le plus gros qui ne touche jamais le rond (≈ 1,3 pt de blanc au plus
#    serré) ; à 26 pt ça frôle.
_T_NUM = 25.0
_BASE_DY = -8.5                                     # ligne de base / centre du rond
_Y_LETTRE = 115.047
_RUBAN = (98.371, 87.986, 0.805928, 0.592013)       # origine et rotation du mot « UKULÉLÉ »

# --- encadrement : la planche réduite pour 6 mm de marge, place pour le n° de page au-dessus ---
_BB_X0, _BB_X1 = _IMG_X0, _IMG_X0 + (COLS - 1) * _PAS_X + _IMG_W
_BB_Y0, _BB_Y1 = _IMG_Y0 - (RANGS - 1) * _PAS_Y, _IMG_Y0 + _IMG_H
_MARGE = 6 * mm
_HAUT_NUM = 9.0
ECHELLE = min((PAGE_W - 2 * _MARGE) / (_BB_X1 - _BB_X0),
              (PAGE_H - 2 * _MARGE - _HAUT_NUM) / (_BB_Y1 - _BB_Y0), 1.0)
DECAL_X = (PAGE_W - (_BB_X1 - _BB_X0) * ECHELLE) / 2.0 - _BB_X0 * ECHELLE
DECAL_Y = (PAGE_H - _HAUT_NUM - (_BB_Y1 - _BB_Y0) * ECHELLE) / 2.0 - _BB_Y0 * ECHELLE


# Le dessin est posé en IMAGE ordinaire déjà teintée (gris en N&B, couleur du carton en couleur),
# fond blanc — pas en « pochoir » (ImageMask) que l'impression directe de la Konica refuse.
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
    """DIX numéros : deux par colonne B I N G O, le plus petit en haut."""
    return [sorted(rng.sample(range(lo, hi + 1), 2)) for lo, hi in PLAGES]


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


def _carton(c, ox, oy, grille, serie, teinte, telephone="", evenement_id=None):
    c.saveState()
    c.translate(ox, oy)
    c.drawImage(_image_teinte(_PNG, teinte), 0, 0, _IMG_W, _IMG_H)
    _txt(c, "N\u00b0 %06d" % serie, 8.504, 132.474, POLICE, 4.4, GRIS_TXT)
    _txt(c, "UNE CR\u00c9ATION TUKEA", 98.14, 27.389, POLICE, 4.4, GRIS_CREDIT, centre=True)
    _txt(c, ((telephone or "").strip() or "89 22 23 05"), 98.14, 21.719, POLICE, 4.4, GRIS_CREDIT, centre=True)
    # le mot « UKULÉLÉ » sur le ruban du manche, en biais comme sa maquette
    x, y, co, si = _RUBAN
    c.saveState()
    c.transform(co, si, -si, co, x, y)
    _txt(c, "UKUL\u00c9L\u00c9", -13.9498, -1.872, POLICE, 5.2, NOIR, espace=0.7)
    c.restoreState()
    for cx, lettre in zip(_COL_X, LETTRES):
        _txt(c, lettre, cx, _Y_LETTRE, "Helvetica-Bold", 6, NOIR, centre=True)
    # les 10 ronds (tracés comme sur sa maquette : fond blanc, trait fin de la couleur du dessin)
    c.setLineWidth(0.6)
    c.setStrokeColor(GRIS_ROND if teinte == GRIS_DESSIN else teinte)
    c.setFillColor(colors.white)
    for cx in _COL_X:
        for cy in _RONDS_Y:
            c.circle(cx, cy, _RAYON, stroke=1, fill=1)
    # les chiffres — objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    for cx, paire in zip(_COL_X, grille):
        for cy, n in zip(_RONDS_Y, paire):
            _txt(c, str(n), cx, cy + _BASE_DY, POLICE_NUM, _T_NUM, NOIR, centre=True)
    # 🔳 20/12 (Maeva) : le QR MANAPRINT À LA PLACE DE LA FLEUR d'hibiscus (les 10 numéros restent)
    if _sec is not None and evenement_id is not None and not _sec.sans_qr_actif() and not _sec.signature_active():
        c.setFillColor(colors.white)
        c.rect(0.6, 1.2, 45.4, 42.6, stroke=0, fill=1)
        _q = 40.0
        _sec.carton_qr_compact(c, 23.2 - _q / 2.0, 22.6 - _q / 2.0, _q, evenement_id, serie)
    c.restoreState()


def generer_pdf(nb_cartes=8, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", style="eco", evenement_id="", motif="",
                page_start=1, **_):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=1)
    c.setTitle("UKULELE")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    nb_pages = (nb_cartes + CARTES_PAGE - 1) // CARTES_PAGE
    rng = random.Random(990077 + int(serie_start))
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
            ox = _IMG_X0 + (idx % COLS) * _PAS_X
            oy = _IMG_Y0 - (idx // COLS) * _PAS_Y
            _carton(c, ox, oy, _tirer(rng, deja), s, teinte, telephone, evenement_id=evenement_id)
            faites += 1
        c.setStrokeColor(GRIS_COUPE)
        c.setLineWidth(0.4)
        c.setDash(2, 2)
        for x in _COUPE_X:
            c.line(x, _BB_Y0 - 3, x, _BB_Y1 + 3)
        # + un trait de coupe au-dessus du 1er rang : c'est lui que MANAPRINT prend pour le haut de la
        #   grille, et le « page N » reste au-dessus des cartons (pas sur les ronds du 1er ukulélé)
        for y in _COUPE_Y + [_BB_Y1 + 1.0]:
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
    with open("test_ukulele.pdf", "wb") as f:
        f.write(generer_pdf(nb_cartes=8, couleur=False).read())


_PNG = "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"
_ETROIT = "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JzwrFhUpPyggPTEdAtf+if6MJlB+VyVLSDZuqXMnPCgVQXqtbXCweT9Trf73DzxpTSwjQl47N19FJxw4VQAAAAAAAA0AogADAAEECQAAAFYAAAADAAEECQABACwAVgADAAEECQACAAgAggADAAEECQADACwAVgADAAEECQAEADYAigADAAEECQAFABwAwAADAAEECQAGADIA3AADAAEECQAHAKoBDgADAAEECQAIACQBuAADAAEECQAJACQBuAADAAEECQALABwB3AADAAEECQANAN4B+AADAAEECQAOAHwC1gBDAG8AcAB5AHIAaQBnAGgAdAAgADIAMAAxADAAIABPAHIAYQBjAGwAZQAgAGEAbgBkAC8AbwByACAAaQB0AHMAIABhAGYAZgBpAGwAaQBhAHQAZQBzAEwAaQBiAGUAcgBhAHQAaQBvAG4AIABTAGEAbgBzACAATgBhAHIAcgBvAHcAQgBvAGwAZABMAGkAYgBlAHIAYQB0AGkAbwBuACAAUwBhAG4AcwAgAE4AYQByAHIAbwB3ACAAQgBvAGwAZABWAGUAcgBzAGkAbwBuACAAMQAuADAANwAuADUATABpAGIAZQByAGEAdABpAG8AbgBTAGEAbgBzAE4AYQByAHIAbwB3AC0AQgBvAGwAZABMAGkAYgBlAHIAYQB0AGkAbwBuACAAaQBzACAAYQAgAHQAcgBhAGQAZQBtAGEAcgBrACAAbwBmACAAUgBlAGQAIABIAGEAdAAsACAASQBuAGMALgAgAHIAZQBnAGkAcwB0AGUAcgBlAGQAIABpAG4AIAB0AGgAZQAgAFUALgBTAC4AIABhAG4AZAAgAG8AdABoAGUAcgAgAGMAbwB1AG4AdAByAGkAZQBzAE8AcgBhAGMAbABlACAAQwBvAHIAcABvAHIAYQB0AGkAbwBuAHcAdwB3AC4AbwByAGEAYwBsAGUALgBjAG8AbQBMAGkAYwBlAG4AcwBlAGQAIAB1AG4AZABlAHIAIAB0AGgAZQAgAEwAaQBiAGUAcgBhAHQAaQBvAG4AIABGAG8AbgB0AHMAIABsAGkAYwBlAG4AcwBlACwAIABzAGUAZQAgAGgAdAB0AHAAcwA6AC8ALwBmAGUAZABvAHIAYQBwAHIAbwBqAGUAYwB0AC4AbwByAGcALwB3AGkAawBpAC8ATABpAGMAZQBuAHMAaQBuAGcALwBMAGkAYgBlAHIAYQB0AGkAbwBuAEYAbwBuAHQATABpAGMAZQBuAHMAZQBoAHQAdABwAHMAOgAvAC8AZgBlAGQAbwByAGEAcAByAG8AagBlAGMAdAAuAG8AcgBnAC8AdwBpAGsAaQAvAEwAaQBjAGUAbgBzAGkAbgBnAC8ATABpAGIAZQByAGEAdABpAG8AbgBGAG8AbgB0AEwAaQBjAGUAbgBzAGUAAwAAAAAAAP/+ANcAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMACAACAAoAAf//AAMAAQAAAAwAAAAAAAAAAgABAAEACwABAAAAAQAAAAoAHAAeAAFERkxUAAgABAAAAAD//wAAAAAAAAABAAAACgAyADQABERGTFQAGmN5cmwAJGdyZWsAJGxhdG4AJAAEAAAAAP//AAAAAAAAAAAAAAAA"

# l'écriture étroite de sa maquette (enregistrée ici, après _ETROIT)
try:
    import base64 as _b64f
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    if "UkuEtroitGras" not in _pm.getRegisteredFontNames():
        _pm.registerFont(_TTF("UkuEtroitGras", io.BytesIO(_b64f.b64decode(_ETROIT))))
    POLICE_NUM = "UkuEtroitGras"     # Liberation Sans Narrow Bold (chiffres seuls), l'écriture de sa maquette
except Exception:
    POLICE_NUM = "Helvetica"
