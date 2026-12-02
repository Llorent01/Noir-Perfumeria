from datetime import date, datetime, timedelta
from app.utilidades import ahora, hoy
from conftest import TOKEN, crear_venta, crear_gasto
from app.database import db
from app.models import Lote, LotePerfume, Gasto, Socio
from app.lotes import calcular
from app import finanzas


def crear_lote(perfumes, costo=563000, nombre="Lote 1", fecha=None):
    lote = Lote(nombre=nombre, costo=costo, fecha=fecha or hoy() - timedelta(days=60))
    lote.items = [LotePerfume(perfume_id=p.id) for p in perfumes]
    db.session.add(lote)
    db.session.commit()
    return lote


def pagar(cliente, lote, monto):
    return cliente.post(f"/admin/lotes/{lote.id}/pago",
                        data={"token": TOKEN, "monto": str(monto), "fecha": hoy().isoformat()})


def test_crear_lote_desde_el_formulario(admin_cliente, perfume, perfume2):
    r = admin_cliente.post("/admin/lotes/nuevo", data={"token": TOKEN, "nombre": "Lote 1", "fecha": "2026-10-01",
                                                      "costo": "563000", "perfumes": [str(perfume.id), str(perfume2.id)]})
    assert r.status_code == 302
    lote = Lote.query.first()
    assert (lote.nombre, lote.costo) == ("Lote 1", 563000)
    assert {p.id for p in lote.perfumes} == {perfume.id, perfume2.id}


def test_validaciones_del_lote(admin_cliente, perfume):
    base = {"token": TOKEN, "nombre": "Lote 1", "fecha": "2026-10-01", "costo": "1000", "perfumes": [str(perfume.id)]}
    for cambio in ({"nombre": ""}, {"costo": "0"}, {"costo": "abc"}, {"fecha": "mal"}, {"perfumes": []}, {"perfumes": ["999"]}):
        r = admin_cliente.post("/admin/lotes/nuevo", data={**base, **cambio})
        assert r.status_code == 200 and Lote.query.count() == 0


def test_perfume_de_un_socio_no_entra_en_lotes(admin_cliente, perfume):
    s = Socio(nombre="Carlos", capital=420000)
    db.session.add(s)
    db.session.commit()
    perfume.socio_id = s.id
    db.session.commit()
    r = admin_cliente.post("/admin/lotes/nuevo", data={"token": TOKEN, "nombre": "L", "fecha": "2026-10-01",
                                                      "costo": "1000", "perfumes": [str(perfume.id)]})
    assert r.status_code == 200 and Lote.query.count() == 0


def test_el_ejemplo_del_lote_1_563k_con_100k_de_ganancia(app, perfume, perfume2):
    lote = crear_lote([perfume, perfume2], costo=563000)
    crear_venta(perfume, total=400000, abonos=(400000,))
    crear_venta(perfume2, total=263000, abonos=(263000,))
    crear_gasto(563000, "Pago", "Compra de perfumes").lote_id = lote.id
    db.session.commit()
    r = calcular(lote)
    assert (r["cobrado"], r["recuperado"], r["excedente"]) == (663000, 563000, 100000)
    assert (r["fondo"], r["ganancia"], r["dueno1"], r["dueno2"]) == (50000, 50000, 25000, 25000)
    assert r["avance"] == 100 and r["pagado_completo"] is True


def test_lo_recuperado_y_lo_pagado_son_cuentas_separadas(app, perfume):
    lote = crear_lote([perfume], costo=300000)
    crear_venta(perfume, total=300000, abonos=(300000,))
    g = Gasto(fecha=hoy(), concepto="Pago", categoria="Compra de perfumes", monto=100000, lote_id=lote.id)
    db.session.add(g)
    db.session.commit()
    r = calcular(lote)
    assert (r["recuperado"], r["avance"]) == (300000, 100)
    assert (r["pagado"], r["debe"], r["avance_pago"], r["pagado_completo"]) == (100000, 200000, 33, False)


def test_solo_cuenta_lo_cobrado_no_lo_vendido(app, perfume):
    lote = crear_lote([perfume], costo=300000)
    crear_venta(perfume, total=500000, abonos=(100000,))
    r = calcular(lote)
    assert (r["vendido"], r["cobrado"], r["por_cobrar"], r["recuperado"], r["excedente"]) == (500000, 100000, 400000, 100000, 0)


def test_ventas_anteriores_a_la_fecha_del_lote_no_cuentan(app, perfume):
    lote = crear_lote([perfume], costo=100000, fecha=hoy())
    crear_venta(perfume, total=50000, abonos=(50000,), fecha=ahora() - timedelta(days=10))
    crear_venta(perfume, total=70000, abonos=(70000,))
    assert calcular(lote)["cobrado"] == 70000


def test_perfume_repetido_cada_venta_cuenta_para_su_lote_mas_reciente(app, perfume):
    dia = hoy()
    lote1 = crear_lote([perfume], 100000, "Lote 1", dia - timedelta(days=40))
    lote3 = crear_lote([perfume], 100000, "Lote 3", dia - timedelta(days=10))
    crear_venta(perfume, total=30000, abonos=(30000,), fecha=ahora() - timedelta(days=20))
    crear_venta(perfume, total=45000, abonos=(45000,), fecha=ahora() - timedelta(days=5))
    assert calcular(lote1)["cobrado"] == 30000
    assert calcular(lote3)["cobrado"] == 45000


def test_pago_crea_el_gasto_sin_escribirlo_dos_veces(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=300000)
    assert pagar(admin_cliente, lote, 120000).status_code == 302
    gasto = Gasto.query.one()
    assert (gasto.monto, gasto.categoria, gasto.lote_id) == (120000, "Compra de perfumes", lote.id)
    assert lote.pagado == 120000
    assert finanzas.resumen()["gastos"] == 120000


def test_no_se_puede_pagar_mas_de_lo_que_se_debe(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=100000)
    pagar(admin_cliente, lote, 150000)
    assert Gasto.query.count() == 0
    pagar(admin_cliente, lote, 100000)
    assert lote.pagado == 100000
    pagar(admin_cliente, lote, 1)
    assert Gasto.query.count() == 1


def test_eliminar_pago_borra_el_gasto(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=100000)
    pagar(admin_cliente, lote, 40000)
    gasto = Gasto.query.one()
    r = admin_cliente.post(f"/admin/lotes/{lote.id}/pago/{gasto.id}/eliminar", data={"token": TOKEN})
    assert r.status_code == 302 and Gasto.query.count() == 0


def test_gasto_de_lote_no_se_edita_ni_se_borra_desde_gastos(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=100000)
    pagar(admin_cliente, lote, 40000)
    gasto = Gasto.query.one()
    r = admin_cliente.get(f"/admin/gastos/{gasto.id}/editar")
    assert r.status_code == 302 and f"/admin/lotes/{lote.id}" in r.headers["Location"]
    admin_cliente.post(f"/admin/gastos/{gasto.id}/eliminar", data={"token": TOKEN})
    assert Gasto.query.count() == 1


def test_lote_con_pagos_no_se_elimina_y_sin_pagos_si(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=100000)
    pagar(admin_cliente, lote, 40000)
    admin_cliente.post(f"/admin/lotes/{lote.id}/eliminar", data={"token": TOKEN})
    assert Lote.query.count() == 1
    otro = crear_lote([perfume], costo=5000, nombre="Otro")
    admin_cliente.post(f"/admin/lotes/{otro.id}/eliminar", data={"token": TOKEN})
    assert Lote.query.count() == 1


def test_costo_no_puede_ser_menor_a_lo_pagado(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=100000)
    pagar(admin_cliente, lote, 80000)
    r = admin_cliente.post(f"/admin/lotes/{lote.id}/editar", data={"token": TOKEN, "nombre": "Lote 1", "fecha": "2026-10-01",
                                                                    "costo": "50000", "perfumes": [str(perfume.id)]})
    assert r.status_code == 200 and "ya se pagó" in r.get_data(as_text=True)


def test_pantallas_de_lotes_se_ven(admin_cliente, perfume):
    lote = crear_lote([perfume], costo=300000)
    crear_venta(perfume, total=300000, abonos=(300000,))
    assert "Lote 1" in admin_cliente.get("/admin/lotes/").get_data(as_text=True)
    html = admin_cliente.get(f"/admin/lotes/{lote.id}").get_data(as_text=True)
    assert "Pago al proveedor" in html and "Fondo de Noir" in html
    assert admin_cliente.get("/admin/lotes/nuevo").status_code == 200


def test_cliente_normal_no_entra_a_lotes(cliente_normal):
    assert cliente_normal.get("/admin/lotes/").status_code == 403


def test_dashboard_muestra_el_resumen_de_lotes(admin_cliente, perfume):
    assert finanzas.resumen_lotes() is None
    lote = crear_lote([perfume], costo=300000)
    crear_venta(perfume, total=400000, abonos=(400000,))
    pagar(admin_cliente, lote, 100000)
    r = finanzas.resumen_lotes()
    assert (r["cantidad"], r["costo"], r["debe"], r["recuperado"]) == (1, 300000, 200000, 300000)
    assert (r["repartible"], r["retenida"]) == (0, 100000)
    html = admin_cliente.get("/admin/").get_data(as_text=True)
    assert "Lotes de perfumes" in html and "Debemos a proveedores" in html


def test_pagado_al_registrar_crea_el_pago(admin_cliente, perfume):
    datos = {"token": TOKEN, "nombre": "Lote 2", "fecha": hoy().isoformat(), "costo": "300000",
             "pagado": "300000", "perfumes": [str(perfume.id)]}
    assert admin_cliente.post("/admin/lotes/nuevo", data=datos).status_code == 302
    lote = Lote.query.one()
    assert lote.pagado == 300000 and calcular(lote)["pagado_completo"] is True
    assert Gasto.query.one().lote_id == lote.id


def test_a_credito_no_crea_pago_y_no_deja_pagar_de_mas(admin_cliente, perfume):
    base = {"token": TOKEN, "nombre": "Lote 2", "fecha": hoy().isoformat(), "costo": "300000", "perfumes": [str(perfume.id)]}
    r = admin_cliente.post("/admin/lotes/nuevo", data={**base, "pagado": "400000"})
    assert r.status_code == 200 and Lote.query.count() == 0
    admin_cliente.post("/admin/lotes/nuevo", data={**base, "pagado": "0"})
    assert Lote.query.count() == 1 and Gasto.query.count() == 0


def test_formulario_avisa_si_el_perfume_ya_esta_en_otro_lote(admin_cliente, perfume):
    crear_lote([perfume], nombre="Lote 1")
    html = admin_cliente.get("/admin/lotes/nuevo").get_data(as_text=True)
    assert 'data-otros="Lote 1"' in html and "ya se encuentra registrado en" in html


def test_editar_la_fecha_del_lote_conservando_los_perfumes(admin_cliente, perfume, perfume2):
    lote = crear_lote([perfume, perfume2], costo=100000)
    datos = {"token": TOKEN, "nombre": "Lote 1", "fecha": "2026-11-01", "costo": "100000",
             "perfumes": [str(perfume.id), str(perfume2.id)]}
    r = admin_cliente.post(f"/admin/lotes/{lote.id}/editar", data=datos)
    assert r.status_code == 302
    db.session.refresh(lote)
    assert lote.fecha == date(2026, 11, 1) and len(lote.perfumes) == 2


def test_editar_lote_quita_y_agrega_perfumes(admin_cliente, perfume, perfume2):
    lote = crear_lote([perfume], costo=100000)
    datos = {"token": TOKEN, "nombre": "Lote 1", "fecha": "2026-11-01", "costo": "100000", "perfumes": [str(perfume2.id)]}
    assert admin_cliente.post(f"/admin/lotes/{lote.id}/editar", data=datos).status_code == 302
    db.session.refresh(lote)
    assert [p.id for p in lote.perfumes] == [perfume2.id]


def guardar_lote(cliente, perfume, **extra):
    datos = {"token": TOKEN, "nombre": "Lote 2", "fecha": hoy().isoformat(), "costo": "500000",
             "perfumes": [str(perfume.id)], **extra}
    return cliente.post("/admin/lotes/nuevo", data=datos)


def test_interes_en_porcentaje(admin_cliente, perfume):
    assert guardar_lote(admin_cliente, perfume, interes_tipo="porcentaje", interes_valor="10").status_code == 302
    lote = Lote.query.one()
    assert (lote.costo, lote.interes, lote.total) == (500000, 50000, 550000)


def test_interes_en_cantidad_fija_y_sin_interes(admin_cliente, perfume):
    guardar_lote(admin_cliente, perfume, interes_tipo="fijo", interes_valor="35000")
    guardar_lote(admin_cliente, perfume, interes_tipo="ninguno", interes_valor="")
    assert sorted(l.interes for l in Lote.query.all()) == [0, 35000]


def test_validaciones_del_interes(admin_cliente, perfume):
    for extra in ({"interes_tipo": "porcentaje", "interes_valor": "101"}, {"interes_tipo": "fijo", "interes_valor": ""},
                  {"interes_tipo": "raro", "interes_valor": "5"}, {"interes_tipo": "fijo", "interes_valor": "-3"}):
        r = guardar_lote(admin_cliente, perfume, **extra)
        assert r.status_code == 200
    assert Lote.query.count() == 0


def test_el_lote_debe_recuperar_y_pagar_el_costo_mas_los_intereses(app, admin_cliente, perfume):
    lote = crear_lote([perfume], costo=500000)
    lote.interes = 50000
    db.session.commit()
    crear_venta(perfume, total=550000, abonos=(550000,))
    r = calcular(lote)
    assert (r["total"], r["recuperado"], r["excedente"], r["avance"]) == (550000, 550000, 0, 100)
    pagar(admin_cliente, lote, 550000)
    assert lote.pagado == 550000 and calcular(lote)["pagado_completo"] is True
    pagar(admin_cliente, lote, 1)
    assert Gasto.query.count() == 1


def test_pagado_al_registrar_puede_incluir_los_intereses(admin_cliente, perfume):
    guardar_lote(admin_cliente, perfume, interes_tipo="porcentaje", interes_valor="10", pagado="550000")
    lote = Lote.query.one()
    assert calcular(lote)["pagado_completo"] is True
    r = guardar_lote(admin_cliente, perfume, interes_tipo="ninguno", pagado="500001")
    assert r.status_code == 200 and Lote.query.count() == 1


def test_lote_con_ventas_reales_del_formulario_cuenta_lo_cobrado(admin_cliente, perfume):
    from test_etapa1 import venta
    lote = crear_lote([perfume], costo=60000)
    # Venta 1: 50.000 con 5.000 de descuento (total 45.000), abonó 20.000
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, subtotal="50000", descuento_tipo="fijo",
                                                         descuento_valor="5000", abono="20000"))
    # Venta 2: 30.000 sin abono todavía
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, subtotal="30000", abono=""))
    r = calcular(lote)
    assert r["vendido"] == 75000
    assert r["cobrado"] == 20000
    assert (r["recuperado"], r["pendiente"], r["excedente"]) == (20000, 40000, 0)
    assert (r["fondo"], r["dueno1"], r["dueno2"]) == (0, 0, 0)
    # Se cobra el resto de la venta 2 con un abono posterior: ahora sí sube lo cobrado
    pedido2 = sorted(r["pedidos"], key=lambda p: p.id)[-1]
    admin_cliente.post(f"/admin/ventas/{pedido2.id}/abono", data={"token": TOKEN, "monto": "30000"})
    assert calcular(lote)["cobrado"] == 50000


def test_instagram_del_pie_de_pagina(cliente):
    html = cliente.get("/").get_data(as_text=True)
    assert 'href="https://www.instagram.com/noir_perfumeriacerete' in html
    assert 'noopener' in html


def test_la_hora_de_la_pagina_es_la_de_colombia():
    from datetime import datetime, timezone
    utc = datetime.now(timezone.utc).replace(tzinfo=None)
    diferencia = (utc - ahora()).total_seconds()
    assert 5 * 3600 - 5 < diferencia < 5 * 3600 + 5
    assert hoy() == ahora().date()
