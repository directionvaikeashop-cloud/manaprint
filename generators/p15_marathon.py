# -*- coding: utf-8 -*-
"""
MANAPRINT — Générateur P15 MARATHON (format A4)
15 grilles BINGO par feuille A4 (3 colonnes × 5 rangées) — le légendaire
P15 des boutiques, fidèle au modèle historique de Maeva :
  bandeau B·I·N·G·O blanc lettré couleur (éco toner 28/07), grille 5×5 du bingo américain,
  B 1-15 · I 16-30 · N 31-45 · G 46-60 · O 61-75 (ordre LIBRE),
  la case CENTRALE est libre — élargie en SANCTUAIRE (croix centrale
  15 mm) pour loger ENTIÈREMENT le QR de vérification sans toucher
  aux chiffres (la case reste LIBRE quand il n'y a pas d'événement).
Pied fin : signature + N° de série. Tirage 1-75 complet.
Couleur turquoise du modèle (ou couleur_perso) / gris (N&B). 2 gammes ÉCO/PREMIUM.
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

TURQUOISE = "#00C2CC"      # le bandeau du modèle historique
# ⭐ 22/11 : en couleur, une couleur par grille — le même arc-en-ciel que le P12
ARC_EN_CIEL = ["#E53935", "#FB8C00", "#FDD835", "#43A047",
               "#00ACC1", "#5E35B1", "#8E24AA", "#D81B60",
               "#00897B", "#7CB342", "#F4511E", "#1E88E5"]
GRIS = colors.Color(0.42, 0.42, 0.42)
GRIS_CLAIR = colors.Color(0.80, 0.80, 0.80)
BRUN_COCO = colors.Color(0.45, 0.30, 0.18)
BRUN_FONCE = colors.Color(0.25, 0.15, 0.08)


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
_GRIS_ECO = colors.Color(0.35, 0.35, 0.35)
_POLICE_P15 = "Helvetica-Bold"
_GRIS_P15 = colors.Color(0.35, 0.35, 0.35)
# ⭐⭐ 11/09 (sceau Maeva) : L'ÉCRITURE LATIN MODERN ROMAN dans les deux
#    gammes, et le gris passe de 0,50/0,55 à 0,35.
#    ⚠️ MESURÉ À TAILLE ÉGALE : cette écriture consomme 61 % de moins que
#    l'ancienne grasse — c'est elle, la vraie économie de toner, bien plus
#    que la nuance de gris. Ne jamais la remplacer par une grasse « pour
#    que ça se voie » : on paierait trois fois plus d'encre pour rien.
#    ⚠️ LatinModern.ttf est rangé à côté de ce fichier (l'original est en
#    OTF, illisible par ReportLab). S'il manque, on garde l'ancienne.
import os as _osM
try:
    _pm.registerFont(_TF("LMROMAN", _osM.path.join(
        _osM.path.dirname(_osM.path.abspath(__file__)), "LatinModern.ttf")))
    _POLICE_ECO = "LMROMAN"
    _POLICE_P15 = "LMROMAN"
except Exception:
    pass

def _style_chiffres(style):
    """Retourne (police, gris) des chiffres selon la gamme choisie.
    ⚡ SPÉCIAL P15 (décision Maeva) : format dense, petits chiffres →
    l'écriture est GRASSE dans les DEUX gammes (le style historique du P15 !).
    L'ÉCO garde son gris plus clair pour économiser le toner."""
    if str(style).lower() in ("p15", "premium"):
        return _POLICE_P15, _GRIS_P15
    return _POLICE_P15, _GRIS_ECO
# ═════════════════════════════════════════════════════════════════════

PAGE_W, PAGE_H = A4
LETTRES = "BINGO"
COLONNES = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75)]

COLS_PAGE = 3
ROWS_PAGE = 5
MARGIN_X = 8 * mm
MARGIN_TOP = 9 * mm
MARGIN_BOT = 7 * mm
GUTTER_X = 3 * mm
GUTTER_Y = 2.6 * mm

CARD_W = (PAGE_W - 2 * MARGIN_X - (COLS_PAGE - 1) * GUTTER_X) / COLS_PAGE
CARD_H = (PAGE_H - MARGIN_TOP - MARGIN_BOT - (ROWS_PAGE - 1) * GUTTER_Y) / ROWS_PAGE
HDR_H = 4.2 * mm           # le bandeau B·I·N·G·O turquoise
PIED_H = 3.4 * mm          # signature + N° de série


def _gen_carte(rng):
    """Grille BINGO : 5 numéros distincts par colonne (4 au centre N),
    ordre LIBRE dans les colonnes — fidèle au modèle."""
    cols = []
    for ci, (pmin, pmax) in enumerate(COLONNES):
        n = 4 if ci == 2 else 5
        cols.append(rng.sample(range(pmin, pmax + 1), n))
    return cols


# ══ 🏃 LA RÈGLE MARATHON (règle d'or de Maeva, rétablie le 07/12) ═══════════════════════
# Comme sur le P6 MARATHON : un GROUPE de 3 grilles porte, ensemble, chaque quinzaine une
# seule fois — colonnes B · I · G · O : 3 grilles × 5 cases = 15 → 1-15 (16-30…) EXACTEMENT
# une fois chacun, aucun doublon ; colonne N (centre libre) : 3 × 4 = 12 des 15 numéros.
# Un seul 1, un seul 60… dans le groupe. L'ordre reste LIBRE dans les colonnes (modèle).
def _gen_bande(rng, n_grilles=3):
    cartes = [[None] * len(COLONNES) for _ in range(n_grilles)]
    for ci, (pmin, pmax) in enumerate(COLONNES):
        n = 4 if ci == 2 else 5
        sac = list(range(pmin, pmax + 1)); rng.shuffle(sac)
        while len(sac) < n_grilles * n:
            rab = list(range(pmin, pmax + 1)); rng.shuffle(rab); sac += rab
        for gi in range(n_grilles):
            cartes[gi][ci] = sac[gi * n:(gi + 1) * n]
    return cartes


def _dessiner_coco(c, cx, cy, r):
    """Le coco 🥥 traditionnel du P15 : rond brun et ses trois yeux."""
    c.saveState()
    c.setFillColor(BRUN_COCO); c.setStrokeColor(BRUN_FONCE); c.setLineWidth(0.5)
    c.circle(cx, cy, r, stroke=1, fill=1)
    c.setFillColor(BRUN_FONCE)
    for dx, dy in ((-0.32, 0.28), (0.32, 0.28), (0, -0.18)):
        c.circle(cx + dx * r, cy + dy * r, r * 0.13, stroke=0, fill=1)
    c.restoreState()


SANCTUAIRE = 16.4 * mm    # la case royale du QR : jamais un chiffre touché

# ⭐ 30/09 — GRILLE ENTIEREMENT REGULIERE (sceau Maeva) :
#    « il n'y a plus de grille [speciale au centre], je veux que tous les
#     colonnes soit de la meme taille ». La case centrale reste LIBRE (case
#     du bingo), mais elle a EXACTEMENT la taille des autres. Du coup les
#     chiffres ont tous la meme taille, et le QR se cale sur cette case
#     normale au lieu de l'ancienne case royale de 16 mm.
#    SANCTUAIRE n'est donc plus utilise pour la geometrie ; on le garde
#    defini au cas ou, mais la grille est reguliere.
# ⭐ TAILLE MESUREE SUR LA VRAIE POLICE (pas a l'estime) : dans une case
#    reguliere de 12,53 x 9,30 mm, a 30 pt le plus gros chiffre imprime
#    fait 9,99 x 7,28 mm, soit 1,27 mm de blanc de chaque cote et 1,01 mm
#    en haut et en bas. C'est le maximum confortable ; a 32 pt la hauteur
#    commence a serrer.
_TAILLE_CASES = 30.0


# ⭐ 22/11 (Maeva) : la nouvelle gamme COULEUR s'ouvre le 1er décembre 2026
#    (0 h, heure de Tahiti). Avant, la version couleur reste celle d'avant.
def _couleur_1er_dec():
    import datetime as _dtC
    m = _dtC.datetime.utcnow() - _dtC.timedelta(hours=10)
    return (m.year, m.month, m.day) >= (2026, 12, 1)

def _dessiner_carte(c, x0, y0, cols_nums, couleur_hex, serie, titre_jeu="", telephone="", style="eco", evenement_id=""):
    police_ch, gris_ch = _style_chiffres(style)
    col = colors.HexColor(couleur_hex)
    # Colonnes en croix : la colonne N (centre) élargie pour le sanctuaire
    _cw = CARD_W / 5                      # ⭐ 30/09 : toutes les colonnes egales
    LARGEURS = [_cw, _cw, _cw, _cw, _cw]
    X_COL = [x0 + sum(LARGEURS[:i]) for i in range(6)]

    # ⭐ 22/11 (Maeva : « le travail de couleur du P12, fais-le aussi pour le
    #    P15 ») : en couleur, le contour et les traits de la grille prennent la
    #    couleur de la carte, fins mais plus épais que le gris pour que la
    #    couleur se voie bien ; une couleur par grille, comme le P12.
    _en_couleur = couleur_hex.upper() != "#9A9A9A" and _couleur_1er_dec()
    _tr_grille = 0.75 if _en_couleur else 0.3
    # Bordure carte
    c.setStrokeColor(col); c.setLineWidth(2.1 if _en_couleur else 0.7)
    c.rect(x0, y0, CARD_W, CARD_H, stroke=1, fill=0)
    if _sec:  # cadre intérieur en microtexte (sécurité anti-photocopie)
        _sec.cadre_micro(c, x0, y0, CARD_W, CARD_H, serie, retrait=0.7 * mm)

    # Bandeau B·I·N·G·O en BLANC, lettres en couleur (économie de toner — décision Maeva 28/07)
    hdr_bas = y0 + CARD_H - HDR_H
    c.setFillColor(colors.white)
    c.setStrokeColor(col); c.setLineWidth(_tr_grille if _en_couleur else 0.5)
    c.rect(x0, hdr_bas, CARD_W, HDR_H, stroke=1, fill=1)
    c.setFillColor(col); c.setFont("Helvetica-Bold", 6.5)
    for i, lettre in enumerate(LETTRES):
        c.drawCentredString((X_COL[i] + X_COL[i + 1]) / 2, hdr_bas + 1.1 * mm, lettre)

    # Pied fin : signature + N° de série
    pied_haut = y0 + PIED_H
    c.setStrokeColor(col); c.setLineWidth(_tr_grille if _en_couleur else 0.35)
    c.line(x0, pied_haut, x0 + CARD_W, pied_haut)
    signature = "P15"
    if titre_jeu and "P15" not in titre_jeu.strip().upper():
        signature += " \u00b7 " + titre_jeu.strip()
    if telephone:
        signature += " \u00b7 " + telephone
    c.setFillColor(col); c.setFont(POLICE, 3.6)
    c.drawString(x0 + 1.4 * mm, y0 + 1.0 * mm, signature[:60])
    c.setFillColor(GRIS); c.setFont(POLICE, 4.6)
    c.drawRightString(x0 + CARD_W - 1.4 * mm, y0 + 0.9 * mm, "%06d" % serie)

    # La grille 5×5 en croix : rangée centrale rehaussée pour le sanctuaire
    z_top = hdr_bas
    z_bot = pied_haut
    _rh = (z_top - z_bot) / 5           # ⭐ 30/09 : toutes les rangees egales
    HAUTEURS = [_rh, _rh, _rh, _rh, _rh]
    Y_ROW = [z_top - sum(HAUTEURS[:i]) for i in range(6)]   # plafonds des rangées
    c.setStrokeColor(col); c.setLineWidth(_tr_grille)
    for i in range(1, 5):
        c.line(X_COL[i], z_bot, X_COL[i], z_top)
        c.line(x0, Y_ROW[i], x0 + CARD_W, Y_ROW[i])

    # Les 24 numéros — ordre libre (fidèle au modèle)
    # La 3e ligne (rangée royale du sanctuaire) porte des chiffres GROSSIS
    # ⭐ 30/09 (sceau Maeva : « que tous les colonnes soit de la meme taille ») :
    #    plus de rangee centrale grossie — TOUS les chiffres a la meme taille.
    taille = _TAILLE_CASES
    for ci, nums in enumerate(cols_nums):
        cx = (X_COL[ci] + X_COL[ci + 1]) / 2
        rangees = (0, 1, 3, 4) if ci == 2 else (0, 1, 2, 3, 4)
        for val, ri in zip(nums, rangees):
            cyc = (Y_ROW[ri] + Y_ROW[ri + 1]) / 2
            t = taille
            if _sec:  # chiffres "billet de banque" remplis de microtexte
                _sec.chiffre_micro(c, val, cx, cyc - t * 0.36, t, gris_ch, police_ch)
            else:
                c.setFillColor(gris_ch); c.setFont(police_ch, t)
                c.drawCentredString(cx, cyc - t * 0.36, str(val))

    # ⭐ 06/11 (sceau Maeva) : le N° de SÉRIE dans la case du milieu (vide),
    #    comme sur l'OHANA — discret, gris, centré.
    _ccx = (X_COL[2] + X_COL[3]) / 2
    _ccy = (Y_ROW[2] + Y_ROW[3]) / 2
    c.setFillColor(GRIS); c.setFont(POLICE, 6.0)
    c.drawCentredString(_ccx, _ccy + 0.6 * mm, "N°")
    c.drawCentredString(_ccx, _ccy - 2.0 * mm, "%06d" % serie)

    # ⭐ 30/09 (sceau Maeva : « pas de QR sur ces jeux ») : la case centrale
    #    reste LIBRE, point. Plus de QR : il demandait 12 mm pour rester
    #    scannable et ne tenait plus dans une case devenue reguliere. Le P15
    #    est un jeu de boutique, comme les tirages maison.


def generer_pdf(nb_cartes=15, serie_start=1, theme="", couleur=True,
                nom_evenement="", titre_jeu="", couleur_perso="", date_lieu="", telephone="",
                style="eco", evenement_id="", page_start=1, **_ig):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)

    nb_cartes = max(1, min(int(nb_cartes), 10000))
    par_page = COLS_PAGE * ROWS_PAGE
    nb_pages = (nb_cartes + par_page - 1) // par_page

    rng = random.Random(940300 + int(serie_start))
    serie = int(serie_start)
    # 📄 la page continue d'une rame à l'autre (sceau Maeva 12/08)
    no_page = max(1, int(page_start))
    faites = 0

    for _ in range(nb_pages):
        # en-tête de page
        if nom_evenement:
            c.setFillColor(colors.black); c.setFont(POLICE, 8)
            # ⭐⭐ 18/09 (sceau Maeva : « la personnalisation du haut, bien la
            #    rapprocher de la grille ») : LE NOM DESCEND CONTRE LA GRILLE.
            #    ⚠️ MESURÉ sur la feuille : il restait 11,1 pt de blanc entre le bas du
            #    nom et le haut du premier carton ; il n'en reste plus que 2, c'est
            #    le maximum sans mordre dessus. NE PAS DESCENDRE PLUS BAS.
            #    ⭐ Le NUMÉRO DE PAGE file à DROITE sur la même ligne : il était
            #      centré juste dessous, coincé entre le nom et la grille, et il
            #      chevauchait le texte. Sans personnalisation il reprend sa place
            #      centrale, exactement comme avant.
            c.drawCentredString(PAGE_W / 2, PAGE_H - 7.6 * mm, nom_evenement)
        c.setFillColor(GRIS_CLAIR); c.setFont(POLICE, 6)
        if nom_evenement:
            c.drawRightString(PAGE_W - 6 * mm, PAGE_H - 7.6 * mm, "%03d" % no_page)
        else:
            c.drawCentredString(PAGE_W / 2, PAGE_H - 6.6 * mm, "%03d" % no_page)

        _bandes = [_gen_bande(rng, COLS_PAGE) for _r in range(ROWS_PAGE)]   # 🏃 MARATHON : 1 rangée = 1 groupe
        for row in range(ROWS_PAGE):
            for col_i in range(COLS_PAGE):
                if faites >= nb_cartes:
                    break
                x0 = MARGIN_X + col_i * (CARD_W + GUTTER_X)
                y0 = MARGIN_BOT + (ROWS_PAGE - 1 - row) * (CARD_H + GUTTER_Y)
                cols_nums = _bandes[row][col_i]
                coul = (couleur_perso if (couleur and couleur_perso)
                        else (ARC_EN_CIEL[(serie - 1) % len(ARC_EN_CIEL)] if _couleur_1er_dec() else TURQUOISE)
                        if couleur else "#9A9A9A")
                _dessiner_carte(c, x0, y0, cols_nums, coul, serie, titre_jeu, telephone,
                                style=style, evenement_id=evenement_id)
                serie += 1
                faites += 1

        c.showPage()
        no_page += 1

    c.save()
    buf.seek(0)
    return buf


if __name__ == "__main__":
    pdf = generer_pdf(nb_cartes=15, couleur=True,
                      nom_evenement="ASSOCIATION TE MANU", titre_jeu="Grand Loto",
                      telephone="89 22 23 05")
    with open("test_p15.pdf", "wb") as f:
        f.write(pdf.read())
    print("P15 Marathon généré")
