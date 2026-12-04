from flask import Blueprint, render_template, request, redirect, url_for, abort
from flask_login import current_user
from app.auth import admin_requerido, admin_o_socio
from app.database import db
from app.models import Socio, Perfume, Pedido, DetallePedido, Usuario
from app.seguridad import token_csrf, token_valido

socio = Blueprint("socio", __name__, url_prefix="/admin/socio")

# El reparto es fijo: 50% para el socio y 50% para Noir. No se puede cambiar desde la página.
PORCENTAJE_SOCIO = 50


def calcular(datos_socio):
    # Ventas que incluyen perfumes del socio (una venta puede traer varios decants)
    pedidos = (Pedido.query
               .join(DetallePedido, DetallePedido.pedido_id == Pedido.id)
               .join(Perfume, DetallePedido.perfume_id == Perfume.id)
               .filter(Perfume.socio_id == datos_socio.id, ~Pedido.credito.has())
               .order_by(Pedido.fecha.desc()).distinct().all())
    filas = []
    for p in pedidos:
        lineas = [l for l in p.detalles if l.perfume is not None and l.perfume.socio_id == datos_socio.id]
        total, cobrado = p.parte_de(lineas)
        filas.append({"pedido": p, "lineas": lineas, "total": total, "cobrado": cobrado})

    # El capital se recupera con lo cobrado (el dinero que ya tenemos en la mano)
    vendido = sum(f["total"] for f in filas)
    cobrado = sum(f["cobrado"] for f in filas)
    capital = datos_socio.capital
    recuperado = min(cobrado, capital)
    excedente = max(cobrado - capital, 0)

    # Lo que sobra después de recuperar el capital se reparte según el porcentaje del socio
    parte_socio = excedente * PORCENTAJE_SOCIO // 100
    parte_noir = excedente - parte_socio
    dueno1 = parte_noir // 2
    dueno2 = parte_noir - dueno1

    return {
        "pedidos": pedidos,
        "filas": filas,
        "porcentaje": PORCENTAJE_SOCIO,
        "porcentaje_noir": 100 - PORCENTAJE_SOCIO,
        "vendido": vendido,
        "cobrado": cobrado,
        "por_cobrar": vendido - cobrado,
        "recuperado": recuperado,
        "pendiente": capital - recuperado,
        "avance": recuperado * 100 // capital if capital else 0,
        "excedente": excedente,
        "parte_socio": parte_socio,
        "parte_noir": parte_noir,
        "dueno1": dueno1,
        "dueno2": dueno2,
        "socio_total": recuperado + parte_socio,
    }


@socio.route("/")
@admin_o_socio
def inicio():
    # El socio va directo a su pantalla; el admin ve la lista de todos los socios
    if current_user.rol == "socio":
        if current_user.socio_id is None:
            return render_template("admin_socio_sin.html")
        return redirect(url_for("socio.detalle", id=current_user.socio_id))

    mensajes = {"guardado": ("Socio guardado.", "ok"), "eliminado": ("Socio eliminado. Sus perfumes pasan a ser de Noir.", "ok")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    filas = []
    for s in Socio.query.order_by(Socio.nombre).all():
        r = calcular(s)
        perfumes = Perfume.query.filter_by(socio_id=s.id).count()
        filas.append({"socio": s, "r": r, "perfumes": perfumes})
    return render_template("admin_socios.html", filas=filas, mensaje=mensaje, tipo=tipo, token=token_csrf())


@socio.route("/<int:id>")
@admin_o_socio
def detalle(id):
    # Un socio solo puede ver su propia pantalla
    if current_user.rol == "socio" and current_user.socio_id != id:
        abort(403)
    datos_socio = db.session.get(Socio, id)
    if datos_socio is None:
        abort(404)
    resumen = calcular(datos_socio)
    perfumes = Perfume.query.filter_by(socio_id=id).order_by(Perfume.nombre).all()
    return render_template("admin_socio.html", socio=datos_socio, r=resumen, perfumes=perfumes,
                           solo_ver=(current_user.rol == "socio"))


@socio.route("/nuevo", methods=["GET", "POST"], defaults={"id": 0})
@socio.route("/<int:id>/editar", methods=["GET", "POST"])
@admin_requerido
def formulario(id):
    datos_socio = None
    if id > 0:
        datos_socio = db.session.get(Socio, id)
        if datos_socio is None:
            abort(404)

    d = {"nombre": "", "capital": ""}
    if datos_socio:
        d = {"nombre": datos_socio.nombre, "capital": datos_socio.capital}

    error = ""
    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("socio.inicio"))

        d = {"nombre": request.form.get("nombre", "").strip(),
             "capital": request.form.get("capital", "").strip()}

        if d["nombre"] == "" or len(d["nombre"]) > 100:
            error = "Escribe el nombre del socio (máximo 100 letras)."
        elif not d["capital"].isdigit() or int(d["capital"]) <= 0:
            error = "El capital debe ser un número entero mayor a 0."

        if error == "":
            if datos_socio is None:
                datos_socio = Socio()
                db.session.add(datos_socio)
            datos_socio.nombre = d["nombre"]
            datos_socio.capital = int(d["capital"])
            datos_socio.porcentaje = PORCENTAJE_SOCIO
            db.session.commit()
            return redirect(url_for("socio.inicio", msg="guardado"))

    return render_template("admin_socio_form.html", d=d, id=id, error=error, token=token_csrf())


@socio.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("socio.inicio"))
    datos_socio = db.session.get(Socio, id)
    if datos_socio is None:
        abort(404)
    # Sus perfumes y su cuenta quedan sin socio (la base lo hace sola con SET NULL)
    Perfume.query.filter_by(socio_id=id).update({"socio_id": None})
    Usuario.query.filter_by(socio_id=id).update({"socio_id": None})
    db.session.delete(datos_socio)
    db.session.commit()
    return redirect(url_for("socio.inicio", msg="eliminado"))
