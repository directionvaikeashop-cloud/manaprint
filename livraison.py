# -*- coding: utf-8 -*-
"""MANAPRINT — LIVRAISON NUMÉRIQUE (22/11/2026, idée de Maeva).

Le suivi des commandes de 2KEA & Associé / Chez TUKEA, de la préparation au
bateau, en s'inspirant du catalogue numérique :

  ÉQUIPE  — manaprint.app/livraison
     · code d'accès commun + prénom (on sait qui a validé quoi)
     · créer une commande (à la main, ou en COLLANT la commande de la boutique)
     · préparer : chaque article « ✓ Je valide » / « ✗ Je ne valide pas »
     · « Commande préparée » -> notification à l'équipe (écran + son) et au
       client (message WhatsApp tout prêt, avec son lien de suivi)
     · au bateau : photos du bac / du conteneur prises au téléphone
       -> le client les reçoit par son lien

  CLIENT  — manaprint.app/suivi/<code>
     · page à son nom : étapes, articles, photos du bateau, contact
     · elle se met à jour toute seule

Tout est rangé dans la même base que MANAPRINT (tables livraison_*) et les
photos sur le volume persistant, à côté de la base (/data/livraisons_photos).
"""
import io
import os
import re
import json
import secrets
import sqlite3
from datetime import datetime, timedelta
from contextlib import contextmanager
from functools import wraps

from flask import (Blueprint, jsonify, request, session, render_template,
                   send_file, abort, redirect)

bp = Blueprint("livraison", __name__)

DB_PATH = os.environ.get("MANAPRINT_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "manaprint.db"))
PHOTOS_DIR = os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "livraisons_photos")
# 🔑 code d'accès de l'équipe — à changer dans Railway (variable MANAPRINT_LIVRAISON_CODE)
CODE_EQUIPE = os.environ.get("MANAPRINT_LIVRAISON_CODE", "TUKEA-PREPA")
TEL_BOUTIQUE = os.environ.get("MANAPRINT_TEL_BOUTIQUE", "89 22 23 05")
NOM_BOUTIQUE = "2KEA & Associé · Chez TUKEA"

# ✉️ 22/11 (Maeva : « l'option mail du client ») — même boîte d'envoi que MANAPRINT
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")

STATUTS = ["recue", "preparation", "preparee", "bateau", "livree"]
LIBELLES = {
    "recue": "Commande reçue",
    "preparation": "En préparation",
    "preparee": "Commande préparée",
    "bateau": "Déposée au bateau",
    "livree": "Livrée",
}

# 📦 22/12 (Maeva) : « une option LIVRAISON seulement — des clients font leurs courses dans
#    notre boutique physique de PAPEETE et nous devons juste assurer la livraison ; notre suivi
#    numérique, c'est de lui envoyer les données de son colis ».
#    Une « livraison seule » saute la préparation (rien à valider article par article) :
#       Colis reçus en boutique  →  Expédiés (bateau ou avion)  →  Livrés
#    et porte les DONNÉES DU COLIS : nombre de colis, bateau / avion, transporteur,
#    n° de connaissement / LTA, poids, départ, arrivée prévue.
STATUTS_LS = ["preparee", "bateau", "livree"]
TRANSPORTS = {"bateau": "🚢 Bateau", "avion": "✈️ Avion", "sur_place": "🚚 Livraison sur place"}
# 22/12 (Maeva) : « ajoute LIVRAISON SUR PLACE à part avion et bateau » — notre livreur porte les colis
MODES_TR = {
    "bateau": {"ico": "🚢", "etape": "Colis déposés au bateau", "par": "par bateau", "remis": "au bateau",
               "qui": "Bateau", "ref": "N° de connaissement", "court": "connaissement", "frais": "par bateau"},
    "avion": {"ico": "✈️", "etape": "Colis expédiés par avion", "par": "par avion", "remis": "à l'avion",
              "qui": "Compagnie aérienne", "ref": "N° de LTA", "court": "LTA", "frais": "par avion"},
    "sur_place": {"ico": "🚚", "etape": "Colis en cours de livraison", "par": "avec notre livreur",
                  "remis": "à notre livreur", "qui": "Livreur", "ref": "N° de bon de livraison", "court": "bon",
                  "frais": "sur place"},
}


def _tr(d):
    return MODES_TR.get(d.get("transport") or "bateau", MODES_TR["bateau"])


def _est_ls(d):
    return (d.get("type") or "") == "livraison"


def _libelle(d, st=None):
    st = st or d.get("statut")
    if _est_ls(d):
        return {"preparee": "Colis reçus en boutique",
                "bateau": _tr(d)["etape"],
                "livree": "Colis livrés"}.get(st, LIBELLES.get(st, st))
    if st == "bateau" and (d.get("transport") or "bateau") != "bateau":   # ✈️ 27/12 : commande partie par avion
        return {"avion": "Remise à l'avion", "sur_place": "En livraison"}.get(d.get("transport"), LIBELLES["bateau"])
    return LIBELLES.get(st, st)


def _donnees_colis(d):
    """Les données du colis, en lignes (libellé, valeur) — pour l'email, WhatsApp et la page client."""
    t = _tr(d)
    out = []
    if int(d.get("nb_colis") or 0):
        out.append(("Nombre de colis", str(int(d["nb_colis"]))))
    out.append(("Transport", TRANSPORTS.get(d.get("transport") or "bateau", "🚢 Bateau")))
    if d.get("bateau"):
        out.append((t["qui"], d["bateau"]))
    if d.get("ref_expedition"):
        out.append((t["ref"], d["ref_expedition"]))
    if d.get("poids"):
        out.append(("Poids", d["poids"]))
    if d.get("ile"):
        out.append(("Destination", d["ile"]))
    if d.get("offerte"):
        out.append(("Livraison", "🎁 Offerte"))
    if d.get("depart"):
        out.append(("Départ", d["depart"]))
    if d.get("arrivee"):
        out.append(("Arrivée prévue", d["arrivee"]))
    return out


def _maintenant():
    """Heure de Tahiti (UTC-10), au format ISO court."""
    return (datetime.utcnow() - timedelta(hours=10)).strftime("%d/%m/%Y à %Hh%M")


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
    except Exception:
        pass
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_tables():
    with _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS livraisons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE, ref TEXT, client TEXT, telephone TEXT, ile TEXT,
            bateau TEXT, depart TEXT, notes TEXT, origine TEXT,
            statut TEXT DEFAULT 'recue', cree_le TEXT, cree_par TEXT,
            prepare_le TEXT, prepare_par TEXT, bateau_le TEXT, bateau_par TEXT,
            livre_le TEXT, maj_le TEXT, archive INTEGER DEFAULT 0)""")
        _cols = [r[1] for r in c.execute("PRAGMA table_info(livraisons)")]
        if "email" not in _cols:
            c.execute("ALTER TABLE livraisons ADD COLUMN email TEXT")
        # 💰 16/12 (Maeva) : payée / à régler, et le devis MANA DEVIS fait depuis la commande
        for _col, _def in (("paiement", "TEXT DEFAULT ''"), ("devis_id", "INTEGER"), ("montant", "INTEGER DEFAULT 0"),
                           ("mode_paiement", "TEXT DEFAULT ''"),
                           # 📦 22/12 : livraison seule + données du colis
                           ("type", "TEXT DEFAULT 'commande'"), ("nb_colis", "INTEGER DEFAULT 0"),
                           ("transport", "TEXT DEFAULT 'bateau'"), ("ref_expedition", "TEXT DEFAULT ''"),
                           ("poids", "TEXT DEFAULT ''"), ("arrivee", "TEXT DEFAULT ''"),
                           ("facture_id", "INTEGER"),
                           ("offerte", "INTEGER DEFAULT 0")):        # 🎁 22/12 : livraison offerte
            if _col not in _cols:
                c.execute("ALTER TABLE livraisons ADD COLUMN %s %s" % (_col, _def))
        # 16/12 (Maeva) : un « acompte versé » mis automatiquement (pas confirmé par l'équipe)
        #                 redevient « ⏳ Acompte en attente de versement »
        try:
            c.execute("UPDATE livraisons SET paiement='acompte_attente' WHERE paiement='acompte' AND id NOT IN "
                      "(SELECT livraison_id FROM livraison_journal WHERE type='paiement')")
        except sqlite3.Error:
            pass
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            livraison_id INTEGER, ordre INTEGER, qte TEXT, designation TEXT,
            etat TEXT DEFAULT '', motif TEXT, par TEXT, le TEXT)""")
        if "prix" not in [r[1] for r in c.execute("PRAGMA table_info(livraison_articles)")]:
            c.execute("ALTER TABLE livraison_articles ADD COLUMN prix INTEGER DEFAULT 0")   # prix unitaire connu (16/12)
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            livraison_id INTEGER, fichier TEXT, legende TEXT, par TEXT, le TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            livraison_id INTEGER, le TEXT, qui TEXT, quoi TEXT, type TEXT)""")
        # 📦 22/12 (Maeva) : « on livre une partie de la commande et le reste arrive ensuite »
        if "envoi" not in [r[1] for r in c.execute("PRAGMA table_info(livraison_articles)")]:
            c.execute("ALTER TABLE livraison_articles ADD COLUMN envoi INTEGER")
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_envois (
            id INTEGER PRIMARY KEY AUTOINCREMENT, livraison_id INTEGER, numero INTEGER,
            transport TEXT, bateau TEXT, ref_expedition TEXT, depart TEXT, arrivee TEXT, nb_colis INTEGER,
            note TEXT, statut TEXT DEFAULT 'parti', cree_le TEXT, cree_par TEXT, livre_le TEXT)""")
        # 🔁 22/12 (Maeva) : retours / échanges de jeux (souvent pendant une livraison sur place)
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_retours (
            id INTEGER PRIMARY KEY AUTOINCREMENT, livraison_id INTEGER,
            rendus TEXT, echange TEXT, motif TEXT, difference INTEGER DEFAULT 0, note TEXT,
            statut TEXT DEFAULT 'demande', cree_le TEXT, cree_par TEXT, maj_le TEXT, maj_par TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS livraison_reglages (
            cle TEXT PRIMARY KEY, valeur TEXT)""")
    os.makedirs(PHOTOS_DIR, exist_ok=True)


try:
    init_tables()
except Exception as _e:
    print("[LIVRAISON] tables :", repr(_e))


# ── outils ────────────────────────────────────────────────────────────────
def _equipe_requise(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("livraison_equipe"):
            return jsonify({"ok": False, "message": "Connexion de l'équipe nécessaire"}), 403
        return f(*a, **k)
    return w


def _qui():
    return session.get("livraison_prenom") or "Équipe"


def _numero_whatsapp(tel):
    """89 22 23 05 -> 68989222305 (Polynésie) ; garde un numéro déjà international."""
    d = re.sub(r"\D", "", tel or "")
    if not d:
        return ""
    if d.startswith("00"):
        d = d[2:]
    if len(d) == 8:
        d = "689" + d
    return d


def _email_valide(e):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e or ""))


def _corps_email(d, type_):
    """Un email clair et joli : titre, message, gros bouton vers la page de suivi."""
    import html as _h
    prenom = _h.escape((d.get("client") or "").split(" ")[0])
    if type_ == "envoi" and d.get("envois"):
        return _corps_email_envoi(d, _h, prenom)
    if _est_ls(d):
        t = _tr(d)
        if type_ == "bateau":
            sp = (d.get("transport") or "") == "sur_place"
            titre = ("Votre colis est en route %s" if sp else "Votre colis est parti %s") % t["ico"]
            texte = ("Vos colis ont été remis %s. Voici toutes les données de votre envoi%s.") % (
                t["remis"], "" if sp else " : gardez-les pour le retirer à l'arrivée")
            bouton = "Voir mon colis et les photos"
        else:
            titre = "Vos colis sont prêts à partir 📦"
            texte = "Nous avons bien vos achats en boutique : nous nous occupons de leur envoi."
            bouton = "Suivre mon colis"
    elif type_ == "bateau":
        t = _tr(d)   # ✈️ 27/12 : bateau, avion ou livraison sur place
        titre = "Votre commande est partie %s %s" % (t["par"], t["ico"]) if t["ico"] != "🚢" else "Votre commande est au bateau 🚢"
        texte = ("Vos colis sont remis %s%s%s. Retrouvez les photos du dépôt "
                 "sur votre page de suivi.") % (
            t["remis"], (" " + _h.escape(d["bateau"])) if d.get("bateau") else "",
            (" (départ " + _h.escape(d["depart"]) + ")") if d.get("depart") else "")
        bouton = "Voir les photos du dépôt"
    else:
        titre = "Votre commande est prête ✅"
        non = [a for a in d["articles"] if a["etat"] == "non"]
        texte = "Notre équipe a préparé %d article(s)%s." % (
            d["nb_ok"], (" — %d indisponible(s)" % len(non)) if non else "")
        bouton = "Suivre ma commande"
    lignes = "".join(
        '<tr><td style="padding:6px 10px;border-top:1px solid #e3e7e5;font-weight:700;color:#4a0e7a">%s</td>'
        '<td style="padding:6px 10px;border-top:1px solid #e3e7e5;%s">%s%s</td></tr>' % (
            _h.escape(a["qte"]), "color:#8a9592;text-decoration:line-through" if a["etat"] == "non" else "",
            _h.escape(a["designation"]), " — indisponible" if a["etat"] == "non" else "")
        for a in d["articles"])
    if _est_ls(d):
        lignes = "".join(
            '<tr><td style="padding:6px 10px;border-top:1px solid #e3e7e5;color:#5b6b68">%s</td>'
            '<td style="padding:6px 10px;border-top:1px solid #e3e7e5;font-weight:700;color:#4a0e7a">%s</td></tr>' % (
                _h.escape(k), _h.escape(v)) for k, v in _donnees_colis(d))
    html = """<!doctype html><html><body style="margin:0;background:#fdf7ff;font-family:Arial,Helvetica,sans-serif;color:#14211f">
<table width="100%%" cellpadding="0" cellspacing="0" style="background:#fdf7ff"><tr><td align="center" style="padding:24px 12px">
<table width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%%;background:#ffffff;border-radius:16px;overflow:hidden">
<tr><td style="background:#7b00d4;color:#fff;padding:26px 24px">
<div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;opacity:.85">Chez TUKEA · 2KEA &amp; Associé</div>
<div style="font-size:26px;font-weight:bold;margin-top:8px">Ia ora na %s 🌺</div>
<div style="opacity:.9;margin-top:4px">Commande %s%s</div></td></tr>
<tr><td style="padding:24px">
<div style="font-size:21px;font-weight:bold;color:#4a0e7a">%s</div>
<p style="font-size:15px;line-height:1.5">%s</p>
<p style="text-align:center;margin:22px 0"><a href="%s" style="background:#7b00d4;color:#fff;text-decoration:none;font-weight:bold;padding:14px 26px;border-radius:12px;display:inline-block">%s</a></p>
<table width="100%%" cellpadding="0" cellspacing="0" style="font-size:14px">%s</table>
<p style="font-size:13px;color:#5b6b68;margin-top:22px">Une question ? Répondez à cet email ou appelez-nous au %s.</p>
</td></tr></table></td></tr></table></body></html>""" % (
        prenom, _h.escape(d.get("ref") or ""), (" · " + _h.escape(d["ile"])) if d.get("ile") else "",
        titre, texte, d["lien"], bouton, lignes, TEL_BOUTIQUE)
    brut = "Ia ora na %s,\n\n%s\n%s\n\nVotre page de suivi : %s\n\n%s · %s" % (
        d.get("client") or "", titre, re.sub("<[^>]+>", "", texte), d["lien"], NOM_BOUTIQUE, TEL_BOUTIQUE)
    if _est_ls(d):
        brut = brut.replace("\n\nVotre page de suivi",
                            "\n\n" + "\n".join("%s : %s" % kv for kv in _donnees_colis(d)) + "\n\nVotre page de suivi")
    sujet = "%s — %s %s" % (titre, "envoi" if _est_ls(d) else "commande", d.get("ref") or "")
    return sujet, brut, html


def _corps_email_envoi(d, _h, prenom):
    """📦 Email « une partie de votre commande est partie, le reste arrive ensuite »."""
    e = d["envois"][-1]
    t = _tr(e)
    titre = "Une partie de votre commande est partie %s" % t["ico"]
    texte = "Envoi n°%d : %d article(s) remis %s.%s" % (
        e["numero"], len(e["articles"]), t["remis"],
        (" Le reste (%d article(s)) arrive ensuite : nous vous préviendrons." % len(d["reste"])) if d["reste"] else
        " C'est le dernier envoi : toute votre commande est partie.")
    td = '<td style="padding:6px 10px;border-top:1px solid #ead7f7;%s">%s</td>'
    lignes = "".join('<tr>' + td % ("font-weight:700;color:#4a0e7a", _h.escape(a["qte"])) + td % ("", _h.escape(a["designation"])) + '</tr>'
                     for a in e["articles"])
    lignes += "".join('<tr>' + td % ("color:#5b6b68", _h.escape(x["k"])) + td % ("font-weight:700", _h.escape(x["v"])) + '</tr>'
                      for x in e["donnees"])
    if d["reste"]:
        lignes += '<tr><td colspan="2" style="padding:12px 10px 4px;font-weight:700;color:#b26a00">⏳ Arrive ensuite</td></tr>'
        lignes += "".join('<tr>' + td % ("color:#b26a00", _h.escape(a["qte"])) + td % ("color:#b26a00", _h.escape(a["designation"])) + '</tr>'
                          for a in d["reste"])
    html = """<!doctype html><html><body style="margin:0;background:#fdf7ff;font-family:Arial,Helvetica,sans-serif;color:#14211f">
<table width="100%%" cellpadding="0" cellspacing="0" style="background:#fdf7ff"><tr><td align="center" style="padding:24px 12px">
<table width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%%;background:#ffffff;border-radius:16px;overflow:hidden">
<tr><td style="background:#7b00d4;color:#fff;padding:26px 24px">
<div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;opacity:.85">Chez TUKEA · 2KEA &amp; Associé</div>
<div style="font-size:26px;font-weight:bold;margin-top:8px">Ia ora na %s 🌺</div>
<div style="opacity:.9;margin-top:4px">Commande %s</div></td></tr>
<tr><td style="padding:24px"><div style="font-size:21px;font-weight:bold;color:#4a0e7a">%s</div>
<p style="font-size:15px;line-height:1.5">%s</p>
<p style="text-align:center;margin:22px 0"><a href="%s" style="background:#7b00d4;color:#fff;text-decoration:none;font-weight:bold;padding:14px 26px;border-radius:12px;display:inline-block">Suivre ma commande</a></p>
<table width="100%%" cellpadding="0" cellspacing="0" style="font-size:14px">%s</table>
<p style="font-size:13px;color:#5b6b68;margin-top:22px">Une question ? Répondez à cet email ou appelez-nous au %s.</p>
</td></tr></table></td></tr></table></body></html>""" % (
        prenom, _h.escape(d.get("ref") or ""), titre, texte, d["lien"], lignes, TEL_BOUTIQUE)
    brut = "Ia ora na %s,\n\n%s\n%s\n\nDans cet envoi :\n%s\n%s%s\n\nVotre page de suivi : %s\n\n%s · %s" % (
        d.get("client") or "", titre, texte, "\n".join("• %s %s" % (a["qte"], a["designation"]) for a in e["articles"]),
        "\n".join("%s : %s" % (x["k"], x["v"]) for x in e["donnees"]),
        ("\n\nArrive ensuite :\n" + "\n".join("• %s %s" % (a["qte"], a["designation"]) for a in d["reste"])) if d["reste"] else "",
        d["lien"], NOM_BOUTIQUE, TEL_BOUTIQUE)
    return "%s — commande %s" % (titre, d.get("ref") or ""), brut, html


def _envoyer_email_client(lid, type_, qui):
    """Envoie l'email au client en tâche de fond et note le résultat dans l'historique."""
    import threading
    hote = request.host

    def tache():
        with _db() as c:
            d = _dossier(c, lid, hote=hote)
        if not d or not _email_valide(d.get("email")):
            return
        if not SMTP_USER or not SMTP_PASS:
            ok, msg = False, "boîte d'envoi non configurée (SMTP_USER / SMTP_PASS sur Railway)"
        else:
            try:
                import smtplib
                from email.message import EmailMessage
                sujet, brut, html = _corps_email(d, type_)
                m = EmailMessage()
                m["Subject"] = sujet
                m["From"] = "Chez TUKEA <%s>" % SMTP_USER
                m["To"] = d["email"]
                m["Reply-To"] = SMTP_USER
                m.set_content(brut)
                m.add_alternative(html, subtype="html")
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s_:
                    s_.login(SMTP_USER, SMTP_PASS)
                    s_.send_message(m)
                ok, msg = True, ""
            except Exception as e:
                ok, msg = False, str(e)[:160]
        with _db() as c:
            c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                      (lid, _maintenant(), qui,
                       ("✉️ Email « %s » envoyé à %s" % ("Envoi partiel" if type_ == "envoi" else _libelle(d, type_), d["email"])) if ok
                       else ("⚠️ Email non parti : " + msg), "email_ok" if ok else "email_err"))
    try:
        threading.Thread(target=tache, daemon=True).start()
    except Exception as e:
        print("[LIVRAISON] email :", repr(e))


def _journal(c, lid, quoi, type_="info"):
    c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
              (lid, _maintenant(), _qui(), quoi, type_))
    c.execute("UPDATE livraisons SET maj_le=? WHERE id=?", (_maintenant(), lid))


def _reglage(c, cle, defaut=""):
    r = c.execute("SELECT valeur FROM livraison_reglages WHERE cle=?", (cle,)).fetchone()
    return r["valeur"] if r else defaut


def _analyser_articles(texte):
    """Une ligne = un article. « 3 x OHANA 75 » / « 3 OHANA 75 » / « OHANA 75 x3 »."""
    out = []
    for ligne in (texte or "").splitlines():
        l = ligne.strip(" \t-•*·")
        if not l:
            continue
        qte, nom = "1", l
        m = re.match(r"^(\d+)\s*(?:x|×|X|\*)?\s+(.+)$", l)
        if m:
            qte, nom = m.group(1), m.group(2)
        else:
            m = re.match(r"^(.+?)\s*(?:x|×|X|\*)\s*(\d+)$", l)
            if m:
                nom, qte = m.group(1), m.group(2)
        out.append((qte, nom.strip()[:160]))
    return out[:200]


# ── 💰 16/12 : PAYÉE ou EN ATTENTE DE PAIEMENT (demande de Maeva) ─────────────
PAIEMENT_LIB = {"payee": "💳 Payée", "acompte": "💵 Acompte versé", "a_regler": "⏳ En attente de paiement",
                # 16/12 (Maeva) : un acompte n'est « versé » que quand l'équipe l'a confirmé à la main
                "acompte_attente": "⏳ Acompte en attente de versement"}


def _etat_paiement(d):
    """L'état réglé à la main gagne ; sinon on le déduit de l'origine de la commande."""
    p = (d.get("paiement") or "").strip()
    if p in PAIEMENT_LIB:
        return p
    o = (d.get("origine") or "").strip()
    notes = (d.get("notes") or "").lower()
    if o == "facture":
        return "payee"
    if o == "boutique":                         # cheztukea.app : payée en ligne / acompte espèces
        return "acompte_attente" if "reste" in notes else "payee"
    return "a_regler"                          # commande express, téléphone, saisie à la main


MODE_PAIEMENT_LIB = {"carte": "💳 Carte", "especes": "💵 Espèces", "virement": "🏦 Virement"}


def _mode_paiement(d):
    """16/12 (Maeva) : COMMENT le client paie. Seule la CARTE (payée en ligne sur cheztukea.app)
    règle les articles d'avance ; la Commande express se paie en ESPÈCES → pas payée tant que
    l'équipe ne l'a pas encaissée."""
    m = (d.get("mode_paiement") or "").strip()
    if m in MODE_PAIEMENT_LIB:
        return m
    notes = (d.get("notes") or "").lower()
    o = (d.get("origine") or "").strip()
    if o == "boutique":
        if "carte" in notes:
            return "carte"
        if "virement" in notes:
            return "virement"
        return "especes"
    if o in ("en_ligne", "telephone"):
        return "especes"
    return ""


def _suivi_devis(c, d):
    """Le devis MANA DEVIS fait depuis cette commande, et sa facture. Une facture PAYÉE marque
    la commande payée toute seule."""
    if not d.get("devis_id"):
        return None
    try:
        dv = c.execute("SELECT id, numero, statut, lie_id, total_ttc FROM fac_documents WHERE id=?",
                       (d["devis_id"],)).fetchone()
    except sqlite3.Error:
        return None
    if not dv:
        return None
    out = {"id": dv["id"], "numero": dv["numero"] or "brouillon", "statut": dv["statut"],
           "total": dv["total_ttc"] or 0, "facture": None}
    if dv["lie_id"]:
        fa = c.execute("SELECT id, numero, statut, total_ttc FROM fac_documents WHERE id=?",
                       (dv["lie_id"],)).fetchone()
        if fa:
            out["facture"] = {"id": fa["id"], "numero": fa["numero"] or "brouillon", "statut": fa["statut"],
                              "total": fa["total_ttc"] or 0}
            if fa["statut"] == "payee" and d.get("paiement") != "payee":
                c.execute("UPDATE livraisons SET paiement='payee' WHERE id=?", (d["id"],))
                c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                          (d["id"], _maintenant(), "MANA DEVIS",
                           "💳 Facture %s payée — commande marquée PAYÉE" % (fa["numero"] or ""), "paiement"))
                d["paiement"] = "payee"
    return out


def _dossier(c, lid, pour_client=False, hote=None):
    l = c.execute("SELECT * FROM livraisons WHERE id=?", (lid,)).fetchone()
    if not l:
        return None
    d = dict(l)
    # ✈️ 27/12 (Maeva, WEB-0029) : le client a choisi « Colis déposé à l'avion » → c'est un envoi par AVION
    #    (une seule fois : si l'équipe remet « bateau » ensuite, on ne revient pas dessus)
    if (d.get("transport") or "bateau") == "bateau" and re.search(r"(?i)d[ée]pos[ée] [àa] l.avion", d.get("notes") or ""):
        try:
            if not c.execute("SELECT 1 FROM livraison_journal WHERE livraison_id=? AND type='transport_auto'",
                             (lid,)).fetchone():
                d["transport"] = "avion"
                c.execute("UPDATE livraisons SET transport='avion' WHERE id=?", (lid,))
                c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                          (lid, _maintenant(), "MANAPRINT", "✈️ Envoi par avion (choix du client)", "transport_auto"))
        except sqlite3.Error:
            pass
    d["articles"] = [dict(a) for a in c.execute(
        "SELECT * FROM livraison_articles WHERE livraison_id=? ORDER BY ordre, id", (lid,))]
    d["photos"] = [dict(p) for p in c.execute(
        "SELECT id, legende, par, le FROM livraison_photos WHERE livraison_id=? ORDER BY id", (lid,))]
    d["journal"] = [dict(j) for j in c.execute(
        "SELECT le, qui, quoi, type FROM livraison_journal WHERE livraison_id=? ORDER BY id DESC LIMIT 60", (lid,))]
    n = len(d["articles"])
    d["nb_ok"] = sum(1 for a in d["articles"] if a["etat"] == "ok")
    d["nb_non"] = sum(1 for a in d["articles"] if a["etat"] == "non")
    d["nb_total"] = n
    d["libelle"] = _libelle(d)
    d["livraison_seule"] = _est_ls(d)
    d["colis"] = [{"k": k, "v": v} for k, v in _donnees_colis(d)] if _est_ls(d) else []
    d["envois"] = []
    try:
        for e in c.execute("SELECT * FROM livraison_envois WHERE livraison_id=? ORDER BY numero", (lid,)):
            e = dict(e)
            e["articles"] = [{"qte": a["qte"], "designation": a["designation"]} for a in d["articles"]
                             if a.get("envoi") == e["numero"]]
            e["donnees"] = [{"k": k, "v": v} for k, v in _donnees_colis(dict(e, ile=d.get("ile")))]
            e["libelle"] = "Livré ✅" if e["statut"] == "livre" else {
                "avion": "Parti par avion", "sur_place": "En livraison"}.get(e.get("transport"), "Parti au bateau")
            if pour_client:
                for k in ("note", "cree_par"):
                    e.pop(k, None)
            d["envois"].append(e)
    except sqlite3.Error:
        pass
    d["reste"] = [{"id": a["id"], "qte": a["qte"], "designation": a["designation"]} for a in d["articles"]
                  if not a.get("envoi") and a.get("etat") != "non"] if d["envois"] else []
    d["partiel"] = bool(d["envois"]) and bool(d["reste"])
    if d["partiel"] and d.get("statut") != "livree":
        d["libelle"] = "Envoi partiel · le reste arrive ensuite"
    d["retours"] = []
    try:
        for r in c.execute("SELECT * FROM livraison_retours WHERE livraison_id=? ORDER BY id", (lid,)):
            r = dict(r)
            r["rendus"] = json.loads(r["rendus"] or "[]")
            r["echange"] = json.loads(r["echange"] or "[]")
            r["libelle"] = RETOUR_LIB.get(r["statut"], r["statut"])
            if pour_client:
                for k in ("note", "cree_par", "maj_par"):
                    r.pop(k, None)
            d["retours"].append(r)
    except sqlite3.Error:
        pass
    d["facture"] = None
    if d.get("facture_id"):
        try:
            fa = c.execute("SELECT id, numero, statut, total_ttc, entite FROM fac_documents WHERE id=?",
                           (d["facture_id"],)).fetchone()
            if fa:
                d["facture"] = {"id": fa["id"], "numero": fa["numero"] or "brouillon", "statut": fa["statut"],
                                "total": fa["total_ttc"], "entite": fa["entite"],
                                "url": "/facturation?doc=%d" % fa["id"]}
                if fa["statut"] == "annulee":   # 27/12 : pour refaire la facture sans retaper les prix
                    d["facture"]["prix"] = [int(x["prix"] or 0) for x in c.execute(
                        "SELECT prix FROM fac_lignes WHERE document_id=? AND taux=1 ORDER BY ordre", (fa["id"],)).fetchall()]
        except sqlite3.Error:
            pass
    d["devis"] = _suivi_devis(c, d)
    d["paiement_etat"] = _etat_paiement(d)
    d["paiement_lib"] = PAIEMENT_LIB[d["paiement_etat"]]
    d["mode_paiement"] = _mode_paiement(d)
    d["mode_paiement_lib"] = MODE_PAIEMENT_LIB.get(d["mode_paiement"], "")
    d["paye_carte"] = d["mode_paiement"] == "carte"
    d["total_estime"] = sum(int(a.get("prix") or 0) * _qte_facture(a.get("qte"), a.get("designation"))[0]
                            for a in d["articles"])
    _hote = hote or (request.host if request else "") or "manaprint.app"
    _sch = "http" if _hote.startswith(("localhost", "127.")) else "https"
    d["lien"] = "%s://%s/suivi/%s" % (_sch, _hote, d["code"])
    if pour_client:
        for k in ("cree_par", "prepare_par", "bateau_par", "notes", "journal", "email", "devis", "devis_id"):
            d.pop(k, None)
        for a in d["articles"]:
            a.pop("par", None)
    return d


def _qte_num(q):
    try:
        return max(0, int(float(str(q).replace(",", "."))))
    except Exception:
        return 0


def _qte_facture(qte, designation):
    """27/12 (Maeva, facture FA-2K-2026-0003 fausse) : « 500 × feuilles POW 9 » = UN lot de 500 feuilles
    dont le prix est celui du lot (2 300 F), PAS 500 fois 2 300 F. Une ligne « feuilles … » compte
    donc 1 lot, et le nombre de feuilles passe dans le libellé (« 500 feuilles POW 9 … »)."""
    des = (designation or "").strip()
    if re.match(r"(?i)^feuilles?\b", des):
        q = str(qte or "").strip()
        return 1, ("%s %s" % (q, des)).strip()
    return _qte_num(qte), des


def _messages(d):
    """Les messages WhatsApp tout prêts (client et équipe)."""
    prenom = (d.get("client") or "").split(" ")[0] or "Bonjour"
    lien = d["lien"]
    non = [a for a in d["articles"] if a["etat"] == "non"]
    m_prep = ("Ia ora na %s 🌺\nVotre commande %s est PRÊTE ✅\n"
              "%d article(s) préparé(s)%s.\nSuivez-la ici : %s\n— %s · %s") % (
        prenom, d.get("ref") or "", d["nb_ok"],
        (" · %d indisponible(s)" % len(non)) if non else "", lien, NOM_BOUTIQUE, TEL_BOUTIQUE)
    _t = _tr(d)   # ✈️ 27/12 : bateau, avion ou livraison sur place
    m_bat = ("Ia ora na %s %s\nVotre commande %s est remise %s%s%s.\n"
             "Les photos du dépôt sont ici : %s\nMāuruuru ! — %s") % (
        prenom, _t["ico"], d.get("ref") or "", _t["remis"],
        (" " + d["bateau"]) if d.get("bateau") else "",
        (" (départ " + d["depart"] + ")") if d.get("depart") else "", lien, NOM_BOUTIQUE)
    if _est_ls(d):
        t = _tr(d)
        m_bat = ("Ia ora na %s %s\nVos colis sont partis %s.\n%s\nSuivi et photos : %s\nMāuruuru ! — %s · %s") % (
            prenom, t["ico"], t["par"],
            "\n".join("• %s : %s" % kv for kv in _donnees_colis(d)), lien, NOM_BOUTIQUE, TEL_BOUTIQUE)
        m_prep = ("Ia ora na %s 📦\nNous avons bien vos achats : nous préparons leur envoi%s.\n"
                  "Suivez votre colis ici : %s\n— %s · %s") % (
            prenom, (" vers " + d["ile"]) if d.get("ile") else "", lien, NOM_BOUTIQUE, TEL_BOUTIQUE)
    m_equipe = "✅ Commande %s (%s · %s) préparée par %s." % (
        d.get("ref") or "#%d" % d["id"], d.get("client") or "", d.get("ile") or "", d.get("prepare_par") or "")
    out = {"preparee": m_prep, "bateau": m_bat, "equipe": m_equipe}
    if d.get("envois"):
        e = d["envois"][-1]
        t = _tr(e)
        out["envoi"] = ("Ia ora na %s %s\nUne partie de votre commande %s est partie (envoi n°%d) :\n%s\n%s%s\n"
                        "Suivi : %s\n— %s · %s") % (
            prenom, t["ico"], d.get("ref") or "", e["numero"],
            "\n".join("• %s %s" % (a["qte"], a["designation"]) for a in e["articles"]),
            "\n".join("%s : %s" % (x["k"], x["v"]) for x in e["donnees"]),
            ("\n⏳ Arrive ensuite :\n" + "\n".join("• %s %s" % (a["qte"], a["designation"]) for a in d["reste"]))
            if d["reste"] else "\n✅ C'était le dernier envoi.",
            lien, NOM_BOUTIQUE, TEL_BOUTIQUE)
    return out


# ── pages ─────────────────────────────────────────────────────────────────
@bp.route("/livraison")
def page_equipe():
    return render_template("livraison_equipe.html")


@bp.route("/suivi/<code>")
def page_suivi(code):
    with _db() as c:
        l = c.execute("SELECT id FROM livraisons WHERE code=?", (code,)).fetchone()
    if not l:
        return render_template("livraison_suivi.html", code="", introuvable=True), 404
    return render_template("livraison_suivi.html", code=code, introuvable=False)


# ── API équipe ────────────────────────────────────────────────────────────
@bp.route("/livraison/api/connexion", methods=["POST"])
def api_connexion():
    d = request.get_json(force=True, silent=True) or {}
    if (d.get("code") or "").strip().upper() != CODE_EQUIPE.upper():
        return jsonify({"ok": False, "message": "Code incorrect"}), 401
    session.permanent = True
    session["livraison_equipe"] = True
    session["livraison_prenom"] = (d.get("prenom") or "").strip()[:30] or "Équipe"
    return jsonify({"ok": True, "prenom": session["livraison_prenom"]})


@bp.route("/livraison/api/moi")
def api_moi():
    return jsonify({"ok": bool(session.get("livraison_equipe")), "prenom": session.get("livraison_prenom", "")})


@bp.route("/livraison/api/deconnexion", methods=["POST"])
def api_deconnexion():
    session.pop("livraison_equipe", None)
    return jsonify({"ok": True})


@bp.route("/livraison/api/commandes")
@_equipe_requise
def api_commandes():
    archives = request.args.get("archives") == "1"
    with _db() as c:
        rows = c.execute(
            "SELECT * FROM livraisons WHERE archive=? ORDER BY id DESC LIMIT 400",
            (1 if archives else 0,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            st = c.execute("SELECT COUNT(*) n, SUM(etat='ok') ok, SUM(etat='non') non "
                           "FROM livraison_articles WHERE livraison_id=?", (r["id"],)).fetchone()
            d["nb_total"], d["nb_ok"], d["nb_non"] = st["n"] or 0, st["ok"] or 0, st["non"] or 0
            d["nb_photos"] = c.execute("SELECT COUNT(*) FROM livraison_photos WHERE livraison_id=?",
                                       (r["id"],)).fetchone()[0]
            d["libelle"] = _libelle(d)
            d["livraison_seule"] = _est_ls(d)
            d["devis"] = _suivi_devis(c, d)
            d["paiement_etat"] = _etat_paiement(d)
            d["paiement_lib"] = PAIEMENT_LIB[d["paiement_etat"]]
            d["mode_paiement"] = _mode_paiement(d)
            d["mode_paiement_lib"] = MODE_PAIEMENT_LIB.get(d["mode_paiement"], "")
            out.append(d)
        eq = _reglage(c, "tel_equipe")
    return jsonify({"ok": True, "commandes": out, "tel_equipe": eq, "prenom": _qui()})


@bp.route("/livraison/api/commandes", methods=["POST"])
@_equipe_requise
def api_creer():
    d = request.get_json(force=True, silent=True) or {}
    client = (d.get("client") or "").strip()[:80]
    if not client:
        return jsonify({"ok": False, "message": "Le nom du client est obligatoire"}), 400
    if d.get("type") == "livraison":
        return _creer_livraison_seule(d, client)
    articles = _analyser_articles(d.get("articles") or "")
    if not articles:
        return jsonify({"ok": False, "message": "Ajoute au moins un article (une ligne par article)"}), 400
    with _db() as c:
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        cur = c.execute(
            "INSERT INTO livraisons (code, ref, client, telephone, email, ile, bateau, depart, notes, origine,"
            " statut, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (code, (d.get("ref") or "").strip()[:40], client, (d.get("telephone") or "").strip()[:30],
             (d.get("email") or "").strip()[:120],
             (d.get("ile") or "").strip()[:60], (d.get("bateau") or "").strip()[:60],
             (d.get("depart") or "").strip()[:30], (d.get("notes") or "").strip()[:600],
             (d.get("origine") or "main")[:20], "recue", _maintenant(), _qui(), _maintenant()))
        lid = cur.lastrowid
        if not (d.get("ref") or "").strip():
            c.execute("UPDATE livraisons SET ref=? WHERE id=?", ("LV-%04d" % lid, lid))
        for i, (q, n) in enumerate(articles):
            c.execute("INSERT INTO livraison_articles (livraison_id, ordre, qte, designation) VALUES (?,?,?,?)",
                      (lid, i, q, n))
        _journal(c, lid, "Commande créée (%d articles)" % len(articles), "creation")
        if d.get("offerte"):
            c.execute("UPDATE livraisons SET offerte=1 WHERE id=?", (lid,))
            _journal(c, lid, "🎁 Livraison offerte", "creation")
        dos = _dossier(c, lid)
    return jsonify({"ok": True, "commande": dos})


def _int(v, defaut=0):
    try:
        return max(0, int(str(v).strip() or defaut))
    except Exception:
        return defaut


def _creer_livraison_seule(d, client):
    """📦 Livraison seule : le client a fait ses courses en boutique ; on n'assure que l'envoi."""
    nb = _int(d.get("nb_colis"), 1) or 1
    transport = d.get("transport") if d.get("transport") in TRANSPORTS else "bateau"
    contenu = _analyser_articles(d.get("articles") or "")
    with _db() as c:
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        cur = c.execute(
            "INSERT INTO livraisons (code, ref, client, telephone, email, ile, bateau, depart, notes, origine,"
            " statut, cree_le, cree_par, maj_le, prepare_le, prepare_par, type, nb_colis, transport, ref_expedition,"
            " poids, arrivee, paiement) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (code, (d.get("ref") or "").strip()[:40], client, (d.get("telephone") or "").strip()[:30],
             (d.get("email") or "").strip()[:120], (d.get("ile") or "").strip()[:60],
             (d.get("bateau") or "").strip()[:60], (d.get("depart") or "").strip()[:30],
             (d.get("notes") or "").strip()[:600], "boutique_papeete", "preparee", _maintenant(), _qui(),
             _maintenant(), _maintenant(), _qui(), "livraison", nb, transport,
             (d.get("ref_expedition") or "").strip()[:60], (d.get("poids") or "").strip()[:30],
             (d.get("arrivee") or "").strip()[:30], "payee"))
        lid = cur.lastrowid
        if d.get("offerte"):
            c.execute("UPDATE livraisons SET offerte=1 WHERE id=?", (lid,))
        if not (d.get("ref") or "").strip():
            c.execute("UPDATE livraisons SET ref=? WHERE id=?", ("LS-%04d" % lid, lid))
        lignes = contenu or [(str(nb), "colis")]
        for i, (q, n) in enumerate(lignes):
            c.execute("INSERT INTO livraison_articles (livraison_id, ordre, qte, designation, etat, par, le)"
                      " VALUES (?,?,?,?,?,?,?)", (lid, i, q, n, "ok", _qui(), _maintenant()))
        _journal(c, lid, "📦 Livraison seule créée — %d colis (achats en boutique)" % nb, "creation")
        dos = _dossier(c, lid)
    if _email_valide(dos.get("email")):
        _envoyer_email_client(lid, "preparee", _qui())      # ✉️ « vos colis sont prêts à partir » + lien de suivi
        dos["email_part"] = True
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/commandes/<int:lid>")
@_equipe_requise
def api_detail(lid):
    with _db() as c:
        d = _dossier(c, lid)
    if not d:
        return jsonify({"ok": False, "message": "Commande introuvable"}), 404
    d["messages"] = _messages(d)
    if d.get("retours"):
        d["messages"]["retour"] = _message_retour(d, d["retours"][-1])
    d["wa_client"] = _numero_whatsapp(d.get("telephone"))
    return jsonify({"ok": True, "commande": d})


@bp.route("/livraison/api/commandes/<int:lid>", methods=["PATCH"])
@_equipe_requise
def api_modifier(lid):
    d = request.get_json(force=True, silent=True) or {}
    champs = {k: (str(d[k]).strip()[:600]) for k in
              ("client", "telephone", "email", "ile", "bateau", "depart", "notes", "ref",
               "ref_expedition", "poids", "arrivee") if k in d}
    if "nb_colis" in d:
        champs["nb_colis"] = _int(d["nb_colis"], 1) or 1
    if d.get("transport") in TRANSPORTS:
        champs["transport"] = d["transport"]
    if "offerte" in d:
        champs["offerte"] = 1 if d["offerte"] else 0
    with _db() as c:
        if champs:
            c.execute("UPDATE livraisons SET %s WHERE id=?" % ", ".join("%s=?" % k for k in champs),
                      list(champs.values()) + [lid])
            _journal(c, lid, "Infos modifiées : " + ", ".join(champs.keys()))
        if "ajouter" in d:
            arts = _analyser_articles(d.get("ajouter"))
            base = c.execute("SELECT COALESCE(MAX(ordre),0) FROM livraison_articles WHERE livraison_id=?",
                             (lid,)).fetchone()[0]
            for i, (q, n) in enumerate(arts):
                c.execute("INSERT INTO livraison_articles (livraison_id, ordre, qte, designation) VALUES (?,?,?,?)",
                          (lid, base + 1 + i, q, n))
            if arts:
                _journal(c, lid, "%d article(s) ajouté(s)" % len(arts))
        if "archive" in d:
            c.execute("UPDATE livraisons SET archive=? WHERE id=?", (1 if d["archive"] else 0, lid))
            _journal(c, lid, "Commande archivée" if d["archive"] else "Commande ressortie des archives")
        dos = _dossier(c, lid)
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/articles/<int:aid>", methods=["POST"])
@_equipe_requise
def api_article(aid):
    d = request.get_json(force=True, silent=True) or {}
    etat = d.get("etat", "")
    if etat not in ("ok", "non", ""):
        return jsonify({"ok": False}), 400
    with _db() as c:
        a = c.execute("SELECT * FROM livraison_articles WHERE id=?", (aid,)).fetchone()
        if not a:
            return jsonify({"ok": False}), 404
        c.execute("UPDATE livraison_articles SET etat=?, motif=?, par=?, le=? WHERE id=?",
                  (etat, (d.get("motif") or "").strip()[:120] if etat == "non" else "",
                   _qui() if etat else "", _maintenant() if etat else "", aid))
        lid = a["livraison_id"]
        l = c.execute("SELECT statut FROM livraisons WHERE id=?", (lid,)).fetchone()
        if l and l["statut"] == "recue" and etat:
            c.execute("UPDATE livraisons SET statut='preparation' WHERE id=?", (lid,))
            _journal(c, lid, "Préparation commencée", "preparation")
        quoi = {"ok": "✓ validé", "non": "✗ non validé", "": "remis en attente"}[etat]
        _journal(c, lid, "%s %s — %s%s" % (a["qte"], a["designation"], quoi,
                                          (" (" + d.get("motif") + ")") if etat == "non" and d.get("motif") else ""),
                 "article")
        dos = _dossier(c, lid)
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/commandes/<int:lid>/statut", methods=["POST"])
@_equipe_requise
def api_statut(lid):
    d = request.get_json(force=True, silent=True) or {}
    st = d.get("statut")
    if st not in STATUTS:
        return jsonify({"ok": False}), 400
    with _db() as c:
        dos = _dossier(c, lid)
        if not dos:
            return jsonify({"ok": False}), 404
        if dos.get("livraison_seule") and st not in STATUTS_LS:
            return jsonify({"ok": False, "message": "Étape inconnue pour une livraison seule"}), 400
        if st == "preparee":
            reste = dos["nb_total"] - dos["nb_ok"] - dos["nb_non"]
            if reste > 0:
                return jsonify({"ok": False, "message": "Il reste %d article(s) à valider ou refuser" % reste}), 400
            c.execute("UPDATE livraisons SET statut=?, prepare_le=?, prepare_par=? WHERE id=?",
                      (st, _maintenant(), _qui(), lid))
        elif st == "bateau":
            c.execute("UPDATE livraisons SET statut=?, bateau_le=?, bateau_par=? WHERE id=?",
                      (st, _maintenant(), _qui(), lid))
        elif st == "livree":
            c.execute("UPDATE livraisons SET statut=?, livre_le=? WHERE id=?", (st, _maintenant(), lid))
        else:
            c.execute("UPDATE livraisons SET statut=? WHERE id=?", (st, lid))
        _journal(c, lid, _libelle(dos, st), st)
        dos = _dossier(c, lid)
    if st in ("preparee", "bateau") and _email_valide(dos.get("email")):
        _envoyer_email_client(lid, st, _qui())      # ✉️ automatique
        dos["email_part"] = True
    dos["messages"] = _messages(dos)
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/commandes/<int:lid>/email", methods=["POST"])
@_equipe_requise
def api_email(lid):
    d = request.get_json(force=True, silent=True) or {}
    type_ = d.get("type") if d.get("type") in ("preparee", "bateau", "envoi") else "preparee"
    with _db() as c:
        l = c.execute("SELECT email FROM livraisons WHERE id=?", (lid,)).fetchone()
    if not l or not _email_valide(l["email"]):
        return jsonify({"ok": False, "message": "Pas d'email valide pour ce client"}), 400
    _envoyer_email_client(lid, type_, _qui())
    return jsonify({"ok": True})


@bp.route("/livraison/api/commandes/<int:lid>/photos", methods=["POST"])
@_equipe_requise
def api_photos(lid):
    fichiers = request.files.getlist("photos")
    if not fichiers:
        return jsonify({"ok": False, "message": "Aucune photo reçue"}), 400
    from PIL import Image, ImageOps
    os.makedirs(os.path.join(PHOTOS_DIR, str(lid)), exist_ok=True)
    n = 0
    with _db() as c:
        if not c.execute("SELECT 1 FROM livraisons WHERE id=?", (lid,)).fetchone():
            return jsonify({"ok": False}), 404
        for f in fichiers[:20]:
            try:
                im = Image.open(f.stream)
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1800, 1800))
                nom = "%s.jpg" % secrets.token_hex(8)
                im.save(os.path.join(PHOTOS_DIR, str(lid), nom), "JPEG", quality=82, optimize=True)
                c.execute("INSERT INTO livraison_photos (livraison_id, fichier, legende, par, le) VALUES (?,?,?,?,?)",
                          (lid, nom, (request.form.get("legende") or "").strip()[:120], _qui(), _maintenant()))
                n += 1
            except Exception as e:
                print("[LIVRAISON] photo refusée :", repr(e))
        if n:
            _journal(c, lid, "%d photo(s) du chargement ajoutée(s)" % n, "photo")
        dos = _dossier(c, lid)
    dos["messages"] = _messages(dos)
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "ajoutees": n, "commande": dos})


@bp.route("/livraison/api/photos/<int:pid>", methods=["DELETE"])
@_equipe_requise
def api_photo_suppr(pid):
    with _db() as c:
        p = c.execute("SELECT * FROM livraison_photos WHERE id=?", (pid,)).fetchone()
        if not p:
            return jsonify({"ok": False}), 404
        try:
            os.remove(os.path.join(PHOTOS_DIR, str(p["livraison_id"]), p["fichier"]))
        except Exception:
            pass
        c.execute("DELETE FROM livraison_photos WHERE id=?", (pid,))
        _journal(c, p["livraison_id"], "Une photo retirée", "photo")
        dos = _dossier(c, p["livraison_id"])
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/commandes/<int:lid>/paiement", methods=["POST"])
@_equipe_requise
def api_paiement(lid):
    """💰 16/12 : l'équipe dit si la commande est payée, en acompte ou en attente de paiement."""
    d = request.get_json(force=True, silent=True) or {}
    p = d.get("etat")
    if p not in PAIEMENT_LIB:
        return jsonify({"ok": False}), 400
    with _db() as c:
        if not c.execute("SELECT 1 FROM livraisons WHERE id=?", (lid,)).fetchone():
            return jsonify({"ok": False}), 404
        c.execute("UPDATE livraisons SET paiement=? WHERE id=?", (p, lid))
        _journal(c, lid, PAIEMENT_LIB[p], "paiement")
        dos = _dossier(c, lid)
    dos["messages"] = _messages(dos)
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


def brancher_mana_devis(fac):
    """🔗 16/12 : branche MANA DEVIS sur la commande d'origine, sans toucher au fichier de MANA DEVIS.
      · devis fait depuis une commande → « Transformer en facture » : la facture garde la MÊME commande
      · facture payée → cette commande passe « 💳 Payée » (pas de nouvelle commande en double)."""
    if getattr(fac, "_branche_1612", False):
        return
    copier_orig, payee_orig = fac._copier, fac._marquer_payee

    def _copier(c, r, type_, lier=True):
        nid = copier_orig(c, r, type_, lier)
        try:
            if lier and type_ == "facture" and r["type"] == "devis" and r["livraison_id"]:
                c.execute("UPDATE fac_documents SET livraison_id=?, a_livrer=1 WHERE id=?", (r["livraison_id"], nid))
        except Exception as e:
            print("[LIVRAISON] devis -> facture :", repr(e))
        return nid

    def _marquer_payee(c, did, mode, qui, le=None):
        ok = payee_orig(c, did, mode, qui, le)
        if ok:
            try:
                f_ = c.execute("SELECT livraison_id, numero FROM fac_documents WHERE id=?", (did,)).fetchone()
                if f_ and f_["livraison_id"]:
                    c.execute("UPDATE livraisons SET paiement='payee', maj_le=? WHERE id=?",
                              (_maintenant(), f_["livraison_id"]))
                    c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                              (f_["livraison_id"], _maintenant(), qui, "💳 Facture %s payée (%s) — commande marquée PAYÉE"
                               % (f_["numero"] or "", fac.MODES.get(mode, mode)), "paiement"))
            except Exception as e:
                print("[LIVRAISON] facture payée :", repr(e))
        return ok

    fac._copier, fac._marquer_payee, fac._branche_1612 = _copier, _marquer_payee, True


# 16/12 : commande.py branche ici les prix du catalogue (fonction membre → {désignation : prix})
PRIX_CATALOGUE = None
_APP = {"app": None}


def rattrapage_prix(forcer=False):
    """🔄 16/12 (Maeva) : les commandes express / téléphone reçues AVANT l'affichage des prix
    prennent les prix du catalogue, et leurs devis à 0 F sont refaits avec le TOTAL
    (articles + mêmes frais d'envoi). Une seule fois (sauf si l'équipe le relance)."""
    if not PRIX_CATALOGUE:
        return {"ok": False, "message": "catalogue pas encore branché"}
    with _db() as c:
        if not forcer:
            cur = c.execute("INSERT OR IGNORE INTO livraison_reglages (cle, valeur) VALUES ('rattrapage_prix_1612', 'en cours')")
            if not cur.rowcount:
                return {"ok": True, "deja": True}
    try:
        tarifs = {True: PRIX_CATALOGUE(True) or {}, False: PRIX_CATALOGUE(False) or {}}
    except Exception as e:
        tarifs = {True: {}, False: {}}
        print("[LIVRAISON] rattrapage prix :", repr(e))
    if not tarifs[False] and not tarifs[True]:
        with _db() as c:
            c.execute("DELETE FROM livraison_reglages WHERE cle='rattrapage_prix_1612'")
        return {"ok": False, "message": "catalogue injoignable, on réessaiera"}
    res = {"commandes": 0, "articles": 0, "devis_refaits": []}
    with _db() as c:
        cmds = c.execute("SELECT id, ref, notes, devis_id FROM livraisons WHERE origine IN ('en_ligne','telephone')").fetchall()
        for l in cmds:
            membre = "⭐ membre" in (l["notes"] or "").lower()
            arts = c.execute("SELECT id, qte, designation, prix FROM livraison_articles WHERE livraison_id=?",
                             (l["id"],)).fetchall()
            n = 0
            for a in arts:
                if a["prix"]:
                    continue
                pu = int(tarifs[membre].get(re.sub(r"\s+", " ", a["designation"] or "").strip()) or 0)
                if pu:
                    c.execute("UPDATE livraison_articles SET prix=? WHERE id=?", (pu, a["id"]))
                    n += 1
            if n:
                tot = sum(int(x["prix"] or 0) * _qte_facture(x["qte"], x["designation"])[0] for x in c.execute(
                    "SELECT prix, qte, designation FROM livraison_articles WHERE livraison_id=? AND COALESCE(etat,'')<>'non'",
                    (l["id"],)).fetchall())
                c.execute("UPDATE livraisons SET montant=? WHERE id=?", (int(tot or 0), l["id"]))
                c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                          (l["id"], _maintenant(), "MANAPRINT", "💰 Prix du catalogue ajoutés sur %d article(s)" % n, "info"))
                res["commandes"] += 1
                res["articles"] += n
    # devis à 0 F (articles sans prix) encore modifiables → refaits avec le total
    app = _APP["app"]
    if app is not None:
        with _db() as c:
            a_refaire = []
            for l in c.execute("SELECT id, ref, devis_id FROM livraisons WHERE origine IN ('en_ligne','telephone') "
                               "AND devis_id IS NOT NULL").fetchall():
                try:
                    dv = c.execute("SELECT statut, lie_id FROM fac_documents WHERE id=?", (l["devis_id"],)).fetchone()
                    zero = c.execute("SELECT COUNT(*) FROM fac_lignes WHERE document_id=? AND taux=1 AND COALESCE(prix,0)=0",
                                     (l["devis_id"],)).fetchone()[0]
                except sqlite3.Error:
                    continue
                if dv and zero and not dv["lie_id"] and dv["statut"] in ("brouillon", "envoye", "accepte"):
                    a_refaire.append((l["id"], l["ref"]))
        for lid, ref in a_refaire:
            try:
                with app.test_request_context("/livraison/api/commandes/%d/devis" % lid, method="POST",
                                              json={"refaire": True}):
                    session["livraison_equipe"] = True
                    session["livraison_prenom"] = "MANAPRINT"
                    r = api_devis(lid)
                    rep = r[0] if isinstance(r, tuple) else r
                    if (rep.get_json() or {}).get("ok"):
                        res["devis_refaits"].append(ref)
            except Exception as e:
                print("[LIVRAISON] rattrapage devis %s :" % ref, repr(e))
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO livraison_reglages (cle, valeur) VALUES ('rattrapage_prix_1612', ?)",
                  (json.dumps(res, ensure_ascii=False),))
    print("[LIVRAISON] rattrapage prix :", res)
    res["ok"] = True
    return res


@bp.record_once
def _au_demarrage(state):
    _APP["app"] = state.app
    # 🖨️ 19/12 : page équipe « Rames avec QR » (manaprint.app/rames), branchée ici
    try:
        import rames as _rames
        if "rames" not in state.app.blueprints:
            state.app.register_blueprint(_rames.bp)
    except Exception as _e_r:
        print("[RAMES] non branché :", repr(_e_r))
    # 🆕 29/12 : P9 MARATHON inscrit au registre des jeux (jeu_p9.py)
    try:
        import jeu_p9 as _p9
        if "jeu_p9" not in state.app.blueprints:
            state.app.register_blueprint(_p9.bp)
    except Exception as _e_p9:
        print("[P9 MARATHON] non branché :", repr(_e_p9))
    # 🎨 22/12 : MANA PRINT STUDIO by TUKEA (manaprint.app/studio)
    try:
        import studio as _studio
        if "studio" not in state.app.blueprints:
            state.app.register_blueprint(_studio.bp)
    except Exception as _e_s:
        print("[STUDIO] non branché :", repr(_e_s))
    import threading
    import time as _t

    def tache():
        for _ in range(10):                      # le catalogue de cheztukea.app peut mettre un moment
            _t.sleep(45)
            try:
                if rattrapage_prix().get("ok"):
                    return
            except Exception as e:
                print("[LIVRAISON] rattrapage prix :", repr(e))
    if not os.environ.get("MANAPRINT_SANS_RATTRAPAGE"):
        threading.Thread(target=tache, daemon=True).start()


@bp.route("/livraison/api/rattrapage-prix", methods=["POST"])
@_equipe_requise
def api_rattrapage_prix():
    return jsonify(rattrapage_prix(forcer=True))

FRAIS_DEVIS = (("livraison", "Livraison"), ("port", "Frais portuaires (fret maritime)"),
               ("aerien", "Frais aériens (fret avion)"))


@bp.route("/livraison/api/commandes/<int:lid>/devis", methods=["POST"])
@_equipe_requise
def api_devis(lid):
    """📄 16/12 : la commande devient un DEVIS dans MANA DEVIS (brouillon), avec ses articles et leurs
    prix, + livraison / frais portuaires / frais aériens. Ensuite : devis → facture → payée, et la
    commande est marquée payée toute seule (elle reste la même dans la Livraison numérique)."""
    d = request.get_json(force=True, silent=True) or {}
    try:
        import facturation as _fac
    except Exception as e:
        return jsonify({"ok": False, "message": "MANA DEVIS indisponible : %s" % str(e)[:100]}), 500
    brancher_mana_devis(_fac)
    entite = d.get("entite") if d.get("entite") in _fac.ENTITES_DEFAUT else "2K"
    with _db() as c:
        l = c.execute("SELECT * FROM livraisons WHERE id=?", (lid,)).fetchone()
        if not l:
            return jsonify({"ok": False}), 404
        ancien = None
        if l["devis_id"]:
            ancien = c.execute("SELECT id, numero, statut, lie_id, entite FROM fac_documents WHERE id=?",
                               (l["devis_id"],)).fetchone()
        if ancien and not d.get("refaire"):
            return jsonify({"ok": True, "deja": True, "devis_id": l["devis_id"],
                            "url": "/facturation?doc=%d" % l["devis_id"]})
        fac_annulee = False
        if ancien and ancien["lie_id"]:
            # 27/12 : facture annulée par un avoir → on peut refaire un devis juste (puis une nouvelle facture)
            fa_ = c.execute("SELECT statut FROM fac_documents WHERE id=?", (ancien["lie_id"],)).fetchone()
            fac_annulee = bool(fa_ and fa_["statut"] == "annulee")
        if ancien and (ancien["statut"] == "facture" or ancien["lie_id"]) and not fac_annulee:
            return jsonify({"ok": False, "message": "Ce devis est déjà devenu une facture : il ne peut plus être refait. "
                                                    "Annulez d'abord la facture par un avoir dans MANA DEVIS."}), 400
        arts = c.execute("SELECT id, qte, designation, prix FROM livraison_articles WHERE livraison_id=? "
                         "AND COALESCE(etat,'')<>'non' ORDER BY ordre, id", (lid,)).fetchall()
        # 16/12 : commandes faites avant l'affichage des prix → on prend le prix du catalogue
        membre = "⭐ membre" in (l["notes"] or "").lower()
        tarifs = {}
        if PRIX_CATALOGUE and any(not a["prix"] for a in arts):
            try:
                tarifs = PRIX_CATALOGUE(membre) or {}
            except Exception as e:
                print("[LIVRAISON] prix du catalogue :", repr(e))
        prix_de = {}
        for a in arts:
            pu = int(a["prix"] or 0) or int(tarifs.get(re.sub(r"\s+", " ", a["designation"] or "").strip()) or 0)
            prix_de[a["id"]] = pu
            if pu and not a["prix"]:
                c.execute("UPDATE livraison_articles SET prix=? WHERE id=?", (pu, a["id"]))
    # 16/12 (Maeva) : payée par CARTE → les articles sont déjà réglés, le devis ne porte QUE les frais
    #                 (coursier, bateau, avion). Espèces / Commande express → le devis porte TOUT.
    carte = _mode_paiement(dict(l)) == "carte"
    lignes = [] if carte else [
        {"designation": _qte_facture(a["qte"], a["designation"])[1],
         "qte": _qte_facture(a["qte"], a["designation"])[0] or 1, "prix": prix_de[a["id"]], "taux": 1}
        for a in arts]
    if ancien and not any((d.get(k) or {}).get("oui") for k, _ in FRAIS_DEVIS):
        # devis refait : on reprend les frais d'envoi de l'ancien devis
        with _fac._db() as c:
            for f_ in c.execute("SELECT designation, qte, prix, taux FROM fac_lignes WHERE document_id=? ORDER BY ordre",
                                (ancien["id"],)).fetchall():
                if any((f_["designation"] or "").startswith(lib) for _, lib in FRAIS_DEVIS):
                    lignes.append({"designation": f_["designation"], "qte": f_["qte"], "prix": f_["prix"],
                                   "taux": f_["taux"]})
    for cle, lib in FRAIS_DEVIS:
        x = d.get(cle) or {}
        if x.get("oui"):
            try:
                mt = max(0, int(str(x.get("montant") or "0").replace(" ", "")))
            except Exception:
                mt = 0
            lignes.append({"designation": (lib + ((" — " + str(x.get("detail")).strip()[:80]) if x.get("detail") else "")),
                           "qte": 1, "prix": mt, "taux": 13})
    if not lignes:
        return jsonify({"ok": False, "message": ("Payée par carte : cochez au moins un frais (livraison, bateau ou avion)"
                                                 if carte else "La commande n'a pas d'article")}), 400
    import secrets as _s
    if ancien and ancien["statut"] == "brouillon":
        # encore brouillon : on remet simplement les bonnes lignes dedans
        with _fac._db() as c:
            _fac._enregistrer_lignes(c, ancien["id"], lignes)
            _fac._maj_totaux(c, ancien["id"])
            _fac._journal(c, ancien["id"], "🔄 Devis refait avec les prix du catalogue (Livraison numérique)")
        with _db() as c:
            _journal(c, lid, "🔄 Devis refait avec les prix du catalogue", "devis")
        return jsonify({"ok": True, "devis_id": ancien["id"], "url": "/facturation?doc=%d" % ancien["id"]})
    if ancien:
        entite = ancien["entite"] or entite
        with _fac._db() as c:
            if fac_annulee:   # le devis reste « facturé » (historique), il est seulement détaché de la commande
                c.execute("UPDATE fac_documents SET livraison_id=NULL, maj_le=? WHERE id=?", (_maintenant(), ancien["id"]))
            else:
                c.execute("UPDATE fac_documents SET statut='refuse', livraison_id=NULL, maj_le=? WHERE id=?",
                          (_maintenant(), ancien["id"]))
            _fac._journal(c, ancien["id"], "✗ Remplacé par un nouveau devis (prix à jour) — commande %s" % (l["ref"] or ""))
    with _fac._db() as c:
        code = _s.token_urlsafe(9).replace("-", "x").replace("_", "y")
        cur = c.execute(
            "INSERT INTO fac_documents (code, type, entite, statut, date, echeance, objet, client, telephone, email, ile,"
            " saisie, notes, a_livrer, livraison_id, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (code, "devis", entite, "brouillon", _fac._aujourdhui(),
             (_fac._tahiti() + timedelta(days=30)).strftime("%Y-%m-%d"),
             ("Frais d'envoi — commande %s (articles déjà payés par carte)" if carte else "Commande %s")
             % (l["ref"] or "#%d" % lid), l["client"] or "", l["telephone"] or "",
             l["email"] or "", l["ile"] or "", "ttc",
             "Fait depuis la Livraison numérique — commande %s" % (l["ref"] or ""), 1, lid,
             _maintenant(), _qui(), _maintenant()))
        did = cur.lastrowid
        _fac._enregistrer_lignes(c, did, lignes)
        _fac._maj_totaux(c, did)
        _fac._journal(c, did, "📄 Devis fait depuis la commande %s (Livraison numérique)" % (l["ref"] or ""))
    with _db() as c:
        c.execute("UPDATE livraisons SET devis_id=? WHERE id=?", (did, lid))
        sans_prix = sum(1 for x in lignes if not x["prix"])
        _journal(c, lid, "📄 Devis préparé dans MANA DEVIS (brouillon)%s"
                 % ((" — %d ligne(s) sans prix à compléter" % sans_prix) if sans_prix else ""), "devis")
    return jsonify({"ok": True, "devis_id": did, "url": "/facturation?doc=%d" % did})


# 🧾 22/12 (Maeva) : « nos clients en LIVRAISON SEULE qui demandent une facture » — un bouton sur la
#    fiche colis fait la FACTURE dans MANA DEVIS : ACHATS faits en boutique + FRAIS DE LIVRAISON,
#    client déjà rempli, numérotée, marquée payée si le client a déjà réglé, envoyée par email.
@bp.route("/livraison/api/facture-infos")
@_equipe_requise
def api_facture_infos():
    try:
        import facturation as _fac
    except Exception as e:
        return jsonify({"ok": False, "message": "MANA DEVIS indisponible : %s" % str(e)[:100]}), 500
    ent = {}
    for k, v in (getattr(_fac, "ENTITES_DEFAUT", {}) or {}).items():
        ent[k] = (v.get("nom") or v.get("raison") or k) if isinstance(v, dict) else str(v)
    return jsonify({"ok": True, "entites": ent, "modes": dict(getattr(_fac, "MODES", {}) or {})})


@bp.route("/livraison/api/commandes/<int:lid>/facture", methods=["POST"])
@_equipe_requise
def api_facture_ls(lid):
    d = request.get_json(force=True, silent=True) or {}
    try:
        import facturation as _fac
    except Exception as e:
        return jsonify({"ok": False, "message": "MANA DEVIS indisponible : %s" % str(e)[:100]}), 500
    brancher_mana_devis(_fac)
    entite = d.get("entite") if d.get("entite") in (getattr(_fac, "ENTITES_DEFAUT", {}) or {}) else "2K"
    with _db() as c:
        l = c.execute("SELECT * FROM livraisons WHERE id=?", (lid,)).fetchone()
    if not l:
        return jsonify({"ok": False}), 404
    l = dict(l)
    if l.get("facture_id"):
        # 27/12 : une facture ANNULÉE par un avoir peut être refaite
        with _fac._db() as c:
            fa_ = c.execute("SELECT statut FROM fac_documents WHERE id=?", (l["facture_id"],)).fetchone()
        if not (fa_ and fa_["statut"] == "annulee"):
            return jsonify({"ok": False, "message": "La facture de cet envoi existe déjà",
                            "url": "/facturation?doc=%d" % l["facture_id"]}), 400
    lignes = []
    for x in (d.get("lignes") or [])[:60]:
        des = str(x.get("designation") or "").strip()[:200]
        try:
            qte = max(0.0, float(str(x.get("qte") or "1").replace(",", ".")))
            prix = max(0, int(float(str(x.get("prix") or "0").replace(" ", "").replace(",", "."))))
        except Exception:
            return jsonify({"ok": False, "message": "Quantité ou prix illisible : « %s »" % des}), 400
        if des and qte:
            if re.match(r"(?i)^feuilles?\b", des):   # « 500 × feuilles POW 9 » = 1 lot de 500 feuilles au prix du lot
                des, qte = ("%s %s" % (("%g" % qte), des))[:200], 1.0
            lignes.append({"designation": des, "qte": qte, "prix": prix, "taux": 1})
    # 🎁 27/12 (Maeva) : jeux OFFERTS (cadeau de Noël) → une ligne en moins sur le total (98 900 − 10 350 = 88 550 F)
    off = d.get("offerts") or {}
    try:
        v_off = max(0, int(float(str(off.get("valeur") or "0").replace(" ", "").replace("\u202f", "").replace(",", "."))))
    except Exception:
        v_off = 0
    if v_off:
        det_off = str(off.get("detail") or "").strip()[:120]
        lignes.append({"designation": "🎁 JEU OFFERT · CADEAU DE NOËL" + ((" — " + det_off) if det_off else ""),
                       "qte": 1, "prix": -v_off, "taux": 1})   # 27/12 : déduit du total (remise)
    try:
        frais = max(0, int(str((d.get("frais") or {}).get("montant") or "0").replace(" ", "")))
    except Exception:
        frais = 0
    if l.get("offerte"):
        detail = str((d.get("frais") or {}).get("detail") or "").strip()[:120]
        lignes.append({"designation": "🎁 Livraison offerte" + ((" — " + detail) if detail else ""),
                       "qte": 1, "prix": 0, "taux": 13})
        frais = 0
    if frais:
        detail = str((d.get("frais") or {}).get("detail") or "").strip()[:120]
        lignes.append({"designation": ("Frais de livraison %s" % _tr(l)["frais"])
                       + ((" — " + detail) if detail else ""), "qte": 1, "prix": frais, "taux": 13})
    if not lignes or not sum(x["prix"] * x["qte"] for x in lignes):
        return jsonify({"ok": False, "message": "Ajoute au moins un achat avec son prix, ou les frais de livraison"}), 400
    import secrets as _s
    with _fac._db() as c:
        today = _fac._aujourdhui()
        cur = c.execute(
            "INSERT INTO fac_documents (code, type, entite, statut, date, echeance, objet, client, telephone, email, ile,"
            " saisie, notes, a_livrer, livraison_id, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (_s.token_urlsafe(9).replace("-", "x").replace("_", "y"), "facture", entite, "brouillon", today,
             (_fac._tahiti() + timedelta(days=15)).strftime("%Y-%m-%d"),
             "Achats en boutique + livraison — envoi %s" % (l["ref"] or "#%d" % lid),
             l["client"] or "", l["telephone"] or "", l["email"] or "", l["ile"] or "", "ttc",
             "Fait depuis la Livraison numérique — livraison seule %s" % (l["ref"] or ""), 1, lid,
             _maintenant(), _qui(), _maintenant()))
        did = cur.lastrowid
        _fac._enregistrer_lignes(c, did, lignes)
        _fac._maj_totaux(c, did)
        num = _fac._numero_suivant(c, entite, "facture", today[:4])
        c.execute("UPDATE fac_documents SET numero=?, statut='emise', emis_le=?, emis_par=? WHERE id=?",
                  (num, _maintenant(), _qui(), did))
        _fac._journal(c, did, "🧾 Facture %s émise depuis la livraison seule %s (Livraison numérique)" % (num, l["ref"] or ""))
        payee = bool(d.get("payee"))
        mode = d.get("mode") if d.get("mode") in (getattr(_fac, "MODES", {}) or {}) else None
        if payee and mode:
            _fac._marquer_payee(c, did, mode, _qui())
        ttc = c.execute("SELECT total_ttc FROM fac_documents WHERE id=?", (did,)).fetchone()[0]
    with _db() as c:
        c.execute("UPDATE livraisons SET facture_id=?, maj_le=? WHERE id=?", (did, _maintenant(), lid))
        _journal(c, lid, "🧾 Facture %s faite (%s F TTC)%s" % (num, ttc, " — payée" if payee and mode else ""), "devis")
    part = False
    if d.get("envoyer") and _email_valide(l.get("email")):
        try:
            _fac._envoyer_email(did, _qui(), request.host)
            part = True
        except Exception as e:
            print("[LIVRAISON] facture email :", repr(e))
    with _db() as c:
        dos = _dossier(c, lid)
    dos["facture_email"] = part
    return jsonify({"ok": True, "commande": dos, "url": "/facturation?doc=%d" % did, "numero": num})


# 📦 22/12 (Maeva) : « on livre une partie de la commande et le reste arrive ensuite »
@bp.route("/livraison/api/commandes/<int:lid>/envois", methods=["POST"])
@_equipe_requise
def api_envoi_creer(lid):
    d = request.get_json(force=True, silent=True) or {}
    ids = [int(x) for x in (d.get("articles") or []) if str(x).isdigit()]
    if not ids:
        return jsonify({"ok": False, "message": "Coche au moins un article qui part maintenant"}), 400
    transport = d.get("transport") if d.get("transport") in TRANSPORTS else "bateau"
    with _db() as c:
        l = c.execute("SELECT * FROM livraisons WHERE id=?", (lid,)).fetchone()
        if not l:
            return jsonify({"ok": False}), 404
        libres = {r["id"] for r in c.execute(
            "SELECT id FROM livraison_articles WHERE livraison_id=? AND envoi IS NULL AND COALESCE(etat,'')<>'non'", (lid,))}
        ids = [i for i in ids if i in libres]
        if not ids:
            return jsonify({"ok": False, "message": "Ces articles sont déjà partis"}), 400
        num = (c.execute("SELECT COALESCE(MAX(numero),0) FROM livraison_envois WHERE livraison_id=?", (lid,)).fetchone()[0]) + 1
        c.execute("INSERT INTO livraison_envois (livraison_id, numero, transport, bateau, ref_expedition, depart, arrivee,"
                  " nb_colis, note, statut, cree_le, cree_par) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (lid, num, transport, (d.get("bateau") or "").strip()[:60], (d.get("ref_expedition") or "").strip()[:60],
                   (d.get("depart") or "").strip()[:30], (d.get("arrivee") or "").strip()[:30],
                   _int(d.get("nb_colis"), 0), (d.get("note") or "").strip()[:300], "parti", _maintenant(), _qui()))
        c.executemany("UPDATE livraison_articles SET envoi=? WHERE id=?", [(num, i) for i in ids])
        reste = c.execute("SELECT COUNT(*) FROM livraison_articles WHERE livraison_id=? AND envoi IS NULL "
                          "AND COALESCE(etat,'')<>'non'", (lid,)).fetchone()[0]
        _journal(c, lid, "📦 Envoi n°%d parti (%d article(s), %s)%s" % (
            num, len(ids), TRANSPORTS[transport], (" — reste %d article(s) à venir" % reste) if reste else " — tout est parti"),
            "bateau")
        if not reste and l["statut"] not in ("bateau", "livree"):
            c.execute("UPDATE livraisons SET statut='bateau', bateau_le=?, bateau_par=? WHERE id=?", (_maintenant(), _qui(), lid))
        c.execute("UPDATE livraisons SET maj_le=? WHERE id=?", (_maintenant(), lid))
        dos = _dossier(c, lid)
    if _email_valide(dos.get("email")):
        _envoyer_email_client(lid, "envoi", _qui())
        dos["email_part"] = True
    dos["messages"] = _messages(dos)
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/envois/<int:eid>", methods=["POST"])
@_equipe_requise
def api_envoi_livre(eid):
    with _db() as c:
        e = c.execute("SELECT livraison_id, numero FROM livraison_envois WHERE id=?", (eid,)).fetchone()
        if not e:
            return jsonify({"ok": False}), 404
        c.execute("UPDATE livraison_envois SET statut='livre', livre_le=? WHERE id=?", (_maintenant(), eid))
        _journal(c, e["livraison_id"], "📦 Envoi n°%d livré" % e["numero"], "livree")
        dos = _dossier(c, e["livraison_id"])
    dos["messages"] = _messages(dos)
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


# 🔁 22/12 (Maeva) : « quand on fait une livraison sur place, des clients nous demandent de
#    changer les jeux — un retour ». Sur la fiche : ce que le client REND, ce qu'on lui DONNE à la
#    place, le motif, la différence à payer / à rembourser, puis 3 étapes :
#       Retour demandé  →  Jeux récupérés  →  Échange terminé
RETOUR_STATUTS = ["demande", "recupere", "termine"]
RETOUR_LIB = {"demande": "Retour demandé", "recupere": "Jeux récupérés", "termine": "Échange terminé",
              "annule": "Retour annulé"}
RETOUR_MOTIFS = ["Le client veut d'autres jeux", "Mauvais jeu livré", "Jeu abîmé", "Erreur de quantité", "Autre"]


def _lignes_retour(txt):
    return [{"qte": q, "designation": n} for q, n in _analyser_articles(txt or "")][:40]


def _message_retour(d, r):
    prenom = (d.get("client") or "").split(" ")[0] or "Bonjour"
    rend = "\n".join("• %s %s" % (x["qte"], x["designation"]) for x in r["rendus"]) or "—"
    ech = "\n".join("• %s %s" % (x["qte"], x["designation"]) for x in r["echange"])
    diff = int(r.get("difference") or 0)
    txt = "Ia ora na %s 🔁\nVotre échange est noté (%s).\nVous nous rendez :\n%s" % (prenom, r["libelle"], rend)
    if ech:
        txt += "\nNous vous donnons :\n%s" % ech
    if diff > 0:
        txt += "\nReste à payer : %s F" % format(diff, ",").replace(",", " ")
    elif diff < 0:
        txt += "\nNous vous rendons : %s F" % format(-diff, ",").replace(",", " ")
    txt += "\nSuivi : %s\n— %s · %s" % (d["lien"], NOM_BOUTIQUE, TEL_BOUTIQUE)
    return txt


@bp.route("/livraison/api/commandes/<int:lid>/retours", methods=["POST"])
@_equipe_requise
def api_retour_creer(lid):
    d = request.get_json(force=True, silent=True) or {}
    rendus = _lignes_retour(d.get("rendus"))
    if not rendus:
        return jsonify({"ok": False, "message": "Indique au moins un jeu que le client rend"}), 400
    echange = _lignes_retour(d.get("echange"))
    try:
        diff = int(str(d.get("difference") or "0").replace(" ", ""))
    except Exception:
        diff = 0
    motif = (d.get("motif") or "").strip()[:80] or RETOUR_MOTIFS[0]
    with _db() as c:
        if not c.execute("SELECT 1 FROM livraisons WHERE id=?", (lid,)).fetchone():
            return jsonify({"ok": False}), 404
        c.execute("INSERT INTO livraison_retours (livraison_id, rendus, echange, motif, difference, note, statut,"
                  " cree_le, cree_par, maj_le, maj_par) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (lid, json.dumps(rendus, ensure_ascii=False), json.dumps(echange, ensure_ascii=False), motif, diff,
                   (d.get("note") or "").strip()[:300], "demande", _maintenant(), _qui(), _maintenant(), _qui()))
        _journal(c, lid, "🔁 Retour demandé — rend %s%s (%s)" % (
            ", ".join("%s %s" % (x["qte"], x["designation"]) for x in rendus),
            (" · contre " + ", ".join("%s %s" % (x["qte"], x["designation"]) for x in echange)) if echange else "",
            motif), "retour")
        c.execute("UPDATE livraisons SET maj_le=? WHERE id=?", (_maintenant(), lid))
        dos = _dossier(c, lid)
    dos["messages"] = _messages(dos)
    dos["messages"]["retour"] = _message_retour(dos, dos["retours"][-1])
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/retours/<int:rid>", methods=["POST"])
@_equipe_requise
def api_retour_statut(rid):
    d = request.get_json(force=True, silent=True) or {}
    st = d.get("statut")
    if st not in RETOUR_STATUTS + ["annule"]:
        return jsonify({"ok": False}), 400
    with _db() as c:
        r = c.execute("SELECT livraison_id FROM livraison_retours WHERE id=?", (rid,)).fetchone()
        if not r:
            return jsonify({"ok": False}), 404
        lid = r["livraison_id"]
        c.execute("UPDATE livraison_retours SET statut=?, maj_le=?, maj_par=? WHERE id=?",
                  (st, _maintenant(), _qui(), rid))
        _journal(c, lid, "🔁 " + RETOUR_LIB[st], "retour")
        dos = _dossier(c, lid)
    dos["messages"] = _messages(dos)
    rr = [x for x in dos["retours"] if x["id"] == rid]
    if rr:
        dos["messages"]["retour"] = _message_retour(dos, rr[0])
    dos["wa_client"] = _numero_whatsapp(dos.get("telephone"))
    return jsonify({"ok": True, "commande": dos})


@bp.route("/livraison/api/reglages", methods=["POST"])
@_equipe_requise
def api_reglages():
    d = request.get_json(force=True, silent=True) or {}
    with _db() as c:
        if "tel_equipe" in d:
            c.execute("INSERT OR REPLACE INTO livraison_reglages (cle, valeur) VALUES ('tel_equipe', ?)",
                      ((d.get("tel_equipe") or "").strip()[:30],))
    return jsonify({"ok": True})


@bp.route("/livraison/api/flux")
@_equipe_requise
def api_flux():
    """Les derniers événements (pour les notifications sur les écrans de l'équipe)."""
    depuis = int(request.args.get("depuis") or 0)
    with _db() as c:
        rows = c.execute(
            "SELECT j.id, j.le, j.qui, j.quoi, j.type, l.id lid, l.ref, l.client, l.ile "
            "FROM livraison_journal j JOIN livraisons l ON l.id=j.livraison_id "
            "WHERE j.id>? ORDER BY j.id DESC LIMIT 40", (depuis,)).fetchall()
        dernier = c.execute("SELECT COALESCE(MAX(id),0) FROM livraison_journal").fetchone()[0]
    return jsonify({"ok": True, "evenements": [dict(r) for r in rows], "dernier": dernier})


@bp.route("/livraison/photo/<int:pid>")
@_equipe_requise
def photo_equipe(pid):
    return _servir_photo(pid, None)


# ── 🛒 22/11 : les commandes PAYÉES de cheztukea.app arrivent toutes seules ──
# La boutique appelle cette adresse avec la clé secrète partagée
# (variable MANAPRINT_IMPORT_CLE, la même sur les 2 projets Railway).
CLE_IMPORT = os.environ.get("MANAPRINT_IMPORT_CLE", "").strip()
MODES_RETRAIT = {"retrait": "Retrait en boutique", "coursier": "Coursier du client"}
PAIEMENTS = {"carte": "💳 Carte (en ligne)", "especes": "💵 Espèces", "virement": "🏦 Virement"}


@bp.route("/livraison/api/import", methods=["POST"])
def api_import():
    cle = (request.headers.get("X-Cle-Boutique") or "").strip()
    if not CLE_IMPORT or not secrets.compare_digest(cle, CLE_IMPORT):
        return jsonify({"ok": False, "message": "clé refusée"}), 403
    d = request.get_json(force=True, silent=True) or {}
    ref = (str(d.get("ref") or "")).strip()[:40]
    client = (str(d.get("client") or "")).strip()[:80]
    arts = []
    for a in (d.get("articles") or [])[:200]:
        try:
            q = str(int(a.get("qte") or 1))
        except Exception:
            q = "1"
        nom = (str(a.get("designation") or "")).strip()[:160]
        if nom:
            arts.append((q, nom))
    if not ref or not client or not arts:
        return jsonify({"ok": False, "message": "commande incomplète"}), 400
    with _db() as c:
        deja = c.execute("SELECT id, code FROM livraisons WHERE ref=? AND origine='boutique'", (ref,)).fetchone()
        if deja:
            lien = _dossier(c, deja["id"])["lien"]
            return jsonify({"ok": True, "deja": True, "lien": lien})
        notes = []
        if d.get("mode"):
            notes.append(MODES_RETRAIT.get(d["mode"], str(d["mode"])))
        if d.get("adresse"):
            notes.append("Adresse : " + str(d["adresse"])[:200])
        pai = PAIEMENTS.get(d.get("paiement") or "carte", str(d.get("paiement") or ""))
        try:
            reste = int(d.get("reste") or 0)
        except Exception:
            reste = 0
        notes.append("%s — payée%s" % (pai, (" (acompte) · reste %s F au retrait" % "{:,}".format(reste).replace(",", " ")) if reste > 0 else ""))
        if d.get("note"):
            notes.append("Note du client : " + str(d["note"])[:300])
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        now = _maintenant()
        cur = c.execute(
            "INSERT INTO livraisons (code, ref, client, telephone, email, ile, notes, origine,"
            " statut, cree_le, cree_par, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (code, ref, client, (str(d.get("telephone") or "")).strip()[:30],
             (str(d.get("email") or "")).strip()[:120], (str(d.get("ile") or "")).strip()[:60],
             " · ".join(notes)[:600], "boutique", "recue", now, "cheztukea.app", now))
        mp = d.get("paiement") if d.get("paiement") in MODE_PAIEMENT_LIB else "carte"
        c.execute("UPDATE livraisons SET paiement=?, montant=?, mode_paiement=? WHERE id=?",
                  ("acompte_attente" if reste > 0 else "payee", int(d.get("total") or 0), mp, cur.lastrowid))
        lid = cur.lastrowid
        for i, (q, n) in enumerate(arts):
            c.execute("INSERT INTO livraison_articles (livraison_id, ordre, qte, designation) VALUES (?,?,?,?)",
                      (lid, i, q, n))
        c.execute("INSERT INTO livraison_journal (livraison_id, le, qui, quoi, type) VALUES (?,?,?,?,?)",
                  (lid, now, "cheztukea.app", "🛒 Commande %s payée sur la boutique — arrivée toute seule (%d articles)"
                   % (ref, len(arts)), "creation"))
        c.execute("UPDATE livraisons SET maj_le=? WHERE id=?", (now, lid))
        lien = _dossier(c, lid, hote="manaprint.app")["lien"]
    return jsonify({"ok": True, "lien": lien})


# ── API client (lien public par code) ─────────────────────────────────────
@bp.route("/suivi/<code>/donnees")
def api_suivi(code):
    with _db() as c:
        l = c.execute("SELECT id FROM livraisons WHERE code=?", (code,)).fetchone()
        if not l:
            return jsonify({"ok": False}), 404
        d = _dossier(c, l["id"], pour_client=True)
    d["tel_boutique"] = TEL_BOUTIQUE
    d["wa_boutique"] = _numero_whatsapp(TEL_BOUTIQUE)
    d["statuts"] = [{"cle": s, "libelle": _libelle(d, s)} for s in (STATUTS_LS if d.get("livraison_seule") else STATUTS)]
    r = jsonify({"ok": True, "commande": d})
    r.headers["Cache-Control"] = "no-store"
    return r


@bp.route("/suivi/<code>/photo/<int:pid>")
def photo_client(code, pid):
    return _servir_photo(pid, code)


def _servir_photo(pid, code):
    with _db() as c:
        p = c.execute("SELECT p.*, l.code FROM livraison_photos p JOIN livraisons l ON l.id=p.livraison_id "
                      "WHERE p.id=?", (pid,)).fetchone()
    if not p or (code is not None and p["code"] != code):
        abort(404)
    chemin = os.path.join(PHOTOS_DIR, str(p["livraison_id"]), p["fichier"])
    if not os.path.exists(chemin):
        abort(404)
    return send_file(chemin, mimetype="image/jpeg", max_age=86400)
