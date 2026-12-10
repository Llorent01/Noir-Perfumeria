import re
import unicodedata
from flask import Blueprint, render_template, jsonify, Response, abort, request
from sqlalchemy.orm import selectinload
from app.models import PerfumeNota, Promo, TIPOS_PERFUME
from app.notas import piramide_de
from sqlalchemy import func
from app.database import db
from app.models import Perfume, Resena
from app.finanzas import ids_mas_vendidos

tienda = Blueprint("tienda", __name__)

MENSAJES_RESENA = {
    "ok": ("¡Gracias! Tu reseña ya es pública.", "ok"),
    "borrada": ("Reseña eliminada.", "ok"),
    "perfume": ("Elige un perfume válido.", "error"),
    "estrellas": ("Elige entre 1 y 5 estrellas.", "error"),
    "comentario": ("El comentario debe tener entre 10 y 500 letras.", "error"),
    "repetida": ("Ya dejaste una reseña de esto. Bórrala si quieres escribir otra.", "error"),
    "noexiste": ("Esa reseña ya no existe.", "error"),
    "token": ("No se pudo enviar el formulario. Intenta de nuevo.", "error"),
}


def url_de(perfume):
    """Dirección de la página del perfume: /perfume/3/afnan-9-pm"""
    texto = unicodedata.normalize("NFD", perfume.marca + " " + perfume.nombre)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return "/perfume/" + str(perfume.id) + "/" + texto


@tienda.route("/")
def inicio():
    # Aquí solo van las reseñas de la página; las de cada perfume salen en la página del perfume
    de_la_pagina = Resena.perfume_id.is_(None)
    ultimas = Resena.query.filter(de_la_pagina).order_by(Resena.fecha.desc()).limit(12).all()
    total = Resena.query.filter(de_la_pagina).count()
    promedio = db.session.query(func.avg(Resena.estrellas)).filter(de_la_pagina).scalar()

    mensaje, tipo = MENSAJES_RESENA.get(request.args.get("resena"), ("", "ok"))

    return render_template("tienda.html", resenas=ultimas, total_resenas=total,
                           promedio=round(float(promedio), 1) if promedio else 0,
                           mensaje_resena=mensaje, tipo_resena=tipo)


@tienda.route("/api/perfumes")
def api_perfumes():
    lista = []
    destacados = ids_mas_vendidos()
    carga = [selectinload(Perfume.tamanos), selectinload(Perfume.piramide).selectinload(PerfumeNota.nota)]
    for p in Perfume.query.options(*carga).order_by(Perfume.id).all():
        perfume = {
            "id": p.id,
            "url": url_de(p),
            "image": p.url_imagen,
            "name": p.nombre,
            "brand": p.marca,
            "gender": p.genero,
            "family": p.familia,
            "familyTag": p.familia_tag,
            "notes": p.notas,
            "pyramid": piramide_de(p),
            "type": p.tipo,
            "desc": p.descripcion,
            "bestSeller": p.id in destacados,
            "inStock": p.disponible == 1
        }
        for t in p.tamanos:
            if t.ml > 20:
                perfume["full100"] = t.precio
                if p.precio_oferta and p.precio_oferta < t.precio:
                    perfume["offer100"] = p.precio_oferta
                    perfume["offerLabel"] = p.etiqueta_oferta or "Oferta"
                perfume["fullMl"] = t.ml
            else:
                perfume["price" + str(t.ml)] = t.precio
        lista.append(perfume)
    respuesta = jsonify(lista)
    # La tienda guarda la lista 30 segundos para abrir más rápido
    respuesta.headers["Cache-Control"] = "public, max-age=0, s-maxage=30, stale-while-revalidate=120"
    return respuesta


@tienda.route("/imagen/<int:id>")
def imagen_perfume(id):
    perfume = db.session.get(Perfume, id)
    if perfume is None or not perfume.imagen_tipo or not perfume.imagen_datos:
        abort(404)
    tipos = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
    respuesta = Response(perfume.imagen_datos, mimetype=tipos.get(perfume.imagen_tipo, "application/octet-stream"))
    # La URL cambia cuando se sube otra foto, por eso se puede guardar en el navegador por mucho tiempo
    respuesta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    return respuesta


@tienda.route("/api/promos")
def api_promos():
    lista = []
    for promo in Promo.query.filter_by(activa=1).order_by(Promo.id).all():
        lista.append({
            "id": promo.id,
            "name": promo.nombre,
            "ml": promo.ml,
            "price": promo.precio,
            "rules": [{"type": r.tipo, "qty": r.cantidad} for r in promo.reglas],
        })
    respuesta = jsonify(lista)
    respuesta.headers["Cache-Control"] = "public, max-age=0, s-maxage=30, stale-while-revalidate=120"
    return respuesta


@tienda.route("/perfume/<int:id>")
@tienda.route("/perfume/<int:id>/<slug>")
def perfume(id, slug=None):
    p = Perfume.query.options(selectinload(Perfume.tamanos), selectinload(Perfume.piramide).selectinload(PerfumeNota.nota)).filter_by(id=id).first()
    if p is None:
        abort(404)

    opiniones = Resena.query.filter_by(perfume_id=p.id).order_by(Resena.fecha.desc()).all()
    total = len(opiniones)
    promedio = round(sum(r.estrellas for r in opiniones) / total, 1) if total else 0
    por_estrella = {n: sum(1 for r in opiniones if r.estrellas == n) for n in range(1, 6)}

    # Otros perfumes de la misma familia primero, y después los demás
    otros = Perfume.query.options(selectinload(Perfume.tamanos)).filter(Perfume.id != p.id).all()
    otros.sort(key=lambda x: (x.familia_tag != p.familia_tag, x.tipo != p.tipo, x.id))

    mensaje, tipo = MENSAJES_RESENA.get(request.args.get("resena"), ("", "ok"))
    return render_template("perfume.html", p=p, base="/", piramide=piramide_de(p), url_de=url_de,
                           resenas=opiniones, total_resenas=total, promedio=promedio, por_estrella=por_estrella,
                           relacionados=otros[:4], mensaje_resena=mensaje, tipo_resena=tipo, tipos=TIPOS_PERFUME)
