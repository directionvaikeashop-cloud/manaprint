# -*- coding: utf-8 -*-
"""MANAPRINT — BNO · 8 boules · maquette Canva de Maeva (28/11/2026, « bno_canva_16_A4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : les lettres B N O avec leur plage écrite à côté, la grille 3 x 3 avec la fleur dans la
case du milieu (dessin Canva posé en pochoir : en couleur, MANAPRINT le repeint avec la grille et le
cadre, les chiffres restent noirs), le cadre arrondi, le N°.
RÈGLE (celle de BNO 8 boules, inchangée) : B 3 numéros 1-15 · N 2 numéros 31-45 (haut et bas, la fleur au
milieu) · O 3 numéros 61-75, triés de haut en bas.   Crieur : 1-15, 31-45, 61-75.
Chiffres Times gras (l'écriture de BNO 8) 36 pt (grossis au max), noirs.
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
    _pm.registerFont(_TTF("Bno8Chiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "Bno8Chiffres"
except Exception:
    pass
POLICE_NUM = "Times-Bold"                # l'écriture de BNO 8
# cases (63,5 x 37,5) : colonne B de haut en bas, colonne N (haut, bas), colonne O de haut en bas ;
# plage à côté de chaque lettre
_X = (41.74, 105.24, 168.73)
_Y = (103.42, 65.91, 28.39)
CASES = [(_X[0], y - 12.2, 36) for y in _Y] + [(_X[1], _Y[0] - 12.2, 36), (_X[1], _Y[2] - 12.2, 36)] + \
        [(_X[2], y - 12.2, 36) for y in _Y]
LABELS = [("1-15", 49.3, 127.6, 4.6, False), ("31-45", 112.9, 127.6, 4.6, False), ("61-75", 176.8, 127.6, 4.6, False)]
_IMGS = [(86.34952, 48.85039, 37.7734, 34.11024, 0)]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(sorted(rng.sample(range(1, 16), 3)) + sorted(rng.sample(range(31, 46), 2)) + sorted(rng.sample(range(61, 76), 3)))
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
    if getattr(c, "_bno8_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("BNO8_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "BNO8_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._bno8_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("BNO8_CANVA")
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
    c.setTitle("BNO · 8 boules")
    rng = random.Random(int(serie_start) * 100003 + 3003)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n200.8346 3.401575 l\n204.282 3.401575 207.0709 6.190413 207.0709 9.637795 c\n207.0709 139.1811 l\n207.0709 142.6285 204.282 145.4173 200.8346 145.4173 c\n9.637795 145.4173 l\n6.190413 145.4173 3.401575 142.6285 3.401575 139.1811 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 37.07121 127.5591 Tm /{H} 14 Tf 16.8 TL (B) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 100.181 127.5591 Tm /{H} 14 Tf 16.8 TL (N) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 0 Tc 1 0 0 1 163.2875 127.5591 Tm /{H} 14 Tf 16.8 TL (O) Tj ET\n.45 .45 .45 RG\n.8 w\nn 9.992126 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 9.992126 47.14961 63.49606 37.51181 re S\n0 0 0 rg\nn 9.992126 9.637795 63.49606 37.51181 re S\n0 0 0 rg\nn 73.48819 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 73.48819 47.14961 63.49606 37.51181 re S\n@IMG0@\nn 73.48819 9.637795 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 84.66142 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 47.14961 63.49606 37.51181 re S\n0 0 0 rg\nn 136.9843 9.637795 63.49606 37.51181 re S\n0 0 0 rg'
_PNG = ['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']
