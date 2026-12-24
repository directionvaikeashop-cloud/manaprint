# -*- coding: utf-8 -*-
"""
MANA PRINT STUDIO — MOTEUR TUKEA (côté serveur uniquement)
==========================================================
Indépendant de l'interface : il reçoit un PROTOTYPE (le fichier JSON fabriqué
par l'atelier) et sait :
  • analyser / valider le prototype (règles, dimensions, chevauchements, lisibilité)
  • tirer les numéros de chaque feuille selon les groupes (plages, tri, partage)
  • garantir que deux feuilles d'une même production ne sont jamais identiques
  • dessiner les feuilles en PDF au millimètre (ReportLab), N&B ou couleur

Le prototype :
  {nom, format "A4"|"A3", orientation "p"|"l",
   elements: [{id, type, x, y, w, h, rot, trait, ep, fond, ...}],   (mm, origine en haut à gauche)
   groupes:  [{id, nom, plage:[min,max], tri:"lecture"|"aucun", partage:"" }],
   images:   {cle: dataURL}}
Types d'éléments : bulle, texte, rect, rond, losange, triangle, etoile, coeur,
ligne, libre (case libre), qr, image, serie (n° de série du carton).
"""
import base64
import io
import math
import random

FORMATS = {"A4": (210.0, 297.0), "A3": (297.0, 420.0)}
MM = 72.0 / 25.4          # points par mm
PT = 0.3528               # mm par point
MARGE = 5.0               # marge d'impression (mm)
MAX_CHIFFRE_PT = 30       # règle TUKEA : 30 pt maximum
FORMES = ("rect", "rond", "losange", "triangle", "etoile", "coeur", "ligne", "libre", "qr", "image", "texte", "serie")


# ─────────────────────────── lecture du prototype ───────────────────────────
def dims(p):
    w, h = FORMATS.get(p.get("format") or "A4", FORMATS["A4"])
    return (w, h) if (p.get("orientation") or "p") == "p" else (h, w)


def _f(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d


def bulles(p):
    return [e for e in p.get("elements") or [] if e.get("type") == "bulle"]


def taille_chiffre(e):
    """Taille réelle des chiffres (pt) : demandée, plafonnée à 30 pt et à ce qui tient dans la bulle."""
    return min(_f(e.get("taille"), 30), MAX_CHIFFRE_PT, _f(e.get("w"), 12.5) * 0.62 / PT)


def ordre_lecture(els):
    """Gauche → droite, haut → bas (une « ligne » = bulles dont le centre est à moins d'une demi-bulle)."""
    if not els:
        return []
    h = sorted(_f(e.get("h"), 10) for e in els)[len(els) // 2] or 10
    cy = lambda e: _f(e.get("y")) + _f(e.get("h")) / 2
    lignes, cur, y0 = [], [], None
    for e in sorted(els, key=cy):
        if y0 is None or cy(e) - y0 > h * 0.5:
            if cur:
                lignes.append(cur)
            cur, y0 = [], cy(e)
        cur.append(e)
    if cur:
        lignes.append(cur)
    return [e for l in lignes for e in sorted(l, key=lambda e: _f(e.get("x")))]


# ─────────────────────────── cartons par feuille (23/12) ───────────────────────────
#   « est-ce qu'ils peuvent décider du nombre de grilles sur une feuille A4 ? » → le partenaire
#   dessine UN carton ; le Studio le répète N fois et remplit toute la feuille (portrait ou paysage,
#   on garde ce qui donne les plus grands cartons), traits de coupe en pointillés, numéros
#   différents sur chaque carton. Le dessin n'est jamais déformé : même échelle en largeur et hauteur.
CARTONS = (1, 2, 3, 4, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24)
ECART_COUPE = 3.0           # mm entre deux cartons (le pointillé passe au milieu)
BANDE_PAGE = 4.0            # mm gardés en haut pour « page N », collé au carton du coin haut-droit


def boite(p):
    els = [e for e in p.get("elements") or [] if _f(e.get("w")) > 0 or _f(e.get("h")) > 0]
    if not els:
        return None
    x0 = min(_f(e.get("x")) for e in els)
    y0 = min(_f(e.get("y")) for e in els)
    x1 = max(_f(e.get("x")) + _f(e.get("w")) for e in els)
    y1 = max(_f(e.get("y")) + _f(e.get("h")) for e in els)
    return x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0)


def disposition(p, n):
    """Meilleure disposition (orientation, colonnes, lignes, échelle) pour n cartons."""
    b = boite(p)
    if not b:
        return None
    _, _, bw, bh = b
    base = FORMATS.get(p.get("format") or "A4", FORMATS["A4"])
    best = None
    for ori in ("p", "l"):
        W, H = base if ori == "p" else (base[1], base[0])
        uw, uh = W - 2 * MARGE, H - 2 * MARGE - BANDE_PAGE
        for cols in range(1, n + 1):
            rows = -(-n // cols)
            cw = (uw - (cols - 1) * ECART_COUPE) / cols
            ch = (uh - (rows - 1) * ECART_COUPE) / rows
            if cw <= 0 or ch <= 0:
                continue
            ech = min(cw / bw, ch / bh)
            if not best or ech > best["echelle"] + 1e-9:
                best = dict(orientation=ori, cols=cols, rows=rows, cw=cw, ch=ch, echelle=ech, W=W, H=H)
    return best


def _croise(a, b, marge=0.6):
    return not (a[0] + a[2] + marge <= b[0] or b[0] + b[2] + marge <= a[0] or
                a[1] + a[3] + marge <= b[1] or b[1] + b[3] + marge <= a[1])


def _fonds(p):
    """Images (maquettes) du prototype, réduites, pour savoir où il y a du blanc."""
    out = []
    for e in p.get("elements") or []:
        if e.get("type") == "image" and (p.get("images") or {}).get(e.get("img")):
            try:
                from PIL import Image
                d = p["images"][e["img"]]
                im = Image.open(io.BytesIO(base64.b64decode(d.split(",", 1)[1]))).convert("L")
                im.thumbnail((600, 600))
                out.append(((_f(e["x"]), _f(e["y"]), _f(e["w"]), _f(e["h"])), im))
            except Exception:
                pass
    return out


def _blanc(fonds, cand, seuil=0.004):
    for (r, im) in fonds:
        if not _croise(cand, r, 0):
            continue
        sx, sy = im.width / max(r[2], 0.1), im.height / max(r[3], 0.1)
        box = (int((cand[0] - 1 - r[0]) * sx), int((cand[1] - 1 - r[1]) * sy),
               int((cand[0] + cand[2] + 1 - r[0]) * sx), int((cand[1] + cand[3] + 1 - r[1]) * sy))
        box = (max(0, box[0]), max(0, box[1]), min(im.width, box[2]), min(im.height, box[3]))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        px = list(im.crop(box).getdata())
        if sum(1 for v in px if v < 225) > len(px) * seuil:
            return False
    return True


def taille_perso(lot):
    x0 = min(_f(e["x"]) for e in lot)
    x1 = max(_f(e["x"]) + _f(e["w"]) for e in lot)
    return max(6.0, min(11.0, (x1 - x0) * 0.09 / PT))


def place_perso(p):
    """Le nom de personnalisation se met juste au-dessus de la grille ; si le dessin (maquette,
    lettres B I N G O…) est déjà là, on monte jusqu'au premier blanc — jamais sur le décor."""
    perso = str(p.get("_perso") or "")
    bl = bulles(p)
    if not perso or not bl:
        return p
    x0 = min(_f(e["x"]) for e in bl)
    y0 = min(_f(e["y"]) for e in bl)
    tp = taille_perso(bl)
    th, tw = tp * PT * 1.05, len(perso) * tp * PT * 0.62
    fonds = _fonds(p)
    obst = [(_f(e.get("x")), _f(e.get("y")), _f(e.get("w")), _f(e.get("h"))) for e in p.get("elements") or []
            if e.get("type") in ("texte", "serie", "qr", "bulle", "libre")]
    dy = 1.2
    while dy < 25:
        cand = (x0, y0 - dy - th, tw, th)
        if cand[1] > MARGE and not any(_croise(cand, o, 0.3) for o in obst) and _blanc(fonds, cand, 0.01):
            return dict(p, _perso_dy=dy)
        dy += 0.5
    return dict(p, _perso_dy=1.2)


def qr_auto(p, taille=20.0):
    """19-20/12 : « on remet nos QR CODE », un QR par grille, 2 cm × 2 cm, sans toucher la grille.
    Si le prototype n'a pas d'emplacement QR : on le pose dans un blanc libre du carton ;
    s'il n'y a pas de blanc, on retire un chiffre et le QR prend sa case."""
    if any(e.get("type") == "qr" for e in p.get("elements") or []):
        return p, ""
    b = boite(p)
    if not b:
        return p, ""
    x0, y0, bw, bh = b
    obst = []
    for e in p.get("elements") or []:
        r = (_f(e.get("x")), _f(e.get("y")), _f(e.get("w")), _f(e.get("h")))
        grand = r[2] * r[3] > 0.3 * bw * bh                  # cadre / maquette de fond : on peut poser dessus
        if e.get("type") in ("bulle", "texte", "serie", "libre") or not grand:
            obst.append(r)
    W, H = dims(p)
    fonds = _fonds(p)

    def blanc(cand):
        return _blanc(fonds, cand)

    for t in (taille, 17.0, 14.0):
        y = y0 + 2.5
        while y + t <= min(y0 + bh, H - MARGE) - 2.5:
            x = min(x0 + bw, W - MARGE) - t - 2.5
            while x >= max(x0 + 2.5, MARGE):
                cand = (x, y, t, t)
                if not any(_croise(cand, o) for o in obst) and blanc(cand):
                    q = dict(p)
                    q["elements"] = list(p["elements"]) + [{"id": "qr_auto", "type": "qr", "x": x, "y": y, "w": t, "h": t}]
                    return q, "QR posé dans un blanc du carton (%d mm)" % round(t)
                x -= 1.0
            y += 1.0
    bl = bulles(p)
    if len(bl) < 4:
        return p, ""
    mx = sum(_f(e["x"]) + _f(e["w"]) / 2 for e in bl) / len(bl)
    my = sum(_f(e["y"]) + _f(e["h"]) / 2 for e in bl) / len(bl)
    v = min(bl, key=lambda e: (_f(e["x"]) + _f(e["w"]) / 2 - mx) ** 2 + (_f(e["y"]) + _f(e["h"]) / 2 - my) ** 2)
    t = min(taille, max(_f(v["w"]), _f(v["h"])))
    cx, cy = _f(v["x"]) + _f(v["w"]) / 2, _f(v["y"]) + _f(v["h"]) / 2
    q = dict(p)
    q["elements"] = [e for e in p["elements"] if e is not v] + [{"id": "qr_auto", "type": "qr", "x": cx - t / 2, "y": cy - t / 2, "w": t, "h": t}]
    return q, "Pas de blanc libre : un chiffre (au centre de la grille) est remplacé par le QR (%d mm)" % round(t)


def deplier(p):
    """Prototype d'UN carton → prototype de la feuille complète (n cartons). n = 1 : inchangé."""
    n = int(_f(p.get("cartons"), 1))
    if n <= 1 or p.get("_deplie"):
        return p
    d = disposition(p, n)
    if not d:
        return p
    x0, y0, bw, bh = boite(p)
    k = d["echelle"]
    q = dict(p)
    q["orientation"], q["_deplie"], q["cartons"] = d["orientation"], True, n
    if p.get("_perso_dy") is not None:
        q["_perso_dy"] = _f(p["_perso_dy"]) * k
    q["elements"], q["groupes"], q["_coupes"] = [], [], []
    for i in range(n):
        col, lig = i % d["cols"], i // d["cols"]
        cx = MARGE + col * (d["cw"] + ECART_COUPE) + (d["cw"] - bw * k) / 2
        cy = MARGE + BANDE_PAGE + lig * (d["ch"] + ECART_COUPE) + (d["ch"] - bh * k) / 2
        suf = "_c%d" % (i + 1)
        for g in p.get("groupes") or []:
            g2 = dict(g)
            g2["id"] = str(g.get("id")) + suf
            if g.get("partage"):
                g2["partage"] = str(g["partage"]) + suf      # le partage reste à l'intérieur du carton
            q["groupes"].append(g2)
        for e in p.get("elements") or []:
            e2 = dict(e)
            e2["id"] = str(e.get("id")) + suf
            e2["_c"] = i + 1
            e2["x"] = cx + (_f(e.get("x")) - x0) * k
            e2["y"] = cy + (_f(e.get("y")) - y0) * k
            e2["w"], e2["h"] = _f(e.get("w")) * k, _f(e.get("h")) * k
            if e.get("ep") is not None:
                e2["ep"] = _f(e.get("ep")) * k
            if e.get("taille") is not None:
                e2["taille"] = _f(e.get("taille")) * k
            if e.get("arrondi"):
                e2["arrondi"] = _f(e.get("arrondi")) * k
            if e.get("groupe"):
                e2["groupe"] = str(e["groupe"]) + suf
            q["elements"].append(e2)
    W, H = d["W"], d["H"]
    for col in range(1, d["cols"]):                 # traits de coupe verticaux
        x = MARGE + col * (d["cw"] + ECART_COUPE) - ECART_COUPE / 2
        q["_coupes"].append((x, MARGE + BANDE_PAGE * 0.5, x, H - MARGE * 0.6))
    for lig in range(1, d["rows"]):                 # traits de coupe horizontaux
        y = MARGE + BANDE_PAGE + lig * (d["ch"] + ECART_COUPE) - ECART_COUPE / 2
        q["_coupes"].append((MARGE * 0.6, y, W - MARGE * 0.6, y))
    return q


# ─────────────────────────── validation ───────────────────────────
def valider(p):
    p = deplier(p)
    """Retourne (erreurs, avertissements) en français clair, avec la correction à faire."""
    err, avert = [], []
    W, H = dims(p)
    els = p.get("elements") or []
    gr = {g.get("id"): g for g in p.get("groupes") or []}
    bs = bulles(p)
    if not bs:
        err.append("Le prototype n'a aucune bulle numérotée : ajoute au moins une bulle (outil « Bulle » ou « Grille de bulles »).")
    for e in els:
        x, y, w, h = _f(e.get("x")), _f(e.get("y")), _f(e.get("w")), _f(e.get("h"))
        nom = {"bulle": "Une bulle", "texte": "Le texte « %s »" % (e.get("texte") or "")[:20]}.get(e.get("type"), "Un élément (%s)" % e.get("type"))
        if x < 0 or y < 0 or x + w > W or y + h > H:
            err.append("%s sort de la feuille (x %.1f, y %.1f mm) : ramène-le dans la page." % (nom, x, y))
        elif x < MARGE or y < MARGE or x + w > W - MARGE or y + h > H - MARGE:
            avert.append("%s est dans la marge d'impression de 5 mm (x %.1f, y %.1f) : il risque d'être coupé à l'impression." % (nom, x, y))
    for e in bs:
        if e.get("groupe") not in gr:
            err.append("Une bulle (x %.1f, y %.1f mm) n'est dans aucun groupe de numéros : choisis son groupe dans le panneau de droite." % (_f(e["x"]), _f(e["y"])))
        if taille_chiffre(e) < 14:
            avert.append("Une bulle de %.1f mm donne des chiffres de %d pt seulement : agrandis-la (12,5 mm conseillé) pour qu'ils restent lisibles." % (_f(e["w"]), taille_chiffre(e)))
    # chevauchements entre bulles
    for i in range(len(bs)):
        a = bs[i]
        for b in bs[i + 1:]:
            d = math.hypot(_f(a["x"]) + _f(a["w"]) / 2 - _f(b["x"]) - _f(b["w"]) / 2, _f(a["y"]) + _f(a["h"]) / 2 - _f(b["y"]) - _f(b["h"]) / 2)
            if d < (_f(a["w"]) + _f(b["w"])) / 2 - 0.5:
                err.append("Deux bulles se chevauchent près de x %.1f, y %.1f mm : écarte-les." % (_f(a["x"]), _f(a["y"])))
                break
    # groupes : impossibles / vides
    pools = {}
    for g in gr.values():
        n = sum(1 for e in bs if e.get("groupe") == g.get("id"))
        lo, hi = int(_f((g.get("plage") or [1, 75])[0], 1)), int(_f((g.get("plage") or [1, 75])[1], 75))
        if n == 0:
            avert.append("Le groupe « %s » n'a aucune bulle : il ne sert à rien." % g.get("nom"))
        elif n > hi - lo + 1:
            err.append("Le groupe « %s » a %d bulles pour seulement %d numéros (%d-%d) : impossible sans doublon. Agrandis la plage ou retire des bulles." % (g.get("nom"), n, hi - lo + 1, lo, hi))
        if g.get("partage"):
            pools.setdefault(g["partage"], []).append((n, lo, hi, g.get("nom")))
    for nom, lst in pools.items():
        univers = set()
        for (_, lo, hi, _) in lst:
            univers |= set(range(lo, hi + 1))
        tot = sum(n for (n, *_r) in lst)
        if tot > len(univers):
            err.append("Les groupes qui partagent « %s » demandent %d numéros différents mais n'en ont que %d : impossible." % (nom, tot, len(univers)))
    for e in els:
        if e.get("type") == "qr" and min(_f(e.get("w")), _f(e.get("h"))) < 12:
            avert.append("Le QR fait moins de 12 mm : il sera difficile à scanner (20 mm conseillé).")
    # un même message répété sur chaque carton n'apparaît qu'une fois
    return list(dict.fromkeys(err)), list(dict.fromkeys(avert))


def combinaisons(p):
    """Nombre (approché, en puissance de 10) de feuilles différentes possibles."""
    p = deplier(p)
    gr = {g.get("id"): g for g in p.get("groupes") or []}
    lg = 0.0
    for gid, g in gr.items():
        n = sum(1 for e in bulles(p) if e.get("groupe") == gid)
        lo, hi = int(_f(g["plage"][0], 1)), int(_f(g["plage"][1], 75))
        N = hi - lo + 1
        if 0 < n <= N:
            lg += (math.lgamma(N + 1) - math.lgamma(n + 1) - math.lgamma(N - n + 1)) / math.log(10)
    return lg


# ─────────────────────────── tirage des numéros ───────────────────────────
class Tirage:
    """Tire les numéros feuille après feuille ; jamais deux feuilles identiques dans une production."""

    def __init__(self, p, graine=None):
        self.p = p
        self.rng = random.Random(graine)
        self.vues = set()
        gr = [g for g in p.get("groupes") or []]
        self.par_groupe = []
        for g in gr:
            bs = [e for e in bulles(p) if e.get("groupe") == g.get("id")]
            if not bs:
                continue
            if (g.get("tri") or "lecture") == "lecture":
                bs = ordre_lecture(bs)
            lo, hi = int(_f(g["plage"][0], 1)), int(_f(g["plage"][1], 75))
            self.par_groupe.append((g, bs, lo, hi))

    def feuille(self):
        for _essai in range(200):
            res, pris = {}, {}
            for g, bs, lo, hi in self.par_groupe:
                cle = g.get("partage") or ("_" + g.get("id"))
                deja = pris.setdefault(cle, set())
                libres = [n for n in range(lo, hi + 1) if n not in deja]
                tir = self.rng.sample(libres, len(bs))
                deja.update(tir)
                if (g.get("tri") or "lecture") == "lecture":
                    tir.sort()
                for e, n in zip(bs, tir):
                    res[e["id"]] = n
            sig = tuple(sorted(res.items()))
            if sig not in self.vues:
                self.vues.add(sig)
                return res
        raise ValueError("Plus assez de feuilles différentes possibles avec ces règles")


# ─────────────────────────── dessin PDF ───────────────────────────
def _rgb(h, nb=False):
    try:
        h = (h or "#000000").strip().lstrip("#")
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h[:3])
        r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    except Exception:
        r = g = b = 0.0
    if nb:
        l = 0.299 * r + 0.587 * g + 0.114 * b
        return (l, l, l)
    return (r, g, b)


def _fonce(rgb, plafond):
    """N&B lisible (22/12) : un trait ou un écrit ne sort jamais pâle à l'impression."""
    l = rgb[0]
    if l >= 0.97:                  # blanc voulu : on le garde
        return rgb
    l = min(l, plafond)
    return (l, l, l)


def _gris_grille(rgb):
    l = rgb[0]
    if l >= 0.97:
        return rgb
    l = min(max(l, 0.30), 0.45)
    return (l, l, l)


def _points(e):
    x, y, w, h = _f(e["x"]), _f(e["y"]), _f(e["w"]), _f(e["h"])
    cx, cy, t = x + w / 2, y + h / 2, e.get("type")
    if t == "losange":
        p = [(cx, y), (x + w, cy), (cx, y + h), (x, cy)]
    elif t == "triangle":
        p = [(cx, y), (x + w, y + h), (x, y + h)]
    elif t == "etoile":
        p = []
        for i in range(10):
            a, r = -math.pi / 2 + i * math.pi / 5, (0.42 if i % 2 else 1)
            p.append((cx + math.cos(a) * r * w / 2, cy + math.sin(a) * r * h / 2))
    elif t == "coeur":
        p = []
        for i in range(64):
            tt = i / 64.0 * 2 * math.pi
            X = 16 * math.sin(tt) ** 3
            Y = 13 * math.cos(tt) - 5 * math.cos(2 * tt) - 2 * math.cos(3 * tt) - math.cos(4 * tt)
            p.append((cx + X / 17 * w / 2, cy - (Y + 2.5) / 15.5 * h / 2))
    elif t in ("rect",):
        p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    else:
        return None
    rot = _f(e.get("rot"))
    if rot:
        a = rot * math.pi / 180
        c, s = math.cos(a), math.sin(a)
        p = [(cx + (px - cx) * c - (py - cy) * s, cy + (px - cx) * s + (py - cy) * c) for px, py in p]
    return p


def _image(data_url, nb=False):
    from reportlab.lib.utils import ImageReader
    b = base64.b64decode(data_url.split(",", 1)[1])
    if nb:
        # N&B lisible (22/12) : la maquette passe en gris, et ce qui est pâle est foncé
        # (le blanc reste blanc) pour que décor et écrits ne sortent jamais délavés.
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(b))
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                fond = Image.new("RGBA", im.size, (255, 255, 255, 255))
                fond.alpha_composite(im)
                im = fond
            # pâle → gris franc ; foncé gardé : les grilles restent grises (économie d'encre) mais nettes
            g = im.convert("L").point(lambda v: 255 if v >= 248 else int(v * 0.67) if v <= 150 else int(100 + (v - 150) * 0.6))
            out = io.BytesIO()
            g.save(out, "PNG")
            b = out.getvalue()
        except Exception as ex:
            print("[STUDIO] image N&B :", repr(ex))
    return ImageReader(io.BytesIO(b))


def dessiner_feuille(c, p, numeros, page_no, series, nb=False, evenement_id=None, images=None):
    """Dessine UNE feuille sur le canvas ReportLab c (déjà à la bonne taille)."""
    W, H = dims(p)
    images = images if images is not None else {}

    def Y(v):                      # mm (haut) → points (bas)
        return (H - v) * MM

    for e in p.get("elements") or []:
        t = e.get("type")
        x, y, w, h = _f(e.get("x")), _f(e.get("y")), _f(e.get("w")), _f(e.get("h"))
        cx, cy = x + w / 2, y + h / 2
        fond = e.get("fond")
        rempli = bool(fond) and fond != "none"
        ep = max(_f(e.get("ep"), 0.4), 0.0)
        dessin = t not in ("texte", "serie", "qr", "image")
        if not nb and dessin:
            ep = ep * 2.0          # 10-11/12 : en COULEUR, traits de grille / dessin épaissis d'office (≈2×)
        tr = _rgb(e.get("trait"), nb)
        if nb and dessin:
            tr = _gris_grille(tr)  # 19/11 : en N&B les grilles restent GRISES (toner), jamais noires ni pâles
        c.setStrokeColorRGB(*tr)
        c.setLineWidth(ep * MM if ep else 0.1)
        if rempli:
            c.setFillColorRGB(*_rgb(fond, nb))
        st = 1 if ep > 0 else 0
        if t == "bulle":
            c.circle(cx * MM, Y(cy), w / 2 * MM, stroke=st, fill=1 if rempli else 0)
            n = numeros.get(e["id"])
            if n is not None:
                c.setFillColorRGB(0, 0, 0)                     # chiffres en NOIR franc (règle TUKEA)
                tp = taille_chiffre(e)
                c.setFont("Helvetica-Bold", tp)
                c.drawCentredString(cx * MM, Y(cy) - tp * 0.36, str(n))
        elif t == "rond":
            c.ellipse(x * MM, Y(y + h), (x + w) * MM, Y(y), stroke=st, fill=1 if rempli else 0)
        elif t == "rect" and not _f(e.get("rot")):
            r = _f(e.get("arrondi"))
            if r:
                c.roundRect(x * MM, Y(y + h), w * MM, h * MM, r * MM, stroke=st, fill=1 if rempli else 0)
            else:
                c.rect(x * MM, Y(y + h), w * MM, h * MM, stroke=st, fill=1 if rempli else 0)
        elif t == "libre":
            r = min(w, h) / 2
            c.roundRect(x * MM, Y(y + h), w * MM, h * MM, r * MM, stroke=st, fill=1 if rempli else 0)
            c.setFillColorRGB(*(_fonce(_rgb(e.get("trait"), nb), 0.0) if nb else _rgb(e.get("trait"), nb)))
            c.setFont("Helvetica-Bold", max(6, min(w, h) * 0.32 / PT))
            c.drawCentredString(cx * MM, Y(cy) - min(w, h) * 0.12 * MM, "LIBRE")
        elif t == "ligne":
            a = _f(e.get("rot")) * math.pi / 180
            dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
            c.line((cx - dx) * MM, Y(cy - dy), (cx + dx) * MM, Y(cy + dy))
        elif t in ("texte", "serie"):
            if t == "serie":
                txt = "N° %06d" % series.get(e["id"], 0)
                col = "#000000"
                if rempli:                 # fond blanc : recouvre le n° d'exemple dessiné sur la maquette
                    c.setFillColorRGB(*_rgb(fond, nb))
                    c.rect(x * MM, Y(y + h), w * MM, h * MM, stroke=0, fill=1)
            else:
                txt = str(e.get("texte") or "")
                col = fond if rempli else "#22093b"
            c.setFillColorRGB(*(_fonce(_rgb(col, nb), 0.0) if nb else _rgb(col, nb)))
            tp = max(4, min(_f(e.get("taille"), 12), 60))
            c.setFont("Helvetica-Bold" if (e.get("gras") or t == "serie") else "Helvetica", tp)
            rot = _f(e.get("rot"))
            c.saveState()
            c.translate(cx * MM, Y(cy))
            if rot:
                c.rotate(-rot)
            c.drawCentredString(0, -tp * 0.35, txt)
            c.restoreState()
        elif t == "image":
            d = (p.get("images") or {}).get(e.get("img"))
            if d:
                if d not in images:
                    try:
                        images[d] = _image(d, nb)
                    except Exception:
                        images[d] = None
                if images[d] is not None:
                    c.drawImage(images[d], x * MM, Y(y + h), w * MM, h * MM, mask="auto")
        elif t == "qr":
            ok = False
            if evenement_id and series:
                try:
                    from generators import securite as S
                    du_carton = [series[x["id"]] for x in p.get("elements") or []
                                 if x.get("type") == "serie" and x.get("_c") == e.get("_c") and x["id"] in series]
                    s0 = min(du_carton or list(series.values()) or [0])
                    ok = S.carton_qr_compact(c, x * MM, Y(y + h), min(w, h) * MM, evenement_id, s0)
                except Exception as ex:
                    print("[STUDIO] QR :", repr(ex))
            if not ok:
                c.setStrokeColorRGB(0.6, 0.6, 0.6)
                c.setLineWidth(0.3)
                c.rect(x * MM, Y(y + h), w * MM, h * MM)
        else:
            pts = _points(e)
            if pts:
                path = c.beginPath()
                path.moveTo(pts[0][0] * MM, Y(pts[0][1]))
                for px, py in pts[1:]:
                    path.lineTo(px * MM, Y(py))
                path.close()
                c.drawPath(path, stroke=st, fill=1 if rempli else 0)
    # 30/11 : nom de personnalisation « au même niveau que la grille », juste au-dessus d'elle,
    # sur chaque carton — « et ce sera toujours ainsi »
    perso = str(p.get("_perso") or "").strip()
    if perso:
        par = {}
        for e in p.get("elements") or []:
            if e.get("type") == "bulle":
                par.setdefault(e.get("_c", 0), []).append(e)
        for lot in par.values():
            x0 = min(_f(e["x"]) for e in lot)
            x1 = max(_f(e["x"]) + _f(e["w"]) for e in lot)
            y0 = min(_f(e["y"]) for e in lot)
            tp = taille_perso(lot)
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", tp)
            c.drawString(x0 * MM, Y(y0 - _f(p.get("_perso_dy"), 1.2)), perso[:40])
    # traits de coupe en pointillés entre les cartons
    if p.get("_coupes"):
        c.saveState()
        c.setStrokeColorRGB(0.45, 0.45, 0.45)
        c.setLineWidth(0.25 * MM)
        c.setDash(2 * MM, 1.5 * MM)
        for (xa, ya, xb, yb) in p["_coupes"]:
            c.line(xa * MM, Y(ya), xb * MM, Y(yb))
        c.restoreState()
    # n° de page en haut à droite, près du contenu (règle TUKEA)
    if page_no:
        c.setFillColorRGB(0, 0, 0)
        c.setFont("Helvetica-Bold", 9)
        # « toujours près de la grille, sinon à l'impression on ne les verra pas » : juste au-dessus
        # du coin haut-droit du contenu, jamais au ras du bord de la feuille
        els = [e for e in (p.get("elements") or []) if _f(e.get("w")) > 0]
        if els:
            haut = min(_f(e.get("y")) for e in els)
            droite = max(_f(e.get("x")) + _f(e.get("w")) for e in els)
        else:
            haut, droite = 15.0, W - 15.0
        yb = max(MARGE + 2.5, haut - 1.2)
        droite = min(max(droite, 30.0), W - MARGE - 1)
        c.drawRightString(droite * MM, Y(yb), "page %d" % page_no)


def produire(p, feuilles, nb=True, serie_debut=1, evenement_id=None, graine=None, progression=None):
    """Fabrique `feuilles` feuilles → bytes PDF. Chaque élément « serie » reçoit un n° unique."""
    from reportlab.pdfgen import canvas
    p = deplier(p)
    W, H = dims(p)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(W * MM, H * MM), pageCompression=1)
    c.setTitle("%s — MANA PRINT STUDIO" % (p.get("nom") or "Jeu"))
    tir = Tirage(p, graine)
    els_serie = ordre_lecture([e for e in p.get("elements") or [] if e.get("type") == "serie"])
    par_feuille = max(1, len(els_serie))
    images = {}
    s = serie_debut
    for i in range(feuilles):
        num = tir.feuille()
        series = {}
        for e in els_serie:
            series[e["id"]] = s
            s += 1
        if not els_serie:
            series["_"] = s
            s += 1
        dessiner_feuille(c, p, num, i + 1, series, nb=nb, evenement_id=evenement_id, images=images)
        c.showPage()
        if progression and i % 25 == 0:
            progression(i, feuilles)
    c.save()
    return buf.getvalue(), serie_debut, s - 1, par_feuille
