# -*- coding: utf-8 -*-
"""MANAPRINT — TRIPLE ACTION 75 · 15 boules · maquette Canva de Maeva (28/11/2026, « triple75_canva_10_A4_v2 »).
Reprise TELLE QUELLE : 10 cartons / feuille A4 PORTRAIT (5 x 2), traits de coupe en pointillés.
Chaque carton : le titre TRIPLE ACTION 75, le cocotier sur son île (dessin Canva posé en pochoir : en couleur,
MANAPRINT le repeint avec les ronds, les traits et le cadre, les chiffres restent noirs), 5 rangées de 3
numéros (un dans le rond, un à droite, un en dessous), la plage écrite à côté du numéro du dessous, le N°.
RÈGLE (celle de TRIPLE ACTION 75) : rangée 1 : 1-15 · 2 : 16-30 · 3 : 31-45 · 4 : 46-60 ·
5 : 61-75, trois numéros par rangée triés (le plus petit dans le rond, puis à droite, puis en dessous).
⭐ RÈGLE D'OR MARATHON (rétablie le 07/12) : par groupe de 5 cartons qui se suivent, chaque numéro de 1 à 75
sort UNE seule fois.
Crieur : 1 à 75.   Chiffres Latin Modern (l'écriture de TRIPLE ACTION) 38 pt resserrés à 84 % (grossis comme l'original), numéro du dessous Helvetica gras 26 pt, noirs.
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
COLS, RANGS = 5, 2
CARTES_PAGE = COLS * RANGS                # 10
CELL_W, CELL_H = 119.0551, 420.9449
NOIR = colors.black
POLICE_NUM = "Times-Roman"
try:
    import os as _os
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("Triple75Chiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "Triple75Chiffres"
except Exception:
    pass
# 5 rangées (centres) ; dans chaque rangée : le rond (gauche), le numéro de droite, le numéro du dessous
_YC = [326.8 - 68.5415 * k for k in range(5)]
CASES = [(x, y - 13.0, 38) for y in _YC for x in (30.47, 81.92)]
BAS = [(59.5, y - 42.6, 26) for y in _YC]
LABELS = [(p, 79.5, y - 42.1, 4.6, False) for p, y in zip(("1-15", "16-30", "31-45", "46-60", "61-75"), _YC)]
_IMGS = [(60.50161, 352.6299, 51.75036, 55.27559, 0)]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _marathon(rng, n_tickets):
    """⭐ RÈGLE D'OR du TRIPLE ACTION 75 (système MARATHON, rétablie le 07/12 — Maeva) :
    par GROUPES DE 5 cartons qui se suivent (N° 1-5, 6-10…), les 15 numéros de chaque rangée
    sont répartis 3 par carton -> dans un groupe de 5 cartons, chaque numéro de 1 à 75 sort
    UNE SEULE fois (un seul 1, un seul 60…), aucun doublon entre les cartons du groupe.
    (La nouvelle maquette du 28/11 l'avait perdue : tirage au hasard carton par carton.)"""
    grilles = []
    while len(grilles) < n_tickets:
        paquet = []
        for lo in (1, 16, 31, 46, 61):
            nums = list(range(lo, lo + 15)); rng.shuffle(nums)
            paquet.append([tuple(sorted(nums[3 * k:3 * k + 3])) for k in range(5)])
        for k in range(5):
            grilles.append(tuple(paquet[p][k] for p in range(5)))
    return grilles[:n_tickets]


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(tuple(sorted(rng.sample(range(lo, lo + 15), 3))) for lo in (1, 16, 31, 46, 61))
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
    if getattr(c, "_triple75_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("TRIPLE75_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "TRIPLE75_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._triple75_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("TRIPLE75_CANVA")
    _txt(c, "N\u00b0 %06d" % serie, 7.937008, 409.6063, "Helvetica", 5, colors.Color(.4, .4, .4))
    for (bx, by, bt), tri in zip(BAS, nums):
        _txt(c, str(tri[2]), bx, by, "Helvetica-Bold", bt, col, centre=True)
    nums = [n for tri in nums for n in tri[:2]]
    for (x, y, t), n in zip(CASES, nums):
        s_ = str(n)
        w_ = c.stringWidth(s_, POLICE_NUM, t) * 0.84
        to_ = c.beginText(x - w_ / 2.0, y); to_.setFont(POLICE_NUM, t)
        to_.setHorizScale(84); to_.setFillColor(col); to_.textOut(s_); c.drawText(to_)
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
    c.setTitle("TRIPLE ACTION 75")
    rng = random.Random(int(serie_start) * 100003 + 3223)
    _DEJA.clear()
    _grilles = _marathon(rng, n_)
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
            _billet(c, ox, oy, serie, _grilles[faits], NOIR)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n109.4173 3.401575 l\n112.8647 3.401575 115.6535 6.190413 115.6535 9.637795 c\n115.6535 411.3071 l\n115.6535 414.7545 112.8647 417.5433 109.4173 417.5433 c\n9.637795 417.5433 l\n6.190413 417.5433 3.401575 414.7545 3.401575 411.3071 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\n@IMG0@\nBT 1 0 0 1 0 0 Tm 1.3 Tc 0 0 0 rg 1 0 0 1 10.48819 390.6142 Tm /{H} 10.5 Tf 12.6 TL (TRIPLE) Tj ET\n0 Tc\nBT 1 0 0 1 0 0 Tm 1.3 Tc 0 0 0 rg 1 0 0 1 10.48819 375.874 Tm /{H} 10.5 Tf 12.6 TL (ACTION) Tj ET\n0 Tc\nBT 1 0 0 1 0 0 Tm 1.3 Tc 0 0 0 rg 1 0 0 1 10.48819 361.1339 Tm /{H} 10.5 Tf 12.6 TL (75) Tj ET\n0 Tc\n.45 .45 .45 RG\n.8 w\nn\n52.44094 326.6929 m\n52.44094 338.8258 42.60531 348.6614 30.47244 348.6614 c\n18.33957 348.6614 8.503937 338.8258 8.503937 326.6929 c\n8.503937 314.56 18.33957 304.7244 30.47244 304.7244 c\n42.60531 304.7244 52.44094 314.56 52.44094 326.6929 c\nS\n0 0 0 rg\n.45 .45 .45 rg\n.45 .45 .45 RG\n.6 w\nn 7.653543 281.8205 m 111.4016 281.8205 l S\n.45 .45 .45 RG\n.8 w\nn\n52.44094 258.1512 m\n52.44094 270.2841 42.60531 280.1197 30.47244 280.1197 c\n18.33957 280.1197 8.503937 270.2841 8.503937 258.1512 c\n8.503937 246.0183 18.33957 236.1827 30.47244 236.1827 c\n42.60531 236.1827 52.44094 246.0183 52.44094 258.1512 c\nS\n0 0 0 rg\n.45 .45 .45 rg\n.45 .45 .45 RG\n.6 w\nn 7.653543 213.2787 m 111.4016 213.2787 l S\n.45 .45 .45 RG\n.8 w\nn\n52.44094 189.6094 m\n52.44094 201.7423 42.60531 211.578 30.47244 211.578 c\n18.33957 211.578 8.503937 201.7423 8.503937 189.6094 c\n8.503937 177.4766 18.33957 167.6409 30.47244 167.6409 c\n42.60531 167.6409 52.44094 177.4766 52.44094 189.6094 c\nS\n0 0 0 rg\n.45 .45 .45 rg\n.45 .45 .45 RG\n.6 w\nn 7.653543 144.737 m 111.4016 144.737 l S\n.45 .45 .45 RG\n.8 w\nn\n52.44094 121.0677 m\n52.44094 133.2006 42.60531 143.0362 30.47244 143.0362 c\n18.33957 143.0362 8.503937 133.2006 8.503937 121.0677 c\n8.503937 108.9348 18.33957 99.09921 30.47244 99.09921 c\n42.60531 99.09921 52.44094 108.9348 52.44094 121.0677 c\nS\n0 0 0 rg\n.45 .45 .45 rg\n.45 .45 .45 RG\n.6 w\nn 7.653543 76.19528 m 111.4016 76.19528 l S\n.45 .45 .45 RG\n.8 w\nn\n52.44094 52.52598 m\n52.44094 64.65885 42.60531 74.49449 30.47244 74.49449 c\n18.33957 74.49449 8.503937 64.65885 8.503937 52.52598 c\n8.503937 40.39311 18.33957 30.55748 30.47244 30.55748 c\n42.60531 30.55748 52.44094 40.39311 52.44094 52.52598 c\nS\n0 0 0 rg\n.45 .45 .45 rg'
_PNG = ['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']
