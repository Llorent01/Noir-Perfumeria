import io
import os
from conftest import TOKEN, crear_venta
from app.database import db
from app.models import Perfume

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def url_de(app, perfume):
    with app.test_request_context():
        return perfume.url_imagen


def datos(**cambios):
    base = {"token": TOKEN, "nombre": "Nuevo", "marca": "Marca", "genero": "Hombre", "familia": "Fam",
            "familia_tag": "Tag", "precio5": "25000", "precio10": "45000", "disponible": "1",
            "imagen": (io.BytesIO(PNG), "foto.png")}
    base.update(cambios)
    return base


def enviar(c, url, **cambios):
    return c.post(url, data=datos(**cambios), content_type="multipart/form-data")


def test_lista_busqueda(admin_cliente, perfume, perfume2):
    texto = admin_cliente.get("/admin/perfumes/?buscar=afn").get_data(as_text=True)
    assert "9PM" in texto and "Hawas" not in texto


def test_crear_perfume_con_imagen_y_precios(app, admin_cliente):
    r = enviar(admin_cliente, "/admin/perfume/nuevo", precio100="300000", precio15="60000")
    assert r.status_code == 302
    p = Perfume.query.filter_by(nombre="Nuevo").first()
    assert {t.ml: t.precio for t in p.tamanos} == {5: 25000, 10: 45000, 15: 60000, 100: 300000}
    assert p.imagen.startswith("db:") and p.imagen_tipo == "png" and p.imagen_datos == PNG
    assert not os.path.exists(os.path.join(app.static_folder, "img", "Perfume 100ml", "foto.png"))


def test_imagen_subida_se_sirve_desde_la_base_de_datos(app, admin_cliente, cliente):
    enviar(admin_cliente, "/admin/perfume/nuevo")
    p = Perfume.query.filter_by(nombre="Nuevo").first()
    url = url_de(app, p)
    r = cliente.get(url)
    assert r.status_code == 200 and r.mimetype == "image/png" and r.data == PNG
    assert "immutable" in r.headers["Cache-Control"] and r.headers["X-Content-Type-Options"] == "nosniff"
    assert cliente.get("/api/perfumes").get_json()[-1]["image"] == url


def test_imagen_nueva_reemplaza_a_la_anterior_y_cambia_la_url(app, admin_cliente, cliente):
    enviar(admin_cliente, "/admin/perfume/nuevo")
    p = Perfume.query.filter_by(nombre="Nuevo").first()
    antes = url_de(app, p)
    jpg = b"\xff\xd8\xff" + b"1" * 40
    enviar(admin_cliente, f"/admin/perfume/{p.id}/editar", imagen=(io.BytesIO(jpg), "otra.jpg"))
    db.session.refresh(p)
    assert url_de(app, p) != antes and p.imagen_tipo == "jpg"
    assert cliente.get(url_de(app, p)).data == jpg


def test_imagen_inexistente_da_404(cliente, perfume):
    assert cliente.get(f"/imagen/{perfume.id}").status_code == 404
    assert cliente.get("/imagen/99999").status_code == 404


def test_validaciones_de_perfume(admin_cliente):
    casos = [({"precio5": "abc"}, "obligatorios"), ({"precio10": ""}, "obligatorios"), ({"nombre": ""}, "Completa"),
             ({"genero": "Otro"}, "género"), ({"precio100": "-5"}, "opcionales"),
             ({"imagen": (io.BytesIO(b"no soy imagen"), "x.png")}, "JPG, PNG o WEBP")]
    for cambio, texto in casos:
        assert texto in enviar(admin_cliente, "/admin/perfume/nuevo", **cambio).get_data(as_text=True), texto
    assert Perfume.query.count() == 0


def test_imagen_obligatoria_al_crear_pero_no_al_editar(app, admin_cliente, perfume):
    assert "imagen" in enviar(admin_cliente, "/admin/perfume/nuevo", imagen=(io.BytesIO(b""), "")).get_data(as_text=True).lower()
    r = enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", nombre="9PM Editado", imagen=(io.BytesIO(b""), ""))
    assert r.status_code == 302
    db.session.refresh(perfume)
    assert perfume.nombre == "9PM Editado" and perfume.imagen == "img/a.jpg"
    assert url_de(app, perfume).endswith("/static/img/a.jpg")


def test_editar_quita_presentacion_vacia(admin_cliente, perfume):
    enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", precio100="", imagen=(io.BytesIO(b""), ""))
    db.session.refresh(perfume)
    assert sorted(t.ml for t in perfume.tamanos) == [5, 10]


def test_sin_token_no_guarda(admin_cliente):
    enviar(admin_cliente, "/admin/perfume/nuevo", token="falso")
    assert Perfume.query.count() == 0


def test_eliminar_perfume(admin_cliente, perfume):
    r = admin_cliente.post(f"/admin/perfume/{perfume.id}/eliminar", data={"token": TOKEN})
    assert "msg=eliminado" in r.headers["Location"] and Perfume.query.count() == 0


def test_no_elimina_perfume_con_ventas(admin_cliente, perfume):
    crear_venta(perfume)
    r = admin_cliente.post(f"/admin/perfume/{perfume.id}/eliminar", data={"token": TOKEN})
    assert "conpedidos" in r.headers["Location"] and Perfume.query.count() == 1


def test_perfume_inexistente_da_404(admin_cliente):
    assert admin_cliente.get("/admin/perfume/999/editar").status_code == 404


def test_foto_grande_se_achica_al_subirla(app, admin_cliente):
    import io
    from PIL import Image
    grande = io.BytesIO()
    Image.effect_noise((1300, 1700), 90).convert("RGB").save(grande, "JPEG", quality=40)
    original = grande.getvalue()
    assert 120 * 1024 < len(original) < 2 * 1024 * 1024
    enviar(admin_cliente, "/admin/perfume/nuevo", imagen=(io.BytesIO(original), "grande.jpg"))
    p = Perfume.query.order_by(Perfume.id.desc()).first()
    assert p.imagen_tipo == "webp" and len(p.imagen_datos) < len(original)
    assert max(Image.open(io.BytesIO(p.imagen_datos)).size) <= 1000



def test_oferta_del_frasco_aparece_en_la_api(app, admin_cliente, perfume):
    r = enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", precio100="200000",
               precio_oferta="170000", etiqueta_oferta="Precio navideño", imagen=(None, ""))
    assert r.status_code == 302
    dato = [d for d in admin_cliente.get("/api/perfumes").get_json() if d["id"] == perfume.id][0]
    assert dato["full100"] == 200000 and dato["offer100"] == 170000 and dato["offerLabel"] == "Precio navideño"
    # al vaciar el campo se quita la oferta
    enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", precio100="200000", precio_oferta="", imagen=(None, ""))
    dato = [d for d in admin_cliente.get("/api/perfumes").get_json() if d["id"] == perfume.id][0]
    assert "offer100" not in dato


def test_oferta_mayor_al_precio_normal_no_se_guarda(app, admin_cliente, perfume):
    r = enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", precio100="200000",
               precio_oferta="250000", imagen=(None, ""))
    assert r.status_code == 200
    r = enviar(admin_cliente, f"/admin/perfume/{perfume.id}/editar", precio100="",
               precio_oferta="100", imagen=(None, ""))
    assert r.status_code == 200


def test_perfume_se_guarda_sin_tipo_de_fragancia(app, admin_cliente):
    datos_nuevo = datos(nombre="Sin tipo", familia="Aromático Fresco")
    datos_nuevo.pop("familia_tag")
    r = admin_cliente.post("/admin/perfume/nuevo", data=datos_nuevo, content_type="multipart/form-data")
    assert r.status_code == 302
    dato = [d for d in admin_cliente.get("/api/perfumes").get_json() if d["name"] == "Sin tipo"][0]
    assert dato["family"] == "Aromático Fresco" and "familyTag" not in dato


def test_formulario_ya_no_pide_tipo_de_fragancia(admin_cliente):
    assert b"familia_tag" not in admin_cliente.get("/admin/perfume/nuevo").data


def test_datos_extra_se_guardan_y_salen_en_la_ficha(admin_cliente, cliente):
    r = enviar(admin_cliente, "/admin/perfume/nuevo", anio="2019", pais="Emiratos Árabes", clima="Noches frescas")
    assert r.status_code == 302
    p = Perfume.query.filter_by(nombre="Nuevo").first()
    assert (p.anio, p.pais, p.clima) == (2019, "Emiratos Árabes", "Noches frescas")
    pagina = cliente.get(f"/perfume/{p.id}").get_data(as_text=True)
    assert "2019" in pagina and "Emiratos" in pagina and "Noches frescas" in pagina


def test_datos_extra_son_opcionales_y_no_salen_vacios(admin_cliente, cliente):
    enviar(admin_cliente, "/admin/perfume/nuevo")
    p = Perfume.query.filter_by(nombre="Nuevo").first()
    assert p.anio is None and p.pais is None and p.clima is None
    pagina = cliente.get(f"/perfume/{p.id}").get_data(as_text=True)
    assert "<dt>Año</dt>" not in pagina and "<dt>País</dt>" not in pagina and "<dt>Clima</dt>" not in pagina


def test_anio_invalido_da_error(admin_cliente):
    r = enviar(admin_cliente, "/admin/perfume/nuevo", anio="abc")
    assert r.status_code == 200 and "año de lanzamiento" in r.get_data(as_text=True)
    assert Perfume.query.filter_by(nombre="Nuevo").first() is None
