# -*- coding: utf-8 -*-
"""MANAPRINT — INO 5 boules · maquette Canva de Maeva (28/11/2026, « ino_canva_16_A4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : les lettres I N O avec leur plage écrite à côté, la grille 3 x 3 en escalier (cases
vides en haut à gauche), le cadre arrondi (dessin vectoriel de la maquette : en couleur, MANAPRINT
repeint la grille et le cadre, les chiffres restent noirs), le N°.
RÈGLE (celle de INO 5 boules, inchangée) : O en haut à droite (61-75), N au milieu (31-45), rangée du bas
I 16-30 · N 31-45 · O 61-75 (les deux N distincts, les deux O aussi, ordre libre).
Chiffres Latin Modern (l'écriture de INO) 42 pt (grossis au max), noirs.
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
    _pm.registerFont(_TTF("Ino5Chiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "Ino5Chiffres"
except Exception:
    pass
# cases (65,2 x 38) en escalier : O haut-droite, N milieu, puis rangée du bas I · N · O ;, rangées de haut en bas ; plage à côté de chaque lettre
_X = (40.04, 105.24, 170.43)
_Y = (102.33, 64.35, 26.36)
_POS = [(_X[2], _Y[0]), (_X[1], _Y[1]), (_X[0], _Y[2]), (_X[1], _Y[2]), (_X[2], _Y[2])]
CASES = [(x, y - 14.35, 42) for x, y in _POS]
LABELS = [("16-30", 45.4, 125.9, 4.6, False), ("31-45", 112.8, 125.9, 4.6, False), ("61-75", 177.6, 125.9, 4.6, False)]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        n_ = rng.sample(range(31, 46), 2); o_ = rng.sample(range(61, 76), 2)
        t = (o_[0], n_[0], rng.randint(16, 30), n_[1], o_[1])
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
    if getattr(c, "_ino5_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("INO5_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "INO5_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._ino5_modele = True


try:
    from generators import motifs as _motifs
except Exception:
    try:
        import motifs as _motifs
    except Exception:
        _motifs = None
_MOTIF = [""]          # filigrane en fond (JEUX_MOTIF : les clientes peuvent le commander)


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    if _motifs and _MOTIF[0]:
        try:
            _motifs.dessiner_filigrane(c, 7.440945, 7.370079, 195.5906, 113.9528, _MOTIF[0],
                                       graine=serie, nb=2, echelle=0.9)
        except Exception:
            pass
    c.doForm("INO5_CANVA")
    _txt(c, "N\u00b0 %06d" % serie, 7.937008, 139.748, "Helvetica", 4.4, colors.Color(.4, .4, .4))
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
    c.setTitle("INO 5 boules")
    _MOTIF[0] = (motif or "").strip()
    rng = random.Random(int(serie_start) * 100003 + 3103)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n200.8346 3.401575 l\n204.282 3.401575 207.0709 6.190413 207.0709 9.637795 c\n207.0709 139.1811 l\n207.0709 142.6285 204.282 145.4173 200.8346 145.4173 c\n9.637795 145.4173 l\n6.190413 145.4173 3.401575 142.6285 3.401575 139.1811 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 1 0 0 1 38.09455 125.8583 Tm /{H} 14 Tf 16.8 TL (I) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 1 0 0 1 100.181 125.8583 Tm /{H} 14 Tf 16.8 TL (N) Tj ET\n0 0 0 rg\nBT 1 0 0 1 0 0 Tm 1 0 0 1 164.9882 125.8583 Tm /{H} 14 Tf 16.8 TL (O) Tj ET\n.45 .45 .45 RG\n.8 w\nn 7.440945 83.33858 65.19685 37.98425 re S\n0 0 0 rg\nBT 1 0 0 1 40.03937 92.26772 Tm  T* ET\nn 7.440945 45.35433 65.19685 37.98425 re S\n0 0 0 rg\nBT 1 0 0 1 40.03937 54.28346 Tm  T* ET\nn 7.440945 7.370079 65.19685 37.98425 re S\n0 0 0 rg\nn 72.6378 83.33858 65.19685 37.98425 re S\n0 0 0 rg\nBT 1 0 0 1 105.2362 92.26772 Tm  T* ET\nn 72.6378 45.35433 65.19685 37.98425 re S\n0 0 0 rg\nn 72.6378 7.370079 65.19685 37.98425 re S\n0 0 0 rg\nn 137.8346 83.33858 65.19685 37.98425 re S\n0 0 0 rg\nn 137.8346 45.35433 65.19685 37.98425 re S\n0 0 0 rg\nBT 1 0 0 1 170.4331 54.28346 Tm  T* ET\nn 137.8346 7.370079 65.19685 37.98425 re S\n0 0 0 rg'
_PNG = []
