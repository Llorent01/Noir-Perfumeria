import io
from conftest import TOKEN, crear_venta, crear_usuario, iniciar_sesion
from app.database import db
from app.models import Socio, Usuario
from app.socio import calcular


def nuevo_socio(cliente, nombre="Carlos", capital="420000", porcentaje="50"):
    return cliente.post("/admin/socio/nuevo", data={"token": TOKEN, "nombre": nombre,
                                                    "capital": capital, "porcentaje": porcentaje})


def crear_socio(nombre="Carlos", capital=420000):
    s = Socio(nombre=nombre, capital=capital, porcentaje=50)
    db.session.add(s)
    db.session.commit()
    return s


def del_socio(perfume, socio):
    perfume.socio_id = socio.id
    db.session.commit()


def test_sin_socios_la_lista_pide_crear_uno(admin_cliente):
    r = admin_cliente.get("/admin/socio/")
    assert r.status_code == 200 and "Nuevo socio" in r.get_data(as_text=True)


def test_crear_y_editar_socio(admin_cliente):
    assert nuevo_socio(admin_cliente).status_code == 302
    s = Socio.query.first()
    assert (s.nombre, s.capital, s.porcentaje) == ("Carlos", 420000, 50)
    admin_cliente.post(f"/admin/socio/{s.id}/editar", data={"token": TOKEN, "nombre": "Carlos", "capital": "500000"})
    assert Socio.query.count() == 1 and Socio.query.first().capital == 500000


def test_puede_haber_varios_socios(admin_cliente):
    nuevo_socio(admin_cliente, nombre="Carlos")
    nuevo_socio(admin_cliente, nombre="Marta", capital="300000")
    assert Socio.query.count() == 2
    html = admin_cliente.get("/admin/socio/").get_data(as_text=True)
    assert "Carlos" in html and "Marta" in html


def test_el_porcentaje_es_fijo_aunque_lo_manden_por_formulario(admin_cliente):
    nuevo_socio(admin_cliente, porcentaje="90")
    assert Socio.query.first().porcentaje == 50


def test_validaciones_del_socio(admin_cliente):
    for datos in ({"nombre": ""}, {"capital": "0"}, {"capital": "abc"}):
        r = nuevo_socio(admin_cliente, **datos)
        assert r.status_code == 200 and Socio.query.count() == 0


def test_antes_de_recuperar_el_capital_no_hay_ganancia(app, admin_cliente, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    crear_venta(perfume, total=300000, abonos=(300000,))
    r = calcular(s)
    assert (r["vendido"], r["recuperado"], r["pendiente"], r["excedente"]) == (300000, 300000, 120000, 0)
    assert (r["parte_socio"], r["dueno1"], r["dueno2"]) == (0, 0, 0)
    assert r["avance"] == 71


def test_reparto_del_ejemplo_420k_y_ganancia_de_100k(app, admin_cliente, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    crear_venta(perfume, total=420000, abonos=(420000,))
    crear_venta(perfume, total=100000, abonos=(100000,))
    r = calcular(s)
    assert r["excedente"] == 100000
    assert (r["parte_socio"], r["parte_noir"]) == (50000, 50000)
    assert (r["dueno1"], r["dueno2"]) == (25000, 25000)
    assert r["socio_total"] == 470000


def test_cada_socio_cuenta_solo_sus_perfumes(app, admin_cliente, perfume, perfume2):
    carlos = crear_socio("Carlos", 420000)
    marta = crear_socio("Marta", 100000)
    del_socio(perfume, carlos)
    del_socio(perfume2, marta)
    crear_venta(perfume, total=50000, abonos=(50000,))
    crear_venta(perfume2, total=900000, abonos=(900000,))
    assert calcular(carlos)["cobrado"] == 50000
    assert calcular(marta)["cobrado"] == 900000
    assert calcular(marta)["excedente"] == 800000


def test_perfumes_de_noir_no_cuentan_para_ningun_socio(app, admin_cliente, perfume):
    s = crear_socio()
    crear_venta(perfume, total=900000, abonos=(900000,))
    assert calcular(s)["cobrado"] == 0


def test_ganancia_impar_se_reparte_sin_perder_pesos(app, admin_cliente, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    crear_venta(perfume, total=420101, abonos=(420101,))
    r = calcular(s)
    assert r["parte_socio"] + r["dueno1"] + r["dueno2"] == r["excedente"] == 101


def test_lo_vendido_sin_cobrar_no_recupera_capital(app, admin_cliente, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    crear_venta(perfume, total=520000, abonos=(100000,))
    r = calcular(s)
    assert (r["vendido"], r["cobrado"], r["por_cobrar"]) == (520000, 100000, 420000)
    assert (r["recuperado"], r["pendiente"], r["excedente"]) == (100000, 320000, 0)


def test_el_reparto_no_cambia_aunque_la_base_tenga_otro_porcentaje(app, admin_cliente, perfume):
    s = Socio(nombre="Carlos", capital=420000, porcentaje=90)
    db.session.add(s)
    db.session.commit()
    del_socio(perfume, s)
    crear_venta(perfume, total=520000, abonos=(520000,))
    r = calcular(s)
    assert (r["parte_socio"], r["parte_noir"]) == (50000, 50000)


def test_detalle_muestra_el_reparto_y_cliente_normal_no_entra(app, admin_cliente, cliente_normal, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    crear_venta(perfume, total=520000, abonos=(520000,))
    html = admin_cliente.get(f"/admin/socio/{s.id}").get_data(as_text=True)
    assert "$50.000" in html and "$25.000" in html and "100%" in html
    assert cliente_normal.get(f"/admin/socio/{s.id}").status_code == 403


def test_asignar_perfume_a_un_socio_desde_el_formulario(admin_cliente, perfume):
    s = crear_socio()
    datos = {"token": TOKEN, "nombre": perfume.nombre, "marca": perfume.marca, "genero": "Hombre",
             "familia": "F", "familia_tag": "T", "precio5": "25000", "precio10": "45000",
             "disponible": "1", "socio_id": str(s.id), "imagen": (io.BytesIO(b""), "")}
    r = admin_cliente.post(f"/admin/perfume/{perfume.id}/editar", data=datos, content_type="multipart/form-data")
    assert r.status_code == 302
    db.session.refresh(perfume)
    assert perfume.socio_id == s.id
    datos["socio_id"] = ""
    datos["imagen"] = (io.BytesIO(b""), "")
    admin_cliente.post(f"/admin/perfume/{perfume.id}/editar", data=datos, content_type="multipart/form-data")
    db.session.refresh(perfume)
    assert perfume.socio_id is None


def test_perfume_con_socio_inexistente_se_rechaza(admin_cliente, perfume):
    datos = {"token": TOKEN, "nombre": perfume.nombre, "marca": perfume.marca, "genero": "Hombre",
             "familia": "F", "familia_tag": "T", "precio5": "25000", "precio10": "45000",
             "disponible": "1", "socio_id": "999", "imagen": (io.BytesIO(b""), "")}
    r = admin_cliente.post(f"/admin/perfume/{perfume.id}/editar", data=datos, content_type="multipart/form-data")
    assert r.status_code == 200 and "socio válido" in r.get_data(as_text=True)


def test_eliminar_socio_deja_sus_perfumes_y_cuenta_sin_socio(admin_cliente, perfume):
    s = crear_socio()
    del_socio(perfume, s)
    u = crear_usuario("Socio Uno", "socio@noir.co", rol="socio")
    u.socio_id = s.id
    db.session.commit()
    r = admin_cliente.post(f"/admin/socio/{s.id}/eliminar", data={"token": TOKEN})
    assert r.status_code == 302 and Socio.query.count() == 0
    db.session.refresh(perfume)
    db.session.refresh(u)
    assert perfume.socio_id is None and u.socio_id is None


def socio_con_cuenta(cliente, nombre, correo, perfume=None, capital=420000):
    s = crear_socio(nombre, capital)
    u = crear_usuario("Cuenta " + nombre, correo, rol="socio")
    u.socio_id = s.id
    db.session.commit()
    if perfume is not None:
        del_socio(perfume, s)
    iniciar_sesion(cliente, correo)
    return s


def test_rol_socio_va_directo_a_su_pantalla_sin_formulario(app, cliente, perfume):
    s = socio_con_cuenta(cliente, "Carlos", "socio@noir.co", perfume)
    r = cliente.get("/admin/socio/")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/admin/socio/{s.id}")
    html = cliente.get(f"/admin/socio/{s.id}").get_data(as_text=True)
    assert "Carlos" in html and "Guardar" not in html and "/editar" not in html
    assert "/admin/ventas" not in html and "/admin/usuarios" not in html


def test_un_socio_no_ve_a_otro_socio(app, cliente):
    mio = socio_con_cuenta(cliente, "Carlos", "socio@noir.co")
    otro = crear_socio("Marta", 100000)
    assert cliente.get(f"/admin/socio/{mio.id}").status_code == 200
    assert cliente.get(f"/admin/socio/{otro.id}").status_code == 403


def test_rol_socio_no_puede_crear_editar_eliminar_ni_entrar_al_resto(app, cliente):
    s = socio_con_cuenta(cliente, "Carlos", "socio@noir.co")
    assert cliente.post("/admin/socio/nuevo", data={"nombre": "X", "capital": "1000", "token": TOKEN}).status_code == 403
    assert cliente.post(f"/admin/socio/{s.id}/editar", data={"nombre": "X", "capital": "1000", "token": TOKEN}).status_code == 403
    assert cliente.post(f"/admin/socio/{s.id}/eliminar", data={"token": TOKEN}).status_code == 403
    for ruta in ("/admin/", "/admin/ventas/", "/admin/usuarios/", "/admin/gastos/"):
        assert cliente.get(ruta).status_code in (403, 404)


def test_socio_sin_ligar_ve_aviso(app, cliente):
    crear_usuario("Socio Libre", "libre@noir.co", rol="socio")
    iniciar_sesion(cliente, "libre@noir.co")
    r = cliente.get("/admin/socio/")
    assert r.status_code == 200 and "no está ligada" in r.get_data(as_text=True)


def test_crear_cuenta_de_socio_pide_el_socio(admin_cliente):
    s = crear_socio()
    datos = {"nombre": "Luis", "correo": "luis@x.co", "rol": "socio", "contrasena": "abcdef", "estado": "1", "token": TOKEN}
    r = admin_cliente.post("/admin/usuarios/nuevo", data=datos)
    assert r.status_code == 200 and "Elige a qué socio" in r.get_data(as_text=True)
    datos["socio_id"] = str(s.id)
    r = admin_cliente.post("/admin/usuarios/nuevo", data=datos)
    assert r.status_code == 302
    assert Usuario.query.filter_by(correo="luis@x.co").first().socio_id == s.id


def test_cliente_normal_no_ve_socios(cliente_normal):
    assert cliente_normal.get("/admin/socio/").status_code == 403
