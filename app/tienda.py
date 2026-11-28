from flask import Blueprint, render_template, jsonify, Response, abort
from app.database import db
from app.models import Perfume

tienda = Blueprint("tienda", __name__)


@tienda.route("/")
def inicio():
    return render_template("tienda.html")


@tienda.route("/api/perfumes")
def api_perfumes():
    lista = []
    for p in Perfume.query.order_by(Perfume.id).all():
        perfume = {
            "id": p.id,
            "image": p.url_imagen,
            "name": p.nombre,
            "brand": p.marca,
            "gender": p.genero,
            "family": p.familia,
            "familyTag": p.familia_tag,
            "notes": p.notas,
            "desc": p.descripcion,
            "bestSeller": p.mas_vendido == 1,
            "inStock": p.disponible == 1
        }
        for t in p.tamanos:
            if t.ml > 20:
                perfume["full100"] = t.precio
                perfume["fullMl"] = t.ml
            else:
                perfume["price" + str(t.ml)] = t.precio
        lista.append(perfume)
    return jsonify(lista)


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
