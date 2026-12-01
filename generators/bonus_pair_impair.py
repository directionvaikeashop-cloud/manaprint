# -*- coding: utf-8 -*-
"""MANAPRINT — P6 BONUS · P12 BONUS · P15 BONUS (30/11/2026, demande de Maeva).

« En Polynésie le panneau de P6 se joue beaucoup en impairs plus ou pairs plus :
  le client coche d'avance tous les impairs (ou tous les pairs), puis on lance
  les boules, au CARTON PLEIN d'une grille. Les organisateurs n'aiment pas
  qu'un gagnant crie BINGO dès la première boule. »

Les P6 / P12 / P15 MARATHON restent NORMAUX. Ici on fabrique leurs jumeaux
BONUS, réservés à TUKEA (personne d'autre n'y a accès, voir app.py) :
  · même dessin, même mise en page, même règle de tirage que l'original ;
  · en plus, CHAQUE grille porte au moins PARITE_MIN pairs ET PARITE_MIN
    impairs sur ses 24 numéros → même tout coché d'avance, il faut encore
    au moins PARITE_MIN boules avant un carton plein ;
  · le mot « MARATHON » imprimé devient « BONUS ».
Chaque jumeau est une COPIE INDÉPENDANTE du module d'origine (chargée à
part) : toucher au jumeau ne change jamais le P6/P12/P15 normal.
"""
import os
import random
import sys
import types

PARITE_MIN = 11          # ⭐ secret maison : au moins 11 pairs et 11 impairs par grille

_ICI = os.path.dirname(os.path.abspath(__file__))


def _copie(nom_origine, nom_copie, remplacements):
    """Charge generators/<nom_origine>.py sous un autre nom, texte retouché."""
    with open(os.path.join(_ICI, nom_origine + ".py"), encoding="utf-8") as f:
        src = f.read()
    for a, b in remplacements:
        src = src.replace(a, b)
    nom = "generators." + nom_copie
    mod = types.ModuleType(nom)
    mod.__file__ = os.path.join(_ICI, nom_copie + ".py")
    mod.__package__ = "generators"
    sys.modules[nom] = mod
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    return mod


def _nb_impairs(carte):
    return sum(1 for col in carte for v in col if v is not None and v % 2)


def _nb_cases(carte):
    return sum(1 for col in carte for v in col if v is not None)


def _equilibree(carte, mini=PARITE_MIN):
    imp, tot = _nb_impairs(carte), _nb_cases(carte)
    return min(imp, tot - imp) >= mini


# ══ P6 BONUS ══════════════════════════════════════════════════════════════
# Le P6 fabrique des COLONNES DE 3 GRILLES (règle MARATHON : chaque quinzaine
# une seule fois par colonne de grilles). On échange, dans une même colonne
# B/I/N/G/O, un pair et un impair entre deux grilles de la bande : la règle
# MARATHON et le tri croissant restent intacts.
p6 = _copie("p6_marathon", "p6_marathon_bonus", [
    ('"P6 MARATHON"', '"P6 BONUS"'),
])


def _equilibrer_bande(cartes, ranges, mini=PARITE_MIN):
    n = len(cartes)
    if n < 2:
        return
    for _essai in range(4000):
        hors = []
        for gi, ca in enumerate(cartes):
            imp, tot = _nb_impairs(ca), _nb_cases(ca)
            if imp < mini:
                hors.append((gi, +1))
            elif tot - imp < mini:
                hors.append((gi, -1))
        if not hors:
            return
        gi, sens = random.choice(hors)
        autres = [g for g in range(n) if g != gi]
        random.shuffle(autres)
        cols = list(range(len(ranges)))
        random.shuffle(cols)
        fait = False
        for gj in autres:
            for ci in cols:
                a, b = cartes[gi][ci], cartes[gj][ci]
                donne = [v for v in a if v is not None and (v % 2 == 0) == (sens > 0)]
                recoit = [v for v in b if v is not None and (v % 2 == 1) == (sens > 0)]
                if not donne or not recoit:
                    continue
                imp_j = _nb_impairs(cartes[gj]) + (-1 if sens > 0 else 1)
                if imp_j < mini or _nb_cases(cartes[gj]) - imp_j < mini:
                    continue
                x, y = random.choice(donne), random.choice(recoit)
                for ca, ancien, nouveau in ((cartes[gi], x, y), (cartes[gj], y, x)):
                    centre = None in ca[ci]
                    col = sorted([v for v in ca[ci] if v is not None and v != ancien] + [nouveau])
                    if centre:
                        col = col[:2] + [None] + col[2:]
                    ca[ci] = col
                fait = True
                break
            if fait:
                break


_p6_bande_origine = p6._gen_bande


def _p6_gen_bande(n_grilles=3):
    for _ in range(200):
        cartes = _p6_bande_origine(n_grilles)
        _equilibrer_bande(cartes, p6.RANGES)
        if all(_equilibree(c) for c in cartes):
            return cartes
    return cartes


p6._gen_bande = _p6_gen_bande


# ══ P12 BONUS · P15 BONUS ═════════════════════════════════════════════════
# Grilles indépendantes : on retire la grille tant qu'elle n'a pas ses pairs
# et ses impairs (2 essais en moyenne).
def _avec_parite(gen_origine):
    def _gen_carte(rng):
        cols = gen_origine(rng)
        for _ in range(500):
            if _equilibree(cols):
                return cols
            cols = gen_origine(rng)
        return cols
    return _gen_carte


p12 = _copie("p12_marathon", "p12_marathon_bonus", [
    ('["MARA", "THON"]', '["BONUS"]'),
])
p12._gen_carte = _avec_parite(p12._gen_carte)

p15 = _copie("p15_marathon", "p15_marathon_bonus", [])
p15._gen_carte = _avec_parite(p15._gen_carte)

generer_pdf_p6 = p6.generer_pdf
generer_pdf_p12 = p12.generer_pdf
generer_pdf_p15 = p15.generer_pdf
