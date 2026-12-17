from flask import Blueprint, render_template, request, redirect, url_for, abort
from sqlalchemy.exc import IntegrityError
from app.seguridad import token_csrf, token_valido
from flask_login import current_user
from app.auth import admin_requerido, admin_o_socio
from app.database import db
from app.models import Perfume, Pedido, DetallePedido, Abono, Promo
from app.inventario import devolver_stock
from app.utilidades import leer_fecha, hoy, ahora
from datetime import datetime, timedelta

ventas = Blueprint("ventas", __name__, url_prefix="/admin/ventas")

PRESENTACIONES = [5, 10, 100]


def es_socio():
    return current_user.rol == "socio"


def pedidos_visibles():
    """Un dueño ve todas las ventas; un socio solo las que él mismo registró."""
    consulta = Pedido.query
    if es_socio():
        consulta = consulta.filter(Pedido.usuario_id == current_user.id)
    return consulta


def entero_positivo(texto):
    return texto.isdigit() and int(texto) > 0


def precios_por_perfume():
    # {id_perfume: {"5": 25000, "10": 45000, "100": 300000}} para sugerir el total
    mapa = {}
    for p in Perfume.query.all():
        mapa[p.id] = {str(t.ml): t.precio for t in p.tamanos}
    return mapa


def tipos_por_perfume():
    # {id_perfume: "arabe" o "disenador"} para saber qué promociones aplican
    return {p.id: p.tipo for p in Perfume.query.all()}


def promos_activas():
    # Las mismas promociones que ve el cliente en la tienda
    lista = []
    for promo in Promo.query.filter_by(activa=1).order_by(Promo.id).all():
        lista.append({"nombre": promo.nombre, "ml": promo.ml, "precio": promo.precio,
                      "reglas": [{"tipo": r.tipo, "cantidad": r.cantidad} for r in promo.reglas]})
    return lista


def frascos_por_perfume():
    # {id_perfume: ML del frasco completo} (100, 75, etc.)
    mapa = {}
    for p in Perfume.query.all():
        if p.frasco:
            mapa[p.id] = p.frasco.ml
    return mapa


@ventas.route("/")
@admin_o_socio
def lista():
    buscar = request.args.get("buscar", "").strip()
    solo_deuda = request.args.get("estado") == "deuda"

    consulta = pedidos_visibles().filter(Pedido.cliente_nombre.like("%" + buscar + "%"))
    pedidos = consulta.order_by(Pedido.fecha.desc()).all()
    if solo_deuda:
        pedidos = [p for p in pedidos if p.debe > 0]

    todos = pedidos_visibles().all()
    datos = {
        "cantidad": len(todos),
        "vendido": sum(p.total for p in todos),
        "cobrado": sum(p.abonado for p in todos),
        "por_cobrar": sum(p.debe for p in todos)
    }

    mensajes = {
        "registrada": ("Venta registrada.", "ok"),
        "eliminada": ("Venta eliminada.", "ok"),
        "error": ("No se pudo completar la acción.", "error")
    }
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    return render_template("admin_ventas.html", pedidos=pedidos, buscar=buscar,
                           solo_deuda=solo_deuda, datos=datos, mensaje=mensaje, tipo=tipo, solo_ver=es_socio())


CAMPOS_LINEA = ["perfume_id", "perfume_otro", "marca_otro", "costo_otro", "presentacion",
                "ml_personalizado", "cantidad", "precio_linea"]


def linea_vacia():
    return {"perfume_id": "", "perfume_otro": "", "marca_otro": "", "costo_otro": "",
            "presentacion": "5", "ml_personalizado": "", "cantidad": "1", "precio_linea": ""}


def sufijos_de_lineas():
    # La primera línea usa los nombres normales (perfume_id) y las demás llevan -1, -2...
    sufijos = []
    for clave in request.form:
        if clave == "perfume_id" or (clave.startswith("perfume_id-") and clave[11:].isdigit()):
            sufijos.append(clave[10:])
    sufijos.sort(key=lambda x: int(x[1:]) if x else -1)
    return sufijos or [""]


def leer_linea(sufijo):
    linea = linea_vacia()
    for campo in CAMPOS_LINEA:
        linea[campo] = request.form.get(campo + sufijo, "").strip()
    return linea


def revisar_linea(l, una_sola, subtotal):
    """Valida una línea. Devuelve (error, DetallePedido)."""
    es_otro = l["perfume_id"] == "otro"
    perfume = None
    if l["perfume_id"].isdigit():
        perfume = db.session.get(Perfume, int(l["perfume_id"]))

    ml = 0
    if l["presentacion"] == "personalizada":
        if entero_positivo(l["ml_personalizado"]):
            ml = int(l["ml_personalizado"])
    elif l["presentacion"] == "frasco":
        if perfume is not None and perfume.frasco:
            ml = perfume.frasco.ml
    elif l["presentacion"] in [str(m) for m in PRESENTACIONES]:
        ml = int(l["presentacion"])

    if not es_otro and perfume is None:
        return "Elige un perfume.", None
    if es_otro and l["perfume_otro"] == "":
        return "Escribe el nombre del perfume.", None
    if es_otro and l["costo_otro"] != "" and not l["costo_otro"].isdigit():
        return "El costo debe ser un número entero (puede ser 0).", None
    if l["presentacion"] == "personalizada" and not (0 < ml <= 1000):
        return "Escribe los ML de la presentación personalizada (entre 1 y 1000).", None
    if ml == 0:
        return "Elige una presentación válida.", None
    if not entero_positivo(l["cantidad"]):
        return "La cantidad debe ser un número entero mayor a 0.", None
    if l["precio_linea"] != "" and not entero_positivo(l["precio_linea"]):
        return "El precio de la línea debe ser un número entero mayor a 0.", None

    cantidad = int(l["cantidad"])
    # El precio de lista de la línea sirve para repartir la venta entre los perfumes
    precio = 0
    if l["precio_linea"] != "":
        precio = (int(l["precio_linea"]) * 2 + cantidad) // (2 * cantidad)
    elif l["presentacion"] == "personalizada" or es_otro:
        if not una_sola:
            return "Escribe el precio de esta línea.", None
        if subtotal == 0:
            return "El precio de venta debe ser un número entero mayor a 0.", None
        precio = (subtotal * 2 + cantidad) // (2 * cantidad)
    else:
        for t in perfume.tamanos:
            if t.ml == ml:
                precio = t.precio
    if precio == 0:
        if perfume is not None and l["presentacion"] != "personalizada":
            return "Ese perfume no tiene presentación de " + str(ml) + " ML.", None
        return "Escribe el precio de esta línea.", None

    linea = DetallePedido(ml=ml, cantidad=cantidad, precio=precio)
    if es_otro:
        linea.perfume_otro = l["perfume_otro"]
        linea.marca_otro = l["marca_otro"] or None
        linea.costo = int(l["costo_otro"] or 0)
    else:
        linea.perfume_id = perfume.id
    return "", linea


def nombre_venta_local():
    # Sigue la numeración de las ventas del local: "Venta #8 (Local)" -> "Venta #9 (Local)"
    mayor = 0
    for p in Pedido.query.filter(Pedido.cliente_nombre.like("Venta #%(Local)")).all():
        numero = p.cliente_nombre[len("Venta #"):].split(" ")[0]
        if numero.isdigit():
            mayor = max(mayor, int(numero))
    return "Venta #" + str(mayor + 1) + " (Local)"


@ventas.route("/nueva", methods=["GET", "POST"])
@admin_o_socio
def nueva():
    d = {"cliente": "", "subtotal": "", "descuento_tipo": "ninguno", "descuento_valor": "", "abono": "",
         "lineas": [linea_vacia()]}
    error = ""
    if request.method == "GET" and request.args.get("local") == "1":
        d["cliente"] = nombre_venta_local()

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("ventas.lista", msg="error"))

        for campo in ["cliente", "subtotal", "descuento_tipo", "descuento_valor", "abono"]:
            d[campo] = request.form.get(campo, "").strip()
        d["lineas"] = [leer_linea(x) for x in sufijos_de_lineas()]

        if d["descuento_tipo"] == "":
            d["descuento_tipo"] = "ninguno"

        subtotal = int(d["subtotal"]) if entero_positivo(d["subtotal"]) else 0
        descuento, porcentaje, total = 0, None, 0
        valor = int(d["descuento_valor"]) if d["descuento_valor"].isdigit() else -1

        if d["cliente"] == "":
            error = "Escribe el nombre del cliente."

        # Cada línea es un decant (o varios iguales). Una promoción son varias líneas con un solo precio.
        detalles = []
        una_sola = len(d["lineas"]) == 1
        for i, l in enumerate(d["lineas"]):
            if error != "":
                break
            mal, linea = revisar_linea(l, una_sola, subtotal)
            if mal:
                error = mal if una_sola else "Decant " + str(i + 1) + ": " + mal
            else:
                detalles.append(linea)

        if error != "":
            pass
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

        if error == "":
            # Si llega la misma venta (mismo cliente y total, del mismo usuario) en los últimos 30 segundos,
            # es un doble clic o un reenvío: no se guarda otra vez
            repetida = Pedido.query.filter(Pedido.usuario_id == current_user.id,
                                           Pedido.cliente_nombre == d["cliente"], Pedido.total == total,
                                           Pedido.fecha >= ahora() - timedelta(seconds=30)).first()
            if repetida is not None:
                return redirect(url_for("ventas.lista", msg="registrada"))
            try:
                pedido = Pedido(cliente_nombre=d["cliente"], subtotal=subtotal, descuento=descuento,
                                descuento_porcentaje=porcentaje, total=total, estado="registrado",
                                usuario_id=current_user.id)
                for linea in detalles:
                    pedido.detalles.append(linea)
                if int(d["abono"] or 0) > 0:
                    pedido.abonos.append(Abono(monto=int(d["abono"])))
                db.session.add(pedido)
                db.session.commit()
                return redirect(url_for("ventas.lista", msg="registrada"))
            except IntegrityError:
                db.session.rollback()
                error = "No se pudo registrar la venta. Intenta de nuevo."

    perfumes = Perfume.query.order_by(Perfume.nombre).all()
    return render_template("admin_venta_form.html", d=d, error=error, perfumes=perfumes, vacia=linea_vacia(),
                           precios=precios_por_perfume(), frascos=frascos_por_perfume(),
                           tipos=tipos_por_perfume(), promos=promos_activas(), token=token_csrf())


def mostrar_detalle(pedido, error="", mensaje=""):
    return render_template("admin_venta_detalle.html", p=pedido, error=error,
                           mensaje=mensaje, hoy=hoy().isoformat(), token=token_csrf(), solo_ver=es_socio())


@ventas.route("/<int:id>")
@admin_o_socio
def detalle(id):
    pedido = db.session.get(Pedido, id)
    # un socio solo puede abrir las ventas que él registró
    if pedido is None or (es_socio() and pedido.usuario_id != current_user.id):
        abort(404)
    mensajes = {"abono": "Abono registrado.", "abonoeliminado": "Abono eliminado.", "fecha": "Fecha cambiada."}
    return mostrar_detalle(pedido, mensaje=mensajes.get(request.args.get("msg"), ""))


@ventas.route("/<int:id>/fecha", methods=["POST"])
@admin_requerido
def cambiar_fecha(id):
    if not token_valido():
        return redirect(url_for("ventas.lista", msg="error"))
    pedido = db.session.get(Pedido, id)
    if pedido is None:
        abort(404)
    nueva_fecha = leer_fecha(request.form.get("fecha", ""))
    if nueva_fecha is None or nueva_fecha > hoy():
        return mostrar_detalle(pedido, error="Escribe una fecha válida que no sea futura.")
    # Se conserva la hora. Los abonos que se hicieron el mismo día de la venta se mueven con ella.
    antes = pedido.fecha.date()
    for abono in pedido.abonos:
        if abono.fecha.date() == antes:
            abono.fecha = datetime.combine(nueva_fecha, abono.fecha.time())
    pedido.fecha = datetime.combine(nueva_fecha, pedido.fecha.time())
    db.session.commit()
    return redirect(url_for("ventas.detalle", id=id, msg="fecha"))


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
