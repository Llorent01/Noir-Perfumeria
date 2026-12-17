from conftest import TOKEN, crear_venta
from app.database import db
from app.models import Pedido, Abono


def venta(perfume, **cambios):
    datos = {"token": TOKEN, "cliente": "Ana", "perfume_id": str(perfume.id), "presentacion": "5", "cantidad": "2",
             "subtotal": "50000", "abono": "20000"}
    datos.update(cambios)
    return datos


def test_registrar_venta_con_deuda(admin_cliente, perfume):
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    assert "msg=registrada" in r.headers["Location"]
    p = Pedido.query.one()
    assert (p.total, p.abonado, p.debe) == (50000, 20000, 30000)
    assert p.detalle.ml == 5 and p.detalle.cantidad == 2 and p.detalle.precio == 25000


def test_venta_pagada_y_sin_abono(admin_cliente, perfume):
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, abono="50000"))
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Luis", abono=""))
    pagada, sin_pago = Pedido.query.order_by(Pedido.id).all()
    assert pagada.debe == 0 and sin_pago.abonado == 0 and sin_pago.debe == 50000 and len(sin_pago.abonos) == 0


def test_validaciones_de_venta(admin_cliente, perfume):
    casos = [({"cliente": ""}, "nombre del cliente"), ({"perfume_id": ""}, "Elige un perfume"),
             ({"presentacion": "7"}, "presentación válida"), ({"cantidad": "0"}, "cantidad"), ({"subtotal": "0"}, "precio de venta"),
             ({"abono": "60000"}, "mayor que el total"), ({"abono": "x"}, "número entero"),
             ({"presentacion": "100", "subtotal": "1"}, None)]
    for cambio, texto in casos[:-1]:
        assert texto in admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, **cambio)).get_data(as_text=True), texto
    assert Pedido.query.count() == 0


def test_presentacion_inexistente_en_el_perfume(admin_cliente, perfume2):
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume2, presentacion="100"))
    assert "no tiene presentación" in r.get_data(as_text=True) and Pedido.query.count() == 0


def test_abonos_hasta_completar_pago(admin_cliente, perfume):
    p = crear_venta(perfume, total=50000, abonos=[10000])
    admin_cliente.post(f"/admin/ventas/{p.id}/abono", data={"token": TOKEN, "monto": "15000"})
    db.session.refresh(p)
    assert (p.abonado, p.debe) == (25000, 25000)
    admin_cliente.post(f"/admin/ventas/{p.id}/abono", data={"token": TOKEN, "monto": "25000"})
    db.session.refresh(p)
    assert p.debe == 0 and len(p.abonos) == 3


def test_abono_mayor_a_la_deuda_se_rechaza(admin_cliente, perfume):
    p = crear_venta(perfume, total=50000, abonos=[40000])
    r = admin_cliente.post(f"/admin/ventas/{p.id}/abono", data={"token": TOKEN, "monto": "10001"})
    assert "mayor que lo que debe" in r.get_data(as_text=True)
    for malo in ["0", "-5", "abc", ""]:
        admin_cliente.post(f"/admin/ventas/{p.id}/abono", data={"token": TOKEN, "monto": malo})
    db.session.refresh(p)
    assert p.abonado == 40000


def test_eliminar_abono_y_venta(admin_cliente, perfume):
    p = crear_venta(perfume, total=50000, abonos=[10000, 5000])
    abono = p.abonos[0]
    admin_cliente.post(f"/admin/ventas/{p.id}/abono/{abono.id}/eliminar", data={"token": TOKEN})
    db.session.refresh(p)
    assert p.abonado == 5000
    admin_cliente.post(f"/admin/ventas/{p.id}/eliminar", data={"token": TOKEN})
    assert Pedido.query.count() == 0 and Abono.query.count() == 0


def test_no_se_elimina_abono_de_otra_venta(admin_cliente, perfume):
    a = crear_venta(perfume, abonos=[1000])
    b = crear_venta(perfume, cliente="Otra", abonos=[2000])
    r = admin_cliente.post(f"/admin/ventas/{a.id}/abono/{b.abonos[0].id}/eliminar", data={"token": TOKEN})
    assert r.status_code == 404 and Abono.query.count() == 2


def test_lista_busqueda_y_filtro_de_deuda(admin_cliente, perfume):
    crear_venta(perfume, cliente="Ana", total=50000, abonos=[10000])
    crear_venta(perfume, cliente="Luis", total=50000, abonos=[50000])
    todo = admin_cliente.get("/admin/ventas/").get_data(as_text=True)
    assert "Ana" in todo and "Luis" in todo
    deuda = admin_cliente.get("/admin/ventas/?estado=deuda").get_data(as_text=True)
    assert "Ana" in deuda and "Luis" not in deuda
    assert "Luis" not in admin_cliente.get("/admin/ventas/?buscar=ana").get_data(as_text=True)


def test_sin_token_no_cambia_nada(admin_cliente, perfume):
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, token="falso"))
    assert Pedido.query.count() == 0


def test_cambiar_fecha_de_la_venta_mueve_los_abonos_del_mismo_dia(admin_cliente, perfume):
    from datetime import date
    p = crear_venta(perfume, total=50000, abonos=[10000])
    admin_cliente.post(f"/admin/ventas/{p.id}/abono", data={"token": TOKEN, "monto": "5000"})
    r = admin_cliente.post(f"/admin/ventas/{p.id}/fecha", data={"token": TOKEN, "fecha": "2026-11-20"})
    assert "msg=fecha" in r.headers["Location"]
    db.session.refresh(p)
    assert p.fecha.date() == date(2026, 11, 20)
    assert all(a.fecha.date() == date(2026, 11, 20) for a in p.abonos)


def test_fecha_invalida_o_futura_no_cambia(admin_cliente, perfume):
    p = crear_venta(perfume)
    antes = p.fecha
    for f in ["", "x", "2099-01-01"]:
        assert "fecha válida" in admin_cliente.post(f"/admin/ventas/{p.id}/fecha", data={"token": TOKEN, "fecha": f}).get_data(as_text=True)
    db.session.refresh(p)
    assert p.fecha == antes


def test_venta_del_local_sigue_la_numeracion(admin_cliente, perfume):
    html = admin_cliente.get("/admin/ventas/nueva?local=1").get_data(as_text=True)
    assert "Venta #1 (Local)" in html
    crear_venta(perfume, cliente="Venta #8 (Local)")
    crear_venta(perfume, cliente="Venta #3 (Local)")
    crear_venta(perfume, cliente="Ana")
    html = admin_cliente.get("/admin/ventas/nueva?local=1").get_data(as_text=True)
    assert "Venta #9 (Local)" in html
    assert "Venta #9" not in admin_cliente.get("/admin/ventas/nueva").get_data(as_text=True)


def test_la_venta_guarda_quien_la_registro(admin_cliente, admin, perfume):
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    assert Pedido.query.one().usuario_id == admin.id
    html = admin_cliente.get("/admin/ventas/").get_data(as_text=True)
    assert "Registró: Admin Uno" in html


def test_el_socio_registra_ventas_y_solo_ve_las_suyas(app, admin_cliente, perfume, cliente):
    from conftest import crear_usuario, iniciar_sesion
    crear_usuario("Cuenta Carlos", "carlos@noir.co", rol="socio")
    iniciar_sesion(cliente, "carlos@noir.co")
    # una venta del admin y otra del socio
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Cliente del admin"))
    r = cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Cliente del socio"))
    assert r.status_code == 302 and Pedido.query.count() == 2

    html = cliente.get("/admin/ventas/").get_data(as_text=True)
    assert "Cliente del socio" in html and "Cliente del admin" not in html
    assert "Registró:" not in html and "/creditos" not in html

    # la búsqueda en vivo tampoco le muestra las ajenas
    datos = cliente.get("/admin/api/ventas?q=").get_json()
    assert [v["cliente"] for v in datos["ventas"]] == ["Cliente del socio"]
    assert "registro" in admin_cliente.get("/admin/api/ventas?q=").get_json()["ventas"][0]

    # el admin ve las dos
    html = admin_cliente.get("/admin/ventas/").get_data(as_text=True)
    assert "Cliente del socio" in html and "Cliente del admin" in html


def test_el_socio_solo_abre_su_venta_y_no_puede_cambiarla(app, admin_cliente, perfume, cliente):
    from conftest import crear_usuario, iniciar_sesion
    crear_usuario("Cuenta Carlos", "carlos@noir.co", rol="socio")
    iniciar_sesion(cliente, "carlos@noir.co")
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Ajena"))
    cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Mia"))
    ajena, mia = Pedido.query.order_by(Pedido.id).all()

    assert cliente.get(f"/admin/ventas/{ajena.id}").status_code == 404
    r = cliente.get(f"/admin/ventas/{mia.id}")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Registrar abono" not in html and "Eliminar venta" not in html and "Cambiar fecha" not in html

    for ruta in (f"/admin/ventas/{mia.id}/abono", f"/admin/ventas/{mia.id}/fecha", f"/admin/ventas/{mia.id}/eliminar"):
        assert cliente.post(ruta, data={"token": TOKEN, "monto": "1000"}).status_code == 403
    assert Pedido.query.count() == 2


def test_misma_venta_dos_veces_seguidas_no_se_duplica(admin_cliente, perfume):
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    assert "msg=registrada" in r.headers["Location"]
    assert Pedido.query.count() == 1


def test_venta_parecida_pero_con_otro_cliente_si_se_guarda(admin_cliente, perfume):
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, cliente="Otra persona"))
    assert Pedido.query.count() == 2


def test_formulario_de_venta_trae_las_promociones_activas(admin_cliente, perfume):
    from app.models import Promo, PromoRegla
    activa = Promo(nombre="3 árabes de 5 ML", ml=5, precio=65000, activa=1)
    activa.reglas.append(PromoRegla(tipo="arabe", cantidad=3))
    apagada = Promo(nombre="Promo apagada", ml=10, precio=90000, activa=0)
    apagada.reglas.append(PromoRegla(tipo="arabe", cantidad=2))
    db.session.add_all([activa, apagada])
    db.session.commit()
    html = admin_cliente.get("/admin/ventas/nueva").get_data(as_text=True)
    assert "3 árabes de 5 ML" in html and "Promo apagada" not in html
    assert "calcularPromosVenta" in html and "textoPromo" in html
