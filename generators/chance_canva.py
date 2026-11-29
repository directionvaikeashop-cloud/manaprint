# -*- coding: utf-8 -*-
"""MANAPRINT — CHANCE · 5 boules · maquette Canva de Maeva (28/11/2026, « chance_canva_12_A4 »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : « Carte N° … », le titre CHANCE, 5 trèfles à quatre feuilles (dessin Canva posé en pochoir :
en couleur, MANAPRINT les repeint avec le cadre, les chiffres restent noirs), la plage écrite au-dessus de
chaque trèfle (déjà sur la maquette).
RÈGLE (celle de CHANCE, inchangée) : haut-gauche 1-20 · haut-droite 21-40 · milieu 41-60 · bas-gauche 61-75 ·
bas-droite 76-90, un numéro par trèfle.   Crieur : 1 à 90.
Chiffres Latin Modern (l'écriture de CHANCE) 34 pt resserrés à 85 % (grossis au max), noirs.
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
    _pm.registerFont(_TTF("ChanceChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "ChanceChiffres"
except Exception:
    pass
ORIGINE_Y = 631.4173        # la maquette est dessinée à sa place dans la page (case du haut à gauche)
# trèfles (55,2 x 59,4), dans l'ordre : haut-gauche, haut-droite, milieu, bas-gauche, bas-droite
_T = [(15.93381, 741.4126), (126.485, 741.4126), (71.2094, 684.7197), (15.93381, 654.956), (126.485, 654.956)]
_BASES = [762.49, 762.49, 705.7971, 676.0333, 676.0333]
CASES = [(x + 27.62, yb + 0.34 * 30 - 0.34 * 34 - ORIGINE_Y, 34) for (x, _y), yb in zip(_T, _BASES)]
LABELS = []
_IMGS = [(x, y, 55.24902, 59.37475, 0) for x, y in _T]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(rng.randint(a, b) for a, b in ((1, 20), (21, 40), (41, 60), (61, 75), (76, 90)))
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
    if getattr(c, "_chance_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 G", "0 G")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("CHANCE_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G\n1 0 0 1 0 %.4f cm" % -ORIGINE_Y)
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "CHANCE_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._chance_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("CHANCE_CANVA")
    _txt(c, "Carte N\u00b0 %06d" % serie, 12.75591, 824.0315 - ORIGINE_Y, "Helvetica", 6.5, colors.Color(.2, .2, .2))
    for (x, y, t), n in zip(CASES, nums):
        s_ = str(n)
        w_ = c.stringWidth(s_, POLICE_NUM, t) * 0.85
        to_ = c.beginText(x - w_ / 2.0, y); to_.setFont(POLICE_NUM, t)
        to_.setHorizScale(85); to_.setFillColor(col); to_.textOut(s_); c.drawText(to_)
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
    c.setTitle("CHANCE")
    rng = random.Random(int(serie_start) * 100003 + 3163)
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


_DESSIN = '.45 G\n.5 w\nn\n11.33858 637.0866 m\n187.0866 637.0866 l\n190.2206 637.0866 192.7559 639.6219 192.7559 642.7559 c\n192.7559 830.5512 l\n192.7559 833.6852 190.2206 836.2205 187.0866 836.2205 c\n11.33858 836.2205 l\n8.204598 836.2205 5.669291 833.6852 5.669291 830.5512 c\n5.669291 642.7559 l\n5.669291 639.6219 8.204598 637.0866 11.33858 637.0866 c\nh\nS\n.2 g\n.3 w\nn 12.75591 821.4803 m 73.70079 821.4803 l S\nBT 1 0 0 1 0 0 Tm 2.6 Tc 1 0 0 1 93.54331 821.4803 Tm .2 g /{H} 10 Tf 12 TL (CHANCE) Tj ET\n0 Tc\n@IMG0@\n.3 g\nBT 1 0 0 1 12.04724 803.622 Tm /{H} 6 Tf 7.2 TL (1-20) Tj T* ET\n.3 g\n100 Tz\n@IMG1@\n.3 g\nBT 1 0 0 1 171.0322 803.622 Tm /{H} 6 Tf 7.2 TL (21-40) Tj T* ET\n.3 g\n100 Tz\n@IMG2@\n.3 g\nBT 1 0 0 1 91.53975 746.9291 Tm /{H} 6 Tf 7.2 TL (41-60) Tj T* ET\n.3 g\n100 Tz\n@IMG3@\n.3 g\nBT 1 0 0 1 12.04724 717.1654 Tm /{H} 6 Tf 7.2 TL (61-75) Tj T* ET\n.3 g\n100 Tz\n@IMG4@\n.3 g\nBT 1 0 0 1 171.0322 717.1654 Tm /{H} 6 Tf 7.2 TL (76-90) Tj T* ET\n.3 g\n100 Tz'
_PNG = ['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']
