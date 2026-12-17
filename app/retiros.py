from datetime import date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, abort
from flask_login import current_user
from sqlalchemy import func
from app.auth import admin_requerido
from app.database import db
from app.lotes import calcular as calcular_lote
from app.creditos import calcular as calcular_credito
from app.socio import calcular as calcular_socio
from app.models import Lote, Socio, Retiro, Credito, Usuario
from app.finanzas import resumen as resumen_dinero
from app.seguridad import token_csrf, token_valido
from app.utilidades import leer_fecha, hoy

retiros = Blueprint("retiros", __name__, url_prefix="/admin/retiros")

def nombres_duenos():
    """Los dos dueños son los dos administradores: el primero (el principal) es el dueño 1 y el segundo el dueño 2."""
    admins = Usuario.query.filter_by(rol="admin").order_by(Usuario.id).limit(2).all()
    nombres = {1: "Dueño 1", 2: "Dueño 2"}
    for n, admin in enumerate(admins, start=1):
        nombres[n] = admin.nombre
    return nombres


def dueno_de(usuario):
    """1 o 2 si el usuario es uno de los dos dueños; None si no lo es."""
    admins = Usuario.query.filter_by(rol="admin").order_by(Usuario.id).limit(2).all()
    for n, admin in enumerate(admins, start=1):
        if admin.id == usuario.id:
            return n
    return None


def cuentas():
    """Lo que le ha tocado a cada dueño, lo que ya sacó y lo que puede sacar ahora."""
    de_lotes = {1: 0, 2: 0}
    de_socios = {1: 0, 2: 0}
    fondo = 0
    retenido = 0

    for lote in Lote.query.all():
        r = calcular_lote(lote)
        if r["pagado_completo"]:
            de_lotes[1] += r["dueno1"]
            de_lotes[2] += r["dueno2"]
            fondo += r["fondo"]
        else:
            retenido += r["fondo"] + r["ganancia"]

    # La mitad de Noir en las ganancias de los socios también es de los dos dueños
    de_los_socios = 0  # lo que se les debe a los socios (su capital y su parte)
    for s in Socio.query.all():
        r = calcular_socio(s)
        de_socios[1] += r["dueno1"]
        de_socios[2] += r["dueno2"]
        de_los_socios += r["socio_total"]

    # Las ganancias de los créditos de clientes se reparten igual que las de los lotes
    de_creditos = {1: 0, 2: 0}
    for credito in Credito.query.all():
        r = calcular_credito(credito)
        if r["pagado_completo"]:
            de_creditos[1] += r["dueno1"]
            de_creditos[2] += r["dueno2"]
            fondo += r["fondo"]
        else:
            retenido += r["fondo"] + r["ganancia"]

    sacado = {1: 0, 2: 0}
    for dueno, total in db.session.query(Retiro.dueno, func.sum(Retiro.monto)).group_by(Retiro.dueno).all():
        sacado[dueno] = int(total or 0)

    # Solo se puede retirar de la plata que de verdad hay en mano, dejando aparte
    # lo de los socios, el fondo de Noir y lo retenido por lotes con deuda
    resumen_mano = resumen_dinero()
    en_mano = resumen_mano["en_mano"]
    reservado = de_los_socios + fondo + retenido
    libre = max(en_mano - reservado, 0)
    # Lo libre se reparte por igual entre los dos dueños. Se cuenta también lo que ya
    # sacaron, para que la mitad de cada uno no cambie cuando el otro retira.
    libre_inicial = max(en_mano + sacado[1] + sacado[2] - reservado, 0)
    mitad = {1: libre_inicial // 2, 2: libre_inicial - libre_inicial // 2}

    # Para retirar solo cuenta la ganancia de este mes (ya con el capital del socio y el
    # de Noir recuperados) y lo que ya se retiró este mes
    from app.ganancias import ganancias_por_mes  # aquí adentro porque ganancias también importa retiros
    mes = ganancias_por_mes(solo_actual=True)
    ganancia_mes = {n: max(mes[0]["ganancia"][n], 0) for n in (1, 2)} if mes else {1: 0, 2: 0}
    retirado_mes = {1: 0, 2: 0}
    desde = hoy().replace(day=1)
    for dueno, total in (db.session.query(Retiro.dueno, func.sum(Retiro.monto))
                         .filter(Retiro.fecha >= desde).group_by(Retiro.dueno).all()):
        retirado_mes[dueno] = int(total or 0)

    nombres = nombres_duenos()
    filas = []
    for n in (1, 2):
        total = de_lotes[n] + de_socios[n] + de_creditos[n]
        disponible = max(total - sacado[n], 0)
        disponible_mes = max(ganancia_mes[n] - retirado_mes[n], 0)
        # Lo que no se retira durante el mes pasa solo a ser capital de Noir
        a_capital = max((total - ganancia_mes[n]) - (sacado[n] - retirado_mes[n]), 0)
        filas.append({"dueno": n, "nombre": nombres[n], "lotes": de_lotes[n], "socios": de_socios[n],
                      "creditos": de_creditos[n],
                      "total": total, "retirado": sacado[n], "disponible": disponible,
                      "ganancia_mes": ganancia_mes[n], "retirado_mes": retirado_mes[n],
                      "disponible_mes": disponible_mes, "a_capital": a_capital,
                      "parte_libre": mitad[n],
                      "puede_retirar": max(min(disponible_mes, mitad[n] - sacado[n]), 0)})
    return {"filas": filas, "fondo": fondo, "retenido": retenido,
            "a_capital": sum(f["a_capital"] for f in filas),
            "en_mano": en_mano, "por_cobrar": resumen_mano["por_cobrar"], "socios": de_los_socios, "reservado": reservado, "libre": libre}


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def aviso_cierre(c):
    """Hasta cuándo se puede retirar la ganancia del mes antes de que pase a capital de Noir."""
    hoy_ = hoy()
    if hoy_.month == 12:
        primero_siguiente = date(hoy_.year + 1, 1, 1)
    else:
        primero_siguiente = date(hoy_.year, hoy_.month + 1, 1)
    ultimo = primero_siguiente - timedelta(days=1)
    dias = (ultimo - hoy_).days
    if dias == 0:
        cuando = "Hoy es el último día"
    elif dias == 1:
        cuando = "Falta 1 día"
    else:
        cuando = "Faltan " + str(dias) + " días"
    return {"mes": MESES[hoy_.month - 1],
            "limite": str(ultimo.day) + " de " + MESES[ultimo.month - 1],
            "siguiente": "1 de " + MESES[primero_siguiente.month - 1],
            "cuando": cuando, "urgente": dias <= 5,
            "filas": [{"nombre": f["nombre"], "disponible": f["puede_retirar"]} for f in c["filas"]]}


def barra_en_mano(c):
    """Cómo se reparte el dinero en mano: socios, lo que cada dueño puede sacar ahora y lo que se queda en Noir."""
    nombres = nombres_duenos()
    puede = [f["puede_retirar"] for f in c["filas"]]
    noir = max(c["en_mano"] - c["socios"] - sum(puede), 0)
    partes = [
        {"nombre": "Socios", "valor": c["socios"], "clase": "socios"},
        {"nombre": "Puede retirar " + nombres[1], "valor": puede[0], "clase": "d1"},
        {"nombre": "Puede retirar " + nombres[2], "valor": puede[1], "clase": "d2"},
        {"nombre": "Se queda en Noir", "valor": noir, "clase": "capital"},
    ]
    total = sum(p["valor"] for p in partes)
    for p in partes:
        p["porcentaje"] = round(p["valor"] * 100 / total, 1) if total else 0
    return partes


@retiros.route("/", methods=["GET", "POST"])
@admin_requerido
def inicio():
    c = cuentas()
    disponible = {f["dueno"]: f["disponible_mes"] for f in c["filas"]}
    puede = {f["dueno"]: f["puede_retirar"] for f in c["filas"]}
    # Cada dueño solo puede retirar su propia plata
    mi_dueno = dueno_de(current_user)
    d = {"dueno": str(mi_dueno or 1), "monto": "", "fecha": hoy().isoformat(), "nota": ""}
    error = ""
    # Desde "Ganancias por mes" se llega con el retiro ya medio lleno
    if request.method == "GET":
        for campo in ("monto", "nota"):
            d[campo] = request.args.get(campo, d[campo])[:255]

    if request.method == "POST":
        if not token_valido():
            return redirect(url_for("retiros.inicio"))
        d = {campo: request.form.get(campo, "").strip() for campo in d}
        fecha = leer_fecha(d["fecha"])

        if mi_dueno is None or d["dueno"] != str(mi_dueno):
            error = "Solo puedes registrar tus propios retiros."
        elif not (d["monto"].isdigit() and int(d["monto"]) > 0):
            error = "El monto debe ser un número entero mayor a 0."
        elif int(d["monto"]) > disponible[int(d["dueno"])]:
            error = "No puede retirar más de lo que tiene disponible."
        elif int(d["monto"]) > puede[int(d["dueno"])]:
            error = "No hay tanto dinero libre en mano. Cada dueño puede sacar la mitad de lo libre; lo de los socios y el capital de Noir se queda."
        elif fecha is None or fecha > hoy():
            error = "La fecha no es válida."
        elif len(d["nota"]) > 255:
            error = "La nota es demasiado larga (máximo 255 caracteres)."

        if error == "":
            db.session.add(Retiro(fecha=fecha, dueno=int(d["dueno"]), monto=int(d["monto"]),
                                  nota=d["nota"] or None, usuario_id=current_user.id))
            db.session.commit()
            return redirect(url_for("retiros.inicio", msg="guardado"))

    mensajes = {"guardado": ("Retiro registrado.", "ok"), "eliminado": ("Retiro eliminado.", "ok")}
    mensaje, tipo = mensajes.get(request.args.get("msg"), ("", "ok"))
    historial = Retiro.query.order_by(Retiro.fecha.desc(), Retiro.id.desc()).all()
    return render_template("admin_retiros.html", c=c, aviso=aviso_cierre(c), d=d, error=error, historial=historial, nombres=nombres_duenos(), mi_dueno=mi_dueno,
                           mensaje=mensaje, tipo=tipo, hoy=hoy().isoformat(), token=token_csrf(),
                           total_retirado=sum(r.monto for r in historial), barra=barra_en_mano(c))


@retiros.route("/<int:id>/eliminar", methods=["POST"])
@admin_requerido
def eliminar(id):
    if not token_valido():
        return redirect(url_for("retiros.inicio"))
    retiro = db.session.get(Retiro, id)
    if retiro is None:
        abort(404)
    # Un retiro solo lo puede borrar el dueño al que pertenece
    if retiro.dueno != dueno_de(current_user):
        abort(403)
    db.session.delete(retiro)
    db.session.commit()
    return redirect(url_for("retiros.inicio", msg="eliminado"))
