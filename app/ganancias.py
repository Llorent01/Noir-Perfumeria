import calendar
from datetime import date
from sqlalchemy import func
from app.database import db
from app.lotes import calcular as calcular_lote, PORCENTAJE_FONDO
from app.models import Lote, Socio, Credito, Retiro
from app.socio import calcular as calcular_socio, PORCENTAJE_SOCIO
from app.creditos import CAT_COMPRA
from app.retiros import nombres_duenos
from app.utilidades import hoy

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]


def fin_de_mes(anio, mes):
    return date(anio, mes, calendar.monthrange(anio, mes)[1])


def eventos_de(filas):
    """Lo que se fue cobrando de unas ventas: (fecha del abono, lo que le toca a esos perfumes)."""
    eventos = []
    for f in filas:
        pedido = f["pedido"]
        for abono in pedido.abonos:
            eventos.append((abono.fecha.date(), pedido.parte_de_monto(f["lineas"], abono.monto)))
    return eventos


def fecha_pago_completo(pagos, total):
    """Día en que lo pagado llegó al total (None si todavía no)."""
    acumulado = 0
    for g in sorted(pagos, key=lambda g: (g.fecha, g.id)):
        acumulado += g.monto
        if acumulado >= total:
            return g.fecha
    return None


def mitades(ganancia):
    primero = ganancia // 2
    return primero, ganancia - primero


def reparto_fondo(excedente):
    return mitades(excedente - excedente * PORCENTAJE_FONDO // 100)


def reparto_socio(excedente):
    return mitades(excedente - excedente * PORCENTAJE_SOCIO // 100)


def fuentes():
    """Lotes, créditos y socios con lo que se fue cobrando, lo que hay que recuperar y desde cuándo se libera."""
    lista = []
    for lote in Lote.query.all():
        libera = fecha_pago_completo(lote.pagos, lote.total) if lote.total > 0 else date.min
        lista.append({"eventos": eventos_de(calcular_lote(lote)["filas"]), "base": lote.total,
                      "reparto": reparto_fondo, "libera": libera})
    for s in Socio.query.all():
        lista.append({"eventos": eventos_de(calcular_socio(s)["filas"]), "base": s.capital,
                      "reparto": reparto_socio, "libera": date.min})
    for c in Credito.query.all():
        base = c.costo + c.envio + c.interes
        if c.fuente == "noir":
            libera = date.min
        else:
            pagos = [g for g in c.gastos if g.categoria == CAT_COMPRA]
            libera = fecha_pago_completo(pagos, c.costo + c.interes)
        eventos = [(a.fecha.date(), a.monto) for a in c.pedido.abonos]
        lista.append({"eventos": eventos, "base": base, "reparto": reparto_fondo, "libera": libera})
    return lista


def liberado(fuente, hasta):
    """Ganancia de cada dueño que ya se podía repartir al final de un día."""
    if fuente["libera"] is None or fuente["libera"] > hasta:
        return 0, 0
    cobrado = sum(m for d, m in fuente["eventos"] if d <= hasta)
    return fuente["reparto"](max(cobrado - fuente["base"], 0))


def ganancias_por_mes(cantidad=12, solo_actual=False):
    """Lo que le tocó a cada dueño en cada mes y si ya lo retiró.
    Los retiros se van descontando de los meses más antiguos primero.
    Con solo_actual solo queda el mes de hoy, y cuenta solo lo retirado en este mes."""
    lista = fuentes()
    fechas = [d for f in lista for d, _ in f["eventos"]] + [f["libera"] for f in lista if f["libera"] not in (None, date.min)]
    if not fechas:
        return []

    hoy_ = hoy()
    anio, mes = min(fechas).year, min(fechas).month
    meses = []
    while (anio, mes) <= (hoy_.year, hoy_.month):
        meses.append((anio, mes))
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)

    previo = {1: 0, 2: 0}
    filas = []
    for anio, mes in meses:
        actual = {1: 0, 2: 0}
        for f in lista:
            d1, d2 = liberado(f, fin_de_mes(anio, mes))
            actual[1] += d1
            actual[2] += d2
        filas.append({"anio": anio, "mes": MESES[mes - 1] + " " + str(anio),
                      "ganancia": {n: actual[n] - previo[n] for n in (1, 2)}})
        previo = actual

    consulta = db.session.query(Retiro.dueno, func.sum(Retiro.monto))
    if solo_actual:
        filas = filas[-1:]
        consulta = consulta.filter(Retiro.fecha >= hoy_.replace(day=1))
    retirado = {1: 0, 2: 0}
    for dueno, total in consulta.group_by(Retiro.dueno).all():
        retirado[dueno] = int(total or 0)

    # Cada mes se llena con lo retirado, empezando por el más antiguo
    for fila in filas:
        fila["retiro"] = {}
        for n in (1, 2):
            ganancia = max(fila["ganancia"][n], 0)
            cubierto = min(retirado[n], ganancia)
            retirado[n] -= cubierto
            pendiente = ganancia - cubierto
            if ganancia == 0:
                estado = "ninguna"
            elif pendiente == 0:
                estado = "retirado"
            elif cubierto > 0:
                estado = "parcial"
            else:
                estado = "pendiente"
            fila["retiro"][n] = {"retirado": cubierto, "pendiente": pendiente, "estado": estado}
    return list(reversed(filas))[:cantidad]
