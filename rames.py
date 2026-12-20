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


def _init_table():
    with _db().get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS rames_qr (
            id INTEGER PRIMARY KEY AUTOINCREMENT, cree_le TEXT, qui TEXT, programme TEXT, nom TEXT,
            version TEXT, feuilles INTEGER, serie_min INTEGER, serie_max INTEGER, evenement_id TEXT,
            fichier TEXT, statut TEXT DEFAULT 'en_cours', message TEXT DEFAULT '')""")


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


def _serie_suivante(base):
    try:
        with _db().get_db() as c:
            r = c.execute("SELECT MAX(serie_max) FROM rames_qr WHERE programme=? AND statut<>'echec'", (base,)).fetchone()
        return int(r[0] or 0) + 1
    except Exception:
        return 1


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


def _usb_couleur(b, teinte=None, dpi=300, nb_couleurs=12, boites=None):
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
            pg = doc[i]; W, H = pg.get_size(); bm = pg.render(scale=dpi / 72.0, no_smoothpath=True)   # QR net
            a = bm.to_numpy()[:, :, 2::-1].copy(); bm.close(); pg.close()
        L = a.mean(2)
        brut = L.copy()
        noir = L < 95
        noir_zone = np.array(Image.fromarray((noir * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
        if C is not None:              # N&B éco recoloré : les gris prennent la couleur, le noir reste noir
            al = np.clip((255 - L) / (255 - 95) * 1.7, 0, 1)[..., None]
            t = (255 - al * (255 - C)).astype(np.uint8)
            a = np.where(noir_zone[..., None], a, t)
        e = np.array(Image.fromarray(a).filter(ImageFilter.MinFilter(3)))   # traits du dessin épaissis
        garde = (e.mean(2) < 95) & ~noir                                       # les chiffres ne grossissent pas
        e[garde] = a[garde]
        Le = e.mean(2)
        e[Le < 110] = 0                       # noir franc : chiffres et QR bien nets
        e[(Le > 225) & noir_zone] = 255       # blanc franc entre les modules du QR
        for (p, x0, y0, x1, y1) in (boites or ()):
            if p != i:
                continue
            s_ = dpi / 72.0; pad = (x1 - x0) * 0.06
            X0 = max(0, int((x0 - pad) * s_)); X1 = min(e.shape[1], int((x1 + pad) * s_) + 1)
            Y0 = max(0, int((H - y1 - pad) * s_)); Y1 = min(e.shape[0], int((H - y0 + pad) * s_) + 1)
            e[Y0:Y1, X0:X1] = np.where((brut[Y0:Y1, X0:X1] < 128)[..., None], 0, 255).astype(np.uint8)
        im = Image.fromarray(e).quantize(nb_couleurs, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        pal = im.getpalette()[:3 * nb_couleurs]
        pal += [255] * (3 * nb_couleurs - len(pal))
        idx = np.array(im, np.uint8)
        img = pikepdf.Stream(out, zlib.compress(idx.tobytes(), 6))
        img.Type = pikepdf.Name.XObject; img.Subtype = pikepdf.Name.Image
        img.Width = idx.shape[1]; img.Height = idx.shape[0]; img.BitsPerComponent = 8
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


def _fabriquer(tid, base, nom, feuilles, version, teinte, s0, qui):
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
                              identifiant="rame-maison", programme=base + ("_couleur" if version == "multi" else "_nb"),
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
                    pdf = a.generer_jeu(prog, nb, version == "multi", {"page_start": 1}, evenement_id=ev, serie_start=s0)
            else:
                pdf = a.generer_jeu(prog, nb, version == "multi", {"page_start": 1}, evenement_id=ev, serie_start=s0)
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
        "background_color": "#0b1120",
        "theme_color": "#0b1120",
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
    if not _equipe():
        return jsonify({"ok": False, "message": "Connexion gestion requise"}), 403
    d = request.get_json(force=True, silent=True) or {}
    jeux = {b: (n, c) for b, n, c in _jeux()}
    base = d.get("jeu")
    if base not in jeux:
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
    nom = jeux[base][0]
    _init_table(); _nettoyer()
    qui = session.get("prenom") or session.get("livraison_prenom") or "gestion"
    with _db().get_db() as c:
        cur = c.execute("INSERT INTO rames_qr (cree_le, qui, programme, nom, version, feuilles, serie_min, serie_max) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), qui, base, nom,
                         version + ((" " + teinte) if version == "unie" else ""), feuilles, s0,
                         s0 + feuilles * jeux[base][1] - 1))
        tid = cur.lastrowid
    with _VERROU:
        _TACHES[tid] = {"statut": "en_cours", "etape": "Démarrage…", "debut": time.time()}
    threading.Thread(target=_fabriquer, args=(tid, base, nom, feuilles, version, teinte, s0, qui), daemon=True).start()
    return jsonify({"ok": True, "id": tid})


@bp.route("/rames/api/liste")
def api_liste():
    if not _equipe():
        return jsonify({"ok": False}), 403
    _init_table()
    with _db().get_db() as c:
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
    if not _equipe():
        return jsonify({"ok": False}), 403
    _init_table()
    a = _app()
    return jsonify({"ok": True, "couleurs": COULEURS, "jeux": [
        {"id": b, "nom": n, "cpf": c, "couleur": (b + "_couleur") in a.REGISTRE_JEUX, "suivante": _serie_suivante(b),
         "qr": b in JEUX_AVEC_QR}
        for b, n, c in _jeux()]})


@bp.route("/rames/telecharger/<int:tid>")
def telecharger(tid):
    if not _equipe():
        return redirect("/gestion")
    with _db().get_db() as c:
        r = c.execute("SELECT * FROM rames_qr WHERE id=?", (tid,)).fetchone()
    if not r or not r["fichier"] or not os.path.exists(r["fichier"]):
        return "Fichier introuvable (les rames sont gardées 7 jours).", 404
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
<div class="c">
<label for="jeu">Jeu <span class="info">(✅ = QR sur chaque grille)</span></label><select id="jeu"></select>
<label for="fe">Nombre de feuilles</label><input id="fe" type="number" min="1" max="1500" value="500" inputmode="numeric">
<label>Version</label>
<div class="ver"><button data-v="nb" class="on">⚫ Noir & blanc</button><button data-v="unie">🎨 Une couleur</button><button data-v="multi">🌈 Multicouleur</button></div>
<div id="palb" style="display:none"><div class="pal" id="pal"></div></div>
<label for="se">Série de départ</label><input id="se" type="number" min="1" inputmode="numeric">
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
fetch('/rames/api/jeux').then(r=>r.json()).then(d=>{if(!d.ok){location.href='/gestion';return}
 CO=d.couleurs;$('#jeu').innerHTML=d.jeux.map(j=>{J[j.id]=j;return '<option value="'+j.id+'">'+(j.qr?'✅ ':'')+j.nom+'</option>'}).join('');
 $('#pal').innerHTML=CO.map(c=>'<span title="'+c[0]+'" data-c="'+c[1]+'" style="background:'+c[1]+'"></span>').join('');
 document.querySelectorAll('#pal span').forEach(s=>s.onclick=()=>{C=s.dataset.c;document.querySelectorAll('#pal span').forEach(x=>x.classList.toggle('on',x===s))});
 $('#jeu').onchange=()=>{$('#se').value=J[$('#jeu').value].suivante;inf()};$('#jeu').onchange();});
$('#fe').oninput=inf;$('#se').oninput=inf;
document.querySelectorAll('.ver button').forEach(b=>b.onclick=()=>{V=b.dataset.v;document.querySelectorAll('.ver button').forEach(x=>x.classList.toggle('on',x===b));$('#palb').style.display=V=='unie'?'block':'none'});
$('#go').onclick=()=>{if(V=='unie'&&!C){alert('Choisis une couleur');return}$('#go').disabled=true;
 fetch('/rames/api/fabriquer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jeu:$('#jeu').value,feuilles:$('#fe').value,version:V,couleur:C,serie:$('#se').value})})
 .then(r=>r.json()).then(d=>{$('#go').disabled=false;if(!d.ok){alert(d.message);return}liste();
  const j=J[$('#jeu').value];j.suivante=(+$('#se').value)+(+$('#fe').value)*j.cpf;$('#se').value=j.suivante;inf();});};
function liste(){fetch('/rames/api/liste').then(r=>r.json()).then(d=>{if(!d.ok)return;
 $('#li').innerHTML=d.rames.map(r=>{const v=r.version.startsWith('nb')?'N&B':r.version.startsWith('multi')?'Multicouleur':'Couleur';
  const s=(r.serie_max?String(r.serie_min).padStart(6,'0')+' → '+String(r.serie_max).padStart(6,'0'):'');
  const a=r.statut=='prete'&&r.dispo?'<a class="dl" href="/rames/telecharger/'+r.id+'">⬇ PDF</a>':r.statut=='en_cours'?'<span class="enc">⏳ '+(r.etape||'')+'</span>':r.statut=='echec'?'<span class="ko">Échec</span>':'<span class="info">expirée</span>';
  return '<div class="r"><div><b>'+r.nom+'</b> · '+r.feuilles+' f. · '+v+'<small>'+s+(r.evenement_id?' · QR '+r.evenement_id:'')+(r.message?' · '+r.message:'')+'</small></div>'+a+'</div>'}).join('')||'<div class="info">Aucune rame pour l’instant.</div>';});}
liste();setInterval(liste,5000);
</script></body></html>"""


@bp.route("/rames")
def page():
    if not _equipe():
        return redirect("/gestion")
    return _PAGE
