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
JEUX_AVEC_QR = {   # vérifié au scan le 19-20/12
    "kea", "quines90",
    "ahe", "ahuru", "aloha75_classic", "ani_classic", "arearea", "avinda", "avinda_fort",
    "avinda_myst", "bg75", "bgo5", "bien_sur", "bin8", "bingo_ball_classic", "blossom_pearl",
    "bn75", "bno_casino", "boules40_classic", "boules60_classic", "brown8_classic",
    "cerf_volant_classic", "corsica", "dollar1", "dual_dab_classic", "fafapiti", "fan90_classic",
    "flash_debout", "flash_quines", "francs", "francs1000", "francs500", "francs5000", "funday",
    "havai", "henua_enana", "huahine", "ing_casino", "italia_villes", "kai_classic", "katiu",
    "lagoon_classic", "losange_classic", "makemo", "miss75", "moon_classic", "ngo_casino",
    "ohana20b", "ohana20b_myst", "ohana20b_smo", "ohana75_10b", "ohana75_10b_myst", "ohana75_2s",
    "ohana75_4series", "ohana75_8b", "ohana75_8b_myst", "ohana75_8b_smo", "ohana90_12b",
    "ohana90_24b", "ohana90_3series", "p12_bonus", "p12_marathon", "p6_bonus", "p6_marathon",
    "parata", "pietra_smo", "pol_classic", "pow", "pow_casino", "rai_classic", "rubis75_classic",
    "rui", "salute_smo", "sicilio", "sicilio_smo", "sun_classic", "tahaa_classic", "tchin",
    "topday", "triple_bg75", "triple_bg90", "triple_bi75", "triple_bi90", "triple_bn75",
    "triple_bn90", "triple_bo90", "tureia", "tureia_atoll", "tureia_ranihei", "vanille",
    "win_classic", "wiz_classic", "wow4_classic", "wow6_classic", "yes",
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
def _numeroter(b, p0):
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    import numpy as np
    import pypdfium2 as pdfium
    import impression_fluide as F
    rd = PdfReader(io.BytesIO(b))
    manque = [k for k, pg in enumerate(rd.pages)
              if not re.search(r"page\s*%d\b" % (p0 + k), pg.extract_text() or "", re.I)]
    if not manque:
        return b
    with F.VERROU_PDFIUM:
        d = pdfium.PdfDocument(b); pg0 = d[0]; W, H = pg0.get_size()
        bm = pg0.render(scale=2); a = np.array(bm.to_pil().convert("L")) < 160
        bm.close(); pg0.close(); d.close()
    rows = np.nonzero(a.any(1))[0]; cols = np.nonzero(a.any(0))[0]
    top = H - rows[0] / 2.0; right = cols[-1] / 2.0
    w = PdfWriter()
    for k, p in enumerate(rd.pages):
        if k in manque:
            o = io.BytesIO(); c = canvas.Canvas(o, pagesize=(W, H)); c.setFont("Helvetica-Bold", 7)
            c.drawRightString(right, min(top + 3, H - 12), "page %d" % (p0 + k)); c.save()
            p.merge_page(PdfReader(io.BytesIO(o.getvalue())).pages[0])
        w.add_page(p)
    o = io.BytesIO(); w.write(o)
    return o.getvalue()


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
            pdf = a.generer_jeu(prog, nb, version == "multi", {"page_start": 1}, evenement_id=ev, serie_start=s0)
            b = pdf.getvalue() if hasattr(pdf, "getvalue") else pdf.read()
        finally:
            S.activer_mode_rapide(False)
            boites, _QR_LOCAL.boites = _QR_LOCAL.boites, None
        etat(etape="Numéros de page…")
        b = F.fluidifier(b, version == "nb")
        b = _numeroter(b, 1)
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
