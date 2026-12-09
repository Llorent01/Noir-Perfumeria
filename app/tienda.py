from flask import Blueprint, render_template, jsonify, Response, abort, request
from sqlalchemy.orm import selectinload
from app.models import PerfumeNota, Promo
from app.notas import piramide_de
from sqlalchemy import func
from app.database import db
from app.models import Perfume, Resena
from app.finanzas import ids_mas_vendidos

tienda = Blueprint("tienda", __name__)


@tienda.route("/")
def inicio():
    ultimas = Resena.query.order_by(Resena.fecha.desc()).limit(12).all()
    total = Resena.query.count()
    promedio = db.session.query(func.avg(Resena.estrellas)).scalar()
    perfumes = Perfume.query.order_by(Perfume.marca, Perfume.nombre).all()

    mensajes = {
        "ok": ("¡Gracias! Tu reseña ya es pública.", "ok"),
        "borrada": ("Reseña eliminada.", "ok"),
        "perfume": ("Elige un perfume válido.", "error"),
        "estrellas": ("Elige entre 1 y 5 estrellas.", "error"),
        "comentario": ("El comentario debe tener entre 10 y 500 letras.", "error"),
        "repetida": ("Ya dejaste una reseña de esto. Bórrala si quieres escribir otra.", "error"),
        "noexiste": ("Esa reseña ya no existe.", "error"),
        "token": ("No se pudo enviar el formulario. Intenta de nuevo.", "error"),
    }
    mensaje, tipo = mensajes.get(request.args.get("resena"), ("", "ok"))

    return render_template("tienda.html", resenas=ultimas, total_resenas=total,
                           promedio=round(float(promedio), 1) if promedio else 0,
                           perfumes_resenas=perfumes, mensaje_resena=mensaje, tipo_resena=tipo)


@tienda.route("/api/perfumes")
def api_perfumes():
    lista = []
    destacados = ids_mas_vendidos()
    carga = [selectinload(Perfume.tamanos), selectinload(Perfume.piramide).selectinload(PerfumeNota.nota)]
    for p in Perfume.query.options(*carga).order_by(Perfume.id).all():
        perfume = {
            "id": p.id,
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
