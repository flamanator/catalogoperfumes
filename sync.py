#!/usr/bin/env python3
"""Sincroniza el catálogo de perfumes del proveedor y genera los datos del catálogo propio.

Uso:  python3 sync.py <carpeta_salida>
Genera en la carpeta: products.json (precios ya con margen) e img-N.json (miniaturas en data URI).
Requiere: pip install pillow
"""
import base64, html, io, json, math, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

API = "https://productoschinos.com.mx/wp-json/wc/store/v1/products"
CATEGORY = 690          # "Perfumes"
MARKUP = 1.7            # tu precio = precio proveedor x 1.7
ROUND_TO = 10           # redondea hacia arriba a la siguiente decena (314 -> 320)
ONLY_IN_STOCK = True
IMG_PX = 320
IMGS_PER_FILE = 80
EXCLUIR = re.compile(r"feromon|pheromon", re.I)          # nunca publicar perfumes de feromonas
EXCLUIR_CATEGORIAS = {"bienestar sexual"}
UA = {"User-Agent": "Mozilla/5.0 (catalog-sync)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read(), r.headers
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def fetch_all():
    items, page = [], 1
    while True:
        body, hdr = get(f"{API}?category={CATEGORY}&per_page=100&page={page}&orderby=date&order=desc")
        items += json.loads(body)
        if page >= int(hdr.get("X-WP-TotalPages", 1)):
            return items
        page += 1


CODE = re.compile(r"^(?:[A-Z]{0,2}\d{2,4}(?:-\d)?(?:/[A-Z]{0,2}\d{2,4})*|\||-|–)$", re.I)


def clean_name(raw):
    name = html.unescape(raw).replace(" ", " ").strip()
    words = name.split()
    while len(words) > 2 and CODE.match(words[-1]):   # quita claves internas del proveedor al final
        words.pop()
    name = " ".join(words)
    name = re.sub(r"\bcalidad\s*1[.:]1\b", "", name, flags=re.I)
    name = re.sub(r"^(perfume|fragancia)\s+", "", name, flags=re.I).strip(" -–|")
    if sum(c.isupper() for c in name) > 0.6 * sum(c.isalpha() for c in name):
        name = re.sub(r"(\d)\s*Ml\b", r"\1 ml", name.title()).replace("Edp", "EDP").replace("’S", "’s")
    return name[:1].upper() + name[1:] if name else name


def gender(name):
    n = name.lower()
    if "unisex" in n: return "Unisex"
    if re.search(r"\b(hombre|men|man|homme|pour homme|male)\b", n): return "Hombre"
    if re.search(r"\b(mujer|women|woman|femme|girl|her|ella)\b", n): return "Mujer"
    return "Otros"


def thumb(url):
    try:
        data, _ = get(url)
        im = Image.open(io.BytesIO(data)).convert("RGB")
        im.thumbnail((IMG_PX, IMG_PX))
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=72)
        return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def main(out):
    raw = fetch_all()
    prods = []
    for p in raw:
        if p.get("type") != "simple" and not p["prices"].get("price"):
            continue
        texto = " ".join([p.get("name", ""), p.get("short_description", ""), p.get("description", "")])
        if EXCLUIR.search(texto) or any(c["name"].lower() in EXCLUIR_CATEGORIAS for c in p.get("categories", [])):
            continue
        cents = int(p["prices"]["price"] or 0)
        if cents <= 0 or (ONLY_IN_STOCK and not p.get("is_in_stock")):
            continue
        cost = cents / 10 ** p["prices"].get("currency_minor_unit", 2)
        stock_txt = (p.get("stock_availability") or {}).get("text", "")
        m = re.search(r"(\d+)", stock_txt)
        img = p["images"][0] if p.get("images") else None
        name = clean_name(p["name"])
        prods.append({
            "id": p["id"],
            "n": name,
            "g": gender(html.unescape(p["name"])),
            "p": int(math.ceil(round(cost * MARKUP, 2) / ROUND_TO) * ROUND_TO),  # precio de venta MXN
            "s": int(m.group(1)) if m else None,    # piezas disponibles (si el proveedor lo publica)
            "src": (img or {}).get("thumbnail") or (img or {}).get("src"),
        })
    with ThreadPoolExecutor(12) as ex:
        imgs = list(ex.map(lambda q: thumb(q["src"]) if q["src"] else None, prods))
    files = []
    for i, q in enumerate(prods):
        q.pop("src")
        q["f"] = i // IMGS_PER_FILE if imgs[i] else None
    for k in range(math.ceil(len(prods) / IMGS_PER_FILE)):
        chunk = {str(prods[i]["id"]): imgs[i] for i in range(k * IMGS_PER_FILE, min(len(prods), (k + 1) * IMGS_PER_FILE)) if imgs[i]}
        fn = f"img-{k}.json"
        json.dump(chunk, open(f"{out}/{fn}", "w"))
        files.append(fn)
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime())
    json.dump({"updated": stamp, "markup": MARKUP, "imgFiles": files, "products": prods},
              open(f"{out}/products.json", "w"), ensure_ascii=False)
    print(f"{len(prods)} productos (de {len(raw)}), {sum(1 for x in imgs if x)} imágenes, {len(files)} archivos de imagen")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
