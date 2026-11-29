from flask import Blueprint, render_template, request, redirect, url_for
from app.auth import admin_requerido
from app.database import db
from app.models import Socio, Perfume, Pedido, DetallePedido
from app.seguridad import token_csrf, token_valido

socio = Blueprint("socio", __name__, url_prefix="/admin/socio")

# El reparto es fijo: 50% para el socio y 50% para Noir. No se puede cambiar desde la página.
PORCENTAJE_SOCIO = 50


def calcular(datos_socio):
    # Ventas de los perfumes del socio (una venta = un perfume)
    pedidos = (Pedido.query
               .join(DetallePedido, DetallePedido.pedido_id == Pedido.id)
               .join(Perfume, DetallePedido.perfume_id == Perfume.id)
               .filter(Perfume.es_socio == 1)
               .order_by(Pedido.fecha.desc()).all())

    # El capital se recupera con lo cobrado (el dinero que ya tenemos en la mano)
    vendido = sum(p.total for p in pedidos)
    cobrado = sum(p.abonado for p in pedidos)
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
@admin_requerido
def inicio():
    datos_socio = Socio.query.first()
    resumen = calcular(datos_socio) if datos_socio else None
    perfumes = Perfume.query.filter_by(es_socio=1).order_by(Perfume.nombre).all()

    mensajes = {"guardado": ("Datos del socio guardados.", "ok")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))

    d = {"nombre": "", "capital": ""}
    if datos_socio:
        d = {"nombre": datos_socio.nombre, "capital": datos_socio.capital}

    return render_template("admin_socio.html", socio=datos_socio, r=resumen, perfumes=perfumes,
                           d=d, error="", mensaje=mensaje, tipo=tipo, token=token_csrf())


@socio.route("/guardar", methods=["POST"])
@admin_requerido
def guardar():
    if not token_valido():
        return redirect(url_for("socio.inicio"))

    d = {"nombre": request.form.get("nombre", "").strip(),
         "capital": request.form.get("capital", "").strip()}

    error = ""
    if d["nombre"] == "" or len(d["nombre"]) > 100:
        error = "Escribe el nombre del socio (máximo 100 letras)."
    elif not d["capital"].isdigit() or int(d["capital"]) <= 0:
        error = "El capital debe ser un número entero mayor a 0."

    if error == "":
        datos_socio = Socio.query.first()
        if datos_socio is None:
            datos_socio = Socio()
            db.session.add(datos_socio)
        datos_socio.nombre = d["nombre"]
        datos_socio.capital = int(d["capital"])
        datos_socio.porcentaje = PORCENTAJE_SOCIO
        db.session.commit()
        return redirect(url_for("socio.inicio", msg="guardado"))

    datos_socio = Socio.query.first()
    resumen = calcular(datos_socio) if datos_socio else None
    perfumes = Perfume.query.filter_by(es_socio=1).order_by(Perfume.nombre).all()
    return render_template("admin_socio.html", socio=datos_socio, r=resumen, perfumes=perfumes,
                           d=d, error=error, mensaje="", tipo="ok", token=token_csrf())
