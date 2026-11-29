from datetime import date, timedelta
from conftest import TOKEN, crear_venta, crear_gasto
from app.database import db
from app.models import Lote, LotePerfume, Gasto, Retiro, Socio
from app import finanzas
from app.retiros import cuentas


def lote_pagado_con_ganancia(perfume):
    lote = Lote(nombre="Lote 1", costo=563000, fecha=date.today() - timedelta(days=30))
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    db.session.commit()
    crear_venta(perfume, total=663000, abonos=(663000,))
    pago = crear_gasto(563000, "Pago", "Compra de perfumes")
    pago.lote_id = lote.id
    db.session.commit()
    return lote


def retirar(cliente, dueno, monto, fecha=None):
    return cliente.post("/admin/retiros/", data={"token": TOKEN, "dueno": str(dueno), "monto": str(monto),
                                                 "fecha": fecha or date.today().isoformat(), "nota": ""})


def test_cuenta_de_cada_dueno_con_el_ejemplo(app, perfume):
    lote_pagado_con_ganancia(perfume)
    c = cuentas()
    assert c["fondo"] == 50000 and c["retenido"] == 0
    assert [(f["total"], f["disponible"]) for f in c["filas"]] == [(25000, 25000), (25000, 25000)]


def test_ganancia_de_lote_con_deuda_queda_retenida(app, perfume):
    lote = Lote(nombre="Lote 1", costo=300000, fecha=date.today() - timedelta(days=30))
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    db.session.commit()
    crear_venta(perfume, total=400000, abonos=(400000,))
    c = cuentas()
    assert c["retenido"] == 100000 and c["fondo"] == 0
    assert [f["disponible"] for f in c["filas"]] == [0, 0]


def test_retirar_descuenta_lo_disponible_y_el_dinero_en_mano(admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    en_mano_antes = finanzas.resumen()["en_mano"]
    assert retirar(admin_cliente, 1, 10000).status_code == 302
    c = cuentas()
    assert (c["filas"][0]["retirado"], c["filas"][0]["disponible"]) == (10000, 15000)
    assert c["filas"][1]["disponible"] == 25000
    r = finanzas.resumen()
    assert (r["retiros"], r["en_mano"]) == (10000, en_mano_antes - 10000)


def test_no_se_puede_retirar_mas_de_lo_disponible(admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    retirar(admin_cliente, 1, 25001)
    retirar(admin_cliente, 3, 1000)
    retirar(admin_cliente, 1, 0)
    retirar(admin_cliente, 1, 1000, (date.today() + timedelta(days=2)).isoformat())
    assert Retiro.query.count() == 0
    retirar(admin_cliente, 1, 25000)
    retirar(admin_cliente, 1, 1)
    assert Retiro.query.count() == 1


def test_la_mitad_de_noir_en_las_ganancias_del_socio_tambien_cuenta(app, admin_cliente, perfume):
    s = Socio(nombre="Carlos", capital=420000)
    db.session.add(s)
    db.session.commit()
    perfume.socio_id = s.id
    db.session.commit()
    crear_venta(perfume, total=520000, abonos=(520000,))
    c = cuentas()
    assert [f["socios"] for f in c["filas"]] == [25000, 25000]


def test_eliminar_retiro_devuelve_lo_disponible(admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    retirar(admin_cliente, 2, 25000)
    retiro = Retiro.query.one()
    admin_cliente.post(f"/admin/retiros/{retiro.id}/eliminar", data={"token": TOKEN})
    assert Retiro.query.count() == 0 and cuentas()["filas"][1]["disponible"] == 25000


def test_pantalla_de_retiros_y_acceso(admin_cliente, cliente_normal, perfume):
    lote_pagado_con_ganancia(perfume)
    html = admin_cliente.get("/admin/retiros/").get_data(as_text=True)
    assert "Cuenta de cada dueño" in html and "Fondo de Noir" in html
    assert cliente_normal.get("/admin/retiros/").status_code == 403


def test_asignar_a_un_lote_un_gasto_que_ya_existia(admin_cliente, perfume):
    lote = Lote(nombre="Lote 1", costo=563000, fecha=date.today())
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    viejo = crear_gasto(563000, "Compra lote 1", "Compra de perfumes")
    grande = crear_gasto(900000, "Otro", "Compra de perfumes")
    otro = crear_gasto(1000, "Cinta", "Envases y empaques")
    assert "Asignar a este lote" in admin_cliente.get(f"/admin/lotes/{lote.id}").get_data(as_text=True)
    admin_cliente.post(f"/admin/lotes/{lote.id}/vincular/{grande.id}", data={"token": TOKEN})
    admin_cliente.post(f"/admin/lotes/{lote.id}/vincular/{otro.id}", data={"token": TOKEN})
    db.session.refresh(grande)
    db.session.refresh(otro)
    assert grande.lote_id is None and otro.lote_id is None
    admin_cliente.post(f"/admin/lotes/{lote.id}/vincular/{viejo.id}", data={"token": TOKEN})
    db.session.refresh(viejo)
    assert viejo.lote_id == lote.id and lote.pagado == 563000
    assert finanzas.resumen()["gastos"] == 563000 + 900000 + 1000


def test_quitar_del_lote_conserva_el_gasto(admin_cliente, perfume):
    lote = Lote(nombre="Lote 1", costo=100000, fecha=date.today())
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    g = crear_gasto(50000, "Pago", "Compra de perfumes")
    g.lote_id = None
    db.session.commit()
    admin_cliente.post(f"/admin/lotes/{lote.id}/vincular/{g.id}", data={"token": TOKEN})
    admin_cliente.post(f"/admin/lotes/{lote.id}/pago/{g.id}/desvincular", data={"token": TOKEN})
    db.session.refresh(g)
    assert g.lote_id is None and Gasto.query.count() == 1
