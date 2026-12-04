from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, abort
from flask_login import current_user
from app.auth import admin_requerido
from app.database import db
from app.lotes import PORCENTAJE_FONDO
from app.models import Credito, Pedido, DetallePedido, Abono, Gasto, Perfume
from app.seguridad import token_csrf, token_valido
from app.utilidades import ahora, hoy, leer_fecha

creditos = Blueprint("creditos", __name__, url_prefix="/admin/creditos")

# De dónde sale la plata para comprar el perfume
FUENTES = {"noir": "Dinero de Noir", "addi": "Addi", "nu": "Nu", "otro": "Otro préstamo"}

CAT_COMPRA = "Compra de perfumes"
CAT_ENVIO = "Envíos y transporte"


def entero_positivo(texto):
    return texto.isdigit() and int(texto) > 0


def calcular(c):
    """Cuentas de un crédito. El perfume se recupera primero con lo que paga el cliente (inicial y cuotas)
    y lo que sobra es ganancia, igual que en los lotes."""
    pedido = c.pedido
    # Lo que nos cuesta de verdad: el perfume, el envío y los intereses si fue con un préstamo
    a_recuperar = c.costo + c.envio + c.interes
    cobrado = pedido.abonado
    recuperado = min(cobrado, a_recuperar)
    excedente = max(cobrado - a_recuperar, 0)
    fondo = excedente * PORCENTAJE_FONDO // 100
    ganancia = excedente - fondo
    dueno1 = ganancia // 2

    # Lo que se debe al prestamista (con la plata de Noir no se debe nada)
    pagado = sum(g.monto for g in c.gastos if g.categoria == CAT_COMPRA)
    if c.fuente == "noir":
        debe_prestamista = 0
    else:
        debe_prestamista = max(c.costo + c.interes - pagado, 0)

    return {
        "precio": pedido.total,
        "cobrado": cobrado,
        "debe_cliente": pedido.debe,
        "a_recuperar": a_recuperar,
        "recuperado": recuperado,
        "pendiente": a_recuperar - recuperado,
        "avance": recuperado * 100 // a_recuperar if a_recuperar else 0,
        "ganancia_total": pedido.total - a_recuperar,
        "excedente": excedente,
        "fondo": fondo,
        "ganancia": ganancia,
        "dueno1": dueno1,
        "dueno2": ganancia - dueno1,
        "pagado_prestamista": pagado,
        "debe_prestamista": debe_prestamista,
        "pagado_completo": debe_prestamista == 0,
        "porcentaje_fondo": PORCENTAJE_FONDO,
        "porcentaje_ganancia": 100 - PORCENTAJE_FONDO,
        "fuente": FUENTES.get(c.fuente, c.fuente),
    }


def resumen_creditos():
    """Totales de todos los créditos (None si todavía no hay)."""
    todos = Credito.query.all()
    if not todos:
        return None
    filas = [calcular(c) for c in todos]
    return {
        "cantidad": len(filas),
        "por_cobrar": sum(r["debe_cliente"] for r in filas),
        "debe_prestamistas": sum(r["debe_prestamista"] for r in filas),
        "recuperado": sum(r["recuperado"] for r in filas),
        "ganancia_cobrada": sum(r["excedente"] for r in filas),
        "ganancia_total": sum(r["ganancia_total"] for r in filas),
    }


def texto_interes(tipo, valor, costo):
    """Devuelve (interes en pesos, error)."""
    if tipo not in ("ninguno", "porcentaje", "fijo"):
        return 0, "Elige un tipo de interés válido."
    if tipo == "ninguno":
        return 0, ""
    if not valor.isdigit():
        return 0, "El interés debe ser un número entero."
    n = int(valor)
    if tipo == "porcentaje":
        if n > 100:
            return 0, "El interés no puede ser mayor al 100%."
        return (costo * n * 2 + 100) // 200, ""
    return n, ""


def nombre_perfume(detalle):
    return detalle.nombre if detalle else "perfume"


def gasto_de(c, categoria):
    for g in c.gastos:
        if g.categoria == categoria and (categoria == CAT_ENVIO or c.fuente == "noir"):
            return g
    return None


def ajustar_envio(c, monto, repartido_entre=1):
    """Deja el envío del crédito en `monto` y ajusta el gasto que lo representa (lo crea o lo quita si hace falta)."""
    c.envio = monto
    c.pedido.detalle.costo = c.costo + c.envio + c.interes
    gasto = gasto_de(c, CAT_ENVIO)
    nombre = nombre_perfume(c.pedido.detalle) + " (" + c.pedido.cliente_nombre + ")"
    texto = "Envío: " + nombre
    if repartido_entre > 1:
        texto = "Envío compartido entre " + str(repartido_entre) + ": " + nombre
    if gasto is not None and monto == 0:
        c.gastos.remove(gasto)
    elif gasto is not None:
        gasto.monto = monto
        if repartido_entre > 1:
            gasto.concepto = texto[:120]
    elif monto > 0:
        c.gastos.append(Gasto(fecha=c.pedido.fecha.date(), concepto=texto[:120], categoria=CAT_ENVIO, monto=monto,
                              usuario_id=current_user.id))


@creditos.route("/")
@admin_requerido
def lista():
    mensajes = {"guardado": ("Crédito registrado.", "ok"), "eliminado": ("Crédito eliminado.", "ok")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))
    filas = [{"c": c, "r": calcular(c)} for c in Credito.query.join(Pedido).order_by(Pedido.fecha.desc()).all()]
    totales = resumen_creditos() or {"por_cobrar": 0, "debe_prestamistas": 0, "recuperado": 0, "ganancia_cobrada": 0,
                                    "ganancia_total": 0}
    return render_template("admin_creditos.html", filas=filas, totales=totales, mensaje=mensaje, tipo=tipo, token=token_csrf())


@creditos.route("/nuevo", methods=["GET", "POST"])
@admin_requerido
def nuevo():
    d = {"cliente": "", "perfume_id": "", "perfume_otro": "", "marca_otro": "", "ml": "", "precio": "", "inicial": "",
         "costo": "", "envio": "", "fuente": "noir", "interes_tipo": "ninguno", "interes_valor": "",
         "fecha": hoy().isoformat(), "nota": "", "compartir_con": []}
    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("creditos.lista"))
        for campo in [x for x in d if x != "compartir_con"]:
            d[campo] = request.form.get(campo, "").strip()
        if d["interes_tipo"] == "":
            d["interes_tipo"] = "ninguno"
        d["compartir_con"] = [x for x in request.form.getlist("compartir_con") if x.isdigit()]
        otros = [db.session.get(Credito, int(x)) for x in dict.fromkeys(d["compartir_con"])]

        perfume = None
        if d["perfume_id"].isdigit():
            perfume = db.session.get(Perfume, int(d["perfume_id"]))
        es_otro = d["perfume_id"] == "otro"
        fecha = leer_fecha(d["fecha"])
        precio = int(d["precio"]) if entero_positivo(d["precio"]) else 0
        costo = int(d["costo"]) if entero_positivo(d["costo"]) else 0
        interes = 0
        if d["fuente"] != "noir":
            interes, error_interes = texto_interes(d["interes_tipo"], d["interes_valor"], costo)
        else:
            error_interes = ""

        if d["cliente"] == "":
            error = "Escribe el nombre del cliente."
        elif not es_otro and perfume is None:
            error = "Elige un perfume."
        elif es_otro and d["perfume_otro"] == "":
            error = "Escribe el nombre del perfume."
        elif not (entero_positivo(d["ml"]) and int(d["ml"]) <= 1000):
            error = "Escribe los ML del frasco (entre 1 y 1000)."
        elif precio == 0:
            error = "El precio de venta debe ser un número entero mayor a 0."
        elif d["inicial"] != "" and not d["inicial"].isdigit():
            error = "La inicial debe ser un número entero (puede ser 0)."
        elif int(d["inicial"] or 0) > precio:
            error = "La inicial no puede ser mayor al precio de venta."
        elif costo == 0:
            error = "Escribe lo que nos cuesta el perfume al por mayor."
        elif d["envio"] != "" and not d["envio"].isdigit():
            error = "El envío debe ser un número entero (puede ser 0)."
        elif d["fuente"] not in FUENTES:
            error = "Elige con qué plata se compra el perfume."
        elif error_interes:
            error = error_interes
        elif fecha is None or fecha > hoy():
            error = "La fecha no es válida."
        elif len(d["nota"]) > 255:
            error = "La nota es demasiado larga (máximo 255 caracteres)."
        elif None in otros:
            error = "Uno de los créditos para compartir el envío no existe."
        elif otros and int(d["envio"] or 0) == 0:
            error = "Escribe el envío total para poder repartirlo."

        if error == "":
            envio = int(d["envio"] or 0)
            # Envío compartido: lo que se escribe es el total pagado, y se reparte en partes iguales
            if otros:
                partes = len(otros) + 1
                parte = envio // partes
                envio = envio - parte * (partes - 1)
                for otro in otros:
                    ajustar_envio(otro, parte, partes)
            inicial = int(d["inicial"] or 0)
            momento = datetime.combine(fecha, ahora().time())

            pedido = Pedido(cliente_nombre=d["cliente"], subtotal=precio, descuento=0, total=precio,
                            estado="registrado", fecha=momento, usuario_id=current_user.id)
            linea = DetallePedido(ml=int(d["ml"]), cantidad=1, precio=precio, costo=costo + envio + interes)
            if es_otro:
                linea.perfume_otro = d["perfume_otro"]
                linea.marca_otro = d["marca_otro"] or None
            else:
                linea.perfume_id = perfume.id
            pedido.detalles.append(linea)
            if inicial > 0:
                pedido.abonos.append(Abono(monto=inicial, fecha=momento))

            c = Credito(costo=costo, envio=envio, interes=interes, fuente=d["fuente"], nota=d["nota"] or None)
            c.pedido = pedido
            nombre = (perfume.nombre if perfume else d["perfume_otro"]) + " (" + d["cliente"] + ")"
            # Con plata de Noir la compra y el envío salen de la caja desde ya; con un préstamo la compra se debe
            # y se paga después, desde el crédito.
            if d["fuente"] == "noir":
                c.gastos.append(Gasto(fecha=fecha, concepto=("Compra a crédito: " + nombre)[:120], categoria=CAT_COMPRA,
                                      monto=costo, usuario_id=current_user.id))
            if envio > 0:
                texto = "Envío: "
                if otros:
                    texto = "Envío compartido entre " + str(len(otros) + 1) + ": "
                c.gastos.append(Gasto(fecha=fecha, concepto=(texto + nombre)[:120], categoria=CAT_ENVIO,
                                      monto=envio, usuario_id=current_user.id))
            db.session.add(c)
            db.session.commit()
            return redirect(url_for("creditos.detalle", id=c.id, msg="guardado"))

    perfumes = Perfume.query.order_by(Perfume.nombre).all()
    from app.ventas import frascos_por_perfume
    recientes = Credito.query.join(Pedido).order_by(Pedido.fecha.desc(), Credito.id.desc()).limit(10).all()
    return render_template("admin_credito_form.html", d=d, error=error, perfumes=perfumes, fuentes=FUENTES, recientes=recientes,
                           frascos=frascos_por_perfume(), hoy=hoy().isoformat(), token=token_csrf())


@creditos.route("/<int:id>")
@admin_requerido
def detalle(id, error=""):
    c = db.session.get(Credito, id)
    if c is None:
        abort(404)
    mensajes = {"guardado": "Crédito registrado.", "cuota": "Cuota registrada.", "cuotaeliminada": "Cuota eliminada.",
                "pago": "Pago al prestamista registrado.", "pagoeliminado": "Pago eliminado.", "costos": "Costos actualizados."}
    mensaje = mensajes.get(request.args.get("msg"), "")
    r = calcular(c)
    pagos = [g for g in c.gastos if g.categoria == CAT_COMPRA] if c.fuente != "noir" else []
    envio_gasto = gasto_de(c, CAT_ENVIO)
    tipo_interes = "fijo" if c.interes else "ninguno"
    return render_template("admin_credito.html", c=c, r=r, pagos=pagos, linea=c.pedido.detalle, error=error,
                           mensaje=mensaje, hoy=hoy().isoformat(), tipo_interes=tipo_interes, token=token_csrf())


@creditos.route("/<int:id>/cuota", methods=["POST"])
@admin_requerido
def cuota(id):
    c = db.session.get(Credito, id)
    if c is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.detalle", id=id))
    pedido = c.pedido
    monto = request.form.get("monto", "").strip()
    fecha = leer_fecha(request.form.get("fecha", "").strip())
    if not entero_positivo(monto):
        return detalle(id, error="La cuota debe ser un número entero mayor a 0.")
    if int(monto) > pedido.debe:
        return detalle(id, error="La cuota no puede ser mayor a lo que debe el cliente.")
    if fecha is None or fecha > hoy():
        return detalle(id, error="La fecha de la cuota no es válida.")
    pedido.abonos.append(Abono(monto=int(monto), fecha=datetime.combine(fecha, ahora().time())))
    db.session.commit()
    return redirect(url_for("creditos.detalle", id=id, msg="cuota"))


@creditos.route("/<int:id>/cuota/<int:abono_id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar_cuota(id, abono_id):
    c = db.session.get(Credito, id)
    abono = db.session.get(Abono, abono_id)
    if c is None or abono is None or abono.pedido_id != c.pedido_id:
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.detalle", id=id))
    db.session.delete(abono)
    db.session.commit()
    return redirect(url_for("creditos.detalle", id=id, msg="cuotaeliminada"))


@creditos.route("/<int:id>/pago", methods=["POST"])
@admin_requerido
def pago(id):
    c = db.session.get(Credito, id)
    if c is None or c.fuente == "noir":
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.detalle", id=id))
    r = calcular(c)
    monto = request.form.get("monto", "").strip()
    fecha = leer_fecha(request.form.get("fecha", "").strip())
    if not entero_positivo(monto):
        return detalle(id, error="El pago debe ser un número entero mayor a 0.")
    if int(monto) > r["debe_prestamista"]:
        return detalle(id, error="El pago no puede ser mayor a lo que se debe al prestamista.")
    if fecha is None or fecha > hoy():
        return detalle(id, error="La fecha del pago no es válida.")
    nombre = FUENTES[c.fuente] + ": " + nombre_perfume(c.pedido.detalle) + " (" + c.pedido.cliente_nombre + ")"
    # El pago queda como gasto: la plata se cuenta cuando de verdad sale de la caja
    c.gastos.append(Gasto(fecha=fecha, concepto=("Pago a " + nombre)[:120], categoria=CAT_COMPRA, monto=int(monto),
                          usuario_id=current_user.id))
    db.session.commit()
    return redirect(url_for("creditos.detalle", id=id, msg="pago"))


@creditos.route("/<int:id>/pago/<int:gasto_id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar_pago(id, gasto_id):
    c = db.session.get(Credito, id)
    gasto = db.session.get(Gasto, gasto_id)
    if c is None or gasto is None or gasto.credito_id != c.id or gasto.categoria != CAT_COMPRA or c.fuente == "noir":
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.detalle", id=id))
    db.session.delete(gasto)
    db.session.commit()
    return redirect(url_for("creditos.detalle", id=id, msg="pagoeliminado"))


@creditos.route("/<int:id>/costos", methods=["POST"])
@admin_requerido
def costos(id):
    """Corrige lo que cuesta el perfume, el envío o los intereses. Los gastos ligados se ajustan solos."""
    c = db.session.get(Credito, id)
    if c is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.detalle", id=id))
    costo = request.form.get("costo", "").strip()
    envio = request.form.get("envio", "").strip()
    nota = request.form.get("nota", "").strip()
    if not entero_positivo(costo):
        return detalle(id, error="El costo del perfume debe ser un número entero mayor a 0.")
    if envio != "" and not envio.isdigit():
        return detalle(id, error="El envío debe ser un número entero (puede ser 0).")
    interes = 0
    if c.fuente != "noir":
        interes, mal = texto_interes(request.form.get("interes_tipo", "ninguno"), request.form.get("interes_valor", "").strip(), int(costo))
        if mal:
            return detalle(id, error=mal)
        pagado = sum(g.monto for g in c.gastos if g.categoria == CAT_COMPRA)
        if int(costo) + interes < pagado:
            return detalle(id, error="El costo con intereses no puede ser menor a lo que ya se pagó al prestamista.")
    if len(nota) > 255:
        return detalle(id, error="La nota es demasiado larga (máximo 255 caracteres).")

    envio = int(envio or 0)
    c.costo, c.interes, c.nota = int(costo), interes, nota or None
    compra = gasto_de(c, CAT_COMPRA)
    if c.fuente == "noir" and compra is not None:
        compra.monto = c.costo
    ajustar_envio(c, envio)
    db.session.commit()
    return redirect(url_for("creditos.detalle", id=id, msg="costos"))


@creditos.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    c = db.session.get(Credito, id)
    if c is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("creditos.lista"))
    # Al borrar el crédito se borran la venta, sus cuotas y los gastos que él creó
    db.session.delete(c.pedido)
    db.session.commit()
    return redirect(url_for("creditos.lista", msg="eliminado"))
