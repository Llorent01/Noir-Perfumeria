from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, abort
from sqlalchemy.exc import IntegrityError
from app.auth import admin_requerido
from app.database import db
from app.models import Perfume, Compra, VentaLote
from app.seguridad import token_csrf, token_valido
from app.utilidades import leer_fecha

inventario = Blueprint("inventario", __name__, url_prefix="/admin/inventario")


def redondear(numero):
    return int(numero + 0.5)


def descontar_stock(detalle, ml_necesarios):
    # Saca los ML de las compras más viejas primero y calcula el costo proporcional de esos ML.
    # Si no alcanza el inventario, lo que falta queda anotado en ml_sin_stock.
    detalle.costo = 0
    detalle.ml_sin_stock = ml_necesarios
    if detalle.perfume_id is None:
        return

    compras = (Compra.query.filter(Compra.perfume_id == detalle.perfume_id, Compra.ml_restantes > 0)
               .order_by(Compra.fecha, Compra.id).with_for_update().all())
    falta = ml_necesarios
    for compra in compras:
        if falta <= 0:
            break
        usar = min(falta, compra.ml_restantes)
        parte = redondear(usar * compra.costo_total / compra.ml_comprados)
        compra.ml_restantes -= usar
        detalle.lotes.append(VentaLote(compra_id=compra.id, ml=usar, costo=parte))
        detalle.costo += parte
        falta -= usar
    detalle.ml_sin_stock = falta


def devolver_stock(detalle):
    # Deshace el descuento de stock de una venta (al eliminarla)
    for lote in detalle.lotes:
        lote.compra.ml_restantes += lote.ml


def resumen_por_perfume():
    # Una fila por perfume que tenga compras: ML que quedan y lo que valen según su costo
    filas = {}
    for compra in Compra.query.order_by(Compra.fecha, Compra.id).all():
        fila = filas.setdefault(compra.perfume_id, {"perfume": compra.perfume, "ml": 0, "valor": 0, "compras": 0})
        fila["ml"] += compra.ml_restantes
        fila["valor"] += compra.valor_restante
        fila["compras"] += 1
    resultado = list(filas.values())
    for fila in resultado:
        fila["costo_ml"] = round(fila["valor"] / fila["ml"]) if fila["ml"] else 0
    resultado.sort(key=lambda f: f["perfume"].nombre.lower())
    return resultado


@inventario.route("/")
@admin_requerido
def lista():
    filas = resumen_por_perfume()
    compras = Compra.query.order_by(Compra.fecha.desc(), Compra.id.desc()).all()
    datos = {
        "ml": sum(f["ml"] for f in filas),
        "valor": sum(f["valor"] for f in filas),
        "perfumes": len([f for f in filas if f["ml"] > 0]),
        "invertido": sum(c.costo_total for c in compras)
    }
    mensajes = {
        "guardada": ("Compra registrada. El inventario quedó actualizado.", "ok"),
        "eliminada": ("Compra eliminada.", "ok"),
        "consumida": ("Esa compra ya tiene ventas descontadas y no se puede eliminar.", "error"),
        "error": ("No se pudo completar la acción.", "error")
    }
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))
    return render_template("admin_inventario.html", filas=filas, compras=compras, datos=datos,
                           mensaje=mensaje, tipo=tipo, token=token_csrf())


@inventario.route("/compra/nueva", methods=["GET", "POST"])
@admin_requerido
def nueva_compra():
    d = {"perfume_id": "", "frascos": "1", "ml_frasco": "100", "costo": "", "fecha": date.today().isoformat(), "nota": ""}
    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("inventario.lista", msg="error"))
        for campo in d:
            d[campo] = request.form.get(campo, "").strip()

        perfume = db.session.get(Perfume, int(d["perfume_id"])) if d["perfume_id"].isdigit() else None
        fecha = leer_fecha(d["fecha"])

        if perfume is None:
            error = "Elige el perfume que compraste."
        elif not (d["frascos"].isdigit() and int(d["frascos"]) > 0):
            error = "La cantidad de frascos debe ser un número entero mayor a 0."
        elif not (d["ml_frasco"].isdigit() and int(d["ml_frasco"]) > 0):
            error = "Los ML de cada frasco deben ser un número entero mayor a 0."
        elif not (d["costo"].isdigit() and int(d["costo"]) > 0):
            error = "El costo total debe ser un número entero mayor a 0."
        elif fecha is None:
            error = "Escribe una fecha válida."
        elif fecha > date.today():
            error = "La fecha no puede ser futura."
        elif len(d["nota"]) > 255:
            error = "La nota es demasiado larga."
        else:
            ml = int(d["frascos"]) * int(d["ml_frasco"])
            try:
                db.session.add(Compra(perfume_id=perfume.id, fecha=fecha, ml_comprados=ml, ml_restantes=ml,
                                      costo_total=int(d["costo"]), nota=d["nota"] or None))
                db.session.commit()
                return redirect(url_for("inventario.lista", msg="guardada"))
            except IntegrityError:
                db.session.rollback()
                error = "No se pudo guardar la compra. Intenta de nuevo."

    perfumes = Perfume.query.order_by(Perfume.nombre).all()
    return render_template("admin_compra_form.html", d=d, error=error, perfumes=perfumes,
                           hoy=date.today().isoformat(), token=token_csrf())


@inventario.route("/compra/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar_compra(id):
    if not token_valido():
        return redirect(url_for("inventario.lista", msg="error"))
    compra = db.session.get(Compra, id)
    if compra is None:
        abort(404)
    if compra.ml_restantes != compra.ml_comprados:
        return redirect(url_for("inventario.lista", msg="consumida"))
    db.session.delete(compra)
    db.session.commit()
    return redirect(url_for("inventario.lista", msg="eliminada"))
