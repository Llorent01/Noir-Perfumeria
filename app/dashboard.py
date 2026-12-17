from datetime import date
from flask import Blueprint, render_template, request
from app import finanzas
from app.creditos import resumen_creditos
from app.models import Socio
from app.retiros import cuentas, aviso_cierre
from app.socio import calcular as calcular_socio
from app.ganancias import ganancias_por_mes
from flask_login import current_user
from app.retiros import nombres_duenos, dueno_de
from app.auth import admin_requerido
from app.utilidades import leer_fecha, respuesta_csv, hoy

dashboard = Blueprint("dashboard", __name__, url_prefix="/admin")


def reparto_en_mano(en_mano):
    """De la plata que hay en mano, cuánto le toca a cada cosa: ganancias de cada dueño, socios y capital de Noir."""
    c = cuentas()
    socios = sum(calcular_socio(s)["socio_total"] for s in Socio.query.all())
    ganancias = [f["disponible_mes"] for f in c["filas"]]
    capital = en_mano - sum(ganancias) - socios
    partes = [
        {"nombre": "Ganancia de " + c["filas"][0]["nombre"], "valor": ganancias[0], "nota": "Lo que puede retirar ahora (ya descontando lo que sacó)", "clase": "d1"},
        {"nombre": "Ganancia de " + c["filas"][1]["nombre"], "valor": ganancias[1], "nota": "Lo que puede retirar ahora (ya descontando lo que sacó)", "clase": "d2"},
        {"nombre": "Socios", "valor": socios, "nota": "Capital recuperado y ganancia que les corresponde por sus perfumes", "clase": "socios"},
        {"nombre": "Capital de Noir", "valor": capital, "nota": "Reinversión y gastos del negocio, más lo que los dueños no retiraron en meses anteriores", "clase": "capital"},
    ]
    total_positivo = sum(p["valor"] for p in partes if p["valor"] > 0)
    for p in partes:
        p["porcentaje"] = p["valor"] * 100 // total_positivo if total_positivo and p["valor"] > 0 else 0
    return {"partes": partes, "retenido": c["retenido"], "fondo": c["fondo"]}


def puntos_linea(valores, ancho=120, alto=32):
    """Convierte una lista de valores en los puntos de una línea para las mini-gráficas."""
    if len(valores) < 2:
        return ""
    mayor, menor = max(valores), min(valores)
    paso = ancho / (len(valores) - 1)
    puntos = []
    for i, v in enumerate(valores):
        y = alto / 2 if mayor == menor else (alto - 3) - (v - menor) * (alto - 6) / (mayor - menor)
        puntos.append(f"{round(i * paso, 1)},{round(y, 1)}")
    return " ".join(puntos)


@dashboard.route("/")
@admin_requerido
def inicio():
    meses = finanzas.resumen_mensual(12)
    resumen_lotes = finanzas.resumen_lotes()
    # La tabla llega solo hasta el mes más antiguo que tuvo movimiento (mínimo 2 meses)
    con_datos = [i for i, m in enumerate(meses) if m["vendido"] or m["cobrado"] or m["gastos"]]
    hasta = max(con_datos) + 1 if con_datos else 2
    visibles = meses[:max(hasta, 2)]
    resumen = finanzas.resumen()
    return render_template(
        "admin_dashboard.html",
        r=resumen,
        aviso=aviso_cierre(cuentas()),
        reparto=reparto_en_mano(resumen["en_mano"]),
        ganancias_mes=ganancias_por_mes(solo_actual=True),
        duenos=nombres_duenos(),
        mi_dueno=dueno_de(current_user),
        meses=visibles,
        # últimos 6 meses (del más viejo al de hoy) para las mini-gráficas
        tendencias={campo: puntos_linea([m[campo] for m in reversed(meses[:6])])
                    for campo in ("vendido", "cobrado", "gastos")},
        lotes=resumen_lotes,
        creditos=resumen_creditos(),
        comparativo=finanzas.comparativo(meses),
        grafico=finanzas.grafico_mensual(6),
        categorias=finanzas.gastos_por_categoria(),
        mas_vendidos=finanzas.perfumes_mas_vendidos(5),
        deudas=finanzas.mayores_deudas(5),
        ventas=finanzas.ultimas_ventas(5),
        movimientos=finanzas.movimientos()[:8],
        hoy=hoy(),
    )


def filtros_historial(args):
    tipo = args.get("tipo", "todos")
    if tipo not in ("todos", "ingresos", "gastos"):
        tipo = "todos"
    desde = leer_fecha(args.get("desde", ""))
    hasta = leer_fecha(args.get("hasta", ""))
    buscar = args.get("buscar", "").strip()
    return tipo, desde, hasta, buscar


@dashboard.route("/historial")
@admin_requerido
def historial():
    tipo, desde, hasta, buscar = filtros_historial(request.args)
    lista = finanzas.movimientos(desde, hasta, tipo, buscar)
    return render_template("admin_historial.html", movimientos=lista, totales=finanzas.totales_movimientos(lista),
                           tipo=tipo, buscar=buscar,
                           desde=desde.isoformat() if desde else "", hasta=hasta.isoformat() if hasta else "")


@dashboard.route("/historial.csv")
@admin_requerido
def historial_csv():
    tipo, desde, hasta, buscar = filtros_historial(request.args)
    lista = finanzas.movimientos(desde, hasta, tipo, buscar)
    filas = []
    for m in lista:
        filas.append([m["fecha"].strftime("%d/%m/%Y %H:%M" if m["con_hora"] else "%d/%m/%Y"),
                      "Ingreso" if m["tipo"] == "ingreso" else "Gasto", m["categoria"], m["concepto"],
                      m["detalle"], m["monto"] if m["tipo"] == "ingreso" else -m["monto"]])
    t = finanzas.totales_movimientos(lista)
    filas.append([])
    filas.append(["", "", "", "Total ingresos", "", t["ingresos"]])
    filas.append(["", "", "", "Total gastos", "", -t["gastos"]])
    filas.append(["", "", "", "Balance", "", t["neto"]])
    return respuesta_csv("historial_" + hoy().strftime("%Y%m%d") + ".csv",
                         ["Fecha", "Tipo", "Categoría", "Concepto", "Detalle", "Monto"], filas)


@dashboard.route("/mensual.csv")
@admin_requerido
def mensual_csv():
    filas = []
    for m in finanzas.resumen_mensual(12):
        filas.append([m["mes"], m["ventas"], m["vendido"], m["cobrado"], m["gastos"], m["resultado"]])
    return respuesta_csv("resumen_mensual_" + hoy().strftime("%Y%m%d") + ".csv",
                         ["Mes", "Ventas", "Vendido", "Cobrado", "Gastos", "Resultado (cobrado - gastos)"], filas)
