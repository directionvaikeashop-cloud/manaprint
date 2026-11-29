# -*- coding: utf-8 -*-
"""MANAPRINT — MANUREVA EXPRESS 75 · 5 boules (RANIHEI) · maquette Canva de Maeva
(28/11/2026, « manureva_express75_canva_12_A4_v2 »).
Reprise TELLE QUELLE : 12 billets / feuille A4 PAYSAGE (3 x 4), traits de coupe en pointillés.
Chaque billet : MANUREVA en lettres creuses, EXPRESS 75, l'avion (dessin Canva posé en pochoir :
en couleur, MANAPRINT le repeint avec les hublots, les chiffres restent noirs), 5 hublots,
RANIHEI 87 77 39 19, le N°.
RÈGLE (lue sur la maquette de Maeva) : 5 numéros de gauche à droite, un par colonne du bingo —
   1-15 · 16-30 · 31-45 · 46-60 · 61-75.   Crieur : 1 à 75.
Chiffres Helvetica gras 28 pt noirs, comme sur la maquette.
Le tout est réduit pour garder 6 mm de marge d'impression (Konica / Sharp)."""

import io, random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors

try:
    from generators import canva_masque as _masque
except Exception:
    import canva_masque as _masque

PAGE_W, PAGE_H = landscape(A4)
COLS, RANGS = 3, 4
CARTES_PAGE = COLS * RANGS                # 12
CELL_W, CELL_H = 280.6299, 148.8189
NOIR = colors.black
POLICE_NUM = "Helvetica-Bold"
# (centre x, ligne de base, taille) : les 5 hublots, de gauche à droite
CASES = [(61.500, 53.200, 30), (100.800, 53.200, 30), (140.100, 53.200, 30), (179.300, 53.200, 30), (218.600, 53.200, 30)]
_IMGS = [(2.267717, 15.87402, 276.378, 94.66284)]

# 🏷️ 28/11 (Maeva : « mettre les plages ») : la plage écrite près de chaque numéro
LABELS = [
    ('1-15', 61.500, 81.400, 5.0, True),
    ('16-30', 100.800, 81.400, 5.0, True),
    ('31-45', 140.100, 81.400, 5.0, True),
    ('46-60', 179.300, 81.400, 5.0, True),
    ('61-75', 218.600, 81.400, 5.0, True),
]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(rng.randint(lo, lo + 14) for lo in (1, 16, 31, 46, 61))
        if t not in _DEJA:
            break
    _DEJA.add(t)
    return t


def _txt(c, s, x, y, police, taille, col, centre=False):
    w = c.stringWidth(s, police, taille)
    t = c.beginText(x - w / 2.0 if centre else x, y); t.setFont(police, taille)
    t.setFillColor(col); t.textOut(s)
    c.drawText(t)


def _en_teinte():
    import sys
    for nom in ("app", "__main__"):
        m = sys.modules.get(nom)
        e = getattr(m, "_TEINTE_ETAT", None) if m else None
        if e is not None and getattr(e, "canva", False):
            return True
    return False


def _modele(c):
    if getattr(c, "_manureva_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".35 .35 .35 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("MANUREVA_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h = _IMGS[i]
            _masque.poser(c, "MANUREVA_IMG_%d" % i, base64.b64decode(_PNG[i]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._manureva_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("MANUREVA_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 9.637795, 136.3465, "Helvetica-Bold", 5, colors.Color(.2, .2, .2))
    for (x, y, t), n in zip(CASES, nums):
        _txt(c, str(n), x, y, POLICE_NUM, t, col, centre=True)
    for pl_, lx_, ly_, ls_, ctr_ in LABELS:
        w_ = c.stringWidth(pl_, "Helvetica-Bold", ls_)
        c.setFillColor(colors.white)          # petit fond blanc : la plage reste lisible sur le trait
        c.rect(lx_ - w_ / 2.0 - 0.8, ly_ - 1.1, w_ + 1.6, ls_ + 1.0, stroke=0, fill=1)
        _txt(c, pl_, lx_, ly_, "Helvetica-Bold", ls_, NOIR, centre=ctr_)
    c.restoreState()


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="", **_ig):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("MANUREVA EXPRESS 75 · 5 boules")
    rng = random.Random(int(serie_start) * 100003 + 2808)
    _DEJA.clear()
    serie = int(serie_start)
    faits = 0
    try:
        no_page = max(1, int(page_start))
    except Exception:
        no_page = 1
    while faits < n_:
        c.setFillColor(colors.Color(0.5, 0.5, 0.5)); c.setFont("Helvetica", 7)
        c.drawRightString(PAGE_W - DECAL_X, PAGE_H - DECAL_Y / 2.0 - 2.5, "page %d" % no_page)
        entete = "  ·  ".join(t for t in ((nom_evenement or "").strip(), (date_lieu or "").strip()) if t)
        if entete:
            c.setFillColor(NOIR); c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(PAGE_W / 2.0, PAGE_H - DECAL_Y / 2.0 - 2.5, entete)
        c.saveState()
        c.translate(DECAL_X, DECAL_Y); c.scale(ECHELLE, ECHELLE)
        for idx in range(CARTES_PAGE):
            if faits >= n_:
                break
            ox = (idx % COLS) * CELL_W
            oy = (RANGS - 1 - idx // COLS) * CELL_H
            _billet(c, ox, oy, serie, _numeros(rng), NOIR)
            serie += 1
            faits += 1
        c.setStrokeColor(colors.Color(0.5, 0.5, 0.5)); c.setLineWidth(0.3); c.setDash(2, 2)
        for i in range(1, COLS):
            c.line(i * CELL_W, 0, i * CELL_W, RANGS * CELL_H)
        for j in range(1, RANGS):
            c.line(0, j * CELL_H, COLS * CELL_W, j * CELL_H)
        c.restoreState()
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


_DESSIN = '.35 .35 .35 RG\n.9 w\nn\n10.77165 2.834646 m\n269.8583 2.834646 l\n274.2458 2.834646 277.7953 6.384076 277.7953 10.77165 c\n277.7953 138.0472 l\n277.7953 142.4348 274.2458 145.9843 269.8583 145.9843 c\n10.77165 145.9843 l\n6.384076 145.9843 2.834646 142.4348 2.834646 138.0472 c\n2.834646 10.77165 l\n2.834646 6.384076 6.384076 2.834646 10.77165 2.834646 c\nh\nS\n.2 .2 .2 rg\nq\n1 1 1 rg\n0 0 0 RG\n.55 w\nBT 1 0 0 1 0 0 Tm 1 Tc 2 Tr 1 0 0 1 92.00963 127.2756 Tm /{HB} 16 Tf 19.2 TL (MANUREVA) Tj ET\nQ\nq\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 1.2 Tc 1 0 0 1 112.9036 114.2362 Tm /{HB} 7.2 Tf 8.64 TL (EXPRESS 75) Tj ET\nQ\n@IMG0@\n0 0 0 RG\n1 1 1 rg\n.85 w\nn\n55.41732 48.44892 m\n67.6063 48.44892 l\n74.81446 48.44892 80.64567 54.28012 80.64567 61.48829 c\n80.64567 66.59065 l\n80.64567 73.79881 74.81446 79.63002 67.6063 79.63002 c\n55.41732 79.63002 l\n48.20916 79.63002 42.37795 73.79881 42.37795 66.59065 c\n42.37795 61.48829 l\n42.37795 54.28012 48.20916 48.44892 55.41732 48.44892 c\nh\nB*\n.1 .1 .1 rg\n0 0 0 RG\n1 1 1 rg\n.85 w\nn\n94.67717 48.44892 m\n106.8661 48.44892 l\n114.0743 48.44892 119.9055 54.28012 119.9055 61.48829 c\n119.9055 66.59065 l\n119.9055 73.79881 114.0743 79.63002 106.8661 79.63002 c\n94.67717 79.63002 l\n87.469 79.63002 81.6378 73.79881 81.6378 66.59065 c\n81.6378 61.48829 l\n81.6378 54.28012 87.469 48.44892 94.67717 48.44892 c\nh\nB*\n.1 .1 .1 rg\n0 0 0 RG\n1 1 1 rg\n.85 w\nn\n133.937 48.44892 m\n146.126 48.44892 l\n153.3341 48.44892 159.1654 54.28012 159.1654 61.48829 c\n159.1654 66.59065 l\n159.1654 73.79881 153.3341 79.63002 146.126 79.63002 c\n133.937 79.63002 l\n126.7288 79.63002 120.8976 73.79881 120.8976 66.59065 c\n120.8976 61.48829 l\n120.8976 54.28012 126.7288 48.44892 133.937 48.44892 c\nh\nB*\n.1 .1 .1 rg\n0 0 0 RG\n1 1 1 rg\n.85 w\nn\n173.1969 48.44892 m\n185.3858 48.44892 l\n192.594 48.44892 198.4252 54.28012 198.4252 61.48829 c\n198.4252 66.59065 l\n198.4252 73.79881 192.594 79.63002 185.3858 79.63002 c\n173.1969 79.63002 l\n165.9887 79.63002 160.1575 73.79881 160.1575 66.59065 c\n160.1575 61.48829 l\n160.1575 54.28012 165.9887 48.44892 173.1969 48.44892 c\nh\nB*\n.1 .1 .1 rg\n0 0 0 RG\n1 1 1 rg\n.85 w\nn\n212.4567 48.44892 m\n224.6457 48.44892 l\n231.8538 48.44892 237.685 54.28012 237.685 61.48829 c\n237.685 66.59065 l\n237.685 73.79881 231.8538 79.63002 224.6457 79.63002 c\n212.4567 79.63002 l\n205.2485 79.63002 199.4173 73.79881 199.4173 66.59065 c\n199.4173 61.48829 l\n199.4173 54.28012 205.2485 48.44892 212.4567 48.44892 c\nh\nB*\n.1 .1 .1 rg\n.25 .25 .25 rg\nBT 1 0 0 1 0 0 Tm .8 Tc 1 0 0 1 106.8457 7.653543 Tm /{HB} 5.2 Tf 6.24 TL (RANIHEI  87 77 39 19) Tj ET'
_PNG = ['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']
