from conftest import TOKEN
from app.database import db
from app.models import Promo


def datos(**cambio):
    d = {"token": TOKEN, "nombre": "3 decants árabes", "ml": "5", "precio": "65000",
         "arabe": "3", "disenador": "0", "activa": "1"}
    d.update(cambio)
    return d


def test_crear_promo_y_verla_en_la_api(app, admin_cliente, cliente):
    r = admin_cliente.post("/admin/promos/nueva", data=datos())
    assert r.status_code == 302
    lista = cliente.get("/api/promos").get_json()
    assert len(lista) == 1
    assert lista[0]["price"] == 65000 and lista[0]["rules"] == [{"type": "arabe", "qty": 3}]


def test_promo_mixta(app, admin_cliente, cliente):
    admin_cliente.post("/admin/promos/nueva", data=datos(nombre="2 árabes y 1 diseñador", arabe="2", disenador="1", precio="80000"))
    reglas = cliente.get("/api/promos").get_json()[0]["rules"]
    assert {"type": "arabe", "qty": 2} in reglas and {"type": "disenador", "qty": 1} in reglas


def test_promo_pausada_no_sale_en_la_tienda(app, admin_cliente, cliente):
    admin_cliente.post("/admin/promos/nueva", data=datos())
    p = Promo.query.first()
    admin_cliente.post(f"/admin/promos/{p.id}/activar", data={"token": TOKEN})
    assert cliente.get("/api/promos").get_json() == []


def test_promo_invalida_no_se_guarda(app, admin_cliente):
    for malo in (datos(precio="0"), datos(arabe="1"), datos(ml="7"), datos(nombre=""), datos(arabe="x")):
        assert admin_cliente.post("/admin/promos/nueva", data=malo).status_code == 200
    assert Promo.query.count() == 0


def test_editar_y_eliminar_promo(app, admin_cliente):
    admin_cliente.post("/admin/promos/nueva", data=datos())
    p = Promo.query.first()
    admin_cliente.post(f"/admin/promos/{p.id}/editar", data=datos(precio="60000", arabe="2", disenador="1"))
    db.session.expire_all()
    p = Promo.query.first()
    assert p.precio == 60000 and p.cantidad("arabe") == 2 and p.cantidad("disenador") == 1
    admin_cliente.post(f"/admin/promos/{p.id}/eliminar", data={"token": TOKEN})
    assert Promo.query.count() == 0


def test_solo_admin_entra_a_promociones(cliente):
    assert cliente.get("/admin/promos/").status_code in (302, 401, 403)
    assert cliente.post("/admin/promos/nueva", data=datos()).status_code in (302, 400, 401, 403)


def test_tipo_del_perfume_va_en_la_api(app, admin_cliente, perfume):
    from test_perfumes import enviar
    enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", tipo="disenador", imagen=(None, ""))
    dato = [d for d in admin_cliente.get("/api/perfumes").get_json() if d["id"] == perfume.id][0]
    assert dato["type"] == "disenador"
