# -*- coding: utf-8 -*-
"""
MANAPRINT — Générateur P9 MARATHON (format A4 PAYSAGE)
9 grilles BINGO par feuille (3 colonnes × 3 rangées) — d'après le modèle
« P9 » de Maeva (29/12/2026) : bandeau gris fin B·I·N·G·O en tête de grille,
grille 5×5 du bingo américain (B 1-15 · I 16-30 · N 31-45 · G 46-60 · O 61-75,
ordre LIBRE dans les colonnes), case centrale barrée d'une croix fine — ou le
QR CODE quand la grille en porte un —, chiffres noirs étroits qui remplissent
la case (écriture « narrow » du modèle).

🏃 RÈGLE MARATHON : chaque COLONNE de 3 grilles forme un groupe où chaque
numéro ne sort qu'une seule fois (un seul 1, un seul 60…), comme P6/P12/P15.
"""
import io
import os as _os
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import stringWidth as _lg

try:
    from generators import securite as _sec
except Exception:
    try:
        import securite as _sec
    except Exception:
        _sec = None

_ICI = _os.path.dirname(_os.path.abspath(__file__))

# Écriture du modèle : chiffres étroits (Arial Narrow ≈ Liberation Sans Narrow)
POLICE_CH = "Helvetica"
for _p in (_os.path.join(_ICI, "LiberationSansNarrow-Regular.ttf"),
           "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Regular.ttf"):
    try:
        if _os.path.exists(_p):
            pdfmetrics.registerFont(TTFont("P9NARROW", _p))
            POLICE_CH = "P9NARROW"
            break
    except Exception:
        pass

NOIR = colors.black
GRIS = colors.Color(0.42, 0.42, 0.42)
GRIS_BANDEAU = colors.Color(0.86, 0.86, 0.86)
GRIS_CROIX = colors.Color(0.72, 0.72, 0.72)

PAGE_W, PAGE_H = landscape(A4)
LETTRES = "BINGO"
COLONNES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]

COLS_PAGE = 3
ROWS_PAGE = 3
MARGIN_X = 7 * mm
MARGIN_TOP = 10 * mm      # en-tête (n° de page) dans la zone imprimable
MARGIN_BOT = 6 * mm
GUTTER_X = 5 * mm
GUTTER_Y = 2.2 * mm

CARD_W = (PAGE_W - 2 * MARGIN_X - (COLS_PAGE - 1) * GUTTER_X) / COLS_PAGE
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE
HDR_H = 2.8 * mm          # bandeau gris B·I·N·G·O (fin, comme le modèle)

# Arc-en-ciel (version couleur : une couleur par grille, ou couleur_perso)
RAINBOW = ["#E53935", "#FB8C00", "#43A047", "#1E88E5", "#8E24AA",
           "#D81B60", "#00897B", "#5E35B1", "#F4511E"]


def _gen_bande(rng, n_grilles=3):
    """🏃 MARATHON : un groupe de 3 grilles porte chaque quinzaine une seule fois
    (B·I·G·O : 3 × 5 = 15, tous les numéros ; N : 3 × 4 = 12 des 15)."""
    cartes = [[None] * len(COLONNES) for _ in range(n_grilles)]
    for ci, (pmin, pmax) in enumerate(COLONNES):
        n = 4 if ci == 2 else 5
        sac = list(range(pmin, pmax + 1)); rng.shuffle(sac)
        while len(sac) < n_grilles * n:
            rab = list(range(pmin, pmax + 1)); rng.shuffle(rab); sac += rab
        for gi in range(n_grilles):
            cartes[gi][ci] = sac[gi * n:(gi + 1) * n]
    return cartes


def _dessiner_carte(c, x0, y0, cols_nums, couleur_hex, serie, evenement_id="", nom_centre=""):
    en_couleur = bool(couleur_hex) and couleur_hex.upper() != "#000000"
    trait = colors.HexColor(couleur_hex) if en_couleur else NOIR
    cw = CARD_W / 5.0
    X = [x0 + i * cw for i in range(6)]
    hdr_bas = y0 + CARD_H - HDR_H
    rh = (hdr_bas - y0) / 5.0
    Y = [hdr_bas - i * rh for i in range(6)]

    # Bandeau gris B I N G O (+ n° de série discret à droite du bandeau)
    c.setFillColor(GRIS_BANDEAU)
    c.rect(x0, hdr_bas, CARD_W, HDR_H, stroke=0, fill=1)
    for i, l in enumerate(LETTRES):
        c.setFillColor(trait if en_couleur else GRIS)
        c.setFont("Helvetica-Bold", 5.2)
        c.drawCentredString((X[i] + X[i + 1]) / 2, hdr_bas + HDR_H * 0.28, l)
    c.setFillColor(GRIS); c.setFont("Helvetica", 3.6)
    c.drawRightString(X[3] - 0.6 * mm, hdr_bas + HDR_H * 0.30, "N° %06d" % serie)

    # Grille : traits fins + contour
    c.setStrokeColor(trait); c.setLineWidth(0.9 if en_couleur else 0.6)
    for i in range(1, 5):
        c.line(X[i], y0, X[i], hdr_bas)
        c.line(x0, Y[i], x0 + CARD_W, Y[i])
    c.line(x0, hdr_bas, x0 + CARD_W, hdr_bas)
    c.setLineWidth(1.2 if en_couleur else 0.9)
    c.rect(x0, y0, CARD_W, CARD_H, stroke=1, fill=0)
    if _sec:
        try:
            _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=0.5 * mm)
        except Exception:
            pass

    # Chiffres noirs étroits, aussi grands que la case le permet
    t = 80.0
    while t > 8 and (_lg("88", POLICE_CH, t) > cw * 0.90 or t * 0.72 > rh * 0.80):
        t -= 0.25
    c.setFillColor(NOIR); c.setFont(POLICE_CH, t)
    for ci, nums in enumerate(cols_nums):
        cx = (X[ci] + X[ci + 1]) / 2
        rangees = (0, 1, 3, 4) if ci == 2 else (0, 1, 2, 3, 4)
        for val, ri in zip(nums, rangees):
            cy = (Y[ri] + Y[ri + 1]) / 2
            c.drawCentredString(cx, cy - t * 0.36, str(val))

    # Case centrale : QR CODE si événement, sinon croix fine (ou personnalisation)
    cx_c, cy_c = (X[2] + X[3]) / 2, (Y[2] + Y[3]) / 2
    qr_ok = False
    if _sec and evenement_id:
        try:
            try:
                from generators import qr_verif as _Q
            except Exception:
                import qr_verif as _Q
            # QR compact (sans code dessous), zone blanche comprise DANS la case
            q = (min(cw, rh) - 0.8 * mm) / 1.18
            qr_ok = bool(_Q.dessiner_qr_compact(c, cx_c - q / 2, cy_c - q / 2, q, evenement_id, serie))
        except Exception:
            qr_ok = False
    if not qr_ok:
        if nom_centre:
            mots = str(nom_centre).split()[:3] or [""]
            tt = 9.0
            while tt > 3 and (max(_lg(m, "Helvetica-Bold", tt) for m in mots) > cw * 0.88
                              or len(mots) * tt * 1.2 > rh * 0.85):
                tt -= 0.25
            c.setFillColor(GRIS); c.setFont("Helvetica-Bold", tt)
            y = cy_c + (len(mots) - 1) * tt * 0.6 - tt * 0.35
            for m in mots:
                c.drawCentredString(cx_c, y, m); y -= tt * 1.2
        else:
            c.setStrokeColor(GRIS_CROIX); c.setLineWidth(0.4)
            c.line(X[2], Y[3], X[3], Y[2])
            c.line(X[2], Y[2], X[3], Y[3])


def generer_pdf(nb_cartes=9, serie_start=1, theme="", couleur=False,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1, nom_centre=None, graine=0, **_ig):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4), pageCompression=1)
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    par_page = COLS_PAGE * ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page
    rng = random.Random(90900 + int(serie_start) + int(graine) * 7919)
    serie = int(serie_start)
    no_page = max(1, int(page_start))
    faites = 0
    centre = nom_centre if nom_centre is not None else nom_evenement
    for _ in range(nb_pages):
        if nom_evenement:
            c.setFillColor(NOIR); c.setFont("Helvetica-Bold", 10)
            c.drawCentredString(PAGE_W / 2, PAGE_H - 7.5 * mm, nom_evenement)
        # n° de page EN HAUT À DROITE, juste au-dessus des grilles
        c.setFillColor(GRIS); c.setFont("Helvetica", 7)
        c.drawRightString(PAGE_W - MARGIN_X, PAGE_H - MARGIN_TOP + 1.6 * mm,
                          "P9 MARATHON · Page %d" % no_page)
        bandes = [_gen_bande(rng, ROWS_PAGE) for _ in range(COLS_PAGE)]
        for row in range(ROWS_PAGE):
            for col_i in range(COLS_PAGE):
                if faites >= nb_cartes:
                    break
                x0 = MARGIN_X + col_i * (CARD_W + GUTTER_X)
                y0 = MARGIN_BOT + (ROWS_PAGE - 1 - row) * (CARD_H + GUTTER_Y)
                coul = ((couleur_perso or RAINBOW[(serie - 1) % len(RAINBOW)]) if couleur else "#000000")
                _dessiner_carte(c, x0, y0, bandes[col_i][row], coul, serie,
                                evenement_id=evenement_id, nom_centre=centre)
                serie += 1
                faites += 1
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


if __name__ == "__main__":
    open("/tmp/test_p9.pdf", "wb").write(generer_pdf(9).read())
    print("P9 Marathon généré")
