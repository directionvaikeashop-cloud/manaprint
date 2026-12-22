# -*- coding: utf-8 -*-
"""
MANAPRINT — Module de SÉCURITÉ ANTI-PHOTOCOPIE partagé (micro-impression)
==========================================================================
Utilisé par tous les générateurs de cartons. Deux protections :

1) cadre_micro()   : cadre intérieur de la carte en MICROTEXTE (~0,55 pt).
   À l'œil nu : un fin double trait. À la loupe x10 : le texte
   MANAPRINT*ORIGINAL* + le N° DE SÉRIE de la carte, répété.
   À la photocopie : les lettres sont détruites (trait gris flou).

2) chiffre_micro() : chiffres "billet de banque" — contour net + corps
   rempli de microtexte. De loin : un chiffre normal. À la loupe : du texte.
   À la photocopie : intérieur gris baveux, lettres détruites.

Vérification en salle : loupe de poche x10. Lettres nettes = ORIGINAL.
Optimisé gros volumes : les chiffres sont des "tampons" PDF (Form XObjects)
définis une fois par document puis réutilisés → fichiers légers, génération rapide.

IMPORTANT : chaque générateur importe ce module en mode "anti-panne" :
si ce fichier est absent, les jeux fonctionnent normalement, sans microtexte.
"""
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Police NORMALE (pas ExtraLight) pour le microtexte : traits plus nets à 0,5 pt
try:
    pdfmetrics.registerFont(TTFont("DJMICRO", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    POLICE_MICRO = "DJMICRO"
except Exception:
    POLICE_MICRO = "Helvetica"

GRIS_MICRO = colors.Color(0.42, 0.42, 0.42)      # cadre
ENCRE_REMPLISSAGE = colors.Color(0.25, 0.25, 0.25)  # intérieur des chiffres (soutenu)
MICRO_GENERIQUE = "MANAPRINT*ORIGINAL*"
_POLICE_RAPIDE = "DJLECO"  # la police de la gamme ÉCO -> rendu simple et rapide

# 🖨️ MODE BOUTIQUE RAPIDE (Maeva, juil. 2026) : cartons SANS microtexte pour les
# étagères boutique — le microtexte sature le processeur des imprimantes en
# impression directe (clé USB) : pause toutes les ~5 feuilles. En mode rapide,
# le cadre devient un fin trait simple et les chiffres sont pleins : PDF léger,
# impression d'une traite. La sécurité reste assurée par le QR unique + code.
# Interrupteur isolé par thread (chaque fabrication tourne dans son propre thread).
import threading as _threading
_mode_local = _threading.local()


def activer_mode_rapide(actif=True):
    """Active/désactive le mode boutique rapide pour le thread de fabrication courant."""
    _mode_local.rapide = bool(actif)


def mode_rapide_actif():
    return getattr(_mode_local, "rapide", False)


# ♻️ MODE ÉCONOMIE GRIS (Maeva, 25/10) : pour la gamme ÉCO N&B.
# Règle demandée : « les images en gris, les chiffres gras en gris, les
# chiffres fins restent en noir ». Les images sont grisées en amont (dans
# app.py, _variante) ; ici on gère la COULEUR DES CHIFFRES selon la graisse :
#   - chiffre GRAS (police Bold ou épaisseur demandée) -> gris soutenu
#     (lisible en salle, nettement moins d'encre qu'un gros chiffre noir plein)
#   - chiffre FIN -> noir franc (peu d'encre de toute façon, et bien net)
# Interrupteur isolé par thread, comme le mode rapide.
GRIS_CHIFFRE_ECO = colors.Color(0.32, 0.32, 0.32)


# 👁️ N&B LISIBLE (sceau Maeva 22/12 : « je veux que les images et les écrits
# soient bien lisibles sur nos jeux en noir et blanc, comme les couleurs »).
# Beaucoup de jeux dessinent leur décor et leurs écrits en gris CLAIR en N&B
# (ex. FLASH QUINES : train et titre en gris 0,60) : à l'impression ils
# disparaissent presque. Quand ce mode est actif (fabrications N&B), au
# moment de dessiner :
#   • un TRAIT en gris clair (0,45 → 0,93) devient un gris moyen 0,30-0,44 :
#     la grille reste GRISE (économie, pas de grille noire), mais bien visible ;
#   • un ÉCRIT (titre, libellé) en gris clair devient gris très foncé 0,15.
# Les aplats (fonds) ne sont pas touchés : pas de pâté de toner.
# La couleur n'est jamais concernée (seuls les gris neutres sont relevés).
def activer_nb_lisible(actif=True):
    _mode_local.nb_lisible = bool(actif)


def nb_lisible_actif():
    return getattr(_mode_local, "nb_lisible", False)


def _gris_neutre(c):
    try:
        if isinstance(c, (int, float)):
            return float(c)
        if isinstance(c, str):
            c = colors.toColor(c)
        r, g, b = c.rgb()
        if max(abs(r - g), abs(r - b), abs(g - b)) > 0.04:
            return None
        if getattr(c, "alpha", 1) is not None and getattr(c, "alpha", 1) < 0.99:
            return None
        return (r + g + b) / 3
    except Exception:
        return None


def _installer_nb_lisible():
    from reportlab.pdfgen import canvas as _cv
    K = _cv.Canvas
    if getattr(K, "_nb_lisible", False):
        return
    K._nb_lisible = True
    _ssc, _ssg, _ssr = K.setStrokeColor, K.setStrokeGray, K.setStrokeColorRGB

    def _trait(v):
        if v is not None and 0.45 <= v <= 0.93:
            return 0.30 + (v - 0.45) * 0.30
        return None

    def setStrokeColor(self, aColor, alpha=None):
        if nb_lisible_actif():
            n = _trait(_gris_neutre(aColor))
            if n is not None:
                return _ssc(self, colors.Color(n, n, n), alpha)
        return _ssc(self, aColor, alpha)

    def setStrokeGray(self, gray, alpha=None):
        if nb_lisible_actif():
            n = _trait(gray)
            if n is not None:
                gray = n
        return _ssg(self, gray, alpha)

    def setStrokeColorRGB(self, r, g, b, alpha=None):
        if nb_lisible_actif() and max(abs(r - g), abs(r - b), abs(g - b)) <= 0.04:
            n = _trait((r + g + b) / 3)
            if n is not None:
                r = g = b = n
        return _ssr(self, r, g, b, alpha)

    K.setStrokeColor, K.setStrokeGray, K.setStrokeColorRGB = setStrokeColor, setStrokeGray, setStrokeColorRGB

    def _ecrit(nom):
        orig = getattr(K, nom)

        def f(self, *a, **k):
            if nb_lisible_actif():
                v = _gris_neutre(getattr(self, "_fillColorObj", None))
                if v is not None and 0.35 <= v <= 0.93 and getattr(self, "_fontsize", 10) >= 3:   # microtexte (< 3 pt) laissé tel quel
                    self.saveState()
                    try:
                        self.setFillColor(colors.Color(0.15, 0.15, 0.15))
                        return orig(self, *a, **k)
                    finally:
                        self.restoreState()
            return orig(self, *a, **k)
        setattr(K, nom, f)
    for nom in ("drawString", "drawCentredString", "drawRightString"):
        _ecrit(nom)


try:
    _installer_nb_lisible()
except Exception:
    pass


def activer_eco_gris(actif=True):
    """Active/désactive le mode économie gris pour le thread de fabrication courant."""
    _mode_local.eco_gris = bool(actif)


def eco_gris_actif():
    return getattr(_mode_local, "eco_gris", False)


def _couleur_eco_gris(couleur, police, epaisseur):
    """Renvoie la couleur à utiliser pour un chiffre en mode économie gris :
    gris si le chiffre est gras, noir s'il est fin. Hors mode : couleur inchangée."""
    if not eco_gris_actif():
        return couleur
    gras = ("Bold" in (police or "")) or bool(epaisseur)
    return GRIS_CHIFFRE_ECO if gras else colors.black


# SIGNATURE TUKEA (sceau Maeva, 05/08) — pour l'offre « PDF seul ».
# Le client emporte le fichier : il l'imprimera, et le photocopiera. Le QR
# de verification n'a plus de sens hors de nos machines ; a sa place, notre
# adresse. Chaque photocopie devient alors une petite publicite.
def activer_sans_qr(actif=True):
    """Supprime le QR des cartons, pour le thread courant.

    Utilise pour les tirages INTERNES (ravitaillement de la boutique,
    fabrique a l'enseigne d'un partenaire) : le QR n'y sert a rien, et
    sa place gagnee allege la page.
    """
    _mode_local.sans_qr = bool(actif)


def sans_qr_actif():
    return getattr(_mode_local, "sans_qr", False)


def activer_signature(actif=True):
    """Remplace le QR par la signature TUKEA, pour le thread courant."""
    _mode_local.signature = bool(actif)


def signature_active():
    return getattr(_mode_local, "signature", False)

# QR de vérification (anti-duplication) — anti-panne : optionnel
try:
    from generators import qr_verif as _qr
except Exception:
    try:
        import qr_verif as _qr
    except Exception:
        _qr = None


def _signature_a_la_place(c, x, y, taille):
    """Ecrit la signature TUKEA dans la case du QR, sur trois lignes
    ajustees a la largeur disponible. Tout au trait, presque pas d'encre."""
    from reportlab.lib import colors as _c
    from reportlab.pdfbase.pdfmetrics import stringWidth as _w
    lignes = ["by TUKEA", "89 22 23 05", "manaprint.app"]
    largeur = max(taille * 2.3, 26.0)
    c.saveState()
    c.setFillColor(_c.Color(0.42, 0.42, 0.42))
    t = 6.2
    while t > 3.4 and max(_w(s, "Helvetica-Bold", t) for s in lignes) > largeur:
        t -= 0.1
    interligne = t * 1.25
    haut = y + taille / 2 + interligne
    cx = x + taille / 2
    for i, s in enumerate(lignes):
        c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", t)
        c.drawCentredString(cx, haut - i * interligne, s)
    c.restoreState()
    return True


def carton_qr(c, x, y, taille, evenement_id, serie, **options):
    """Dessine le QR de vérification si le module est disponible. Renvoie True/False.
    options : position_code="bas" (défaut) ou "droite".
    En mode SIGNATURE (offre « PDF seul »), la signature TUKEA prend la
    place du QR : le fichier part chez le client, la copie fait la publicite."""
    if sans_qr_actif():
        return False          # tirage de la maison : pas de QR du tout
    if signature_active():
        try:
            return _signature_a_la_place(c, x, y, taille)
        except Exception:
            return False
    if _qr is None:
        return False
    try:
        return _qr.dessiner_qr(c, x, y, taille, evenement_id, serie, **options)
    except Exception:
        return False



def carton_qr_compact(c, x, y, taille, evenement_id, serie, **options):
    """QR compact (coin libre d'un petit billet). Mêmes règles que carton_qr."""
    if sans_qr_actif() or signature_active() or _qr is None:
        return False
    try:
        return _qr.dessiner_qr_compact(c, x, y, taille, evenement_id, serie, **options)
    except Exception:
        return False



def _chaine_serie(serie):
    """Texte de sécurité unique par carte (contient le N° de série)."""
    try:
        return "MANAPRINT*ORIGINAL*%06d*" % int(serie)
    except Exception:
        return MICRO_GENERIQUE


def ligne_micro(c, x, y, longueur, serie, taille=0.55, angle=0, couleur=GRIS_MICRO):
    """Trace une ligne de microtexte de la longueur demandée (points PDF).
    🖨️ Mode boutique rapide : un fin trait simple à la place (même allure à
    l'œil nu, mille fois plus léger pour le processeur de l'imprimante)."""
    if mode_rapide_actif():
        c.saveState()
        c.setStrokeColor(couleur)
        c.setLineWidth(0.3)
        c.translate(x, y)
        if angle:
            c.rotate(angle)
        c.line(0, taille * 0.35, longueur, taille * 0.35)
        c.restoreState()
        return
    base = _chaine_serie(serie)
    l_base = pdfmetrics.stringWidth(base, POLICE_MICRO, taille)
    if l_base <= 0 or longueur <= 0:
        return
    nrep = int(longueur / l_base) + 1
    texte = base * nrep
    ncar = max(1, int(len(texte) * longueur / (l_base * nrep)))
    c.saveState()
    c.setFont(POLICE_MICRO, taille)
    c.setFillColor(couleur)
    c.translate(x, y)
    if angle:
        c.rotate(angle)
    c.drawString(0, 0, texte[:ncar])
    c.restoreState()


def cadre_micro(c, x0, y0, largeur, hauteur, serie,
                retrait=1.5 * mm, taille=0.70, couleur=GRIS_MICRO):
    """Cadre intérieur en microtexte sur les 4 côtés d'une carte."""
    d = retrait
    ligne_micro(c, x0 + d, y0 + d - 0.4, largeur - 2 * d, serie, taille, 0, couleur)    # bas
    ligne_micro(c, x0 + d, y0 + hauteur - d, largeur - 2 * d, serie, taille, 0, couleur)  # haut
    ligne_micro(c, x0 + d + 0.4, y0 + d, hauteur - 2 * d, serie, taille, 90, couleur)   # gauche
    ligne_micro(c, x0 + largeur - d, y0 + d, hauteur - 2 * d, serie, taille, 90, couleur)  # droite


def _cle_couleur(couleur):
    try:
        r, g, b = couleur.rgb()
        return "%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    except Exception:
        return "x"


def _encre_remplissage(couleur):
    """Encre du microtexte intérieur : la couleur du chiffre, assombrie de 55 %
    pour compenser les vides de la trame (réglage validé sur le style P15)."""
    try:
        r, g, b = couleur.rgb()
        return colors.Color(r * 0.45, g * 0.45, b * 0.45)
    except Exception:
        return ENCRE_REMPLISSAGE


def _form_chiffre(c, ch, police, taille, taille_micro, couleur, epaisseur=None):
    """Crée (une seule fois par document) le 'tampon' PDF d'un chiffre rempli
    de microtexte, avec contour net pour la lisibilité en salle.

    ⭐⭐ 23/09 (sceau Maeva : « renforce le gras, on ne change pas
    l'écriture ») : `epaisseur` permet à un jeu de demander un CONTOUR PLUS
    ÉPAIS sans toucher à la police. Le trait est centré sur le dessin de la
    lettre : il l'épaissit vers l'intérieur ET vers l'extérieur, donc on
    obtient un gras sans déformer Latin Modern. C'est la seule façon de
    grossir le trait sans changer d'écriture.
    ⚠️⚠️ L'ÉPAISSEUR ENTRE DANS LE NOM DU TAMPON. Chaque chiffre n'est
    dessiné qu'UNE fois par document puis réutilisé : sans ça, un jeu à
    contour fin et un jeu à contour gras se partageraient le même tampon et
    le second prendrait l'épaisseur du premier. NE PAS RETIRER DU NOM.
    ⚠️ Valeur par défaut inchangée : tous les jeux qui n'en demandent pas
    gardent exactement le rendu d'avant.
    """
    epais = (0.016 if "Bold" in police else 0.010) if epaisseur is None else float(epaisseur)
    nom = "mtx_%s_%s_%d_%s_%d" % (ch, police, int(taille * 10),
                                  _cle_couleur(couleur), int(round(epais * 10000)))
    formes = getattr(c, "_formes_micro", None)
    if formes is None:
        formes = set()
        c._formes_micro = formes
    if nom in formes:
        return nom
    largeur = pdfmetrics.stringWidth(ch, police, taille)
    c.beginForm(nom, lowerx=-4, lowery=-taille * 0.30,
                upperx=largeur + 4, uppery=taille * 1.10)
    # 1) contour net du chiffre (lisibilité, façon billet)
    c.setStrokeColor(couleur)
    c.setLineWidth(max(0.3, taille * epais))
    t = c.beginText(0, 0)
    t.setFont(police, taille)
    t.setTextRenderMode(1)   # contour seulement
    t.textOut(ch)
    c.drawText(t)
    # 2) le chiffre devient un masque de découpe (mode de rendu 7)
    t = c.beginText(0, 0)
    t.setFont(police, taille)
    t.setTextRenderMode(7)
    t.textOut(ch)
    c.drawText(t)
    c._code.append('0 Tr')  # IMPORTANT : ReportLab laisse sinon le texte en mode invisible
    # 3) remplir le masque de lignes de microtexte
    l_base = pdfmetrics.stringWidth(MICRO_GENERIQUE, POLICE_MICRO, taille_micro)
    ligne = MICRO_GENERIQUE * (int(largeur * 1.6 / max(l_base, 0.1)) + 2)
    c.setFont(POLICE_MICRO, taille_micro)
    c.setFillColor(_encre_remplissage(couleur))
    interligne = taille_micro * 1.05
    yy = -taille * 0.25
    decal = 0.0
    while yy < taille * 1.05:
        c.drawString(-3 - (decal % 4), yy, ligne)
        yy += interligne
        decal += 1.3
    c.endForm()
    formes.add(nom)
    return nom


def chiffre_micro(c, texte, x_centre, y_bas, taille, couleur, police, taille_micro=None,
                  epaisseur=None):
    """Dessine un nombre centré (équivalent drawCentredString) dont chaque
    chiffre est rempli de microtexte. taille >= 24 pt recommandé.

    ⚡ GAMME ÉCO (police fine DJLECO) : chiffres simples SANS remplissage
    microtexte -> PDF ultra-légers, impression RAPIDE (retour terrain).
    La sécurité ÉCO reste assurée par le cadre microtexte + le QR unique.
    🏦 GAMME PREMIUM (Bold) : chiffres "billet de banque" complets.
    🖨️ Mode boutique rapide : chiffres pleins pour TOUTES les gammes.
    ♻️ Mode économie gris : gras -> gris soutenu, fin -> noir (voir plus haut)."""
    couleur = _couleur_eco_gris(couleur, police, epaisseur)
    if police == _POLICE_RAPIDE or mode_rapide_actif():
        c.saveState()
        c.setFillColor(couleur)
        c.setFont(police, taille)
        # ⭐⭐ 23/09 (sceau Maeva : « le gras ne se voit pas sur les PDF de mon
        #    espace partenaire ») : LE GRAS S'APPLIQUE AUSSI EN MODE RAPIDE.
        #    ⚠️⚠️ POURQUOI ÇA MANQUAIT : l'espace partenaire fabrique en
        #    « impression rapide » PAR DÉFAUT (api_partenaire_generer :
        #    impression_rapide=True). Ce mode saute tout le bloc microtexte
        #    et trace le chiffre PLEIN d'un simple drawCentredString —
        #    l'épaisseur demandée n'était donc jamais lue. Le gras marchait
        #    partout SAUF là où Maeva l'a essayé.
        #    ⚠️ Ici le chiffre est déjà plein : on ne peut pas l'épaissir par
        #    l'intérieur. On le REMPLIT ET ON LE CONTOURE à la fois (mode de
        #    rendu 2). Le trait étant centré sur le bord de la lettre, un
        #    trait d'épaisseur e élargit chaque jambage de e — exactement
        #    comme dans le mode microtexte. On passe donc `epaisseur` TELLE
        #    QUELLE : un premier essai la divisait par deux « par prudence »
        #    et le gras ne se voyait presque pas. NE PAS LA DIVISER.
        #    ⚠️ Ça reste UNE SEULE opération de dessin : le mode rapide ne
        #    perd rien de sa vitesse, c'est tout l'intérêt de ce mode.
        if epaisseur:
            t = c.beginText(0, 0)
            t.setFont(police, taille)
            t.setTextRenderMode(2)          # remplir ET contourer
            c.setStrokeColor(couleur)
            c.setLineWidth(max(0.2, taille * float(epaisseur)))
            t.setTextOrigin(x_centre - pdfmetrics.stringWidth(str(texte), police, taille) / 2.0,
                            y_bas)
            t.textOut(str(texte))
            c.drawText(t)
            c._code.append('0 Tr')  # sinon ReportLab laisse le mode de rendu actif
        else:
            c.drawCentredString(x_centre, y_bas, str(texte))
        c.restoreState()
        return
    if taille_micro is None:
        # taille du microtexte proportionnée au chiffre (0,45 à 0,70 pt)
        taille_micro = max(0.45, min(0.70, taille * 0.015))
    texte = str(texte)
    largeurs = [pdfmetrics.stringWidth(ch, police, taille) for ch in texte]
    x = x_centre - sum(largeurs) / 2.0
    for ch, lw in zip(texte, largeurs):
        nom = _form_chiffre(c, ch, police, taille, taille_micro, couleur, epaisseur)
        c.saveState()
        c.translate(x, y_bas)
        c.doForm(nom)
        c.restoreState()
        x += lw


# ═══════════════════════════════════════════════════════════════════════════
# ⭐ 04/12/2026 — NOMS DE POLICES UNIQUES (cases « □ » sur KAI, rames et panachés
#    refusés par les imprimantes).
#    ReportLab nomme CHAQUE sous-ensemble de police TrueType « AAAAAA+Nom ».
#    Deux polices différentes du même nom (ex. la croix du KAI et le DejaVu
#    ExtraLight, ou le Latin Modern de deux jeux d'un panaché) se retrouvent
#    donc sous le MÊME nom dans un PDF : le lecteur ou l'imprimante prend la
#    mauvaise → « □ » à la place du signe, ou « Échec de l'impression ».
#    Remède : chaque sous-ensemble reçoit un préfixe de 6 lettres UNIQUE.
# ═══════════════════════════════════════════════════════════════════════════
try:
    import os as _os_tag
    import threading as _thr_tag
    from reportlab.pdfbase import ttfonts as _ttf_tag

    _verrou_tag = _thr_tag.Lock()
    _vus_tag = set()

    def _prefixe_unique(n, table=None):
        with _verrou_tag:
            while True:
                b = _os_tag.urandom(6)
                tag = "".join(chr(65 + (x % 26)) for x in b)
                if tag not in _vus_tag:
                    _vus_tag.add(tag)
                    if len(_vus_tag) > 200000:
                        _vus_tag.clear()
                    return tag.encode("ascii")

    _ttf_tag.SUBSETN = _prefixe_unique
except Exception:
    pass
