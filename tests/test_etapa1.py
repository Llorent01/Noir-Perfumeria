import io
from datetime import date
from conftest import TOKEN
from app.database import db
from app.models import Pedido, Perfume, Tamano


def venta(perfume, **cambios):
    datos = {"token": TOKEN, "cliente": "Ana", "perfume_id": str(perfume.id if perfume else "otro"),
             "presentacion": "5", "cantidad": "1", "subtotal": "25000", "abono": ""}
    datos.update(cambios)
    return datos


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


# ---------- frasco completo de otro tamaño (75 ML) ----------

def test_crear_perfume_con_frasco_de_75ml(admin_cliente):
    import io
    datos = {"token": TOKEN, "nombre": "Le Beau", "marca": "JPG", "genero": "Hombre", "familia": "Fam",
             "familia_tag": "Tag", "precio5": "25000", "precio10": "45000", "precio100": "450000",
             "ml_frasco": "75", "disponible": "1", "imagen": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64), "f.png")}
    r = admin_cliente.post("/admin/perfume/nuevo", data=datos, content_type="multipart/form-data")
    assert r.status_code == 302
    p = Perfume.query.filter_by(nombre="Le Beau").first()
    assert {t.ml: t.precio for t in p.tamanos} == {5: 25000, 10: 45000, 75: 450000}
    assert p.frasco.ml == 75


def test_ml_del_frasco_invalido(admin_cliente):
    import io
    datos = {"token": TOKEN, "nombre": "X", "marca": "M", "genero": "Hombre", "familia": "F", "familia_tag": "T",
             "precio5": "25000", "precio10": "45000", "precio100": "450000", "ml_frasco": "5",
             "imagen": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64), "f.png")}
    r = admin_cliente.post("/admin/perfume/nuevo", data=datos, content_type="multipart/form-data")
    assert r.status_code == 200 and "entre 21 y 1000" in r.get_data(as_text=True)


def test_tienda_muestra_frasco_de_75ml(app, cliente):
    p = Perfume(nombre="Le Beau", marca="JPG", genero="Hombre", familia="F", familia_tag="T", imagen="x.jpg")
    p.tamanos = [Tamano(ml=5, precio=25000), Tamano(ml=10, precio=45000), Tamano(ml=75, precio=450000)]
    db.session.add(p)
    db.session.commit()
    fila = [x for x in cliente.get("/api/perfumes").get_json() if x["name"] == "Le Beau"][0]
    assert fila["full100"] == 450000 and fila["fullMl"] == 75


def test_venta_de_frasco_completo_usa_los_ml_del_perfume(admin_cliente):
    p = Perfume(nombre="Le Beau", marca="JPG", genero="Hombre", familia="F", familia_tag="T", imagen="x.jpg")
    p.tamanos = [Tamano(ml=5, precio=25000), Tamano(ml=10, precio=45000), Tamano(ml=75, precio=450000)]
    db.session.add(p)
    db.session.commit()
    pedido = vender(admin_cliente, p, presentacion="frasco", subtotal="450000")
    linea = pedido.detalles[0]
    assert linea.ml == 75 and linea.precio == 450000
    assert linea.ml_total == 75


def test_frasco_en_perfume_sin_frasco_da_error(admin_cliente, perfume):
    for t in list(perfume.tamanos):
        if t.ml > 20:
            db.session.delete(t)
    db.session.commit()
    r = admin_cliente.post("/admin/ventas/nueva", data=venta(perfume, presentacion="frasco", subtotal="1000"))
    assert r.status_code == 200
