# -*- coding: utf-8 -*-
"""MANAPRINT — COMMANDE EXPRESS (09/12/2026, demande de Maeva).

« Il faut que l'on digitalise les commandes par téléphone, parce que lorsqu'on est occupé
on n'a pas le temps de prendre les commandes. »

  CLIENT   — manaprint.app/commande
     Le client choisit lui-même ses jeux (paquet de 25 / rame de 500) et ses articles,
     son mode d'envoi (retrait, coursier, bateau, avion), son nom et son téléphone.
     La commande arrive toute seule dans « Commande reçue » de la Livraison numérique
     (manaprint.app/livraison) + un email d'alerte à l'équipe (mêmes adresses que MANA DEVIS).
     Le client reçoit son lien de suivi.

  VENDEUSE — manaprint.app/commande/equipe
     Le même écran à gros boutons pour noter une commande au téléphone en 20 secondes
     (connexion = le code de la Livraison numérique). Le nom de la vendeuse est noté.

Les articles et les prix viennent du catalogue de cheztukea.app (comme MANA DEVIS).
Rien n'est encaissé ici : le prix affiché est une estimation, réglée à la confirmation.
"""
import os
import re
import json
import time
import secrets
import threading

from flask import Blueprint, jsonify, request, session, render_template, redirect

import livraison as _liv

bp = Blueprint("commande", __name__)

# 🔗 16/12 : MANA DEVIS suit la commande d'origine (devis → facture → payée → commande « 💳 Payée »)
try:
    import facturation as _fac_1612
    _liv.brancher_mana_devis(_fac_1612)
except Exception as _e_1612:
    print("[COMMANDE] branchement MANA DEVIS :", repr(_e_1612))

MODES_ENVOI = {
    "retrait": "🏪 Retrait en boutique à Papeete",
    "coursier": "🛵 Coursier du client",
    "bateau": "🚢 Colis déposé au bateau",
    "avion": "✈️ Colis déposé à l'avion",
}

_CATALOGUE = {"le": 0, "data": None}
_ANTI_SPAM = {}          # ip -> [horodatages]


def _catalogue():
    """Articles et prix de cheztukea.app (gardés 5 minutes en mémoire)."""
    import urllib.request
    if _CATALOGUE["data"] and time.time() - _CATALOGUE["le"] < 300:
        return _CATALOGUE["data"]
    cle = os.environ.get("MANAPRINT_IMPORT_CLE", "").strip()
    url = os.environ.get("CHEZTUKEA_CATALOGUE_URL", "").strip() or "https://cheztukea.app/api/catalogue-prive"
    if not cle:
        return _CATALOGUE["data"]
    try:
        req = urllib.request.Request(url, headers={"X-Cle-Boutique": cle, "User-Agent": "MANACOMMANDE/1.0"})
        with urllib.request.urlopen(req, timeout=20) as rep:
            data = json.loads(rep.read().decode("utf-8"))
        if data.get("ok"):
            _CATALOGUE.update(le=time.time(), data=data)
    except Exception as e:
        print("[COMMANDE] catalogue injoignable :", repr(e)[:160])
    return _CATALOGUE["data"]


def _pas_de_rame(nom):
    """16/12 : un article dont le nom donne déjà un nombre de feuilles (« P6 couleur 100 feuilles »)
    ou un carton n'est PAS un jeu en rame : on ne propose jamais « rame de 500 feuilles » dessus."""
    n = nom.lower()
    return bool(re.search(r"\d+\s*(feuilles?\b|f\.)", n)) or n.startswith("carton")


def _public(data, equipe=False):
    """Ne garde que ce que le client doit voir (noms + prix publics).
    16/12 : les articles « 🧾 caisse seulement » de cheztukea.app ne sont plus proposés au client."""
    out = []
    for p in (data or {}).get("produits") or []:
        nom = str(p.get("nom") or "").strip()
        if not nom:
            continue
        if p.get("caisse_seul") and not equipe:
            continue
        if p.get("article"):
            out.append({"nom": nom, "article": True, "prix": p.get("prix") or 0,
                        "options": [str(o) for o in (p.get("options") or [])][:12]})
        else:
            rame = not _pas_de_rame(nom)
            out.append({"nom": nom, "article": False,
                        "m25": p.get("m25") or 0, "m500": (p.get("m500") or 0) if rame else 0,
                        "nm25": p.get("nm25") or 0, "nm500": (p.get("nm500") or 0) if rame else 0})
            if not (out[-1]["m25"] or out[-1]["nm25"] or out[-1]["m500"] or out[-1]["nm500"]):
                out.pop()
    return out


def _tarifs(equipe, membre):
    """{désignation exacte de la page : prix unitaire} — recalculé ici, jamais celui envoyé par la page."""
    t = {}
    for p in _public(_catalogue(), equipe):
        if p["article"]:
            for o in (p["options"] or [""]):
                t[p["nom"] + (" — " + o if o else "")] = p["prix"] or 0
        else:
            p25, p500 = (p["m25"], p["m500"]) if membre else (p["nm25"], p["nm500"])
            if p25:
                t[p["nom"] + " — paquet de 25 feuilles"] = p25
            if p500:
                t[p["nom"] + " — rame de 500 feuilles"] = p500
    return t


# 16/12 : les devis faits depuis la Livraison numérique prennent ces prix pour les anciennes commandes
_liv.PRIX_CATALOGUE = lambda membre: _tarifs(True, membre)


def _xpf(n):
    return "{:,}".format(int(n or 0)).replace(",", " ") + " F"


# ── pages ─────────────────────────────────────────────────────────────────
@bp.route("/commande")
def page_client():
    return render_template("commande.html", equipe=False, prenom="")


@bp.route("/commande/equipe")
def page_equipe():
    if not session.get("livraison_equipe"):
        return redirect("/livraison")
    return render_template("commande.html", equipe=True, prenom=session.get("livraison_prenom") or "")


@bp.route("/commande/api/catalogue")
def api_catalogue():
    data = _catalogue()
    if not data:
        return jsonify({"ok": False, "message": "Catalogue momentanément indisponible — appelez le 89 22 23 05"}), 502
    r = jsonify({"ok": True, "produits": _public(data, bool(session.get("livraison_equipe"))),
                 "modes": [[k, v] for k, v in MODES_ENVOI.items()]})
    r.headers["Cache-Control"] = "no-store"
    return r


# ── l'envoi de la commande ────────────────────────────────────────────────
def _trop_de_commandes(ip):
    maintenant = time.time()
    liste = [t for t in _ANTI_SPAM.get(ip, []) if maintenant - t < 3600]
    _ANTI_SPAM[ip] = liste
    if len(liste) >= 6:
        return True
    liste.append(maintenant)
    return False


@bp.route("/commande/api/envoyer", methods=["POST"])
def api_envoyer():
    d = request.get_json(force=True, silent=True) or {}
    equipe = bool(session.get("livraison_equipe")) and bool(d.get("equipe"))
    if d.get("site"):                      # piège à robots (champ caché)
        return jsonify({"ok": True, "lien": ""})
    if not equipe:
        ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()
        if _trop_de_commandes(ip):
            return jsonify({"ok": False, "message": "Trop de commandes d'un coup — appelez-nous au 89 22 23 05"}), 429
    client = re.sub(r"\s+", " ", str(d.get("client") or "")).strip()[:80]
    tel = re.sub(r"[^\d+ ]", "", str(d.get("telephone") or "")).strip()[:30]
    if not client:
        return jsonify({"ok": False, "message": "Le nom est obligatoire"}), 400
    if len(re.sub(r"\D", "", tel)) < 6:
        return jsonify({"ok": False, "message": "Le numéro de téléphone est obligatoire"}), 400
    lignes = []
    total = 0
    tarifs = _tarifs(equipe, bool(d.get("membre")))
    refuses = []
    for a in (d.get("articles") or [])[:120]:
        try:
            q = max(1, min(999, int(a.get("qte") or 1)))
        except Exception:
            q = 1
        nom = re.sub(r"\s+", " ", str(a.get("designation") or "")).strip()[:160]
        if not nom:
            continue
        if tarifs and nom not in tarifs:
            refuses.append(nom)          # plus au catalogue (ou « caisse seulement » / pas en rame)
            continue
        if tarifs:
            pu = int(tarifs[nom] or 0)   # 16/12 : le prix vient du catalogue, pas de la page
        else:
            try:
                pu = max(0, int(a.get("prix") or 0))
            except Exception:
                pu = 0
        total += q * pu
        lignes.append((str(q), nom, pu))
    if refuses and not lignes:
        return jsonify({"ok": False, "message": "Ces articles ne se commandent plus en ligne : %s. "
                        "Rechargez la page ou appelez le 89 22 23 05." % ", ".join(refuses[:5])}), 400
    if not lignes:
        return jsonify({"ok": False, "message": "Choisissez au moins un article"}), 400
    mode = d.get("mode") if d.get("mode") in MODES_ENVOI else "retrait"
    notes = ["Envoi : " + MODES_ENVOI[mode]]
    notes.append("⭐ Membre" if d.get("membre") else "Non-membre")
    if total:
        notes.append("Montant estimé : " + _xpf(total) + " — à régler en espèces")
    if d.get("adresse"):
        notes.append("Adresse : " + str(d["adresse"]).strip()[:200])
    if d.get("note"):
        notes.append(("Note : " if equipe else "Note du client : ") + str(d["note"]).strip()[:300])
    origine = "telephone" if equipe else "en_ligne"
    qui = (session.get("livraison_prenom") or "Équipe") if equipe else "Client (manaprint.app/commande)"
    now = _liv._maintenant()
    with _liv._db() as c:
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        cur = c.execute(
            "INSERT INTO livraisons (code, ref, client, telephone, email, ile, notes, origine,"
            " statut, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (code, "", client, tel, str(d.get("email") or "").strip()[:120],
             str(d.get("ile") or "").strip()[:60], " · ".join(notes)[:600], origine,
             "recue", now, qui, now))
        lid = cur.lastrowid
        ref = ("TEL-%04d" if equipe else "WEB-%04d") % lid
        c.execute("UPDATE livraisons SET ref=? WHERE id=?", (ref, lid))
        for i, (q, n, pu) in enumerate(lignes):
            c.execute("INSERT INTO livraison_articles (livraison_id, ordre, qte, designation, prix) VALUES (?,?,?,?,?)",
                      (lid, i, q, n, int(pu or 0)))
        # 💵 Commande express = paiement en ESPÈCES → « En attente de paiement » tant que rien n'est encaissé
        c.execute("UPDATE livraisons SET paiement='a_regler', montant=?, mode_paiement='especes' WHERE id=?",
                  (int(total or 0), lid))
        c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                  (lid, now, qui, ("📞 Commande prise au téléphone par %s (%d articles)" % (qui, len(lignes)))
                   if equipe else ("🛒 Commande passée en ligne par le client (%d articles)" % len(lignes)),
                   "creation"))
        dos = _liv._dossier(c, lid, hote="manaprint.app")
    lien = dos.get("lien") or ""
    if not equipe:
        _alerter_equipe(ref, client, tel, MODES_ENVOI[mode], lignes, total, lien,
                        "⭐ Membre" if d.get("membre") else "Non-membre", refuses)
    wa = _liv._numero_whatsapp(tel)
    msg = ("Ia ora na %s 🌺 Votre commande %s chez 2KEA & Associé · Chez TUKEA est bien notée"
           "%s. Suivez-la ici : %s — Mauruuru !") % (
        client.split(" ")[0], ref, (" (" + _xpf(total) + " à régler)") if total else "", lien)
    return jsonify({"ok": True, "ref": ref, "lien": lien, "total": total,
                    "wa": ("https://wa.me/%s?text=%s" % (wa, _url(msg))) if wa else "", "message": msg})


def _url(s):
    import urllib.parse
    return urllib.parse.quote(s)


def _destinataires():
    """Mêmes adresses d'alerte que MANA DEVIS (variable Railway MANADEVIS_ALERTES)."""
    try:
        import facturation as _fac
        return _fac._destinataires_alertes()
    except Exception:
        brut = os.environ.get("MANADEVIS_ALERTES", "").strip()
        return [a.strip() for a in brut.split(",") if _liv._email_valide(a.strip())]


def _ligne_prix(q, n, pu):
    """« · 4 × AUSTRALES — paquet de 25 feuilles · 150 F l'unité = 600 F » (16/12 : prix à chaque ligne)."""
    if not pu:
        return "· %s × %s · prix à confirmer" % (q, n)
    return "· %s × %s · %s l'unité = %s" % (q, n, _xpf(pu), _xpf(int(q) * pu))


def _alerter_equipe(ref, client, tel, envoi, lignes, total, lien, tarif="", refuses=()):
    """🔔 Email à l'équipe. Ne bloque jamais la commande du client."""
    def tache():
        try:
            dest = _destinataires()
            if not dest or not _liv.SMTP_USER or not _liv.SMTP_PASS:
                return
            import smtplib
            from email.message import EmailMessage
            m = EmailMessage()
            m["Subject"] = "🛒 Nouvelle commande %s — %s%s" % (ref, client, (" (" + _xpf(total) + ")") if total else "")
            m["From"] = "Commande express <%s>" % _liv.SMTP_USER
            m["To"] = ", ".join(dest)
            m.set_content(
                "Ia ora na l'équipe 🌺\n\nNouvelle commande passée en ligne :\n\n"
                "Client : %s\nTéléphone : %s\nEnvoi : %s\nTarif : %s\n\n%s\n\nTOTAL : %s%s\n\n"
                "À préparer dans la Livraison numérique : https://manaprint.app/livraison\n"
                "Suivi client : %s\n\n— Commande express" % (
                    client, tel, envoi, tarif or "—", "\n".join(_ligne_prix(q, n, pu) for q, n, pu in lignes),
                    _xpf(total) if total else "—",
                    ("\n\n⚠️ Retiré(s) de la commande (plus proposé(s) en ligne) : " + ", ".join(refuses))
                    if refuses else "", lien))
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s_:
                s_.login(_liv.SMTP_USER, _liv.SMTP_PASS)
                s_.send_message(m)
        except Exception as e:
            print("[COMMANDE] alerte équipe :", repr(e)[:200])
    threading.Thread(target=tache, daemon=True).start()
