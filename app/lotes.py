from datetime import date, datetime, time
from flask import Blueprint, render_template, request, redirect, url_for, abort
from flask_login import current_user
from app.auth import admin_requerido
from app.database import db
from app.models import Lote, LotePerfume, Perfume, Pedido, DetallePedido, Gasto
from app.seguridad import token_csrf, token_valido
from app.utilidades import leer_fecha, hoy

lotes = Blueprint("lotes", __name__, url_prefix="/admin/lotes")

# Lo que sobra después de recuperar el costo del lote se reparte así. Es fijo y no se cambia desde la página:
# 50% va al fondo de Noir para volver a invertir y 50% son ganancias para los dos dueños.
PORCENTAJE_FONDO = 50


def ventas_del_lote(lote):
    """Ventas que cuentan para este lote.

    Un perfume puede estar en varios lotes. Una venta cuenta para el lote más reciente
    (con fecha igual o anterior a la venta) que tenga ese perfume."""
    ids = [p.id for p in lote.perfumes]
    if not ids:
        return []

    desde = datetime.combine(lote.fecha, time.min)
    candidatas = (Pedido.query
                  .join(DetallePedido, DetallePedido.pedido_id == Pedido.id)
                  .filter(DetallePedido.perfume_id.in_(ids), Pedido.fecha >= desde, ~Pedido.credito.has())
                  .order_by(Pedido.fecha.desc()).all())

    otros = (LotePerfume.query.join(Lote, LotePerfume.lote_id == Lote.id)
             .filter(LotePerfume.perfume_id.in_(ids), Lote.id != lote.id).all())

    filas = []
    vistos = set()
    for pedido in candidatas:
        if pedido.id in vistos:
            continue
        vistos.add(pedido.id)
        dia = pedido.fecha.date()
        lineas = []
        for linea in pedido.detalles:
            if linea.perfume_id not in ids:
                continue
            tapada = False
            for o in otros:
                if o.perfume_id == linea.perfume_id and o.lote.fecha <= dia and (o.lote.fecha, o.lote.id) > (lote.fecha, lote.id):
                    tapada = True
            if not tapada:
                lineas.append(linea)
        if lineas:
            total, cobrado = pedido.parte_de(lineas)
            filas.append({"pedido": pedido, "lineas": lineas, "total": total, "cobrado": cobrado})
    return filas


def calcular(lote):
    filas = ventas_del_lote(lote)

    # El costo se recupera con lo cobrado (el dinero que ya tenemos en la mano)
    vendido = sum(f["total"] for f in filas)
    cobrado = sum(f["cobrado"] for f in filas)
    # Lo que hay que recuperar y pagar es el costo más los intereses del crédito
    costo = lote.total
    recuperado = min(cobrado, costo)
    excedente = max(cobrado - costo, 0)

    fondo = excedente * PORCENTAJE_FONDO // 100
    ganancia = excedente - fondo
    dueno1 = ganancia // 2
    dueno2 = ganancia - dueno1

    # Lo pagado al proveedor es aparte de lo recuperado: así se sabe cuánto se debe de verdad
    pagado = lote.pagado
    debe = max(costo - pagado, 0)

    return {
        "pedidos": [f["pedido"] for f in filas],
        "filas": filas,
        "costo_base": lote.costo,
        "interes": lote.interes,
        "total": lote.total,
        "vendido": vendido,
        "cobrado": cobrado,
        "por_cobrar": vendido - cobrado,
        "recuperado": recuperado,
        "pendiente": costo - recuperado,
        "avance": recuperado * 100 // costo if costo else 0,
        "pagado": pagado,
        "debe": debe,
        "avance_pago": min(pagado, costo) * 100 // costo if costo else 0,
        "pagado_completo": pagado >= costo,
        "porcentaje_fondo": PORCENTAJE_FONDO,
        "porcentaje_ganancia": 100 - PORCENTAJE_FONDO,
        "excedente": excedente,
        "fondo": fondo,
        "ganancia": ganancia,
        "dueno1": dueno1,
        "dueno2": dueno2,
    }


@lotes.route("/")
@admin_requerido
def lista():
    mensajes = {"guardado": ("Lote guardado.", "ok"), "eliminado": ("Lote eliminado.", "ok"),
                "conpagos": ("No se puede eliminar un lote que ya tiene pagos. Elimina primero sus pagos.", "error")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    filas = []
    for lote in Lote.query.order_by(Lote.fecha.desc(), Lote.id.desc()).all():
        filas.append({"lote": lote, "r": calcular(lote)})

    totales = {
        "costo": sum(f["lote"].total for f in filas),
        "debe": sum(f["r"]["debe"] for f in filas),
        "recuperado": sum(f["r"]["recuperado"] for f in filas),
        "repartible": sum(f["r"]["fondo"] + f["r"]["ganancia"] for f in filas if f["r"]["pagado_completo"]),
    }
    return render_template("admin_lotes.html", filas=filas, totales=totales, mensaje=mensaje, tipo=tipo, token=token_csrf())


@lotes.route("/<int:id>")
@admin_requerido
def detalle(id, error="", mensaje=""):
    lote = db.session.get(Lote, id)
    if lote is None:
        abort(404)
    mensajes = {"pago": ("Pago registrado.", "ok"), "pagoeliminado": ("Pago eliminado.", "ok"),
                "guardado": ("Lote guardado.", "ok"),
                "vinculado": ("Gasto asignado al lote.", "ok"), "desvinculado": ("Pago quitado del lote. Sigue como gasto normal.", "ok")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), (mensaje, "ok"))
    # Gastos de "Compra de perfumes" que se registraron antes y todavía no son de ningún lote
    sueltos = (Gasto.query.filter(Gasto.categoria == "Compra de perfumes", Gasto.lote_id.is_(None),
                             Gasto.credito_id.is_(None))
               .order_by(Gasto.fecha.desc(), Gasto.id.desc()).all())
    return render_template("admin_lote.html", lote=lote, r=calcular(lote), mensaje=mensaje, tipo=tipo,
                           error=error, sueltos=sueltos, hoy=hoy().isoformat(), token=token_csrf())


@lotes.route("/nuevo", methods=["GET", "POST"], defaults={"id": 0})
@lotes.route("/<int:id>/editar", methods=["GET", "POST"])
@admin_requerido
def formulario(id):
    lote = None
    if id > 0:
        lote = db.session.get(Lote, id)
        if lote is None:
            abort(404)

    d = {"nombre": "", "fecha": hoy().isoformat(), "costo": "", "interes_tipo": "ninguno", "interes_valor": "", "pagado": "", "perfumes": []}
    if lote:
        d = {"nombre": lote.nombre, "fecha": lote.fecha.isoformat(), "costo": lote.costo,
             "interes_tipo": "fijo" if lote.interes else "ninguno", "interes_valor": lote.interes or "",
             "perfumes": [p.id for p in lote.perfumes]}

    # Los perfumes de un socio no entran en lotes: ya tienen su propia cuenta
    disponibles = Perfume.query.filter(Perfume.socio_id.is_(None)).order_by(Perfume.marca, Perfume.nombre).all()
    error = ""

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("lotes.lista"))

        d = {"nombre": request.form.get("nombre", "").strip(), "fecha": request.form.get("fecha", "").strip(),
             "costo": request.form.get("costo", "").strip(),
             "interes_tipo": request.form.get("interes_tipo", "ninguno"),
             "interes_valor": request.form.get("interes_valor", "").strip(),
             "pagado": request.form.get("pagado", "").strip() if lote is None else "",
             "perfumes": [int(x) for x in request.form.getlist("perfumes") if x.isdigit()]}
        fecha = leer_fecha(d["fecha"])
        validos = {p.id for p in disponibles}

        # Intereses: porcentaje del costo o cantidad fija, igual que el descuento de las ventas
        costo_num = int(d["costo"]) if d["costo"].isdigit() else 0
        valor = int(d["interes_valor"]) if d["interes_valor"].isdigit() else -1
        interes = 0
        if d["interes_tipo"] == "porcentaje" and 0 <= valor <= 100:
            interes = (costo_num * valor * 2 + 100) // 200
        elif d["interes_tipo"] == "fijo" and valor >= 0:
            interes = valor
        total = costo_num + interes

        if d["nombre"] == "" or len(d["nombre"]) > 100:
            error = "Escribe el nombre del lote (máximo 100 letras)."
        elif fecha is None:
            error = "La fecha no es válida."
        elif not (d["costo"].isdigit() and int(d["costo"]) > 0):
            error = "El costo debe ser un número entero mayor a 0."
        elif d["interes_tipo"] not in ("ninguno", "porcentaje", "fijo"):
            error = "Elige un tipo de interés válido."
        elif d["interes_tipo"] != "ninguno" and valor < 0:
            error = "El interés debe ser un número entero."
        elif d["interes_tipo"] == "porcentaje" and valor > 100:
            error = "El interés no puede ser mayor al 100%."
        elif d["pagado"] != "" and not d["pagado"].isdigit():
            error = "Lo pagado al registrar debe ser un número entero (puede ser 0)."
        elif d["pagado"] != "" and int(d["pagado"]) > total:
            error = "Lo pagado no puede ser mayor al total del lote (costo más intereses)."
        elif len(d["perfumes"]) == 0:
            error = "Elige al menos un perfume del lote."
        elif any(x not in validos for x in d["perfumes"]):
            error = "Hay un perfume que no se puede agregar al lote."
        elif lote is not None and total < lote.pagado:
            error = "El total del lote no puede ser menor a lo que ya se pagó (" + str(lote.pagado) + ")."

        if error == "":
            if lote is None:
                lote = Lote()
                db.session.add(lote)
            lote.nombre = d["nombre"]
            lote.fecha = fecha
            lote.costo = int(d["costo"])
            lote.interes = interes
            # Solo se quitan los perfumes desmarcados y se agregan los nuevos (no se borra y se vuelve a crear todo)
            elegidos = list(dict.fromkeys(d["perfumes"]))
            for item in list(lote.items):
                if item.perfume_id not in elegidos:
                    lote.items.remove(item)
            ya_estan = [item.perfume_id for item in lote.items]
            for x in elegidos:
                if x not in ya_estan:
                    lote.items.append(LotePerfume(perfume_id=x))
            # Si ya se pagó algo (o todo) al comprar, queda como pago del lote y como gasto
            if id == 0 and d["pagado"].isdigit() and int(d["pagado"]) > 0:
                db.session.add(Gasto(fecha=min(fecha, hoy()), concepto="Pago de " + lote.nombre,
                                     categoria="Compra de perfumes", monto=int(d["pagado"]),
                                     nota="Pagado al registrar el lote", usuario_id=current_user.id, lote=lote))
            db.session.commit()
            return redirect(url_for("lotes.detalle", id=lote.id, msg="guardado"))

    # En qué otros lotes ya está cada perfume (para avisar al marcarlo)
    en_otros = {}
    for item in LotePerfume.query.filter(LotePerfume.lote_id != id).all():
        en_otros.setdefault(item.perfume_id, []).append(item.lote.nombre)
    return render_template("admin_lote_form.html", d=d, id=id, error=error, disponibles=disponibles, en_otros=en_otros,
                           hoy=hoy().isoformat(), token=token_csrf())


@lotes.route("/<int:id>/pago", methods=["POST"])
@admin_requerido
def nuevo_pago(id):
    lote = db.session.get(Lote, id)
    if lote is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("lotes.detalle", id=id))

    monto = request.form.get("monto", "").strip()
    fecha = leer_fecha(request.form.get("fecha", "").strip())
    nota = request.form.get("nota", "").strip()
    debe = lote.total - lote.pagado

    error = ""
    if not (monto.isdigit() and int(monto) > 0):
        error = "El pago debe ser un número entero mayor a 0."
    elif fecha is None or fecha > hoy():
        error = "La fecha del pago no es válida."
    elif int(monto) > debe:
        error = "El pago no puede ser mayor a lo que se debe del lote."
    elif len(nota) > 255:
        error = "La nota es demasiado larga (máximo 255 caracteres)."

    if error:
        return detalle(id, error=error)

    # El pago queda como gasto de "Compra de perfumes": así el dashboard cuenta la plata cuando de verdad sale
    pago = Gasto(fecha=fecha, concepto="Pago de " + lote.nombre, categoria="Compra de perfumes",
                 monto=int(monto), nota=nota or None, usuario_id=current_user.id, lote_id=lote.id)
    db.session.add(pago)
    db.session.commit()
    return redirect(url_for("lotes.detalle", id=id, msg="pago"))


@lotes.route("/<int:id>/vincular/<int:gasto_id>", methods=["POST"])
@admin_requerido
def vincular(id, gasto_id):
    lote = db.session.get(Lote, id)
    gasto = db.session.get(Gasto, gasto_id)
    if lote is None or gasto is None:
        abort(404)
    if not token_valido():
        return redirect(url_for("lotes.detalle", id=id))
    if gasto.categoria != "Compra de perfumes" or gasto.lote_id is not None:
        return detalle(id, error="Ese gasto no se puede asignar a un lote.")
    if gasto.monto > lote.total - lote.pagado:
        return detalle(id, error="Ese gasto es mayor a lo que se debe de este lote.")
    gasto.lote_id = lote.id
    db.session.commit()
    return redirect(url_for("lotes.detalle", id=id, msg="vinculado"))


@lotes.route("/<int:id>/pago/<int:gasto_id>/desvincular", methods=["POST"])
@admin_requerido
def desvincular(id, gasto_id):
    if not token_valido():
        return redirect(url_for("lotes.detalle", id=id))
    pago = db.session.get(Gasto, gasto_id)
    if pago is None or pago.lote_id != id:
        abort(404)
    pago.lote_id = None
    db.session.commit()
    return redirect(url_for("lotes.detalle", id=id, msg="desvinculado"))


@lotes.route("/<int:id>/pago/<int:gasto_id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar_pago(id, gasto_id):
    if not token_valido():
        return redirect(url_for("lotes.detalle", id=id))
    pago = db.session.get(Gasto, gasto_id)
    if pago is None or pago.lote_id != id:
        abort(404)
    db.session.delete(pago)
    db.session.commit()
    return redirect(url_for("lotes.detalle", id=id, msg="pagoeliminado"))


@lotes.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("lotes.lista"))
    lote = db.session.get(Lote, id)
    if lote is None:
        abort(404)
    if lote.pagos:
        return redirect(url_for("lotes.lista", msg="conpagos"))
    db.session.delete(lote)
    db.session.commit()
    return redirect(url_for("lotes.lista", msg="eliminado"))
