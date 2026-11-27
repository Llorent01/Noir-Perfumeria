from flask import Blueprint, render_template, request, redirect, url_for, abort
from sqlalchemy.exc import IntegrityError
from app.seguridad import token_csrf, token_valido
from app.auth import admin_requerido
from app.database import db
from app.models import Perfume, Pedido, DetallePedido, Abono, Compra
from app.inventario import descontar_stock, devolver_stock

ventas = Blueprint("ventas", __name__, url_prefix="/admin/ventas")

PRESENTACIONES = [5, 10, 100]


def entero_positivo(texto):
    return texto.isdigit() and int(texto) > 0


def precios_por_perfume():
    # {id_perfume: {"5": 25000, "10": 45000, "100": 300000}} para sugerir el total
    mapa = {}
    for p in Perfume.query.all():
        mapa[p.id] = {str(t.ml): t.precio for t in p.tamanos}
    return mapa


def stock_por_perfume():
    # {id_perfume: ML disponibles} para avisar en el formulario si no alcanza el inventario
    mapa = {}
    for c in Compra.query.filter(Compra.ml_restantes > 0).all():
        mapa[c.perfume_id] = mapa.get(c.perfume_id, 0) + c.ml_restantes
    return mapa


@ventas.route("/")
@admin_requerido
def lista():
    buscar = request.args.get("buscar", "").strip()
    solo_deuda = request.args.get("estado") == "deuda"

    consulta = Pedido.query.filter(Pedido.cliente_nombre.like("%" + buscar + "%"))
    pedidos = consulta.order_by(Pedido.fecha.desc()).all()
    if solo_deuda:
        pedidos = [p for p in pedidos if p.debe > 0]

    todos = Pedido.query.all()
    datos = {
        "cantidad": len(todos),
        "vendido": sum(p.total for p in todos),
        "cobrado": sum(p.abonado for p in todos),
        "por_cobrar": sum(p.debe for p in todos)
    }

    mensajes = {
        "registrada": ("Venta registrada.", "ok"),
        "sinstock": ("Venta registrada, pero ese perfume no tenía inventario suficiente. "
                     "Registra la compra en Inventario para que el costo quede completo.", "aviso"),
        "eliminada": ("Venta eliminada.", "ok"),
        "error": ("No se pudo completar la acción.", "error")
    }
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    return render_template("admin_ventas.html", pedidos=pedidos, buscar=buscar,
                           solo_deuda=solo_deuda, datos=datos, mensaje=mensaje, tipo=tipo)


@ventas.route("/nueva", methods=["GET", "POST"])
@admin_requerido
def nueva():
    d = {"cliente": "", "perfume_id": "", "perfume_otro": "", "marca_otro": "", "costo_otro": "",
         "presentacion": "5", "ml_personalizado": "", "cantidad": "1", "subtotal": "",
         "descuento_tipo": "ninguno", "descuento_valor": "", "abono": ""}
    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("ventas.lista", msg="error"))

        for campo in d:
            d[campo] = request.form.get(campo, "").strip()

        if d["descuento_tipo"] == "":
            d["descuento_tipo"] = "ninguno"

        es_otro = d["perfume_id"] == "otro"
        perfume = None
        if d["perfume_id"].isdigit():
            perfume = db.session.get(Perfume, int(d["perfume_id"]))

        ml = 0
        if d["presentacion"] == "personalizada":
            if entero_positivo(d["ml_personalizado"]):
                ml = int(d["ml_personalizado"])
        elif d["presentacion"] in [str(m) for m in PRESENTACIONES]:
            ml = int(d["presentacion"])

        subtotal = int(d["subtotal"]) if entero_positivo(d["subtotal"]) else 0
        descuento, porcentaje = 0, None
        valor = int(d["descuento_valor"]) if d["descuento_valor"].isdigit() else -1

        if d["cliente"] == "":
            error = "Escribe el nombre del cliente."
        elif not es_otro and perfume is None:
            error = "Elige un perfume."
        elif es_otro and d["perfume_otro"] == "":
            error = "Escribe el nombre del perfume."
        elif es_otro and d["costo_otro"] != "" and not d["costo_otro"].isdigit():
            error = "El costo debe ser un número entero (puede ser 0)."
        elif d["presentacion"] == "personalizada" and not (0 < ml <= 1000):
            error = "Escribe los ML de la presentación personalizada (entre 1 y 1000)."
        elif ml == 0:
            error = "Elige una presentación válida."
        elif not entero_positivo(d["cantidad"]):
            error = "La cantidad debe ser un número entero mayor a 0."
        elif subtotal == 0:
            error = "El precio de venta debe ser un número entero mayor a 0."
        elif d["descuento_tipo"] not in ("ninguno", "porcentaje", "fijo"):
            error = "Elige un tipo de descuento válido."
        elif d["descuento_tipo"] != "ninguno" and valor < 0:
            error = "El descuento debe ser un número entero."
        elif d["descuento_tipo"] == "porcentaje" and valor > 100:
            error = "El descuento no puede ser mayor al 100%."
        elif d["descuento_tipo"] == "fijo" and valor > subtotal:
            error = "El descuento no puede ser mayor al subtotal."
        else:
            if d["descuento_tipo"] == "porcentaje":
                porcentaje = valor
                descuento = (subtotal * valor * 2 + 100) // 200
            elif d["descuento_tipo"] == "fijo":
                descuento = valor
            total = subtotal - descuento
            if d["abono"] != "" and not d["abono"].isdigit():
                error = "Lo que pagó debe ser un número entero (puede ser 0)."
            elif int(d["abono"] or 0) > total:
                error = "Lo que pagó no puede ser mayor que el total."

        precio = 0
        if error == "":
            cantidad = int(d["cantidad"])
            if d["presentacion"] == "personalizada" or es_otro:
                precio = (subtotal * 2 + cantidad) // (2 * cantidad)
            else:
                for t in perfume.tamanos:
                    if t.ml == ml:
                        precio = t.precio
                if precio == 0:
                    error = "Ese perfume no tiene presentación de " + str(ml) + " ML."

        if error == "":
            try:
                pedido = Pedido(cliente_nombre=d["cliente"], subtotal=subtotal, descuento=descuento,
                                descuento_porcentaje=porcentaje, total=total, estado="registrado")
                linea = DetallePedido(ml=ml, cantidad=cantidad, precio=precio)
                if es_otro:
                    linea.perfume_otro = d["perfume_otro"]
                    linea.marca_otro = d["marca_otro"] or None
                else:
                    linea.perfume_id = perfume.id
                pedido.detalles.append(linea)
                if es_otro:
                    linea.costo = int(d["costo_otro"] or 0)
                else:
                    descontar_stock(linea, ml * cantidad)
                if int(d["abono"] or 0) > 0:
                    pedido.abonos.append(Abono(monto=int(d["abono"])))
                db.session.add(pedido)
                db.session.commit()
                aviso = "sinstock" if linea.ml_sin_stock > 0 and not es_otro else "registrada"
                return redirect(url_for("ventas.lista", msg=aviso))
            except IntegrityError:
                db.session.rollback()
                error = "No se pudo registrar la venta. Intenta de nuevo."

    perfumes = Perfume.query.order_by(Perfume.nombre).all()
    return render_template("admin_venta_form.html", d=d, error=error, perfumes=perfumes,
                           precios=precios_por_perfume(), stock=stock_por_perfume(), token=token_csrf())


def mostrar_detalle(pedido, error="", mensaje=""):
    return render_template("admin_venta_detalle.html", p=pedido, error=error,
                           mensaje=mensaje, token=token_csrf())


@ventas.route("/<int:id>")
@admin_requerido
def detalle(id):
    pedido = db.session.get(Pedido, id)
    if pedido is None:
        abort(404)
    mensajes = {"abono": "Abono registrado.", "abonoeliminado": "Abono eliminado."}
    return mostrar_detalle(pedido, mensaje=mensajes.get(request.args.get("msg"), ""))


@ventas.route("/<int:id>/abono", methods=["POST"])
@admin_requerido
def nuevo_abono(id):
    pedido = db.session.get(Pedido, id)
    if pedido is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("ventas.lista", msg="error"))

    monto = request.form.get("monto", "").strip()
    if not entero_positivo(monto):
        return mostrar_detalle(pedido, error="El abono debe ser un número entero mayor a 0.")
    if int(monto) > pedido.debe:
        return mostrar_detalle(pedido, error="El abono no puede ser mayor que lo que debe el cliente.")

    try:
        pedido.abonos.append(Abono(monto=int(monto)))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return mostrar_detalle(pedido, error="No se pudo guardar el abono. Intenta de nuevo.")
    return redirect(url_for("ventas.detalle", id=id, msg="abono"))


@ventas.route("/<int:id>/abono/<int:abono_id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar_abono(id, abono_id):
    if not token_valido():
        return redirect(url_for("ventas.lista", msg="error"))

    abono = db.session.get(Abono, abono_id)
    if abono is None or abono.pedido_id != id:
        abort(404)
    db.session.delete(abono)
    db.session.commit()
    return redirect(url_for("ventas.detalle", id=id, msg="abonoeliminado"))


@ventas.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("ventas.lista", msg="error"))

    pedido = db.session.get(Pedido, id)
    if pedido is None:
        return redirect(url_for("ventas.lista", msg="error"))
    for linea in pedido.detalles:
        devolver_stock(linea)
    db.session.delete(pedido)
    db.session.commit()
    return redirect(url_for("ventas.lista", msg="eliminada"))
