# -*- coding: utf-8 -*-
"""MANAPRINT — MOOREA · 9 boules · maquette Canva de Maeva (28/11/2026, « moorea_canva_12_A4 »).
Reprise TELLE QUELLE : 12 grilles / feuille A4 PAYSAGE (4 x 3), traits de coupe en pointillés.
Chaque grille : MOOREA, le contour de l'île (dessin Canva posé en pochoir : en couleur, MANAPRINT
le repeint avec les ronds, les chiffres restent noirs), un rond par commune avec son nom,
« le tour de l'île », le N°.
RÈGLE (celle de MOOREA, inchangée) : un numéro par commune, chacune dans SA plage —
   Haapiti 1-15 · Paopao 1-15 · Maharepa 16-30 · Temae 16-30 · Afareaitu 31-45 · Vaiare 31-45 ·
   Papetoai 46-60 · Teavaro 46-60 · Pihaena 61-75 (jamais deux fois le même).   Crieur : 1 à 75.
Chiffres DejaVu Sans Bold 25 pt noirs (grossis à la demande de Maeva, ils remplissent le rond) (l'écriture grasse de MOOREA).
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
COLS, RANGS = 4, 3
CARTES_PAGE = COLS * RANGS                # 12
CELL_W, CELL_H = 210.4724, 198.4252
NOIR = colors.black
POLICE_NUM = "Helvetica-Bold"
try:
    from reportlab.pdfbase import pdfmetrics as _pm
    from reportlab.pdfbase.ttfonts import TTFont as _TTF
    _pm.registerFont(_TTF("MooreaChiffres", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
    POLICE_NUM = "MooreaChiffres"
except Exception:
    pass
# (centre x, ligne de base, taille) : Haapiti, Paopao, Maharepa, Temae, Afareaitu, Vaiare,
#                                     Papetoai, Teavaro, Pihaena (centre du rond, ligne de base -8,8)
_R = 18.1417
_RONDS = [(62.3622, 152.0787), (120.8976, 157.0394), (158.1024, 156.0472), (205.2283, 145.1339),
          (41.52756, 110.4094), (198.7795, 97.51181), (74.76378, 65.26772), (157.1102, 50.88189),
          (119.9055, 36.99213)]
CASES = [(x - _R, y - 8.8, 25) for x, y in _RONDS]
_IMGS = [(11.97638, 26.5748, 187.0157, 140.3858)]
PLAGES_COMMUNES = [(1, 15), (1, 15), (16, 30), (16, 30), (31, 45), (31, 45), (46, 60), (46, 60), (61, 75)]

# 🏷️ 28/11 (Maeva : « mettre les plages ») : la plage écrite près de chaque numéro
LABELS = [
    ('1-15', 44.221, 122.479, 4.6, True),
    ('1-15', 102.756, 127.439, 4.6, True),
    ('16-30', 139.961, 126.447, 4.6, True),
    ('16-30', 187.087, 115.534, 4.6, True),
    ('31-45', 23.386, 80.809, 4.6, True),
    ('31-45', 180.638, 67.912, 4.6, True),
    ('46-60', 56.622, 35.668, 4.6, True),
    ('46-60', 138.969, 21.282, 4.6, True),
    ('61-75', 101.764, 7.392, 4.6, True),
]

MARGE_SURE = 6 * 72 / 25.4
ECHELLE = min((PAGE_W - 2 * MARGE_SURE) / PAGE_W, (PAGE_H - 2 * MARGE_SURE) / PAGE_H)
DECAL_X = (PAGE_W - PAGE_W * ECHELLE) / 2.0
DECAL_Y = (PAGE_H - PAGE_H * ECHELLE) / 2.0
_DEJA = set()


def _numeros(rng):
    t = None
    for _ in range(500):
        pris, nums = set(), []
        for a, b in PLAGES_COMMUNES:
            n = rng.randint(a, b)
            while n in pris:
                n = rng.randint(a, b)
            pris.add(n); nums.append(n)
        t = tuple(nums)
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
    if getattr(c, "_moorea_modele", False):
        return
    import base64
    d = _DESSIN
    if _en_teinte():          # version couleur : les bulles grises prennent aussi la couleur du billet
        d = d.replace(".4 .4 .4 RG", "0 0 0 RG")
    for k, v in (("{HB}", "Helvetica-Bold"), ("{H}", "Helvetica")):
        d = d.replace(k, c._doc.getInternalFontName(v))
    c.beginForm("MOOREA_CANVA", 0, 0, CELL_W, CELL_H)
    c._code.append("q\n0 g\n0 G")
    morceaux = d
    for i in range(len(_IMGS)):
        morceaux = morceaux.replace("@IMG%d@" % i, "\x00%d\x00" % i)
    for j, part in enumerate(morceaux.split("\x00")):
        if j % 2 == 1:
            i = int(part); x, y, w, h = _IMGS[i]
            _masque.poser(c, "MOOREA_IMG_%d" % i, base64.b64decode(_PNG[i]), x, y, w, h)
        elif part:
            c._code.append(part)
    c._code.append("Q")
    c.endForm()
    c._moorea_modele = True


def _billet(c, ox, oy, serie, nums, col):
    _modele(c)
    c.saveState()
    c.translate(ox, oy)
    c.doForm("MOOREA_CANVA")
    _txt(c, "N\u00b0 %05d" % serie, 8.503937, 185.3858, "Helvetica", 5, colors.Color(.35, .35, .35))
    for (x, y, t), n in zip(CASES, nums):
        _txt(c, str(n), x, y, POLICE_NUM, t, col, centre=True)
    for pl_, lx_, ly_, ls_, ctr_ in LABELS:
        w_ = c.stringWidth(pl_, "Helvetica-Bold", ls_)
        c.setFillColor(colors.white)          # petit fond blanc : la plage reste lisible sur le trait
        c.rect(lx_ - w_ / 2.0 - 0.8, ly_ - 1.1, w_ + 1.6, ls_ + 1.0, stroke=0, fill=1)
        _txt(c, pl_, lx_, ly_, "Helvetica-Bold", ls_, NOIR, centre=ctr_)
    c.restoreState()


def generer_pdf(nb_cartes=None, nb_tickets=None, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="",
                telephone="", page_start=1, evenement_id="", style="", motif="", **_ig):
    n_ = nb_cartes if nb_cartes is not None else nb_tickets
    n_ = max(1, int(n_ if n_ else CARTES_PAGE))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("MOOREA · 9 boules")
    rng = random.Random(int(serie_start) * 100003 + 2802)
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


_DESSIN = "@IMG0@\n0 0 0 rg\nq\nBT 1 0 0 1 0 0 Tm 1.8 Tc 1 0 0 1 76.61846 179.1496 Tm /{H} 12 Tf 14.4 TL (MOOREA) Tj ET\nQ\n.35 .35 .35 rg\nBT 1 0 0 1 9.070866 11.90551 Tm /{H} 6 Tf 7.2 TL (le tour de l'\\356le) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n62.3622 152.0787 m\n62.3622 162.0981 54.23987 170.2205 44.22047 170.2205 c\n34.20107 170.2205 26.07874 162.0981 26.07874 152.0787 c\n26.07874 142.0593 34.20107 133.937 44.22047 133.937 c\n54.23987 133.937 62.3622 142.0593 62.3622 152.0787 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 36.43849 128.2677 Tm /{H} 5 Tf 6 TL (Haapiti) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n120.8976 157.0394 m\n120.8976 167.0588 112.7753 175.1811 102.7559 175.1811 c\n92.7365 175.1811 84.61417 167.0588 84.61417 157.0394 c\n84.61417 147.02 92.7365 138.8976 102.7559 138.8976 c\n112.7753 138.8976 120.8976 147.02 120.8976 157.0394 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 94.13652 133.2283 Tm /{H} 5 Tf 6 TL (Paopao) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n158.1024 156.0472 m\n158.1024 166.0666 149.98 174.189 139.9606 174.189 c\n129.9412 174.189 121.8189 166.0666 121.8189 156.0472 c\n121.8189 146.0278 129.9412 137.9055 139.9606 137.9055 c\n149.98 137.9055 158.1024 146.0278 158.1024 156.0472 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 128.7033 132.2362 Tm /{H} 5 Tf 6 TL (Maharepa) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n205.2283 145.1339 m\n205.2283 155.1533 197.106 163.2756 187.0866 163.2756 c\n177.0672 163.2756 168.9449 155.1533 168.9449 145.1339 c\n168.9449 135.1145 177.0672 126.9921 187.0866 126.9921 c\n197.106 126.9921 205.2283 135.1145 205.2283 145.1339 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 179.3059 121.3228 Tm /{H} 5 Tf 6 TL (Temae) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n41.52756 110.4094 m\n41.52756 120.4289 33.40523 128.5512 23.38583 128.5512 c\n13.36642 128.5512 5.244094 120.4289 5.244094 110.4094 c\n5.244094 100.39 13.36642 92.26772 23.38583 92.26772 c\n33.40523 92.26772 41.52756 100.39 41.52756 110.4094 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 13.37972 86.59843 Tm /{H} 5 Tf 6 TL (Afareaitu) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n198.7795 97.51181 m\n198.7795 107.5312 190.6572 115.6535 180.6378 115.6535 c\n170.6184 115.6535 162.4961 107.5312 162.4961 97.51181 c\n162.4961 87.49241 170.6184 79.37008 180.6378 79.37008 c\n190.6572 79.37008 198.7795 87.49241 198.7795 97.51181 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 173.4112 73.70079 Tm /{H} 5 Tf 6 TL (Vaiare) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n74.76378 65.26772 m\n74.76378 75.28712 66.64145 83.40945 56.62205 83.40945 c\n46.60265 83.40945 38.48031 75.28712 38.48031 65.26772 c\n38.48031 55.24831 46.60265 47.12598 56.62205 47.12598 c\n66.64145 47.12598 74.76378 55.24831 74.76378 65.26772 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 46.75266 41.45669 Tm /{H} 5 Tf 6 TL (Papetoai) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n157.1102 50.88189 m\n157.1102 60.90129 148.9879 69.02362 138.9685 69.02362 c\n128.9491 69.02362 120.8268 60.90129 120.8268 50.88189 c\n120.8268 40.86249 128.9491 32.74016 138.9685 32.74016 c\n148.9879 32.74016 157.1102 40.86249 157.1102 50.88189 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 129.7974 27.07087 Tm /{H} 5 Tf 6 TL (Teavaro) Tj T* ET\n1 1 1 rg\n.4 .4 .4 RG\n.5 w\nn\n119.9055 36.99213 m\n119.9055 47.01153 111.7832 55.13386 101.7638 55.13386 c\n91.74438 55.13386 83.62205 47.01153 83.62205 36.99213 c\n83.62205 26.97272 91.74438 18.85039 101.7638 18.85039 c\n111.7832 18.85039 119.9055 26.97272 119.9055 36.99213 c\nB*\n0 0 0 rg\n.45 .45 .45 rg\nBT 1 0 0 1 92.58897 13.1811 Tm /{H} 5 Tf 6 TL (Pihaena) Tj T* ET"
_PNG = ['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']
