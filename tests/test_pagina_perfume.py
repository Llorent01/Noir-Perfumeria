from conftest import TOKEN
from app.models import Resena
from app.tienda import url_de


def test_pagina_del_perfume_carga(cliente, perfume):
    r = cliente.get(url_de(perfume))
    assert r.status_code == 200
    assert perfume.nombre.encode() in r.data
    assert b"Rese" in r.data


def test_la_direccion_funciona_sin_el_nombre(cliente, perfume):
    assert cliente.get(f"/perfume/{perfume.id}").status_code == 200


def test_perfume_que_no_existe_da_404(cliente):
    assert cliente.get("/perfume/9999").status_code == 404


def test_api_trae_la_direccion_de_cada_perfume(cliente, perfume):
    dato = [d for d in cliente.get("/api/perfumes").get_json() if d["id"] == perfume.id][0]
    assert dato["url"] == url_de(perfume)
    assert dato["url"].startswith(f"/perfume/{perfume.id}/")


def test_resena_escrita_en_la_pagina_vuelve_a_la_pagina(app, admin_cliente, perfume):
    r = admin_cliente.post("/resenas/nueva", data={"token": TOKEN, "perfume_id": perfume.id, "desde": "perfume",
                                                    "estrellas": "5", "comentario": "Huele increíble y dura mucho"})
    assert r.status_code == 302
    assert r.headers["Location"].startswith(f"/perfume/{perfume.id}/")
    assert Resena.query.filter_by(perfume_id=perfume.id).count() == 1
    pagina = admin_cliente.get(url_de(perfume))
    assert b"Huele incre" in pagina.data


def test_las_resenas_de_otro_perfume_no_salen_aqui(app, admin_cliente, perfume, perfume2):
    admin_cliente.post("/resenas/nueva", data={"token": TOKEN, "perfume_id": perfume2.id,
                                                "estrellas": "4", "comentario": "Comentario del otro perfume"})
    assert b"Comentario del otro perfume" not in admin_cliente.get(url_de(perfume)).data


def test_error_de_resena_vuelve_a_la_pagina(app, admin_cliente, perfume):
    r = admin_cliente.post("/resenas/nueva", data={"token": TOKEN, "perfume_id": perfume.id, "desde": "perfume",
                                                    "estrellas": "5", "comentario": "corto"})
    assert r.headers["Location"].startswith(f"/perfume/{perfume.id}/")
    assert "resena=comentario" in r.headers["Location"]


def test_el_inicio_ya_no_trae_el_modal(cliente):
    assert b"modalOverlay" not in cliente.get("/").data


def test_el_inicio_solo_muestra_resenas_de_la_pagina(app, admin_cliente, cliente, perfume):
    admin_cliente.post("/resenas/nueva", data={"token": TOKEN, "perfume_id": perfume.id, "desde": "perfume",
                                                "estrellas": "5", "comentario": "Comentario de un perfume"})
    admin_cliente.post("/resenas/nueva", data={"token": TOKEN, "perfume_id": "",
                                                "estrellas": "4", "comentario": "Comentario sobre la pagina"})
    inicio = cliente.get("/").data
    assert b"Comentario sobre la pagina" in inicio
    assert b"Comentario de un perfume" not in inicio
    assert b"rePerfume" not in inicio


def test_los_estaticos_llevan_version_para_no_usar_cache_viejo(app, cliente):
    import os
    for nombre in ("styles.css", "script.js"):
        with open(os.path.join(app.static_folder, nombre), "w") as f:
            f.write("/* prueba */")
    html = cliente.get("/").get_data(as_text=True)
    assert "styles.css?v=" in html and "script.js?v=" in html


def test_el_javascript_no_llama_funciones_del_modal_que_ya_no_existen():
    import os
    carpeta = os.path.join(os.path.dirname(__file__), "..", "public", "static")
    for archivo in ("script.js", "perfume.js"):
        texto = open(os.path.join(carpeta, archivo), encoding="utf-8").read()
        assert "closeModal" not in texto and "openModal" not in texto, archivo


def test_el_carrito_se_guarda_en_el_navegador_para_no_perderse_al_cambiar_de_pagina():
    import os
    ruta = os.path.join(os.path.dirname(__file__), "..", "public", "static", "script.js")
    texto = open(ruta, encoding="utf-8").read()
    assert "noir_carrito" in texto and "cargarCarrito();" in texto


def test_animaciones_noir_presentes():
    import os
    carpeta = os.path.join(os.path.dirname(__file__), "..", "public", "static")
    css = open(os.path.join(carpeta, "styles.css"), encoding="utf-8").read()
    js = open(os.path.join(carpeta, "script.js"), encoding="utf-8").read()
    assert "@view-transition" in css
    assert "cardEntra" in css and "contadorPulso" in css and "precioCambia" in css
    assert "function pulsoCarrito" in js and "function confirmarBoton" in js


def test_entrada_animada_solo_en_el_inicio_y_barra_de_progreso_en_ambas(cliente, perfume):
    inicio = cliente.get("/").get_data(as_text=True)
    assert 'id="intro"' in inicio and "noir_intro" in inicio and "progresoScroll" in inicio
    pagina = cliente.get(f"/perfume/{perfume.id}").get_data(as_text=True)
    assert 'id="intro"' not in pagina and "progresoScroll" in pagina


def test_tienda_tiene_orden_y_favoritos(cliente):
    inicio = cliente.get("/").get_data(as_text=True)
    assert 'id="filterSort"' in inicio and 'id="filterFavoritos"' in inicio


def test_ficha_tiene_lugar_para_el_corazon(cliente, perfume):
    pagina = cliente.get(f"/perfume/{perfume.id}").get_data(as_text=True)
    assert 'id="ppFavLugar"' in pagina


def test_codigo_de_favoritos_agregar_y_avisame_presentes():
    import os
    carpeta = os.path.join(os.path.dirname(__file__), "..", "public", "static")
    js = open(os.path.join(carpeta, "script.js"), encoding="utf-8").read()
    perfil = open(os.path.join(carpeta, "perfume.js"), encoding="utf-8").read()
    assert "noir_favoritos" in js and "function avisameLink" in js
    assert 'class="btn btn-primary btn-sm btn-block add-cart-btn"' in js
    assert "avisameLink(p)" in perfil
