# -*- coding: utf-8 -*-
"""MANAPRINT — RAI · 8 boules · maquette Canva de Maeva (28/11/2026, « rai_canva_16_A4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : les lettres R A I avec leur plage écrite à côté, la grille 3 x 3 avec le soleil levant
dans la case du milieu (dessin Canva posé en pochoir : en couleur, MANAPRINT le repeint avec la grille
et le cadre, les chiffres restent noirs), le cadre arrondi, le N°.
RÈGLE (celle de RAI, inchangée) : R 3 numéros 30-39 · A 2 numéros 40-49 (haut et bas, le soleil au
milieu) · I 3 numéros 50-59 — ordre vertical libre.   Crieur : 30 à 59.
Chiffres Latin Modern (l'écriture de RAI) 40 pt (grossis au max), noirs.
Le tout est réduit pour garder 6 mm de marge d'impression (Konica / Sharp)."""

import io, random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors

try:
    from generators import canva_masque as _masque
except Exception:
    import canva_masque as _masque

PAGE_W, PAGE_H = A4[1], A4[0]          # A4 paysage
COLS, RANGS = 4, 4
CARTES_PAGE = COLS * RANGS                # 16
CELL_W, CELL_H = 210.4724, 148.8189
NOIR = colors.black
POLICE_NUM = "Times-Roman"
try:
    import os as _os
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("RaiChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "RaiChiffres"
except Exception:
    pass
# cases (63,5 x 37,5) : colonne R de haut en bas, colonne A (haut, bas), colonne I de haut en bas ;
# plage à côté de chaque lettre
_X = (41.74, 105.24, 168.73)
_Y = (103.42, 65.91, 28.39)
CASES = [(_X[0], y - 13.66, 40) for y in _Y] + [(_X[1], _Y[0] - 13.66, 40), (_X[1], _Y[2] - 13.66, 40)] + \
        [(_X[2], y - 13.66, 40) for y in _Y]
LABELS = [("30-39", 49.4, 127.6, 4.6, False), ("40-49", 112.6, 127.6, 4.6, False), ("50-59", 173.4, 127.6, 4.6, False)]
_IMGS = [(83.56059, 48.85039, 43.35126, 34.11024, 0)]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(rng.sample(range(30, 40), 3) + rng.sample(range(40, 50), 2) + rng.sample(range(50, 60), 3))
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
    if getattr(c, "_rai_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("RAI_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "RAI_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._rai_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("RAI_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 7.937008, 139.748, "Helvetica", 4.6, colors.Color(.4, .4, .4))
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
    c.setTitle("RAI")
    rng = random.Random(int(serie_start) * 100003 + 2963)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n200.8346 3.401575 l\n204.282 3.401575 207.0709 6.190413 207.0709 9.637795 c\n207.0709 139.1811 l\n207.0709 142.6285 204.282 145.4173 200.8346 145.4173 c\n9.637795 145.4173 l\n6.190413 145.4173 3.401575 142.6285 3.401575 139.1811 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 36.68498 127.5591 Tm /{H} 14 Tf 16.8 TL (R) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 100.5673 127.5591 Tm /{H} 14 Tf 16.8 TL (A) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 166.7875 127.5591 Tm /{H} 14 Tf 16.8 TL (I) Tj ET\n.45 .45 .45 RG\n.8 w\nn 9.992126 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 9.992126 47.14961 63.49606 37.51181 re S\n0 0 0 rg\nn 9.992126 9.637795 63.49606 37.51181 re S\n0 0 0 rg\nn 73.48819 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 73.48819 47.14961 63.49606 37.51181 re S\n@IMG0@\nn 73.48819 9.637795 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 47.14961 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 9.637795 63.49606 37.51181 re S\n0 0 0 rg'
_PNG = ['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']
