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
Rien ne change à l'œil. Si quoi que ce soit ne colle pas (mise en page différente d'une page
à l'autre, cas inconnu, erreur), le PDF part TEL QUEL : ce traitement ne peut jamais bloquer
une fabrication.

Interrupteur : variable Railway MANAPRINT_FLUIDE=0 pour le couper.
"""
import io
import os
import math
import zlib

DPI = 200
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
    doc = pdfium.PdfDocument(pdf_tmp_bytes)
    try:
        page = doc[0]
        bm = page.render(scale=DPI / 72.0, fill_color=(255, 255, 255, 255))
        im = bm.to_pil().convert("RGB")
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


def fluidifier(donnees, nb=True):
    """PDF (bytes) -> PDF (bytes) qui s'imprime d'une traite. En cas de doute : renvoie l'original."""
    if not actif():
        return donnees
    try:
        import pikepdf
    except Exception:
        return donnees
    try:
        pdf = pikepdf.open(io.BytesIO(donnees))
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


def envelopper(generer, nb):
    """Enveloppe une fonction de fabrication : sa sortie passe par fluidifier()."""
    def _f(*a, **k):
        r = generer(*a, **k)
        try:
            if isinstance(r, (bytes, bytearray)):
                return fluidifier(bytes(r), nb)
            if hasattr(r, "getvalue"):
                nouv = fluidifier(r.getvalue(), nb)
                b = io.BytesIO(nouv)
                b.seek(0)
                return b
        except Exception as e:
            print("[FLUIDE] ignoré :", repr(e)[:200])
        return r
    _f.__name__ = getattr(generer, "__name__", "generer")
    _f.__wrapped__ = generer
    return _f
