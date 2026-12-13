import os
import secrets
from app.imagenes import optimizar
from app.notas import NIVELES, leer_lista, guardar_piramide, texto_de_nivel
from flask import Blueprint, render_template, request, redirect, url_for, session, abort
from sqlalchemy.exc import IntegrityError
from app.auth import admin_requerido
from app.seguridad import token_csrf, token_valido
from app.database import db
from app.models import Perfume, Tamano, Socio, TIPOS_PERFUME
from app.finanzas import ids_mas_vendidos

admin = Blueprint("admin", __name__, url_prefix="/admin")

GENEROS = ["Hombre", "Mujer", "Unisex"]
TAMANOS = [5, 10, 15, 20, 100]


def precio_valido(texto):
    return texto.isdigit() and int(texto) > 0


def tipo_de_imagen(archivo):
    # Revisa los primeros bytes del archivo para saber si es JPG, PNG o WEBP
    inicio = archivo.read(12)
    archivo.seek(0)
    if inicio[:3] == b"\xff\xd8\xff":
        return "jpg"
    if inicio[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP":
        return "webp"
    return None


def guardar_tamano(perfume, ml, texto):
    existente = None
    for t in perfume.tamanos:
        if t.ml == ml:
            existente = t

    if texto == "":
        if existente:
            perfume.tamanos.remove(existente)
    elif existente:
        existente.precio = int(texto)
    else:
        perfume.tamanos.append(Tamano(ml=ml, precio=int(texto)))


@admin.route("/perfumes/")
@admin_requerido
def panel():
    buscar = request.args.get("buscar", "").strip()
    texto = "%" + buscar + "%"

    perfumes = Perfume.query.filter(
        db.or_(Perfume.nombre.like(texto), Perfume.marca.like(texto))
    ).order_by(Perfume.id.desc()).all()

    todos = Perfume.query.all()
    destacados = ids_mas_vendidos()
    datos = {
        "total": len(todos),
        "disponibles": len([p for p in todos if p.disponible == 1]),
        "agotados": len([p for p in todos if p.disponible == 0]),
        "vendidos": len(destacados)
    }

    mensajes = {
        "eliminado": ("Perfume eliminado.", "ok"),
        "guardado": ("Perfume guardado.", "ok"),
        "conpedidos": ("No se puede eliminar: el perfume tiene ventas o compras de inventario registradas.", "error"),
        "error": ("No se pudo completar la acción.", "error")
    }
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    return render_template("admin_lista.html", perfumes=perfumes, buscar=buscar,
                           datos=datos, mensaje=mensaje, tipo=tipo, destacados=destacados, token=token_csrf())


@admin.route("/perfume/nuevo", methods=["GET", "POST"], defaults={"id": 0})
@admin.route("/perfume/<int:id>/editar", methods=["GET", "POST"])
@admin_requerido
def formulario(id=0):
    perfume = None
    if id > 0:
        perfume = db.session.get(Perfume, id)
        if perfume is None:
            abort(404)

    d = {"nombre": "", "marca": "", "genero": "Hombre", "familia": "",
         "notas": "", "descripcion": "", "imagen": "", "mas_vendido": 0, "disponible": 1,
         "socio_id": "", "ml_frasco": "100", "notas_salida": "", "notas_corazon": "", "notas_base": "",
         "precio_oferta": "", "etiqueta_oferta": "", "tipo": "arabe",
         "anio": "", "pais": "", "clima": ""}
    for ml in TAMANOS:
        d["precio" + str(ml)] = ""

    if perfume:
        for campo in ["nombre", "marca", "genero", "familia", "notas",
                      "descripcion", "imagen", "mas_vendido", "disponible", "socio_id",
                      "precio_oferta", "etiqueta_oferta", "tipo", "anio", "pais", "clima"]:
            d[campo] = getattr(perfume, campo) or ""
        for nivel in NIVELES:
            d["notas_" + nivel] = texto_de_nivel(perfume, nivel)
        for t in perfume.tamanos:
            if t.ml > 20:
                d["precio100"] = t.precio
                d["ml_frasco"] = str(t.ml)
            else:
                d["precio" + str(t.ml)] = t.precio

    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("admin.panel", msg="error"))

        for campo in ["nombre", "marca", "familia", "notas", "descripcion"]:
            d[campo] = request.form.get(campo, "").strip()
        d["genero"] = request.form.get("genero", "")
        d["tipo"] = request.form.get("tipo", "arabe")
        piramide = {}
        for nivel in NIVELES:
            d["notas_" + nivel] = request.form.get("notas_" + nivel, "").strip()
        d["mas_vendido"] = 1 if request.form.get("mas_vendido") else 0
        d["disponible"] = 1 if request.form.get("disponible") else 0
        d["socio_id"] = request.form.get("socio_id", "")
        for ml in TAMANOS:
            d["precio" + str(ml)] = request.form.get("precio" + str(ml), "").strip()
        d["ml_frasco"] = request.form.get("ml_frasco", "100").strip() or "100"
        d["precio_oferta"] = request.form.get("precio_oferta", "").strip()
        d["etiqueta_oferta"] = request.form.get("etiqueta_oferta", "").strip()
        d["anio"] = request.form.get("anio", "").strip()
        d["pais"] = request.form.get("pais", "").strip()
        d["clima"] = request.form.get("clima", "").strip()

        for nivel in NIVELES:
            piramide[nivel], mal = leer_lista(d["notas_" + nivel])
            if mal and error == "":
                error = mal

        if error != "":
            pass
        elif d["nombre"] == "" or d["marca"] == "" or d["familia"] == "":
            error = "Completa nombre, marca y familia olfativa."
        elif d["genero"] not in GENEROS:
            error = "Elige un género válido."
        elif d["tipo"] not in TIPOS_PERFUME:
            error = "Elige si el perfume es árabe o de diseñador."
        elif d["anio"] != "" and not (d["anio"].isdigit() and 1900 <= int(d["anio"]) <= 2100):
            error = "El año de lanzamiento debe ser un número entre 1900 y 2100, o quedar vacío."
        elif len(d["pais"]) > 40 or len(d["clima"]) > 60:
            error = "El país puede tener máximo 40 letras y el clima máximo 60."
        elif d["socio_id"] != "" and not (str(d["socio_id"]).isdigit() and db.session.get(Socio, int(d["socio_id"]))):
            error = "Elige un socio válido."
        elif not precio_valido(str(d["precio5"])) or not precio_valido(str(d["precio10"])):
            error = "Los precios de 5 ML y 10 ML son obligatorios y deben ser números enteros."
        else:
            for ml in [15, 20, 100]:
                valor = str(d["precio" + str(ml)])
                if valor != "" and not precio_valido(valor):
                    error = "Los precios opcionales deben ser números enteros o quedar vacíos."
            oferta = str(d["precio_oferta"])
            if error == "" and oferta != "":
                if not precio_valido(oferta):
                    error = "El precio de oferta debe ser un número entero."
                elif not precio_valido(str(d["precio100"])):
                    error = "Para poner una oferta primero escribe el precio del frasco completo."
                elif int(oferta) >= int(d["precio100"]):
                    error = "El precio de oferta debe ser menor que el precio normal del frasco."
                elif len(d["etiqueta_oferta"]) > 40:
                    error = "La etiqueta de la oferta puede tener máximo 40 letras."

        if error == "" and str(d["precio100"]) != "":
            if not d["ml_frasco"].isdigit() or not (21 <= int(d["ml_frasco"]) <= 1000):
                error = "Los ML del frasco completo deben ser un número entre 21 y 1000."

        ruta_imagen = d["imagen"]
        datos_imagen = None
        tipo_imagen = None
        archivo = request.files.get("imagen")

        if error == "":
            if archivo and archivo.filename != "":
                extension = tipo_de_imagen(archivo)
                archivo.seek(0, os.SEEK_END)
                peso = archivo.tell()
                archivo.seek(0)
                if extension is None:
                    error = "La imagen debe ser JPG, PNG o WEBP."
                elif peso > 2 * 1024 * 1024:
                    error = "La imagen pesa más de 2 MB."
                else:
                    # La foto se guarda en la base de datos, no en una carpeta, para que no se pierda
                    datos_imagen, tipo_imagen = optimizar(archivo.read(), extension)
            elif id == 0:
                error = "Selecciona una imagen para el perfume."

        if error == "":
            try:
                if perfume is None:
                    perfume = Perfume()
                    db.session.add(perfume)
                perfume.nombre = d["nombre"]
                perfume.marca = d["marca"]
                perfume.genero = d["genero"]
                perfume.tipo = d["tipo"]
                perfume.anio = int(d["anio"]) if str(d["anio"]) != "" else None
                perfume.pais = d["pais"] or None
                perfume.clima = d["clima"] or None
                perfume.familia = d["familia"]
                perfume.familia_tag = d["familia"][:40]  # la columna vieja ya no se usa; se llena igual para no cambiar la base de datos
                perfume.notas = d["notas"]
                perfume.descripcion = d["descripcion"]
                guardar_piramide(perfume, piramide)
                hay_oferta = str(d["precio_oferta"]) != ""
                perfume.precio_oferta = int(d["precio_oferta"]) if hay_oferta else None
                perfume.etiqueta_oferta = (d["etiqueta_oferta"] or None) if hay_oferta else None
                if datos_imagen is not None:
                    perfume.imagen_datos = datos_imagen
                    perfume.imagen_tipo = tipo_imagen
                    perfume.imagen = "db:" + secrets.token_hex(4)
                else:
                    perfume.imagen = ruta_imagen
                perfume.mas_vendido = d["mas_vendido"]
                perfume.disponible = d["disponible"]
                perfume.socio_id = int(d["socio_id"]) if str(d["socio_id"]).isdigit() else None
                frasco = int(d["ml_frasco"]) if str(d["ml_frasco"]).isdigit() else 100
                for t in list(perfume.tamanos):
                    if t.ml > 20 and t.ml != frasco:
                        perfume.tamanos.remove(t)
                for ml in [5, 10, 15, 20]:
                    guardar_tamano(perfume, ml, str(d["precio" + str(ml)]))
                guardar_tamano(perfume, frasco, str(d["precio100"]))
                db.session.commit()
                return redirect(url_for("admin.panel", msg="guardado"))
            except IntegrityError:
                db.session.rollback()
                error = "No se pudo guardar el perfume. Revisa los datos e intenta de nuevo."

    etiquetas = [fila[0] for fila in db.session.query(Perfume.familia).distinct().order_by(Perfume.familia)]
    return render_template("admin_formulario.html", d=d, id=id, error=error, socios=Socio.query.order_by(Socio.nombre).all(),
                           imagen_url=perfume.url_imagen if perfume else "",
                           generos=GENEROS, tipos=TIPOS_PERFUME, etiquetas=etiquetas, token=token_csrf())


@admin.route("/perfume/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("admin.panel", msg="error"))

    perfume = db.session.get(Perfume, id)
    if perfume is None:
        return redirect(url_for("admin.panel", msg="error"))

    try:
        db.session.delete(perfume)
        db.session.commit()
        return redirect(url_for("admin.panel", msg="eliminado"))
    except IntegrityError:
        db.session.rollback()
        return redirect(url_for("admin.panel", msg="conpedidos"))
