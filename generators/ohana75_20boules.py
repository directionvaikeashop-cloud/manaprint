"""
MANAPRINT — Générateur OHANA 75 · 20 BOULES (format A4)
5 bandes pleine largeur par feuille.
Chaque bande : 20 numéros en 2 rangées de 5 PAIRES — dans chaque quinzaine
(1-15 / 16-30 / 31-45 / 46-60 / 61-75) : un GRAND numéro + un numéro dans
un ROND POINTILLÉ, triés du plus petit au plus grand.
N° de série encadré à gauche. QR de sécurité dans la zone droite réservée.
Couleur arc-en-ciel (ou couleur_perso) / N&B. Gammes ÉCO / PREMIUM.
"""
import io
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm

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


RAINBOW = [
    "#E53935", "#FB8C00", "#F9A825", "#43A047", "#1E88E5",
    "#8E24AA", "#D81B60", "#00ACC1", "#6D4C41", "#546E7A",
]
NOIR = colors.Color(0, 0, 0)
GRIS40 = colors.Color(0.60, 0.60, 0.60)
GREY = colors.Color(0.42, 0.42, 0.42)

# ══ L'ÉCRITURE DES CHIFFRES (sceau Maeva 18/09) ══════════════════════
# ⭐⭐ MÊME TRAVAIL QUE SUR LE OHANA 75 · 2 SÉRIES ET SES FRÈRES :
#    LATIN MODERN ROMAN, la serif fine et contrastée choisie par Maeva —
#    déliés minces, terminaisons rondes. Elle remplace DejaVu ExtraLight
#    (éco) ET Helvetica-Bold (premium) : mesuré à taille égale, Latin
#    Modern consomme 61 % de toner en moins que le gras DejaVu condensé.
# ⭐ GRIS 0,35 : mesuré, c'est 20 % de toner en moins que le noir franc,
#    et les chiffres restent noirs à l'œil. Au-delà (0,45 · 0,55) ça
#    commence à se voir sur le papier ordinaire.
# ⚠️ Le fichier LatinModern.ttf est rangé À CÔTÉ de ce générateur (la
#    version d'origine est en OTF, que ReportLab ne sait pas lire). S'il
#    manque, on retombe sur l'ancienne écriture sans planter.
# ⚠️ LE MICROTEXTE RESTE EN POSTE : il CREUSE les chiffres, donc il
#    consomme MOINS d'encre qu'un chiffre plein (2,87 % contre 3,49 %).
import os as _osL
from reportlab.pdfbase import pdfmetrics as _pm
from reportlab.pdfbase.ttfonts import TTFont as _TF
_POLICE_ECO = "Helvetica"
try:
    _pm.registerFont(_TF("DJLECO", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"))
    _POLICE_ECO = "DJLECO"
except Exception:
    pass
try:
    _pm.registerFont(_TF("LMROMAN", _osL.path.join(
        _osL.path.dirname(_osL.path.abspath(__file__)), "LatinModern.ttf")))
    _POLICE_ECO = "LMROMAN"
except Exception:
    pass
_GRIS_ECO = colors.Color(0.26, 0.26, 0.26)
# ⭐⭐ 23/09 (sceau Maeva : « renforce le gras, on ne change pas
#    l'écriture ») : LE TRAIT DU CHIFFRE S'ÉPAISSIT, LA POLICE NE BOUGE PAS.
#    Latin Modern reste Latin Modern ; c'est le CONTOUR du chiffre qui
#    passe de 0,010 à 0,026 de sa taille. Le trait étant centré sur le
#    dessin de la lettre, il l'épaissit des deux côtés : on obtient un
#    gras sans changer d'écriture. Le gris passe de 0,35 à 0,26 en même
#    temps, sinon le trait plus large reste pâle.
#    ⚠⚠ ÇA COÛTE DU TONER : environ DEUX FOIS PLUS d'encre sur les
#    chiffres qu'avant (mesuré à 600 dpi). C'est le prix du gras.
#    Pour revenir en arrière ou aller plus loin, UNE SEULE VALEUR à
#    changer ici, et la même dans les cinq jeux OHANA 75 :
#       0,010 + gris 0,35 = l'ancien   ·  0,018 + 0,30 = un cran
#       0,026 + gris 0,26 = ACTUEL     ·  0,034 + 0,22 = très gras
#       0,044 + gris 0,18 = au maximum
#    ⚠ NE PAS remplacer par une police grasse : Maeva a explicitement
#      demandé de GARDER l'écriture.
_GRAS_TRAIT = 0.026
_T_GRAND = 35.0
_T_CERCLE = 30.0
_R_ROND = 7.9
_POLICE_P15 = _POLICE_ECO
_GRIS_P15 = colors.Color(0.14, 0.14, 0.14)   # objet distinct : sert à reconnaître la gamme

def _chiffre_plein(c, texte, x_centre, y_bas, taille, couleur, police, epaisseur=None):
    """Chiffre PLEIN (gras) — rendu identique au mode rapide, jamais de microtexte."""
    from reportlab.pdfbase.pdfmetrics import stringWidth as _sw
    c.saveState()
    c.setFillColor(couleur); c.setFont(police, taille)
    if epaisseur:
        t = c.beginText(0, 0); t.setFont(police, taille); t.setTextRenderMode(2)
        c.setStrokeColor(couleur); c.setLineWidth(max(0.2, taille * float(epaisseur)))
        t.setTextOrigin(x_centre - _sw(str(texte), police, taille) / 2.0, y_bas)
        t.textOut(str(texte)); c.drawText(t)
    else:
        c.drawCentredString(x_centre, y_bas, str(texte))
    c.restoreState()


def _style_chiffres(style):
    """Retourne (police, gris) des chiffres selon la gamme choisie."""
    if str(style).lower() in ("p15", "premium"):
        return _POLICE_P15, _GRIS_P15
    return _POLICE_ECO, _GRIS_ECO
# ═════════════════════════════════════════════════════════════════════


PAGE_W, PAGE_H = A4
ROWS_PAGE = 5
MARGIN_X = 6 * mm
MARGIN_TOP = 10 * mm
MARGIN_BOT = 8 * mm
GUTTER_Y = 3 * mm

CARD_W = PAGE_W - 2 * MARGIN_X
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE

HDR_H = 6 * mm
# ⭐⭐ 26/09 (sceau Maeva : « on va bien grossir les chiffres ») ═══════
#    LA PLACE DU QR N'EST RÉSERVÉE QUE S'IL Y A UN QR — même correction
#    que sur le 10 boules. 22 mm étaient gardés à droite sur TOUS les
#    cartons alors que le QR n'est dessiné que si la commande porte un
#    évènement. Sans QR, la ligne prend maintenant 188 mm au lieu de 172.
#    ⚠️ Tailles MESURÉES à 600 dpi, chaque valeur de chaque plage
#    imprimée dans sa case, pixels de contact comptés :
#       grand 44 · rond 9,0 mm  ->  0 contact
#       grand 48 · rond 9,4 mm  ->  0 contact     ← INSTALLÉ
#       grand 52 · rond 9,8 mm  ->  0 contact (mais les deux rangées
#                                   commencent à se serrer à l'œil)
#    Le grand chiffre passe donc de 35 à 48 pt (+37 %) et le chiffre
#    cerclé de 30 à 39 pt (+30 %).
#    AVEC un QR, tout reste exactement comme avant.
#            marge gauche · réserve droite · grand · rayon du rond · cerclé
_SANS_QR = (4.0, 6.0, 48.0, 9.4, None)     # None = la taille se calcule sur le rond
_AVEC_QR = (4.0, 22.0, 35.0, 7.9, 30.0)    # l'ancien calibre, à l'identique


def _taille_cercle(r_mm):
    """Le chiffre cerclé s'adapte au rond, jamais l'inverse : on descend
    jusqu'à ce que la diagonale du « 88 », trait de gras compris, tienne."""
    R = r_mm * mm
    t = 44.0
    while t > 10:
        l = _pm.stringWidth("88", _POLICE_ECO, t) + t * _GRAS_TRAIT
        if ((l / 2) ** 2 + ((t * 0.72) / 2) ** 2) ** 0.5 <= R * 0.92:
            break
        t -= 0.25
    return t


ZONE_QR_MM = 22.0
ZONE_QR = ZONE_QR_MM * mm  # zone droite réservée : la maison du QR
_GAUCHE_MM = 4.0

QUINZAINES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]


# 💰 MYSTÈRE-MONTANTS (sceau Maeva 30/07) : 2 PAIRES condamnées par carton
# deviennent des RECTANGLES au montant — imprimé, il ne promet RIEN : c'est
# une boule tirée en public ; règle de salle + juriste gouvernent le bonus.
import hmac as _hmac
import hashlib as _hashlib
MONTANTS = [100, 400, 600, 700, 800, 900, 2000, 3000, 4000, 5000, 6000, 7000,
            8000, 9000, 100000, 500000, 1000000, 2000000, 3000000]


def _mystere_carte(serie, nb_paires):
    """(les QUATRE paires condamnées, leurs QUATRE montants — sceau Maeva 30/07)."""
    h = _hmac.new(b"MONTANT-2KEA", ("OHMONT:%d" % serie).encode(), _hashlib.sha256)
    rm = random.Random(h.digest())
    return sorted(rm.sample(range(nb_paires), 4)), rm.sample(MONTANTS, 4)


def _texte_montant(n):
    return "{:,}".format(n).replace(",", " ")   # espace simple : Helvetica la connaît


def _montant_rectangle(c, cx, cy, w, h, montant, col, gris_ch):
    """Le RECTANGLE élégant qui accueille le montant de la paire condamnée."""
    c.setStrokeColor(col); c.setLineWidth(1.2)
    c.roundRect(cx - w / 2, cy - h / 2, w, h, 1.6 * mm, stroke=1, fill=0)
    mtxt = _texte_montant(montant)
    t = 15.0
    while t > 6 and _pm.stringWidth(mtxt, "Helvetica-Bold", t) > w - 3.2 * mm:
        t -= 0.5
    c.setFillColor(gris_ch); c.setFont("Helvetica-Bold", t)
    c.drawCentredString(cx, cy + 0.6 * mm, mtxt)
    c.setFont("Helvetica-Bold", 4.4)
    c.drawCentredString(cx, cy - 3.4 * mm, "FRANCS")
    c.setFillColor(col); c.setFont("Helvetica", 3.6)
    c.drawCentredString(cx, cy - h / 2 + 1.1 * mm, "MONTANT DE SALLE")


def _gen_carte():
    """2 rangées × 5 paires triées (grand, cerclé) — SANS DOUBLON sur le carton :
    4 numéros DISTINCTS par quinzaine, 2 en haut et 2 en bas (règle marathon)."""
    haut, bas = [], []
    for lo, hi in QUINZAINES:
        quatre = random.sample(range(lo, hi + 1), 4)
        a, b = sorted(quatre[:2])
        c2, d = sorted(quatre[2:])
        haut += [a, b]
        bas += [c2, d]
    return [haut, bas]


def _dessiner_carte(c, x0, y0, rangs, couleur_hex, serie, encre,
                    telephone="", titre_jeu="", style="eco", evenement_id="", idx_img=(-1, -1), myst_pos=None, myst_mnt=None):
    police_ch, gris_ch = _style_chiffres(style)
    col = colors.HexColor(couleur_hex)

    # Bordure
    c.setStrokeColor(col)
    c.setLineWidth(0.9)
    c.roundRect(x0, y0, CARD_W, CARD_H, 1.4 * mm, stroke=1, fill=0)
    if _sec:
        _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=0.9 * mm)

    # En-tête : série encadrée à gauche + titre centré
    hdr_y = y0 + CARD_H - HDR_H
    c.setStrokeColor(col); c.setLineWidth(0.4)
    c.line(x0, hdr_y, x0 + CARD_W, hdr_y)
    c.rect(x0 + 2 * mm, hdr_y + 0.8 * mm, 16 * mm, HDR_H - 1.6 * mm, stroke=1, fill=0)
    c.setFillColor(GREY); c.setFont("Helvetica", 6)
    c.drawCentredString(x0 + 10 * mm, hdr_y + 2.2 * mm, f"{serie:06d}")
    # Le nom du jeu apparaît TOUJOURS, même avec un titre client
    if titre_jeu and titre_jeu.strip():
        if "OHANA" in titre_jeu.strip().upper():
            titre = titre_jeu.strip()
        else:
            titre = "OHANA 75 \u00b7 20 boules  \u2014  " + titre_jeu.strip()
    else:
        titre = "Le jeu OHANA 75 pour 20 boules"
    if telephone:
        titre += f" {telephone}"
    titre = titre[:60]
    c.setFillColor(col); c.setFont("Helvetica", 6)
    c.drawCentredString(x0 + CARD_W / 2, hdr_y + 2.2 * mm, titre)

    # Les 2 rangées de 10 numéros (grand / cerclé alternés)
    _g, _z, _tgd, _rr, _tc = _AVEC_QR if (_sec and evenement_id) else _SANS_QR
    gauche = x0 + _g * mm
    droite = x0 + CARD_W - _z * mm
    pas = (droite - gauche) / 10.0
    zone_h = hdr_y - y0
    t_grand, t_cercle = _tgd, (_tc if _tc is not None else _taille_cercle(_rr))

    for ri, rang in enumerate(rangs):
        cy = y0 + zone_h * (0.66 if ri == 0 else 0.18)
        for i, n in enumerate(rang):
            cx = gauche + (i + 0.5) * pas
            k = ri * 5 + i // 2
            if myst_pos is not None and k in myst_pos:   # 💰 paire condamnée
                if i % 2 == 0:   # le rectangle, CENTRÉ sur la paire
                    _montant_rectangle(c, gauche + (i + 1) * pas, cy + t_grand * 0.36,
                                       24 * mm, 15 * mm, myst_mnt[myst_pos.index(k)], col, gris_ch)
                continue
            if _smor and (ri, i) == idx_img:  # SMORFIA : le chiffre devient l'image
                if i % 2 == 0:
                    _smor.poser_numero_image(c, n, cx, cy + t_grand * 0.36, 14, 11, gris_ch)
                else:
                    cyc = cy + (t_grand - t_cercle) * 0.35
                    c.setStrokeColor(col); c.setLineWidth(0.5)
                    c.setDash(1.4, 1.6)
                    c.circle(cx, cyc + t_cercle * 0.36, _rr * mm, stroke=1, fill=0)
                    c.setDash()
                    _smor.poser_numero_image(c, n, cx, cyc + t_cercle * 0.36, 11, 9, gris_ch)
                continue
            if i % 2 == 0:
                # GRAND numéro
                _chiffre_plein(c, n, cx, cy, t_grand, gris_ch, police_ch, _GRAS_TRAIT)
            else:
                # numéro dans un ROND POINTILLÉ — aligné sur les grands numéros
                cyc = cy + (t_grand - t_cercle) * 0.35   # même centre optique que les grands
                c.setStrokeColor(col); c.setLineWidth(0.5)
                c.setDash(1.4, 1.6)
                c.circle(cx, cyc + t_cercle * 0.36, _rr * mm, stroke=1, fill=0)
                c.setDash()
                _chiffre_plein(c, n, cx, cyc, t_cercle, gris_ch, police_ch, _GRAS_TRAIT)

    # 🎯 QR dans la zone droite réservée
    if _sec and evenement_id:
        try:
            _q = 13.0 * mm
            _xq = x0 + CARD_W - _q - 3.5 * mm
            _yq = y0 + (CARD_H - HDR_H - _q - 3.6 * mm) / 2 + 3.6 * mm
            _sec.carton_qr(c, _xq, _yq, _q, evenement_id, serie)
        except Exception:
            pass


def generer_pdf(nb_cartes=5, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", smorfia=False, mystere=False, page_start=1):
    # ⭐ 01/12 (Maeva, commande SARL MAGASIN YIP) : « pour le OHANA 75 20 boules mets la
    #    personnalisation comme le OHANA 75 10 boules … à chaque personnalisation c'est automatique »
    #    -> le nom personnalisé s'écrit sur CHAQUE bande (« OHANA 75 · 20 boules — NOM »),
    #       et plus en tête de page.
    if nom_evenement and nom_evenement.strip() and not (titre_jeu and titre_jeu.strip()):
        titre_jeu = nom_evenement.strip()
        nom_evenement = ""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)

    nb_cartes = max(1, min(int(nb_cartes), 10000))
    par_page = ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page

    serie = serie_start
    # 📄 la page continue d'une rame à l'autre (sceau Maeva 12/08)
    no_page = max(1, int(page_start))
    encre = NOIR if couleur else GRIS40

    for _ in range(nb_pages):
        if nom_evenement:
            c.setFillColor(NOIR); c.setFont("Helvetica-Bold", 11)
            c.drawCentredString(PAGE_W / 2, PAGE_H - 5 * mm, nom_evenement)
        c.setFillColor(GREY); c.setFont("Helvetica", 7)
        c.drawCentredString(PAGE_W / 2, PAGE_H - 7 * mm if not nom_evenement else PAGE_H - 8.5 * mm,
                            f"{no_page}")

        for row in range(ROWS_PAGE):
            x0 = MARGIN_X
            y0 = MARGIN_BOT + (ROWS_PAGE - 1 - row) * (CARD_H + GUTTER_Y)
            rangs = _gen_carte()
            idx_img = (-1, -1)
            if _smor and smorfia:  # SMORFIA : un numéro du panthéon prend sa place
                try:
                    ns = _smor.numero_pour_serie(serie, [n for n in _smor.ANNONCES if n <= 75])
                    q = next(j for j, (lo, hi) in enumerate(QUINZAINES) if lo <= ns <= hi)
                    quatre = rangs[0][2 * q:2 * q + 2] + rangs[1][2 * q:2 * q + 2]
                    if ns in quatre:
                        p = quatre.index(ns)
                        idx_img = (0, 2 * q + p) if p < 2 else (1, 2 * q + p - 2)
                    else:
                        r = 0 if _smor.choix_hote(serie, 4) < 2 else 1
                        paire = rangs[r][2 * q:2 * q + 2]
                        autre = paire[0] if paire[0] != ns else paire[1]
                        npaire = sorted([ns, autre])
                        rangs[r][2 * q], rangs[r][2 * q + 1] = npaire
                        idx_img = (r, 2 * q + npaire.index(ns))
                except Exception:
                    idx_img = (-1, -1)
            mp, mv = (None, None)
            if mystere:   # 💰 les 4 paires condamnées et leurs montants
                mp, mv = _mystere_carte(serie, 10)
            coul = (couleur_perso if (couleur and couleur_perso)
                    else RAINBOW[(serie - 1) % len(RAINBOW)] if couleur
                    else "#999999")
            _dessiner_carte(c, x0, y0, rangs, coul, serie, encre,
                            telephone, titre_jeu, style=style, evenement_id=evenement_id, idx_img=idx_img, myst_pos=mp, myst_mnt=mv)
            serie += 1

        if _smor and smorfia:
            try:
                _smor.credit_pied(c, PAGE_W)
            except Exception:
                pass
        c.showPage()
        no_page += 1

    c.save()
    buf.seek(0)
    return buf


def generer_pdf_mystere(**kw):
    """💰 OHANA 75 · 20 boules MYSTÈRE — 2 rectangles à MONTANTS remplacent 2 paires."""
    kw["mystere"] = True
    return generer_pdf(**kw)


def generer_pdf_smorfia(**kw):
    """OHANA 75 · 20 boules SMORFIA — le jumeau du jeu normal, l'image en plus."""
    kw["smorfia"] = True
    return generer_pdf(**kw)


if __name__ == "__main__":
    pdf = generer_pdf(nb_cartes=5, couleur=True, telephone="89 22 23 05")
    with open("test_ohana20b.pdf", "wb") as f:
        f.write(pdf.read())
    print("OHANA 75 20 boules g\u00e9n\u00e9r\u00e9")
