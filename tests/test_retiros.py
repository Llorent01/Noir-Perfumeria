from datetime import date, timedelta
from app.utilidades import hoy
from conftest import TOKEN, crear_venta, crear_gasto
from app.database import db
from app.models import Lote, LotePerfume, Gasto, Retiro, Socio
from app import finanzas
from app.retiros import cuentas


def lote_pagado_con_ganancia(perfume):
    lote = Lote(nombre="Lote 1", costo=563000, fecha=hoy() - timedelta(days=30))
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
                                                 "fecha": fecha or hoy().isoformat(), "nota": ""})


def test_cuenta_de_cada_dueno_con_el_ejemplo(app, perfume):
    lote_pagado_con_ganancia(perfume)
    c = cuentas()
    assert c["fondo"] == 50000 and c["retenido"] == 0
    assert [(f["total"], f["disponible"]) for f in c["filas"]] == [(25000, 25000), (25000, 25000)]


def test_ganancia_de_lote_con_deuda_queda_retenida(app, perfume):
    lote = Lote(nombre="Lote 1", costo=300000, fecha=hoy() - timedelta(days=30))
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
    retirar(admin_cliente, 1, 1000, (hoy() + timedelta(days=2)).isoformat())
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
    retirar(admin_cliente, 1, 25000)
    retiro = Retiro.query.one()
    admin_cliente.post(f"/admin/retiros/{retiro.id}/eliminar", data={"token": TOKEN})
    assert Retiro.query.count() == 0 and cuentas()["filas"][0]["disponible"] == 25000


def test_pantalla_de_retiros_y_acceso(admin_cliente, cliente_normal, perfume):
    lote_pagado_con_ganancia(perfume)
    html = admin_cliente.get("/admin/retiros/").get_data(as_text=True)
    assert "Cuenta de cada dueño" in html and "Fondo de Noir" in html
    assert cliente_normal.get("/admin/retiros/").status_code == 403


def test_asignar_a_un_lote_un_gasto_que_ya_existia(admin_cliente, perfume):
    lote = Lote(nombre="Lote 1", costo=563000, fecha=hoy())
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
    lote = Lote(nombre="Lote 1", costo=100000, fecha=hoy())
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    g = crear_gasto(50000, "Pago", "Compra de perfumes")
    g.lote_id = None
    db.session.commit()
    admin_cliente.post(f"/admin/lotes/{lote.id}/vincular/{g.id}", data={"token": TOKEN})
    admin_cliente.post(f"/admin/lotes/{lote.id}/pago/{g.id}/desvincular", data={"token": TOKEN})
    db.session.refresh(g)
    assert g.lote_id is None and Gasto.query.count() == 1


def segundo_admin_con_sesion(app):
    from conftest import crear_usuario, iniciar_sesion, con_token
    crear_usuario("Segundo Admin", "admin2@noir.co", rol="admin")
    c = con_token(app.test_client())
    iniciar_sesion(c, "admin2@noir.co")
    return c


def test_cada_dueno_solo_retira_lo_suyo(app, admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    segundo = segundo_admin_con_sesion(app)
    # El primer admin (dueño 1) no puede retirar la parte del dueño 2
    r = retirar(admin_cliente, 2, 10000)
    assert Retiro.query.count() == 0 and "tus propios retiros" in r.get_data(as_text=True)
    # Ni el segundo la del primero
    assert "tus propios retiros" in retirar(segundo, 1, 10000).get_data(as_text=True)
    assert Retiro.query.count() == 0
    # Cada uno sí puede con la suya
    retirar(admin_cliente, 1, 10000)
    retirar(segundo, 2, 5000)
    assert sorted((r.dueno, r.monto) for r in Retiro.query.all()) == [(1, 10000), (2, 5000)]


def test_un_dueno_no_borra_el_retiro_del_otro(app, admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    segundo = segundo_admin_con_sesion(app)
    retirar(segundo, 2, 5000)
    retiro = Retiro.query.one()
    assert admin_cliente.post(f"/admin/retiros/{retiro.id}/eliminar", data={"token": TOKEN}).status_code == 403
    assert Retiro.query.count() == 1
    segundo.post(f"/admin/retiros/{retiro.id}/eliminar", data={"token": TOKEN})
    assert Retiro.query.count() == 0


def test_la_pantalla_solo_ofrece_retirar_al_dueno_que_la_ve(app, admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    segundo_admin_con_sesion(app)
    html = admin_cliente.get("/admin/retiros/").get_data(as_text=True)
    assert "(tú)" in html and "Segundo Admin</option>" not in html
    # Un tercer administrador no es dueño y no puede retirar
    from conftest import crear_usuario, iniciar_sesion, con_token
    crear_usuario("Tercer Admin", "admin3@noir.co", rol="admin")
    tercero = con_token(app.test_client())
    iniciar_sesion(tercero, "admin3@noir.co")
    assert "tus propios retiros" in retirar(tercero, 1, 1000).get_data(as_text=True)
    assert Retiro.query.count() == 0


def test_el_tope_es_el_dinero_en_mano_dejando_el_fondo_de_noir(app, admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    c = cuentas()
    # en mano: 663000 cobrados - 563000 del lote = 100000; el fondo de Noir (50000) se queda
    assert (c["en_mano"], c["reservado"], c["libre"]) == (100000, 50000, 50000)
    assert [f["puede_retirar"] for f in c["filas"]] == [25000, 25000]


def test_no_se_puede_retirar_si_el_dinero_no_esta_en_mano(admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    # un gasto grande se come el dinero en mano aunque la ganancia siga "disponible"
    crear_gasto(40000, "Publicidad", "Publicidad")
    c = cuentas()
    assert c["libre"] == 10000
    # lo libre se reparte por igual: 5000 para cada dueño
    assert [(f["disponible"], f["puede_retirar"]) for f in c["filas"]] == [(25000, 5000), (25000, 5000)]
    retirar(admin_cliente, 1, 5001)
    assert Retiro.query.count() == 0
    retirar(admin_cliente, 1, 5000)
    assert Retiro.query.count() == 1
    # al retirar uno, la parte del otro no cambia: sigue teniendo 5000
    c = cuentas()
    assert [f["puede_retirar"] for f in c["filas"]] == [0, 5000]


def test_la_barra_del_dinero_en_mano_suma_cien(admin_cliente, perfume):
    from app.retiros import barra_en_mano
    lote_pagado_con_ganancia(perfume)
    partes = barra_en_mano(cuentas())
    assert [(p["clase"], p["valor"], p["porcentaje"]) for p in partes] == [
        ("socios", 0, 0), ("d1", 25000, 25.0), ("d2", 25000, 25.0), ("capital", 50000, 50.0)]
    html = admin_cliente.get("/admin/retiros/").get_data(as_text=True)
    assert "¿Dónde está el dinero en mano?" in html and "Este mes ha retirado" in html


def test_para_retirar_solo_cuenta_la_ganancia_de_este_mes(admin_cliente, perfume):
    lote_pagado_con_ganancia(perfume)
    f = cuentas()["filas"][0]
    assert (f["ganancia_mes"], f["retirado_mes"], f["disponible_mes"]) == (25000, 0, 25000)
    # un retiro de un mes anterior no gasta la ganancia de este mes
    db.session.add(Retiro(fecha=hoy() - timedelta(days=45), dueno=1, monto=4000))
    db.session.commit()
    f = cuentas()["filas"][0]
    assert (f["retirado_mes"], f["disponible_mes"]) == (0, 25000)


def test_lo_que_no_se_retira_en_el_mes_pasa_a_capital_de_noir(admin_cliente, perfume):
    antes = hoy() - timedelta(days=45)
    lote = Lote(nombre="Lote viejo", costo=563000, fecha=antes - timedelta(days=30))
    lote.items = [LotePerfume(perfume_id=perfume.id)]
    db.session.add(lote)
    db.session.commit()
    crear_venta(perfume, total=663000, abonos=(663000,), fecha=antes)
    pago = crear_gasto(563000, "Pago", "Compra de perfumes", fecha=antes)
    pago.lote_id = lote.id
    db.session.commit()
    c = cuentas()
    f = c["filas"][0]
    # la ganancia se liberó hace mes y medio y nadie la retiró: ya no se puede retirar
    assert (f["ganancia_mes"], f["disponible_mes"], f["puede_retirar"]) == (0, 0, 0)
    assert (f["a_capital"], c["a_capital"]) == (25000, 50000)
    retirar(admin_cliente, 1, 1000)
    assert Retiro.query.count() == 0
    assert "Pasó a capital de Noir" in admin_cliente.get("/admin/retiros/").get_data(as_text=True)


def test_aviso_de_cierre_de_mes_en_retiros_y_dashboard(admin_cliente):
    for ruta in ("/admin/retiros/", "/admin/"):
        texto = admin_cliente.get(ruta).get_data(as_text=True)
        assert "aviso-cierre" in texto and "pasa a capital de Noir" in texto


def test_aviso_cierre_calcula_el_ultimo_dia_del_mes(app):
    from app.retiros import aviso_cierre, cuentas
    with app.app_context():
        a = aviso_cierre(cuentas())
        assert a["limite"].split(" de ")[0] in ("28", "29", "30", "31")
        assert a["siguiente"].startswith("1 de ")


def test_cuenta_clara_en_retiros_y_dashboard(admin_cliente):
    for ruta in ("/admin/retiros/", "/admin/"):
        texto = admin_cliente.get(ruta).get_data(as_text=True)
        assert "Se debe a los socios" in texto and "Libre para retirar" in texto and "desglose-frase" in texto
