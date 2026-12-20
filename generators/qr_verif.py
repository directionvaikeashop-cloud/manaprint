# -*- coding: utf-8 -*-
"""
MANAPRINT — Module QR DE VÉRIFICATION (anti-duplication, authenticité, traçabilité)
====================================================================================
Chaque carton reçoit un QR code unique lié à un événement + son N° de série, plus
un CODE COURT à 6 caractères (lisible à l'œil, pour vérification manuelle).

Le code est un hash SHA-256 tronqué d'un secret + événement + série : un fraudeur
ne peut PAS le deviner ni le recalculer sans le secret. Une photocopie duplique
l'image du QR, mais au scan la plateforme répond DÉJÀ RÉCLAMÉ / INCONNU.

Anti-panne : si ce module est absent, les cartons sortent normalement sans QR.
Le secret DOIT venir d'une variable d'environnement en production (MANAPRINT_QR_SECRET).
"""
import os
import hashlib

from reportlab.lib.units import mm
from reportlab.lib import colors

try:
    from reportlab.graphics.barcode import qr
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics import renderPDF
    _QR_OK = True
except Exception:
    _QR_OK = False

# Secret de signature — À DÉFINIR en production via variable d'environnement.
_SECRET = os.environ.get("MANAPRINT_QR_SECRET", "TUKEA-2KEA-MANAPRINT-DEFAUT")

# Base publique des liens de vérification (ajustable via env).
_BASE_URL = os.environ.get("MANAPRINT_BASE_URL", "https://manaprint.app")

# Alphabet lisible : sans 0/O ni 1/I pour éviter les confusions à l'œil.
_TABLE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


# 🎨 COULEUR OFFICIELLE du carton — calculée avec le SECRET (infalsifiable).
# Imprimée en noir & blanc sous le QR, et affichée EN COULEUR au scan.
_PALETTE = [
    ("ROUGE",  "#dc2626"),
    ("BLEU",   "#2563eb"),
    ("VERT",   "#16a34a"),
    ("JAUNE",  "#ca8a04"),
    ("VIOLET", "#9333ea"),
    ("ORANGE", "#ea580c"),
]

_CACHE_COULEUR_EV = {}

def _couleur_choisie(evenement_id):
    """🎨 Couleur choisie par le client pour tout l'événement (sinon None)."""
    if not evenement_id:
        return None
    if evenement_id in _CACHE_COULEUR_EV:
        return _CACHE_COULEUR_EV[evenement_id]
    val = None
    try:
        import database as _dbm
        ev = _dbm.get_evenement(evenement_id) or {}
        nom = (ev.get("couleur_qr") or "").strip().upper()
        for n, hexa in _PALETTE:
            if n == nom:
                val = (n, hexa)
                break
    except Exception:
        val = None
    _CACHE_COULEUR_EV[evenement_id] = val
    return val


def couleur_carton(evenement_id, serie):
    """(nom, code_hexa) de la couleur officielle d'un carton.
    Si le client a CHOISI une couleur pour l'événement : tous les cartons la
    portent. Sinon : loterie dérivée du secret (imprévisible, infalsifiable)."""
    choisie = _couleur_choisie(evenement_id)
    if choisie:
        return choisie
    base = "%s|COULEUR|%s|%s" % (_SECRET, evenement_id or "GEN", serie)
    h = hashlib.sha256(base.encode("utf-8")).hexdigest()
    return _PALETTE[int(h[:8], 16) % len(_PALETTE)]


def code_verif(evenement_id, serie):
    """Code court unique et infalsifiable (6 caractères) pour un carton."""
    base = "%s|%s|%s" % (_SECRET, evenement_id or "GEN", serie)
    h = hashlib.sha256(base.encode("utf-8")).hexdigest().upper()
    n = int(h[:12], 16)
    code = ""
    for _ in range(6):
        code += _TABLE[n % len(_TABLE)]
        n //= len(_TABLE)
    return code


def url_verif(evenement_id, serie):
    """URL complète encodée dans le QR."""
    return "%s/v/%s/%06d/%s" % (_BASE_URL, evenement_id or "GEN", int(serie), code_verif(evenement_id, serie))


def verifier(evenement_id, serie, code):
    """Contrôle qu'un code correspond bien à l'événement + série (côté serveur)."""
    return str(code).upper() == code_verif(evenement_id, serie)



def _poser_qr_image(c, data, x, y, taille):
    """🖨️ Pose le QR sous forme d'IMAGE — une seule forme au lieu de
    centaines de rectangles.

    C'est ce qui a rendu les tirages fluides le 07/08 : le processeur de
    l'imprimante n'a plus qu'un bloc à poser au lieu de dessiner chaque
    module un par un. Le QR reste NET : chaque module devient un carré
    de pixels plein, sans lissage, et l'image est assez fine pour que
    l'impression laser ne perde rien.

    Renvoie True si l'image a pu être posée, False sinon (on retombe
    alors sur l'ancien dessin, pour ne jamais laisser un carton sans QR).
    """
    try:
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        widget = qr.QrCodeWidget(data)
        widget.barLevel = "M"      # ~15 % de correction : robuste au laser
        widget.draw()              # remplit la matrice
        matrice = widget.qr.modules
        n = len(matrice)
        if not n:
            return False
        BORDURE = 4                # la zone de silence exigée par la norme
        PX = 4                    # 4 pixels par module : le point juste, mesure le 07/08 — au-dela l'image
                                   # devient lourde a decompresser (reportlab la stocke en couleur),
                                   # en deca les modules perdent leur nettete
        cote = (n + 2 * BORDURE) * PX
        im = Image.new("1", (cote, cote), 1)      # 1 = blanc
        pix = im.load()
        for i, ligne in enumerate(matrice):
            for j, plein in enumerate(ligne):
                if not plein:
                    continue
                x0 = (j + BORDURE) * PX
                y0 = (i + BORDURE) * PX
                for a in range(PX):
                    for b in range(PX):
                        pix[x0 + a, y0 + b] = 0    # 0 = noir
        c.drawImage(ImageReader(im), x, y, taille, taille)
        return True
    except Exception:
        return False


def dessiner_qr(c, x, y, taille, evenement_id, serie, avec_code=True,
                couleur_texte=colors.Color(0.42, 0.42, 0.42), position_code="bas"):
    """Dessine le QR (taille x taille, coin bas-gauche en x,y) + le code court dessous.
    Renvoie True si dessiné, False si le QR n'est pas disponible (anti-panne)."""
    if not _QR_OK:
        return False
    # 📏 TAILLE MINIMALE SCANNABLE : quel que soit ce que demande le générateur,
    # le QR fait au moins 12 mm (retour terrain : en dessous, les téléphones ne
    # scannent pas les impressions laser). On grandit vers la GAUCHE et le HAUT
    # pour que le coin bas-droit reste à sa place dans la carte.
    MIN_QR = 12 * mm
    if taille < MIN_QR:
        x = x + taille - MIN_QR
        taille = MIN_QR

    # ⬜ CARRÉ BLANC DE FOND (zone de silence) : le QR est posé sur un carré vide,
    # isolé du microtexte et des décors -> contraste maximal pour le scan.
    marge = 1.4 * mm
    a_droite = (avec_code and position_code == "droite")
    zone_code = 0.6 * mm if a_droite else ((taille * 0.18 + 1.2 * mm) if avec_code else 0.6 * mm)
    zone_droite = (16 * mm) if a_droite else 0
    c.saveState()
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.Color(0.75, 0.75, 0.75))
    c.setLineWidth(0.4)
    c.roundRect(x - marge, y - zone_code, taille + 2 * marge + zone_droite,
                taille + zone_code + marge, 1.0 * mm, stroke=1, fill=1)
    c.restoreState()

    data = url_verif(evenement_id, serie)
    if not _poser_qr_image(c, data, x, y, taille):
        # repli : l'ancien dessin, module par module
        widget = qr.QrCodeWidget(data)
        widget.barLevel = "M"
        b = widget.getBounds()
        w = b[2] - b[0]
        h = b[3] - b[1]
        d = Drawing(taille, taille, transform=[taille / w, 0, 0, taille / h, 0, 0])
        d.add(widget)
        renderPDF.draw(d, c, x, y)
    if avec_code:
        # 🤫 SÉCURITÉ SILENCIEUSE : la couleur officielle N'EST PAS imprimée.
        # Les joueurs ne voient que le code — la couleur n'apparaît qu'au SCAN
        # de l'organisateur (pastille). Un faussaire ignore jusqu'à son existence.
        code = code_verif(evenement_id, serie)
        c.setFillColor(couleur_texte)
        f = max(4.5, taille * 0.11)
        if a_droite:
            c.setFont("Helvetica", f)
            c.drawString(x + taille + 2.2 * mm, y + taille * 0.42, code)
        else:
            c.setFont("Helvetica", f)
            c.drawCentredString(x + taille / 2, y - taille * 0.14, code)
    return True


# 🔳 20/12 (Maeva) : QR COMPACT pour les billets sans place (KEA, POW, QUINES 90…).
# « Les QR ne doivent pas modifier nos grilles » : on le pose dans un coin libre
# (décor, case vide). Pour qu'il reste lisible en petit, l'adresse est écrite en
# MAJUSCULES (mode alphanumérique du QR -> 25x25 modules au lieu de 29x29) et la
# zone de silence est faite par le carré blanc autour : chaque module est plus gros.
def url_compacte(evenement_id, serie):
    return "%s/V/%s/%d/%s" % (_BASE_URL.upper(), (evenement_id or "GEN").upper(), int(serie),
                              code_verif(evenement_id, serie))


def dessiner_qr_compact(c, x, y, taille, evenement_id, serie, marge=None):
    """QR seul (sans code dessous), carré taille x taille posé en x,y, sur un carré
    blanc qui déborde de `marge` tout autour (zone de silence)."""
    if not _QR_OK:
        return False
    try:
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        widget = qr.QrCodeWidget(url_compacte(evenement_id, serie))
        widget.barLevel = "M"
        widget.draw()
        matrice = widget.qr.modules
        n = len(matrice)
        if not n:
            return False
        if marge is None:
            marge = taille / n * 2.2          # ≈ 2 modules de blanc autour
        c.saveState()
        c.setFillColor(colors.white)
        c.rect(x - marge, y - marge, taille + 2 * marge, taille + 2 * marge, stroke=0, fill=1)
        c.restoreState()
        PX = 4
        im = Image.new("1", (n * PX, n * PX), 1)
        pix = im.load()
        for i, ligne in enumerate(matrice):
            for j, plein in enumerate(ligne):
                if plein:
                    for a in range(PX):
                        for b in range(PX):
                            pix[j * PX + a, i * PX + b] = 0
        c.drawImage(ImageReader(im), x, y, taille, taille)
        return True
    except Exception:
        return False
