# -*- coding: utf-8 -*-
"""MANAPRINT — BNG · 5 boules · maquette Canva de Maeva (28/11/2026, « bng_canva_16_A4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : le titre BNG, 5 cases arrondies (2 à gauche, 1 au milieu, 2 à droite), le cadre arrondi
(dessin vectoriel de la maquette : en couleur, MANAPRINT repeint les cases et le cadre, les chiffres restent
noirs), la plage écrite en petit dans le coin de la case du haut de chaque colonne, le N°.
RÈGLE (celle de BNG, inchangée) : gauche 2 numéros B 1-15 triés · milieu 1 numéro N 31-45 · droite 2 numéros
G 46-60 triés.   Crieur : 1-15 et 31-60.
Chiffres Latin Modern (l'écriture de BNG) 42 pt (grossis au max), noirs.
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
    _pm.registerFont(_TTF("BngChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "BngChiffres"
except Exception:
    pass
# 5 cases : haut-gauche, bas-gauche (B), milieu (N), haut-droite, bas-droite (G) ; plage dans le coin haut de
# la case du haut de chaque colonne
_X = (38.91, 105.24, 171.57)
_POS = [(_X[0], 95.53), (_X[0], 36.0), (_X[1], 65.76), (_X[2], 95.53), (_X[2], 36.0)]
CASES = [(x, y - 14.35, 42) for x, y in _POS]
LABELS = [("1-15", 10.0, 116.6, 4.2, False), ("31-45", 80.6, 86.9, 4.2, False), ("46-60", 146.9, 116.6, 4.2, False)]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        b_ = sorted(rng.sample(range(1, 16), 2)); g_ = sorted(rng.sample(range(46, 61), 2))
        t = (b_[0], b_[1], rng.randint(31, 45), g_[0], g_[1])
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
    if getattr(c, "_bng_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("BNG_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "BNG_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._bng_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("BNG_CANVA")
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
    c.setTitle("BNG 5 boules")
    rng = random.Random(int(serie_start) * 100003 + 3263)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n200.8346 3.401575 l\n204.282 3.401575 207.0709 6.190413 207.0709 9.637795 c\n207.0709 139.1811 l\n207.0709 142.6285 204.282 145.4173 200.8346 145.4173 c\n9.637795 145.4173 l\n6.190413 145.4173 3.401575 142.6285 3.401575 139.1811 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\nBT 1 0 0 1 0 0 Tm 3.5 Tc 0 0 0 rg 1 0 0 1 83.73378 129.2598 Tm /{H} 15 Tf 18 TL (BNG) Tj ET\n0 Tc\n.45 .45 .45 RG\n.8 w\nn\n11.97638 68.59843 m\n65.83465 68.59843 l\n68.18513 68.59843 70.08661 70.49991 70.08661 72.85039 c\n70.08661 118.2047 l\n70.08661 120.5552 68.18513 122.4567 65.83465 122.4567 c\n11.97638 122.4567 l\n9.62589 122.4567 7.724409 120.5552 7.724409 118.2047 c\n7.724409 72.85039 l\n7.724409 70.49991 9.62589 68.59843 11.97638 68.59843 c\nh\nS\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn\n11.97638 9.070866 m\n65.83465 9.070866 l\n68.18513 9.070866 70.08661 10.97235 70.08661 13.32283 c\n70.08661 58.67717 l\n70.08661 61.02765 68.18513 62.92913 65.83465 62.92913 c\n11.97638 62.92913 l\n9.62589 62.92913 7.724409 61.02765 7.724409 58.67717 c\n7.724409 13.32283 l\n7.724409 10.97235 9.62589 9.070866 11.97638 9.070866 c\nh\nS\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn\n78.30709 38.83465 m\n132.1654 38.83465 l\n134.5158 38.83465 136.4173 40.73613 136.4173 43.08661 c\n136.4173 88.44094 l\n136.4173 90.79143 134.5158 92.69291 132.1654 92.69291 c\n78.30709 92.69291 l\n75.9566 92.69291 74.05512 90.79143 74.05512 88.44094 c\n74.05512 43.08661 l\n74.05512 40.73613 75.9566 38.83465 78.30709 38.83465 c\nh\nS\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn\n144.6378 68.59843 m\n198.4961 68.59843 l\n200.8466 68.59843 202.748 70.49991 202.748 72.85039 c\n202.748 118.2047 l\n202.748 120.5552 200.8466 122.4567 198.4961 122.4567 c\n144.6378 122.4567 l\n142.2873 122.4567 140.3858 120.5552 140.3858 118.2047 c\n140.3858 72.85039 l\n140.3858 70.49991 142.2873 68.59843 144.6378 68.59843 c\nh\nS\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn\n144.6378 9.070866 m\n198.4961 9.070866 l\n200.8466 9.070866 202.748 10.97235 202.748 13.32283 c\n202.748 58.67717 l\n202.748 61.02765 200.8466 62.92913 198.4961 62.92913 c\n144.6378 62.92913 l\n142.2873 62.92913 140.3858 61.02765 140.3858 58.67717 c\n140.3858 13.32283 l\n140.3858 10.97235 142.2873 9.070866 144.6378 9.070866 c\nh\nS\n0 0 0 rg'
_PNG = []
