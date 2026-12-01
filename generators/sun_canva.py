# -*- coding: utf-8 -*-
"""MANAPRINT — SUN · 8 boules · maquette Canva de Maeva (28/11/2026, « sun_canva_16_A4_v4 »).
Reprise TELLE QUELLE : 16 cartons / feuille A4 PAYSAGE (4 x 4), traits de coupe en pointillés.
Chaque carton : SUN, les bulles, les lunettes de soleil, la grille 3 x 3, le soleil levant dans la
case du bas-milieu (dessins Canva posés en pochoir : en couleur, MANAPRINT les repeint avec le cadre
et la grille, les chiffres restent noirs), N° CARTE et le numéro de série.
RÈGLE (celle de SUN, inchangée) : colonne 1 : 1-8 (3 numéros) · colonne 2 : 9-16 (2 numéros, la case
   du bas est le soleil) · colonne 3 : 17-24 (3 numéros), triés du plus petit en haut au plus grand
   en bas.   Crieur : 1 à 24.
Chiffres Times 30 pt noirs, comme sur la maquette.
Le tout est réduit pour garder 6 mm de marge d'impression (Konica / Sharp)."""

import io, random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors

try:
    from generators import canva_masque as _masque
except Exception:
    import canva_masque as _masque

PAGE_W, PAGE_H = landscape(A4)
COLS, RANGS = 4, 4
CARTES_PAGE = COLS * RANGS                # 16
CELL_W, CELL_H = 210.4724, 148.8189
NOIR = colors.black
POLICE_NUM = "Times-Roman"
# (centre x, ligne de base, taille) : colonne 1 (3, haut->bas) · colonne 2 (2) · colonne 3 (3)
# ⭐ 01/12 (Maeva : « le SUN bien centré les chiffres puis les grossir ») : relevé exact de la grille
#    de la maquette (rangées 116 / 84,25 / 52,5 / 20,75 ; colonnes 7,8 / 72,75 / 137,6 / 202,5) ->
#    chaque chiffre est CENTRÉ dans sa case (en largeur et en hauteur, sous la plage écrite dans la
#    rangée du haut) et passe de 30 à 37 pt, sans toucher aucun trait. Même écriture (Times).
T_NUM = 37
_CX = (40.29, 105.18, 170.05)                       # milieux des 3 colonnes
_CY = (98.9, 68.4, 36.6)                            # milieux des 3 rangées (haut : sous la plage)
_Y = tuple(round(cy - 0.331 * T_NUM, 3) for cy in _CY)   # ligne de base qui centre un chiffre Times
CASES = ([(_CX[0], y, T_NUM) for y in _Y] + [(_CX[1], y, T_NUM) for y in _Y[:2]]
         + [(_CX[2], y, T_NUM) for y in _Y])
# (x, y, largeur, hauteur, n° du dessin) : bulles, lunettes, soleil levant
_IMGS = [(9.637795, 117.0709, 18.15713, 23.24409, 0), (156.8976, 119.9055, 43.93701, 20.09701, 1),
         (84.12642, 22.96063, 42.2196, 26.64567, 2)]

# 🏷️ 28/11 (Maeva : « mettre les plages ») : la plage écrite près de chaque numéro
LABELS = [
    ('1 à 8', 40.370, 114.600, 5.0, True),
    ('9 à 16', 105.236, 114.600, 5.0, True),
    ('17 à 24', 170.102, 114.600, 5.0, True),
]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        t = tuple(sorted(rng.sample(range(1, 9), 3)) + sorted(rng.sample(range(9, 17), 2))
                  + sorted(rng.sample(range(17, 25), 3)))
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
    if getattr(c, "_sun_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".35 .35 .35 RG", "0 0 0 RG").replace(".66 .66 .66 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("SUN_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h, k = _IMGS[i]
            _masque.poser(c, "SUN_IMG_%d" % k, base64.b64decode(_PNG[k]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._sun_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("SUN_CANVA")
    _txt(c, "%06d" % serie, 176.5935, 10.34646, "Helvetica", 6.5, colors.Color(.15, .15, .15))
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
    c.setTitle("SUN · 8 boules")
    rng = random.Random(int(serie_start) * 100003 + 2804)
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


_DESSIN = '.35 .35 .35 RG\n.9 w\nn\n11.90551 4.535433 m\n198.5669 4.535433 l\n202.6411 4.535433 205.937 7.831332 205.937 11.90551 c\n205.937 136.9134 l\n205.937 140.9876 202.6411 144.2835 198.5669 144.2835 c\n11.90551 144.2835 l\n7.831332 144.2835 4.535433 140.9876 4.535433 136.9134 c\n4.535433 11.90551 l\n4.535433 7.831332 7.831332 4.535433 11.90551 4.535433 c\nh\nS\n@IMG0@\n@IMG1@\n0 0 0 rg\nq\nBT 1 0 0 1 0 0 Tm 2.2 Tc 1 0 0 1 79.7823 123.3071 Tm /{H} 22 Tf 26.4 TL (SUN) Tj ET\nQ\n.66 .66 .66 RG\n.3 w\nn\n11.33858 20.69291 m\n199.1339 20.69291 l\n201.0142 20.69291 202.5354 22.2141 202.5354 24.09449 c\n202.5354 112.5354 l\n202.5354 114.4158 201.0142 115.937 199.1339 115.937 c\n11.33858 115.937 l\n9.458192 115.937 7.937008 114.4158 7.937008 112.5354 c\n7.937008 24.09449 l\n7.937008 22.2141 9.458192 20.69291 11.33858 20.69291 c\nh\nS\nn 72.80315 112.5354 m 72.80315 24.09449 l S\nn 137.6693 112.5354 m 137.6693 24.09449 l S\nn 11.33858 84.18898 m 199.1339 84.18898 l S\nn 11.33858 52.44094 m 199.1339 52.44094 l S\n@IMG2@\n.3 w\nn\n11.33858 5.669291 m\n199.1339 5.669291 l\n201.0142 5.669291 202.5354 7.190476 202.5354 9.070866 c\n202.5354 17.29134 l\n202.5354 19.17173 201.0142 20.69291 199.1339 20.69291 c\n11.33858 20.69291 l\n9.458192 20.69291 7.937008 19.17173 7.937008 17.29134 c\n7.937008 9.070866 l\n7.937008 7.190476 9.458192 5.669291 11.33858 5.669291 c\nh\nS\nn 70.2085 7.937008 m 70.2085 18.4252 l S\n.15 .15 .15 rg\nBT 1 0 0 1 11.33858 11.19685 Tm /{HB} 5.2 Tf 6.24 TL (N\\260 CARTE) Tj T* ET\n0 0 0 rg'
_PNG = ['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']
