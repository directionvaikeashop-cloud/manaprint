# -*- coding: utf-8 -*-
"""MANAPRINT — LETTRE L · 9 boules · maquette Canva de Maeva (28/11/2026, « lettre_l_canva_12_A4 »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : le grand L gris clair et ses 9 cases, le titre LETTRE L, les étoiles (dessin vectoriel
de la maquette : en couleur, MANAPRINT repeint le cadre du L, les cases et les étoiles, les chiffres
restent noirs), la plage écrite à côté du bras et au-dessus de chaque case du pied, le N°.
RÈGLE (celle de LETTRE L, inchangée) : bras = 5 numéros de 1 à 15 triés de haut en bas (le 5e est le
coin) · pied = un 16-30, un 31-45, un 46-60, un 61-75.   Crieur : 1 à 75.
Chiffres Latin Modern (l'écriture de LETTRE L) 30 pt, noirs.
Le tout est réduit pour garder 6 mm de marge d'impression (Konica / Sharp)."""

import io, random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors

try:
    from generators import canva_masque as _masque
except Exception:
    import canva_masque as _masque

PAGE_W, PAGE_H = A4
COLS, RANGS = 3, 4
CARTES_PAGE = COLS * RANGS                # 12
CELL_W, CELL_H = 198.4252, 210.4724
NOIR = colors.black
POLICE_NUM = "Times-Roman"
try:
    import os as _os
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("LettreLChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "LettreLChiffres"
except Exception:
    pass
# cases (33,7 x 31,7) : le bras de haut en bas (le 5e est le coin), puis le pied de gauche à droite
_BRAS = [(29.20, y) for y in (169.51, 135.78, 102.05, 68.31, 34.58)]
_PIED = [(x, 34.58) for x in (64.91, 99.92, 134.93, 169.94)]
CASES = [(x, y - 10.06, 30) for x, y in _BRAS + _PIED]
LABELS = [("1-15", 52.5, 177.5, 4.6, False)] + [(p, x, 56.4, 4.6, True) for p, (x, y) in
                                                zip(("16-30", "31-45", "46-60", "61-75"), _PIED)]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(sorted(rng.sample(range(1, 16), 5)) + [rng.randint(a, b) for a, b in ((16, 30), (31, 45), (46, 60), (61, 75))])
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
    if getattr(c, "_lettre_l_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG").replace(".3 .3 .3 RG", "0 0 0 RG").replace(".45 .45 .45 rg", "0 0 0 rg")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("LETTRE_L_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "LETTRE_L_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._lettre_l_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("LETTRE_L_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 6.23622, 199.7008, "Helvetica", 5.5, colors.Color(.35, .35, .35))
    for (x, y, t), n in zip(CASES, nums):
        s_ = str(n)
        w_ = c.stringWidth(s_, POLICE_NUM, t)
        to_ = c.beginText(x - w_ / 2.0, y); to_.setFont(POLICE_NUM, t)
        to_.setFillColor(col); to_.textOut(s_); c.drawText(to_)
    for pl_, lx_, ly_, ls_, ctr_ in LABELS:
        _txt(c, pl_, lx_, ly_, "Helvetica-Bold", ls_, NOIR, centre=ctr_)
    c.restoreState()


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="", **_ig):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("LETTRE L")
    rng = random.Random(int(serie_start) * 100003 + 2893)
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


_DESSIN = '.93 .93 .93 rg\n.3 .3 .3 RG\n1 w\nn 8.220472 189.4961 m 8.220472 31.6063 l 8.220472 31.6063 l 8.220472 22.21311 15.83516 14.59843 25.22835 14.59843 c 181.7008 14.59843 l 181.7008 14.59843 l 186.3974 14.59843 190.2047 18.40577 190.2047 23.10236 c 190.2047 54.56693 l 190.2047 46.06299 l 190.2047 50.75959 186.3974 54.56693 181.7008 54.56693 c 58.67717 54.56693 l 58.67717 54.56693 l 53.98057 54.56693 50.17323 58.37427 50.17323 63.07087 c 50.17323 189.4961 l h\nB*\n.45 .45 .45 RG\n.9 w\n1 1 1 rg\n1 1 1 rg\nn\n16.86614 153.6378 m\n41.52756 153.6378 l\n44.03475 153.6378 46.06299 155.666 46.06299 158.1732 c\n46.06299 180.8504 l\n46.06299 183.3576 44.03475 185.3858 41.52756 185.3858 c\n16.86614 185.3858 l\n14.35895 185.3858 12.33071 183.3576 12.33071 180.8504 c\n12.33071 158.1732 l\n12.33071 155.666 14.35895 153.6378 16.86614 153.6378 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 119.9055 m\n41.52756 119.9055 l\n44.03475 119.9055 46.06299 121.9338 46.06299 124.4409 c\n46.06299 147.1181 l\n46.06299 149.6253 44.03475 151.6535 41.52756 151.6535 c\n16.86614 151.6535 l\n14.35895 151.6535 12.33071 149.6253 12.33071 147.1181 c\n12.33071 124.4409 l\n12.33071 121.9338 14.35895 119.9055 16.86614 119.9055 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 86.17323 m\n41.52756 86.17323 l\n44.03475 86.17323 46.06299 88.20147 46.06299 90.70866 c\n46.06299 113.3858 l\n46.06299 115.893 44.03475 117.9213 41.52756 117.9213 c\n16.86614 117.9213 l\n14.35895 117.9213 12.33071 115.893 12.33071 113.3858 c\n12.33071 90.70866 l\n12.33071 88.20147 14.35895 86.17323 16.86614 86.17323 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 52.44094 m\n41.52756 52.44094 l\n44.03475 52.44094 46.06299 54.46919 46.06299 56.97638 c\n46.06299 79.65354 l\n46.06299 82.16073 44.03475 84.18898 41.52756 84.18898 c\n16.86614 84.18898 l\n14.35895 84.18898 12.33071 82.16073 12.33071 79.65354 c\n12.33071 56.97638 l\n12.33071 54.46919 14.35895 52.44094 16.86614 52.44094 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 18.70866 m\n41.52756 18.70866 l\n44.03475 18.70866 46.06299 20.73691 46.06299 23.24409 c\n46.06299 45.92126 l\n46.06299 48.42845 44.03475 50.45669 41.52756 50.45669 c\n16.86614 50.45669 l\n14.35895 50.45669 12.33071 48.42845 12.33071 45.92126 c\n12.33071 23.24409 l\n12.33071 20.73691 14.35895 18.70866 16.86614 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n52.58268 18.70866 m\n76.53543 18.70866 l\n79.04262 18.70866 81.07087 20.73691 81.07087 23.24409 c\n81.07087 45.92126 l\n81.07087 48.42845 79.04262 50.45669 76.53543 50.45669 c\n52.58268 50.45669 l\n50.07549 50.45669 48.04724 48.42845 48.04724 45.92126 c\n48.04724 23.24409 l\n48.04724 20.73691 50.07549 18.70866 52.58268 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n87.59055 18.70866 m\n111.5433 18.70866 l\n114.0505 18.70866 116.0787 20.73691 116.0787 23.24409 c\n116.0787 45.92126 l\n116.0787 48.42845 114.0505 50.45669 111.5433 50.45669 c\n87.59055 50.45669 l\n85.08336 50.45669 83.05512 48.42845 83.05512 45.92126 c\n83.05512 23.24409 l\n83.05512 20.73691 85.08336 18.70866 87.59055 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n122.5984 18.70866 m\n146.5512 18.70866 l\n149.0584 18.70866 151.0866 20.73691 151.0866 23.24409 c\n151.0866 45.92126 l\n151.0866 48.42845 149.0584 50.45669 146.5512 50.45669 c\n122.5984 50.45669 l\n120.0912 50.45669 118.063 48.42845 118.063 45.92126 c\n118.063 23.24409 l\n118.063 20.73691 120.0912 18.70866 122.5984 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n157.6063 18.70866 m\n181.5591 18.70866 l\n184.0662 18.70866 186.0945 20.73691 186.0945 23.24409 c\n186.0945 45.92126 l\n186.0945 48.42845 184.0662 50.45669 181.5591 50.45669 c\n157.6063 50.45669 l\n155.0991 50.45669 153.0709 48.42845 153.0709 45.92126 c\n153.0709 23.24409 l\n153.0709 20.73691 155.0991 18.70866 157.6063 18.70866 c\nh\nB*\n0 0 0 rg\n0 0 0 rg\nq\nBT 1 0 0 1 0 0 Tm 1.8 Tc 1 0 0 1 86.73156 159.4488 Tm /{H} 12 Tf 14.4 TL (LETTRE L) Tj ET\nQ\n.45 .45 .45 RG\n.5 w\n.45 .45 .45 rg\nn 118.4882 141.5906 m 115.3391 134.0193 l 107.1654 133.364 l 113.3929 128.0295 l 111.4903 120.0533 l 118.4882 124.3276 l 125.4861 120.0533 l 123.5835 128.0295 l 129.811 133.364 l 121.6372 134.0193 l h\nS\n.45 .45 .45 rg\nn 84.47244 105.874 m 82.52303 101.1871 l 77.46308 100.7814 l 81.31823 97.47907 l 80.14042 92.54142 l 84.47244 95.1874 l 88.80446 92.54142 l 87.62665 97.47907 l 91.4818 100.7814 l 86.42185 101.1871 l h\nS\n.45 .45 .45 rg\nn 152.5039 105.874 m 150.5545 101.1871 l 145.4946 100.7814 l 149.3497 97.47907 l 148.1719 92.54142 l 152.5039 95.1874 l 156.836 92.54142 l 155.6581 97.47907 l 159.5133 100.7814 l 154.4533 101.1871 l h\nS\n.45 .45 .45 rg\nn 101.4803 78.09449 m 100.1307 74.84968 l 96.62768 74.56884 l 99.29663 72.2826 l 98.48122 68.86423 l 101.4803 70.69606 l 104.4794 68.86423 l 103.664 72.2826 l 106.3329 74.56884 l 102.8299 74.84968 l h\nB*\n.45 .45 .45 rg\nn 135.4961 78.09449 m 134.1465 74.84968 l 130.6434 74.56884 l 133.3124 72.2826 l 132.497 68.86423 l 135.4961 70.69606 l 138.4952 68.86423 l 137.6797 72.2826 l 140.3487 74.56884 l 136.8457 74.84968 l h\nB*\n.45 .45 .45 rg\nn 118.4882 96.80315 m 117.4385 94.27941 l 114.7139 94.06098 l 116.7898 92.28279 l 116.1556 89.62406 l 118.4882 91.04882 l 120.8208 89.62406 l 120.1866 92.28279 l 122.2625 94.06098 l 119.5379 94.27941 l h\nB*\n.35 .35 .35 rg'
_PNG = []
