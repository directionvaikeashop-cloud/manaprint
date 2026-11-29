# -*- coding: utf-8 -*-
"""MANAPRINT — LETTRE U · 13 boules · maquette Canva de Maeva (28/11/2026, « lettre_u_canva_12_A4 »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : le grand U gris clair et ses 13 cases, le titre LETTRE U, les étoiles (dessin vectoriel
de la maquette : en couleur, MANAPRINT repeint le contour du U, les cases et les étoiles, les chiffres
restent noirs), la plage écrite à côté de chaque bras et au-dessus des cases du fond, le N°.
RÈGLE (celle de LETTRE U, inchangée) : bras gauche = 5 numéros de 1 à 15 triés de haut en bas (le 5e est
le coin) · fond = un 16-30, un 31-45, un 46-60 · bras droit = 5 numéros de 61 à 75 triés de haut en bas.
Crieur : 1 à 75.   Chiffres Latin Modern (l'écriture de LETTRE U) 30 pt, noirs.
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
    _pm.registerFont(_TTF("LettreUChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "LettreUChiffres"
except Exception:
    pass
# cases (33,7 x 31,7) : bras gauche de haut en bas (coin compris), fond de gauche à droite,
# bras droit de haut en bas (coin compris)
_YS = (169.51, 135.78, 102.05, 68.31, 34.58)
_POS = [(29.20, y) for y in _YS] + [(x, 34.58) for x in (64.91, 99.69, 134.46)] + [(169.23, y) for y in _YS]
CASES = [(x, y - 10.06, 30) for x, y in _POS]
LABELS = [("1-15", 52.5, 177.5, 4.6, False), ("61-75", 133.2, 177.5, 4.6, False)] + \
         [(p, x, 56.4, 4.6, True) for p, x in zip(("16-30", "31-45", "46-60"), (64.91, 99.69, 134.46))]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(sorted(rng.sample(range(1, 16), 5)) + [rng.randint(a, b) for a, b in ((16, 30), (31, 45), (46, 60))]
                  + sorted(rng.sample(range(61, 76), 5)))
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
    if getattr(c, "_lettre_u_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG").replace(".3 .3 .3 RG", "0 0 0 RG").replace(".45 .45 .45 rg", "0 0 0 rg")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("LETTRE_U_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "LETTRE_U_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._lettre_u_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("LETTRE_U_CANVA")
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
    c.setTitle("LETTRE U")
    rng = random.Random(int(serie_start) * 100003 + 2903)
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


_DESSIN = '.93 .93 .93 rg\n.3 .3 .3 RG\n1 w\nn 8.220472 189.4961 m 8.220472 41.52756 l 8.220472 41.52756 l 8.220472 26.65501 20.27706 14.59843 35.14961 14.59843 c 163.2756 14.59843 l 163.2756 14.59843 l 178.1481 14.59843 190.2047 26.65501 190.2047 41.52756 c 190.2047 189.4961 l 148.252 189.4961 l 148.252 62.7874 l 148.252 61.37008 l 148.252 61.37008 l 148.252 55.89072 143.8101 51.44882 138.3307 51.44882 c 60.09449 51.44882 l 60.09449 51.44882 l 54.61513 51.44882 50.17323 55.89072 50.17323 61.37008 c 50.17323 189.4961 l h\nB*\n.45 .45 .45 RG\n.9 w\n1 1 1 rg\n1 1 1 rg\nn\n16.86614 153.6378 m\n41.52756 153.6378 l\n44.03475 153.6378 46.06299 155.666 46.06299 158.1732 c\n46.06299 180.8504 l\n46.06299 183.3576 44.03475 185.3858 41.52756 185.3858 c\n16.86614 185.3858 l\n14.35895 185.3858 12.33071 183.3576 12.33071 180.8504 c\n12.33071 158.1732 l\n12.33071 155.666 14.35895 153.6378 16.86614 153.6378 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n156.8976 153.6378 m\n181.5591 153.6378 l\n184.0662 153.6378 186.0945 155.666 186.0945 158.1732 c\n186.0945 180.8504 l\n186.0945 183.3576 184.0662 185.3858 181.5591 185.3858 c\n156.8976 185.3858 l\n154.3905 185.3858 152.3622 183.3576 152.3622 180.8504 c\n152.3622 158.1732 l\n152.3622 155.666 154.3905 153.6378 156.8976 153.6378 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 119.9055 m\n41.52756 119.9055 l\n44.03475 119.9055 46.06299 121.9338 46.06299 124.4409 c\n46.06299 147.1181 l\n46.06299 149.6253 44.03475 151.6535 41.52756 151.6535 c\n16.86614 151.6535 l\n14.35895 151.6535 12.33071 149.6253 12.33071 147.1181 c\n12.33071 124.4409 l\n12.33071 121.9338 14.35895 119.9055 16.86614 119.9055 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n156.8976 119.9055 m\n181.5591 119.9055 l\n184.0662 119.9055 186.0945 121.9338 186.0945 124.4409 c\n186.0945 147.1181 l\n186.0945 149.6253 184.0662 151.6535 181.5591 151.6535 c\n156.8976 151.6535 l\n154.3905 151.6535 152.3622 149.6253 152.3622 147.1181 c\n152.3622 124.4409 l\n152.3622 121.9338 154.3905 119.9055 156.8976 119.9055 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 86.17323 m\n41.52756 86.17323 l\n44.03475 86.17323 46.06299 88.20147 46.06299 90.70866 c\n46.06299 113.3858 l\n46.06299 115.893 44.03475 117.9213 41.52756 117.9213 c\n16.86614 117.9213 l\n14.35895 117.9213 12.33071 115.893 12.33071 113.3858 c\n12.33071 90.70866 l\n12.33071 88.20147 14.35895 86.17323 16.86614 86.17323 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n156.8976 86.17323 m\n181.5591 86.17323 l\n184.0662 86.17323 186.0945 88.20147 186.0945 90.70866 c\n186.0945 113.3858 l\n186.0945 115.893 184.0662 117.9213 181.5591 117.9213 c\n156.8976 117.9213 l\n154.3905 117.9213 152.3622 115.893 152.3622 113.3858 c\n152.3622 90.70866 l\n152.3622 88.20147 154.3905 86.17323 156.8976 86.17323 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 52.44094 m\n41.52756 52.44094 l\n44.03475 52.44094 46.06299 54.46919 46.06299 56.97638 c\n46.06299 79.65354 l\n46.06299 82.16073 44.03475 84.18898 41.52756 84.18898 c\n16.86614 84.18898 l\n14.35895 84.18898 12.33071 82.16073 12.33071 79.65354 c\n12.33071 56.97638 l\n12.33071 54.46919 14.35895 52.44094 16.86614 52.44094 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n156.8976 52.44094 m\n181.5591 52.44094 l\n184.0662 52.44094 186.0945 54.46919 186.0945 56.97638 c\n186.0945 79.65354 l\n186.0945 82.16073 184.0662 84.18898 181.5591 84.18898 c\n156.8976 84.18898 l\n154.3905 84.18898 152.3622 82.16073 152.3622 79.65354 c\n152.3622 56.97638 l\n152.3622 54.46919 154.3905 52.44094 156.8976 52.44094 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n16.86614 18.70866 m\n41.52756 18.70866 l\n44.03475 18.70866 46.06299 20.73691 46.06299 23.24409 c\n46.06299 45.92126 l\n46.06299 48.42845 44.03475 50.45669 41.52756 50.45669 c\n16.86614 50.45669 l\n14.35895 50.45669 12.33071 48.42845 12.33071 45.92126 c\n12.33071 23.24409 l\n12.33071 20.73691 14.35895 18.70866 16.86614 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n156.8976 18.70866 m\n181.5591 18.70866 l\n184.0662 18.70866 186.0945 20.73691 186.0945 23.24409 c\n186.0945 45.92126 l\n186.0945 48.42845 184.0662 50.45669 181.5591 50.45669 c\n156.8976 50.45669 l\n154.3905 50.45669 152.3622 48.42845 152.3622 45.92126 c\n152.3622 23.24409 l\n152.3622 20.73691 154.3905 18.70866 156.8976 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n52.58268 18.70866 m\n76.29921 18.70866 l\n78.8064 18.70866 80.83465 20.73691 80.83465 23.24409 c\n80.83465 45.92126 l\n80.83465 48.42845 78.8064 50.45669 76.29921 50.45669 c\n52.58268 50.45669 l\n50.07549 50.45669 48.04724 48.42845 48.04724 45.92126 c\n48.04724 23.24409 l\n48.04724 20.73691 50.07549 18.70866 52.58268 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n87.35433 18.70866 m\n111.0709 18.70866 l\n113.5781 18.70866 115.6063 20.73691 115.6063 23.24409 c\n115.6063 45.92126 l\n115.6063 48.42845 113.5781 50.45669 111.0709 50.45669 c\n87.35433 50.45669 l\n84.84714 50.45669 82.8189 48.42845 82.8189 45.92126 c\n82.8189 23.24409 l\n82.8189 20.73691 84.84714 18.70866 87.35433 18.70866 c\nh\nB*\n0 0 0 rg\n1 1 1 rg\nn\n122.126 18.70866 m\n145.8425 18.70866 l\n148.3497 18.70866 150.378 20.73691 150.378 23.24409 c\n150.378 45.92126 l\n150.378 48.42845 148.3497 50.45669 145.8425 50.45669 c\n122.126 50.45669 l\n119.6188 50.45669 117.5906 48.42845 117.5906 45.92126 c\n117.5906 23.24409 l\n117.5906 20.73691 119.6188 18.70866 122.126 18.70866 c\nh\nB*\n0 0 0 rg\n0 0 0 rg\nq\nBT 1 0 0 1 0 0 Tm 1.8 Tc 1 0 0 1 66.45987 159.4488 Tm /{H} 12 Tf 14.4 TL (LETTRE U) Tj ET\nQ\n.45 .45 .45 RG\n.5 w\n.45 .45 .45 rg\nn 99.2126 142.1575 m 96.66337 136.0284 l 90.04651 135.4979 l 95.08786 131.1795 l 93.54764 124.7225 l 99.2126 128.1827 l 104.8776 124.7225 l 103.3373 131.1795 l 108.3787 135.4979 l 101.7618 136.0284 l h\nS\n.45 .45 .45 rg\nn 73.70079 116.0787 m 72.05129 112.1129 l 67.76979 111.7696 l 71.03184 108.9753 l 70.03523 104.7973 l 73.70079 107.0362 l 77.36635 104.7973 l 76.36974 108.9753 l 79.63179 111.7696 l 75.35029 112.1129 l h\nS\n.45 .45 .45 rg\nn 124.7244 116.0787 m 123.0749 112.1129 l 118.7934 111.7696 l 122.0555 108.9753 l 121.0589 104.7973 l 124.7244 107.0362 l 128.39 104.7973 l 127.3934 108.9753 l 130.6554 111.7696 l 126.3739 112.1129 l h\nS\n.45 .45 .45 rg\nn 85.03937 88.86614 m 83.83973 85.98187 l 80.72592 85.73223 l 83.09832 83.70002 l 82.37351 80.66147 l 85.03937 82.28976 l 87.70523 80.66147 l 86.98042 83.70002 l 89.35282 85.73223 l 86.23901 85.98187 l h\nB*\n.45 .45 .45 rg\nn 113.3858 88.86614 m 112.1862 85.98187 l 109.0724 85.73223 l 111.4448 83.70002 l 110.72 80.66147 l 113.3858 82.28976 l 116.0517 80.66147 l 115.3269 83.70002 l 117.6993 85.73223 l 114.5855 85.98187 l h\nB*\n.45 .45 .45 rg\nn 99.2126 101.9055 m 98.31287 99.74231 l 95.97751 99.55508 l 97.75681 98.03092 l 97.2132 95.75201 l 99.2126 96.97323 l 101.212 95.75201 l 100.6684 98.03092 l 102.4477 99.55508 l 100.1123 99.74231 l h\nB*\n.35 .35 .35 rg'
_PNG = []
