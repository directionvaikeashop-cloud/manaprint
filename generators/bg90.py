# -*- coding: utf-8 -*-
"""MANAPRINT — BG 90 sur le modèle du BN 90 (14/12, demande de Maeva).

Règle BG 90 : B 1-15 (×2) · G 46-60 (×1, en haut) · 90 76-90 (×2) ; case du bas-milieu vide.

Ancien en-tête du BN 90 : — nouvelle maquette RETRAVAILLEE par Maeva (16/10).

🅱️ La maquette « BN 90 » (A4 PAYSAGE, 16 cartons = 4 colonnes × 4 rangées ;
chaque carton : en-tête « B N 90 », grille 3 colonnes × 2 rangées = 6 cases)
est reprise TELLE QUELLE, posée comme UNE SEULE image de fond. On n'ajoute QUE
les chiffres ; rien n'est redessiné.

REGLE — 6 boules, les 6 cases REMPLIES —
  B  : 1-15  (2 numéros, haut et bas)
  N  : 31-45 (2 numéros, haut et bas)
  90 : 76-90 (2 numéros, haut et bas)
Deux sauts dans le tirage : ni 16-30, ni 46-75. Numéros triés vers le bas.
Chiffres pleins (pas de microtexte) → impression Konica rapide. Latin Modern.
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
from reportlab.pdfbase.pdfmetrics import stringWidth

PAGE_W, PAGE_H = landscape(A4)        # 841.9 × 595.3
CARTES_PAGE = 16

try:
    pdfmetrics.registerFont(TTFont("LMROMAN", _os.path.join(
        _os.path.dirname(_os.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_NUM = "LMROMAN"
except Exception:
    POLICE_NUM = "Times-Bold"
RAINBOW = ["#E53935", "#FB8C00", "#F9A825", "#43A047", "#00ACC1",
           "#1E88E5", "#3949AB", "#8E24AA", "#D81B60", "#6D4C41"]
NOIR = colors.Color(0, 0, 0)

PLAGE_B = (1, 15)
PLAGE_N = (46, 60)   # G
PLAGE_90 = (76, 90)

# ── Géométrie mesurée sur la maquette (image 1536×1024 px) ──
_IMG_W, _IMG_H = 1536, 1024
_X_PX = [95, 208, 323, 469, 582, 696, 837, 951, 1065, 1208, 1323, 1437]  # 4 cartons × 3 col
_Y_PX = [106, 194, 362, 450, 616, 703, 864, 952]                         # 4 cartons × 2 rang
X_PT = [x / _IMG_W * PAGE_W for x in _X_PX]
Y_PT = [PAGE_H - y / _IMG_H * PAGE_H for y in _Y_PX]
CELL_W = 113 / _IMG_W * PAGE_W         # ≈ 61.9 pt
CELL_H = 87 / _IMG_H * PAGE_H          # ≈ 50.6 pt


def _fond():
    d = _os.path.dirname(_os.path.abspath(__file__))
    p = _os.path.join(d, "bn90_fond.png")
    if _os.path.exists(p):
        return p
    try:
        for f in _os.listdir(d):
            if "bn90_fond" in f.lower() and f.lower().endswith(".png"):
                return _os.path.join(d, f)
    except Exception:
        pass
    return _os.path.join(d, "bn90_fond.png")
_IMG_FOND = _fond()


# ── 14/12 : l'en-tête « B G 9 0 » = la maquette BN 90 où le N est remplacé par un G
#    (16 petites vignettes, ci-dessous en PNG). Rien d'autre n'est redessiné.
_G_W, _G_H = 28, 29
_G_BOITES = [(176, 24, 203, 53), (550, 24, 577, 53), (920, 24, 947, 53), (1290, 24, 1317, 53), (176, 281, 203, 309), (550, 281, 577, 309), (920, 281, 947, 309), (1290, 281, 1317, 309), (175, 534, 203, 563), (549, 534, 577, 563), (919, 534, 947, 563), (1289, 534, 1317, 563), (176, 785, 203, 813), (549, 785, 577, 813), (920, 785, 947, 813), (1290, 785, 1317, 813)]
_G_PNG = ('iVBORw0KGgoAAAANSUhEUgAAAcAAAAAdCAAAAAAYmePqAAADaElEQVR42sXaS2hUVxzH8e/cZDQmUaMZo6lJawhKq4KLqDVaahsKdRFdhMRoW1uhIIKiIlYRNxoKVkHw0cfCtqh9+MBFESMWMaCIqH0EqzYJBEUlKhlJYjROJ5nkuIgJd0xnl//vnuV8Fvf+fvfecx9zQo4Ax5O20eM9mbVea34cG5VX/HZEY5p8zj86bkd7XYoxzNZ7buOMkUBa4ae/dgostr9kMPOcb+PmpspHMIX2HXvLdxLl7uoytt6v85NO4zcO2ZouX6h/CnUndjT4cPPaTN81OvwWXVYHhOcUTohF6+8D084UW1rbx2eB7LLSiZHO6F/nHwKrvkm3M2U+55xzrWUA4fnVaz9fUggwrXnwwBvYP4VAyfGXF2XjhlEQuWto94qAoh8G57jTs4Gv7EyZjwAKbSmA7F98k0PLAjY7O3s6C1jf7Z/Cd3oVPWYmzYe+0EQJTL6VdEuMH3V25qog9OMrt+fL3WamzYe+0O8g6+8Uj6wWdgGoEZo2H/JCn02CfU5nbi7ME5o4H/JCD0FRXGhXgQtCE+fzOPmIotUp3vot7BR8NkJov8H0d4UmzufJC70C5QjtEixWmjqfew3+TDXVG1gXEBOay4OTQlPn854/gBkpDq6FdcDYDKHxGCYJTZ3PU2/QwdDv7ItCoZtG1tMHo4fgz+Xlh21Mnc9Tb3AstHenOLgWFg5DdMivjbW1DTamzuepN5idB01CowBahKbO58kLnQu1SpsJdUoT5/PkhZbDT31Cex/OJIQmzufJC63O4d/DQqvyiB4UmjifJy80ZytsatZZwSdQ06EzcT5PXijrptK2+KHOvszgUVVCZ+J8zsWmwpsPkl7vP4Qb/ct2DMw15kD+Rf/iIExtN7C0K2lntsEWM5PmI4BCXd0YoOKPgT/MD7wO1BvaSmBWvW9nogyUbWLKfARRqGuaDpC//Itd29eUhoGMvX2GFq8GQpXn/utf3XV9QxZQZWfKfARRqHNdO3N903haxU3/p1sD25MOkPVO5arlH+QCpG3rsTRdPoIp1LnO7yvHAZBZVnPnlS/sBtawzP9xz1ty1dhk+UIDS+ufnjh7vh0gc957K6YkP+hYGODaWtuzI3np//tsNezWdOT36wmAzNKFHxXbmyhfyAVVaAAjfjeayIlMTFeZYrwAUCOIDPwHOUYAAAAASUVORK5CYII=')
def _fond_bg90():
    """Fabrique (une fois) la maquette BG 90 = BN 90 + les 16 « G », dans un fichier PNG à côté."""
    try:
        import base64 as _b64, tempfile as _tf
        from PIL import Image as _Im
        out = _os.path.join(_tf.gettempdir(), "bg90_fond_bn.png")
        if not _os.path.exists(out):
            fond = _Im.open(_IMG_FOND).convert("RGB")
            bande = _Im.open(io.BytesIO(_b64.b64decode(_G_PNG))).convert("L")
            for i, (x0, y0, x1, y1) in enumerate(_G_BOITES):
                fond.paste(bande.crop((i * _G_W, 0, i * _G_W + (x1 - x0), y1 - y0)).convert("RGB"), (x0, y0))
            fond.save(out)
        return out
    except Exception:
        return _IMG_FOND
_IMG_FOND = _fond_bg90()


# ── 14/12 : marge de sécurité (la Konica n'imprime pas tout au bord : la 1re rangée sortait blanche)
_ECHELLE = 0.93


def _taille_num():
    t = 48.0
    while t > 8 and (stringWidth("88", POLICE_NUM, t) > CELL_W * 0.68
                     or t * 0.70 > CELL_H * 0.80):
        t -= 0.5
    return t
T_NUM = _taille_num()


def _gen_carte(rng):
    """6 boules : B, N et 90 ont chacun 2 numéros (haut et bas)."""
    b = sorted(rng.sample(range(PLAGE_B[0], PLAGE_B[1] + 1), 2))
    n = sorted(rng.sample(range(PLAGE_N[0], PLAGE_N[1] + 1), 1))
    q = sorted(rng.sample(range(PLAGE_90[0], PLAGE_90[1] + 1), 2))
    return b, n, q


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="",
                **_ignore):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    rng = random.Random(int(serie_start) * 100003 + 9047)
    serie = int(serie_start)
    faites = 0
    try:
        page_dep = max(1, int(page_start))
    except Exception:
        page_dep = 1

    while faites < n_:
        nfe = page_dep + faites // CARTES_PAGE
        c.saveState()
        c.translate(PAGE_W * (1 - _ECHELLE) / 2.0, PAGE_H * (1 - _ECHELLE) / 2.0)
        c.scale(_ECHELLE, _ECHELLE)
        try:
            c.drawImage(_IMG_FOND, 0, 0, PAGE_W, PAGE_H,
                        preserveAspectRatio=False, mask="auto")
        except Exception:
            pass
        # 16 cartons : 4 colonnes (CC) × 4 rangées (CR)
        for CR in range(4):
            for CC in range(4):
                if faites >= n_:
                    break
                b, n, q = _gen_carte(rng)
                col = NOIR
                c.setFillColor(col)
                # 14/12 : écriture du POW 6 boules (Latin Modern, trait normal)
                c.setFont(POLICE_NUM, T_NUM)
                xb = X_PT[CC * 3 + 0]      # colonne B
                xn = X_PT[CC * 3 + 1]      # colonne N
                xq = X_PT[CC * 3 + 2]      # colonne 90
                yt = Y_PT[CR * 2 + 0]      # rangée haut
                yb = Y_PT[CR * 2 + 1]      # rangée bas
                dy = T_NUM * 0.34
                # B : 2 numéros (haut, bas)
                c.drawCentredString(xb, yt - dy, str(b[0]))
                c.drawCentredString(xb, yb - dy, str(b[1]))
                # N : 2 numéros (haut, bas)
                c.drawCentredString(xn, yt - dy, str(n[0]))
                # 90 : 2 numéros (haut, bas)
                c.drawCentredString(xq, yt - dy, str(q[0]))
                c.drawCentredString(xq, yb - dy, str(q[1]))
                serie += 1
                faites += 1
        c.restoreState()
        # numéro de page : en haut à droite, juste au-dessus de la grille
        c.setFillColor(NOIR)
        c.setFont("Helvetica-Bold", 7)
        c.drawRightString(PAGE_W - PAGE_W * (1 - _ECHELLE) / 2.0 - 2, PAGE_H - PAGE_H * (1 - _ECHELLE) / 2.0 + 3, "page %d" % nfe)
        c.showPage()
    c.save()
    buf.seek(0)
    return buf
