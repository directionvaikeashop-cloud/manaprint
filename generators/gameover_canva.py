# -*- coding: utf-8 -*-
"""MANAPRINT — GAME OVER · 8 boules · maquette Canva de Maeva (29/11/2026, « gameover_8_A4 »).
Reprise TELLE QUELLE : 8 cartons / feuille A4 PAYSAGE (4 x 2), traits de coupe en pointillés.
Chaque carton : la borne d'arcade (dessin Canva posé en pochoir : en couleur, MANAPRINT le repeint avec le
cadre, les chiffres restent noirs), GAME OVER sur le fronton, 6 ronds et 2 étoiles sur l'écran,
RANIHEI SISTERS & SHOP · 87 77 39 19 sur la borne et en bas, le N°.
RÈGLE (celle de la maquette) : 8 numéros différents de 1 à 90 rangés du plus petit au plus grand dans
l'ordre de lecture : rond, étoile, rond / rond, rond / rond, étoile, rond. Crieur : 1 à 90.
29/11 — PLAGES (demande de Maeva) : un numéro par plage, écrite en petit dans chaque case, dans l\'ordre
ci-dessus : 1-11 · 12-22 · 23-33 · 34-45 · 46-56 · 57-67 · 68-79 · 80-90.
Chiffres Helvetica (= Liberation Sans de la maquette) grossis : 28 pt dans les ronds, 24 pt EN GRAS dans les étoiles
(27 et 23 pt sur la maquette), resserrés si besoin pour ne jamais toucher le trait.
Le tout est réduit pour garder 6 mm de marge d'impression (Konica / Sharp)."""

import io, random
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors

try:
    from generators import canva_masque as _masque
except Exception:
    import canva_masque as _masque

PAGE_W, PAGE_H = A4[1], A4[0]          # A4 paysage
COLS, RANGS = 4, 2
CARTES_PAGE = COLS * RANGS                # 8
CELL_W, CELL_H = 210.4724, 297.6378
NOIR = colors.black
POLICE_NUM = "Helvetica"
# (centre x, centre y, forme, demi-largeur utile) — forme : "c" carré, "r" rond, "d" double rond
_FORMES = [(62.487, 178.987, "r", 18.99), (104.156, 178.987, "c", 14.4), (145.826, 178.987, "r", 18.99),
           (83.322, 143.271, "r", 18.99), (124.991, 143.271, "r", 18.99),
           (62.487, 107.554, "r", 18.99), (104.156, 107.554, "c", 14.4), (145.826, 107.554, "r", 18.99)]
_TAILLE = {"r": 28.0, "c": 24.0}          # "c" = l'étoile (zone utile de son hexagone intérieur)
_POLICE = {"r": "Helvetica", "c": "Helvetica-Bold"}   # 29/11 : chiffres en GRAS dans les étoiles
_IMGS = [(2.404346, 15.16535, 205.6637, 267.3071, 0)]


def _case(forme, demi, s):
    """Taille, échelle horizontale (%) et ligne de base relative pour que le chiffre reste dans sa forme."""
    t = _TAILLE[forme]
    cap = 0.718 * t
    w = stringWidth(s, _POLICE[forme], t)
    if forme == "c":
        dispo = 2 * demi - 4.0
    else:
        r = demi - 1.2
        dispo = 2 * ((r * r - (cap / 2.0 + _MONTE) ** 2) ** 0.5)
    sc = min(100.0, 100.0 * dispo / w) if w else 100.0
    return t, sc, -cap / 2.0 + _MONTE


CASES = [(x, y, f, d) for x, y, f, d in _FORMES]
PLAGES = [(1, 11), (12, 22), (23, 33), (34, 45), (46, 56), (57, 67), (68, 79), (80, 90)]
_MONTE = 1.6          # les chiffres remontent un peu pour laisser la place à la plage

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    """29/11 : un numéro par plage (PLAGES, dans l'ordre des cases) — demande de Maeva « mettre les plages »."""
    t = None
    for _ in range(500):
        t = tuple(rng.randint(a, b) for a, b in PLAGES)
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
    if getattr(c, "_gameover_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".45 .45 .45 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("GAMEOVER_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "GAMEOVER_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._gameover_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("GAMEOVER_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 9.070866, 285.7323, "Helvetica", 5, colors.Color(.4, .4, .4))
    for (x, y, f, d), n in zip(CASES, nums):
        s_ = str(n)
        t, sc, dy = _case(f, d, s_)
        w_ = c.stringWidth(s_, _POLICE[f], t) * sc / 100.0
        to_ = c.beginText(x - w_ / 2.0, y + dy); to_.setFont(_POLICE[f], t)
        to_.setHorizScale(sc); to_.setFillColor(col); to_.textOut(s_); c.drawText(to_)
    for (x, y, f, d), (a, b) in zip(CASES, PLAGES):
        _txt(c, "%d-%d" % (a, b), x, y - d + 3.0, "Helvetica-Bold", 4.2, NOIR, centre=True)
    c.restoreState()


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="", **_ig):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("GAME OVER")
    rng = random.Random(int(serie_start) * 100003 + 3187)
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


_DESSIN = '.45 .45 .45 RG\n.5 w\nn\n11.90551 3.401575 m\n198.5669 3.401575 l\n203.2679 3.401575 207.0709 7.204535 207.0709 11.90551 c\n207.0709 285.7323 l\n207.0709 290.4333 203.2679 294.2362 198.5669 294.2362 c\n11.90551 294.2362 l\n7.204535 294.2362 3.401575 290.4333 3.401575 285.7323 c\n3.401575 11.90551 l\n3.401575 7.204535 7.204535 3.401575 11.90551 3.401575 c\nh\nS\n.4 .4 .4 rg\n@IMG0@\nBT 1 0 0 1 0 0 Tm 1.457778 Tc 1 0 0 1 73.44549 248.5889 Tm 0 0 0 rg /{H} 9.111111 Tf 10.93333 TL (GAME OVER) Tj ET\n0 Tc\nBT 1 0 0 1 0 0 Tm .25 Tc 1 0 0 1 64.89721 20.92284 Tm 0 0 0 rg /{H} 3.7 Tf 4.44 TL (RANIHEI SISTERS & SHOP  \\267  87 77 39 19) Tj ET\n0 Tc\n.4 .4 .4 rg\nBT 1 0 0 1 60.62431 9.637795 Tm /{H} 4.6 Tf 5.52 TL (RANIHEI SISTERS & SHOP  \\267  87 77 39 19) Tj T* ET\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n81.47926 178.9872 m\n81.47926 189.4763 72.97619 197.9794 62.48713 197.9794 c\n51.99807 197.9794 43.49501 189.4763 43.49501 178.9872 c\n43.49501 168.4982 51.99807 159.9951 62.48713 159.9951 c\n72.97619 159.9951 81.47926 168.4982 81.47926 178.9872 c\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn 126.5501 178.9872 m 118.1198 187.049 l 115.3533 198.3808 l 104.1564 195.1107 l 92.95957 198.3808 l 90.19309 187.049 l 81.76272 178.9872 l 90.19309 170.9255 l 92.95957 159.5937 l 104.1564 162.8638 l 115.3533 159.5937 l 118.1198 170.9255 l h\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n164.8178 178.9872 m\n164.8178 189.4763 156.3148 197.9794 145.8257 197.9794 c\n135.3367 197.9794 126.8336 189.4763 126.8336 178.9872 c\n126.8336 168.4982 135.3367 159.9951 145.8257 159.9951 c\n156.3148 159.9951 164.8178 168.4982 164.8178 178.9872 c\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n102.3139 143.2707 m\n102.3139 153.7598 93.81084 162.2628 83.32178 162.2628 c\n72.83272 162.2628 64.32965 153.7598 64.32965 143.2707 c\n64.32965 132.7817 72.83272 124.2786 83.32178 124.2786 c\n93.81084 124.2786 102.3139 132.7817 102.3139 143.2707 c\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n143.9832 143.2707 m\n143.9832 153.7598 135.4801 162.2628 124.9911 162.2628 c\n114.502 162.2628 105.9989 153.7598 105.9989 143.2707 c\n105.9989 132.7817 114.502 124.2786 124.9911 124.2786 c\n135.4801 124.2786 143.9832 132.7817 143.9832 143.2707 c\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n81.47926 107.5542 m\n81.47926 118.0432 72.97619 126.5463 62.48713 126.5463 c\n51.99807 126.5463 43.49501 118.0432 43.49501 107.5542 c\n43.49501 97.06512 51.99807 88.56205 62.48713 88.56205 c\n72.97619 88.56205 81.47926 97.06512 81.47926 107.5542 c\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn 126.5501 107.5542 m 118.1198 115.6159 l 115.3533 126.9477 l 104.1564 123.6776 l 92.95957 126.9477 l 90.19309 115.6159 l 81.76272 107.5542 l 90.19309 99.49244 l 92.95957 88.16066 l 104.1564 91.43071 l 115.3533 88.16066 l 118.1198 99.49244 l h\nB*\n1 1 1 rg\n0 0 0 RG\n.35 w\nn\n164.8178 107.5542 m\n164.8178 118.0432 156.3148 126.5463 145.8257 126.5463 c\n135.3367 126.5463 126.8336 118.0432 126.8336 107.5542 c\n126.8336 97.06512 135.3367 88.56205 145.8257 88.56205 c\n156.3148 88.56205 164.8178 97.06512 164.8178 107.5542 c\nB*'
_PNG = ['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']
