# -*- coding: utf-8 -*-
"""🔳 QR AUTOMATIQUE SUR CHAQUE BILLET (20/12, demandes Maeva)

Pour les jeux dont le dessin ne pose pas encore de QR, on lit chaque feuille
déjà fabriquée et, pour chaque « N° de série » trouvé, on pose le QR de
vérification DANS LE BILLET de ce N° :

  1. dans une CASE VIDE de la grille (rien ne bouge) ;
  2. sinon dans une case de la grille SANS chiffre (case barrée, décor) ;
  3. sinon — « retire un chiffre et place le QR CODE » (Maeva, 20/12) — on
     retire UN chiffre (celui dont la case/bulle est la plus grande, au plus
     près du centre du billet) et le QR prend sa place, dans sa case.

Jamais dans la marge, jamais hors du billet. Si rien ne convient, le billet
reste sans QR (compté dans « sans »).
"""
import io
import re

MM = 72 / 25.4
QR_MIN = 6.0 * MM          # en dessous, un téléphone ne lit plus de façon sûre
QR_MAX = 20.0 * MM         # 2 cm × 2 cm (demande Maeva)
MARGE = 1.2                # blanc autour du QR (zone de silence), en points
_RX_SERIE = re.compile(r"(?:N\s*[°ºo]|S[ÉE]RIE\s*:?)\s*\.?\s*(\d{3,7})", re.I)
_RX_LONG = re.compile(r"(?<![\d-])(\d{3,7})(?![\d-])")
_RX_NOMBRE = re.compile(r"(?<!\d)(\d{1,3})(?!\d)")


def _boites(tp, i0, i1):
    out = []
    for k in range(i0, i1 + 1):
        try:
            b = tp.get_charbox(k)
            if b and b[2] > b[0] and b[3] > b[1]:
                out.append(b)
        except Exception:
            pass
    if not out:
        return None
    return (min(b[0] for b in out), min(b[1] for b in out), max(b[2] for b in out), max(b[3] for b in out))


def _tous_caracteres(page):
    """Boîtes de TOUS les caractères écrits (titres, légendes…) : obstacles pour le QR."""
    out = []
    try:
        tp = page.get_textpage()
        n = tp.count_chars()
        txt = tp.get_text_range(0, n) if n else ""
        for k in range(min(n, len(txt))):
            if txt[k].isspace():
                continue
            try:
                b = tp.get_charbox(k)
            except Exception:
                continue
            if b and b[2] > b[0] and b[3] > b[1]:
                out.append(b)
        tp.close()
    except Exception:
        pass
    return out


def _textes(page):
    """(series, nombres) : series = [(serie, x, y)], nombres = [(x0, y0, x1, y1)] des gros chiffres."""
    series, nombres = [], []
    try:
        tp = page.get_textpage()
        n = tp.count_chars()
        txt = tp.get_text_range(0, n) if n else ""
        pris = []
        for m in _RX_SERIE.finditer(txt):
            b = _boites(tp, m.start(1), m.end(1) - 1)
            if b:
                series.append((int(m.group(1)), (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0))
                pris.append((m.start(1), m.end(1)))
        if not series:
            # billets qui impriment le N° sans « N° » (ex. STAR : « 000001 »)
            cand = []
            for m in _RX_LONG.finditer(txt):
                b = _boites(tp, m.start(1), m.end(1) - 1)
                if b and (b[3] - b[1]) < 9:
                    cand.append((int(m.group(1)), (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0, m.start(1), m.end(1)))
            vals = sorted(set(c[0] for c in cand))
            # le plus grand groupe de N° qui se suivent (on écarte un « 001 » isolé, etc.)
            groupes, g = [], []
            for v in vals:
                if g and v - g[-1] > 3:
                    groupes.append(g); g = []
                g.append(v)
            if g:
                groupes.append(g)
            if groupes:
                garde = set(max(groupes, key=len))
                cand = [c for c in cand if c[0] in garde]
                series = [(c[0], c[1], c[2]) for c in cand]
                pris = [(c[3], c[4]) for c in cand]
        for m in _RX_NOMBRE.finditer(txt):
            if any(a <= m.start(1) < z for a, z in pris):
                continue
            b = _boites(tp, m.start(1), m.end(1) - 1)
            if b and (b[3] - b[1]) >= 9:               # un vrai chiffre de jeu (gros)
                nombres.append(b)
        tp.close()
    except Exception:
        pass
    return series, nombres


class _Page:
    def __init__(self, page, W, H, dpi=90):
        import numpy as np
        from scipy import ndimage
        self.np = np
        self.W, self.H = W, H
        self.s = s = dpi / 72.0
        bm = page.render(scale=s, grayscale=True, no_smoothtext=True, no_smoothpath=True)
        a = np.asarray(bm.to_pil().convert("L"))
        bm.close()
        self.encre = a < 215
        self.leger = a < 245          # même les dessins gris très clairs
        self.lab, n = ndimage.label(~self.encre)
        self.bord = set(np.unique(np.concatenate([self.lab[0], self.lab[-1], self.lab[:, 0], self.lab[:, -1]])).tolist())
        self.objets = ndimage.find_objects(self.lab)

    # conversions points <-> pixels
    def px(self, x, y):
        return int(round(x * self.s)), int(round((self.H - y) * self.s))

    def pt_box(self, sl):
        s = self.s
        return (sl[1].start / s, self.H - sl[0].stop / s, sl[1].stop / s, self.H - sl[0].start / s)

    def label_autour(self, x0, y0, x1, y1, pad=3):
        """Label blanc majoritaire juste autour d'une boîte (en points)."""
        np = self.np
        X0, Y1 = self.px(x0, y0)
        X1, Y0 = self.px(x1, y1)
        h, w = self.lab.shape
        a0, a1 = max(0, Y0 - pad), min(h, Y1 + pad + 1)
        b0, b1 = max(0, X0 - pad), min(w, X1 + pad + 1)
        f = self.lab[a0:a1, b0:b1].copy()
        f[(pad):(f.shape[0] - pad), (pad):(f.shape[1] - pad)] = 0     # seulement l'anneau
        vals, nb = np.unique(f[f > 0], return_counts=True)
        if not len(vals):
            return 0
        return int(vals[np.argmax(nb)])

    def billet(self, sx, sy):
        """(label, cadre en points) de la zone blanche du billet qui porte ce N°."""
        L = self.label_autour(sx - 2, sy - 2, sx + 2, sy + 2, pad=4)
        if L and L not in self.bord:
            x0, y0, x1, y1 = self.pt_box(self.objets[L - 1])
            if (x1 - x0) >= 30 * MM and (y1 - y0) >= 20 * MM:
                return L, (x0, y0, x1, y1)
        # N° posé sur le trait du cadre ou dans un petit cartouche : on prend la
        # zone blanche de billet (grande) la plus proche qui entoure ce N°
        best = None
        for i, sl in enumerate(self.objets, start=1):
            if sl is None or i in self.bord:
                continue
            x0, y0, x1, y1 = self.pt_box(sl)
            if (x1 - x0) < 30 * MM or (y1 - y0) < 20 * MM:
                continue
            if not (x0 - 12 <= sx <= x1 + 12 and y0 - 12 <= sy <= y1 + 12):
                continue
            aire = (x1 - x0) * (y1 - y0)
            if best is None or aire < best[0]:
                best = (aire, i, (x0, y0, x1, y1))
        if best:
            return best[1], best[2]
        return 0, None

    def cases(self, cadre, fond):
        """Cases rectangulaires fermées dans le billet : [(box_pt, vide, encre_frac)]."""
        np = self.np
        out = []
        bx0, by0, bx1, by1 = cadre
        for i, sl in enumerate(self.objets, start=1):
            if sl is None or i in self.bord or i == fond:
                continue
            x0, y0, x1, y1 = self.pt_box(sl)
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            if not (bx0 <= cx <= bx1 and by0 <= cy <= by1):
                continue
            hpx, wpx = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if min(wpx, hpx) / self.s < QR_MIN + 2 * MARGE + 2 or max(wpx, hpx) > 3.2 * min(wpx, hpx):
                continue
            comp = (self.lab[sl] == i)
            if comp.sum() < 0.50 * wpx * hpx:
                continue
            bordure = np.concatenate([comp[1, 1:-1], comp[-2, 1:-1], comp[1:-1, 1], comp[1:-1, -2]])
            if bordure.size == 0 or bordure.mean() < 0.92:
                continue
            m = 3
            dedans = self.encre[sl[0].start + m:sl[0].stop - m, sl[1].start + m:sl[1].stop - m]
            if dedans.size == 0:
                continue
            out.append(((x0, y0, x1, y1), not dedans.any(), float(dedans.mean())))
        return out

    def blanc_libre(self, cadre, fond):
        """Plus grand carré tout blanc (aucun trait, même clair) DANS le billet :
        (x, y, cote) en points, ou None s'il fait moins de QR_MIN."""
        from scipy import ndimage
        np = self.np
        X0, Y1 = self.px(cadre[0], cadre[1])
        X1, Y0 = self.px(cadre[2], cadre[3])
        m = int(2 * self.s)                      # on reste à 2 pt du cadre
        if not fond or fond in self.bord:
            return None                          # billet sans cadre : on ne sait pas où il s'arrête
        # seulement un billet au cadre PLEIN (un cadre en pointillés laisse fuir le blanc)
        fs = self.objets[fond - 1]
        h, w = self.leger.shape
        a0, a1 = max(0, fs[0].start - 2), min(h - 1, fs[0].stop + 1)
        b0, b1 = max(0, fs[1].start - 2), min(w - 1, fs[1].stop + 1)
        tour = np.concatenate([self.leger[a0, b0:b1], self.leger[a1, b0:b1],
                               self.leger[a0:a1, b0], self.leger[a0:a1, b1]])
        bande = np.concatenate([self.leger[a0:a0 + 3, b0:b1].any(0), self.leger[a1 - 2:a1 + 1, b0:b1].any(0),
                                self.leger[a0:a1, b0:b0 + 3].any(1), self.leger[a0:a1, b1 - 2:b1 + 1].any(1)])
        if bande.mean() < 0.9:
            return None
        sl = (slice(max(0, Y0 + m), Y1 - m), slice(max(0, X0 + m), X1 - m))
        zone = (~self.leger[sl]) & (self.lab[sl] == fond)   # seulement l'intérieur du billet
        if zone.size == 0:
            return None
        d = ndimage.distance_transform_cdt(zone, metric="chessboard")
        k = int(d.max())
        cote_px = 2 * k - 1
        if cote_px / self.s < QR_MIN + 2 * MARGE + 1.0:
            return None
        yy, xx = np.unravel_index(int(np.argmax(d)), d.shape)
        r = k - 1
        px0 = max(0, X0 + m) + xx - r
        py0 = max(0, Y0 + m) + yy - r
        cote = min(cote_px / self.s, QR_MAX + 2 * MARGE + 1.0)
        cx = (px0 + cote_px / 2.0) / self.s
        cy = self.H - (py0 + cote_px / 2.0) / self.s
        return (cx - cote / 2.0, cy - cote / 2.0, cote)

    def dessin_sous(self, r, nb):
        """True si le carré r (x, y, cote) recouvre un trait de dessin (hors du chiffre retiré)."""
        X0, Y1 = self.px(r[0], r[1])
        X1, Y0 = self.px(r[0] + r[2], r[1] + r[2])
        zone = self.leger[max(0, Y0):Y1, max(0, X0):X1].copy()
        gx0, gy1 = self.px(nb[0], nb[1])
        gx1, gy0 = self.px(nb[2], nb[3])
        zone[max(0, gy0 - Y0 - 2):max(0, gy1 - Y0 + 3), max(0, gx0 - X0 - 2):max(0, gx1 - X0 + 3)] = False
        return bool(zone.any())

    def carre_dans(self, L, nb, strict=False):
        """Plus grand carré centré sur le chiffre nb, entièrement dans la bulle/case L
        (le chiffre lui-même compte comme de la place, puisqu'on le retire)."""
        np = self.np
        sl = self.objets[L - 1]
        X0, Y1 = self.px(nb[0], nb[1])
        X1, Y0 = self.px(nb[2], nb[3])
        masque = (~self.leger) if strict else (self.lab == L)
        masque[max(0, Y0 - 2):Y1 + 3, max(0, X0 - 2):X1 + 3] = True
        cx, cy = (X0 + X1) // 2, (Y0 + Y1) // 2
        haut = min(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)
        haut = min(haut, int((QR_MAX + 2 * MARGE + 4) * self.s))
        h, w = masque.shape
        for cote in range(haut, 4, -1):
            r = cote // 2
            a0, a1, b0, b1 = cy - r, cy - r + cote, cx - r, cx - r + cote
            if a0 < 0 or b0 < 0 or a1 > h or b1 > w:
                continue
            if masque[a0:a1, b0:b1].all():
                return (b0 / self.s, self.H - a1 / self.s, cote / self.s)
        return None


# ── Relevé des textes PENDANT la fabrication (jeux dont la page sort en image) ──
import threading as _threading
_RELEVE = _threading.local()


def _installer_releve():
    from reportlab.pdfgen import textobject as _T
    if getattr(_T.PDFTextObject.textOut, "_qr_releve", False):
        return

    def noter(t, texte, x, y):
        liste = getattr(_RELEVE, "liste", None)
        if liste is None or not texte or not texte.strip():
            return
        try:
            c = t._canvas
            taille = float(t._fontsize)
            w = c.stringWidth(texte, t._fontname, taille)
            m = getattr(c, "_currentMatrix", (1, 0, 0, 1, 0, 0))
            pts = [(m[0] * px + m[2] * py + m[4], m[1] * px + m[3] * py + m[5])
                   for px, py in ((x, y - 0.22 * taille), (x + w, y - 0.22 * taille),
                                  (x, y + 0.74 * taille), (x + w, y + 0.74 * taille))]
            liste.append((c.getPageNumber() - 1, texte,
                          (min(p[0] for p in pts), min(p[1] for p in pts),
                           max(p[0] for p in pts), max(p[1] for p in pts))))
        except Exception:
            pass

    o_out, o_line = _T.PDFTextObject.textOut, _T.PDFTextObject.textLine

    def textOut(self, text):
        noter(self, text, self._x, self._y)
        return o_out(self, text)

    def textLine(self, text=""):
        noter(self, text, self._x0, self._y0 if hasattr(self, "_y0") else self._y)
        return o_line(self, text)
    textOut._qr_releve = textLine._qr_releve = True
    _T.PDFTextObject.textOut = textOut
    _T.PDFTextObject.textLine = textLine


class releve:
    """with qr_auto.releve() as r: ... fabrication ... ; r.liste = textes dessinés."""
    def __enter__(self):
        _installer_releve()
        self.liste = []
        _RELEVE.liste = self.liste
        return self

    def __exit__(self, *a):
        _RELEVE.liste = None
        return False


def _textes_releves(liste, pi, cadre_page):
    """(series, nombres) d'une page à partir du relevé."""
    W, H = cadre_page
    series, nombres, cand = [], [], []
    for (p, t, b) in liste:
        if p != pi:
            continue
        t = t.strip()
        m = _RX_SERIE.search(t)
        if m:
            series.append((int(m.group(1)), (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0))
            continue
        if re.fullmatch(r"\d{3,7}", t) and (b[3] - b[1]) < 9:
            cand.append((int(t), (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0))
            continue
        if re.fullmatch(r"\d{1,3}", t) and (b[3] - b[1]) >= 9:
            nombres.append(b)
    if not series and cand:
        vals = sorted(set(c[0] for c in cand))
        groupes, g = [], []
        for v in vals:
            if g and v - g[-1] > 3:
                groupes.append(g); g = []
            g.append(v)
        if g:
            groupes.append(g)
        garde = set(max(groupes, key=len))
        series = [c for c in cand if c[0] in garde]
    return series, nombres


def _decoupe_sans_cadre(series, nombres, W, H):
    """{serie: cadre} pour des billets sans cadre : même pas (largeur/hauteur) entre
    les N°, et un décalage commun choisi pour que chaque billet ait autant de chiffres."""
    if not series or not nombres:
        return {}

    def pas(vals, total):
        v = sorted(set(round(x) for x in vals))
        d = [b - a for a, b in zip(v, v[1:]) if b - a > 20]
        return min(d) if d else total
    px = pas([t[1] for t in series], W)
    py = pas([t[2] for t in series], H)
    centres = [((n[0] + n[2]) / 2.0, (n[1] + n[3]) / 2.0) for n in nombres]
    best = None
    for ox in range(-int(px), 1, 4):
        for oy in range(0, int(py) + 1, 4):
            comptes = []
            for (_, sx, sy) in series:
                x0, x1 = sx + ox, sx + ox + px
                y1, y0 = sy + oy, sy + oy - py
                comptes.append(sum(1 for (cx, cy) in centres if x0 <= cx < x1 and y0 < cy <= y1))
            if min(comptes) == 0:
                continue
            note = (sum(comptes), -(max(comptes) - min(comptes)))
            if best is None or note > best[0]:
                best = (note, ox, oy)
    if not best:
        return {}
    _, ox, oy = best
    return {serie: (sx + ox, sy + oy - py, sx + ox + px, sy + oy) for (serie, sx, sy) in series}


def _plan_page(pg, W, H, retirer_chiffre=True, textes=None, premier_numero=None, par_page=None):
    """Liste des QR à poser : (qx, qy, q, serie, effacer) ; et nb de billets sans QR."""
    series, nombres = _textes(pg)
    if (not series or not nombres) and textes:
        series, nombres = textes
    P = None
    if not series and premier_numero is not None and par_page and nombres:
        # billets SANS N° imprimé : chaque billet (grand cadre blanc qui contient des
        # chiffres) reçoit son N° dans l'ordre de lecture (comme la fabrication)
        P = _Page(pg, W, H)
        billets = []
        for i, sl in enumerate(P.objets, start=1):
            if sl is None or i in P.bord:
                continue
            x0, y0, x1, y1 = P.pt_box(sl)
            if (x1 - x0) < 30 * MM or (y1 - y0) < 20 * MM:
                continue
            n = sum(1 for b in nombres if x0 <= (b[0] + b[2]) / 2 <= x1 and y0 <= (b[1] + b[3]) / 2 <= y1)
            if n >= 2:
                billets.append((x0, y0, x1, y1))
        # garder les plus petits cadres (pas un cadre qui en contient d'autres)
        billets = [b for b in billets if not any(o != b and b[0] <= o[0] and b[1] <= o[1]
                                                  and o[2] <= b[2] and o[3] <= b[3] for o in billets)]
        if len(billets) != par_page:
            return [], 0                   # on ne devine pas
        billets.sort(key=lambda b: (-round(b[3] / 20.0), b[0]))
        series = [(premier_numero + k, b[0] + 3, b[3] - 3) for k, b in enumerate(billets)]
    if not series:
        return [], 0
    vus, uniques = set(), []
    for t in series:                       # un seul QR par N° de série
        if t[0] not in vus:
            vus.add(t[0]); uniques.append(t)
    if P is None:
        P = _Page(pg, W, H)
    plan, sans = [], 0
    sans_cadre = None
    tous = None
    for (serie, sx, sy) in uniques:
        fond, cadre = P.billet(sx, sy)
        if cadre and any(o != serie and cadre[0] <= ox <= cadre[2] and cadre[1] <= oy <= cadre[3]
                         for (o, ox, oy) in uniques):
            fond, cadre = 0, None          # cadre ouvert (pointillés) : il déborde sur d'autres billets
        if not cadre:
            # billets SANS cadre (ex. CALLER) : on découpe la feuille en billets à
            # partir de la position régulière des N°
            if sans_cadre is None:
                sans_cadre = _decoupe_sans_cadre(uniques, nombres, W, H)
            cadre = sans_cadre.get(serie)
            fond = 0
        if not cadre:
            sans += 1
            continue
        bx0, by0, bx1, by1 = cadre
        bcx, bcy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
        cases = P.cases(cadre, fond)

        def a_un_nombre(c):
            x0, y0, x1, y1 = c
            return any(x0 <= (n[0] + n[2]) / 2.0 <= x1 and y0 <= (n[1] + n[3]) / 2.0 <= y1 for n in nombres)

        choix = None
        # 1) case vide
        vides = [c for c in cases if c[1]]
        if vides:
            box = max(vides, key=lambda c: (min(min(c[0][2] - c[0][0], c[0][3] - c[0][1]), QR_MAX),
                                            -abs((c[0][0] + c[0][2]) / 2 - bcx) - abs((c[0][1] + c[0][3]) / 2 - bcy)))[0]
            choix = ("case", box, None)
        # 2) case de grille sans chiffre (barrée, décor) — seulement dans une vraie grille
        if not choix:
            def semblable(a, b):
                return (abs((a[2] - a[0]) - (b[2] - b[0])) < 0.15 * (b[2] - b[0])
                        and abs((a[3] - a[1]) - (b[3] - b[1])) < 0.15 * (b[3] - b[1]))
            grille = [c for c in cases if sum(1 for d in cases if semblable(d[0], c[0])) >= 4]
            libres = [c for c in grille if not a_un_nombre(c[0])]
            if libres:
                box = min(libres, key=lambda c: (c[2], abs((c[0][0] + c[0][2]) / 2 - bcx) + abs((c[0][1] + c[0][3]) / 2 - bcy)))[0]
                choix = ("efface_case", box, None)
        # 3) on retire un chiffre : sa case / sa bulle reçoit le QR
        if not choix and retirer_chiffre:
            dans = [nb for nb in nombres
                    if bx0 <= (nb[0] + nb[2]) / 2.0 <= bx1 and by0 <= (nb[1] + nb[3]) / 2.0 <= by1]
            cands = []
            for nb in dans:
                L = P.label_autour(*nb, pad=3)
                if not L:
                    continue
                sur_fond = (L in P.bord or L == fond)
                r = P.carre_dans(L, nb, strict=True)   # jamais sur un trait, même gris clair
                if not r:
                    continue
                if sur_fond:
                    if not (bx0 <= r[0] and r[0] + r[2] <= bx1 and by0 <= r[1] and r[1] + r[2] <= by1):
                        continue       # le QR doit rester DANS le billet
                    if P.dessin_sous(r, nb):
                        continue       # jamais par-dessus un dessin, même gris clair
                cote = r[2] - 2 * MARGE - 1.0
                if cote >= QR_MIN:
                    cands.append((min(cote, QR_MAX) - (1000 if sur_fond else 0), r, nb))
            if cands:
                # même place d'un billet à l'autre : la case la plus au CENTRE des chiffres,
                # parmi celles qui donnent (presque) le plus grand QR
                gcx = sum((n[0] + n[2]) / 2.0 for n in dans) / len(dans)
                gcy = sum((n[1] + n[3]) / 2.0 for n in dans) / len(dans)
                top = max(c[0] for c in cands)
                if top < 0:            # seulement des chiffres sur le fond
                    cands = [(c[0] + 1000,) + c[1:] for c in cands]
                    top = max(c[0] for c in cands)
                else:
                    cands = [c for c in cands if c[0] >= 0]
                bons = [c for c in cands if c[0] >= 0.8 * top]
                c = min(bons, key=lambda c: abs((c[2][0] + c[2][2]) / 2.0 - gcx) + abs((c[2][1] + c[2][3]) / 2.0 - gcy))
                choix = ("efface_chiffre", c[1], c[2])
        if not choix:
            r = P.blanc_libre(cadre, fond)
            if r:
                rcx, rcy = r[0] + r[2] / 2.0, r[1] + r[2] / 2.0
                proche = min(uniques, key=lambda t: (t[1] - rcx) ** 2 + (t[2] - rcy) ** 2)
                if proche[0] == serie:     # le blanc choisi doit être plus près de SON N° que des autres
                    choix = ("blanc", r, None)
        # 5) dernier recours (20/12, Maeva : « retire un chiffre et place le QR CODE ») :
        #    on retire le chiffre qui a le plus de place autour de lui, même posé sur un dessin
        if not choix and retirer_chiffre:
            dans = [nb for nb in nombres
                    if bx0 <= (nb[0] + nb[2]) / 2.0 <= bx1 and by0 <= (nb[1] + nb[3]) / 2.0 <= by1]
            if dans:
                hmax = max(nb[3] - nb[1] for nb in dans)
                jeu = [nb for nb in dans if (nb[3] - nb[1]) >= 0.7 * hmax]   # les vrais chiffres du jeu
                if tous is None:
                    tous = _tous_caracteres(pg)
                # le QR reste dans la zone des chiffres du jeu (jamais sur le titre ni hors du billet)
                zx0 = min(n[0] for n in jeu) - 0.6 * hmax; zx1 = max(n[2] for n in jeu) + 0.6 * hmax
                zy0 = min(n[1] for n in jeu) - 0.6 * hmax; zy1 = max(n[3] for n in jeu) + 0.6 * hmax
                gcx = sum((n[0] + n[2]) / 2.0 for n in jeu) / len(jeu)
                gcy = sum((n[1] + n[3]) / 2.0 for n in jeu) / len(jeu)
                cands = []
                for nb in jeu:
                    cx, cy = (nb[0] + nb[2]) / 2.0, (nb[1] + nb[3]) / 2.0
                    h = min(cx - bx0, bx1 - cx, cy - by0, by1 - cy) - 1.5
                    h = min(h, cx - zx0, zx1 - cx, cy - zy0, zy1 - cy, 1.2 * (nb[3] - nb[1]))
                    for o in tous:                    # aucun autre texte (titre, légende) sous le QR
                        if nb[0] - 0.5 <= (o[0] + o[2]) / 2.0 <= nb[2] + 0.5 and nb[1] - 0.5 <= (o[1] + o[3]) / 2.0 <= nb[3] + 0.5:
                            continue
                        gx = max(o[0] - cx, cx - o[2]); gy = max(o[1] - cy, cy - o[3])
                        h = min(h, max(gx, gy) - 0.6)
                    for o in nombres:
                        if o is nb:
                            continue
                        gx = max(o[0] - cx, cx - o[2]); gy = max(o[1] - cy, cy - o[3])
                        h = min(h, max(gx, gy) - 0.8)
                    for (_o, ox, oy) in uniques:      # jamais sur un N° de série
                        h = min(h, max(abs(ox - cx), abs(oy - cy)) - 4.0)
                    if 2 * h < max(nb[2] - nb[0], nb[3] - nb[1]) + 1.0:
                        continue                      # le chiffre ne serait pas entièrement effacé
                    cote = min(2 * h, QR_MAX + 2 * MARGE + 1.0)
                    if cote - 2 * MARGE - 1.0 >= 8.0 * MM:      # assez grand pour être beau et lisible
                        cands.append((cote, cx, cy))
                if cands:
                    top = max(c[0] for c in cands)
                    bons = [c for c in cands if c[0] >= 0.85 * top]
                    cote, cx, cy = min(bons, key=lambda c: abs(c[1] - gcx) + abs(c[2] - gcy))
                    choix = ("force", (cx - cote / 2.0, cy - cote / 2.0, cote), None)
        if not choix:
            sans += 1
            continue
        kind, box, nb = choix
        if kind == "blanc":
            x, y, cote = box
            q = min(cote - 2 * MARGE - 1.0, QR_MAX)
            qx, qy = x + (cote - q) / 2.0, y + (cote - q) / 2.0
            efface = []
        elif kind == "force":
            x, y, cote = box
            q = min(cote - 2 * MARGE - 1.0, QR_MAX)
            qx, qy = x + (cote - q) / 2.0, y + (cote - q) / 2.0
            efface = [(x, y, x + cote, y + cote)]
        elif kind == "efface_chiffre":
            x, y, cote = box
            q = min(cote - 2 * MARGE - 1.0, QR_MAX)
            qx, qy = x + (cote - q) / 2.0, y + (cote - q) / 2.0
            efface = [(nb[0] - 1.0, nb[1] - 1.0, nb[2] + 1.0, nb[3] + 1.0)]
        else:
            x0, y0, x1, y1 = box
            q = min(min(x1 - x0, y1 - y0) - 2 * MARGE - 2.4, QR_MAX)
            qx, qy = (x0 + x1 - q) / 2.0, (y0 + y1 - q) / 2.0
            efface = [(x0 + 0.9, y0 + 0.9, x1 - 0.9, y1 - 0.9)] if kind == "efface_case" else []
        if q < QR_MIN:
            sans += 1
            continue
        # jamais deux QR qui se touchent
        if any(not (qx + q + 2 < px or px + pq + 2 < qx or qy + q + 2 < py or py + pq + 2 < qy)
               for (px, py, pq, _s, _e) in plan):
            sans += 1
            continue
        plan.append((qx, qy, q, serie, efface))
    if sans:
        # tout ou rien sur une feuille : pas de feuille où certains billets ont un QR et d'autres non
        return [], sans + len(plan)
    return plan, sans


def poser_qr_cases_vides(pdf_bytes, evenement_id, boites=None, verrou=None, retirer_chiffre=True, releve_textes=None,
                         serie_depart=None, par_page=None):
    """Renvoie (pdf_bytes, nb_qr_poses, nb_billets_sans_qr)."""
    import pypdfium2 as pdfium
    import pikepdf
    from reportlab.pdfgen import canvas
    from generators import securite as S

    plans = []
    total_sans = [0]

    def _analyse():
        d = pdfium.PdfDocument(pdf_bytes)
        for pi in range(len(d)):
            pg = d[pi]
            W, H = pg.get_size()
            try:
                tx = _textes_releves(releve_textes, pi, (W, H)) if releve_textes else None
                plan, sans = _plan_page(pg, W, H, retirer_chiffre, tx,
                                        (serie_depart + pi * par_page) if (serie_depart and par_page) else None, par_page)
            except Exception as e:
                print("[QR AUTO] page", pi + 1, repr(e))
                plan, sans = [], 0
            pg.close()
            total_sans[0] += sans
            plans.append((W, H, plan))
        d.close()

    if verrou is not None:
        with verrou:
            _analyse()
    else:
        _analyse()

    if not any(p[2] for p in plans):
        return pdf_bytes, 0, total_sans[0]

    o = io.BytesIO()
    c = canvas.Canvas(o)
    for (W, H, plan) in plans:
        c.setPageSize((W, H))
        for (qx, qy, q, serie, efface) in plan:
            c.setFillColorRGB(1, 1, 1)
            for (x0, y0, x1, y1) in efface:      # le chiffre / la marque retirés
                c.rect(x0, y0, x1 - x0, y1 - y0, stroke=0, fill=1)
            S.carton_qr_compact(c, qx, qy, q, evenement_id, serie, marge=MARGE)
        c.showPage()
    c.save()
    calque = pikepdf.open(io.BytesIO(o.getvalue()))
    doc = pikepdf.open(io.BytesIO(pdf_bytes))
    n = 0
    for pi, (W, H, plan) in enumerate(plans):
        if not plan:
            continue
        doc.pages[pi].add_overlay(calque.pages[pi])
        for (qx, qy, q, serie, efface) in plan:
            n += 1
            if boites is not None:
                boites.append((pi, qx, qy, qx + q, qy + q))
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue(), n, total_sans[0]
