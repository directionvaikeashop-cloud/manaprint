# -*- coding: utf-8 -*-
"""MANAPRINT — IMPRESSION FLUIDE (30/11/2026, demande de Maeva).

« Au moment de lancer les impressions sur la Konica, ça bloque » : sur les nouveaux jeux,
chaque carton est un dessin de centaines de courbes + des masques, que le copieur recalcule
12 à 20 fois par feuille et 500 fois de suite ; certains jeux ont aussi des images avec
transparence ou des images trop lourdes.

Chaque PDF fabriqué par MANAPRINT passe désormais par ici, une seule fois, à la sortie :
  1. le DÉCOR de la feuille (tous les dessins posés sur les cartons) devient UNE image de fond,
     la même pour toutes les pages (200 dpi) ; les CHIFFRES, séries et numéros de page restent
     du vrai texte, nets ;
  2. les images posées directement sur la page sont ramenées à 200 dpi et, si ce sont des
     fonds de page avec transparence, posées sur fond blanc (plus de calcul de transparence).
  3. (30/11) les CHIFFRES de jeu sont écrits en NOIR franc, comme TUKEA, sur tous les jeux, en N&B comme
     en couleur ; grilles et dessins gardent leur gris / leur couleur.
  4. (30/11) le numéro de page posé au ras du bord est remis juste au-dessus de la grille (sinon la Konica ne
     l'imprime pas), et les textes de la marge du haut (nom de personnalisation, en-tête) descendent au même
     niveau, juste au-dessus de la grille.
Rien d'autre ne change à l'œil. Si quoi que ce soit ne colle pas (mise en page différente d'une page
à l'autre, cas inconnu, erreur), le PDF part TEL QUEL : ce traitement ne peut jamais bloquer
une fabrication.

Interrupteur : variable Railway MANAPRINT_FLUIDE=0 pour le couper.
"""
import io
import os
import math
import zlib

DPI = 200
import threading as _threading
# pdfium ne supporte pas deux fils à la fois : TOUT rendu pdfium du serveur passe par ce verrou
VERROU_PDFIUM = _threading.RLock()
_ETAT = {"q", "Q", "cm", "rg", "RG", "g", "G", "k", "K", "cs", "CS", "sc", "scn", "SC", "SCN", "gs",
         "w", "J", "j", "M", "d", "ri", "i"}
_PEINTURE = {"f", "F", "f*", "B", "B*", "b", "b*", "S", "s", "sh", "BI"}


def actif():
    return os.environ.get("MANAPRINT_FLUIDE", "1") != "0"


def _mul(a, b):
    return [a[0]*b[0]+a[1]*b[2], a[0]*b[1]+a[1]*b[3], a[2]*b[0]+a[3]*b[2], a[2]*b[1]+a[3]*b[3],
            a[4]*b[0]+a[5]*b[2]+b[4], a[4]*b[1]+a[5]*b[3]+b[5]]


def _rendre(pikepdf, pdf_tmp_bytes, nb):
    """Rend la 1re page d'un PDF en image (pypdfium2, déjà présent sur le serveur)."""
    import pypdfium2 as pdfium
    from PIL import Image
    with VERROU_PDFIUM:
        doc = pdfium.PdfDocument(pdf_tmp_bytes)
        try:
            page = doc[0]
            bm = page.render(scale=DPI / 72.0, fill_color=(255, 255, 255, 255))
            im = bm.to_pil().convert("RGB")
            bm.close()
            page.close()
        finally:
            doc.close()
    return _gris_si_possible(im)


def _gris_si_possible(im):
    """Garde la couleur si le dessin est en couleur (le drapeau couleur du jeu ne suffit pas :
    la couleur peut être choisie au moment de la commande)."""
    from PIL import ImageChops
    im = im.convert("RGB")
    r, g, b = im.split()
    ecart = max(ImageChops.difference(r, g).getextrema()[1], ImageChops.difference(g, b).getextrema()[1])
    return im.convert("L") if ecart <= 6 else im


def _image_xobject(pikepdf, pdf, im, nb):
    from pikepdf import Name
    st = pikepdf.Stream(pdf, zlib.compress(im.tobytes(), 9))
    st.Type = Name.XObject
    st.Subtype = Name.Image
    st.Width, st.Height = im.width, im.height
    st.ColorSpace = Name.DeviceGray if im.mode == "L" else Name.DeviceRGB
    st.BitsPerComponent = 8
    st.Filter = Name.FlateDecode
    return pdf.make_indirect(st)


SEUIL_LOURD = 120000     # octets de dessin dans le décor d'une page


def _decor_lourd(pikepdf, page):
    """Vrai si le décor contient des images/masques ou beaucoup de tracés (ce qui ralentit la Konica)."""
    vus, poids = set(), [0, False]

    def visite(res):
        xo = res.get("/XObject", {}) if res is not None else {}
        for k in list(xo.keys()):
            x = xo[k]
            if x.objgen in vus:
                continue
            vus.add(x.objgen)
            if x.get("/Subtype") == "/Image":
                poids[1] = True
            elif x.get("/Subtype") == "/Form":
                try:
                    poids[0] += len(x.read_bytes())
                except Exception:
                    pass
                visite(x.get("/Resources"))
    visite(page.Resources)
    return poids[1] or poids[0] > SEUIL_LOURD


def _aplatir_decor(pikepdf, pdf, nb):
    """Le décor (formes posées sur la page) -> une image de fond partagée. Renvoie True si fait."""
    pages = list(pdf.pages)
    if not pages:
        return False

    def decoupe(page):
        ops = pikepdf.parse_content_stream(page)
        xo = page.Resources.get("/XObject", {})
        deco, reste, sig = [], [], 0
        avant_forme = True
        for operands, op in ops:
            o = str(op)
            if o == "Do" and operands and operands[0] in xo and xo[operands[0]].get("/Subtype") == "/Form":
                deco.append((operands, op))
                sig += 1
                avant_forme = False
                continue
            if avant_forme and o in _PEINTURE:
                return None                     # quelque chose est peint SOUS le décor : on ne touche pas
            if o in _ETAT:                      # q/Q/cm + couleur courante (les dessins prennent la couleur posée avant eux)
                deco.append((operands, op))
            reste.append((operands, op))
        # on coupe le décor après sa dernière forme (ce qui suit ne dessine que du texte / des traits propres à la page)
        der = max((i for i, (_o, op_) in enumerate(deco) if str(op_) == "Do"), default=-1)
        deco = deco[:der + 1]
        ouverts = 0
        for _o, op_ in deco:
            ouverts += 1 if str(op_) == "q" else (-1 if str(op_) == "Q" else 0)
        deco += [([], pikepdf.Operator("Q"))] * max(0, ouverts)
        return deco, reste, sig

    r0 = decoupe(pages[0])
    if not r0 or r0[2] == 0:
        return False
    if not _decor_lourd(pikepdf, pages[0]):
        return False
    deco0 = pikepdf.unparse_content_stream(r0[0])
    res0 = pages[0].Resources
    coupes = [r0]
    for p in pages[1:]:
        r = decoupe(p)
        if not r or pikepdf.unparse_content_stream(r[0]) != deco0:
            return False
        coupes.append(r)
    mb = [float(v) for v in pages[0].mediabox]
    for p in pages[1:]:
        if [float(v) for v in p.mediabox] != mb:
            return False
    W, H = mb[2] - mb[0], mb[3] - mb[1]
    # le décor seul, sur une page temporaire
    tmp = pikepdf.new()
    tmp.add_blank_page(page_size=(W, H))
    tp = tmp.pages[0]
    tp.Resources = tmp.copy_foreign(pdf.make_indirect(res0))
    tp.Contents = tmp.make_stream(("1 0 0 1 %f %f cm\n" % (-mb[0], -mb[1])).encode() + deco0)
    b = io.BytesIO()
    tmp.save(b)
    im = _rendre(pikepdf, b.getvalue(), nb)
    fond = _image_xobject(pikepdf, pdf, im, nb)
    from pikepdf import Name
    for p, (deco, reste, sig) in zip(pages, coupes):
        xo = p.Resources.get("/XObject", pikepdf.Dictionary())
        xo[Name.FondMP] = fond
        p.Resources.XObject = xo
        corps = pikepdf.unparse_content_stream(reste)
        p.Contents = pdf.make_stream(("q %f 0 0 %f %f %f cm /FondMP Do Q\n" % (W, H, mb[0], mb[1])).encode() + corps)
    return True


# ── CHIFFRES BIEN NOIRS (30/11, Maeva : « je veux que les chiffres soient bien noirs… pour tous les jeux ») ──
# Tout texte fait UNIQUEMENT de chiffres et d'au moins 8 pt est écrit en NOIR franc (comme TUKEA), quel que soit
# le gris ou la couleur choisi par le jeu ; la couleur d'avant est remise juste après (grilles et dessins
# inchangés : ils restent gris / en couleur). Petits textes (n° de série, plages, n° de page) : inchangés.
TAILLE_CHIFFRE_MIN = 8.0
_CHIFFRES = set("0123456789")


def _table_unicode(font):
    """code -> texte, d'après le ToUnicode de la police (polices TrueType intégrées)."""
    import re
    tu = font.get("/ToUnicode")
    if tu is None:
        return None
    try:
        data = tu.read_bytes().decode("latin-1")
    except Exception:
        return None
    table = {}

    def uni(h):
        try:
            return bytes.fromhex(h).decode("utf-16-be")
        except Exception:
            return ""
    for bloc in re.findall(r"beginbfchar(.*?)endbfchar", data, re.S):
        for c, u in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", bloc):
            table[int(c, 16)] = uni(u)
    for bloc in re.findall(r"beginbfrange(.*?)endbfrange", data, re.S):
        for a_, b_, u in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", bloc):
            a_, b_, u0 = int(a_, 16), int(b_, 16), int(u, 16)
            for k in range(a_, min(b_, a_ + 512) + 1):
                try:
                    table[k] = chr(u0 + k - a_)
                except Exception:
                    pass
        for a_, b_, arr in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", bloc, re.S):
            for k, u in enumerate(re.findall(r"<([0-9A-Fa-f]+)>", arr)):
                table[int(a_, 16) + k] = uni(u)
    deux = "<0000>" in data.split("begincodespacerange")[-1][:40] if "begincodespacerange" in data else False
    return (table, 2 if deux else 1)


def _decoder(info, octets):
    if info is None:
        return octets.decode("latin-1", "replace")
    table, larg = info
    if larg == 2:
        return "".join(table.get(int.from_bytes(octets[i:i + 2], "big"), "?") for i in range(0, len(octets) - 1, 2))
    return "".join(table.get(b, "?") for b in octets)


def _luminance(op, vals):
    try:
        v = [float(x) for x in vals]
    except Exception:
        return None
    if op in ("g", "G") and len(v) == 1:
        return v[0]
    if op in ("rg", "RG") and len(v) == 3:
        return 0.30 * v[0] + 0.59 * v[1] + 0.11 * v[2]
    if op in ("k", "K") and len(v) == 4:
        return (1 - min(1, v[0] + v[3])) * 0.30 + (1 - min(1, v[1] + v[3])) * 0.59 + (1 - min(1, v[2] + v[3])) * 0.11
    return None


def _chiffres_noirs_page(pikepdf, pdf, page):
    polices = page.Resources.get("/Font", {}) if page.get("/Resources") is not None else {}
    infos = {}
    ops = pikepdf.parse_content_stream(page)
    out = []
    ctm, pile = [1, 0, 0, 1, 0, 0], []
    tm = [1, 0, 0, 1, 0, 0]
    fill = (None, [])                      # dernier opérateur de couleur de remplissage
    stroke = (None, [])
    police, taille = None, 0.0
    change = False
    O = pikepdf.Operator
    for operands, op in ops:
        o = str(op)
        if o == "q":
            pile.append((list(ctm), fill, stroke))
        elif o == "Q":
            if pile:
                ctm, fill, stroke = pile.pop()
        elif o == "cm":
            try:
                ctm = _mul([float(v) for v in operands], ctm)
            except Exception:
                pass
        elif o in ("g", "rg", "k", "sc", "scn", "cs"):
            fill = (o, list(operands))
        elif o in ("G", "RG", "K", "SC", "SCN", "CS"):
            stroke = (o, list(operands))
        elif o == "BT":
            tm = [1, 0, 0, 1, 0, 0]
        elif o == "Tm":
            try:
                tm = [float(v) for v in operands]
            except Exception:
                pass
        elif o == "Tf":
            try:
                police, taille = operands[0], float(operands[1])
            except Exception:
                pass
        elif o in ("Tj", "TJ", "'", '"') and police is not None and fill[0] in ("g", "rg", "k", None):
            m = _mul(tm, ctm)
            eff = abs(taille) * math.hypot(m[2], m[3])
            lum = _luminance(fill[0], fill[1]) if fill[0] else 0.0
            if eff >= TAILLE_CHIFFRE_MIN and lum is not None and 0.004 < lum < 0.85:
                if police not in infos:
                    f = polices.get(police) if hasattr(polices, "get") else None
                    infos[police] = _table_unicode(f) if f is not None else None
                arg = operands[-1]
                if o == "TJ":
                    txt = "".join(_decoder(infos[police], bytes(x)) for x in arg if isinstance(x, pikepdf.String))
                else:
                    txt = _decoder(infos[police], bytes(arg))
                t = txt.replace(" ", "")
                if t and set(t) <= _CHIFFRES:
                    out.append(([0], O("g")))
                    out.append(([0], O("G")))
                    out.append((operands, op))
                    out.append((fill[1], O(fill[0])))
                    if stroke[0]:
                        out.append((stroke[1], O(stroke[0])))
                    change = True
                    continue
        out.append((operands, op))
    if change:
        page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
    return change


def chiffres_noirs(pikepdf, pdf):
    n = 0
    for p in pdf.pages:
        try:
            if _chiffres_noirs_page(pikepdf, pdf, p):
                n += 1
        except Exception:
            continue
    return n


# ── NUMÉRO DE PAGE PRÈS DE LA GRILLE (30/11, Maeva : « les numéros de page toujours près de la grille sinon à
#    l'impression on ne les verra pas … mets cette règle pour tous les jeux ») ──
# Le numéro de page que le jeu a posé dans la marge (au-dessus ou en dessous de la grille, souvent au ras du bord
# que la Konica ne marque pas, parfois en gris pâle) est retiré et réécrit « page N » en NOIR, JUSTE AU-DESSUS de
# la grille, aligné sur son bord droit (ou juste en dessous s'il n'y a pas la place au-dessus).
import re as _re
_RE_PAGE = _re.compile(r"^\s*(?:(?:page|p\.)\s*)?(\d{1,5})(?:\s*/\s*\d{1,5})?\s*$", _re.I)   # « P12 », « P6 » = noms de jeux, pas des pages
BORD_SUR = 12.0           # pt (~4,2 mm) : plus près du bord que ça, la Konica risque de ne pas l'imprimer


def _cadre_grille(donnees):
    """(haut, bas, droite) de la grille en pt depuis le haut / la gauche, mesurés sur la 1re page."""
    import pypdfium2 as pdfium
    from PIL import Image
    with VERROU_PDFIUM:
        doc = pdfium.PdfDocument(donnees)
        try:
            pg = doc[0]
            bm = pg.render(scale=2)
            im = bm.to_pil().convert("L").point(lambda v: 255 if v < 235 else 0)   # 235 : les traits gris clairs du cadre comptent
            bm.close()
            pg.close()
        finally:
            doc.close()
    W, H = im.size
    rows = [v / 255.0 for v in im.resize((1, H), Image.BOX).getdata()]     # part d'encre par ligne
    cols = [v / 255.0 for v in im.resize((W, 1), Image.BOX).getdata()]     # part d'encre par colonne
    lr = [i for i, v in enumerate(rows) if v > 0.3]
    lc = [i for i, v in enumerate(cols) if v > 0.2]
    if not lr or not lc:
        return None
    haut = lr[0] / 2.0
    bas = (lr[-1] + 1) / 2.0
    droite = (lc[-1] + 1) / 2.0
    return haut, bas, droite


def _titres_au_niveau(pikepdf, pdf, haut):
    """30/11 (Maeva, P6 SEPHORA : « mets SEPHORA au même niveau que la grille … et ce sera toujours ainsi ») :
    les textes posés dans la marge du HAUT (nom de personnalisation, en-tête…) descendent ensemble pour que
    la ligne la plus basse soit juste au-dessus de la grille, au niveau du « page N » (loin du bord)."""
    n = 0
    for p in pdf.pages:
        try:
            if int(p.get("/Rotate", 0)) % 360:
                continue
            mb = [float(v) for v in p.mediabox]
            polices = p.Resources.get("/Font", {}) if p.get("/Resources") is not None else {}
            infos = {}
            ops = pikepdf.parse_content_stream(p)
            ctm, pile = [1, 0, 0, 1, 0, 0], []
            tm, tlm = [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]
            fonte, taille = None, 0.0
            blocs = []                       # (indice BT, indice ET, [lignes de base depuis le haut], tout_en_marge)
            bt = None
            for i, (operands, op) in enumerate(ops):
                o = str(op)
                if o == "q":
                    pile.append(list(ctm))
                elif o == "Q":
                    if pile:
                        ctm = pile.pop()
                elif o == "cm":
                    try:
                        ctm = _mul([float(v) for v in operands], ctm)
                    except Exception:
                        pass
                elif o == "BT":
                    tm, tlm = [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]
                    bt = [i, None, [], True]
                elif o == "ET":
                    if bt is not None:
                        bt[1] = i
                        if bt[2]:
                            blocs.append(bt)
                    bt = None
                elif o == "Tm":
                    try:
                        tm = tlm = [float(v) for v in operands]
                    except Exception:
                        pass
                elif o in ("Td", "TD"):
                    try:
                        tlm = _mul([1, 0, 0, 1, float(operands[0]), float(operands[1])], tlm)
                        tm = list(tlm)
                    except Exception:
                        pass
                elif o == "Tf":
                    try:
                        fonte, taille = operands[0], float(operands[1])
                    except Exception:
                        pass
                elif o in ("Tj", "TJ", "'", '"') and bt is not None:
                    m = _mul(tm, ctm)
                    depuis_haut = mb[3] - m[5]
                    if fonte is not None:
                        if fonte not in infos:
                            f = polices.get(fonte) if hasattr(polices, "get") else None
                            infos[fonte] = _table_unicode(f) if f is not None else None
                        arg = operands[-1]
                        try:
                            if o == "TJ":
                                txt = "".join(_decoder(infos[fonte], bytes(x)) for x in arg if isinstance(x, pikepdf.String))
                            else:
                                txt = _decoder(infos[fonte], bytes(arg))
                        except Exception:
                            txt = ""
                        if _RE_PAGE.match(txt or ""):
                            bt[3] = False            # le numéro de page est traité à part
                    bt[2].append(depuis_haut)
                    if depuis_haut > haut - 0.5:
                        bt[3] = False                # ce bloc touche la grille : on ne le bouge pas
            marge = [b_ for b_ in blocs if b_[3] and b_[1] is not None]
            if not marge:
                continue
            bas_marge = max(max(b_[2]) for b_ in marge)
            delta = (haut - 3.0) - bas_marge
            if delta < 1.0:
                continue
            debuts = {b_[0] for b_ in marge}
            fins = {b_[1] for b_ in marge}
            O = pikepdf.Operator
            out = []
            for i, x in enumerate(ops):
                if i in debuts:
                    out.append(([], O("q")))
                    out.append(([1, 0, 0, 1, 0, -round(delta, 2)], O("cm")))
                out.append(x)
                if i in fins:
                    out.append(([], O("Q")))
            p.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
            n += 1
        except Exception:
            continue
    return n


def _numeros_page(pikepdf, pdf, donnees):
    pages = list(pdf.pages)
    if not pages:
        return 0
    cadre = _cadre_grille(donnees)
    if cadre is None:
        return 0
    haut, bas, droite = cadre
    try:
        _titres_au_niveau(pikepdf, pdf, haut)
    except Exception:
        pass
    from pikepdf import Name
    from reportlab.pdfbase.pdfmetrics import stringWidth
    police = pdf.make_indirect(pikepdf.Dictionary(Type=Name.Font, Subtype=Name.Type1,
                                                  BaseFont=Name("/Helvetica-Bold"), Encoding=Name.WinAnsiEncoding))
    # place du « page N » : juste au-dessus de la grille, sinon juste en dessous, en restant dans la zone imprimée
    place = None
    for TAILLE in (7.0, 6.0, 5.5):
        cap = 0.72 * TAILLE
        if haut - 2.5 - cap >= BORD_SUR:
            place = ("haut", TAILLE, haut - 2.5)            # ligne de base, en pt depuis le haut (2,5 pt d’air)
            break
    n = 0
    for p in pages:
        try:
            if int(p.get("/Rotate", 0)) % 360:
                continue
            mb = [float(v) for v in p.mediabox]
            H = mb[3] - mb[1]
            if place is None:
                for TAILLE in (7.0, 6.0, 5.5):
                    if (H - bas) - 1.0 - 0.72 * TAILLE >= BORD_SUR:
                        place = ("bas", TAILLE, bas + 1.0 + 0.72 * TAILLE)
                        break
            if place is None:                               # grille pleine page : au plus près du bord sûr
                place = ("haut", 5.5, max(haut - 0.8, BORD_SUR + 0.72 * 5.5 - 1.0))
            TAILLE = place[1]
            y_txt = mb[3] - place[2]
            polices = p.Resources.get("/Font", {}) if p.get("/Resources") is not None else {}
            infos = {}
            ops = pikepdf.parse_content_stream(p)
            ctm, pile, tm, tlm = [1, 0, 0, 1, 0, 0], [], [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]
            fonte, taille = None, 0.0
            trouves = []
            for i, (operands, op) in enumerate(ops):
                o = str(op)
                if o == "q":
                    pile.append(list(ctm))
                elif o == "Q":
                    if pile:
                        ctm = pile.pop()
                elif o == "cm":
                    try:
                        ctm = _mul([float(v) for v in operands], ctm)
                    except Exception:
                        pass
                elif o == "BT":
                    tm, tlm = [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]
                elif o == "Tm":
                    try:
                        tm = tlm = [float(v) for v in operands]
                    except Exception:
                        pass
                elif o in ("Td", "TD"):
                    try:
                        tlm = _mul([1, 0, 0, 1, float(operands[0]), float(operands[1])], tlm)
                        tm = list(tlm)
                    except Exception:
                        pass
                elif o == "Tf":
                    try:
                        fonte, taille = operands[0], float(operands[1])
                    except Exception:
                        pass
                elif o in ("Tj", "TJ") and fonte is not None:
                    m = _mul(tm, ctm)
                    y = m[5]
                    eff = abs(taille) * math.hypot(m[2], m[3])
                    if eff >= 10:
                        continue
                    depuis_haut = mb[3] - y                                  # ligne de base, en pt depuis le haut
                    au_dessus = depuis_haut <= haut + 1.5                     # dans la marge au-dessus de la grille
                    en_dessous = depuis_haut - 0.72 * eff >= bas - 1.5        # ou dans la marge en dessous
                    a_droite = m[4] >= mb[0] + droite - 1.0                # ou à droite de la grille, au bord
                    if not (au_dessus or en_dessous or a_droite):
                        continue
                    if fonte not in infos:
                        f = polices.get(fonte) if hasattr(polices, "get") else None
                        infos[fonte] = _table_unicode(f) if f is not None else None
                    arg = operands[-1]
                    if o == "TJ":
                        txt = "".join(_decoder(infos[fonte], bytes(x)) for x in arg if isinstance(x, pikepdf.String))
                    else:
                        txt = _decoder(infos[fonte], bytes(arg))
                    mo = _RE_PAGE.match(txt)
                    if mo:
                        trouves.append((i, int(mo.group(1))))
            if len(trouves) != 1:
                continue                                     # pas de numéro (ou ambigu) : on ne touche pas
            i0, num = trouves[0]
            ops = [x for k, x in enumerate(ops) if k != i0]
            texte = "page %d" % num
            x = mb[0] + droite - 2 - stringWidth(texte, "Helvetica-Bold", TAILLE)
            res = p.Resources
            fo = res.get("/Font", pikepdf.Dictionary())
            fo[Name.FPgMP] = police
            res.Font = fo
            corps = pikepdf.unparse_content_stream(ops)
            ajout = ("\nq BT /FPgMP %.2f Tf 0 g 1 0 0 1 %.2f %.2f Tm (%s) Tj ET Q\n" % (TAILLE, x, y_txt, texte)).encode()
            p.Contents = pdf.make_stream(corps + ajout)
            n += 1
        except Exception:
            continue
    return n


def _alleger_images(pikepdf, pdf, nb):
    """Images posées directement sur la page : 200 dpi max ; fond de page avec transparence -> sur blanc."""
    from pikepdf import Name, PdfImage
    from PIL import Image
    tailles = {}
    for p in list(pdf.pages)[:3]:
        mb = [float(v) for v in p.mediabox]
        aire_page = (mb[2] - mb[0]) * (mb[3] - mb[1])
        m, pile = [1, 0, 0, 1, 0, 0], []
        xo = p.Resources.get("/XObject", {})
        for operands, op in pikepdf.parse_content_stream(p):
            o = str(op)
            if o == "q":
                pile.append(list(m))
            elif o == "Q":
                if pile:
                    m = pile.pop()
            elif o == "cm":
                m = _mul([float(v) for v in operands], m)
            elif o == "Do" and operands and operands[0] in xo and xo[operands[0]].get("/Subtype") == "/Image":
                x = xo[operands[0]]
                w, h = math.hypot(m[0], m[1]), math.hypot(m[2], m[3])
                a = tailles.get(x.objgen, (x, 0, 0, False))
                tailles[x.objgen] = (x, max(a[1], w), max(a[2], h), a[3] or (w * h >= 0.85 * aire_page))
    for og, (obj, wpt, hpt, fond_page) in tailles.items():
        try:
            if obj.get("/ImageMask", False):
                continue
            W, H = int(obj.get("/Width")), int(obj.get("/Height"))
            tw, th = int(math.ceil(wpt / 72.0 * DPI)), int(math.ceil(hpt / 72.0 * DPI))
            smask = obj.get("/SMask")
            trop = W > tw * 1.15 or H > th * 1.15
            if not trop and not (smask is not None and fond_page):
                continue
            im = PdfImage(obj).as_pil_image()
            # 20/12 : un QR (image noir & blanc pur) ne se ré-échantillonne JAMAIS — il resterait illisible
            if smask is None and W <= 1200 and H <= 1200:
                try:
                    _cs = im.convert("L").getcolors(4)
                    if _cs is not None and len(_cs) <= 2:
                        continue
                except Exception:
                    pass
            if smask is not None:
                if not fond_page:
                    continue                    # transparence au milieu du dessin : on laisse
                al = PdfImage(smask).as_pil_image().convert("L")
                if al.size != im.size:
                    al = al.resize(im.size, Image.LANCZOS)
                blanc = Image.new("RGB", im.size, (255, 255, 255))
                blanc.paste(im.convert("RGB"), (0, 0), al)
                im = blanc
                del obj["/SMask"]
            im = _gris_si_possible(im)
            if trop:
                im = im.resize((min(W, tw), min(H, th)), Image.LANCZOS)
            obj.write(zlib.compress(im.tobytes(), 9), filter=Name.FlateDecode)
            obj.Width, obj.Height = im.width, im.height
            obj.ColorSpace = Name.DeviceGray if im.mode == "L" else Name.DeviceRGB
            obj.BitsPerComponent = 8
            for k in ("/DecodeParms", "/Decode", "/Interpolate"):
                if k in obj:
                    del obj[k]
        except Exception:
            continue


def fluidifier(donnees, nb=True, pages=True):
    """PDF (bytes) -> PDF (bytes) qui s'imprime d'une traite. En cas de doute : renvoie l'original."""
    if not actif():
        return donnees
    try:
        import pikepdf
    except Exception:
        return donnees
    try:
        pdf = pikepdf.open(io.BytesIO(donnees))
        try:
            chiffres_noirs(pikepdf, pdf)
        except Exception as e:
            print("[FLUIDE] chiffres noirs ignorés :", repr(e)[:200])
        if pages:
            try:
                _numeros_page(pikepdf, pdf, donnees)
            except Exception as e:
                print("[FLUIDE] numéros de page laissés :", repr(e)[:200])
        _aplatir_decor(pikepdf, pdf, nb)
        _alleger_images(pikepdf, pdf, nb)
        out = io.BytesIO()
        pdf.remove_unreferenced_resources()
        pdf.save(out, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.disable)
        res = out.getvalue()
        # garde-fou : même nombre de pages
        if len(pikepdf.open(io.BytesIO(res)).pages) != len(pdf.pages):
            return donnees
        return res
    except Exception as e:
        print("[FLUIDE] PDF laissé tel quel :", repr(e)[:200])
        return donnees


# 🔌 09/12 : qui reçoit AUTOMATIQUEMENT la version clé USB (Maeva : « je demande juste le PDF prêt à
#    imprimer »). app.py branche ici sa propre règle (la maison : gestion + boutique 2KEA PAPEETE) ;
#    variable Railway MANAPRINT_USB=0 pour couper, =tous pour tout le monde.
USB_POUR_QUI = None


def _usb_voulu(nb):
    if not nb:
        return False             # la couleur garde son PDF normal (l'image USB est en noir & blanc)
    mode = os.environ.get("MANAPRINT_USB", "maison").strip().lower()
    if mode in ("0", "non", "off"):
        return False
    if mode == "tous":
        return True
    try:
        return bool(USB_POUR_QUI and USB_POUR_QUI())
    except Exception:
        return False


def _finir(donnees, nb):
    res = fluidifier(donnees, nb)
    if _usb_voulu(nb):
        try:
            res = version_usb(res)
        except Exception as e:
            print("[USB] version normale gardée :", repr(e)[:200])
    return res


def envelopper(generer, nb):
    """Enveloppe une fonction de fabrication : sa sortie passe par fluidifier() (+ version clé USB)."""
    def _f(*a, **k):
        r = generer(*a, **k)
        try:
            if isinstance(r, (bytes, bytearray)):
                return _finir(bytes(r), nb)
            if hasattr(r, "getvalue"):
                nouv = _finir(r.getvalue(), nb)
                b = io.BytesIO(nouv)
                b.seek(0)
                return b
        except Exception as e:
            print("[FLUIDE] ignoré :", repr(e)[:200])
        return r
    _f.__name__ = getattr(generer, "__name__", "generer")
    _f.__wrapped__ = generer
    return _f


# ══ 🔌 VERSION CLÉ USB (09/12/2026 — Maeva : « des PDF ne s'impriment pas, il faut résoudre
#    définitivement ce problème ») ════════════════════════════════════════════════════════════
# Imprimés depuis une clé USB, certains PDF sont refusés par la Konica / la Sharp
# (« Échec de l'impression du document ») : c'est leur petit lecteur PDF intégré qui calle.
# Ici chaque page devient UNE image noir & blanc 300 dpi (CCITT G4), exactement le format des
# PDF que la Konica fabrique elle-même quand elle scanne : plus de polices, de formes ni de
# transparence à interpréter -> la machine l'imprime toujours. Le gris (grilles, dessins) est
# rendu par une trame fine, comme sur une photocopie. Même nombre de pages, même format.
_TRAME = None
_SEUILS = {}


def _trame(n=6):
    global _TRAME
    if _TRAME is None:
        import numpy as np
        y, x = np.mgrid[0:n, 0:n] + 0.5
        c = n / 2.0
        ordre = np.hypot(x - c, y - c).flatten().argsort().argsort().reshape(n, n)
        _TRAME = (ordre + 0.5) / (n * n)
    return _TRAME


def _encre(im_l):
    """Image PIL 'L' -> tableau booléen : True = point d'encre (gris rendu par une trame fine)."""
    import numpy as np
    a = np.asarray(im_l, dtype=np.float32) / 255.0
    h, w = a.shape
    seuil = _SEUILS.get((h, w))
    if seuil is None:
        m = _trame()
        n = m.shape[0]
        seuil = np.tile(m, (h // n + 1, w // n + 1))[:h, :w].astype(np.float32)
        _SEUILS.clear()
        _SEUILS[(h, w)] = seuil
    return a < seuil


def _page_g4(encre):
    """Tableau booléen (True = encre) -> (largeur, hauteur, octets, filtre, parametres) en 1 bit."""
    import numpy as np
    from PIL import Image
    h, w = encre.shape
    bit = Image.fromarray(~encre).convert("1", dither=Image.Dither.NONE)
    # 1) CCITT G4 en une seule bande (le plus léger)
    try:
        o = io.BytesIO()
        try:
            bit.save(o, "TIFF", compression="group4", strip_size=2 ** 40)
        except TypeError:
            bit.save(o, "TIFF", compression="group4")
        o.seek(0)
        from PIL import Image as _I
        t = _I.open(o)
        offs = t.tag_v2.get(273)
        tailles = t.tag_v2.get(279)
        if offs is not None and len(offs) == 1:
            brut = o.getvalue()[offs[0]:offs[0] + tailles[0]]
            # libtiff code les plages « blanches » = bits 0 ; Pillow écrit le noir en 0 (BlackIsZero)
            noir_1 = "true" if t.tag_v2.get(262, 1) == 1 else "false"
            return w, h, brut, "/CCITTFaxDecode", "<< /K -1 /Columns %d /Rows %d /BlackIs1 %s >>" % (w, h, noir_1)
    except Exception:
        pass
    # 2) repli : bits bruts compressés (Flate), lu par toutes les machines aussi
    brut = zlib.compress(bit.tobytes(), 9)
    return w, h, brut, "/FlateDecode", None


def _ecrire_pdf(tous):
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    positions = []
    for k, corps in enumerate(tous, start=1):
        positions.append(out.tell())
        out.write(b"%d 0 obj\n" % k + corps + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(tous) + 1))
    for p in positions:
        out.write(b"%010d 00000 n \n" % p)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(tous) + 1, xref))
    return out.getvalue()


def _obj_image(enc, masque=False):
    w, h, brut, filtre, params = _page_g4(enc)
    if masque:
        # pochoir : seuls les points d'encre sont posés (en noir), le reste laisse voir le fond
        # les points d'encre sortent en 0 (noir) -> Decode [0 1] : seuls les 0 sont peints
        dico = ("<< /Type /XObject /Subtype /Image /Width %d /Height %d /ImageMask true "
                "/BitsPerComponent 1 /Decode [0 1] /Filter %s %s/Length %d >>"
                % (w, h, filtre, ("/DecodeParms " + params + " ") if params else "", len(brut)))
    else:
        dico = ("<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray "
                "/BitsPerComponent 1 /Filter %s %s/Length %d >>"
                % (w, h, filtre, ("/DecodeParms " + params + " ") if params else "", len(brut)))
    return dico.encode("latin-1") + b"\nstream\n" + brut + b"\nendstream"


def version_usb(donnees, dpi=300, zones_nettes=None):   # 11/12 : 300 (= moitié exacte des 600 de la Konica) -> la C458 ne fait plus de pause toutes les 5 feuilles
    """PDF (bytes) -> PDF (bytes) « image » pour l'impression depuis une clé USB.
    Allégé (09/12, « c'est long le téléchargement ») : ce qui est identique sur toutes les pages
    (cadres, dessins, titres) n'est stocké qu'UNE fois ; chaque page ne garde que ses chiffres.
    ⛔ 30/12 (Maeva : « les images, les plages, je ne veux pas que ce soit flou ») : la mise en image
    en points noirs/blancs rendait dessins et petites plages flous -> COUPÉE. Le PDF garde ses vrais
    traits (déjà allégé par fluidifier, mode rapide). Pour la remettre : variable MANAPRINT_USB_IMAGE=1."""
    if os.environ.get("MANAPRINT_USB_IMAGE", "0").strip().lower() not in ("1", "oui", "on"):
        return donnees
    import numpy as np
    import pypdfium2 as pdfium

    def rendu(doc, i):
        page = doc[i]
        taille = page.get_size()
        im = page.render(scale=dpi / 72.0, grayscale=True, no_smoothtext=True,
                         no_smoothpath=True, no_smoothimage=True).to_pil().convert("L")
        page.close()
        enc = _encre(im)
        # 19/12 : les QR restent en noir et blanc francs (pas de trame) pour bien se scanner
        for (p, x0, y0, x1, y1) in (zones_nettes or ()):
            if p != i:
                continue
            s_ = dpi / 72.0; pad = (x1 - x0) * 0.06
            X0 = max(0, int((x0 - pad) * s_)); X1 = min(enc.shape[1], int((x1 + pad) * s_) + 1)
            Y0 = max(0, int((taille[1] - y1 - pad) * s_)); Y1 = min(enc.shape[0], int((taille[1] - y0 + pad) * s_) + 1)
            enc[Y0:Y1, X0:X1] = np.asarray(im, dtype=np.uint8)[Y0:Y1, X0:X1] < 128
        return taille, enc

    with VERROU_PDFIUM:
        doc = pdfium.PdfDocument(donnees)
        n = len(doc)
        # 1) le FOND commun : les points d'encre présents sur les premières pages à la fois
        commun = None
        tailles = set()
        for i in range(min(n, 8)):
            taille, enc = rendu(doc, i)
            tailles.add((round(taille[0], 1), round(taille[1], 1), enc.shape))
            commun = enc.copy() if commun is None else (commun & enc)
        partage = (n >= 3 and len(tailles) == 1 and commun is not None and commun.sum() > 0)
        objets = []
        kids = []
        num_fond = None
        if partage:
            objets.append(_obj_image(commun))
            num_fond = 3
        for i in range(n):
            (lw, lh), enc = rendu(doc, i)
            if partage and enc.shape == commun.shape:
                num_img = 3 + len(objets)
                objets.append(_obj_image(enc & ~commun, masque=True))      # ce qui est en plus (chiffres)
                blanc = commun & ~enc                                        # fond à effacer (rare)
                contenu = "q %.4f 0 0 %.4f 0 0 cm /Fd Do Q" % (lw, lh)
                res = "<< /XObject << /Fd %d 0 R /Im0 %d 0 R" % (num_fond, num_img)
                if blanc.any():
                    num_bl = 3 + len(objets)
                    objets.append(_obj_image(blanc, masque=True))
                    contenu += " q 1 g %.4f 0 0 %.4f 0 0 cm /Bl Do Q" % (lw, lh)
                    res += " /Bl %d 0 R" % num_bl
                contenu = (contenu + " q 0 g %.4f 0 0 %.4f 0 0 cm /Im0 Do Q" % (lw, lh)).encode("latin-1")
                res += " >> >>"
            else:
                num_img = 3 + len(objets)
                objets.append(_obj_image(enc))
                contenu = ("q %.4f 0 0 %.4f 0 0 cm /Im0 Do Q" % (lw, lh)).encode("latin-1")
                res = "<< /XObject << /Im0 %d 0 R >> >>" % num_img
            objets.append(b"<< /Length %d >>\nstream\n" % len(contenu) + contenu + b"\nendstream")
            num_page = 3 + len(objets)
            objets.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.4f %.4f] /Resources %s "
                           "/Contents %d 0 R >>" % (lw, lh, res, num_page - 1)).encode("latin-1"))
            kids.append(num_page)
        doc.close()
    tous = [b"<< /Type /Catalog /Pages 2 0 R >>",
            ("<< /Type /Pages /Count %d /Kids [%s] >>" % (n, " ".join("%d 0 R" % k for k in kids))).encode("latin-1")]
    return _ecrire_pdf(tous + objets)
