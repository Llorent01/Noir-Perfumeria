

def test_resumen_mensual_agrupa_por_mes(app, admin_cliente, perfume):
    from conftest import crear_venta
    from app import finanzas
    crear_venta(perfume, total=100000, abonos=(60000,))
    filas = finanzas.resumen_mensual(12)
    assert len(filas) == 12
    ahora = filas[0]
    assert (ahora["vendido"], ahora["cobrado"], ahora["gastos"], ahora["resultado"], ahora["ventas"]) == (100000, 60000, 0, 60000, 1)
    assert all(m["vendido"] == 0 for m in filas[1:])


def test_comparativo_y_cambio():
    from app import finanzas
    assert finanzas.cambio(150, 100) == 50
    assert finanzas.cambio(50, 100) == -50
    assert finanzas.cambio(10, 0) is None
    filas = [{"vendido": 200, "cobrado": 100, "gastos": 80}, {"vendido": 100, "cobrado": 100, "gastos": 40}]
    comp = {c["titulo"]: c for c in finanzas.comparativo(filas)}
    assert comp["Vendido"]["cambio"] == 100 and comp["Vendido"]["bueno"] is True
    assert comp["Gastos"]["cambio"] == 100 and comp["Gastos"]["bueno"] is False


def test_dashboard_muestra_mes_a_mes_y_csv(admin_cliente, perfume):
    from conftest import crear_venta
    crear_venta(perfume, total=100000, abonos=(60000,))
    html = admin_cliente.get("/admin/").get_data(as_text=True)
    assert "Mes a mes" in html and "$100.000" in html
    r = admin_cliente.get("/admin/mensual.csv")
    assert r.status_code == 200 and "Cobrado" in r.get_data(as_text=True)


def test_mensual_csv_exige_admin(cliente_normal):
    assert cliente_normal.get("/admin/mensual.csv").status_code in (302, 403)


def test_reparto_del_dinero_en_mano(admin_cliente, perfume):
    from app.dashboard import reparto_en_mano
    from app.finanzas import resumen
    from tests.test_creditos import crear
    from app.utilidades import hoy
    admin_cliente.post("/admin/creditos/nuevo", data=crear("Laura", perfume, inicial="240000", precio="240000", fecha=hoy().isoformat()))
    r = resumen()
    reparto = reparto_en_mano(r["en_mano"])
    assert sum(p["valor"] for p in reparto["partes"]) == r["en_mano"]
    assert [p["nombre"] for p in reparto["partes"]][-1] == "Capital de Noir"
    # El crédito se pagó por completo con plata de Noir: la ganancia (240-120-15 = 105.000) se reparte
    assert reparto["partes"][0]["valor"] + reparto["partes"][1]["valor"] == 52500
    assert "¿De quién es el dinero en mano?" in admin_cliente.get("/admin/").get_data(as_text=True)


def test_dashboard_muestra_anillo_y_perfumes_mas_vendidos(admin_cliente, perfume, perfume2):
    from conftest import crear_venta
    from app.finanzas import perfumes_mas_vendidos
    crear_venta(perfume, cantidad=3)
    crear_venta(perfume2, cantidad=1)
    lista = perfumes_mas_vendidos(5)
    assert [(v["perfume"].nombre, v["unidades"], v["porcentaje"]) for v in lista] == [("9PM", 3, 100.0), ("Hawas Fire", 1, 33.3)]
    html = admin_cliente.get("/admin/").get_data(as_text=True)
    assert "anillo-fondo" in html and "Perfumes más vendidos" in html and "dashboard.js" in html


def test_puntos_de_la_mini_grafica():
    from app.dashboard import puntos_linea
    assert puntos_linea([0, 50, 100], ancho=100, alto=32) == "0.0,29.0 50.0,16.0 100.0,3.0"
    assert puntos_linea([5, 5], ancho=10, alto=32) == "0.0,16.0 10.0,16.0"
    assert puntos_linea([7]) == ""
