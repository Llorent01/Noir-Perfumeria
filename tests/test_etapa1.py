import io
from datetime import date
from conftest import TOKEN
from app.database import db
from app.models import Pedido, Compra, VentaLote, Perfume, Tamano


def venta(perfume, **cambios):
    datos = {"token": TOKEN, "cliente": "Ana", "perfume_id": str(perfume.id if perfume else "otro"),
             "presentacion": "5", "cantidad": "1", "subtotal": "25000", "abono": ""}
    datos.update(cambios)
    return datos


def comprar(perfume, ml=100, costo=200000, fecha=None):
    compra = Compra(perfume_id=perfume.id, fecha=fecha or date.today(), ml_comprados=ml, ml_restantes=ml, costo_total=costo)
    db.session.add(compra)
    db.session.commit()
    return compra


def vender(cliente, perfume, **cambios):
    r = cliente.post("/admin/ventas/nueva", data=venta(perfume, **cambios))
    assert r.status_code == 302, r.get_data(as_text=True)[-3000:]
    return Pedido.query.order_by(Pedido.id.desc()).first()


# ---------- descuentos ----------

def test_descuento_porcentual_del_ejemplo(admin_cliente, perfume):
    p = vender(admin_cliente, perfume, presentacion="100", subtotal="100000", descuento_tipo="porcentaje", descuento_valor="10")
    assert (p.subtotal, p.descuento, p.total, p.descuento_porcentaje) == (100000, 10000, 90000, 10)


def test_descuento_fijo_y_sin_descuento(admin_cliente, perfume):
    p = vender(admin_cliente, perfume, subtotal="25000", descuento_tipo="fijo", descuento_valor="5000")
    assert (p.subtotal, p.descuento, p.total, p.descuento_porcentaje) == (25000, 5000, 20000, None)
    q = vender(admin_cliente, perfume, subtotal="25000")
    assert (q.descuento, q.total) == (0, 25000)


def test_descuento_redondea_a_pesos_enteros(admin_cliente, perfume):
    p = vender(admin_cliente, perfume, subtotal="33333", descuento_tipo="porcentaje", descuento_valor="15")
    assert p.descuento == 5000 and p.total == 28333


def test_descuento_no_puede_superar_el_subtotal(admin_cliente, perfume):
    for datos, texto in [({"descuento_tipo": "fijo", "descuento_valor": "25001"}, "mayor al subtotal"),
                         ({"descuento_tipo": "porcentaje", "descuento_valor": "101"}, "mayor al 100%"),
                         ({"descuento_tipo": "fijo", "descuento_valor": "-5"}, "número entero"),
                         ({"descuento_tipo": "fijo", "descuento_valor": ""}, "número entero"),
                         ({"descuento_tipo": "raro", "descuento_valor": "5"}, "descuento válido")]:
        assert texto in admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, **datos)).get_data(as_text=True), texto
    assert Pedido.query.count() == 0


def test_descuento_igual_al_subtotal_deja_total_cero(admin_cliente, perfume):
    p = vender(admin_cliente, perfume, descuento_tipo="fijo", descuento_valor="25000")
    assert p.total == 0 and p.debe == 0


def test_abono_se_compara_con_el_total_con_descuento(admin_cliente, perfume):
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, descuento_tipo="fijo", descuento_valor="5000", abono="25000"))
    assert "mayor que el total" in r.get_data(as_text=True) and Pedido.query.count() == 0
    p = vender(admin_cliente, perfume, descuento_tipo="fijo", descuento_valor="5000", abono="20000")
    assert p.debe == 0


def test_descuento_baja_los_ingresos_de_reportes_y_dashboard(admin_cliente, perfume):
    vender(admin_cliente, perfume, subtotal="100000", descuento_tipo="porcentaje", descuento_valor="10", abono="90000")
    assert "$90.000" in admin_cliente.get("/admin/").get_data(as_text=True)
    csv = admin_cliente.get("/admin/reportes/exportar.csv").get_data(as_text=True)
    assert "100000;10000;90000" in csv


# ---------- otro perfume y presentación personalizada ----------

def test_otro_perfume_no_entra_al_catalogo(admin_cliente, perfume):
    antes = Perfume.query.count()
    p = vender(admin_cliente, None, perfume_otro="Nitro Red", marca_otro="Zimaya", costo_otro="9000", subtotal="25000")
    assert Perfume.query.count() == antes
    linea = p.detalle
    assert linea.perfume_id is None and linea.nombre == "Nitro Red" and linea.marca == "Zimaya" and linea.costo == 9000
    assert p.utilidad == 16000 and len(linea.lotes) == 0


def test_otro_perfume_exige_nombre_y_costo_valido(admin_cliente):
    assert "nombre del perfume" in admin_cliente.post("/admin/ventas/nueva", data=venta(None, perfume_otro="")).get_data(as_text=True)
    assert "costo" in admin_cliente.post("/admin/ventas/nueva", data=venta(None, perfume_otro="X", costo_otro="-3")).get_data(as_text=True)
    assert Pedido.query.count() == 0


def test_otro_perfume_aparece_en_historial_reportes_y_api(admin_cliente):
    vender(admin_cliente, None, perfume_otro="Nitro Red", marca_otro="Zimaya", abono="25000")
    assert "Nitro Red" in admin_cliente.get("/admin/reportes/").get_data(as_text=True)
    assert "Zimaya" in admin_cliente.get("/admin/reportes/").get_data(as_text=True)
    assert "Nitro Red" in admin_cliente.get("/admin/reportes/exportar.csv?marca=Zimaya").get_data(as_text=True)
    assert admin_cliente.get("/admin/api/ventas").get_json()["ventas"][0]["perfume"] == "Nitro Red"
    assert "Nitro Red" in admin_cliente.get("/admin/historial").get_data(as_text=True)
    assert "Nitro Red" in admin_cliente.get("/admin/ventas/1").get_data(as_text=True)


def test_presentacion_personalizada(admin_cliente, perfume):
    p = vender(admin_cliente, perfume, presentacion="personalizada", ml_personalizado="8", cantidad="3", subtotal="30000")
    linea = p.detalle
    assert (linea.ml, linea.cantidad, linea.ml_total, linea.precio, linea.precio_por_ml) == (8, 3, 24, 10000, 1250)


def test_presentacion_personalizada_valida_los_ml(admin_cliente, perfume):
    for ml in ["", "0", "-4", "abc", "1001"]:
        r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, presentacion="personalizada", ml_personalizado=ml))
        assert "presentación personalizada" in r.get_data(as_text=True), ml
    assert Pedido.query.count() == 0


# ---------- inventario ----------

def test_venta_descuenta_stock_y_calcula_costo_proporcional(admin_cliente, perfume):
    compra = comprar(perfume, ml=100, costo=200000)  # $2.000 por ML
    p = vender(admin_cliente, perfume, presentacion="personalizada", ml_personalizado="8", subtotal="30000")
    db.session.refresh(compra)
    assert compra.ml_restantes == 92 and p.detalle.costo == 16000 and p.detalle.ml_sin_stock == 0
    assert p.utilidad == 14000


def test_venta_con_varias_unidades_descuenta_ml_por_cantidad(admin_cliente, perfume):
    compra = comprar(perfume, ml=100, costo=100000)
    vender(admin_cliente, perfume, presentacion="10", cantidad="3", subtotal="135000")
    db.session.refresh(compra)
    assert compra.ml_restantes == 70


def test_descuento_de_stock_usa_primero_la_compra_mas_vieja(admin_cliente, perfume):
    vieja = comprar(perfume, ml=10, costo=10000, fecha=date(2026, 1, 1))     # $1.000 por ML
    nueva = comprar(perfume, ml=100, costo=300000, fecha=date(2026, 6, 1))   # $3.000 por ML
    p = vender(admin_cliente, perfume, presentacion="personalizada", ml_personalizado="15", subtotal="60000")
    db.session.refresh(vieja)
    db.session.refresh(nueva)
    assert (vieja.ml_restantes, nueva.ml_restantes) == (0, 95)
    assert p.detalle.costo == 10000 + 5 * 3000 and len(p.detalle.lotes) == 2


def test_stock_insuficiente_permite_la_venta_con_aviso(admin_cliente, perfume):
    compra = comprar(perfume, ml=3, costo=6000)
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, presentacion="5", subtotal="25000"))
    assert "msg=sinstock" in r.headers["Location"]
    p = Pedido.query.one()
    db.session.refresh(compra)
    assert compra.ml_restantes == 0 and p.detalle.ml_sin_stock == 2 and p.detalle.costo == 6000
    assert "sin inventario cargado" in admin_cliente.get("/admin/ventas/" + str(p.id)).get_data(as_text=True) or "no tenían inventario" in admin_cliente.get("/admin/ventas/" + str(p.id)).get_data(as_text=True)


def test_venta_sin_inventario_cargado_queda_sin_costo(admin_cliente, perfume):
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume))
    assert "msg=sinstock" in r.headers["Location"]
    p = Pedido.query.one()
    assert p.detalle.costo == 0 and p.detalle.ml_sin_stock == 5


def test_eliminar_venta_devuelve_el_stock(admin_cliente, perfume):
    compra = comprar(perfume, ml=100, costo=100000)
    p = vender(admin_cliente, perfume, presentacion="10", subtotal="45000")
    db.session.refresh(compra)
    assert compra.ml_restantes == 90
    admin_cliente.post(f"/admin/ventas/{p.id}/eliminar", data={"token": TOKEN})
    db.session.refresh(compra)
    assert compra.ml_restantes == 100 and Pedido.query.count() == 0 and VentaLote.query.count() == 0


def test_venta_que_falla_no_deja_stock_descontado(admin_cliente, perfume):
    compra = comprar(perfume, ml=100, costo=100000)
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, subtotal="0"))
    admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, abono="999999"))
    db.session.refresh(compra)
    assert compra.ml_restantes == 100


def test_registrar_compra_suma_inventario(admin_cliente, perfume):
    r = admin_cliente.post("/admin/inventario/compra/nueva", data={"token": TOKEN, "perfume_id": str(perfume.id), "frascos": "3",
                           "ml_frasco": "100", "costo": "420000", "fecha": date.today().isoformat(), "nota": "Lote 1"})
    assert "msg=guardada" in r.headers["Location"]
    c = Compra.query.one()
    assert (c.ml_comprados, c.ml_restantes, c.costo_total) == (300, 300, 420000)
    pagina = admin_cliente.get("/admin/inventario/").get_data(as_text=True)
    assert "300 ML" in pagina and "$420.000" in pagina


def test_compra_valida_los_datos(admin_cliente, perfume):
    base = {"token": TOKEN, "perfume_id": str(perfume.id), "frascos": "1", "ml_frasco": "100", "costo": "1000", "fecha": date.today().isoformat()}
    for cambio, texto in [({"perfume_id": ""}, "Elige el perfume"), ({"frascos": "0"}, "frascos"), ({"ml_frasco": "x"}, "ML de cada frasco"),
                          ({"costo": "0"}, "costo total"), ({"fecha": "2999-01-01"}, "futura"), ({"fecha": "abc"}, "fecha válida")]:
        datos = dict(base, **cambio)
        assert texto in admin_cliente.post("/admin/inventario/compra/nueva", data=datos).get_data(as_text=True), texto
    assert Compra.query.count() == 0


def test_no_se_elimina_una_compra_con_ventas_descontadas(admin_cliente, perfume):
    compra = comprar(perfume, ml=100, costo=100000)
    vender(admin_cliente, perfume)
    r = admin_cliente.post(f"/admin/inventario/compra/{compra.id}/eliminar", data={"token": TOKEN})
    assert "msg=consumida" in r.headers["Location"] and Compra.query.count() == 1
    libre = comprar(perfume, ml=50, costo=50000)
    r = admin_cliente.post(f"/admin/inventario/compra/{libre.id}/eliminar", data={"token": TOKEN})
    assert "msg=eliminada" in r.headers["Location"] and Compra.query.count() == 1


def test_inventario_exige_admin_y_token(cliente, admin_cliente, perfume):
    assert cliente.get("/admin/inventario/").status_code in (302, 403)
    assert "msg=error" in admin_cliente.post("/admin/inventario/compra/nueva", data={"perfume_id": str(perfume.id)}).headers["Location"]


def test_perfume_con_compras_no_se_puede_eliminar(admin_cliente, perfume):
    comprar(perfume)
    r = admin_cliente.post(f"/admin/perfume/{perfume.id}/eliminar", data={"token": TOKEN})
    assert "conpedidos" in r.headers["Location"] and Perfume.query.count() >= 1
