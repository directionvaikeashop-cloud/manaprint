"""🖨️ RAMES DE LA MAISON — avec QR de vérification sur CHAQUE grille (19/12, Maeva)

Page équipe : manaprint.app/rames
  · on choisit le jeu, le nombre de feuilles, N&B / couleur unie / multicouleur
  · MANAPRINT crée un ÉVÉNEMENT (comme pour une commande client) et enregistre la plage de
    séries : chaque grille porte son QR signé, qui mène au caller (/v/événement/série/code)
  · la rame sort en UN seul fichier, mode rapide, sans couverture, page numérotée en haut à
    droite, chiffres en noir franc, en version CLÉ USB (impression d'une traite)
  · la fabrication tourne en arrière-plan : on peut fermer la page et revenir télécharger.

Branché par livraison.py (aucune modification d'app.py).
"""
import io
import os
import re
import sys
import json
import time
import zlib
import threading
from datetime import datetime

from flask import Blueprint, jsonify, request, session, send_file, redirect

bp = Blueprint("rames", __name__)


# ═══ 🌺 20/12 (Maeva) : manaprint.app = VENTE DE PDF À 1 F LA FEUILLE ════════════════════════
#   « sur manaprint.app c'est seulement la vente de PDF, ils impriment là où ils veulent »
#   (les paquets imprimés, c'est le travail de cheztukea.app). Ce branchement, posé au 1er
#   passage sur le site, s'occupe de tout côté serveur :
#     · une commande carte de la vitrine publique (chez 2KEA, hors international) est facturée
#       1 F la feuille, N&B comme couleur, et part en « PDF » (le client télécharge son fichier) ;
#     · le QR MANAPRINT reste sur tous les PDF (19/12) : plus de « signature » à sa place ;
#     · Stripe refuse les tout petits paiements : 1 000 F minimum par paiement.
#   Les prix fixés par les partenaires, l'international, la fabrique et le ravitaillement
#   ne sont pas touchés.
PRIX_PDF_FEUILLE = 1.0
MIN_PANIER_XPF = 1000          # 20/12 (Maeva) : minimum 1 000 F par paiement
_VENTE_PDF = {"ok": False}


def _installer_vente_pdf():
    if _VENTE_PDF["ok"]:
        return
    _VENTE_PDF["ok"] = True
    import json as _j
    a = _app()
    d = _db()
    maison = getattr(a, "ENSEIGNE_MAISON", "2kea_papeete")
    if not getattr(d.creer_commande, "_pdf1f", False):
        orig = d.creer_commande

        def creer_commande(*args, **kw):
            try:
                if kw.get("mode_paiement") == "stripe" and kw.get("origine") != "international":
                    pp = _j.loads(kw.get("params_perso") or "{}")
                    # (une vraie « demande d'impression » passe en mode « demande », jamais « stripe »)
                    if pp.get("partenaire") == maison and not pp.get("origine_boutique"):
                        pp["offre"] = "pdf"
                        kw["params_perso"] = _j.dumps(pp, ensure_ascii=False)
                        kw["prix_feuille"] = PRIX_PDF_FEUILLE
            except Exception as e:
                print("[PDF 1 F] prix laissé :", repr(e))
            return orig(*args, **kw)
        creer_commande._pdf1f = True
        d.creer_commande = creer_commande
    try:
        from generators import securite as S
        if not getattr(S.activer_signature, "_pdf1f", False):
            orig_s = S.activer_signature

            def activer_signature(actif=True, *a_, **k_):
                return orig_s(False)            # 19/12 : le QR MANAPRINT sur tous les PDF
            activer_signature._pdf1f = True
            S.activer_signature = activer_signature
    except Exception as e:
        print("[PDF 1 F] signature :", repr(e))
    if hasattr(a, "_session_stripe_panier") and not getattr(a._session_stripe_panier, "_pdf1f", False):
        orig_p = a._session_stripe_panier

        def _session_stripe_panier(panier_id, *args, **kw):
            try:
                total = sum(int(c["montant"]) for c in d.commandes_du_panier(panier_id))
            except Exception:
                total = MIN_PANIER_XPF
            if total < MIN_PANIER_XPF:
                raise ValueError("panier sous le minimum Stripe (%d F)" % total)
            return orig_p(panier_id, *args, **kw)
        _session_stripe_panier._pdf1f = True
        a._session_stripe_panier = _session_stripe_panier


_NB_LISIBLE = {"ok": False}
ECLAIRCIR_IMAGES_NB = 0.20     # avant : 0,50 (images trop pâles en N&B)


_RENFORCE_CACHE = {}


def _png_renforce(chemin):
    """Image de décor RENFORCÉE pour le N&B : les gris pâles (titres en
    contour, dessins au trait clair) sont foncés ×2,5, sans jamais dépasser
    80 % d'encre (pas de pâté noir) ; ce qui est déjà foncé ne bouge pas."""
    rep = _RENFORCE_CACHE.get(chemin)
    if rep and os.path.exists(rep):
        return rep
    try:
        import hashlib as _h
        from PIL import Image as _Img
        base = os.path.join(os.path.dirname(os.path.abspath(_app().__file__)), "generators", "_eco_gris_cache")
        os.makedirs(base, exist_ok=True)
        im = _Img.open(chemin)
        a_ = im.getchannel("A") if "A" in im.getbands() else None
        l = im.convert("L")

        def f(p):
            if p >= 246:
                return 255
            ink = (255 - p) / 255.0
            ink2 = max(ink, min(ink * 2.5, 0.80))
            return int(round(255 - ink2 * 255))
        l = l.point(f)
        out = os.path.join(base, "renforce_" + _h.md5(chemin.encode("utf-8")).hexdigest() + ".png")
        (_Img.merge("LA", (l, a_)) if a_ is not None else l).save(out)
        _RENFORCE_CACHE[chemin] = out
        return out
    except Exception:
        return chemin


def installer_nb_lisible():
    """👁️ 22/12 (Maeva) : « les images et les écrits bien lisibles sur nos jeux en
    noir et blanc, comme les couleurs ». Toutes les fabrications N&B passent par
    app._generer_eco_gris : on l'enveloppe pour
      • relever les traits et écrits gris clair (securite.activer_nb_lisible) ;
      • n'éclaircir les images qu'à 20 % au lieu de 50 %."""
    if _NB_LISIBLE["ok"]:
        return
    _NB_LISIBLE["ok"] = True
    a = _app()
    from generators import securite as S
    if hasattr(a, "_generer_eco_gris") and not getattr(a._generer_eco_gris, "_lisible", False):
        orig = a._generer_eco_gris

        verrou = getattr(a, "_ECO_LOCK", None) or threading.RLock()

        def _generer_eco_gris(fn, kwargs):
            g = getattr(fn, "__globals__", None)
            with verrou:                      # même verrou que l'éco-gris : jamais de mélange avec une fabrication couleur
                sauv = {}
                try:
                    if g is not None:
                        for k, v in list(g.items()):
                            if isinstance(v, str) and v.lower().endswith(".png") and os.path.exists(v) \
                                    and "_eco_gris_cache" not in v:
                                sauv[k] = v
                                g[k] = _png_renforce(v)
                    S.activer_nb_lisible(True)
                    return orig(fn, kwargs)
                finally:
                    S.activer_nb_lisible(False)
                    for k, v in sauv.items():
                        g[k] = v
        _generer_eco_gris._lisible = True
        a._generer_eco_gris = _generer_eco_gris
    if hasattr(a, "_png_grise"):
        import hashlib as _h
        cache = getattr(a, "_ECO_PNG_CACHE", {})

        def _png_grise(chemin):
            cle = "LISIBLE::" + chemin
            rep = cache.get(cle)
            if rep and os.path.exists(rep):
                return rep
            try:
                from PIL import Image as _Img
                base = os.path.join(os.path.dirname(os.path.abspath(a.__file__)), "generators", "_eco_gris_cache")
                os.makedirs(base, exist_ok=True)
                im = _Img.open(chemin).convert("LA")
                l, al = im.split()
                k = ECLAIRCIR_IMAGES_NB
                l = l.point(lambda p: 255 if p >= 246 else int(255 - (255 - p) * (1 - k)))
                out = os.path.join(base, "lisible_" + _h.md5(chemin.encode("utf-8")).hexdigest() + ".png")
                _Img.merge("LA", (l, al)).save(out)
                cache[cle] = out
                return out
            except Exception:
                return chemin
        a._png_grise = _png_grise


@bp.before_app_request
def _vente_pdf_au_premier_passage():
    if not _NB_LISIBLE["ok"]:
        try:
            installer_nb_lisible()
        except Exception as e:
            print("[N&B lisible] non branché :", repr(e))
    if not _VENTE_PDF["ok"]:
        try:
            _installer_vente_pdf()
        except Exception as e:
            print("[PDF 1 F] non branché :", repr(e))

_DOSSIER = os.path.join("/data" if os.path.isdir("/data") else "/tmp", "rames_qr")
_TACHES = {}                      # id -> état en mémoire
_VERROU = threading.Lock()

# Jeux dont le générateur dessine déjà le QR de vérification sur chaque grille (contrôle du 19/12 :
# une feuille de chaque jeu fabriquée avec un événement, QR cherchés au scanner). Les autres jeux
# sortent sans QR tant qu'on ne les a pas équipés un par un.
JEUX_AVEC_QR = {   # vérifié au scan le 19-20/12 (dessin du jeu + QR automatique)
    "ahe", "ahuru", "aloha75", "aloha75_classic", "ani", "ani_classic", "archer", "arearea", 
    "as_des_as", "australes", "avinda", "avinda_fort", "avinda_myst", "baam", "babord", 
    "bateau_pirate", "bg75", "bg90", "bgo", "bgo5", "bgo8", "bi75", "bi90", "bien_sur", "billard", 
    "bin6", "bin8", "bingo_ball", "bingo_ball_classic", "bio", "bio5", "blossom_pearl", "bn75", 
    "bn90", "bng", "bno", "bno6", "bno_casino", "bo75", "bo90", "boules40", "boules40_classic", 
    "boules60", "boules60_classic", "boussole", "briquet", "brown14", "brown8", "brown8_classic", 
    "bubulle", "cake75", "caller", "carbass", "carob", "casino_bingo", "cerf_volant", 
    "cerf_volant_classic", "champagne", "chance", "chrono", "cible", "corsica", "diamant", 
    "dix_boules", "dodgemania", "dollar1", "dragon_or", "dual_dab", "dual_dab_classic", "fafapiti", 
    "fan90", "fan90_classic", "fatu_hiva", "feu", "flash_debout", "flash_quines", "flipgo", 
    "francs", "francs1000", "francs500", "francs5000", "funday", "fusions", "gambier", "gameover", 
    "hakari", "hakari_halloween", "havai", "henua_enana", "hinano", "hiva_oa", "hoanui", "hoimai", 
    "huahine", "igo", "ing", "ing_casino", "ino", "ino8", "italia", "italia_esc", "italia_villes", 
    "jeu4", "jeu5", "jeu6", "joie", "joker", "kai", "kai_classic", "kapunka", "katiu", "kaukura", 
    "kea", "king", "lagoon", "lagoon_classic", "lettre_l", "lettre_u", "losange", 
    "losange_classic", "love", "lover", "lundi_pair74", "lunes75", "mabuhai", "maia", "makemo", 
    "manureva", "mardi_pair90", "melodie", "meme", "miel", "miss75", "monde_noel", "montre", 
    "moon", "moon_classic", "moorea", "moua_puta", "ngo", "ngo_casino", "noel", "nuku_hiva", 
    "oaoa", "ohana20b", "ohana20b_myst", "ohana20b_smo", "ohana75_10b", "ohana75_10b18", 
    "ohana75_10b_myst", "ohana75_2s", "ohana75_4series", "ohana75_8b", "ohana75_8b18", 
    "ohana75_8b_myst", "ohana75_8b_smo", "ohana90_12b", "ohana90_24b", "ohana90_2series", 
    "ohana90_3series", "ohana90_4series", "ok", "olive", "opoa", "p12_bonus", "p12_marathon", 
    "p15_bonus", "p15_marathon", "p6_bonus", "p6_marathon", "parata", "petanque", "phare", 
    "pietra", "pietra_smo", "pingpong_go", "player1", "poe", "poe_parau", "pol", "pol_classic", 
    "pow", "pow6", "pow9", "pow_casino", "pow_halloween", "quatre_coin", "quines90", "rai", 
    "rai_classic", "ranihei", "raromatai75", "raromatai90", "robot", "roma6", "royal", "rubis75", 
    "rubis75_classic", "rubis90", "rui", "rurutu", "salute", "salute_smo", "sangogo", "scorpion", 
    "sicile", "sicilio", "sicilio_smo", "societe", "spacex", "speed90", "star", "strike", "sun", 
    "sun_casino", "sun_classic", "sunset", "tahaa", "tahaa75_chenille", "tahaa90", "tahaa_classic", 
    "talon", "taptap", "tchin", "tea", "teahupoo", "technologia", "tesla", "tiare", 
    "tiare_halloween", "tictac", "topday", "trio75", "trio90", "triple_action", "triple_action_90", 
    "triple_bg75", "triple_bg90", "triple_bi75", "triple_bi90", "triple_bn75", "triple_bn90", 
    "triple_bo90", "triple_power", "triplex", "tuamotu", "tubuai", "tureia", "tureia_atoll", 
    "tureia_ranihei", "unite", "vai", "valider", "valider_halloween", "vanille", "vanira", 
    "vision", "voeux", "win", "win_casino", "win_classic", "wiz", "wiz_classic", "wow4", 
    "wow4_classic", "wow6", "wow6_classic", "yes", "zin", 

    # 20/12 : les 15 derniers (QR posé par le dessin ou en retirant un chiffre)
    "alalia", "cristal", "gun", "hunter", "papeari", "perle", "tifai", "tiki", "ukulele", "echec_et_mat", "fleche", "pomare", "triple_inia", "volley", "wowowo",
}

COULEURS = [("ROUGE", "#D32F2F"), ("BLEU", "#1E63C8"), ("VERT", "#2E7D32"), ("ROSE", "#E91E63"),
            ("VIOLET", "#8E24AA"), ("ORANGE", "#F57C00"), ("JAUNE", "#E0A800"), ("MAUVE", "#9C6ADE")]


def _app():
    m = sys.modules.get("app") or sys.modules.get("__main__")
    return m


def _db():
    import database
    return database


def _equipe():
    return bool(session.get("admin") or session.get("livraison_equipe"))


# ═══ 🤝 20/12 (Maeva) : LES PARTENAIRES FABRIQUENT LEURS RAMES ICI ═══════════════════════════
#   « ce que nous avons dans l'espace partenaire pour générer les PDF, à retirer ; à la place,
#   sur Rames MANAPRINT, une cellule pour nos partenaires ; ils ne paient plus à chaque commande :
#   ils paieront au mois, comme le système des imprimantes, au nombre de PDF téléchargés, et on
#   sort la facture le 31 de chaque mois. »
#   · connexion avec le code partenaire (le même que l'espace partenaire) ;
#   · chaque partenaire ne voit que SES rames, à SON enseigne et SON téléphone ;
#   · 1 F la feuille, comptée au 1er téléchargement de la rame (re-télécharger est gratuit) ;
#   · le dernier jour du mois (20 h, heure de Tahiti) : une facture EI TUKEA IMPORT par partenaire,
#     émise dans MANA DEVIS et envoyée par email au partenaire, avec une copie à l'équipe.
PRIX_FEUILLE_PARTENAIRE = 1
ENTITE_FACTURE_PARTENAIRES = "TI"          # EI TUKEA IMPORT
HEURE_FACTURATION = 20


def _prix_rame(part, base):
    """20/12 (Maeva) : « pour RANIHEI, ses jeux dans son espace sont gratuits » —
    un partenaire ne paie pas les rames de SES propres créations (JEUX_PROPRIETAIRE) ; le reste : 1 F la feuille."""
    if not part:
        return None
    if (getattr(_app(), "JEUX_PROPRIETAIRE", {}) or {}).get(base) == part:
        return 0
    return PRIX_FEUILLE_PARTENAIRE


def _partenaire():
    """Le slug du partenaire connecté (jamais la maison mère), sinon None."""
    if _equipe():
        return None
    slug = session.get("partenaire_slug")
    a = _app()
    parts = getattr(a, "PARTENAIRES", {}) or {}
    if slug and slug in parts and slug != getattr(a, "ENSEIGNE_MAISON", "2kea_papeete"):
        return slug
    return None


def _acces():
    return _equipe() or bool(_partenaire())


def _init_table():
    with _db().get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS rames_qr (
            id INTEGER PRIMARY KEY AUTOINCREMENT, cree_le TEXT, qui TEXT, programme TEXT, nom TEXT,
            version TEXT, feuilles INTEGER, serie_min INTEGER, serie_max INTEGER, evenement_id TEXT,
            fichier TEXT, statut TEXT DEFAULT 'en_cours', message TEXT DEFAULT '')""")
        for col in ("partenaire TEXT", "telecharge_le TEXT", "mois TEXT", "facture_id INTEGER", "prix_feuille REAL"):
            try:
                c.execute("ALTER TABLE rames_qr ADD COLUMN " + col)
            except Exception:
                pass
        c.execute("""CREATE TABLE IF NOT EXISTS rames_factures (
            partenaire TEXT, mois TEXT, facture_id INTEGER, feuilles INTEGER, cree_le TEXT,
            PRIMARY KEY (partenaire, mois))""")


def _jeux():
    """[(base, nom, cartes par feuille)] des jeux qui ont une version N&B."""
    a = _app()
    out = []
    for k, v in a.REGISTRE_JEUX.items():
        if not k.endswith("_nb") or "_p15" in k:
            continue
        base = k[:-3]
        nom = re.sub(r"\s*\((N&B|Couleur)\)\s*$", "", v.get("nom", base))
        out.append((base, nom, int(v.get("cartes_par_feuille") or 1)))
    out.sort(key=lambda t: t[1].lower())
    return out


# 20/12 (Maeva : « une rame de 500 feuilles = une seule série, jamais de doublon ») :
# la suite automatique ne redescend JAMAIS sous 136001 — les rames fabriquées avant le site
# (jusqu'au 16/12) vont jusqu'au N° 136000. Au-delà, chaque rame reprend là où la précédente du jeu s'arrête.
SERIE_PLANCHER = 136001


def _serie_suivante(base):
    try:
        with _db().get_db() as c:
            r = c.execute("SELECT MAX(serie_max) FROM rames_qr WHERE programme=? AND statut<>'echec' "
                          "AND serie_max >= ?", (base, SERIE_PLANCHER)).fetchone()
        return max(int(r[0] or 0) + 1, SERIE_PLANCHER)
    except Exception:
        return SERIE_PLANCHER


# ── numéro de page en haut à droite, seulement quand le jeu ne l'écrit pas déjà ──────────────────
def _numeroter(b, p0, deja=None):
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    import numpy as np
    import pypdfium2 as pdfium
    import impression_fluide as F
    rd = PdfReader(io.BytesIO(b))
    manque = [k for k, pg in enumerate(rd.pages)
              if k not in (deja or ()) and not re.search(r"page\s*%d\b" % (p0 + k), pg.extract_text() or "", re.I)]
    if not manque:
        return b
    with F.VERROU_PDFIUM:
        d = pdfium.PdfDocument(b); pg0 = d[0]; W, H = pg0.get_size()
        bm = pg0.render(scale=2); a = np.array(bm.to_pil().convert("L")) < 160
        bm.close(); pg0.close(); d.close()
    rows = np.nonzero(a.any(1))[0]; cols = np.nonzero(a.any(0))[0]
    top = H - rows[0] / 2.0; right = cols[-1] / 2.0
    # 20/12 : calque posé avec pikepdf (pypdf 7 refuse merge_page hors d'un writer)
    import pikepdf
    o = io.BytesIO(); c = canvas.Canvas(o, pagesize=(W, H))
    for k in range(len(rd.pages)):
        if k in manque:
            c.setFont("Helvetica-Bold", 7)
            c.drawRightString(right, min(top + 3, H - 12), "page %d" % (p0 + k))
        c.showPage()
    c.save()
    calque = pikepdf.open(io.BytesIO(o.getvalue()))
    doc = pikepdf.open(io.BytesIO(b))
    for k in manque:
        doc.pages[k].add_overlay(calque.pages[k])
    out = io.BytesIO(); doc.save(out)
    return out.getvalue()


# ── version clé USB COULEUR : pages en image 200 dpi, traits épaissis, chiffres noirs nets ──────
_QR_LOCAL = threading.local()


def _installer_releve_qr():
    """Note, pendant la fabrication d'une rame, la position de chaque QR
    (page, carré en points) pour le garder net dans la version couleur."""
    try:
        from generators import qr_verif as Q
    except Exception:
        return

    def noter(c, x, y, taille):
        boites = getattr(_QR_LOCAL, "boites", None)
        if boites is None:
            return
        try:
            m = getattr(c, "_currentMatrix", (1, 0, 0, 1, 0, 0))
            pts = [(m[0] * px + m[2] * py + m[4], m[1] * px + m[3] * py + m[5])
                   for px, py in ((x, y), (x + taille, y), (x, y + taille), (x + taille, y + taille))]
            boites.append((c.getPageNumber() - 1, min(p[0] for p in pts), min(p[1] for p in pts),
                           max(p[0] for p in pts), max(p[1] for p in pts)))
        except Exception:
            pass

    if not getattr(Q.dessiner_qr, "_releve", False):
        orig = Q.dessiner_qr

        def dessiner_qr(c, x, y, taille, *a, **k):
            r = orig(c, x, y, taille, *a, **k)
            if r:
                mn = 12 * 72 / 25.4
                if taille < mn:
                    x, taille = x + taille - mn, mn
                noter(c, x, y, taille)
            return r
        dessiner_qr._releve = True
        Q.dessiner_qr = dessiner_qr

    if hasattr(Q, "dessiner_qr_compact") and not getattr(Q.dessiner_qr_compact, "_releve", False):
        orig_c = Q.dessiner_qr_compact

        def dessiner_qr_compact(c, x, y, taille, *a, **k):
            r = orig_c(c, x, y, taille, *a, **k)
            if r:
                noter(c, x, y, taille)
            return r
        dessiner_qr_compact._releve = True
        Q.dessiner_qr_compact = dessiner_qr_compact


def _erode3(a):
    """Minimum 3×3 (épaissit les traits sombres), en 4 passes numpy — bien plus rapide que PIL."""
    import numpy as np
    h = a.copy()
    np.minimum(h[:, 1:], a[:, :-1], out=h[:, 1:]); np.minimum(h[:, :-1], a[:, 1:], out=h[:, :-1])
    v = h.copy()
    np.minimum(v[1:], h[:-1], out=v[1:]); np.minimum(v[:-1], h[1:], out=v[:-1])
    return v


def _dilate3(m):
    """Maximum 3×3 d'un masque booléen."""
    h = m.copy()
    h[:, 1:] |= m[:, :-1]; h[:, :-1] |= m[:, 1:]
    v = h.copy()
    v[1:] |= h[:-1]; v[:-1] |= h[1:]
    return v


def _usb_couleur(b, teinte=None, dpi=300, nb_couleurs=16, boites=None):
    import numpy as np
    import pypdfium2 as pdfium
    import pikepdf
    from PIL import Image, ImageFilter
    import impression_fluide as F
    C = None
    if teinte:
        C = np.array([int(teinte[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    out = pikepdf.new()
    with F.VERROU_PDFIUM:
        doc = pdfium.PdfDocument(b); n = len(doc)
    for i in range(n):
        with F.VERROU_PDFIUM:
            pg = doc[i]; W, H = pg.get_size()
            # 20/12 : rendu SANS lissage (bords francs) -> fichier 2× plus léger, invisible à l'impression
            bm = pg.render(scale=dpi / 72.0, no_smoothpath=True, no_smoothtext=True)
            a = bm.to_numpy()[:, :, 2::-1].copy(); bm.close(); pg.close()
        L = a.mean(2)
        brut = L.copy()
        noir = a.max(2) < 95          # vrai noir (les couleurs foncées — vert, bleu, rouge — ne comptent pas)
        noir_zone = _dilate3(noir)
        if C is not None:              # N&B éco recoloré : les gris prennent la couleur, le noir reste noir
            al = np.clip((255 - L) / (255 - 95) * 1.7, 0, 1)[..., None]
            t = (255 - al * (255 - C)).astype(np.uint8)
            a = np.where(noir_zone[..., None], a, t)
        e = _erode3(a)                                                       # traits du dessin épaissis
        garde = (e.max(2) < 95) & ~noir                                       # les chiffres ne grossissent pas
        e[garde] = a[garde]
        Le = e.mean(2)
        e[e.max(2) < 110] = 0                 # noir franc : chiffres et QR bien nets (seulement le gris très foncé)
        e[(Le > 225) & noir_zone] = 255       # blanc franc entre les modules du QR
        for (p, x0, y0, x1, y1) in (boites or ()):
            if p != i:
                continue
            s_ = dpi / 72.0; pad = (x1 - x0) * 0.06
            X0 = max(0, int((x0 - pad) * s_)); X1 = min(e.shape[1], int((x1 + pad) * s_) + 1)
            Y0 = max(0, int((H - y1 - pad) * s_)); Y1 = min(e.shape[0], int((H - y0 + pad) * s_) + 1)
            e[Y0:Y1, X0:X1] = np.where((brut[Y0:Y1, X0:X1] < 128)[..., None], 0, 255).astype(np.uint8)
        # 20/12 : palette tirée de l'ENCRE seulement (le blanc dominant ne vole plus les couleurs
        # des dessins pâles) : blanc + noir + les teintes vraiment présentes dans les traits
        encre = e[(e.min(2) < 245) & (e.max(2) > 110)]      # traits colorés ou gris (le noir est déjà réservé)
        if len(encre) > 200000:
            encre = encre[:: max(1, len(encre) // 200000)]
        if len(encre):
            pal_im = Image.fromarray(encre.reshape(1, -1, 3)).quantize(nb_couleurs - 2, method=Image.Quantize.MEDIANCUT,
                                                                        dither=Image.Dither.NONE)
            pp = [255, 255, 255, 0, 0, 0] + pal_im.getpalette()[:3 * (nb_couleurs - 2)]
        else:
            pp = [255, 255, 255, 0, 0, 0]
        pp += [255] * (768 - len(pp))
        ref = Image.new("P", (1, 1)); ref.putpalette(pp)
        im = Image.fromarray(e).quantize(palette=ref, dither=Image.Dither.NONE)
        pal = im.getpalette()[:3 * nb_couleurs]
        pal += [255] * (3 * nb_couleurs - len(pal))
        idx = np.array(im, np.uint8)
        bits = 8
        if nb_couleurs <= 16:          # 2 pixels par octet : fichier plus léger
            if idx.shape[1] % 2:
                idx = np.pad(idx, ((0, 0), (0, 1)))
            donnees = ((idx[:, 0::2] << 4) | (idx[:, 1::2] & 15)).astype(np.uint8)
            bits = 4
        else:
            donnees = idx
        img = pikepdf.Stream(out, zlib.compress(donnees.tobytes(), 9))
        img.Type = pikepdf.Name.XObject; img.Subtype = pikepdf.Name.Image
        img.Width = idx.shape[1]; img.Height = idx.shape[0]; img.BitsPerComponent = bits
        img.ColorSpace = pikepdf.Array([pikepdf.Name.Indexed, pikepdf.Name.DeviceRGB, nb_couleurs - 1,
                                        pikepdf.String(bytes(pal))])
        img.Filter = pikepdf.Name.FlateDecode
        page = out.add_blank_page(page_size=(W, H))
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=img))
        page.Contents = pikepdf.Stream(out, ("q %.3f 0 0 %.3f 0 0 cm /Im0 Do Q" % (W, H)).encode())
    with F.VERROU_PDFIUM:
        doc.close()
    o = io.BytesIO(); out.save(o)
    return o.getvalue()


def _fabriquer(tid, base, nom, feuilles, version, teinte, s0, qui, perso=None):
    t0 = time.time()
    a = _app()
    import impression_fluide as F
    from generators import securite as S

    def etat(**k):
        with _VERROU:
            _TACHES[tid].update(k)

    try:
        cpf = int(a.REGISTRE_JEUX[base + "_nb"]["cartes_par_feuille"])
        nb = feuilles * cpf
        ev = a._nouvel_evenement_id(base)
        _db().creer_evenement(evenement_id=ev, nom="RAME %s — %s" % (nom, datetime.now().strftime("%d/%m/%Y")),
                              identifiant=("rame-" + perso["_slug"]) if (perso or {}).get("_slug") else "rame-maison", programme=base + ("_couleur" if version == "multi" else "_nb"),
                              serie_min=s0, serie_max=s0 + nb - 1)
        with _db().get_db() as c:
            c.execute("UPDATE rames_qr SET evenement_id=?, serie_min=?, serie_max=? WHERE id=?", (ev, s0, s0 + nb - 1, tid))
        etat(etape="Fabrication des grilles avec leurs QR…", evenement=ev, serie_min=s0, serie_max=s0 + nb - 1)
        S.activer_mode_rapide(True); S.activer_sans_qr(False); S.activer_signature(False)
        _installer_releve_qr()
        _QR_LOCAL.boites = []
        try:
            prog = base + ("_couleur" if version == "multi" else "_nb")
            try:
                import qr_auto as _qa
                _rl = _qa.releve()
            except Exception:
                _rl = None
            if _rl is not None:
                with _rl:
                    pdf = a.generer_jeu(prog, nb, version == "multi", dict({"page_start": 1}, **(perso or {})), evenement_id=ev, serie_start=s0)
            else:
                pdf = a.generer_jeu(prog, nb, version == "multi", dict({"page_start": 1}, **(perso or {})), evenement_id=ev, serie_start=s0)
            b = pdf.getvalue() if hasattr(pdf, "getvalue") else pdf.read()
        finally:
            S.activer_mode_rapide(False)
            boites, _QR_LOCAL.boites = _QR_LOCAL.boites, None
        if not boites:
            # 🔳 20/12 : le dessin ne pose pas de QR -> on le met dans une CASE VIDE de chaque grille
            etat(etape="QR dans les cases vides…")
            try:
                import qr_auto
                b, nq, nsans = qr_auto.poser_qr_cases_vides(b, ev, boites=boites,
                                                            verrou=getattr(F, "VERROU_PDFIUM", None),
                                                            releve_textes=_rl.liste if _rl is not None else None,
                                                            serie_depart=s0, par_page=cpf)
                if nsans:
                    print("[RAMES] %s : %d billets sans case vide (pas de QR)" % (base, nsans))
            except Exception as e_q:
                print("[RAMES] QR cases vides impossible :", repr(e_q))
        etat(etape="Numéros de page…")
        b = F.fluidifier(b, version == "nb")
        deja = set()
        try:     # pages dont le n° est déjà dessiné (même si la page sort en image)
            deja = {p for (p, t, _b) in (_rl.liste if _rl is not None else []) if re.match(r"\s*page\s*\d+", t, re.I)}
        except Exception:
            pass
        b = _numeroter(b, 1, deja)
        etat(etape="Version clé USB…")
        if version == "nb":
            try:
                b = F.version_usb(b, zones_nettes=boites)
            except TypeError:          # ancienne version d'impression_fluide
                b = F.version_usb(b)
        else:
            b = _usb_couleur(b, teinte=teinte if version == "unie" else None, boites=boites)
        os.makedirs(_DOSSIER, exist_ok=True)
        fichier = os.path.join(_DOSSIER, "rame_%d.pdf" % tid)
        open(fichier, "wb").write(b)
        with _db().get_db() as c:
            c.execute("UPDATE rames_qr SET statut='prete', fichier=? WHERE id=?", (fichier, tid))
        etat(statut="prete", etape="Prête ✔", mo=round(len(b) / 1048576.0, 1), duree=int(time.time() - t0))
    except Exception as e:
        print("[RAMES] échec", tid, repr(e))
        with _db().get_db() as c:
            c.execute("UPDATE rames_qr SET statut='echec', message=? WHERE id=?", (repr(e)[:300], tid))
        etat(statut="echec", etape="Échec : " + repr(e)[:200])


def _nettoyer():
    """Garde les fichiers 7 jours (le volume n'est pas infini)."""
    try:
        lim = time.time() - 7 * 86400
        for f in os.listdir(_DOSSIER):
            p = os.path.join(_DOSSIER, f)
            if os.path.getmtime(p) < lim:
                os.remove(p)
    except Exception:
        pass


_SUFFIXES = ("_couleur", "_nb", "_classic", "_canva", "_myst", "_smo", "_casino", "_marathon",
             "_bonus", "_2s", "_4series", "_3series", "_2series")


def jeu_caller_pour(programme):
    """Trouve le jeu du CALLER qui correspond au programme d'une soirée
    (ex. « kea_nb » -> « kea », « ohana75_2s_couleur » -> « ohana75 »)."""
    import app as a
    plages = getattr(a, "_PLAGES_CALLER", {}) or {}
    base = (programme or "").strip().lower()
    vus = []
    while base and base not in vus:
        vus.append(base)
        if base in plages:
            return base
        for suf in _SUFFIXES:
            if base.endswith(suf):
                base = base[: -len(suf)]
                break
        else:
            break
    cands = [k for k in plages if (programme or "").lower().startswith(k)]
    return max(cands, key=len) if cands else ""


@bp.route("/rames/api/jeu-caller/<ev>")
def api_jeu_caller(ev):
    """🎱 20/12 : le QR d'un carton ouvre le CALLER déjà réglé sur le bon jeu."""
    try:
        import database as db
        e = db.get_evenement(ev) or {}
    except Exception:
        e = {}
    prog = (e.get("programme") if isinstance(e, dict) else "") or ""
    return jsonify({"jeu": jeu_caller_pour(prog), "programme": prog,
                    "nom": (e.get("nom") if isinstance(e, dict) else "") or ""})


# 📲 20/12 (Maeva) : le CALLER s'installe comme une APPLICATION sur Android
# (Chrome -> « Installer l'application »). C'est la version test avant le Play Store.
_ICONE_APP = {192: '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', 512: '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'}


@bp.route("/caller-app/manifest.json")
def caller_app_manifest():
    rep = jsonify({
        "id": "/caller",
        "name": "MANAPRINT CALLER",
        "short_name": "CALLER",
        "description": "Le tirage des boules MANAPRINT : imprévisible, horodaté, avec annonce des gagnants.",
        "start_url": "/caller",
        "scope": "/caller",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#1a0630",
        "theme_color": "#1a0630",
        "lang": "fr",
        "icons": [
            {"src": "/caller-app/icone-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/caller-app/icone-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        ],
    })
    rep.headers["Content-Type"] = "application/manifest+json"
    return rep


@bp.route("/caller-app/icone-<int:taille>.png")
def caller_app_icone(taille):
    import base64
    from flask import Response
    b = _ICONE_APP.get(taille) or _ICONE_APP[512]
    rep = Response(base64.b64decode(b), mimetype="image/png")
    rep.headers["Cache-Control"] = "public, max-age=604800"
    return rep


_SW_APP = """// MANAPRINT CALLER (application) : passe tout au réseau, rien en cache —
// le tirage est fait par le serveur, il doit toujours être frais.
self.addEventListener("install", function (e) { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) { });
"""


@bp.route("/caller-app/sw.js")
def caller_app_sw():
    from flask import Response
    rep = Response(_SW_APP, mimetype="application/javascript")
    rep.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    rep.headers["Service-Worker-Allowed"] = "/caller"
    return rep


# 📲 20/12 : PLAY STORE — page de confidentialité + lien de confiance Android
_CONFIDENTIALITE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MANAPRINT CALLER — Politique de confidentialité</title>
<style>body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:720px;margin:0 auto;padding:24px;line-height:1.6;color:#1f2937}
h1{font-size:1.5rem}h2{font-size:1.1rem;margin-top:1.6rem}</style></head><body>
<h1>MANAPRINT CALLER — Politique de confidentialité</h1>
<p>Dernière mise à jour : 20 décembre 2026.</p>
<p>MANAPRINT CALLER est une application de tirage de boules de bingo éditée par EI TUKEA IMPORT
(Papeete, Polynésie française). Cette page explique quelles données l'application utilise.</p>
<h2>Aucun compte, aucune publicité</h2>
<p>L'application ne demande ni inscription, ni nom, ni adresse e-mail. Elle n'affiche aucune publicité
et ne contient aucun outil de suivi publicitaire.</p>
<h2>Données traitées</h2>
<ul>
<li><b>Tirage des boules</b> : chaque boule est tirée par notre serveur et enregistrée (numéro, heure,
identifiant de partie) pour servir de preuve en cas de contestation. Ces données ne permettent pas
d'identifier une personne.</li>
<li><b>Vérification d'un carton</b> : quand vous scannez le QR code d'un carton, son numéro de série et
son code sont envoyés à notre serveur pour dire s'il est authentique. Un carton validé comme gagnant
est marqué « réclamé ».</li>
<li><b>Caméra</b> : la caméra sert uniquement à lire le QR code d'un carton, sur votre téléphone.
Aucune image n'est enregistrée ni envoyée.</li>
<li><b>Réglages</b> : vos choix (voix, langue, programme de la soirée) restent enregistrés sur votre
téléphone uniquement.</li>
</ul>
<h2>Partage</h2>
<p>Nous ne vendons ni ne partageons aucune donnée. Les données de tirage et de vérification sont
hébergées par notre prestataire d'hébergement pour faire fonctionner le service.</p>
<h2>Contact</h2>
<p>EI TUKEA IMPORT — Papeete, Polynésie française — Tél. 89 22 23 05 — site : manaprint.app</p>
</body></html>"""


@bp.route("/caller-app/confidentialite")
def caller_app_confidentialite():
    from flask import Response
    return Response(_CONFIDENTIALITE, mimetype="text/html")


def _android_conf():
    try:
        with _db().get_db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS android_app (id INTEGER PRIMARY KEY, paquet TEXT, empreinte TEXT)")
            r = c.execute("SELECT paquet, empreinte FROM android_app WHERE id=1").fetchone()
            return (r[0], r[1]) if r else ("", "")
    except Exception:
        return ("", "")


@bp.route("/.well-known/assetlinks.json")
def assetlinks():
    """Lien de confiance entre l'application Android et manaprint.app
    (sans lui, l'application s'ouvrirait avec une barre d'adresse)."""
    paquet, empreinte = _android_conf()
    if not paquet or not empreinte:
        return jsonify([])
    emp = [e.strip().upper() for e in empreinte.replace("\n", ",").split(",") if e.strip()]
    return jsonify([{"relation": ["delegate_permission/common.handle_all_urls"],
                     "target": {"namespace": "android_app", "package_name": paquet,
                                "sha256_cert_fingerprints": emp}}])


@bp.route("/caller-app/android", methods=["GET", "POST"])
def caller_app_android():
    """Page admin : coller ici le nom du paquet et l'empreinte SHA-256 donnés par PWABuilder."""
    if not session.get("admin"):
        return redirect("/")
    msg = ""
    if request.method == "POST":
        paquet = (request.form.get("paquet") or "").strip()
        emp = (request.form.get("empreinte") or "").strip()
        if not re.fullmatch(r"[a-zA-Z][\w]*(\.[a-zA-Z][\w]*)+", paquet):
            msg = "❌ Nom du paquet invalide (exemple : app.manaprint.caller)."
        elif not re.fullmatch(r"([0-9A-Fa-f]{2}:){31}[0-9A-Fa-f]{2}(\s*,\s*([0-9A-Fa-f]{2}:){31}[0-9A-Fa-f]{2})*", emp):
            msg = "❌ Empreinte invalide : 32 paires séparées par « : » (ex. AB:CD:…)."
        else:
            with _db().get_db() as c:
                c.execute("CREATE TABLE IF NOT EXISTS android_app (id INTEGER PRIMARY KEY, paquet TEXT, empreinte TEXT)")
                c.execute("INSERT OR REPLACE INTO android_app (id, paquet, empreinte) VALUES (1, ?, ?)", (paquet, emp))
            msg = "✅ Enregistré. Vérifie : manaprint.app/.well-known/assetlinks.json"
    paquet, emp = _android_conf()
    import html as _h
    from flask import Response
    return Response("""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Application Android — CALLER</title></head>
<body style="font-family:system-ui;max-width:640px;margin:0 auto;padding:20px">
<h2>📲 Application Android — lien de confiance</h2>
<p>Colle ici ce que PWABuilder t'a donné (fichier <b>assetlinks.json</b> du dossier téléchargé) :</p>
<form method="post">
<label>Nom du paquet (package_name)<br><input name="paquet" value="%s" style="width:100%%;padding:10px;font-size:1rem"></label><br><br>
<label>Empreinte SHA-256 (sha256_cert_fingerprints)<br><textarea name="empreinte" rows="3" style="width:100%%;padding:10px;font-size:.9rem">%s</textarea></label><br><br>
<button style="padding:12px 20px;font-size:1rem;background:#16a34a;color:#fff;border:0;border-radius:10px">Enregistrer</button>
</form><p>%s</p>
<p style="color:#64748b;font-size:.9rem">Si Google Play signe lui-même l'application, ajoute aussi son empreinte
(Play Console → Configuration → Intégrité de l'application → certificat de signature), séparée par une virgule.</p>
</body></html>""" % (_h.escape(paquet), _h.escape(emp), _h.escape(msg)), mimetype="text/html")


@bp.route("/V/<ev>/<int:serie>/<code>")
def qr_compact(ev, serie, code):
    """Les QR compacts (KEA, QUINES 90…) écrivent l'adresse en majuscules :
    on renvoie vers la page de vérification habituelle."""
    return redirect("/v/%s/%06d/%s" % (ev, serie, code))


@bp.route("/rames/api/fabriquer", methods=["POST"])
def api_fabriquer():
    if not _acces():
        return jsonify({"ok": False, "message": "Connexion requise"}), 403
    part = _partenaire()
    d = request.get_json(force=True, silent=True) or {}
    jeux = {b: (n, c) for b, n, c in _jeux()}
    base = d.get("jeu")
    if base not in jeux or (part and base in _interdits(part)):
        return jsonify({"ok": False, "message": "Jeu inconnu"}), 400
    try:
        feuilles = max(1, min(1500, int(d.get("feuilles") or 500)))
    except Exception:
        return jsonify({"ok": False, "message": "Nombre de feuilles invalide"}), 400
    version = d.get("version") if d.get("version") in ("nb", "unie", "multi") else "nb"
    teinte = d.get("couleur") or ""
    if version == "unie" and not re.match(r"^#[0-9A-Fa-f]{6}$", teinte):
        return jsonify({"ok": False, "message": "Choisis une couleur"}), 400
    if version == "multi" and (base + "_couleur") not in _app().REGISTRE_JEUX:
        return jsonify({"ok": False, "message": "Ce jeu n'a pas de version couleur"}), 400
    try:
        s0 = int(d.get("serie") or 0) or _serie_suivante(base)
    except Exception:
        s0 = _serie_suivante(base)
    # jamais de doublon : une série déjà sortie pour ce jeu (ou sous 136001) → suite automatique
    try:
        _fin = s0 + feuilles * jeux[base][1] - 1
        with _db().get_db() as _c:
            _deja = _c.execute("SELECT COUNT(*) FROM rames_qr WHERE programme=? AND statut<>'echec' "
                               "AND serie_min <= ? AND serie_max >= ?", (base, _fin, s0)).fetchone()[0]
        if s0 < SERIE_PLANCHER or _deja:
            s0 = _serie_suivante(base)
    except Exception:
        pass
    nom = jeux[base][0]
    _init_table(); _nettoyer()
    qui = session.get("prenom") or session.get("livraison_prenom") or "gestion"
    perso = None
    if part:
        fiche = _app().PARTENAIRES[part]
        qui = fiche.get("nom") or part
        perso = {"_slug": part,
                 "nom_evenement": (d.get("titre") or "").strip()[:40] or fiche.get("enseigne_pdf") or fiche.get("nom") or "",
                 "telephone": (d.get("tel") or "").strip()[:24] or fiche.get("tel_pdf") or fiche.get("tel") or ""}
    with _db().get_db() as c:
        cur = c.execute("INSERT INTO rames_qr (cree_le, qui, programme, nom, version, feuilles, serie_min, serie_max, partenaire, prix_feuille) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), qui, base, nom,
                         version + ((" " + teinte) if version == "unie" else ""), feuilles, s0,
                         s0 + feuilles * jeux[base][1] - 1, part, _prix_rame(part, base)))
        tid = cur.lastrowid
    with _VERROU:
        _TACHES[tid] = {"statut": "en_cours", "etape": "Démarrage…", "debut": time.time()}
    threading.Thread(target=_fabriquer, args=(tid, base, nom, feuilles, version, teinte, s0, qui, perso), daemon=True).start()
    return jsonify({"ok": True, "id": tid})


@bp.route("/rames/api/liste")
def api_liste():
    if not _acces():
        return jsonify({"ok": False}), 403
    _init_table()
    part = _partenaire()
    with _db().get_db() as c:
        if part:
            rows = [dict(r) for r in c.execute("SELECT * FROM rames_qr WHERE partenaire=? ORDER BY id DESC LIMIT 60",
                                                (part,)).fetchall()]
        else:
            rows = [dict(r) for r in c.execute("SELECT * FROM rames_qr ORDER BY id DESC LIMIT 60").fetchall()]
    for r in rows:
        t = _TACHES.get(r["id"]) or {}
        if r["statut"] == "en_cours" and not t:
            r["statut"] = "echec"; r["message"] = "interrompue (redémarrage du site) — relance-la"
        r["etape"] = t.get("etape", ""); r["mo"] = t.get("mo")
        r["dispo"] = bool(r.get("fichier") and os.path.exists(r["fichier"]))
        r.pop("fichier", None)
    return jsonify({"ok": True, "rames": rows})


@bp.route("/rames/api/jeux")
def api_jeux():
    if not _acces():
        return jsonify({"ok": False}), 403
    _init_table()
    a = _app()
    part = _partenaire()
    interdits = _interdits(part) if part else set()
    return jsonify({"ok": True, "couleurs": COULEURS, "partenaire": _fiche_partenaire(part), "jeux": [
        {"id": b, "nom": n, "cpf": c, "couleur": (b + "_couleur") in a.REGISTRE_JEUX, "suivante": _serie_suivante(b),
         "qr": b in JEUX_AVEC_QR, "gratuit": _prix_rame(part, b) == 0}
        for b, n, c in _jeux() if b not in interdits]})


@bp.route("/rames/telecharger/<int:tid>")
def telecharger(tid):
    if not _acces():
        return redirect("/rames")
    part = _partenaire()
    _init_table()
    with _db().get_db() as c:
        r = c.execute("SELECT * FROM rames_qr WHERE id=?", (tid,)).fetchone()
    if r and part and r["partenaire"] != part:
        r = None                                  # un partenaire ne télécharge que SES rames
    if not r or not r["fichier"] or not os.path.exists(r["fichier"]):
        return "Fichier introuvable (les rames sont gardées 7 jours).", 404
    if part and not r["telecharge_le"]:
        # 🧾 compté au 1er téléchargement (1 F la feuille) ; re-télécharger est gratuit
        with _db().get_db() as c:
            c.execute("UPDATE rames_qr SET telecharge_le=?, mois=? WHERE id=? AND telecharge_le IS NULL",
                      (_tahiti_now().isoformat(timespec="seconds"), _tahiti_now().strftime("%Y-%m"), tid))
    nom = "%s_%s_%d_feuilles_%06d-%06d.pdf" % (re.sub(r"[^A-Z0-9]+", "_", r["nom"].upper()).strip("_")[:40],
                                              r["version"].split()[0].upper().replace("NB", "NB").replace("UNIE", "COULEUR"),
                                              r["feuilles"], r["serie_min"], r["serie_max"] or 0)
    return send_file(r["fichier"], mimetype="application/pdf", as_attachment=True, download_name=nom)


_PAGE = r"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Rames MANAPRINT</title>
<style>
body{font-family:system-ui,-apple-system,sans-serif;background:#f6f1e7;margin:0;color:#17201f}
.w{max-width:720px;margin:auto;padding:18px}
h1{font-size:24px;color:#0e5c63;margin:6px 0 4px}.sous{color:#566;margin:0 0 16px;font-size:14px}
.c{background:#fff;border-radius:16px;padding:18px;box-shadow:0 2px 10px #0001;margin-bottom:16px}
label{display:block;font-weight:700;margin:12px 0 6px}
select,input{width:100%;font-size:17px;padding:12px;border:1.5px solid #c9d3d2;border-radius:10px;box-sizing:border-box;background:#fff}
.ver{display:flex;gap:8px;flex-wrap:wrap}.ver button{flex:1;min-width:120px;padding:12px;border-radius:10px;border:2px solid #0e5c63;background:#fff;color:#0e5c63;font-weight:700;font-size:15px;cursor:pointer}
.ver button.on{background:#0e5c63;color:#fff}
.nbf{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}.nbf button{padding:9px 12px;border-radius:999px;border:2px solid #0e5c63;background:#fff;color:#0e5c63;font-weight:700;font-size:14px;cursor:pointer}
.nbf button.on{background:#0e5c63;color:#fff}
.pal{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.pal span{width:44px;height:44px;border-radius:50%;cursor:pointer;border:3px solid #fff;box-shadow:0 0 0 1px #ccc}
.pal span.on{box-shadow:0 0 0 3px #17201f}
.go{width:100%;margin-top:18px;padding:16px;font-size:18px;font-weight:800;background:#0e5c63;color:#fff;border:0;border-radius:12px;cursor:pointer}
.go:disabled{opacity:.5}.info{font-size:13px;color:#566;margin-top:6px}
.r{display:flex;justify-content:space-between;gap:10px;align-items:center;border-top:1px solid #eee;padding:12px 0}
.r:first-child{border-top:0}.r b{font-size:15px}.r small{color:#566;display:block;margin-top:2px}
.dl{background:#16a34a;color:#fff;text-decoration:none;padding:10px 14px;border-radius:10px;font-weight:700;white-space:nowrap}
.enc{color:#b45309;font-weight:700;white-space:nowrap}.ko{color:#dc2626;font-weight:700}
</style></head><body><div class="w">
<h1>🖨️ Rames avec QR</h1>
<p class="sous">Un QR signé sur chaque grille → il ouvre le caller et vérifie le carton. Un seul fichier, mode rapide, prêt pour la clé USB.</p>
<div class="c" id="cpart" style="display:none;border:2px solid #9b2fe0">
<div style="display:flex;justify-content:space-between;gap:10px;align-items:center"><b id="pnom" style="font-size:17px;color:#6d28d9"></b><a href="/rames/deconnexion" class="info">Se déconnecter</a></div>
<div class="info" style="margin-top:6px">🧾 <b>1 F la feuille téléchargée</b> — une seule facture le dernier jour du mois, envoyée par email. Re-télécharger une rame est gratuit.</div>
<div id="pcpt" style="margin-top:8px;font-size:16px"></div>
<label for="ptitre">Nom sur les cartons</label><input id="ptitre" maxlength="40">
<label for="ptel">Téléphone sur les cartons</label><input id="ptel" maxlength="24" inputmode="tel">
</div>
<div class="c" id="cgest" style="display:none"><b>🤝 Partenaires — compteur du mois</b> <span class="info" id="gmois"></span>
<div id="glignes" style="margin-top:8px"></div>
<div class="info" style="margin-top:8px">Les factures (EI TUKEA IMPORT, 1 F la feuille) partent toutes seules le dernier jour du mois à 20 h, au partenaire avec une copie pour vous.</div>
<div id="gfact" style="margin-top:6px"></div></div>
<div class="c">
<label for="jeu">Jeu <span class="info">(✅ = QR sur chaque grille)</span></label>
<div style="display:flex;gap:6px;margin-bottom:8px"><input id="cherche" type="search" placeholder="🔎 Rechercher un jeu (ex. KEA, OHANA, 90…)" autocomplete="off" style="flex:1;margin:0">
<button type="button" id="bcherche" style="padding:0 16px;border-radius:10px;border:2px solid #0e5c63;background:#0e5c63;color:#fff;font-weight:700;cursor:pointer">Rechercher</button></div>
<div class="info" id="nbtrouves" style="margin:-4px 0 6px"></div>
<select id="jeu"></select>
<label for="fe">Nombre de feuilles</label>
<div class="nbf" id="nbf"></div>
<input id="fe" type="number" min="1" max="1500" value="500" inputmode="numeric" placeholder="ou un autre nombre">
<label>Version</label>
<div class="ver"><button data-v="nb" class="on">⚫ Noir & blanc</button><button data-v="unie">🎨 Une couleur</button><button data-v="multi">🌈 Multicouleur</button></div>
<div id="palb" style="display:none"><div class="pal" id="pal"></div></div>
<div id="bse"><label for="se">Série de départ</label><input id="se" type="number" min="1" inputmode="numeric"></div>
<div class="info" id="inf"></div>
<button class="go" id="go">Fabriquer la rame</button>
</div>
<div class="c"><b>Rames fabriquées</b> <span class="info">(gardées 7 jours)</span><div id="li" style="margin-top:8px"></div></div>
</div>
<script>
let J={},V='nb',C='',CO=[];
const $=s=>document.querySelector(s);
function inf(){const j=J[$('#jeu').value];if(!j)return;const f=+$('#fe').value||0,s=+$('#se').value||j.suivante;
 $('#inf').textContent=j.cpf+' grilles par feuille → séries '+String(s).padStart(6,'0')+' à '+String(s+f*j.cpf-1).padStart(6,'0');
 $('#inf').innerHTML+=j.qr?'<br>✅ QR de vérification sur chaque grille':'<br><b style="color:#b45309">⚠️ Ce jeu n’a pas encore son QR : la rame sortira sans QR.</b>';
 document.querySelector('[data-v=multi]').disabled=!j.couleur;}
let P=null;
const fF=n=>Number(n||0).toLocaleString('fr-FR').replace(/\u202f|\u00a0/g,' ');
function compteur(){fetch('/rames/api/compteur').then(r=>r.json()).then(d=>{if(!d.ok)return;
 if(P){const l=d.lignes[0]||{feuilles:0,rames:0,montant:0};
  $('#pcpt').innerHTML='Ce mois-ci : <b>'+fF(l.feuilles)+' feuilles</b> payantes → <b>'+fF(l.montant)+' F</b>'+(l.gratuites?'<br>🎁 + '+fF(l.gratuites)+' feuilles de vos jeux, gratuites':'');}
 else{$('#cgest').style.display='block';$('#gmois').textContent='('+d.mois+')';
  $('#glignes').innerHTML=d.lignes.map(l=>'<div class="r"><div><b>'+l.nom+'</b><small>'+l.rames+' rame(s)'+(l.gratuites?' · 🎁 '+fF(l.gratuites)+' f. gratuites (ses jeux)':'')+'</small></div><b>'+fF(l.feuilles)+' f. = '+fF(l.montant)+' F</b></div>').join('')||'<div class="info">Aucune feuille partenaire téléchargée ce mois-ci.</div>';
  $('#gfact').innerHTML=d.factures.length?'<div class="info">Dernières factures : '+d.factures.slice(0,8).map(x=>x.partenaire+' '+x.mois+' ('+fF(x.feuilles)+' f.)').join(' · ')+'</div>':'';}});}
fetch('/rames/api/jeux').then(r=>r.json()).then(d=>{if(!d.ok){location.href='/rames';return}
 P=d.partenaire||null;
 if(P){$('#cpart').style.display='block';$('#pnom').textContent='🤝 '+P.nom;$('#ptitre').value=P.enseigne||'';$('#ptel').value=P.tel||'';$('#bse').style.display='none';}
 compteur();setInterval(compteur,15000);
 CO=d.couleurs;$('#jeu').innerHTML=d.jeux.map(j=>{J[j.id]=j;return '<option value="'+j.id+'">'+(j.qr?'✅ ':'')+j.nom+'</option>'}).join('');
 $('#pal').innerHTML=CO.map(c=>'<span title="'+c[0]+'" data-c="'+c[1]+'" style="background:'+c[1]+'"></span>').join('');
 document.querySelectorAll('#pal span').forEach(s=>s.onclick=()=>{C=s.dataset.c;document.querySelectorAll('#pal span').forEach(x=>x.classList.toggle('on',x===s))});
 $('#jeu').onchange=()=>{$('#se').value=J[$('#jeu').value].suivante;inf();if(P&&J[$('#jeu').value].gratuit)$('#inf').innerHTML+='<br><b style="color:#16a34a">🎁 Votre jeu : rame GRATUITE</b>'};$('#jeu').onchange();
 /* 20/12 (Maeva) : bouton Rechercher — ne garde dans la liste que les jeux qui correspondent */
 const TOUS=d.jeux.slice(), sa=t=>(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 function chercher(){const q=sa($('#cherche').value.trim()),av=$('#jeu').value;
  const l=q?TOUS.filter(j=>sa(j.nom).includes(q)||sa(j.id).includes(q)):TOUS;
  $('#jeu').innerHTML=l.map(j=>'<option value="'+j.id+'">'+(j.qr?'✅ ':'')+j.nom+'</option>').join('');
  $('#nbtrouves').textContent=q?(l.length?l.length+' jeu(x) trouvé(s)':'Aucun jeu trouvé'):'';
  if(l.some(j=>j.id===av))$('#jeu').value=av;
  if(l.length)$('#jeu').onchange();}
 $('#bcherche').onclick=chercher;$('#cherche').addEventListener('input',chercher);
 $('#cherche').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();chercher()}});
});
$('#fe').oninput=inf;$('#se').oninput=inf;
/* 20/12 (Maeva) : les quantités en un clic */
[25,50,75,100,125,150,200,250,300,400,500,1000,1500].forEach(n=>{const b=document.createElement('button');b.type='button';b.textContent=n;
 b.onclick=()=>{$('#fe').value=n;$('#fe').dispatchEvent(new Event('input'));marqueNb()};$('#nbf').appendChild(b)});
function marqueNb(){const v=+$('#fe').value;document.querySelectorAll('#nbf button').forEach(b=>b.classList.toggle('on',+b.textContent===v))}
$('#fe').addEventListener('input',marqueNb);marqueNb();
document.querySelectorAll('.ver button').forEach(b=>b.onclick=()=>{V=b.dataset.v;document.querySelectorAll('.ver button').forEach(x=>x.classList.toggle('on',x===b));$('#palb').style.display=V=='unie'?'block':'none'});
$('#go').onclick=()=>{if(V=='unie'&&!C){alert('Choisis une couleur');return}$('#go').disabled=true;
 fetch('/rames/api/fabriquer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jeu:$('#jeu').value,feuilles:$('#fe').value,version:V,couleur:C,serie:P?'':$('#se').value,titre:P?$('#ptitre').value:'',tel:P?$('#ptel').value:''})})
 .then(r=>r.json()).then(d=>{$('#go').disabled=false;if(!d.ok){alert(d.message);return}liste();
  const j=J[$('#jeu').value];j.suivante=(+$('#se').value)+(+$('#fe').value)*j.cpf;$('#se').value=j.suivante;inf();});};
function liste(){fetch('/rames/api/liste').then(r=>r.json()).then(d=>{if(!d.ok)return;
 $('#li').innerHTML=d.rames.map(r=>{const v=r.version.startsWith('nb')?'N&B':r.version.startsWith('multi')?'Multicouleur':'Couleur';
  const s=(r.serie_max?String(r.serie_min).padStart(6,'0')+' → '+String(r.serie_max).padStart(6,'0'):'');
  const a=r.statut=='prete'&&r.dispo?'<a class="dl" href="/rames/telecharger/'+r.id+'" onclick="setTimeout(compteur,2500)">⬇ PDF'+(P&&!r.telecharge_le?(r.prix_feuille===0?' (gratuit)':' ('+fF(r.feuilles*(r.prix_feuille==null?1:r.prix_feuille))+' F)'):'')+'</a>':r.statut=='en_cours'?'<span class="enc">⏳ '+(r.etape||'')+'</span>':r.statut=='echec'?'<span class="ko">Échec</span>':'<span class="info">expirée</span>';
  return '<div class="r"><div><b>'+r.nom+'</b> · '+r.feuilles+' f. · '+v+'<small>'+s+(r.evenement_id?' · QR '+r.evenement_id:'')+(r.message?' · '+r.message:'')+'</small></div>'+a+'</div>'}).join('')||'<div class="info">Aucune rame pour l’instant.</div>';});}
liste();setInterval(liste,5000);
</script></body></html>"""


@bp.route("/rames")
def page():
    if not _acces():
        return _PAGE_CONNEXION
    return _PAGE


# ═══ 🤝 20/12 — partenaires : fiche, compteur du mois, facture du dernier jour du mois ═══════════
def _tahiti_now():
    from datetime import timedelta, timezone
    return datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=10)


def _interdits(part):
    a = _app()
    out = set(getattr(a, "JEUX_INTERDITS", {}).get(part, ()) or ())
    return out


def _fiche_partenaire(part):
    if not part:
        return None
    f = _app().PARTENAIRES.get(part, {})
    return {"slug": part, "nom": f.get("nom", part), "enseigne": f.get("enseigne_pdf") or f.get("nom", part),
            "tel": f.get("tel_pdf") or f.get("tel", ""), "prix": PRIX_FEUILLE_PARTENAIRE}


def _compteur(part=None, mois=None):
    """{slug: feuilles} des rames téléchargées (non encore facturées) pour ce mois."""
    _init_table()
    mois = mois or _tahiti_now().strftime("%Y-%m")
    q = ("SELECT partenaire, SUM(CASE WHEN COALESCE(prix_feuille,1)>0 THEN feuilles ELSE 0 END) AS f, "
         "SUM(CASE WHEN COALESCE(prix_feuille,1)>0 THEN 0 ELSE feuilles END) AS g, "
         "SUM(feuilles*COALESCE(prix_feuille,1)) AS m, COUNT(*) AS n FROM rames_qr WHERE partenaire IS NOT NULL "
         "AND telecharge_le IS NOT NULL AND mois=?")
    args = [mois]
    if part:
        q += " AND partenaire=?"; args.append(part)
    q += " GROUP BY partenaire"
    with _db().get_db() as c:
        return {r["partenaire"]: {"feuilles": int(r["f"] or 0), "gratuites": int(r["g"] or 0), "montant": int(round(r["m"] or 0)),
                                  "rames": int(r["n"] or 0)} for r in c.execute(q, args)}


@bp.route("/rames/api/compteur")
def api_compteur():
    if not _acces():
        return jsonify({"ok": False}), 403
    part = _partenaire()
    mois = _tahiti_now().strftime("%Y-%m")
    cpt = _compteur(part, mois)
    a = _app()
    lignes = [{"slug": s, "nom": a.PARTENAIRES.get(s, {}).get("nom", s), "feuilles": v["feuilles"], "rames": v["rames"],
               "gratuites": v["gratuites"], "montant": v["montant"]} for s, v in sorted(cpt.items())]
    with _db().get_db() as c:
        fact = [dict(r) for r in c.execute("SELECT * FROM rames_factures ORDER BY mois DESC LIMIT 24").fetchall()]
    if part:
        fact = [x for x in fact if x["partenaire"] == part]
    return jsonify({"ok": True, "mois": mois, "prix": PRIX_FEUILLE_PARTENAIRE, "lignes": lignes, "factures": fact})


def _alerte_equipe(sujet, texte):
    """🔔 Copie à l'équipe (mêmes adresses que les alertes MANA DEVIS)."""
    try:
        import facturation as fac
        import livraison as liv
        dest = fac._destinataires_alertes()
        if not dest or not liv.SMTP_USER or not liv.SMTP_PASS:
            return
        import smtplib
        from email.message import EmailMessage
        m = EmailMessage()
        m["Subject"] = sujet
        m["From"] = "MANAPRINT <%s>" % liv.SMTP_USER
        m["To"] = ", ".join(dest)
        m.set_content(texte)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s_:
            s_.login(liv.SMTP_USER, liv.SMTP_PASS)
            s_.send_message(m)
    except Exception as e:
        print("[RAMES] copie équipe :", repr(e))


_MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
            "octobre", "novembre", "décembre"]


def facturer_mois(mois, envoyer=True):
    """Une facture EI TUKEA IMPORT par partenaire pour les rames téléchargées ce mois-là.
    Chaque (partenaire, mois) n'est facturé qu'UNE fois (verrou en base, sûr même à plusieurs serveurs)."""
    import secrets
    from datetime import timedelta
    import facturation as fac
    import livraison as liv
    _init_table()
    fac.init_tables()
    a = _app()
    faites = []
    with _db().get_db() as c:
        parts = [r["partenaire"] for r in c.execute(
            "SELECT DISTINCT partenaire FROM rames_qr WHERE partenaire IS NOT NULL AND telecharge_le IS NOT NULL "
            "AND mois=? AND facture_id IS NULL", (mois,))]
        # 🎁 les rames gratuites (créations du partenaire) ne vont jamais sur la facture
        c.execute("UPDATE rames_qr SET facture_id=0 WHERE partenaire IS NOT NULL AND telecharge_le IS NOT NULL "
                  "AND mois=? AND facture_id IS NULL AND prix_feuille=0", (mois,))
    for part in parts:
        try:
            with _db().get_db() as c:
                try:
                    c.execute("INSERT INTO rames_factures (partenaire, mois, cree_le) VALUES (?,?,?)",
                              (part, mois, datetime.now().isoformat(timespec="seconds")))
                except Exception:
                    continue                      # déjà facturé (ou en cours ailleurs)
                rows = c.execute("SELECT nom, version, COALESCE(prix_feuille,1) AS prix, SUM(feuilles) AS f, COUNT(*) AS n FROM rames_qr "
                                 "WHERE partenaire=? AND mois=? AND telecharge_le IS NOT NULL AND facture_id IS NULL "
                                 "AND COALESCE(prix_feuille,1)>0 "
                                 "GROUP BY nom, version, COALESCE(prix_feuille,1) ORDER BY nom", (part, mois)).fetchall()
            if not rows:
                with _db().get_db() as c:
                    c.execute("DELETE FROM rames_factures WHERE partenaire=? AND mois=? AND facture_id IS NULL", (part, mois))
                continue
            fiche = a.PARTENAIRES.get(part, {})
            an, mo = mois.split("-")
            lib_mois = "%s %s" % (_MOIS_FR[int(mo) - 1], an)
            lignes = []
            for r in rows:
                v = (r["version"] or "nb").split()[0]
                v = {"nb": "N&B", "unie": "une couleur", "multi": "multicouleur"}.get(v, v)
                fe, px = int(r["f"] or 0), float(r["prix"] or PRIX_FEUILLE_PARTENAIRE)
                if px == int(px):
                    lignes.append({"designation": "%s — PDF %s (%d rame%s)" % (r["nom"], v, r["n"], "s" if r["n"] > 1 else ""),
                                   "qte": fe, "prix": int(px), "taux": 16, "_f": fe})
                else:
                    # 🎨 23/12 : STUDIO à 0,5 F la feuille → une ligne au montant arrondi au franc
                    lignes.append({"designation": "%s — PDF %s : %d feuilles à %s F (%d production%s)" % (
                                       r["nom"], v, fe, ("%g" % px).replace(".", ","), r["n"], "s" if r["n"] > 1 else ""),
                                   "qte": 1, "prix": int(fe * px + 0.5), "taux": 16, "_f": fe})
            total_f = sum(l.pop("_f") for l in lignes)
            with fac._db() as c:
                code = secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")
                today = fac._aujourdhui()
                cur = c.execute(
                    "INSERT INTO fac_documents (code, type, entite, statut, date, echeance, objet, client, telephone, email,"
                    " saisie, notes, a_livrer, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (code, "facture", ENTITE_FACTURE_PARTENAIRES, "brouillon", today,
                     (fac._tahiti() + timedelta(days=15)).strftime("%Y-%m-%d"),
                     "PDF MANAPRINT téléchargés — %s" % lib_mois, fiche.get("nom", part), fiche.get("tel", ""),
                     fiche.get("email", ""), "ttc",
                     "PDF MANAPRINT — %d feuilles (rames du catalogue : %d F la feuille ; créations MANA PRINT STUDIO : "
                     "0,5 F la feuille)" % (total_f, PRIX_FEUILLE_PARTENAIRE),
                     0, liv._maintenant(), "MANAPRINT", liv._maintenant()))
                did = cur.lastrowid
                fac._enregistrer_lignes(c, did, lignes)
                fac._maj_totaux(c, did)
                num = fac._numero_suivant(c, ENTITE_FACTURE_PARTENAIRES, "facture", today[:4])
                c.execute("UPDATE fac_documents SET numero=?, statut='emise', emis_le=?, emis_par=? WHERE id=?",
                          (num, liv._maintenant(), "MANAPRINT", did))
                fac._journal(c, did, "📄 Facture du mois (%s) émise sous le n° %s — Rames MANAPRINT" % (lib_mois, num))
                ttc = c.execute("SELECT total_ttc FROM fac_documents WHERE id=?", (did,)).fetchone()[0]
            with _db().get_db() as c:
                c.execute("UPDATE rames_qr SET facture_id=? WHERE partenaire=? AND mois=? AND telecharge_le IS NOT NULL "
                          "AND facture_id IS NULL", (did, part, mois))
                c.execute("UPDATE rames_factures SET facture_id=?, feuilles=? WHERE partenaire=? AND mois=?",
                          (did, total_f, part, mois))
            if envoyer:
                if liv._email_valide(fiche.get("email", "")):
                    fac._envoyer_email(did, "MANAPRINT", "manaprint.app")
                _alerte_equipe("🧾 Facture du mois — %s — %s (%s F)" % (fiche.get("nom", part), lib_mois, ttc),
                               "Ia ora na l'équipe 🌺\n\nLa facture %s de %s pour les PDF téléchargés en %s vient "
                               "d'être émise : %d feuilles (%d F la feuille, 0,5 F pour le STUDIO) = %s F TTC.\n%s\n\nOuvrir MANA DEVIS : "
                               "https://manaprint.app/facturation\n\n— MANAPRINT" % (
                                   num, fiche.get("nom", part), lib_mois, total_f, PRIX_FEUILLE_PARTENAIRE, ttc,
                                   ("Envoyée par email à " + fiche.get("email")) if liv._email_valide(fiche.get("email", ""))
                                   else "⚠️ Pas d'email valide pour ce partenaire : envoyez-la vous-même."))
            faites.append({"partenaire": part, "facture_id": did, "numero": num, "feuilles": total_f, "ttc": ttc})
        except Exception as e:
            print("[RAMES] facture %s %s :" % (part, mois), repr(e))
            try:
                with _db().get_db() as c:
                    c.execute("DELETE FROM rames_factures WHERE partenaire=? AND mois=? AND facture_id IS NULL", (part, mois))
            except Exception:
                pass
    return faites


def _dernier_jour(d):
    from datetime import timedelta
    return (d + timedelta(days=1)).month != d.month


def _veilleur_factures():
    """Toutes les 30 min : le dernier jour du mois à partir de 20 h (Tahiti), on facture le mois ;
    un mois passé resté sans facture (site arrêté ce jour-là) est rattrapé tout de suite."""
    while True:
        try:
            now = _tahiti_now()
            mois = now.strftime("%Y-%m")
            _init_table()
            with _db().get_db() as c:
                a_faire = [r["mois"] for r in c.execute(
                    "SELECT DISTINCT mois FROM rames_qr WHERE partenaire IS NOT NULL AND telecharge_le IS NOT NULL "
                    "AND facture_id IS NULL AND mois IS NOT NULL")]
            for m in a_faire:
                if m < mois or (m == mois and _dernier_jour(now) and now.hour >= HEURE_FACTURATION):
                    facturer_mois(m)
        except Exception as e:
            print("[RAMES] veilleur factures :", repr(e))
        time.sleep(1800)


_VEILLEUR = {"ok": False}


@bp.before_app_request
def _partenaires_au_premier_passage():
    # 🚫 l'ancienne fabrique de l'espace partenaire est fermée : tout passe par /rames
    p = request.path or ""
    if p.startswith("/api/partenaire/generer") or p.startswith("/api/partenaire/panache/"):
        return jsonify({"ok": False, "message": "🖨️ La fabrication des PDF se fait maintenant sur manaprint.app/rames "
                                                "(1 F la feuille téléchargée, facture le dernier jour du mois)."}), 410
    if not _VEILLEUR["ok"]:
        _VEILLEUR["ok"] = True
        threading.Thread(target=_veilleur_factures, daemon=True).start()


@bp.route("/rames/api/facturer", methods=["POST"])
def api_facturer():
    """Gestion : émettre tout de suite les factures d'un mois (par défaut le mois en cours)."""
    if not session.get("admin"):
        return jsonify({"ok": False, "message": "Réservé à la gestion"}), 403
    d = request.get_json(force=True, silent=True) or {}
    mois = d.get("mois") or _tahiti_now().strftime("%Y-%m")
    if not re.match(r"^\d{4}-\d{2}$", mois):
        return jsonify({"ok": False, "message": "Mois invalide"}), 400
    return jsonify({"ok": True, "factures": facturer_mois(mois)})


@bp.route("/rames/deconnexion")
def deconnexion_partenaire():
    session.pop("partenaire_slug", None)
    return redirect("/rames")


_PAGE_CONNEXION = r"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Rames MANAPRINT — connexion</title>
<style>body{font-family:system-ui,-apple-system,sans-serif;background:#f6f1e7;margin:0;color:#17201f}
.w{max-width:460px;margin:auto;padding:24px}.c{background:#fff;border-radius:16px;padding:22px;box-shadow:0 2px 10px #0001;margin-top:18px}
h1{font-size:24px;color:#0e5c63;margin:6px 0}label{display:block;font-weight:700;margin:14px 0 6px}
input{width:100%;font-size:18px;padding:12px;border:1.5px solid #c9d3d2;border-radius:10px;box-sizing:border-box;text-transform:uppercase}
button{width:100%;margin-top:16px;padding:15px;font-size:18px;font-weight:800;background:#0e5c63;color:#fff;border:0;border-radius:12px;cursor:pointer}
.info{font-size:14px;color:#566;line-height:1.5}.err{color:#dc2626;font-weight:700;margin-top:10px}</style></head><body><div class="w">
<h1>🖨️ Rames MANAPRINT</h1>
<div class="c"><b>🤝 Espace partenaire</b>
<p class="info">Fabriquez vos rames à votre enseigne, avec un QR code sur chaque grille.<br>
<b>1 F la feuille téléchargée</b> — une seule facture le <b>dernier jour du mois</b>, envoyée par email.</p>
<form id="f"><label for="code">Votre code partenaire</label><input id="code" autocomplete="off" placeholder="ex. ABC-1234" required>
<button type="submit">Entrer</button><div class="err" id="err"></div></form></div>
<div class="c"><b>Équipe 2KEA / TUKEA</b><p class="info">Connectez-vous d'abord à la <a href="/gestion">gestion</a> ou à la <a href="/livraison">Livraison numérique</a>, puis revenez ici.</p></div>
</div><script>
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const err=document.getElementById('err');err.textContent='';
 try{const r=await fetch('/api/partenaire/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:document.getElementById('code').value})});
  const d=await r.json();if(d.ok)location.reload();else err.textContent=d.message||'Code inconnu';}catch(x){err.textContent='Erreur réseau, réessayez.'}};
</script></body></html>"""
