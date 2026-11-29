# -*- coding: utf-8 -*-
"""MANAPRINT — 60 BOULES · 8 boules · maquette Canva de Maeva (28/11/2026, « boules60_canva_12_A4 »).
Reprise TELLE QUELLE : 12 cartons / feuille A4 PORTRAIT (2 x 6), traits de coupe en pointillés.
Chaque carton : « JEU 60 • 8 BOULES • BY 2KEA • PAPEETE », la grille 4 x 2, le cadre arrondi (dessin
vectoriel de la maquette : en couleur, MANAPRINT repeint la grille et le cadre, les chiffres restent noirs),
la plage écrite en petit dans le coin de la case du haut de chaque colonne, le N°.
RÈGLE (celle de 60 BOULES, inchangée) : 2 numéros par colonne triés de haut en bas —
1-15 · 16-30 · 31-45 · 46-60.   Crieur : 1 à 60.
Chiffres Latin Modern (l'écriture de 60 BOULES) 44 pt (grossis au max), noirs.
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
COLS, RANGS = 2, 6
CARTES_PAGE = COLS * RANGS                # 12
CELL_W, CELL_H = 297.6378, 140.315
NOIR = colors.black
POLICE_NUM = "Times-Roman"
try:
    import os as _os
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("B60Chiffres", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "B60Chiffres"
except Exception:
    pass
# cases (70,2 x 51) : 4 colonnes, rangée du haut puis rangée du bas ; plage dans le coin de la case du haut
_X = (43.58, 113.74, 183.90, 254.05)
_Y = (84.47, 33.45)
CASES = [(x, y - 15.03, 44) for y in _Y for x in _X]
LABELS = [(p, x - 32.5, 104.4, 4.4, False) for p, x in zip(("1-15", "16-30", "31-45", "46-60"), _X)]
_IMGS = []

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        c_ = [sorted(rng.sample(range(lo, lo + 15), 2)) for lo in (1, 16, 31, 46)]
        t = tuple(c_[k][r] for r in range(2) for k in range(4))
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
    if getattr(c, "_b60_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("B60_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "B60_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._b60_modele = True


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
            _motifs.dessiner_filigrane(c, 8.503937, 7.937008, 280.6299, 102.0472, _MOTIF[0],
                                       graine=serie, nb=2, echelle=0.9)
        except Exception:
            pass
    c.doForm("B60_CANVA")
    _txt(c, "N\u00b0 %06d" % serie, 9.070866, 129.5433, "Helvetica", 5, colors.Color(.4, .4, .4))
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
    c.setTitle("60 BOULES")
    _MOTIF[0] = (motif or "").strip()
    rng = random.Random(int(serie_start) * 100003 + 3083)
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


_DESSIN = '.45 .45 .45 RG\n.9 w\nn\n9.637795 3.401575 m\n288 3.401575 l\n291.4474 3.401575 294.2362 6.190413 294.2362 9.637795 c\n294.2362 130.6772 l\n294.2362 134.1245 291.4474 136.9134 288 136.9134 c\n9.637795 136.9134 l\n6.190413 136.9134 3.401575 134.1245 3.401575 130.6772 c\n3.401575 9.637795 l\n3.401575 6.190413 6.190413 3.401575 9.637795 3.401575 c\nh\nS\n.4 .4 .4 rg\nBT 1 0 0 1 0 0 Tm 1.6 Tc 1 0 0 1 67.38375 117.3543 Tm 0 0 0 rg /{H} 7 Tf 8.4 TL (JEU 60 \\225 8 BOULES \\225 BY 2KEA \\225 PAPEETE) Tj ET\n0 Tc\n.45 .45 .45 RG\n.8 w\nn 8.503937 58.96063 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 78.66142 58.96063 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 148.8189 58.96063 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 218.9764 58.96063 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 8.503937 7.937008 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 78.66142 7.937008 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 148.8189 7.937008 70.15748 51.02362 re S\n0 0 0 rg\n.45 .45 .45 RG\n.8 w\nn 218.9764 7.937008 70.15748 51.02362 re S\n0 0 0 rg'
_PNG = []
