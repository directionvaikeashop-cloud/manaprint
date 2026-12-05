# -*- coding: utf-8 -*-
"""
MANAPRINT — Générateur OHANA 90 · 12 BOULES (format A4)
9 bandeaux pleine largeur par feuille A4 (1 colonne × 9 rangées).
Chaque bandeau : boîte de série à gauche + titre « Le jeu OHANA 90 pour
12 boules … » (le nom TOUJOURS visible), puis UNE LIGNE de
12 numéros TRIÉS — 2 par famille de quinze (la structure OHANA 90) :
  1-15 · 16-30 · 31-45 · 46-60 · 61-75 · 76-90
Le 2e numéro de chaque paire est cerclé en POINTILLÉS (fidèle au modèle).
QR de vérification au bout droit du bandeau.
Couleur arc-en-ciel (par bandeau) ou gris (N&B). Chiffres en gris (2 gammes ÉCO/PREMIUM).
"""
import io
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# SÉCURITÉ ANTI-PHOTOCOPIE (microtexte) — anti-panne : si le module securite
# est absent, les cartons sortent normalement, simplement sans microtexte.
try:
    from generators import securite as _sec
except Exception:
    try:
        import securite as _sec
    except Exception:
        _sec = None


try:
    pdfmetrics.registerFont(TTFont("DJL", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"))
    POLICE = "DJL"
except Exception:
    POLICE = "Helvetica"

RAINBOW = [
    "#E53935", "#FB8C00", "#F9A825", "#43A047", "#00ACC1",
    "#1E88E5", "#3949AB", "#8E24AA", "#D81B60", "#6D4C41",
]
GRIS = colors.Color(0.42, 0.42, 0.42)
GRIS_CLAIR = colors.Color(0.80, 0.80, 0.80)


# ══ DEUX GAMMES COMMERCIALES (vision Maeva) ══════════════════════════
# ÉCO      : écriture fine DejaVu ExtraLight, gris 0,50 — économie de toner
# PREMIUM  : écriture grasse Helvetica-Bold, gris 0,55 — style P15
from reportlab.pdfbase import pdfmetrics as _pm
from reportlab.pdfbase.ttfonts import TTFont as _TF
try:
    _pm.registerFont(_TF("DJLECO", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"))
    _POLICE_ECO = "DJLECO"
except Exception:
    _POLICE_ECO = "Helvetica"
_GRIS_ECO = colors.Color(0.50, 0.50, 0.50)
_POLICE_P15 = "Helvetica-Bold"
_GRIS_P15 = colors.Color(0.55, 0.55, 0.55)

def _style_chiffres(style):
    """Retourne (police, gris) des chiffres selon la gamme choisie."""
    if str(style).lower() in ("p15", "premium"):
        return _POLICE_P15, _GRIS_P15
    return _POLICE_ECO, _GRIS_ECO
# ═════════════════════════════════════════════════════════════════════

PAGE_W, PAGE_H = A4
# Les 6 familles de quinze — 2 numéros chacune = 12 boules
FAMILLES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75), (76, 90)]

ROWS_PAGE = 9
MARGIN_X = 8 * mm
MARGIN_TOP = 10 * mm
MARGIN_BOT = 8 * mm
GUTTER_Y = 2.4 * mm

CARD_W = PAGE_W - 2 * MARGIN_X
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE
HDR_H = 5.5 * mm
ZONE_QR = 13 * mm        # bout droit du bandeau réservé au QR


def _gen_carte(rng):
    """12 numéros : 2 distincts par famille, le tout trié (fidèle au modèle)."""
    nums = []
    for pmin, pmax in FAMILLES:
        nums.extend(sorted(rng.sample(range(pmin, pmax + 1), 2)))
    return nums


def _dessiner_carte(c, x0, y0, nums, couleur_hex, serie, titre_jeu="", telephone="", style="eco", evenement_id=""):
    police_ch, gris_ch = _style_chiffres(style)
    col = colors.HexColor(couleur_hex)

    # Bordure bandeau
    c.setStrokeColor(col); c.setLineWidth(0.8)
    c.rect(x0, y0, CARD_W, CARD_H, stroke=1, fill=0)
    if _sec:  # cadre intérieur en microtexte (sécurité anti-photocopie)
        _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=0.8 * mm)

    # En-tête : boîte de série à gauche + titre (fidèle au modèle)
    hdr_bas = y0 + CARD_H - HDR_H
    c.setStrokeColor(col); c.setLineWidth(0.4)
    c.line(x0, hdr_bas, x0 + CARD_W, hdr_bas)
    serie_w = 26 * mm
    c.line(x0 + serie_w, hdr_bas, x0 + serie_w, y0 + CARD_H)
    c.setFillColor(col); c.setFont(POLICE, 7)
    c.drawCentredString(x0 + serie_w / 2, hdr_bas + 1.5 * mm, "%06d" % serie)
    titre = "Le jeu OHANA 90 pour 12 boules"
    if titre_jeu and "OHANA" not in titre_jeu.strip().upper():
        titre = "OHANA 90 \u00b7 12 boules \u00b7 " + titre_jeu.strip() + ""
    if telephone:
        titre += " " + telephone
    c.setFont(POLICE, 5.5)
    c.drawCentredString(x0 + serie_w + (CARD_W - serie_w) / 2, hdr_bas + 1.5 * mm, titre[:76])

    # La ligne des 12 numéros — le 2e de chaque paire cerclé en pointillés
    zw = CARD_W - ZONE_QR
    cell_w = zw / 12
    cy = y0 + (hdr_bas - y0) / 2
    taille = 30  # LE MAX de la ligne de 12 (Maeva)
    rayon = min(cell_w * 0.47, (hdr_bas - y0) * 0.44)
    for i, val in enumerate(nums):
        cx = x0 + (i + 0.5) * cell_w
        if i % 2 == 1:  # le 2e de la paire : cercle pointillé (fidèle au modèle)
            c.setStrokeColor(GRIS_CLAIR); c.setLineWidth(0.5)
            c.setDash(1.4, 1.6)
            c.circle(cx, cy, rayon, stroke=1, fill=0)
            c.setDash()
        if _sec:  # chiffres "billet de banque" remplis de microtexte
            _sec.chiffre_micro(c, val, cx, cy - taille * 0.36, taille, gris_ch, police_ch)
        else:
            c.setFillColor(gris_ch); c.setFont(police_ch, taille)
            c.drawCentredString(cx, cy - taille * 0.36, str(val))

    # QR de vérification par bandeau (anti-duplication) — bout droit
    if _sec and evenement_id:
        try:
            _q = min(CARD_H - 3.2 * mm, 11.5 * mm)
            _sec.carton_qr(c, x0 + CARD_W - ZONE_QR + (ZONE_QR - _q) / 2,
                           y0 + (CARD_H - HDR_H - _q) / 2 + 0.6 * mm, _q, evenement_id, serie)
        except Exception:
            pass


def _generer_ancien(nb_cartes=9, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)

    nb_cartes = max(1, min(int(nb_cartes), 10000))
    par_page = ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page

    rng = random.Random(934000 + int(serie_start))
    serie = int(serie_start)
    # 📄 la page continue d'une rame à l'autre (sceau Maeva 12/08)
    no_page = max(1, int(page_start))
    faites = 0

    for _ in range(nb_pages):
        # en-tête de page
        if nom_evenement:
            c.setFillColor(colors.black); c.setFont(POLICE, 9)
            c.drawCentredString(PAGE_W / 2, PAGE_H - 5 * mm, nom_evenement)
        c.setFillColor(GRIS_CLAIR); c.setFont(POLICE, 6)
        c.drawCentredString(PAGE_W / 2, PAGE_H - 7.2 * mm, "%03d" % no_page)

        for row in range(ROWS_PAGE):
            if faites >= nb_cartes:
                break
            x0 = MARGIN_X
            y0 = MARGIN_BOT + (ROWS_PAGE - 1 - row) * (CARD_H + GUTTER_Y)
            nums = _gen_carte(rng)
            coul = (couleur_perso if (couleur and couleur_perso)
                    else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur else "#9A9A9A")
            _dessiner_carte(c, x0, y0, nums, coul, serie, titre_jeu, telephone,
                            style=style, evenement_id=evenement_id)
            serie += 1
            faites += 1

        c.showPage()
        no_page += 1

    c.save()
    buf.seek(0)
    return buf


if False:  # (ancien test)
    pdf = generer_pdf(nb_cartes=9, couleur=True,
                      nom_evenement="ASSOCIATION TE MANU", titre_jeu="Grand Loto",
                      telephone="89 22 23 05")
    with open("test_ohana90_12b.pdf", "wb") as f:
        f.write(pdf.read())
    print("OHANA 90 12 boules généré")


# ═══════════════════════════════════════════════════════════════════════════
# 🌼 01/12/2026 — NOUVEL HABIT : maquette de Maeva « ohana90_12boules_A4 »,
#    reprise TELLE QUELLE : 9 bandeaux par A4 portrait, traits de coupe en
#    pointillés. Chaque bandeau : cadre arrondi gris, en-tête (case du N° à
#    gauche, « OHANA 90 · 12 BOULES » en lettres espacées), puis 12 BOULES
#    (son dessin : boule + flèche dessus/dessous, posé en pochoir) avec un
#    numéro dans chacune.  ⭐ Bulle seulement sur le 2e numéro de chaque paire
#    (règle du OHANA 90 · 12 boules d'origine) : le 1er de la paire est sans bulle.
#    RÈGLE inchangée : 12 numéros triés, 2 par famille de quinze (1-15 … 76-90).
#    Même graine : la série N° 1 garde ses numéros.
#    Chiffres : Latin Modern (l'écriture du POL, demande du 01/12), NOIRS, 32 pt (le plus gros ; ~2 pt de blanc avec le rond).  Avant (DejaVu) :
#    à 30 pt (sa maquette) les nombres à 2 chiffres touchaient le rond.
#    Couleur : cadre, en-tête et boules dans la couleur du bandeau ; chiffres noirs.
# ═══════════════════════════════════════════════════════════════════════════
import base64 as _b64
import zlib as _zlib
from reportlab.pdfbase import pdfdoc as _pdfdoc

_BD_X = 17.00787
_BD_W, _BD_H = 561.2598, 85.22835
_BD_PAS = 88.6                            # resserré : de la place pour le n° de page au-dessus
_BD_NB = 9
_BD_Y0 = (PAGE_H + (_BD_NB - 1) * _BD_PAS - _BD_H) / 2.0   # bas du 1er bandeau (feuille centrée)
_ENTETE_Y = 65.38583
_CASE_N_X = 68.0315
_BOULE_PAS = 44.88189
_BOULE_X0 = 33.77953
_BOULE_Y = 32.69291
_BOULE_R = 20.40945
_DECO = (10.92065 - 33.77953, 2.087203, 45.71776, 61.21142)   # image, relative au centre de la boule
_T_NUM = 32.0   # 01/12 « bien grossir les chiffres » : le plus gros qui laisse ~2 pt de blanc avec le rond
_T_NU = 48.0   # 01/12 « grossi bien les chiffres hors bulle » : chiffres SANS bulle, le plus gros possible
_EPAIS_NUM = 0.0                          # Latin Modern est déjà bien noir : pas d'épaississement

# ⭐ 01/12 (Maeva : « utilise l'écriture du POL ») : chiffres Latin Modern, comme le POL
import os as _os_pol
try:
    if "PolChiffres" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("PolChiffres", _os_pol.path.join(
            _os_pol.path.dirname(_os_pol.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_POL = "PolChiffres"
except Exception:
    POLICE_POL = POLICE
_GRIS_DECO = colors.Color(35 / 255.0, 35 / 255.0, 35 / 255.0)
_GRIS_CADRE = colors.Color(0.45, 0.45, 0.45)
_GRIS_TXT = colors.Color(0.40, 0.40, 0.40)


class _Masque(_pdfdoc.PDFImageXObject):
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


def _deco(c):
    nom = "OHANA90_12B_BOULE"
    reg = c._doc.getXObjectName(nom)
    if not c._doc.idToObject.get(reg, None):
        from PIL import Image
        m = Image.open(io.BytesIO(_b64.b64decode(_DECO_PNG))).convert("1", dither=Image.NONE)
        obj = _Masque(nom)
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


def _bandeau_decor(c, x0, y0, teinte, en_couleur):
    c.saveState()
    c.translate(x0, y0)
    trait = teinte if en_couleur else _GRIS_CADRE
    c.setStrokeColor(trait)
    c.setLineWidth(0.5)
    c.roundRect(0, 0, _BD_W, _BD_H, 7.086614, stroke=1, fill=0)
    c.setLineWidth(0.3)
    c.line(0, _ENTETE_Y, _BD_W, _ENTETE_Y)
    c.line(_CASE_N_X, _ENTETE_Y, _CASE_N_X, _BD_H)
    dx, dy, dw, dh = _DECO
    for k in range(12):
        if k % 2 == 0:
            continue          # ⭐ 01/12 : comme le vrai OHANA 90 · 12 boules, la BULLE n'est que sur
                              #    le 2e numéro de chaque paire (13, 21, 45… sur le N° 1) ; le 1er est nu
        cx = _BOULE_X0 + k * _BOULE_PAS
        _poser_teinte(c, _DECO_PNG, teinte if en_couleur else _GRIS_DECO, cx + dx, dy, dw, dh)
        c.setFillColor(colors.white)
        c.setStrokeColor(teinte if en_couleur else colors.black)
        c.setLineWidth(0.35)
        c.circle(cx, _BOULE_Y, _BOULE_R, stroke=1, fill=1)
    c.restoreState()


def _bandeau_texte(c, x0, y0, nums, serie, titre_jeu="", telephone="", evenement_id=""):
    c.saveState()
    c.translate(x0, y0)
    c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 5.5)
    c.drawString(11.33858, 73.03937, "N° %06d" % serie)
    titre = "OHANA 90  ·  12 BOULES"
    if titre_jeu and "OHANA" not in titre_jeu.strip().upper():
        titre += "  —  " + titre_jeu.strip().upper()
    if telephone:
        titre += "  " + telephone.strip()
    taille = 9.0
    esp = 2.4
    while taille > 5 and (c.stringWidth(titre, "Helvetica", taille) + esp * len(titre)) > (_BD_W - _CASE_N_X - 30):
        taille -= 0.5; esp = max(0.8, esp - 0.2)
    larg = c.stringWidth(titre, "Helvetica", taille) + esp * (len(titre) - 1)
    t = c.beginText(_CASE_N_X + (_BD_W - _CASE_N_X - larg) / 2.0, 71.90551)
    t.setFont("Helvetica", taille); t.setCharSpace(esp); t.setFillColor(colors.black)
    t.textOut(titre); t.setCharSpace(0)
    c.drawText(t)
    # chiffres : objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    for k, val in enumerate(nums):
        s = str(val)
        cx = _BOULE_X0 + k * _BOULE_PAS
        t_ = _T_NU if k % 2 == 0 else _T_NUM     # sans bulle : plus gros
        w = c.stringWidth(s, POLICE_POL, t_)
        to = c.beginText(cx - w / 2.0, _BOULE_Y - 0.33 * t_)
        to.setFont(POLICE_POL, t_); to.setFillColor(colors.black)
        to.textOut(s); c.drawText(to)
    if _sec:
        try:
            _sec.cadre_micro(c, 0, 0, _BD_W, _BD_H, serie, retrait=0.6 * mm)
        except Exception:
            pass
        if evenement_id:
            try:
                _sec.carton_qr(c, _BD_W - 20.5, _ENTETE_Y + 1.2, 17.5, evenement_id, serie)
            except Exception:
                pass
    c.restoreState()


def generer_pdf(nb_cartes=9, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1, **_ig):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle("OHANA 90 - 12 BOULES")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    rng = random.Random(934000 + int(serie_start))
    serie = int(serie_start)
    try:
        no_page = max(1, int(page_start))
    except Exception:
        no_page = 1
    haut = _BD_Y0 + _BD_H
    faites = 0
    while faites < nb_cartes:
        c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 7)
        c.drawRightString(_BD_X + _BD_W, haut + 2.5, "%03d" % no_page)
        entete = "  ·  ".join(x for x in ((nom_evenement or "").strip(),
                                               (date_lieu or "").strip()) if x)
        if entete:
            c.setFillColor(colors.black); c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(PAGE_W / 2.0, haut + 2.5, entete)
        lot = []
        for i in range(_BD_NB):
            if faites >= nb_cartes:
                break
            nums = _gen_carte(rng)
            teinte = colors.HexColor(couleur_perso if (couleur and couleur_perso)
                                     else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur
                                     else "#232323")
            lot.append((_BD_Y0 - i * _BD_PAS, nums, teinte, serie))
            serie += 1
            faites += 1
        for y, nums, teinte, se in lot:          # d'abord le dessin…
            _bandeau_decor(c, _BD_X, y, teinte, bool(couleur))
        for y, nums, teinte, se in lot:          # …puis les textes et les chiffres
            _bandeau_texte(c, _BD_X, y, nums, se, titre_jeu, telephone, evenement_id)
        c.setStrokeColor(colors.Color(0.6, 0.6, 0.6)); c.setLineWidth(0.4); c.setDash(2, 2)
        for i in range(1, len(lot)):
            y = _BD_Y0 - i * _BD_PAS + _BD_H + (_BD_PAS - _BD_H) / 2.0
            c.line(0, y, PAGE_W, y)
        c.setDash()
        c.showPage()
        no_page += 1
    c.save()
    buf.seek(0)
    return buf


_DECO_PNG = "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"
