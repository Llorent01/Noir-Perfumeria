from app.models import Perfume

ATAQUES = ["' OR '1'='1", "'; DROP TABLE perfumes; --", "%' UNION SELECT * FROM usuarios --"]
RUTAS = ["/admin/perfumes/", "/admin/ventas/", "/admin/gastos/", "/admin/usuarios/",
         "/admin/api/perfumes", "/admin/api/ventas"]


def test_busquedas_no_permiten_inyeccion_sql(admin_cliente, perfume):
    for ataque in ATAQUES:
        for ruta in RUTAS:
            r = admin_cliente.get(ruta, query_string={"buscar": ataque, "q": ataque})
            assert r.status_code == 200, ruta
    # las tablas siguen ahí
    assert Perfume.query.count() >= 1
