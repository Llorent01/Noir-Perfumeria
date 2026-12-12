from conftest import TOKEN
from app.database import db
from app.models import Credito, Pedido, Gasto, Abono, Socio, Retiro
from app.creditos import calcular, resumen_creditos
from app.finanzas import resumen
from app.retiros import cuentas


def crear(cliente, perfume, **cambios):
    cambios.setdefault("cliente", cliente)
    # Ejemplo de Jose: una 9PM en 240.000, inicial de 120.000 que es lo que cuesta al por mayor
    datos = {"token": TOKEN, "perfume_id": str(perfume.id), "ml": "100", "precio": "240000",
             "inicial": "120000", "costo": "120000", "envio": "15000", "fuente": "noir", "fecha": "2026-11-20"}
    datos.update(cambios)
    return datos


def test_credito_con_plata_de_noir(admin_cliente, perfume):
    r = admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    assert "/admin/creditos/" in r.headers["Location"]
    c = Credito.query.one()
    p = c.pedido
    assert p.total == 240000 and p.abonado == 120000 and p.debe == 120000 and p.cliente_nombre == "Laura"
    # La compra y el envío salen de la caja de Noir como gastos
    assert sorted((g.categoria, g.monto) for g in c.gastos) == [("Compra de perfumes", 120000), ("Envíos y transporte", 15000)]
    res = resumen()
    assert res["en_mano"] == 120000 - 120000 - 15000
    r = calcular(c)
    assert r["a_recuperar"] == 135000 and r["ganancia_total"] == 105000
    assert r["excedente"] == 0 and r["debe_prestamista"] == 0 and r["pendiente"] == 15000


def test_la_ganancia_empieza_despues_de_recuperar_el_costo(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    c = Credito.query.one()
    admin_cliente.post(f"/admin/creditos/{c.id}/cuota", data={"token": TOKEN, "monto": "35000", "fecha": "2026-11-25"})
    r = calcular(c)
    assert r["recuperado"] == 135000 and r["excedente"] == 20000
    assert r["fondo"] == 10000 and r["ganancia"] == 10000 and r["dueno1"] + r["dueno2"] == 10000
    # Una cuota mayor a lo que debe el cliente no se acepta
    html = admin_cliente.post(f"/admin/creditos/{c.id}/cuota", data={"token": TOKEN, "monto": "999999", "fecha": "2026-11-25"}).get_data(as_text=True)
    assert "no puede ser mayor" in html


def test_credito_con_prestamo_es_deuda_hasta_que_se_paga(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Marta", perfume, fuente="addi", interes_tipo="porcentaje", interes_valor="10"))
    c = Credito.query.one()
    assert c.interes == 12000 and [g.categoria for g in c.gastos] == ["Compra de perfumes"][:0] + ["Envíos y transporte"]
    r = calcular(c)
    # El perfume no salió de la caja: se debe a Addi (costo más intereses)
    assert r["debe_prestamista"] == 132000 and r["a_recuperar"] == 147000
    assert resumen()["gastos"] == 15000
    admin_cliente.post(f"/admin/creditos/{c.id}/pago", data={"token": TOKEN, "monto": "100000", "fecha": "2026-11-26"})
    assert calcular(c)["debe_prestamista"] == 32000 and resumen()["gastos"] == 115000
    assert "no puede ser mayor" in admin_cliente.post(f"/admin/creditos/{c.id}/pago", data={"token": TOKEN, "monto": "50000", "fecha": "2026-11-26"}).get_data(as_text=True)
    # Un crédito con Noir no tiene pagos al prestamista
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Ana", perfume))
    otro = Credito.query.filter_by(fuente="noir").one()
    assert admin_cliente.post(f"/admin/creditos/{otro.id}/pago", data={"token": TOKEN, "monto": "1", "fecha": "2026-11-26"}).status_code == 404


def test_ganancia_retenida_hasta_pagar_al_prestamista(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Marta", perfume, fuente="nu", inicial="240000"))
    c = Credito.query.one()
    assert calcular(c)["excedente"] > 0 and not calcular(c)["pagado_completo"]
    assert cuentas()["retenido"] > 0 and cuentas()["filas"][0]["creditos"] == 0
    admin_cliente.post(f"/admin/creditos/{c.id}/pago", data={"token": TOKEN, "monto": "120000", "fecha": "2026-11-26"})
    assert calcular(c)["pagado_completo"]
    filas = cuentas()["filas"]
    assert filas[0]["creditos"] + filas[1]["creditos"] == calcular(c)["ganancia"] > 0


def test_corregir_costos_ajusta_los_gastos(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    c = Credito.query.one()
    admin_cliente.post(f"/admin/creditos/{c.id}/costos", data={"token": TOKEN, "costo": "130000", "envio": "0"})
    db.session.refresh(c)
    assert [(g.categoria, g.monto) for g in c.gastos] == [("Compra de perfumes", 130000)]
    admin_cliente.post(f"/admin/creditos/{c.id}/costos", data={"token": TOKEN, "costo": "130000", "envio": "20000"})
    db.session.refresh(c)
    assert sorted(g.monto for g in c.gastos) == [20000, 130000]


def test_eliminar_credito_borra_venta_cuotas_y_gastos(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    c = Credito.query.one()
    admin_cliente.post(f"/admin/creditos/{c.id}/eliminar", data={"token": TOKEN})
    assert Credito.query.count() == Pedido.query.count() == Abono.query.count() == Gasto.query.count() == 0


def test_validaciones(admin_cliente, perfume):
    for cambio, texto in [({"cliente": ""}, "nombre del cliente"), ({"perfume_id": ""}, "Elige un perfume"),
                          ({"inicial": "300000"}, "inicial no puede"), ({"costo": "0"}, "nos cuesta"),
                          ({"fuente": "x"}, "con qué plata"), ({"fecha": "2099-01-01"}, "fecha no es válida"),
                          ({"fuente": "addi", "interes_tipo": "porcentaje", "interes_valor": "500"}, "mayor al 100")]:
        html = admin_cliente.post("/admin/creditos/nuevo", data={**crear("Laura", perfume), **cambio}).get_data(as_text=True)
        assert texto in html, cambio
    assert Credito.query.count() == 0


def test_los_creditos_no_cuentan_para_lotes_ni_socios(admin_cliente, perfume):
    from datetime import date
    from app.models import Lote, LotePerfume
    from app.lotes import calcular as calcular_lote
    lote = Lote(nombre="L1", fecha=date(2020, 1, 1), costo=100000)
    lote.items.append(LotePerfume(perfume_id=perfume.id))
    db.session.add(lote)
    db.session.commit()
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    assert calcular_lote(lote)["vendido"] == 0


def test_pantallas(admin_cliente, perfume):
    assert "Aún no hay créditos" in admin_cliente.get("/admin/creditos/").get_data(as_text=True)
    assert "Nuevo crédito" in admin_cliente.get("/admin/creditos/nuevo").get_data(as_text=True)
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume, fuente="addi"))
    c = Credito.query.one()
    html = admin_cliente.get(f"/admin/creditos/{c.id}").get_data(as_text=True)
    assert "Laura" in html and "Deuda con Addi" in html
    assert "Laura" in admin_cliente.get("/admin/creditos/").get_data(as_text=True)
    assert "Créditos de clientes" in admin_cliente.get("/admin/").get_data(as_text=True)
    assert "Ganancia de este mes" in admin_cliente.get("/admin/retiros/").get_data(as_text=True)
    assert "Ver el crédito" in admin_cliente.get(f"/admin/ventas/{c.pedido_id}").get_data(as_text=True)
    assert "Crédito" in admin_cliente.get("/admin/ventas/").get_data(as_text=True)


def test_envio_compartido_entre_dos_creditos(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume, envio="20000"))
    primero = Credito.query.one()
    assert primero.envio == 20000
    # El segundo perfume viaja en el mismo envío: se escribe el total y se reparte
    datos = crear("Laura", perfume, envio="20000")
    datos["compartir_con"] = [str(primero.id)]
    admin_cliente.post("/admin/creditos/nuevo", data=datos)
    db.session.refresh(primero)
    segundo = Credito.query.filter(Credito.id != primero.id).one()
    assert primero.envio == 10000 and segundo.envio == 10000
    assert primero.pedido.detalle.costo == 120000 + 10000
    envios = Gasto.query.filter_by(categoria="Envíos y transporte").all()
    assert sorted(g.monto for g in envios) == [10000, 10000]
    assert all("compartido entre 2" in g.concepto for g in envios)
    # Lo que sale de la caja por envíos es el total real
    assert sum(g.monto for g in envios) == 20000


def test_envio_compartido_entre_tres_deja_el_resto_en_el_nuevo(admin_cliente, perfume):
    admin_cliente.post("/admin/creditos/nuevo", data=crear("A", perfume, envio="10000"))
    admin_cliente.post("/admin/creditos/nuevo", data=crear("B", perfume, envio="10000"))
    a, b = Credito.query.order_by(Credito.id).all()
    datos = crear("C", perfume, envio="20000")
    datos["compartir_con"] = [str(a.id), str(b.id)]
    admin_cliente.post("/admin/creditos/nuevo", data=datos)
    db.session.refresh(a)
    db.session.refresh(b)
    c = Credito.query.order_by(Credito.id.desc()).first()
    assert (a.envio, b.envio, c.envio) == (6666, 6666, 6668)
    assert sum(g.monto for g in Gasto.query.filter_by(categoria="Envíos y transporte").all()) == 20000


def test_envio_compartido_validaciones(admin_cliente, perfume):
    datos = crear("Laura", perfume, envio="0")
    datos["compartir_con"] = ["999"]
    assert "no existe" in admin_cliente.post("/admin/creditos/nuevo", data=datos).get_data(as_text=True)
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume))
    datos = crear("Ana", perfume, envio="0")
    datos["compartir_con"] = [str(Credito.query.one().id)]
    assert "envío total" in admin_cliente.post("/admin/creditos/nuevo", data=datos).get_data(as_text=True)
    assert Credito.query.count() == 1


def test_ganancias_por_mes_y_retiros(admin_cliente, perfume):
    from datetime import date, timedelta
    from app.ganancias import ganancias_por_mes, MESES
    from app.models import Retiro
    from app.utilidades import hoy
    mes_pasado = (hoy().replace(day=1) - timedelta(days=1)).replace(day=10)
    antepasado = (mes_pasado.replace(day=1) - timedelta(days=1)).replace(day=10)
    # Cuesta 100.000: con la inicial de 120.000 sobran 20.000 de ganancia en el primer mes
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume, costo="100000", envio="0", fecha=antepasado.isoformat()))
    c = Credito.query.one()
    # En el mes siguiente paga 60.000 más: todo es ganancia
    admin_cliente.post(f"/admin/creditos/{c.id}/cuota", data={"token": TOKEN, "monto": "60000", "fecha": mes_pasado.isoformat()})

    filas = {f["mes"]: f for f in ganancias_por_mes(12)}
    nombre = lambda dia: MESES[dia.month - 1] + " " + str(dia.year)
    primero, segundo = filas[nombre(antepasado)], filas[nombre(mes_pasado)]
    # 20.000 de ganancia: 10.000 al fondo y 5.000 para cada dueño
    assert primero["ganancia"] == {1: 5000, 2: 5000}
    assert segundo["ganancia"] == {1: 15000, 2: 15000}
    assert sum(f["ganancia"][1] for f in filas.values()) == calcular(c)["dueno1"] == 20000

    # El dueño 1 retira 8.000: cubre el mes más antiguo (5.000) y 3.000 del siguiente
    db.session.add(Retiro(fecha=hoy(), dueno=1, monto=8000))
    db.session.commit()
    filas = {f["mes"]: f for f in ganancias_por_mes(12)}
    primero = [f for f in filas.values() if f["ganancia"][1] == 5000][0]
    segundo = [f for f in filas.values() if f["ganancia"][1] == 15000][0]
    assert primero["retiro"][1]["estado"] == "retirado" and primero["retiro"][2]["estado"] == "pendiente"
    assert segundo["retiro"][1] == {"retirado": 3000, "pendiente": 12000, "estado": "parcial"}

    # El dashboard solo muestra el mes actual: lo de meses anteriores no aparece
    actual = ganancias_por_mes(solo_actual=True)
    assert [f["mes"] for f in actual] == [nombre(hoy())]
    assert actual[0]["ganancia"] == {1: 0, 2: 0}
    html = admin_cliente.get("/admin/").get_data(as_text=True)
    assert "Ganancias de este mes" in html and nombre(hoy()) in html
    assert nombre(mes_pasado) not in html and "dueno=1&amp;monto=12000" not in html
    # El retiro llega con los datos ya puestos
    html = admin_cliente.get("/admin/retiros/?dueno=2&monto=5000&nota=Ganancia").get_data(as_text=True)
    assert 'value="5000"' in html


def test_ganancias_de_este_mes_con_retiro_parcial(admin_cliente, perfume):
    from app.ganancias import ganancias_por_mes
    from app.models import Retiro
    from app.utilidades import hoy
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume, costo="100000", envio="0", fecha=hoy().isoformat()))
    # un retiro de otro mes no cuenta para este mes
    db.session.add(Retiro(fecha=hoy().replace(day=1).replace(year=hoy().year - 1), dueno=1, monto=3000))
    db.session.add(Retiro(fecha=hoy(), dueno=1, monto=2000))
    db.session.commit()
    fila = ganancias_por_mes(solo_actual=True)[0]
    assert fila["ganancia"] == {1: 5000, 2: 5000}
    assert fila["retiro"][1] == {"retirado": 2000, "pendiente": 3000, "estado": "parcial"}
    assert fila["retiro"][2]["estado"] == "pendiente"
    html = admin_cliente.get("/admin/").get_data(as_text=True)
    assert "dueno=1&amp;monto=3000" in html


def test_los_duenos_son_los_dos_admins(admin_cliente):
    from app.retiros import nombres_duenos
    from app.models import Usuario
    assert nombres_duenos()[1] == Usuario.query.filter_by(rol="admin").order_by(Usuario.id).first().nombre
