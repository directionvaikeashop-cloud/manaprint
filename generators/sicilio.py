# -*- coding: utf-8 -*-
"""
MANAPRINT — Générateur SICILIO (format A4)
6 billets-bandes/page — titre SICILIO, 2 rangées de 3 numéros, un DIAMANT taillé
(vectoriel maison) devant chaque numéro. Plages fixes par position :
haut 16-30 · 46-60 · 76-90, bas 1-15 · 31-45 · 61-75.
QR de sécurité · série · microtexte · Tèl par défaut 89 22 23 05.
"""
import io
import math
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

try:
    from generators import securite as _sec
except Exception:
    try:
        import securite as _sec
    except Exception:
        _sec = None

try:  # SMORFIA by 2KEA — le jeu des images (anti-panne : le jeu vit sans)
    from generators import smorfia as _smor
except Exception:
    try:
        import smorfia as _smor
    except Exception:
        _smor = None

try:
    pdfmetrics.registerFont(TTFont("DJL", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"))
    POLICE = "DJL"
except Exception:
    POLICE = "Helvetica"

RAINBOW = ["#E53935", "#FB8C00", "#F9A825", "#43A047", "#00ACC1",
           "#1E88E5", "#3949AB", "#8E24AA", "#D81B60", "#6D4C41"]
GRIS_CLAIR = colors.Color(0.80, 0.80, 0.80)
PALE = colors.Color(0.86, 0.86, 0.86)
PALE2 = colors.Color(0.90, 0.90, 0.90)

try:
    pdfmetrics.registerFont(TTFont("DJLECO", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"))
    _POLICE_ECO = "DJLECO"
except Exception:
    _POLICE_ECO = "Helvetica"
_GRIS_ECO = colors.Color(0.50, 0.50, 0.50)


def _style_chiffres(style):
    if str(style).lower() in ("p15", "premium"):
        return "Helvetica-Bold", colors.Color(0.55, 0.55, 0.55)
    return _POLICE_ECO, _GRIS_ECO


PAGE_W, PAGE_H = A4
COLS_PAGE = 1
ROWS_PAGE = 6
MARGIN_X = 8 * mm
MARGIN_TOP = 9 * mm
MARGIN_BOT = 8 * mm
GUTTER_X = 4 * mm
GUTTER_Y = 4 * mm
CARD_W = (PAGE_W - 2 * MARGIN_X - (COLS_PAGE - 1) * GUTTER_X) / COLS_PAGE
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE

NB_NUMS = 6
# chaque position a SA plage (décodé sur le billet modèle) : rangée haute puis basse
PLAGES = [(16, 30), (46, 60), (76, 90), (1, 15), (31, 45), (61, 75)]
POS_X = [0.19, 0.50, 0.81]        # 3 colonnes par rangée
POS_Y = [0.60, 0.22]              # centre des 2 rangées (fraction de CARD_H)
TAILLE_CHIFFRE = 32


def _diamant(c, cx, cy, s, col):
    """Diamant taillé au trait (vision du modèle de Maeva) : table, couronne,
    rondiste, pavillon et facettes — tout en vecteurs maison."""
    P = lambda fx, fy: (cx + fx * s, cy + fy * s)
    c.saveState()
    c.setStrokeColor(col); c.setLineWidth(0.8)
    t1, t2 = P(-0.34, 0.30), P(0.34, 0.30)          # la table (plateau)
    g1, g2 = P(-0.50, 0.04), P(0.50, 0.04)          # le rondiste (plus large)
    m1, m2 = P(-0.18, 0.04), P(0.18, 0.04)
    cu = P(0.0, -0.56)                               # la pointe (culet)
    for a, b in ((t1, t2), (t1, g1), (t2, g2), (g1, g2), (g1, cu), (g2, cu),
                 (t1, m1), (t2, m2), (m1, cu), (m2, cu)):
        c.line(a[0], a[1], b[0], b[1])
    c.restoreState()


def _dessiner_carte(c, x0, y0, nums, couleur_hex, serie, titre_jeu="", telephone="", style="eco", evenement_id="", idx_img=-1):
    police_ch, gris_ch = _style_chiffres(style)
    col = colors.HexColor(couleur_hex)

    c.setStrokeColor(col); c.setLineWidth(0.9)
    c.roundRect(x0, y0, CARD_W, CARD_H, 2.5 * mm, stroke=1, fill=0)
    if _sec:
        _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=1.0 * mm)

    # Titre SICILIO en tête (esprit du bandeau du modèle)
    c.setFillColor(col); c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(x0 + CARD_W / 2, y0 + CARD_H - 5.6 * mm, "SICILIO")

    # en-tête discret : nom + signature + N° de carte
    titre = "SICILIO"
    if titre_jeu and titre_jeu.strip().upper() != titre.upper():
        titre += "  —  " + titre_jeu.strip()
    titre += "  " + (telephone or "")
    c.setFillColor(col); c.setFont(POLICE, 4.4)
    c.drawString(x0 + 3.0 * mm, y0 + CARD_H - 3.8 * mm, "Carte N° %05d" % serie)
    c.setFont(POLICE, 4.2)
    c.drawRightString(x0 + CARD_W - 3.0 * mm, y0 + CARD_H - 3.8 * mm, titre[:64])

    # le téléphone en pied gauche (comme les billets du fenua)
    c.setFillColor(colors.Color(0.45, 0.45, 0.45)); c.setFont(POLICE, 4.2)
    c.drawString(x0 + 3.0 * mm, y0 + 2.0 * mm, "Tèl : " + (telephone or ""))

    # 2 rangées de 3 numéros, un diamant devant chacun
    for i in range(len(nums)):
        rangee, colonne = divmod(i, 3)
        fx = POS_X[colonne]
        cy = y0 + CARD_H * POS_Y[rangee]
        ccx = x0 + CARD_W * fx + 3.0 * mm
        _diamant(c, x0 + CARD_W * fx - 13.0 * mm, cy + 1.2 * mm, 9.0 * mm, col)
        if _smor and i == idx_img:  # SMORFIA : le chiffre devient l'image
            _smor.poser_numero_image(c, nums[i], ccx, cy + 1.0 * mm, 14, 11, gris_ch)
            continue
        if _sec:
            _sec.chiffre_micro(c, nums[i], ccx, cy - TAILLE_CHIFFRE * 0.36, TAILLE_CHIFFRE, gris_ch, police_ch)
        else:
            c.setFillColor(gris_ch); c.setFont(police_ch, TAILLE_CHIFFRE)
            c.drawCentredString(ccx, cy - TAILLE_CHIFFRE * 0.36, str(nums[i]))

    # QR de vérification (anti-duplication) — bas-droit
    if _sec and evenement_id:
        try:
            _q = 8.5 * mm
            _sec.carton_qr(c, x0 + CARD_W - _q - 2.2 * mm, y0 + 1.8 * mm, _q, evenement_id, serie)
        except Exception:
            pass


def _generer_diamants(nb_cartes=6, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", motif="", smorfia=False, page_start=1):
    """SICILIO (ancien habit, garde pour SICILIO SMORFIA) — le jeu d'origine : SIX numéros en chiffres derrière leurs diamants.
    smorfia=True réveille le jumeau imagé (voir generer_pdf_smorfia)."""
    telephone = (telephone or "").strip() or "89 22 23 05"
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    nb_cartes = max(1, min(int(nb_cartes), 10000))
    par_page = COLS_PAGE * ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page
    rng = random.Random(977000 + int(serie_start))
    serie = int(serie_start)
    # 📄 la page continue d'une rame à l'autre (sceau Maeva 12/08)
    no_page = max(1, int(page_start))
    faites = 0
    for _ in range(nb_pages):
        if nom_evenement:
            c.setFillColor(colors.black); c.setFont(POLICE, 9)
            c.drawCentredString(PAGE_W / 2, PAGE_H - 5 * mm, nom_evenement)
        c.setFillColor(GRIS_CLAIR); c.setFont(POLICE, 6)
        c.drawCentredString(PAGE_W / 2, PAGE_H - 7.2 * mm, "%03d" % no_page)
        for row in range(ROWS_PAGE):
            for col_i in range(COLS_PAGE):
                if faites >= nb_cartes:
                    break
                x0 = MARGIN_X + col_i * (CARD_W + GUTTER_X)
                y0 = MARGIN_BOT + (ROWS_PAGE - 1 - row) * (CARD_H + GUTTER_Y)
                nums = [rng.randint(a, b) for (a, b) in PLAGES]  # un numéro par plage, ordre du billet
                idx_img = -1
                if smorfia and _smor:  # SMORFIA : un numéro du panthéon prend sa place
                    try:
                        ns = _smor.numero_pour_serie(serie)
                        hotes = [j for j, (a, b) in enumerate(PLAGES) if a <= ns <= b]
                        idx_img = hotes[_smor.choix_hote(serie, len(hotes))]
                        nums[idx_img] = ns
                    except Exception:
                        idx_img = -1
                coul = (couleur_perso if (couleur and couleur_perso)
                        else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur else "#9A9A9A")
                _dessiner_carte(c, x0, y0, nums, coul, serie, titre_jeu, telephone,
                                style=style, evenement_id=evenement_id, idx_img=idx_img)
                serie += 1
                faites += 1
        if smorfia and _smor:
            try:
                _smor.credit_pied(c, PAGE_W)
            except Exception:
                pass
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


if __name__ == "__main__":
    pdf = generer_pdf(nb_cartes=6, couleur=True, nom_evenement="TEST", telephone="89.22.23.05")
    with open("test_sicilio.pdf", "wb") as f:
        f.write(pdf.read())
    print("SICILIO généré")


def generer_pdf_smorfia(*a, **k):
    """🎴 SICILIO SMORFIA — le jumeau imagé : un numéro par bande devient
    son image du panthéon. L'original (generer_pdf) reste en chiffres purs."""
    k["smorfia"] = True
    return generer_pdf(*a, **k)


# ═══════════════════════════════════════════════════════════════════════════
# 🎁 01/12/2026 — SICILIO habillé « CADEAUX » : maquette de Maeva
#    (« sicilio_cadeaux_languettes_A4 »), reprise TELLE QUELLE :
#    12 languettes par A4 PORTRAIT, traits de coupe en pointillés.
#    Chaque languette : cadre arrondi gris, N° en haut à gauche, SICILIO en
#    lettres espacées, « TÉL : 89 22 23 05 » en pied, puis SIX paquets-cadeaux
#    (ses 6 dessins, posés en pochoir) avec un numéro dans chacun.
#    RÈGLE (inchangée) : 16-30 · 46-60 · 76-90 · 1-15 · 31-45 · 61-75, de gauche
#    à droite. Même graine : la série N° 1 garde ses numéros.
#    Chiffres : Latin Modern (l'écriture du POL, demande du 01/12), 43 pt, NOIRS,
#    centrés dans le corps du paquet, repassé en blanc (efface les bouts de ruban).
#    Couleur : cadre + paquets dans la couleur du billet, chiffres noirs.
#    Le SICILIO SMORFIA garde l'ancien habit (diamants).
# ═══════════════════════════════════════════════════════════════════════════
import base64 as _b64
import zlib as _zlib
from reportlab.pdfbase import pdfdoc as _pdfdoc

_LG_X = 17.00787                 # bord gauche des languettes
_LG_W, _LG_H = 561.2598, 62.7874
_LG_PAS = 66.6                   # d'une languette à la suivante (resserré : marge haute pour le n° de page)
_LG_Y0 = (PAGE_H + 11 * _LG_PAS - _LG_H) / 2.0   # bas de la 1re languette : feuille centrée
_LG_NB = 12
_CAD_X = [132.8301 + 70.86614 * k for k in range(6)]
_CAD_Y, _CAD_W, _CAD_H = 1.984252, 54.65473, 58.8189
_CH_T = 43.0   # 01/12 « bien grossir les chiffres » : le plus gros qui laisse ~2 pt de blanc dans le paquet

# ⭐ 01/12 (Maeva : « utilise l'écriture du POL ») : chiffres Latin Modern, comme le POL
import os as _os_pol
try:
    if "PolChiffres" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("PolChiffres", _os_pol.path.join(
            _os_pol.path.dirname(_os_pol.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_POL = "PolChiffres"
except Exception:
    POLICE_POL = POLICE
# intérieur du corps de chaque paquet (x relatif au paquet, y dans la languette)
_CORPS = [(3.61, 50.46, 3.35, 38.43), (3.13, 50.15, 3.35, 38.43), (2.75, 49.85, 3.35, 38.43),
          (3.61, 50.46, 4.03, 39.05), (3.13, 50.15, 4.03, 39.05), (2.75, 49.85, 4.03, 39.05)]
_GRIS_CADEAU = colors.Color(35 / 255.0, 35 / 255.0, 35 / 255.0)
_GRIS_CADRE = colors.Color(0.45, 0.45, 0.45)
_GRIS_TXT = colors.Color(0.40, 0.40, 0.40)


class _MasqueCadeau(_pdfdoc.PDFImageXObject):
    def format(self, document):
        S = _pdfdoc.PDFStream(content=self.streamContent)
        d = S.dictionary
        d["Type"] = _pdfdoc.PDFName("XObject")
        d["Subtype"] = _pdfdoc.PDFName("Image")
        d["Width"] = self.width
        d["Height"] = self.height
        d["ImageMask"] = b"true"
        d["BitsPerComponent"] = 1
        d["Filter"] = _pdfdoc.PDFArray([_pdfdoc.PDFName("FlateDecode")])
        d["Length"] = len(self.streamContent)
        return S.format(document)


def _cadeau(c, k):
    nom = "SICILIO_CADEAU_%d" % k
    reg = c._doc.getXObjectName(nom)
    if not c._doc.idToObject.get(reg, None):
        from PIL import Image
        m = Image.open(io.BytesIO(_b64.b64decode(_CADEAUX[k]))).convert("1", dither=Image.NONE)
        obj = _MasqueCadeau(nom)
        obj.width, obj.height = m.size
        obj.streamContent = _zlib.compress(m.tobytes(), 9)
        obj.mask = None
        obj.name = nom
        c._setXObjects(obj)
        c._doc.Reference(obj, reg)
        c._doc.addForm(nom, obj)
    return reg


# ⭐ 01/12 (Gina : « les nouveautés ne passent pas sur la machine ») : le dessin n'est plus posé en
#    « pochoir » (ImageMask, que l'impression directe de la Konica refuse) mais en IMAGE ordinaire,
#    déjà teintée (gris en N&B, couleur du billet en couleur), fond blanc — comme les autres jeux.
_IMG_TEINTE = {}


def _image_teinte(png_b64, couleur):
    import base64 as _b64t
    from PIL import Image as _ImgT
    from reportlab.lib.utils import ImageReader as _IR
    try:
        r, g, b = couleur.rgb()
    except Exception:
        r = g = b = 0.0
    cle = (hash(png_b64), round(r, 3), round(g, 3), round(b, 3))
    ir = _IMG_TEINTE.get(cle)
    if ir is None:
        m = _ImgT.open(io.BytesIO(_b64t.b64decode(png_b64))).convert("L")
        encre = m.point(lambda v: 255 if v < 128 else 0)
        if abs(r - g) < 0.01 and abs(g - b) < 0.01:
            fond = _ImgT.new("L", m.size, 255)
            teinte = _ImgT.new("L", m.size, int(round(r * 255)))
        else:
            fond = _ImgT.new("RGB", m.size, (255, 255, 255))
            teinte = _ImgT.new("RGB", m.size, (int(round(r * 255)), int(round(g * 255)), int(round(b * 255))))
        ir = _IR(_ImgT.composite(teinte, fond, encre))
        _IMG_TEINTE[cle] = ir
    return ir


def _poser_teinte(c, png_b64, couleur, x, y, w, h):
    c.drawImage(_image_teinte(png_b64, couleur), x, y, w, h)


def _languette_decor(c, x0, y0, teinte, en_couleur):
    """1re passe : le dessin seul (cadre, paquets, corps repassés en blanc)."""
    c.saveState()
    c.translate(x0, y0)
    c.setStrokeColor(teinte if en_couleur else _GRIS_CADRE)
    c.setLineWidth(0.5)
    c.roundRect(0, 0, _LG_W, _LG_H, 7.086614, stroke=1, fill=0)
    for k in range(6):
        _poser_teinte(c, _CADEAUX[k], teinte if en_couleur else _GRIS_CADEAU,
                      _CAD_X[k], _CAD_Y, _CAD_W, _CAD_H)
        # le corps du paquet est repassé en blanc (efface les bouts de ruban sous le
        # chiffre, sans toucher au contour)
        bx0, bx1, by0, by1 = _CORPS[k]
        c.setFillColor(colors.white)
        c.rect(_CAD_X[k] + bx0 + 0.6, by0 + 0.6, bx1 - bx0 - 1.2, by1 - by0 - 1.2, stroke=0, fill=1)
    c.restoreState()


def _languette_texte(c, x0, y0, nums, serie, telephone, evenement_id=""):
    """2e passe : les textes et les chiffres (noirs, centrés dans le corps du paquet)."""
    c.saveState()
    c.translate(x0, y0)
    c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 5)
    c.drawString(9.92126, 50.88189, "N\u00b0 %05d" % serie)
    t = c.beginText(9.92126, 25.72441)
    t.setFont("Helvetica", 12); t.setCharSpace(2.6); t.setFillColor(colors.black)
    t.textOut("SICILIO"); t.setCharSpace(0)
    c.drawText(t)
    c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 4.6)
    c.drawString(9.92126, 7.370079, "T\u00c9L : " + (telephone or ""))
    for k, n in enumerate(nums):
        s = str(n)
        bx0, bx1, by0, by1 = _CORPS[k]
        cx = _CAD_X[k] + (bx0 + bx1) / 2.0
        w = c.stringWidth(s, POLICE_POL, _CH_T)
        yb = (by0 + by1) / 2.0 - 0.33 * _CH_T      # centré en hauteur dans le corps du paquet
        # (objet texte et non drawString : app.py recale tout drawString d'un nombre posé
        #  près du « bord », et ici les coordonnées sont celles de la languette)
        to = c.beginText(cx - w / 2.0, yb); to.setFont(POLICE_POL, _CH_T)
        to.setFillColor(colors.black); to.textOut(s); c.drawText(to)
    if _sec:
        try:
            _sec.cadre_micro(c, 0, 0, _LG_W, _LG_H, serie, retrait=0.6 * mm)
        except Exception:
            pass
        if evenement_id:
            try:
                _sec.carton_qr(c, _LG_W - 17.5, 23.0, 15.0, evenement_id, serie)
            except Exception:
                pass
    c.restoreState()


def generer_pdf(nb_cartes=12, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", motif="", smorfia=False, page_start=1, **_ig):
    """SICILIO — habit CADEAUX (12 languettes / A4 portrait).  smorfia=True → ancien habit."""
    if smorfia:
        return _generer_diamants(nb_cartes=nb_cartes, serie_start=serie_start, theme=theme,
                                 couleur=couleur, nom_evenement=nom_evenement, titre_jeu=titre_jeu,
                                 couleur_perso=couleur_perso, date_lieu=date_lieu,
                                 telephone=telephone, style=style, evenement_id=evenement_id,
                                 motif=motif, smorfia=True, page_start=page_start)
    telephone = (telephone or "").strip() or "89 22 23 05"
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle("SICILIO")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    rng = random.Random(977000 + int(serie_start))
    serie = int(serie_start)
    try:
        no_page = max(1, int(page_start))
    except Exception:
        no_page = 1
    haut = _LG_Y0 + _LG_H
    faites = 0
    while faites < nb_cartes:
        # numéro de page juste au-dessus de la 1re languette, à droite (jamais au ras du bord)
        c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 7)
        c.drawRightString(_LG_X + _LG_W, haut + 2.5, "%03d" % no_page)
        entete = "  ·  ".join(x for x in ((nom_evenement or "").strip(),
                                               (date_lieu or "").strip()) if x)
        if entete:
            c.setFillColor(colors.black); c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(PAGE_W / 2.0, haut + 3, entete)
        lot = []
        for i in range(_LG_NB):
            if faites >= nb_cartes:
                break
            nums = [rng.randint(a, b) for (a, b) in PLAGES]
            teinte = colors.HexColor(couleur_perso if (couleur and couleur_perso)
                                     else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur
                                     else "#232323")
            lot.append((_LG_Y0 - i * _LG_PAS, nums, teinte, serie))
            serie += 1
            faites += 1
        for y, nums, teinte, se in lot:          # d'abord tout le dessin…
            _languette_decor(c, _LG_X, y, teinte, bool(couleur))
        for y, nums, teinte, se in lot:          # …puis tous les textes et chiffres
            _languette_texte(c, _LG_X, y, nums, se, telephone, evenement_id)
        c.setStrokeColor(colors.Color(0.6, 0.6, 0.6)); c.setLineWidth(0.4); c.setDash(2, 2)
        for i in range(1, _LG_NB):
            y = _LG_Y0 - i * _LG_PAS + _LG_H + (_LG_PAS - _LG_H) / 2.0
            c.line(0, y, PAGE_W, y)
        c.setDash()
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


_CADEAUX = ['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']
