# -*- coding: utf-8 -*-
"""MANAPRINT — CALLER · 6 boules · maquette Canva de Maeva (28/11/2026, « caller_canva_12_A4_portrait »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (3 x 4), traits de coupe en pointillés.
Chaque carton : le titre CALLER avec rayons et étoiles, le MICRO, les pastilles 7/15/32 et 46/60/75
(dessins Canva posés en pochoir : en couleur, MANAPRINT les repeint avec les cases, les chiffres
restent noirs), les 6 cases B · G · G · O · O · B, le N°.
RÈGLE (celle de CALLER, inchangée) : 2 B 1-15 (le petit en haut, le grand en bas) ·
   2 G 46-60 à gauche · 2 O 61-75 à droite (le petit en haut).
   Crieur : 1-15 et 46-75 (le 16-45 n'existe pas).
Chiffres Latin Modern (l'écriture de CALLER) 30 pt noirs, comme sur la maquette.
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
    _pm.registerFont(_TTF("CallerChiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "CallerChiffres"
except Exception:
    pass
# (centre x, ligne de base, taille) : B haut · B bas · G haut · G bas · O haut · O bas
CASES = [(102.047, 139.606, 30), (102.047, 11.480, 30), (43.087, 95.953, 30), (43.087, 53.717, 30),
         (161.008, 95.953, 30), (161.008, 53.717, 30)]
# (x, y, largeur, hauteur, n° du dessin) : titre, 2 étoiles, micro, pastilles 7/15/32, pastilles 46/60/75
_IMGS = [(44.1002, 176.6477, 110.2248, 27.0216, 0), (26.28043, 152.304, 12.636, 12.2472, 1),
         (159.5088, 152.304, 12.636, 12.2472, 1), (79.36047, 65.48861, 39.70426, 59.37754, 2),
         (16.08299, 14.8134, 25.6608, 29.5488, 3), (170.5458, 4.89541, 16.64064, 42.30144, 4)]

# 🏷️ 28/11 (Maeva : « mettre les plages ») : la plage écrite près de chaque numéro
LABELS = [
    ('1-15', 81.469, 158.882, 5.0, False),
    ('46-60', 18.965, 115.228, 5.0, False),
    ('46-60', 18.965, 72.992, 5.0, False),
    ('61-75', 136.886, 115.228, 5.0, False),
    ('61-75', 136.886, 72.992, 5.0, False),
    ('1-15', 70.130, 29.622, 5.0, False),
]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        b_ = sorted(rng.sample(range(1, 16), 2)); g_ = sorted(rng.sample(range(46, 61), 2))
        o_ = sorted(rng.sample(range(61, 76), 2))
        t = (b_[0], b_[1], g_[0], g_[1], o_[0], o_[1])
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
    if getattr(c, "_caller_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".24 .24 .24 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("CALLER_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "CALLER_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._caller_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("CALLER_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 6.23622, 198.5669, "Helvetica", 5, colors.Color(.35, .35, .35))
    for (x, y, t), n in zip(CASES, nums):
        _txt(c, str(n), x, y, POLICE_NUM, t, col, centre=True)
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
    c.setTitle("CALLER · 6 boules")
    rng = random.Random(int(serie_start) * 100003 + 2803)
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


_DESSIN = '@IMG0@\n.24 .24 .24 RG\n.8 w\nn\n78.51969 131.1024 m\n119.9055 131.1024 l\n123.3529 131.1024 126.1417 133.8912 126.1417 137.3386 c\n126.1417 162.8504 l\n126.1417 166.2978 123.3529 169.0866 119.9055 169.0866 c\n78.51969 169.0866 l\n75.0723 169.0866 72.28346 166.2978 72.28346 162.8504 c\n72.28346 137.3386 l\n72.28346 133.8912 75.0723 131.1024 78.51969 131.1024 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 75.9685 158.8819 Tm /{H} 5.5 Tf 6.6 TL (B) Tj T* ET\n.1 .1 .1 rg\n@IMG1@\n@IMG2@\n.24 .24 .24 RG\n.8 w\nn\n16.01575 87.44882 m\n64.48819 87.44882 l\n67.93557 87.44882 70.72441 90.23766 70.72441 93.68504 c\n70.72441 119.1969 l\n70.72441 122.6442 67.93557 125.4331 64.48819 125.4331 c\n16.01575 125.4331 l\n12.56837 125.4331 9.779528 122.6442 9.779528 119.1969 c\n9.779528 93.68504 l\n9.779528 90.23766 12.56837 87.44882 16.01575 87.44882 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 13.46457 115.2283 Tm /{H} 5.5 Tf 6.6 TL (G) Tj T* ET\n.1 .1 .1 rg\n.24 .24 .24 RG\n.8 w\nn\n16.01575 45.2126 m\n64.48819 45.2126 l\n67.93557 45.2126 70.72441 48.00144 70.72441 51.44882 c\n70.72441 76.96063 l\n70.72441 80.40801 67.93557 83.19685 64.48819 83.19685 c\n16.01575 83.19685 l\n12.56837 83.19685 9.779528 80.40801 9.779528 76.96063 c\n9.779528 51.44882 l\n9.779528 48.00144 12.56837 45.2126 16.01575 45.2126 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 13.46457 72.99213 Tm /{H} 5.5 Tf 6.6 TL (G) Tj T* ET\n.1 .1 .1 rg\n.24 .24 .24 RG\n.8 w\nn\n133.937 87.44882 m\n182.4094 87.44882 l\n185.8568 87.44882 188.6457 90.23766 188.6457 93.68504 c\n188.6457 119.1969 l\n188.6457 122.6442 185.8568 125.4331 182.4094 125.4331 c\n133.937 125.4331 l\n130.4896 125.4331 127.7008 122.6442 127.7008 119.1969 c\n127.7008 93.68504 l\n127.7008 90.23766 130.4896 87.44882 133.937 87.44882 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 131.3858 115.2283 Tm /{H} 5.5 Tf 6.6 TL (O) Tj T* ET\n.1 .1 .1 rg\n.24 .24 .24 RG\n.8 w\nn\n133.937 45.2126 m\n182.4094 45.2126 l\n185.8568 45.2126 188.6457 48.00144 188.6457 51.44882 c\n188.6457 76.96063 l\n188.6457 80.40801 185.8568 83.19685 182.4094 83.19685 c\n133.937 83.19685 l\n130.4896 83.19685 127.7008 80.40801 127.7008 76.96063 c\n127.7008 51.44882 l\n127.7008 48.00144 130.4896 45.2126 133.937 45.2126 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 131.3858 72.99213 Tm /{H} 5.5 Tf 6.6 TL (O) Tj T* ET\n.1 .1 .1 rg\n@IMG3@\n.24 .24 .24 RG\n.8 w\nn\n67.1811 4.110236 m\n131.2441 4.110236 l\n134.6915 4.110236 137.4803 6.899074 137.4803 10.34646 c\n137.4803 33.59055 l\n137.4803 37.03793 134.6915 39.82677 131.2441 39.82677 c\n67.1811 39.82677 l\n63.73372 39.82677 60.94488 37.03793 60.94488 33.59055 c\n60.94488 10.34646 l\n60.94488 6.899074 63.73372 4.110236 67.1811 4.110236 c\nh\nS\n.3 .3 .3 rg\nBT 1 0 0 1 64.62992 29.62205 Tm /{H} 5.5 Tf 6.6 TL (B) Tj T* ET\n.1 .1 .1 rg\n@IMG4@\n@IMG5@\n.35 .35 .35 rg'
_PNG = ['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']
