from conftest import TOKEN
from datetime import date
from app.database import db
from app.models import Pedido, Socio, Lote, LotePerfume
from app.socio import calcular as calcular_socio
from app.lotes import calcular as calcular_lote
from app.utilidades import hoy


def promo(p1, p2, **cambios):
    # Promoción: 3 decants de 5 ML (2 del primer perfume y 1 del segundo) en 65.000
    datos = {"token": TOKEN, "cliente": "Ana", "subtotal": "65000", "abono": "65000",
             "perfume_id": str(p1.id), "presentacion": "5", "cantidad": "2",
             "perfume_id-1": str(p2.id), "presentacion-1": "5", "cantidad-1": "1"}
    datos.update(cambios)
    return datos


def test_venta_con_varios_decants(admin_cliente, perfume, perfume2):
    r = admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2))
    assert "msg=registrada" in r.headers["Location"]
    p = Pedido.query.one()
    assert len(p.detalles) == 2 and p.total == 65000 and p.subtotal == 65000
    assert [(l.perfume_id, l.cantidad, l.precio) for l in p.detalles] == [(perfume.id, 2, 25000), (perfume2.id, 1, 25000)]
    assert p.ml_total == 15 and "2 × 5 ML 9PM" in p.resumen


def test_reparto_de_la_promo_entre_perfumes(admin_cliente, perfume, perfume2):
    admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2, abono="30000"))
    p = Pedido.query.one()
    assert p.repartir(p.total) == [43333, 21667] and sum(p.repartir(p.total)) == 65000
    assert p.repartir(p.abonado) == [20000, 10000]
    assert p.parte_de([p.detalles[1]]) == (21667, 10000)


def test_validaciones_con_varias_lineas(admin_cliente, perfume, perfume2):
    r = admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2, **{"perfume_id-1": ""}))
    assert "Decant 2: Elige un perfume" in r.get_data(as_text=True)
    r = admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2, **{"presentacion-1": "100"}))
    assert "Decant 2" in r.get_data(as_text=True) and Pedido.query.count() == 0
    # Una línea fuera del catálogo necesita su propio precio cuando hay más de una
    r = admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2, **{"perfume_id-1": "otro", "perfume_otro-1": "Raro"}))
    assert "precio de esta línea" in r.get_data(as_text=True) and Pedido.query.count() == 0
    r = admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2, **{"perfume_id-1": "otro", "perfume_otro-1": "Raro", "precio_linea-1": "20000"}))
    assert "msg=registrada" in r.headers["Location"]
    assert Pedido.query.one().detalles[1].precio == 20000


def test_formulario_muestra_agregar_decant(admin_cliente, perfume):
    html = admin_cliente.get("/admin/ventas/nueva").get_data(as_text=True)
    assert "Agregar otro decant" in html and 'name="perfume_id"' in html


def test_listados_muestran_todas_las_lineas(admin_cliente, perfume, perfume2):
    admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2))
    p = Pedido.query.one()
    html = admin_cliente.get("/admin/ventas/").get_data(as_text=True)
    assert "9PM" in html and "Hawas Fire" in html
    html = admin_cliente.get(f"/admin/ventas/{p.id}").get_data(as_text=True)
    assert "Hawas Fire" in html and "15 ML" in html
    assert admin_cliente.get("/admin/").status_code == 200
    v = admin_cliente.get("/admin/api/ventas").get_json()["ventas"][0]
    assert v["detalle"] == "2 × 5 ML + 1 × 5 ML"


def test_socio_solo_cuenta_su_parte_de_la_promo(admin_cliente, perfume, perfume2):
    socio = Socio(nombre="Carlos", capital=100000, porcentaje=50)
    db.session.add(socio)
    db.session.commit()
    perfume2.socio_id = socio.id
    db.session.commit()
    admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2))
    r = calcular_socio(socio)
    assert r["vendido"] == 21667 and r["cobrado"] == 21667 and len(r["pedidos"]) == 1
    assert admin_cliente.get(f"/admin/socio/{socio.id}").status_code == 200


def test_lote_solo_cuenta_su_parte_de_la_promo(admin_cliente, perfume, perfume2):
    lote = Lote(nombre="Lote 1", fecha=date(2020, 1, 1), costo=100000)
    lote.items.append(LotePerfume(perfume_id=perfume.id))
    db.session.add(lote)
    db.session.commit()
    admin_cliente.post("/admin/ventas/nueva", data=promo(perfume, perfume2))
    r = calcular_lote(lote)
    assert r["vendido"] == 43333 and r["cobrado"] == 43333
    assert admin_cliente.get(f"/admin/lotes/{lote.id}").status_code == 200
