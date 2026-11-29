# -*- coding: utf-8 -*-
"""MANAPRINT — 4 COINS · 16 boules · maquette Canva de Maeva (28/11/2026, « coins4_canva_12_A4 »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : le titre 4 COINS, les 4 blocs arrondis de 2 x 2 cases, le numéro 89 52 98 83 (dessin
vectoriel de la maquette : en couleur, MANAPRINT repeint les blocs et le cadre, les chiffres restent
noirs), la plage écrite en petit au-dessus de chaque bloc, le N°.
RÈGLE (celle de 4 COINS, inchangée — 10/10) : haut-gauche 1-15 · haut-droite 61-75 · bas-gauche 16-30 ·
bas-droite 46-60, 4 numéros par bloc, ordre libre.   Crieur : 1-30 et 46-75.
Chiffres Latin Modern (l'écriture de 4 COINS) 34 pt (grossis au max), noirs.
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
    _pm.registerFont(_TTF("Coins4Chiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "Coins4Chiffres"
except Exception:
    pass
# 4 blocs de 2 x 2 cases (43,2 x 39,7) : haut-gauche, haut-droite, bas-gauche, bas-droite ; chaque bloc lu
# rangée par rangée ; plage en petit au-dessus de chaque bloc
def _bloc(x0, x1, y0, y1):
    return [(x, y) for y in (y0, y1) for x in (x0, x1)]
_POS = _bloc(30.12, 73.35, 163.0, 123.31) + _bloc(125.08, 168.31, 163.0, 123.31) + \
       _bloc(30.12, 73.35, 75.12, 35.43) + _bloc(125.08, 168.31, 75.12, 35.43)
CASES = [(x, y - 11.6, 34) for x, y in _POS]
LABELS = [("1-15", 22.0, 184.6, 4.2, True), ("61-75", 176.4, 184.6, 4.2, True),
          ("16-30", 22.0, 96.6, 4.2, True), ("46-60", 176.4, 96.6, 4.2, True)]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(n for lo in (1, 61, 16, 46) for n in rng.sample(range(lo, lo + 15), 4))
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
    if getattr(c, "_coins4_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG").replace(".5 .5 .5 RG", "0 0 0 RG").replace(".7 .7 .7 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("COINS4_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "COINS4_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._coins4_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("COINS4_CANVA")
    _txt(c, "N\u00b0 %06d" % serie, 9.070866, 199.7008, "Helvetica", 5, colors.Color(.4, .4, .4))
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
    c.setTitle("4 COINS")
    rng = random.Random(int(serie_start) * 100003 + 3093)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n188.7874 3.401575 l\n192.2348 3.401575 195.0236 6.190413 195.0236 9.637795 c\n195.0236 200.8346 l\n195.0236 204.282 192.2348 207.0709 188.7874 207.0709 c\n9.637795 207.0709 l\n6.190413 207.0709 3.401575 204.282 3.401575 200.8346 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\nBT 1 0 0 1 162.9408 6.80315 Tm /{H} 5 Tf 6 TL (89 52 98 83) Tj T* ET\nBT 1 0 0 1 0 0 Tm 2.5 Tc 1 0 0 1 64.45625 189.0709 Tm 0 0 0 rg /{H} 13 Tf 15.6 TL (4 COINS) Tj ET\n0 Tc\n.45 .45 .45 RG\n.6 w\nn 51.73228 103.4646 m 51.73228 182.8346 l S\nn 8.503937 143.1496 m 94.96063 143.1496 l S\n1 w\nn\n17.00787 103.4646 m\n86.45669 103.4646 l\n91.15767 103.4646 94.96063 107.2675 94.96063 111.9685 c\n94.96063 174.3307 l\n94.96063 179.0317 91.15767 182.8346 86.45669 182.8346 c\n17.00787 182.8346 l\n12.3069 182.8346 8.503937 179.0317 8.503937 174.3307 c\n8.503937 111.9685 l\n8.503937 107.2675 12.3069 103.4646 17.00787 103.4646 c\nh\nS\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n.45 .45 .45 RG\n.6 w\nn 146.6929 103.4646 m 146.6929 182.8346 l S\nn 103.4646 143.1496 m 189.9213 143.1496 l S\n1 w\nn\n111.9685 103.4646 m\n181.4173 103.4646 l\n186.1183 103.4646 189.9213 107.2675 189.9213 111.9685 c\n189.9213 174.3307 l\n189.9213 179.0317 186.1183 182.8346 181.4173 182.8346 c\n111.9685 182.8346 l\n107.2675 182.8346 103.4646 179.0317 103.4646 174.3307 c\n103.4646 111.9685 l\n103.4646 107.2675 107.2675 103.4646 111.9685 103.4646 c\nh\nS\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n.45 .45 .45 RG\n.6 w\nn 51.73228 15.59055 m 51.73228 94.96063 l S\nn 8.503937 55.27559 m 94.96063 55.27559 l S\n1 w\nn\n17.00787 15.59055 m\n86.45669 15.59055 l\n91.15767 15.59055 94.96063 19.39351 94.96063 24.09449 c\n94.96063 86.45669 l\n94.96063 91.15767 91.15767 94.96063 86.45669 94.96063 c\n17.00787 94.96063 l\n12.3069 94.96063 8.503937 91.15767 8.503937 86.45669 c\n8.503937 24.09449 l\n8.503937 19.39351 12.3069 15.59055 17.00787 15.59055 c\nh\nS\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n.45 .45 .45 RG\n.6 w\nn 146.6929 15.59055 m 146.6929 94.96063 l S\nn 103.4646 55.27559 m 189.9213 55.27559 l S\n1 w\nn\n111.9685 15.59055 m\n181.4173 15.59055 l\n186.1183 15.59055 189.9213 19.39351 189.9213 24.09449 c\n189.9213 86.45669 l\n189.9213 91.15767 186.1183 94.96063 181.4173 94.96063 c\n111.9685 94.96063 l\n107.2675 94.96063 103.4646 91.15767 103.4646 86.45669 c\n103.4646 24.09449 l\n103.4646 19.39351 107.2675 15.59055 111.9685 15.59055 c\nh\nS\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg\n0 0 0 rg'
_PNG = []
