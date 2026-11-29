# -*- coding: utf-8 -*-
"""MANAPRINT — TEA · 6 boules · maquette Canva de Maeva (28/11/2026, « tea_verres_canva_16_A4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : le titre TEA, les 6 verres de bubble tea (dessin Canva posé en pochoir : en couleur,
MANAPRINT les repeint avec le cadre, les chiffres restent noirs) avec leur pastille blanche, la plage écrite
en petit au-dessus du verre du haut de chaque colonne, le N°.
RÈGLE (celle de TEA, inchangée) : 2 numéros par colonne triés de haut en bas — 35-45 · 46-56 · 57-67.
Crieur : 35 à 67.   Chiffres Latin Modern (l'écriture de TEA) 30 pt (la pastille blanche de la maquette), noirs.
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
    _pm.registerFont(_TTF("TeaChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "TeaChiffres"
except Exception:
    pass
# verres (62,1 x 58,4) : rangée du haut puis rangée du bas, de gauche à droite ; chiffre dans la pastille blanche
_X = (38.34, 105.24, 172.13)
CASES = [(x, b, 30) for b in (76.79135, 17.26379) for x in _X]
LABELS = [(p, x, 100.0, 4.2, True) for p, x in zip(("35-45", "46-56", "57-67"), _X)]
_VX = (7.271359, 74.169, 141.0666)
_IMGS = [(x, y, 62.13445, 58.3937, 0) for x in _VX for y in (64.34646, 4.818898)]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        c_ = [sorted(rng.sample(range(lo, lo + 11), 2)) for lo in (35, 46, 57)]
        t = tuple(c_[k][r] for r in range(2) for k in range(3))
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
    if getattr(c, "_tea_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("TEA_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "TEA_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._tea_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("TEA_CANVA")
    _txt(c, "N\u00b0 %06d" % serie, 7.937008, 139.748, "Helvetica", 4.4, colors.Color(.4, .4, .4))
    for (x, y, t), n in zip(CASES, nums):
        s_ = str(n)
        w_ = c.stringWidth(s_, POLICE_NUM, t)
        to_ = c.beginText(x - w_ / 2.0, y); to_.setFont(POLICE_NUM, t)
        to_.setFillColor(col); to_.textOut(s_); c.drawText(to_)
    for pl_, lx_, ly_, ls_, ctr_ in LABELS:
        w_ = c.stringWidth(pl_, "Helvetica-Bold", ls_)
        c.setFillColor(colors.white); c.rect(lx_ - w_ / 2.0 - 1.2, ly_ - 1.0, w_ + 2.4, ls_ + 1.4, stroke=0, fill=1)
        _txt(c, pl_, lx_, ly_, "Helvetica-Bold", ls_, NOIR, centre=ctr_)
    c.restoreState()


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="", **_ig):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("TEA")
    rng = random.Random(int(serie_start) * 100003 + 3173)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n200.8346 3.401575 l\n204.282 3.401575 207.0709 6.190413 207.0709 9.637795 c\n207.0709 139.1811 l\n207.0709 142.6285 204.282 145.4173 200.8346 145.4173 c\n9.637795 145.4173 l\n6.190413 145.4173 3.401575 142.6285 3.401575 139.1811 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 3.2 Tc 1 0 0 1 92.95788 129.5433 Tm /{H} 14 Tf 16.8 TL (TEA) Tj ET\n0 Tc\n@IMG0@\n1 1 1 rg\nn 21.61417 75.51576 33.44882 22.67717 re f*\n0 0 0 rg\n@IMG1@\n1 1 1 rg\nn 21.61417 15.9882 33.44882 22.67717 re f*\n0 0 0 rg\n@IMG2@\n1 1 1 rg\nn 88.51181 75.51576 33.44882 22.67717 re f*\n0 0 0 rg\n@IMG3@\n1 1 1 rg\nn 88.51181 15.9882 33.44882 22.67717 re f*\n0 0 0 rg\n@IMG4@\n1 1 1 rg\nn 155.4094 75.51576 33.44882 22.67717 re f*\n0 0 0 rg\n@IMG5@\n1 1 1 rg\nn 155.4094 15.9882 33.44882 22.67717 re f*\n0 0 0 rg'
_PNG = ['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']
