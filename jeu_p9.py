# -*- coding: utf-8 -*-
"""🆕 29/12/2026 — P9 MARATHON (9 grilles / A4 paysage, modèle de Maeva).

Inscrit le jeu au registre (p9_marathon_nb / p9_marathon_couleur) au premier passage,
le range parmi les jeux qui portent leur QR sur chaque grille (page /rames), et le
relie au boulier 1-75 « P6 / P12 / P15 MARATHON » du caller.
Branché par livraison.py (aucune modification d'app.py).
"""
import sys
from flask import Blueprint

bp = Blueprint("jeu_p9", __name__)
_FAIT = {"ok": False}


def _app():
    return sys.modules.get("app") or sys.modules.get("__main__")


def installer():
    if _FAIT["ok"]:
        return
    _FAIT["ok"] = True
    a = _app()
    reg = getattr(a, "REGISTRE_JEUX", None)
    if reg is None:
        return
    if "p9_marathon_nb" not in reg:
        from generators import p9_marathon as P9
        import impression_fluide as F
        modele = reg.get("p12_marathon_nb") or {}
        for suf, coul in (("_nb", False), ("_couleur", True)):
            def _gen(*ar, _c=coul, **k):
                k["couleur"] = _c
                return P9.generer_pdf(*ar, **k)
            _gen.__name__ = "generer_pdf"
            e = dict(reg.get("p12_marathon" + suf) or modele)
            e.update({"nom": "P9 Marathon · SANS IMAGE (%s)" % ("Couleur" if coul else "N&B"),
                      "cartes_par_feuille": 9, "kwarg_nb": "nb_cartes", "couleur": coul,
                      "generer": F.envelopper(_gen, not coul)})
            reg["p9_marathon" + suf] = e
    try:
        import rames as R
        R.JEUX_AVEC_QR.add("p9_marathon")
        if not getattr(R.jeu_caller_pour, "_p9", False):
            _orig = R.jeu_caller_pour

            def jeu_caller_pour(programme):
                if (programme or "").strip().lower().startswith("p9_marathon"):
                    return "p6_marathon"      # même boulier 1-75 que P6/P12/P15
                return _orig(programme)
            jeu_caller_pour._p9 = True
            R.jeu_caller_pour = jeu_caller_pour
    except Exception as e:
        print("[P9 MARATHON] rames :", repr(e))
    print("[P9 MARATHON] inscrit au registre")


@bp.before_app_request
def _au_premier_passage():
    if not _FAIT["ok"]:
        try:
            installer()
        except Exception as e:
            print("[P9 MARATHON] non branché :", repr(e))
