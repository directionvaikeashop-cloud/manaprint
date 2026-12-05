# -*- coding: utf-8 -*-
"""
MANAPRINT — Générateur OHANA 90 · 24 BOULES (format A4)
6 bandeaux pleine largeur par feuille A4 (1 colonne × 6 rangées).
Chaque bandeau : série centrée en tête, puis DEUX LIGNES de 12 numéros
(24 boules !) — 2 par famille de quinze et par ligne, ordre LIBRE dans
chaque paire (fidèle au modèle), le 2e de chaque paire CERCLÉ (trait plein) :
  1-15 · 16-30 · 31-45 · 46-60 · 61-75 · 76-90
Les 4 numéros d'une même famille sont tous distincts sur la carte.
Signature « Ohana 90 pour 24 boules … » au pied (nom TOUJOURS visible).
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

ROWS_PAGE = 6
MARGIN_X = 8 * mm
MARGIN_TOP = 10 * mm
MARGIN_BOT = 8 * mm
GUTTER_Y = 2.8 * mm

CARD_W = PAGE_W - 2 * MARGIN_X
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE
HDR_H = 5 * mm
PIED_H = 3.6 * mm
ZONE_QR = 13 * mm        # bout droit du bandeau réservé au QR


def _gen_carte(rng):
    """2 lignes × 12 numéros : 4 distincts par famille (2 par ligne),
    ordre libre dans chaque paire (fidèle au modèle)."""
    l1, l2 = [], []
    for pmin, pmax in FAMILLES:
        quatre = rng.sample(range(pmin, pmax + 1), 4)
        p1, p2 = quatre[:2], quatre[2:]
        rng.shuffle(p1); rng.shuffle(p2)
        l1.extend(p1); l2.extend(p2)
    return l1, l2


def _dessiner_carte(c, x0, y0, nums, couleur_hex, serie, titre_jeu="", telephone="", style="eco", evenement_id=""):
    police_ch, gris_ch = _style_chiffres(style)
    col = colors.HexColor(couleur_hex)

    # Bordure bandeau
    c.setStrokeColor(col); c.setLineWidth(0.8)
    c.rect(x0, y0, CARD_W, CARD_H, stroke=1, fill=0)
    if _sec:  # cadre intérieur en microtexte (sécurité anti-photocopie)
        _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=0.8 * mm)

    # En-tête : la série centrée (fidèle au modèle)
    hdr_bas = y0 + CARD_H - HDR_H
    c.setStrokeColor(col); c.setLineWidth(0.4)
    c.line(x0, hdr_bas, x0 + CARD_W, hdr_bas)
    c.setFillColor(col); c.setFont(POLICE, 7)
    c.drawCentredString(x0 + CARD_W / 2, hdr_bas + 1.3 * mm, "%06d" % serie)

    # Pied : signature — le nom du jeu apparaît TOUJOURS (fidèle au modèle)
    signature = "Ohana 90 pour 24 boules"
    if titre_jeu and "OHANA" not in titre_jeu.strip().upper():
        signature = "Ohana 90 \u00b7 24 boules \u00b7 " + titre_jeu.strip() + ""
    if telephone:
        signature += " " + telephone
    c.setFillColor(GRIS_CLAIR); c.setFont(POLICE, 4.4)
    c.drawCentredString(x0 + CARD_W / 2, y0 + 1.2 * mm, signature[:80])

    # Les DEUX lignes de 12 numéros — le 2e de chaque paire cerclé (trait plein)
    l1, l2 = nums
    zw = CARD_W - ZONE_QR
    cell_w = zw / 12
    z_top = hdr_bas
    z_bot = y0 + PIED_H
    row_h = (z_top - z_bot) / 2
    taille = 30  # LE MAX de la ligne de 12 (Maeva)
    rayon = min(cell_w * 0.47, row_h * 0.44)
    for ri, ligne in enumerate((l1, l2)):
        cy = z_top - (ri + 0.5) * row_h
        for i, val in enumerate(ligne):
            cx = x0 + (i + 0.5) * cell_w
            if i % 2 == 1:  # le 2e de la paire : cercle plein (fidèle au modèle)
                c.setStrokeColor(GRIS_CLAIR); c.setLineWidth(0.55)
                c.circle(cx, cy, rayon, stroke=1, fill=0)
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
                           y0 + PIED_H + (CARD_H - HDR_H - PIED_H - _q) / 2, _q, evenement_id, serie)
        except Exception:
            pass


def _generer_ancien(nb_cartes=6, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)

    nb_cartes = max(1, min(int(nb_cartes), 10000))
    par_page = ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page

    rng = random.Random(934300 + int(serie_start))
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
    pdf = generer_pdf(nb_cartes=6, couleur=True,
                      nom_evenement="ASSOCIATION TE MANU", titre_jeu="Grand Loto",
                      telephone="89 22 23 05")
    with open("test_ohana90_24b.pdf", "wb") as f:
        f.write(pdf.read())
    print("OHANA 90 24 boules généré")

_ETROIT_TTF = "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"   # chiffres étroits (Liberation Sans Narrow, chiffres seuls, licence SIL OFL)
_ETOILE_PNG = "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"



# ═══════════════════════════════════════════════════════════════════════════
# ⭐ 01/12/2026 — NOUVEL HABIT « ÉTOILES » : maquette de Maeva
#    (« ohana90_etoiles_pol2_24_A4 »), reprise TELLE QUELLE : 6 bandeaux par A4
#    portrait, traits de coupe en pointillés. Chaque bandeau : cadre arrondi gris,
#    en-tête (case du N° à gauche, « OHANA 90 · 24 BOULES » en lettres espacées),
#    puis DEUX LIGNES de 12 numéros : le 1er de chaque paire en chiffres du POL,
#    le 2e dans une ÉTOILE (son dessin, posé en pochoir), en chiffres étroits.
#    RÈGLE inchangée : 4 numéros distincts par famille de quinze (2 par ligne),
#    ordre libre dans la paire.  Même graine : la série N° 1 garde ses numéros.
#    Chiffres NOIRS, grossis au maximum sans toucher l'étoile ni le cadre.
#    Couleur : cadre, en-tête et étoiles dans la couleur du bandeau ; chiffres noirs.
# ═══════════════════════════════════════════════════════════════════════════
import base64 as _b64
import zlib as _zlib
import os as _os_e
from reportlab.pdfbase import pdfdoc as _pdfdoc

try:
    if "PolChiffres" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("PolChiffres", _os_e.path.join(
            _os_e.path.dirname(_os_e.path.abspath(__file__)), "LatinModern.ttf")))
    POLICE_POL = "PolChiffres"
except Exception:
    POLICE_POL = "Helvetica"
try:
    if "EtoileChiffres" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("EtoileChiffres", io.BytesIO(_b64.b64decode(_ETROIT_TTF))))
    POLICE_ETOILE = "EtoileChiffres"
except Exception:
    POLICE_ETOILE = POLICE_POL

_BD_X = 17.00787
_BD_W, _BD_H = 561.2598, 132.378
_BD_PAS = 133.4                           # resserré : de la place pour le n° de page au-dessus
_BD_NB = 6
_BD_Y0 = (PAGE_H + (_BD_NB - 1) * _BD_PAS - _BD_H) / 2.0
_ENTETE_Y = 115.937
_CASE_N_X = 68.0315
_PAS = 89.76378                           # d'une paire à la suivante
_ET_X0, _ET_W, _ET_H = 50.53076, 56.12598, 54.47904
_ET_Y = (62.27951, 4.311006)              # bas des étoiles, ligne 1 / ligne 2
_NU_CX0 = 33.80                           # centre du 1er numéro sans étoile
_T_NU = 42.0                              # chiffres sans étoile (POL) : le plus gros (~2 pt de blanc)
_T_ET = 28.0                              # chiffres dans l'étoile (étroits) : le plus gros (~2 pt de blanc)
_ET_DY = 21.0                             # centre du chiffre dans l'étoile (depuis le bas de l'étoile)
_NU_DY = 17.0                             # centre du chiffre sans étoile (depuis le bas de l'étoile)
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


def _etoile(c):
    nom = "OHANA90_24B_ETOILE"
    reg = c._doc.getXObjectName(nom)
    if not c._doc.idToObject.get(reg, None):
        from PIL import Image
        m = Image.open(io.BytesIO(_b64.b64decode(_ETOILE_PNG))).convert("1", dither=Image.NONE)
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
    c.setStrokeColor(teinte if en_couleur else _GRIS_CADRE)
    c.setLineWidth(0.5)
    c.roundRect(0, 0, _BD_W, _BD_H, 7.086614, stroke=1, fill=0)
    for ey in _ET_Y:
        for j in range(6):
            _poser_teinte(c, _ETOILE_PNG, teinte if en_couleur else _GRIS_DECO,
                          _ET_X0 + j * _PAS, ey, _ET_W, _ET_H)
    c.setLineWidth(0.3)               # (après les étoiles : leur fond blanc ne couvre pas l'en-tête)
    c.line(0, _ENTETE_Y, _BD_W, _ENTETE_Y)
    c.line(_CASE_N_X, _ENTETE_Y, _CASE_N_X, _BD_H)
    c.restoreState()


def _chiffre(c, s, cx, cy, police, taille):
    # objet texte (pas drawString : app.py recale les nombres posés « près du bord »)
    w = c.stringWidth(s, police, taille)
    haut = 0.666 if police == POLICE_POL else 0.716      # hauteur des chiffres (en corps)
    to = c.beginText(cx - w / 2.0, cy - haut * taille / 2.0)
    to.setFont(police, taille); to.setFillColor(colors.black)
    to.textOut(s); c.drawText(to)


def _bandeau_texte(c, x0, y0, lignes, serie, titre_jeu="", telephone="", evenement_id=""):
    c.saveState()
    c.translate(x0, y0)
    c.setFillColor(_GRIS_TXT); c.setFont("Helvetica", 5.5)
    c.drawString(11.33858, 121.8898, "N° %06d" % serie)
    titre = "OHANA 90  ·  24 BOULES"
    if titre_jeu and "OHANA" not in titre_jeu.strip().upper():
        titre += "  —  " + titre_jeu.strip().upper()
    if telephone:
        titre += "  " + telephone.strip()
    taille, esp = 9.0, 2.4
    while taille > 5 and (c.stringWidth(titre, "Helvetica", taille) + esp * len(titre)) > (_BD_W - _CASE_N_X - 30):
        taille -= 0.5; esp = max(0.8, esp - 0.2)
    larg = c.stringWidth(titre, "Helvetica", taille) + esp * (len(titre) - 1)
    t = c.beginText(_CASE_N_X + (_BD_W - _CASE_N_X - larg) / 2.0, 120.7559)
    t.setFont("Helvetica", taille); t.setCharSpace(esp); t.setFillColor(colors.black)
    t.textOut(titre); t.setCharSpace(0)
    c.drawText(t)
    for li, nums in enumerate(lignes):
        ey = _ET_Y[li]
        for j in range(6):
            a, b = nums[2 * j], nums[2 * j + 1]
            _chiffre(c, str(a), _NU_CX0 + j * _PAS, ey + _NU_DY, POLICE_POL, _T_NU)
            _chiffre(c, str(b), _ET_X0 + j * _PAS + _ET_W / 2.0, ey + _ET_DY, POLICE_ETOILE, _T_ET)
    if _sec:
        try:
            _sec.cadre_micro(c, 0, 0, _BD_W, _BD_H, serie, retrait=0.6 * mm)
        except Exception:
            pass
        if evenement_id:
            try:
                _sec.carton_qr(c, _BD_W - 16.5, _ENTETE_Y + 0.6, 15.0, evenement_id, serie)
            except Exception:
                pass
    c.restoreState()


def generer_pdf(nb_cartes=6, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1, **_ig):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle("OHANA 90 - 24 BOULES")
    nb_cartes = max(1, min(int(nb_cartes), 20000))
    rng = random.Random(934300 + int(serie_start))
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
            lignes = _gen_carte(rng)
            teinte = colors.HexColor(couleur_perso if (couleur and couleur_perso)
                                     else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur
                                     else "#232323")
            lot.append((_BD_Y0 - i * _BD_PAS, lignes, teinte, serie))
            serie += 1
            faites += 1
        for y, lignes, teinte, se in lot:
            _bandeau_decor(c, _BD_X, y, teinte, bool(couleur))
        for y, lignes, teinte, se in lot:
            _bandeau_texte(c, _BD_X, y, lignes, se, titre_jeu, telephone, evenement_id)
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
