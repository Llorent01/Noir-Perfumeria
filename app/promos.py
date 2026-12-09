from flask import Blueprint, render_template, request, redirect, url_for, abort
from app.auth import admin_requerido
from app.database import db
from app.models import Promo, PromoRegla, TIPOS_PERFUME
from app.seguridad import token_csrf, token_valido

promos = Blueprint("promos", __name__, url_prefix="/admin/promos")

TAMANOS_DECANT = [5, 10, 15, 20]


@promos.route("/")
@admin_requerido
def lista():
    mensajes = {
        "guardada": ("Promoción guardada.", "ok"),
        "eliminada": ("Promoción eliminada.", "ok"),
        "error": ("No se pudo completar la acción.", "error")
    }
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))
    todas = Promo.query.order_by(Promo.id.desc()).all()
    return render_template("admin_promos.html", promos=todas, tipos=TIPOS_PERFUME,
                           mensaje=mensaje, tipo=tipo, token=token_csrf())


@promos.route("/nueva", methods=["GET", "POST"], defaults={"id": 0})
@promos.route("/<int:id>/editar", methods=["GET", "POST"])
@admin_requerido
def formulario(id):
    promo = None
    if id > 0:
        promo = db.session.get(Promo, id)
        if promo is None:
            abort(404)

    d = {"nombre": "", "ml": "5", "precio": "", "activa": 1, "arabe": "3", "disenador": "0"}
    if promo:
        d = {"nombre": promo.nombre, "ml": str(promo.ml), "precio": promo.precio, "activa": promo.activa,
             "arabe": str(promo.cantidad("arabe")), "disenador": str(promo.cantidad("disenador"))}
    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("promos.lista", msg="error"))

        for campo in ["nombre", "ml", "precio", "arabe", "disenador"]:
            d[campo] = request.form.get(campo, "").strip()
        d["activa"] = 1 if request.form.get("activa") else 0

        cantidades = {}
        for tipo in TIPOS_PERFUME:
            texto = d[tipo] or "0"
            cantidades[tipo] = int(texto) if texto.isdigit() else -1

        if d["nombre"] == "" or len(d["nombre"]) > 60:
            error = "Escribe un nombre de máximo 60 letras."
        elif not d["ml"].isdigit() or int(d["ml"]) not in TAMANOS_DECANT:
            error = "Elige el tamaño del decant."
        elif not d["precio"].isdigit() or int(d["precio"]) <= 0:
            error = "El precio del combo debe ser un número entero mayor a cero."
        elif min(cantidades.values()) < 0 or max(cantidades.values()) > 20:
            error = "Las cantidades deben ser números entre 0 y 20."
        elif sum(cantidades.values()) < 2:
            error = "Un combo necesita al menos 2 decants."
        else:
            if promo is None:
                promo = Promo()
                db.session.add(promo)
            promo.nombre = d["nombre"]
            promo.ml = int(d["ml"])
            promo.precio = int(d["precio"])
            promo.activa = d["activa"]
            promo.reglas.clear()
            db.session.flush()
            for tipo, cantidad in cantidades.items():
                if cantidad > 0:
                    promo.reglas.append(PromoRegla(tipo=tipo, cantidad=cantidad))
            db.session.commit()
            return redirect(url_for("promos.lista", msg="guardada"))

    return render_template("admin_promo_form.html", d=d, id=id, error=error, tamanos=TAMANOS_DECANT,
                           tipos=TIPOS_PERFUME, token=token_csrf())


@promos.route("/<int:id>/activar", methods=["POST"])
@admin_requerido
def activar(id):
    if not token_valido():
        return redirect(url_for("promos.lista", msg="error"))
    promo = db.session.get(Promo, id)
    if promo is None:
        abort(404)
    promo.activa = 0 if promo.activa else 1
    db.session.commit()
    return redirect(url_for("promos.lista", msg="guardada"))


@promos.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("promos.lista", msg="error"))
    promo = db.session.get(Promo, id)
    if promo is None:
        abort(404)
    db.session.delete(promo)
    db.session.commit()
    return redirect(url_for("promos.lista", msg="eliminada"))
