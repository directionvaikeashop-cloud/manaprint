# -*- coding: utf-8 -*-
"""MANAPRINT — CALENDRIER DE L'AVENT TUKEA (29/11/2026, idée de Maeva).

Un tirage par jour du 1er au 24 décembre 2026, 1 lot par jour, SANS roue des noms :
la fenêtre du jour s'ouvre sur « BAAM ! » avec le gagnant et son lot.

  PUBLIC   — manaprint.app/calendrier
     · inscription UNE seule fois (nom + téléphone ou pseudo + accord au règlement)
     · les 24 fenêtres : celles des jours passés s'ouvrent sur le gagnant et son lot
     · la page se met à jour toute seule (à 18 h la fenêtre du jour s'ouvre)
     · le règlement : manaprint.app/calendrier/reglement

  GESTION  — manaprint.app/calendrier/gestion  (code de gestion MANAPRINT)
     · les inscrits (nom, contact, date), exclure une fraude, export CSV
     · les gagnants avec leur contact, case « lot remis »
     · un tirage d'essai (rien n'est enregistré) pour tester avant le 1er décembre

RÈGLES (validées par Maeva le 29/11) :
  · tirage chaque jour à 18 h, heure de Tahiti (UTC-10)
  · parmi les personnes inscrites AVANT 18 h ce jour-là
  · une même personne ne gagne qu'une fois pendant tout le jeu
  · tirage au hasard par le serveur (module secrets), enregistré avec l'heure,
    le nombre de participants et une empreinte de la liste (preuve en cas de contestation)
  · le tirage se fait à la première visite après 18 h (page publique ou gestion) :
    seules les inscriptions d'avant 18 h comptent, même si personne n'ouvre la page à 18 h pile.

Tout est rangé dans la même base que MANAPRINT (tables calendrier_*), sur le volume persistant.
"""
import os
import re
import csv
import io
import json
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta
from contextlib import contextmanager
from functools import wraps
from html import escape

from flask import Blueprint, jsonify, request, session, Response, redirect

bp = Blueprint("calendrier", __name__)

DB_PATH = os.environ.get("MANAPRINT_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "manaprint.db"))
CODE_GESTION = os.environ.get("MANAPRINT_ADMIN_CODE", "2KEA-MOOREA")
ANNEE = 2026
HEURE_TIRAGE = 18          # 18 h, heure de Tahiti
TEL = "89 22 23 05"

LOTS = [
    "5 % de remise sur un achat en boutique",
    "1 tampon ROSE FLUO 110 ml",
    "250 feuilles QUINES 90 NB",
    "1 tampon vert 45 ml",
    "Lot de 100 feuilles PANACHE POW, WIN, BIN, POW",
    "4 feutres au choix",
    "10 % de remise sur un achat",
    "Lot de 6 tampons 110 ml",
    "Lot de 6 tampons 45 ml",
    "500 feuilles OHANA 75, 2 séries NB",
    "500 feuilles OHANA 75, 4 séries NB",
    "500 feuilles OHANA 90, 2 séries NB",
    "500 feuilles OHANA 90, 4 séries NB",
    "250 feuilles jeux divers PANACHE au choix, COULEUR",
    "15 % de remise sur un achat",
    "250 feuilles PIZZA ITALIA COULEUR",
    "250 feuilles P6 COULEUR",
    "50 feuilles SCORPION COULEUR",
    "50 feuilles TECHNOLOGIA COULEUR",
    "50 feuilles STRIKE COULEUR",
    "50 feuilles GAME OVER COULEUR",
    "50 feuilles BILLARD COULEUR",
    "50 feuilles CHAMPAGNE COULEUR",
    "20 % de remise sur un achat",
]


# ── temps (heure de Tahiti) ────────────────────────────────────────────────────
def _maintenant():
    return datetime.utcnow() - timedelta(hours=10)


def _heure_tirage(jour):
    return datetime(ANNEE, 12, jour, HEURE_TIRAGE, 0, 0)


def _fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# ── base ───────────────────────────────────────────────────────────────────────
@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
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
        c.execute("""CREATE TABLE IF NOT EXISTS calendrier_inscrits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            contact TEXT NOT NULL,
            cle TEXT UNIQUE NOT NULL,
            inscrit_le TEXT NOT NULL,
            exclu INTEGER DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS calendrier_tirages (
            jour INTEGER PRIMARY KEY,
            inscrit_id INTEGER,
            nom TEXT,
            contact TEXT,
            lot TEXT NOT NULL,
            tire_le TEXT NOT NULL,
            nb_participants INTEGER NOT NULL,
            empreinte TEXT,
            remis INTEGER DEFAULT 0)""")


def _cle(contact):
    """Clé anti-doublon : les chiffres d'un numéro, ou le pseudo en minuscules sans espaces."""
    t = (contact or "").strip().lower()
    chiffres = re.sub(r"\D", "", t)
    if len(chiffres) >= 6 and len(chiffres) >= len(re.sub(r"\s", "", t)) - 4:
        return "tel:" + chiffres[-8:]
    return "id:" + re.sub(r"[\s@._\-]", "", t)


def _nom_public(nom):
    """« Heitae Raapoto » -> « Heitae R. » (on ne montre pas le nom complet ni le contact)."""
    mots = [m for m in re.split(r"\s+", (nom or "").strip()) if m]
    if not mots:
        return "Participant(e)"
    if len(mots) == 1:
        return mots[0][:20]
    return "%s %s." % (mots[0][:20], mots[1][0].upper())


def _faire_tirages():
    """Tire chaque jour échu qui n'a pas encore son gagnant (une seule fois par jour, même à 2 serveurs)."""
    maint = _maintenant()
    faits = []
    with _db() as c:
        deja = {r["jour"] for r in c.execute("SELECT jour FROM calendrier_tirages")}
        for jour in range(1, 25):
            if jour in deja or maint < _heure_tirage(jour):
                continue
            limite = _fmt(_heure_tirage(jour))
            gagnants = [r["inscrit_id"] for r in c.execute(
                "SELECT inscrit_id FROM calendrier_tirages WHERE inscrit_id IS NOT NULL")]
            rows = c.execute(
                "SELECT id, nom, contact FROM calendrier_inscrits WHERE exclu = 0 AND inscrit_le < ? ORDER BY id",
                (limite,)).fetchall()
            liste = [r for r in rows if r["id"] not in gagnants]
            empreinte = hashlib.sha256(",".join(str(r["id"]) for r in liste).encode()).hexdigest()[:16]
            choisi = secrets.SystemRandom().choice(liste) if liste else None
            c.execute(
                "INSERT OR IGNORE INTO calendrier_tirages (jour, inscrit_id, nom, contact, lot, tire_le, nb_participants, empreinte) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (jour, choisi["id"] if choisi else None, choisi["nom"] if choisi else None,
                 choisi["contact"] if choisi else None, LOTS[jour - 1], _fmt(maint), len(liste), empreinte))
            deja.add(jour)
            faits.append(jour)
    return faits


def _etat_public():
    _faire_tirages()
    maint = _maintenant()
    with _db() as c:
        tirages = {r["jour"]: dict(r) for r in c.execute("SELECT * FROM calendrier_tirages")}
        nb = c.execute("SELECT COUNT(*) FROM calendrier_inscrits WHERE exclu = 0").fetchone()[0]
    jours = []
    for j in range(1, 25):
        t = tirages.get(j)
        d = {"jour": j, "lot": LOTS[j - 1], "ouvert": bool(t)}
        if t:
            d.update({"gagnant": _nom_public(t["nom"]) if t["nom"] else None,
                      "participants": t["nb_participants"], "tire_le": t["tire_le"][11:16],
                      "preuve": "Tirage n°%d · %d participant(s) · %s · empreinte %s" % (
                          j, t["nb_participants"], t["tire_le"], (t["empreinte"] or "")[:8])})
        jours.append(d)
    aujourd_hui = maint.day if (maint.year == ANNEE and maint.month == 12 and maint.day <= 24) else 0
    fini = maint >= _heure_tirage(24)
    return {"jours": jours, "aujourdhui": aujourd_hui, "maintenant": _fmt(maint), "inscrits": nb,
            "commence": maint >= datetime(ANNEE, 12, 1), "inscriptions_ouvertes": not fini,
            "heure": HEURE_TIRAGE}


# ── routes publiques ───────────────────────────────────────────────────────────
@bp.route("/calendrier")
def page_calendrier():
    return Response(PAGE_PUBLIQUE, mimetype="text/html")


@bp.route("/calendrier/reglement")
def page_reglement():
    lots = "".join("<li>%s</li>" % escape(l) for l in LOTS)
    return Response(PAGE_REGLEMENT.replace("@@LOTS@@", lots), mimetype="text/html")


@bp.route("/calendrier/api/etat")
def api_etat():
    return jsonify(_etat_public())


@bp.route("/calendrier/api/inscription", methods=["POST"])
def api_inscription():
    d = request.get_json(silent=True) or {}
    nom = re.sub(r"\s+", " ", str(d.get("nom") or "")).strip()[:60]
    contact = re.sub(r"\s+", " ", str(d.get("contact") or "")).strip()[:60]
    if len(nom) < 2:
        return jsonify({"ok": False, "message": "Écris ton nom (prénom et nom)."}), 400
    if len(contact) < 3:
        return jsonify({"ok": False, "message": "Écris ton numéro de téléphone ou ton pseudo."}), 400
    if not d.get("reglement"):
        return jsonify({"ok": False, "message": "Coche la case pour accepter le règlement."}), 400
    if _maintenant() >= _heure_tirage(24):
        return jsonify({"ok": False, "message": "Le jeu est terminé, merci d'avoir participé !"}), 400
    cle = _cle(contact)
    with _db() as c:
        if c.execute("SELECT id FROM calendrier_inscrits WHERE cle = ?", (cle,)).fetchone():
            return jsonify({"ok": True, "deja": True,
                            "message": "Tu es déjà inscrit(e) : tu participes à tous les tirages jusqu'au 24 décembre."})
        c.execute("INSERT INTO calendrier_inscrits (nom, contact, cle, inscrit_le) VALUES (?,?,?,?)",
                  (nom, contact, cle, _fmt(_maintenant())))
    return jsonify({"ok": True, "message": "C'est fait ! Tu participes à tous les tirages, chaque soir à 18 h, jusqu'au 24 décembre."})


# ── gestion ────────────────────────────────────────────────────────────────────
def _gestion_requise(f):
    @wraps(f)
    def wrap(*a, **k):
        if not (session.get("calendrier_gestion") or session.get("admin")):
            return jsonify({"ok": False, "message": "Code de gestion demandé"}), 403
        return f(*a, **k)
    return wrap


@bp.route("/calendrier/gestion")
def page_gestion():
    return Response(PAGE_GESTION, mimetype="text/html")


@bp.route("/calendrier/api/gestion/connexion", methods=["POST"])
def api_connexion():
    d = request.get_json(silent=True) or {}
    if str(d.get("code") or "").strip() == CODE_GESTION:
        session["calendrier_gestion"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False, "message": "Code incorrect"}), 401


@bp.route("/calendrier/api/gestion/donnees")
@_gestion_requise
def api_donnees():
    _faire_tirages()
    with _db() as c:
        inscrits = [dict(r) for r in c.execute("SELECT * FROM calendrier_inscrits ORDER BY id DESC")]
        tirages = [dict(r) for r in c.execute("SELECT * FROM calendrier_tirages ORDER BY jour")]
    return jsonify({"ok": True, "inscrits": inscrits, "tirages": tirages, "lots": LOTS,
                    "maintenant": _fmt(_maintenant())})


@bp.route("/calendrier/api/gestion/remis", methods=["POST"])
@_gestion_requise
def api_remis():
    d = request.get_json(silent=True) or {}
    with _db() as c:
        c.execute("UPDATE calendrier_tirages SET remis = ? WHERE jour = ?", (1 if d.get("remis") else 0, int(d.get("jour") or 0)))
    return jsonify({"ok": True})


@bp.route("/calendrier/api/gestion/exclure", methods=["POST"])
@_gestion_requise
def api_exclure():
    d = request.get_json(silent=True) or {}
    with _db() as c:
        c.execute("UPDATE calendrier_inscrits SET exclu = ? WHERE id = ?", (1 if d.get("exclu") else 0, int(d.get("id") or 0)))
    return jsonify({"ok": True})


@bp.route("/calendrier/api/gestion/essai", methods=["POST"])
@_gestion_requise
def api_essai():
    """Tirage d'ESSAI : rien n'est enregistré (pour tester avant le 1er décembre)."""
    with _db() as c:
        gagnants = [r["inscrit_id"] for r in c.execute("SELECT inscrit_id FROM calendrier_tirages WHERE inscrit_id IS NOT NULL")]
        liste = [r for r in c.execute("SELECT id, nom, contact FROM calendrier_inscrits WHERE exclu = 0").fetchall()
                 if r["id"] not in gagnants]
    if not liste:
        return jsonify({"ok": False, "message": "Personne à tirer : aucun inscrit, ou tous ont déjà gagné."})
    r = secrets.SystemRandom().choice(liste)
    return jsonify({"ok": True, "nom": r["nom"], "public": _nom_public(r["nom"]), "contact": r["contact"],
                    "participants": len(liste)})


@bp.route("/calendrier/api/gestion/inscrits.csv")
@_gestion_requise
def api_csv():
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["N°", "Nom", "Téléphone ou pseudo", "Inscrit le", "Exclu"])
    with _db() as c:
        for r in c.execute("SELECT * FROM calendrier_inscrits ORDER BY id"):
            w.writerow([r["id"], r["nom"], r["contact"], r["inscrit_le"], "oui" if r["exclu"] else ""])
    return Response("﻿" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=calendrier_inscrits.csv"})


try:
    init_tables()
except Exception as _e:
    print("[CALENDRIER] tables non créées :", repr(_e))


# ── pages ──────────────────────────────────────────────────────────────────────
_STYLE = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Helvetica,Arial,sans-serif;background:#0e5c63;color:#fff;min-height:100vh;padding:16px 16px 48px;
background-image:radial-gradient(circle at 20% 10%,#14808a 0,transparent 45%),radial-gradient(circle at 85% 90%,#0a4248 0,transparent 50%)}
a{color:#ffd166}
h1{text-align:center;font-size:22px;letter-spacing:.18em;font-weight:400;margin-top:6px}
.sub{text-align:center;font-size:13px;opacity:.85;margin:6px 0 16px}
.boite{background:#fff4e6;color:#0e5c63;border-radius:16px;padding:16px;max-width:420px;margin:0 auto 16px}
"""

PAGE_PUBLIQUE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calendrier de l'Avent TUKEA</title>
<meta property="og:title" content="Calendrier de l'Avent TUKEA — un gagnant par jour">
<meta property="og:description" content="Du 1er au 24 décembre, une fenêtre par jour, un lot par jour. Inscris-toi une seule fois !">
<style>""" + _STYLE + r"""
.boite h2{font-size:16px;margin-bottom:10px;letter-spacing:.04em}
.boite label{display:block;font-size:13px;margin:10px 0 4px}
.boite input[type=text]{width:100%;padding:11px 12px;border:2px solid #ffd9a8;border-radius:10px;font-size:16px;color:#0e5c63;background:#fff}
.case{display:flex;gap:8px;align-items:flex-start;font-size:13px;margin-top:12px}
.case input{width:20px;height:20px;flex:none;margin-top:1px}
.btn{display:block;width:100%;margin-top:14px;background:#ff6b57;color:#fff;border:0;border-radius:12px;padding:13px;font-size:16px;font-weight:700;cursor:pointer}
.msg{font-size:14px;margin-top:10px;min-height:18px}
.ok{background:#0e5c63;color:#fff;border-radius:12px;padding:12px;font-size:14px;text-align:center}
.info{text-align:center;font-size:13px;opacity:.9;margin:0 auto 14px;max-width:420px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;max-width:420px;margin:0 auto}
.door{aspect-ratio:1/1;position:relative;perspective:600px;cursor:pointer;border:0;background:none;color:inherit}
.door .face{position:absolute;inset:0;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:700;
background:#fff4e6;color:#0e5c63;border:2px solid #ffd9a8;box-shadow:0 3px 0 #08383d;transition:transform .5s;transform-origin:left center;backface-visibility:hidden}
.door .back{position:absolute;inset:0;border-radius:12px;background:#08383d;display:flex;align-items:center;justify-content:center;font-size:22px}
.door.open .face{transform:rotateY(-110deg)}
.door.done .face{background:#ffd166;border-color:#ffe6a3}
.door.locked .face{background:#cfe3e5;color:#6c9aa0;border-color:#a9c9cc;box-shadow:none}
.door.today .face{background:#ff6b57;color:#fff;border-color:#ffb3a8;animation:pulse 1.4s infinite}
@keyframes pulse{50%{transform:scale(1.06)}}
.ov{position:fixed;inset:0;background:rgba(5,30,33,.88);display:none;align-items:center;justify-content:center;z-index:5;padding:20px}
.ov.on{display:flex}
.card{background:#fff4e6;color:#0e5c63;border-radius:22px;padding:26px 20px 22px;width:100%;max-width:360px;text-align:center;position:relative;overflow:hidden}
.baam{font-size:64px;font-weight:900;color:#ff6b57;letter-spacing:.04em;transform:scale(0);animation:pop .6s .1s forwards;text-shadow:3px 3px 0 #0e5c63}
@keyframes pop{60%{transform:scale(1.25) rotate(-4deg)}100%{transform:scale(1) rotate(-4deg)}}
.day{font-size:13px;letter-spacing:.2em;margin-top:6px}
.lbl{font-size:12px;opacity:.7;margin-top:18px;text-transform:uppercase;letter-spacing:.12em}
.win{font-size:28px;font-weight:700;margin-top:4px;opacity:0;animation:fade .6s .8s forwards}
.prize{font-size:20px;margin-top:4px;background:#0e5c63;color:#fff;border-radius:12px;padding:12px;opacity:0;animation:fade .6s 1.3s forwards}
@keyframes fade{to{opacity:1}}
.proof{font-size:11px;opacity:.6;margin-top:16px}
.close{margin-top:16px;background:#ff6b57;color:#fff;border:0;border-radius:12px;padding:11px 26px;font-size:15px;cursor:pointer}
.c{position:absolute;top:-10px;width:8px;height:14px;opacity:.9;animation:fall 2.4s linear forwards}
@keyframes fall{to{transform:translateY(520px) rotate(540deg)}}
#m{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#fff4e6;color:#0e5c63;padding:10px 18px;border-radius:12px;font-size:15px;opacity:0;transition:opacity .3s;pointer-events:none;max-width:90vw;text-align:center}
.pied{text-align:center;font-size:12px;opacity:.8;margin-top:22px}
</style></head><body>
<h1>CALENDRIER DE L'AVENT</h1>
<p class="sub">TUKEA · une fenêtre par jour, un gagnant par jour</p>

<div class="boite" id="inscr">
  <h2>Je participe (une seule fois suffit)</h2>
  <div id="formu">
    <label for="nom">Ton nom (prénom et nom)</label>
    <input type="text" id="nom" autocomplete="name" maxlength="60">
    <label for="contact">Ton téléphone ou ton pseudo Facebook / TikTok</label>
    <input type="text" id="contact" maxlength="60">
    <label class="case"><input type="checkbox" id="regl"> <span>J'ai lu et j'accepte le <a href="/calendrier/reglement" target="_blank" style="color:#0e5c63;font-weight:700">règlement du jeu</a>.</span></label>
    <button class="btn" id="go" type="button">Je participe</button>
  </div>
  <p class="msg" id="msg" aria-live="polite"></p>
</div>

<p class="info" id="info"></p>
<div class="grid" id="g"></div>
<p class="pied">Tirage chaque soir à 18 h (heure de Tahiti) · <a href="/calendrier/reglement">Règlement</a><br>Chez TUKEA · 2KEA &amp; Associé · 89 22 23 05</p>
<div id="m"></div>

<div class="ov" id="ov"><div class="card" id="card">
<div class="baam">BAAM !</div>
<div class="day" id="d"></div>
<div class="lbl">Le gagnant du jour</div>
<div class="win" id="w"></div>
<div class="lbl">Il gagne</div>
<div class="prize" id="p"></div>
<div class="proof" id="pr"></div>
<button class="close" id="x" type="button">Fermer</button>
</div></div>

<script>
var E=null,ouverts={};
function toast(t){var m=document.getElementById('m');m.textContent=t;m.style.opacity=1;setTimeout(function(){m.style.opacity=0;},2200);}
function inscritLocal(){try{return localStorage.getItem('cal_tukea')==='1';}catch(e){return false;}}
function marquer(){try{localStorage.setItem('cal_tukea','1');}catch(e){}}
function montrerInscrit(t){document.getElementById('formu').style.display='none';
  document.getElementById('msg').innerHTML='<div class="ok">✓ '+(t||'Tu es inscrit(e) : tu participes à tous les tirages, chaque soir à 18 h, jusqu\'au 24 décembre.')+'</div>';}
if(inscritLocal())montrerInscrit();
document.getElementById('go').onclick=function(){
  var b=this,msg=document.getElementById('msg');
  var d={nom:document.getElementById('nom').value,contact:document.getElementById('contact').value,reglement:document.getElementById('regl').checked};
  b.disabled=true;msg.textContent='Un instant…';
  fetch('/calendrier/api/inscription',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)})
  .then(function(r){return r.json();}).then(function(j){b.disabled=false;
    if(j.ok){marquer();montrerInscrit(j.message);}else{msg.textContent=j.message||'Erreur, réessaie.';}})
  .catch(function(){b.disabled=false;msg.textContent='Pas de connexion, réessaie.';});
};
function rendre(){
  var g=document.getElementById('g');g.innerHTML='';
  var info=document.getElementById('info');
  if(!E.commence)info.textContent='Le jeu commence le 1er décembre · premier tirage à 18 h · '+E.inscrits+' inscrit(s)';
  else if(!E.inscriptions_ouvertes)info.textContent='Le jeu est terminé · merci à tous les participants !';
  else{var fait=E.aujourdhui&&E.jours[E.aujourdhui-1].ouvert;
    info.textContent=E.inscrits+' inscrit(s) · '+(fait?'tirage du jour fait · prochain demain à 18 h':'tirage ce soir à 18 h');}
  if(!E.inscriptions_ouvertes){document.getElementById('formu').style.display='none';}
  E.jours.forEach(function(j){
    var b=document.createElement('button');b.type='button';
    var cls='door';
    if(j.ouvert)cls+=' done';else if(j.jour===E.aujourdhui)cls+=' today';else cls+=' locked';
    if(ouverts[j.jour])cls+=' open';
    b.className=cls;
    b.innerHTML='<div class="back">🎁</div><div class="face">'+j.jour+'</div>';
    b.onclick=function(){
      if(!j.ouvert){toast(j.jour===E.aujourdhui?'Tirage ce soir à 18 h !':'Rendez-vous le '+j.jour+' décembre à 18 h !');return;}
      ouverts[j.jour]=1;b.classList.add('open');montrer(j);
    };
    g.appendChild(b);
  });
}
function montrer(j){
  var card=document.getElementById('card');
  document.getElementById('d').textContent='FENÊTRE '+j.jour;
  document.getElementById('w').textContent=j.gagnant||'Pas de participant';
  document.getElementById('p').textContent=j.lot;
  document.getElementById('pr').textContent=j.preuve||'';
  var old=card.querySelectorAll('.c');for(var k=0;k<old.length;k++){old[k].remove();}
  var cols=['#ff6b57','#0e5c63','#ffd166','#14808a'];
  for(var i=0;i<40;i++){var c=document.createElement('i');c.className='c';c.style.left=Math.random()*100+'%';
    c.style.background=cols[i%4];c.style.animationDelay=(Math.random()*0.8)+'s';card.appendChild(c);}
  document.getElementById('ov').classList.add('on');
}
document.getElementById('x').onclick=function(){document.getElementById('ov').classList.remove('on');};
function charger(){fetch('/calendrier/api/etat',{cache:'no-store'}).then(function(r){return r.json();}).then(function(j){
  var avant=E?E.jours.filter(function(x){return x.ouvert;}).length:-1;E=j;rendre();
  var apres=j.jours.filter(function(x){return x.ouvert;}).length;
  if(avant>=0&&apres>avant){var n=j.jours[apres-1];ouverts[n.jour]=1;rendre();montrer(n);}
}).catch(function(){});}
charger();setInterval(charger,30000);
</script></body></html>"""

PAGE_REGLEMENT = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Règlement · Calendrier de l'Avent TUKEA</title>
<style>""" + _STYLE + r"""
.boite{max-width:640px;line-height:1.5;font-size:15px}
.boite h2{font-size:16px;margin:18px 0 6px}
.boite ol{padding-left:24px}
</style></head><body>
<h1>RÈGLEMENT DU JEU</h1>
<p class="sub">Calendrier de l'Avent TUKEA · <a href="/calendrier">retour au calendrier</a></p>
<div class="boite">
<h2>Article 1 - Organisateur</h2>
<p>Le jeu est organisé par EI TUKEA IMPORT, Papeete, Polynésie française, tél. 89 22 23 05, ci-après « l'Organisateur ».</p>
<h2>Article 2 - Durée</h2>
<p>Du 1er décembre 2026 au 24 décembre 2026 inclus, avec un tirage par jour.</p>
<h2>Article 3 - Participation gratuite, sans obligation d'achat</h2>
<p>Le jeu est gratuit et ouvert à toute personne physique majeure résidant en Polynésie française. Aucun achat n'est nécessaire. Pour participer, il suffit de s'inscrire une seule fois sur la page manaprint.app/calendrier en indiquant son nom, son numéro de téléphone ou son pseudo, et en acceptant le présent règlement. Une seule inscription par personne. Les inscriptions en double seront supprimées.</p>
<h2>Article 4 - Tirage au sort</h2>
<p>Chaque jour à 18 h, heure de Tahiti, un gagnant est désigné par tirage au sort informatique parmi les personnes inscrites à cette heure. Le tirage est réalisé par le serveur de l'Organisateur. Chaque tirage est enregistré dans un journal horodaté, consultable sur demande. Le résultat est affiché sur la page du calendrier à l'ouverture de la fenêtre du jour et peut être relayé sur les réseaux sociaux de l'Organisateur. Une même personne ne peut gagner qu'un seul lot pendant toute la durée du jeu.</p>
<h2>Article 5 - Lots</h2>
<p>Un lot par jour, selon la liste suivante :</p>
<ol>@@LOTS@@</ol>
<p>Les lots ne sont ni échangeables, ni remboursables, ni convertibles en argent. Les remises s'appliquent sur un achat en boutique, ne sont pas cumulables avec d'autres offres et sont valables jusqu'au 31 janvier 2027 inclus. En cas d'indisponibilité d'un lot, l'Organisateur peut le remplacer par un lot de valeur équivalente.</p>
<h2>Article 6 - Remise des lots</h2>
<p>Le gagnant est contacté par le téléphone ou le pseudo indiqué à l'inscription. Il dispose de 30 jours pour retirer son lot en boutique, sur présentation d'une pièce d'identité. Un lot non réclamé dans ce délai est perdu et peut être remis en jeu.</p>
<h2>Article 7 - Données personnelles</h2>
<p>Les données recueillies (nom, téléphone ou pseudo) servent uniquement à la gestion du jeu et à la remise des lots. Elles ne sont ni vendues ni cédées. Chaque participant peut demander l'accès à ses données ou leur suppression en écrivant à directionvaikeashop@gmail.com.</p>
<h2>Article 8 - Réseaux sociaux</h2>
<p>Le jeu n'est ni organisé, ni parrainé, ni géré par Facebook, TikTok ou toute autre plateforme, qui n'ont aucune responsabilité à son égard.</p>
<h2>Article 9 - Responsabilité et modification</h2>
<p>L'Organisateur peut écourter, prolonger ou annuler le jeu en cas de force majeure ou de problème technique, sans que sa responsabilité soit engagée. Toute fraude (inscriptions multiples, faux noms) entraîne l'exclusion du participant.</p>
<h2>Article 10 - Règlement</h2>
<p>Le règlement est consultable gratuitement sur la page du calendrier et sur demande auprès de l'Organisateur. La participation implique son acceptation complète.</p>
</div></body></html>"""

PAGE_GESTION = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gestion · Calendrier de l'Avent</title>
<style>""" + _STYLE + r"""
.boite{max-width:900px}
.boite h2{font-size:16px;margin-bottom:10px}
input[type=password]{padding:11px;border:2px solid #ffd9a8;border-radius:10px;font-size:16px;width:100%;max-width:260px}
.btn{background:#ff6b57;color:#fff;border:0;border-radius:10px;padding:10px 16px;font-size:15px;font-weight:700;cursor:pointer;margin-top:8px}
.btn2{background:#0e5c63;color:#fff;border:0;border-radius:10px;padding:8px 12px;font-size:14px;cursor:pointer;text-decoration:none;display:inline-block}
.tab{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid #f0d9bb;vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.06em;opacity:.75}
.chiffres{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:6px}
.chiffres div{background:#0e5c63;color:#fff;border-radius:12px;padding:10px 14px;font-size:14px}
.chiffres b{font-size:22px;display:block}
.barre{text-decoration:line-through;opacity:.5}
#essai{margin-top:10px;font-size:15px}
</style></head><body>
<h1>CALENDRIER · GESTION</h1>
<p class="sub">Les inscrits, les gagnants et leur contact · <a href="/calendrier" target="_blank">page publique</a></p>
<div class="boite" id="cnx"><h2>Code de gestion</h2>
<input type="password" id="code" placeholder="Code MANAPRINT"> <button class="btn" id="ok" type="button">Entrer</button>
<p id="err" style="margin-top:8px"></p></div>
<div id="app" style="display:none">
 <div class="boite"><div class="chiffres"><div><b id="nbI">0</b>inscrits</div><div><b id="nbT">0</b>tirages faits</div><div><b id="nbR">0</b>lots remis</div></div>
  <p style="font-size:13px">Heure de Tahiti du serveur : <span id="h"></span></p></div>
 <div class="boite"><h2>Les gagnants</h2><div class="tab"><table><thead><tr><th>Jour</th><th>Lot</th><th>Gagnant</th><th>Contact</th><th>Tiré à</th><th>Participants</th><th>Lot remis</th></tr></thead><tbody id="tt"></tbody></table></div></div>
 <div class="boite"><h2>Tirage d'essai</h2><p style="font-size:14px">Pour tester avant le 1er décembre : tire un nom au hasard parmi les inscrits. Rien n'est enregistré.</p>
  <button class="btn" id="be" type="button">Tirage d'essai</button><p id="essai"></p></div>
 <div class="boite"><h2>Les inscrits <a class="btn2" href="/calendrier/api/gestion/inscrits.csv" style="float:right">Télécharger (Excel)</a></h2>
  <div class="tab"><table><thead><tr><th>N°</th><th>Nom</th><th>Téléphone ou pseudo</th><th>Inscrit le</th><th></th></tr></thead><tbody id="ti"></tbody></table></div></div>
</div>
<script>
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function post(u,d){return fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)}).then(function(r){return r.json();});}
function charger(){fetch('/calendrier/api/gestion/donnees',{cache:'no-store'}).then(function(r){if(r.status==403)throw 0;return r.json();}).then(function(j){
  document.getElementById('cnx').style.display='none';document.getElementById('app').style.display='block';
  document.getElementById('h').textContent=j.maintenant;
  var actifs=j.inscrits.filter(function(i){return !i.exclu;});
  document.getElementById('nbI').textContent=actifs.length;document.getElementById('nbT').textContent=j.tirages.length;
  document.getElementById('nbR').textContent=j.tirages.filter(function(t){return t.remis;}).length;
  var tt='';j.tirages.forEach(function(t){tt+='<tr><td>'+t.jour+'</td><td>'+esc(t.lot)+'</td><td><b>'+esc(t.nom||'Pas de participant')+'</b></td><td>'+esc(t.contact||'')+
    '</td><td>'+esc(t.tire_le)+'</td><td>'+t.nb_participants+'</td><td><input type="checkbox" data-j="'+t.jour+'"'+(t.remis?' checked':'')+'></td></tr>';});
  document.getElementById('tt').innerHTML=tt||'<tr><td colspan="7">Le premier tirage aura lieu le 1er décembre à 18 h.</td></tr>';
  document.querySelectorAll('#tt input').forEach(function(c){c.onchange=function(){post('/calendrier/api/gestion/remis',{jour:+c.dataset.j,remis:c.checked}).then(charger);};});
  var ti='';j.inscrits.forEach(function(i){ti+='<tr class="'+(i.exclu?'barre':'')+'"><td>'+i.id+'</td><td>'+esc(i.nom)+'</td><td>'+esc(i.contact)+'</td><td>'+esc(i.inscrit_le)+
    '</td><td><button class="btn2" type="button" data-i="'+i.id+'" data-x="'+(i.exclu?0:1)+'">'+(i.exclu?'Réintégrer':'Exclure')+'</button></td></tr>';});
  document.getElementById('ti').innerHTML=ti||'<tr><td colspan="5">Personne pour l\'instant.</td></tr>';
  document.querySelectorAll('#ti button').forEach(function(b){b.onclick=function(){post('/calendrier/api/gestion/exclure',{id:+b.dataset.i,exclu:b.dataset.x==='1'}).then(charger);};});
}).catch(function(){document.getElementById('cnx').style.display='block';});}
document.getElementById('ok').onclick=function(){post('/calendrier/api/gestion/connexion',{code:document.getElementById('code').value}).then(function(j){
  if(j.ok)charger();else document.getElementById('err').textContent=j.message||'Code incorrect';});};
document.getElementById('be').onclick=function(){post('/calendrier/api/gestion/essai',{}).then(function(j){
  document.getElementById('essai').innerHTML=j.ok?('Essai : <b>'+esc(j.nom)+'</b> ('+esc(j.contact)+') parmi '+j.participants+' inscrit(s) · affiché en public : <b>'+esc(j.public)+'</b>'):esc(j.message);});};
charger();setInterval(charger,60000);
</script></body></html>"""


# ── 🎁 28/12 (Maeva) : LOTS EN CAISSE — le gagnant passe en boutique, la vendeuse retrouve son lot ─────
#    en tapant son numéro ou son nom, applique la remise / donne le lot, et le marque « remis ».
REMISES_JUSQU_AU = "31/01/2027"   # 28/12 (Maeva) : validité des lots prolongée au 31 janvier 2027


def _caisse_requise(f):
    @wraps(f)
    def wrap(*a, **k):
        if not (session.get("calendrier_gestion") or session.get("admin") or session.get("livraison_equipe")):
            return jsonify({"ok": False, "message": "Code demandé"}), 403
        return f(*a, **k)
    return wrap


def _colonnes_caisse(c):
    cols = [r[1] for r in c.execute("PRAGMA table_info(calendrier_tirages)")]
    for col in ("remis_le", "remis_par", "ticket"):
        if col not in cols:
            c.execute("ALTER TABLE calendrier_tirages ADD COLUMN %s TEXT DEFAULT ''" % col)


def _fiche_lot(t):
    d = dict(t)
    m = re.search(r"(\d+)\s*%", d.get("lot") or "")
    d["remise"] = int(m.group(1)) if m else 0
    d["valide_jusqu"] = REMISES_JUSQU_AU if d["remise"] else ""
    d["perime"] = bool(d["remise"]) and _maintenant() > datetime(ANNEE + 1, 1, 31, 23, 59, 59)
    return d


@bp.route("/calendrier/caisse")
def page_caisse():
    return Response(PAGE_CAISSE, mimetype="text/html")


@bp.route("/calendrier/api/caisse/chercher")
@_caisse_requise
def api_caisse_chercher():
    _faire_tirages()
    q = (request.args.get("q") or "").strip()
    with _db() as c:
        _colonnes_caisse(c)
        tous = c.execute("SELECT * FROM calendrier_tirages WHERE inscrit_id IS NOT NULL ORDER BY jour").fetchall()
    chiffres = re.sub(r"\D", "", q)
    if len(chiffres) >= 4:
        res = [t for t in tous if chiffres[-8:] in re.sub(r"\D", "", t["contact"] or "")]
    elif q:
        ql = q.lower()
        res = [t for t in tous if ql in (t["nom"] or "").lower() or ql in (t["contact"] or "").lower()]
    else:
        res = list(tous)
    return jsonify({"ok": True, "lots": [_fiche_lot(t) for t in res], "total": len(tous),
                    "a_remettre": sum(1 for t in tous if not t["remis"])})


@bp.route("/calendrier/api/caisse/remis", methods=["POST"])
@_caisse_requise
def api_caisse_remis():
    d = request.get_json(silent=True) or {}
    jour = int(d.get("jour") or 0)
    qui = (session.get("livraison_prenom") or ("direction" if session.get("admin") or session.get("calendrier_gestion") else "équipe"))
    with _db() as c:
        _colonnes_caisse(c)
        if d.get("annuler"):
            c.execute("UPDATE calendrier_tirages SET remis=0, remis_le='', remis_par='', ticket='' WHERE jour=?", (jour,))
        else:
            c.execute("UPDATE calendrier_tirages SET remis=1, remis_le=?, remis_par=?, ticket=? WHERE jour=?",
                      (_maintenant().strftime("%d/%m/%Y à %Hh%M"), str(qui)[:40], str(d.get("ticket") or "")[:40], jour))
        t = c.execute("SELECT * FROM calendrier_tirages WHERE jour=?", (jour,)).fetchone()
    return jsonify({"ok": bool(t), "lot": _fiche_lot(t) if t else None})


PAGE_CAISSE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>🎁 Lots du calendrier — Caisse</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#faf5ff;color:#1f1030}
.haut{background:linear-gradient(135deg,#2a0b4a,#7b00d4 60%,#d63cff);color:#fff;padding:18px 16px;text-align:center}
.haut h1{margin:0;font-size:24px}.haut p{margin:4px 0 0;opacity:.9}
.page{max-width:720px;margin:0 auto;padding:16px}
input{width:100%;font:inherit;font-size:20px;padding:14px 16px;border:2px solid #d9b8ff;border-radius:14px;background:#fff}
.lot{background:#fff;border:2px solid #eadcff;border-radius:16px;padding:14px 16px;margin:12px 0}
.lot.ok{opacity:.7;border-color:#b7e4c7;background:#f3fbf5}
.nom{font-size:20px;font-weight:800}.ct{color:#6B7280}
.quoi{font-size:18px;font-weight:800;color:#7b00d4;margin:8px 0}
.rem{background:#fff4d6;border-radius:12px;padding:10px 12px;font-weight:800;font-size:18px;margin:8px 0}
.rem.perime{background:#fde8e8;color:#9B1C1C}
button{font:inherit;font-weight:800;font-size:18px;border:0;border-radius:14px;padding:14px;width:100%;cursor:pointer;color:#fff;background:linear-gradient(90deg,#16a34a,#22c55e)}
button.gris{background:#e5e7eb;color:#374151;font-size:15px;padding:10px}
.info{color:#6B7280;font-size:14px;margin:8px 2px}.err{color:#9B1C1C;font-weight:700}
#cnx{max-width:420px;margin:40px auto;background:#fff;border-radius:16px;padding:18px}
</style></head><body>
<div class="haut"><h1>🎁 Lots du calendrier de l'Avent</h1><p>Le gagnant passe en boutique : retrouvez son lot en 2 secondes</p></div>
<div class="page">
 <div id="cnx" style="display:none"><b>Code de la boutique</b><p class="info">Le code de gestion du calendrier (ou connectez-vous à la Livraison numérique).</p>
  <input id="code" type="password" placeholder="Code"><p class="err" id="cerr"></p><button id="bcnx" style="background:linear-gradient(90deg,#7b00d4,#d63cff)">Entrer</button></div>
 <div id="app" style="display:none">
  <input id="q" placeholder="📞 Numéro ou nom du gagnant" autocomplete="off" inputmode="search">
  <p class="info" id="resume"></p>
  <div id="liste"></div>
 </div>
</div>
<script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(u,o){const r=await fetch(u,Object.assign({headers:{'Content-Type':'application/json'}},o||{}));const j=await r.json().catch(()=>({ok:false}));if(r.status===403){montrerCnx();throw 0;}return j;}
function montrerCnx(){document.getElementById('cnx').style.display='block';document.getElementById('app').style.display='none';}
document.getElementById('bcnx').onclick=async()=>{const r=await fetch('/calendrier/api/gestion/connexion',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:document.getElementById('code').value})});const j=await r.json();
 if(j.ok){document.getElementById('cnx').style.display='none';chercher();}else document.getElementById('cerr').textContent=j.message||'Code incorrect';};
let minuteur=null;
document.getElementById('q').oninput=()=>{clearTimeout(minuteur);minuteur=setTimeout(chercher,250);};
async function chercher(){
 const q=document.getElementById('q').value.trim();
 let j;try{j=await api('/calendrier/api/caisse/chercher?q='+encodeURIComponent(q));}catch(e){return;}
 document.getElementById('app').style.display='block';
 document.getElementById('resume').textContent=(q?j.lots.length+' résultat(s) · ':'')+j.a_remettre+' lot(s) encore à remettre sur '+j.total;
 document.getElementById('liste').innerHTML=j.lots.length?j.lots.map(carte).join(''):'<p class="info">Aucun gagnant trouvé avec « '+esc(q)+' ».</p>';
 document.querySelectorAll('[data-remis]').forEach(b=>b.onclick=()=>remis(+b.dataset.remis,false));
 document.querySelectorAll('[data-annul]').forEach(b=>b.onclick=()=>{if(confirm('Annuler la remise de ce lot ?'))remis(+b.dataset.annul,true);});
}
function carte(l){
 const rem=l.remise?`<div class="rem ${l.perime?'perime':''}">🏷️ Remise de ${l.remise} % à appliquer sur le ticket de caisse${l.perime?' — ⚠️ valable jusqu\'au '+esc(l.valide_jusqu)+' (dépassé)':' · valable jusqu\'au '+esc(l.valide_jusqu)}</div>`:'';
 return `<div class="lot ${l.remis?'ok':''}"><div class="nom">${esc(l.nom)}</div><div class="ct">📞 ${esc(l.contact)} · gagné le ${l.jour} décembre</div>
  <div class="quoi">🎁 ${esc(l.lot)}</div>${rem}
  ${l.remis?`<p class="info">✅ Remis le ${esc(l.remis_le||'')}${l.remis_par?' par '+esc(l.remis_par):''}</p><button class="gris" data-annul="${l.jour}">Annuler (erreur)</button>`
           :`<button data-remis="${l.jour}">✅ ${l.remise?'Remise appliquée en caisse':'Lot remis au client'}</button>`}</div>`;
}
async function remis(jour,annuler){try{await api('/calendrier/api/caisse/remis',{method:'POST',body:JSON.stringify({jour,annuler})});}catch(e){return;}chercher();}
chercher();
</script></body></html>"""
