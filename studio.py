# -*- coding: utf-8 -*-
"""
MANA PRINT STUDIO by TUKEA — manaprint.app/studio
=================================================
Atelier en ligne où les partenaires (et l'équipe TUKEA) dessinent leurs propres
jeux de bingo sur feuille blanche, les valident, puis les produisent en PDF.

  • l'atelier (templates/studio.html) dessine — rien de secret côté navigateur ;
  • le moteur TUKEA (studio_moteur.py) tire les numéros, valide et fabrique le PDF,
    uniquement sur le serveur ;
  • les productions passent par Rames MANAPRINT (même table rames_qr) : séries sans
    doublon, téléchargement, compteur et FACTURE DU MOIS à 1 F la feuille pour les partenaires.

Phases du cahier des charges (22/12/2026) : 1 atelier · 2 prototypes + versions ·
3 règles · 4 validation + échantillon · 5 production · 6 espace partenaire ·
7 administration · 8 raccord à MANAPRINT.
"""
import io
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime

from flask import Blueprint, jsonify, request, render_template, send_file

import studio_moteur as M

bp = Blueprint("studio", __name__)
_PRET = {"ok": False}
_TACHES = {}
_VERROU = threading.Lock()
QUANTITES = [25, 100, 500, 1500]
MAX_FEUILLES = 3000
MAX_PROTO = 8 * 1024 * 1024        # 8 Mo par prototype (images comprises)
# 23/12 (Maeva) : « dans cet atelier il ne paye pas 1 franc la feuille, 0,5 franc » — la création vient
# du partenaire, TUKEA ne facture que la fabrication (tirage, séries, QR, PDF prêt à imprimer).
PRIX_FEUILLE_STUDIO = 0.5


def _r():
    import rames
    return rames


def _db():
    return _r()._db()


def _qui():
    """(propriétaire, admin, libellé) — un partenaire ne voit que les siens ; l'équipe voit tout."""
    r = _r()
    if r._equipe():
        return "tukea", True, "TUKEA"
    part = r._partenaire()
    if part:
        nom = (r._app().PARTENAIRES.get(part) or {}).get("nom", part)
        return part, False, nom
    return None, False, None


def _init():
    if _PRET["ok"]:
        return
    with _db().get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS studio_projets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, proprietaire TEXT, nom TEXT, proto TEXT, version INTEGER DEFAULT 1,
            dossier TEXT DEFAULT '', archive INTEGER DEFAULT 0, cree_le TEXT, maj_le TEXT, maj_par TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS studio_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, projet_id INTEGER, version INTEGER, proto TEXT, cree_le TEXT, qui TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS studio_droits (
            partenaire TEXT PRIMARY KEY, production INTEGER DEFAULT 1, studio INTEGER DEFAULT 1, maj_le TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS studio_demandes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, projet_id INTEGER, proprietaire TEXT, demande_le TEXT, note TEXT,
            statut TEXT DEFAULT 'attente', faite_le TEXT, qui TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS studio_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT, le TEXT, qui TEXT, projet_id INTEGER, quoi TEXT)""")
    _r()._init_table()
    _PRET["ok"] = True


def _maintenant():
    return datetime.now().strftime("%d/%m/%Y %H:%M")


def _journal(c, qui, pid, quoi):
    c.execute("INSERT INTO studio_journal (le, qui, projet_id, quoi) VALUES (?,?,?,?)", (_maintenant(), qui, pid, quoi[:300]))


def _droits(part):
    if part == "tukea":
        return {"studio": True, "production": True}
    with _db().get_db() as c:
        r = c.execute("SELECT * FROM studio_droits WHERE partenaire=?", (part,)).fetchone()
    return {"studio": bool(r["studio"]) if r else True, "production": bool(r["production"]) if r else True}


def _projet(c, pid, proprio, admin):
    r = c.execute("SELECT * FROM studio_projets WHERE id=?", (pid,)).fetchone()
    if not r or (not admin and r["proprietaire"] != proprio):
        return None
    return r


def _nettoyer_proto(p):
    """On ne garde que ce que l'atelier sait produire (et on borne les tailles)."""
    if not isinstance(p, dict):
        raise ValueError("prototype illisible")
    try:
        nc = int(p.get("cartons") or 1)
    except Exception:
        nc = 1
    out = {"version": 1, "nom": str(p.get("nom") or "JEU")[:60], "format": "A3" if p.get("format") == "A3" else "A4",
           "cartons": nc if nc in M.CARTONS else 1,
           "orientation": "l" if p.get("orientation") == "l" else "p", "elements": [], "groupes": [], "images": {}}
    for g in (p.get("groupes") or [])[:40]:
        pl = g.get("plage") or [1, 75]
        lo, hi = max(1, int(M._f(pl[0], 1))), min(999, int(M._f(pl[1], 75)))
        out["groupes"].append({"id": str(g.get("id"))[:30], "nom": str(g.get("nom") or "Groupe")[:40], "plage": [min(lo, hi), max(lo, hi)],
                               "couleur": str(g.get("couleur") or "#7b00d4")[:9], "tri": "aucun" if g.get("tri") == "aucun" else "lecture",
                               "partage": str(g.get("partage") or "")[:20]})
    utilisees = set()
    for e in (p.get("elements") or [])[:2000]:
        if e.get("type") not in ("bulle",) + M.FORMES:
            continue
        x = {k: e.get(k) for k in ("id", "type", "x", "y", "w", "h", "rot", "trait", "ep", "fond", "taille", "chiffre",
                                    "groupe", "texte", "police", "gras", "arrondi", "img", "verrou") if k in e}
        x["texte"] = str(x.get("texte") or "")[:120] if "texte" in x else x.get("texte")
        out["elements"].append(x)
        if e.get("img"):
            utilisees.add(e["img"])
    for k, v in (p.get("images") or {}).items():
        if k in utilisees and isinstance(v, str) and v.startswith("data:image/"):
            out["images"][k] = v
    if len(json.dumps(out)) > MAX_PROTO:
        raise ValueError("Prototype trop lourd (images) : allège tes images (8 Mo maximum)")
    return out


def appliquer_regles(p, qr=True, perso=""):
    """Les RÈGLES TUKEA, posées d'office sur chaque échantillon et chaque production :
      • QR MANAPRINT (un par carton, 2 cm) dans un blanc libre, sinon à la place d'un chiffre ;
        sans QR demandé, les emplacements QR sont retirés ;
      • nom de personnalisation au niveau de la grille, juste au-dessus ;
      • le reste est dans le moteur : chiffres noirs ≤ 30 pt, grilles grises en N&B,
        traits épaissis en couleur, N&B lisible, n° de page en haut à droite près de la grille,
        traits de coupe, séries sans doublon, PDF unique prêt pour la clé USB."""
    note = ""
    if qr:
        p, note = M.qr_auto(p)
    else:
        p = dict(p, elements=[e for e in p["elements"] if e.get("type") != "qr"])
    perso = re.sub(r"[^\w &'.\-À-ÿ]", "", str(perso or ""))[:40].strip()
    if perso:
        p = M.place_perso(dict(p, _perso=perso.upper()))
    return p, note


# ─────────────────────────── page ───────────────────────────
@bp.route("/studio")
def page():
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return render_template("studio.html", connecte=False, nom="", admin=False)
    return render_template("studio.html", connecte=True, nom=nom, admin=admin)


@bp.route("/studio/manuel")
def manuel():
    """📖 23/12 : le manuel d'utilisation, intégré au Studio (ouvert à tous, sans connexion)."""
    return render_template("studio_manuel.html")


@bp.route("/studio/deconnexion")
def deconnexion():
    from flask import session, redirect
    session.pop("partenaire_slug", None)
    return redirect("/studio")


@bp.route("/studio/api/moi")
def api_moi():
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    return jsonify({"ok": True, "nom": nom, "admin": admin, "droits": _droits(proprio), "quantites": QUANTITES,
                    "prix": 0 if admin else PRIX_FEUILLE_STUDIO})


# ─────────────────────────── projets + versions (phase 2) ───────────────────────────
@bp.route("/studio/api/projets")
def api_projets():
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        q = "SELECT id, proprietaire, nom, version, dossier, cree_le, maj_le, maj_par, length(proto) AS poids FROM studio_projets WHERE archive=0"
        rows = c.execute(q + ("" if admin and request.args.get("tous") else " AND proprietaire=?") + " ORDER BY id DESC",
                         () if admin and request.args.get("tous") else (proprio,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["productions"] = tuple(c.execute("SELECT COUNT(*), COALESCE(SUM(feuilles),0) FROM rames_qr WHERE programme=?",
                                         ("studio:%d" % r["id"],)).fetchone())
            out.append(d)
    return jsonify({"ok": True, "projets": out})


@bp.route("/studio/api/projets/<int:pid>")
def api_projet(pid):
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        r = _projet(c, pid, proprio, admin)
        if not r:
            return jsonify({"ok": False, "message": "Projet introuvable"}), 404
        v = request.args.get("version")
        proto = r["proto"]
        if v:
            rv = c.execute("SELECT proto FROM studio_versions WHERE projet_id=? AND version=?", (pid, int(v))).fetchone()
            if rv:
                proto = rv["proto"]
        versions = [dict(x) for x in c.execute("SELECT version, cree_le, qui FROM studio_versions WHERE projet_id=? ORDER BY version DESC LIMIT 50", (pid,))]
    return jsonify({"ok": True, "id": pid, "proto": json.loads(proto), "version": r["version"], "versions": versions,
                    "proprietaire": r["proprietaire"]})


@bp.route("/studio/api/projets", methods=["POST"])
def api_enregistrer():
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    if not _droits(proprio)["studio"]:
        return jsonify({"ok": False, "message": "Accès au Studio suspendu : contactez TUKEA (89 22 23 05)"}), 403
    d = request.get_json(force=True, silent=True) or {}
    try:
        proto = _nettoyer_proto(d.get("proto"))
    except ValueError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    txt = json.dumps(proto, ensure_ascii=False)
    pid = d.get("id")
    with _db().get_db() as c:
        if pid:
            r = _projet(c, int(pid), proprio, admin)
            if not r:
                return jsonify({"ok": False, "message": "Projet introuvable"}), 404
            v = r["version"] + 1
            c.execute("UPDATE studio_projets SET nom=?, proto=?, version=?, maj_le=?, maj_par=?, dossier=? WHERE id=?",
                      (proto["nom"], txt, v, _maintenant(), nom, str(d.get("dossier") or r["dossier"] or "")[:40], r["id"]))
            pid = r["id"]
        else:
            v = 1
            cur = c.execute("INSERT INTO studio_projets (proprietaire, nom, proto, version, dossier, cree_le, maj_le, maj_par) VALUES (?,?,?,?,?,?,?,?)",
                            (proprio, proto["nom"], txt, 1, str(d.get("dossier") or "")[:40], _maintenant(), _maintenant(), nom))
            pid = cur.lastrowid
        c.execute("INSERT INTO studio_versions (projet_id, version, proto, cree_le, qui) VALUES (?,?,?,?,?)", (pid, v, txt, _maintenant(), nom))
        # on garde les 30 dernières versions
        c.execute("DELETE FROM studio_versions WHERE projet_id=? AND version<=?", (pid, v - 30))
        _journal(c, nom, pid, "💾 Version %d enregistrée" % v)
    return jsonify({"ok": True, "id": pid, "version": v})


@bp.route("/studio/api/projets/<int:pid>/dupliquer", methods=["POST"])
def api_dupliquer(pid):
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        r = _projet(c, pid, proprio, admin)
        if not r:
            return jsonify({"ok": False}), 404
        p = json.loads(r["proto"])
        p["nom"] = (p.get("nom") or "JEU")[:50] + " (copie)"
        txt = json.dumps(p, ensure_ascii=False)
        cur = c.execute("INSERT INTO studio_projets (proprietaire, nom, proto, version, dossier, cree_le, maj_le, maj_par) VALUES (?,?,?,?,?,?,?,?)",
                        (proprio if not admin else r["proprietaire"], p["nom"], txt, 1, r["dossier"], _maintenant(), _maintenant(), nom))
        c.execute("INSERT INTO studio_versions (projet_id, version, proto, cree_le, qui) VALUES (?,?,?,?,?)", (cur.lastrowid, 1, txt, _maintenant(), nom))
        _journal(c, nom, cur.lastrowid, "📄 Copie de « %s »" % r["nom"])
    return jsonify({"ok": True, "id": cur.lastrowid})


@bp.route("/studio/api/projets/<int:pid>/archiver", methods=["POST"])
def api_archiver(pid):
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        r = _projet(c, pid, proprio, admin)
        if not r:
            return jsonify({"ok": False}), 404
        c.execute("UPDATE studio_projets SET archive=1, maj_le=? WHERE id=?", (_maintenant(), pid))
        _journal(c, nom, pid, "🗄 Projet rangé aux archives")
    return jsonify({"ok": True})


# ─────────────────────────── validation + échantillon (phases 3-4) ───────────────────────────
@bp.route("/studio/api/valider", methods=["POST"])
def api_valider():
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    d = request.get_json(force=True, silent=True) or {}
    try:
        p = _nettoyer_proto(d.get("proto"))
    except ValueError as e:
        return jsonify({"ok": False, "erreurs": [str(e)], "avertissements": []})
    p, note = appliquer_regles(p, qr=d.get("qr", True))
    err, av = M.valider(p)
    if note:
        av = av + ["ℹ️ " + note]
    lg = M.combinaisons(p) if not err else 0
    nc = int(p.get("cartons") or 1)
    return jsonify({"ok": not err, "erreurs": err, "avertissements": av,
                    "bulles": ("%d par carton · %d cartons par feuille" % (len(M.bulles(p)), nc)) if nc > 1 else len(M.bulles(p)),
                    "combinaisons": ("plus de 10^%d" % int(lg)) if lg >= 6 else ("%d" % round(10 ** lg) if lg else "—")})


@bp.route("/studio/api/echantillon", methods=["POST"])
def api_echantillon():
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    d = request.get_json(force=True, silent=True) or {}
    try:
        p = _nettoyer_proto(d.get("proto"))
    except ValueError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    p, _n = appliquer_regles(p, qr=d.get("qr", True), perso=d.get("perso"))
    err, _ = M.valider(p)
    if err:
        return jsonify({"ok": False, "message": "Corrige d'abord : " + err[0]}), 400
    nb = d.get("couleur") != "couleur"
    pdf, *_r = M.produire(p, 2, nb=nb, serie_debut=1)
    try:
        import impression_fluide as F
        pdf = F.fluidifier(pdf, nb, pages=False)
        if nb:
            pdf = F.version_usb(pdf)
    except Exception as e_f:
        print("[STUDIO] échantillon :", repr(e_f))
    return send_file(io.BytesIO(pdf), mimetype="application/pdf", as_attachment=False,
                     download_name="ECHANTILLON_%s.pdf" % re.sub(r"\W+", "_", p["nom"]))


# ─────────────────────────── production (phase 5) ───────────────────────────
def _serie_suivante(c, pid):
    r = c.execute("SELECT MAX(serie_max) FROM rames_qr WHERE programme=?", ("studio:%d" % pid,)).fetchone()
    return (r[0] or 0) + 1


def _fabriquer(tid, pid, p, feuilles, nb, s0, qr):
    r = _r()
    t0 = time.time()

    def etat(**k):
        with _VERROU:
            _TACHES[tid].update(k)
    try:
        try:                                    # 25/10 : PDF en « mode rapide » (sort d'une traite)
            from generators import securite as _S
            _S.activer_mode_rapide(True)
        except Exception:
            pass
        ev = None
        if qr and any(e.get("type") == "qr" for e in p["elements"]):
            a = r._app()
            ev = a._nouvel_evenement_id("studio")
            par = max(1, sum(1 for e in M.deplier(p)["elements"] if e.get("type") == "serie"))
            r._db().creer_evenement(evenement_id=ev, nom="STUDIO %s — %s" % (p["nom"], datetime.now().strftime("%d/%m/%Y")),
                                    identifiant="studio-%d" % pid, programme="studio:%d" % pid,
                                    serie_min=s0, serie_max=s0 + feuilles * par - 1)
        etat(etape="Tirage des numéros et dessin des feuilles…")
        pdf, a_, b_, par = M.produire(p, feuilles, nb=nb, serie_debut=s0, evenement_id=ev,
                                      progression=lambda i, n: etat(etape="Feuille %d / %d…" % (i, n)))
        etat(etape="Version clé USB (impression rapide)…")
        import impression_fluide as F
        try:
            pdf = F.fluidifier(pdf, nb, pages=False)   # le Studio pose déjà « page N » près de la feuille
            pdf = F.version_usb(pdf) if nb else r._usb_couleur(pdf)
        except Exception as e_u:
            print("[STUDIO] version USB :", repr(e_u))
        os.makedirs(r._DOSSIER, exist_ok=True)
        fichier = os.path.join(r._DOSSIER, "studio_%d.pdf" % tid)
        open(fichier, "wb").write(pdf)
        with r._db().get_db() as c:
            c.execute("UPDATE rames_qr SET statut='prete', fichier=?, serie_min=?, serie_max=?, evenement_id=? WHERE id=?",
                      (fichier, a_, b_, ev, tid))
        etat(statut="prete", etape="Prête ✔", mo=round(len(pdf) / 1048576.0, 1), duree=int(time.time() - t0))
    except Exception as e:
        print("[STUDIO] échec", tid, repr(e))
        with r._db().get_db() as c:
            c.execute("UPDATE rames_qr SET statut='echec', message=? WHERE id=?", (repr(e)[:300], tid))
        etat(statut="echec", etape="Échec : " + str(e)[:200])


@bp.route("/studio/api/produire", methods=["POST"])
def api_produire():
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    if not _droits(proprio)["production"]:
        return jsonify({"ok": False, "message": "Production non autorisée pour votre compte : contactez TUKEA (89 22 23 05)"}), 403
    d = request.get_json(force=True, silent=True) or {}
    try:
        feuilles = int(d.get("feuilles") or 0)
    except Exception:
        feuilles = 0
    if not 1 <= feuilles <= MAX_FEUILLES:
        return jsonify({"ok": False, "message": "Quantité entre 1 et %d feuilles" % MAX_FEUILLES}), 400
    with _db().get_db() as c:
        r = _projet(c, int(d.get("id") or 0), proprio, admin)
        if not r:
            return jsonify({"ok": False, "message": "Enregistre d'abord ton prototype"}), 400
        p = json.loads(r["proto"])
        p, _n = appliquer_regles(p, qr=bool(d.get("qr", True)), perso=d.get("perso"))
        err, _ = M.valider(p)
        if err:
            return jsonify({"ok": False, "message": "Corrige d'abord : " + err[0]}), 400
        pid = r["id"]
        s0 = _serie_suivante(c, pid)
        par = max(1, sum(1 for e in M.deplier(p)["elements"] if e.get("type") == "serie"))
        part = None if r["proprietaire"] == "tukea" else r["proprietaire"]
        nbv = d.get("couleur") != "couleur"
        cur = c.execute("INSERT INTO rames_qr (cree_le, qui, programme, nom, version, feuilles, serie_min, serie_max, partenaire, prix_feuille)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), nom, "studio:%d" % pid, "STUDIO · " + p["nom"] + ((" — " + p["_perso"]) if p.get("_perso") else ""),
                         "nb" if nbv else "multi", feuilles, s0, s0 + feuilles * par - 1, part,
                         (PRIX_FEUILLE_STUDIO if part else None)))
        tid = cur.lastrowid
        _journal(c, nom, pid, "🖨️ Production de %d feuilles (%s) lancée" % (feuilles, "N&B" if nbv else "couleur"))
    with _VERROU:
        _TACHES[tid] = {"statut": "en_cours", "etape": "Démarrage…", "debut": time.time()}
    threading.Thread(target=_fabriquer, args=(tid, pid, p, feuilles, nbv, s0, bool(d.get("qr", True))), daemon=True).start()
    return jsonify({"ok": True, "tache": tid})


@bp.route("/studio/api/productions")
def api_productions():
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        q = "SELECT id, cree_le, qui, programme, nom, version, feuilles, serie_min, serie_max, statut, message, partenaire, telecharge_le FROM rames_qr WHERE programme LIKE 'studio:%'"
        if admin:
            rows = c.execute(q + " ORDER BY id DESC LIMIT 80").fetchall()
        else:
            rows = c.execute(q + " AND partenaire=? ORDER BY id DESC LIMIT 80", (proprio,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        with _VERROU:
            t = _TACHES.get(r["id"])
        if t and r["statut"] == "en_cours":
            d["etape"] = t.get("etape")
        elif r["statut"] == "en_cours" and not t:
            d["statut"], d["etape"] = "echec", "Interrompue (redémarrage du site) : relance-la"
        out.append(d)
    return jsonify({"ok": True, "productions": out})


# ─────────────────────────── administration TUKEA (phase 7) ───────────────────────────
@bp.route("/studio/api/admin")
def api_admin():
    _init()
    proprio, admin, _ = _qui()
    if not admin:
        return jsonify({"ok": False}), 403
    a = _r()._app()
    with _db().get_db() as c:
        parts = []
        for slug, f in (getattr(a, "PARTENAIRES", {}) or {}).items():
            if slug == getattr(a, "ENSEIGNE_MAISON", "2kea_papeete"):
                continue
            n = c.execute("SELECT COUNT(*) FROM studio_projets WHERE proprietaire=? AND archive=0", (slug,)).fetchone()[0]
            pr = c.execute("SELECT COUNT(*), COALESCE(SUM(feuilles),0) FROM rames_qr WHERE programme LIKE 'studio:%' AND partenaire=?", (slug,)).fetchone()
            parts.append(dict(slug=slug, nom=f.get("nom", slug), projets=n, productions=pr[0], feuilles=pr[1], **_droits(slug)))
        journal = [dict(x) for x in c.execute("SELECT le, qui, projet_id, quoi FROM studio_journal ORDER BY id DESC LIMIT 60")]
        tot = c.execute("SELECT COUNT(*) FROM studio_projets WHERE archive=0").fetchone()[0]
        prod = c.execute("SELECT COUNT(*), COALESCE(SUM(feuilles),0) FROM rames_qr WHERE programme LIKE 'studio:%'").fetchone()
        echecs = [dict(x) for x in c.execute("SELECT id, cree_le, nom, message FROM rames_qr WHERE programme LIKE 'studio:%' AND statut='echec' ORDER BY id DESC LIMIT 10")]
    return jsonify({"ok": True, "partenaires": parts, "journal": journal, "stats": {"projets": tot, "productions": prod[0], "feuilles": prod[1]},
                    "incidents": echecs})


@bp.route("/studio/api/admin/droits", methods=["POST"])
def api_admin_droits():
    _init()
    proprio, admin, nom = _qui()
    if not admin:
        return jsonify({"ok": False}), 403
    d = request.get_json(force=True, silent=True) or {}
    slug = str(d.get("partenaire") or "")
    if slug not in (getattr(_r()._app(), "PARTENAIRES", {}) or {}):
        return jsonify({"ok": False}), 400
    cur = _droits(slug)
    for k in ("studio", "production"):
        if k in d:
            cur[k] = bool(d[k])
    with _db().get_db() as c:
        c.execute("INSERT OR REPLACE INTO studio_droits (partenaire, production, studio, maj_le) VALUES (?,?,?,?)",
                  (slug, int(cur["production"]), int(cur["studio"]), _maintenant()))
        _journal(c, nom, None, "🔐 Droits %s : Studio %s, production %s" % (slug, "oui" if cur["studio"] else "non", "oui" if cur["production"] else "non"))
    return jsonify({"ok": True, "droits": cur})


# ─────────────────────────── 🎨 dessin refait en traits fins par TUKEA (23/12) ───────────────────────────
#   « une option de retrouver une image avec des traits plus fins et magnifiques, comme nous l'avons fait
#   pour l'économie de toner » : le partenaire demande ; l'équipe TUKEA refait le dessin et le dépose
#   directement dans le projet du partenaire (nouvelle version, l'ancienne reste dans l'historique).
def _maquette_de(proto):
    for e in proto.get("elements") or []:
        if e.get("type") == "image" and e.get("verrou") and (proto.get("images") or {}).get(e.get("img")):
            return e
    return None


@bp.route("/studio/api/projets/<int:pid>/demande_traits_fins", methods=["POST"])
def api_demande_traits_fins(pid):
    _init()
    proprio, admin, nom = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    d = request.get_json(force=True, silent=True) or {}
    with _db().get_db() as c:
        r = _projet(c, pid, proprio, admin)
        if not r:
            return jsonify({"ok": False, "message": "Enregistre d'abord ton prototype"}), 404
        if not _maquette_de(json.loads(r["proto"])):
            return jsonify({"ok": False, "message": "Ce prototype n'a pas de maquette importée"}), 400
        deja = c.execute("SELECT id FROM studio_demandes WHERE projet_id=? AND statut='attente'", (pid,)).fetchone()
        if deja:
            return jsonify({"ok": True, "id": deja["id"], "deja": True})
        cur = c.execute("INSERT INTO studio_demandes (projet_id, proprietaire, demande_le, note, qui) VALUES (?,?,?,?,?)",
                        (pid, r["proprietaire"], _maintenant(), str(d.get("note") or "")[:300], nom))
        _journal(c, nom, pid, "🎨 Demande de dessin refait en traits fins")
        projet = r["nom"]
    # 🔔 alerte à l'équipe (mêmes adresses que MANA DEVIS), en tâche de fond
    threading.Thread(target=lambda: _r()._alerte_equipe(
        "🎨 STUDIO — %s demande un dessin refait (%s)" % (nom, projet),
        "Ia ora na,\n\n%s demande un dessin refait en traits fins pour son prototype « %s ».\n\n"
        "Pour le traiter : manaprint.app/studio → 🛡 Admin → « Dessins à refaire »\n"
        "  1. ⬇ Maquette : télécharger son image\n"
        "  2. refaire le dessin en traits fins\n"
        "  3. ⬆ Déposer le dessin refait : il arrive directement dans son projet\n\n"
        "MANA PRINT STUDIO by TUKEA" % (nom, projet)), daemon=True).start()
    return jsonify({"ok": True, "id": cur.lastrowid})


@bp.route("/studio/api/demandes")
def api_demandes():
    _init()
    proprio, admin, _ = _qui()
    if not proprio:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        q = ("SELECT d.*, p.nom AS projet FROM studio_demandes d LEFT JOIN studio_projets p ON p.id=d.projet_id")
        rows = c.execute(q + " ORDER BY d.id DESC LIMIT 80").fetchall() if admin else \
            c.execute(q + " WHERE d.proprietaire=? ORDER BY d.id DESC LIMIT 80", (proprio,)).fetchall()
    return jsonify({"ok": True, "demandes": [dict(x) for x in rows]})


@bp.route("/studio/api/demandes/<int:did>/maquette")
def api_demande_maquette(did):
    """L'équipe télécharge la maquette du partenaire pour la refaire."""
    _init()
    proprio, admin, _ = _qui()
    if not admin:
        return jsonify({"ok": False}), 403
    with _db().get_db() as c:
        d = c.execute("SELECT * FROM studio_demandes WHERE id=?", (did,)).fetchone()
        r = c.execute("SELECT proto, nom FROM studio_projets WHERE id=?", (d["projet_id"] if d else 0,)).fetchone()
    if not r:
        return jsonify({"ok": False}), 404
    p = json.loads(r["proto"])
    e = _maquette_de(p)
    if not e:
        return jsonify({"ok": False}), 404
    import base64
    tete, b64 = p["images"][e["img"]].split(",", 1)
    ext = "png" if "png" in tete else "jpg"
    return send_file(io.BytesIO(base64.b64decode(b64)), mimetype="image/" + ("png" if ext == "png" else "jpeg"),
                     as_attachment=True, download_name="MAQUETTE_%s_%d.%s" % (re.sub(r"\W+", "_", r["nom"]), did, ext))


@bp.route("/studio/api/demandes/<int:did>/deposer", methods=["POST"])
def api_demande_deposer(did):
    """L'équipe dépose le dessin refait : il remplace la maquette du projet (nouvelle version)."""
    _init()
    proprio, admin, nom = _qui()
    if not admin:
        return jsonify({"ok": False}), 403
    f = request.files.get("image")
    if not f:
        return jsonify({"ok": False, "message": "Choisis l'image refaite"}), 400
    from PIL import Image
    import base64
    try:
        im = Image.open(f.stream)
        im.load()
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            fond = Image.new("RGBA", im.size, (255, 255, 255, 255))
            fond.alpha_composite(im)
            im = fond
        im = im.convert("RGB")
        im.thumbnail((2480, 2480))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=92)
    except Exception:
        return jsonify({"ok": False, "message": "Image illisible (PNG ou JPG)"}), 400
    url = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    with _db().get_db() as c:
        d = c.execute("SELECT * FROM studio_demandes WHERE id=?", (did,)).fetchone()
        r = c.execute("SELECT * FROM studio_projets WHERE id=?", (d["projet_id"] if d else 0,)).fetchone()
        if not r:
            return jsonify({"ok": False}), 404
        p = json.loads(r["proto"])
        e = _maquette_de(p)
        if not e:
            return jsonify({"ok": False, "message": "Le projet n'a plus de maquette"}), 400
        # même place et même largeur ; la hauteur suit l'image (rien n'est déformé)
        h_new = _f_num(e["w"]) * im.height / max(im.width, 1)
        e["y"] = _f_num(e["y"]) + (_f_num(e["h"]) - h_new) / 2
        e["h"] = h_new
        p["images"][e["img"]] = url
        txt = json.dumps(p, ensure_ascii=False)
        v = r["version"] + 1
        c.execute("UPDATE studio_projets SET proto=?, version=?, maj_le=?, maj_par=? WHERE id=?", (txt, v, _maintenant(), "TUKEA", r["id"]))
        c.execute("INSERT INTO studio_versions (projet_id, version, proto, cree_le, qui) VALUES (?,?,?,?,?)", (r["id"], v, txt, _maintenant(), "TUKEA"))
        c.execute("UPDATE studio_demandes SET statut='faite', faite_le=? WHERE id=?", (_maintenant(), did))
        _journal(c, nom, r["id"], "🎨 Dessin refait en traits fins déposé (version %d)" % v)
    return jsonify({"ok": True, "version": v})


def _f_num(v):
    try:
        return float(v)
    except Exception:
        return 0.0
