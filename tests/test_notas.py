from conftest import TOKEN
from app.notas import clave_de, leer_lista
from app.models import Nota, PerfumeNota
from test_perfumes import enviar, url_de


def test_clave_ignora_tildes_y_mayusculas():
    assert clave_de("  Ámbar  Gris ") == "ambar gris"


def test_leer_lista_quita_repetidas_y_vacias():
    notas, error = leer_lista("Ámbar, ambar,, Lavanda\nmanzana")
    assert notas == ["Ámbar", "Lavanda", "manzana"] and error == ""


def test_leer_lista_errores():
    assert leer_lista("a" * 41)[1] != ""
    assert leer_lista(",".join(str(i) for i in range(11)))[1] != ""


def test_guardar_piramide_y_api(app, admin_cliente, perfume, perfume2):
    for p, sal in ((perfume, "Manzana, Lavanda"), (perfume2, "lavanda")):
        r = enviar(admin_cliente, f"/admin/perfume/{p.id}/editar", notas_salida=sal,
                   notas_corazon="Cedro", notas_base="Ámbar", imagen=(None, ""))
        assert r.status_code == 302
    assert Nota.query.filter_by(clave="lavanda").count() == 1
    datos = admin_cliente.get("/api/perfumes").get_json()
    por_id = {d["id"]: d for d in datos}
    pir = por_id[perfume.id]["pyramid"]
    assert [n["n"] for n in pir["salida"]] == ["manzana", "lavanda"]
    assert pir["base"][0]["k"] == "ambar"
    # al editar de nuevo se quitan las notas que ya no están
    enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", notas_salida="Lavanda", imagen=(None, ""))
    assert PerfumeNota.query.filter_by(perfume_id=perfume.id).count() == 1


def test_nota_muy_larga_no_guarda(admin_cliente, perfume):
    r = enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", notas_salida="x" * 50, imagen=(None, ""))
    assert r.status_code == 200
