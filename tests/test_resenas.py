from conftest import TOKEN
from app.database import db
from app.models import Resena, Usuario


def dejar(cliente, perfume_id="", estrellas="5", comentario="Excelente atención y rápido.", token=TOKEN):
    return cliente.post("/resenas/nueva", data={"token": token, "perfume_id": perfume_id,
                                                 "estrellas": estrellas, "comentario": comentario})


def test_la_gente_sin_cuenta_no_puede_opinar(cliente):
    r = cliente.post("/resenas/nueva", data={"token": TOKEN, "estrellas": "5", "comentario": "Muy buena tienda"})
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert Resena.query.count() == 0


def test_cliente_deja_resena_de_un_perfume_y_se_ve_publica(cliente_normal, cliente, perfume):
    from app.tienda import url_de
    r = dejar(cliente_normal, perfume_id=str(perfume.id), estrellas="4", comentario="Dura muchísimo, me encantó.")
    assert r.status_code == 302 and "resena=ok" in r.headers["Location"]
    # cualquiera, incluso sin cuenta, la ve en la página del perfume (no en el inicio)
    html = cliente.get(url_de(perfume)).get_data(as_text=True)
    assert "Dura muchísimo, me encantó." in html
    assert "Cliente" in html  # solo el primer nombre del autor
    assert "Cliente Uno" not in html.split('id="resenas"')[1].split("</section>")[0]
    assert "Dura muchísimo, me encantó." not in cliente.get("/").get_data(as_text=True)


def test_resena_sobre_la_pagina(cliente_normal):
    dejar(cliente_normal, perfume_id="", estrellas="5")
    r = Resena.query.first()
    assert r.perfume_id is None and r.estrellas == 5


def test_validaciones(cliente_normal, perfume):
    for datos in ({"estrellas": "0"}, {"estrellas": "6"}, {"estrellas": "abc"}, {"estrellas": ""},
                  {"comentario": "corto"}, {"comentario": "x" * 501}, {"perfume_id": "9999"}, {"perfume_id": "abc"}):
        dejar(cliente_normal, **datos)
    assert Resena.query.count() == 0


def test_solo_una_resena_por_perfume_y_una_de_la_pagina(cliente_normal, perfume):
    dejar(cliente_normal, perfume_id=str(perfume.id))
    r = dejar(cliente_normal, perfume_id=str(perfume.id))
    assert "resena=repetida" in r.headers["Location"]
    dejar(cliente_normal, perfume_id="")
    r = dejar(cliente_normal, perfume_id="")
    assert "resena=repetida" in r.headers["Location"]
    assert Resena.query.count() == 2


def test_sin_token_no_se_guarda(cliente_normal):
    r = dejar(cliente_normal, token="malo")
    assert "resena=token" in r.headers["Location"] and Resena.query.count() == 0


def test_el_texto_se_escapa(cliente_normal, cliente):
    dejar(cliente_normal, comentario="<script>alert(1)</script> hola")
    html = cliente.get("/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_la_autora_puede_borrar_la_suya_y_otro_cliente_no(app, cliente_normal, admin_cliente):
    dejar(cliente_normal)
    r = Resena.query.first()
    otro = app.test_client()
    from conftest import con_token, crear_usuario, iniciar_sesion
    crear_usuario("Otra Persona", "otra@noir.co")
    con_token(otro)
    iniciar_sesion(otro, "otra@noir.co")
    assert otro.post(f"/resenas/{r.id}/eliminar", data={"token": TOKEN}).status_code in (302, 403)
    assert Resena.query.count() == 1
    resp = cliente_normal.post(f"/resenas/{r.id}/eliminar", data={"token": TOKEN})
    assert resp.status_code == 302 and Resena.query.count() == 0


def test_el_admin_puede_borrar_cualquier_resena(cliente_normal, admin_cliente):
    dejar(cliente_normal)
    r = Resena.query.first()
    resp = admin_cliente.post(f"/resenas/{r.id}/eliminar", data={"token": TOKEN})
    assert resp.status_code == 302 and Resena.query.count() == 0


def test_promedio_y_conteo_en_el_inicio(app, cliente_normal, admin_cliente, cliente):
    dejar(cliente_normal, estrellas="5")
    dejar(admin_cliente, estrellas="4")
    html = cliente.get("/").get_data(as_text=True)
    assert "<strong>4.5</strong> de 5" in html and "2 reseñas" in html


def test_formulario_solo_aparece_con_sesion(cliente_normal, cliente):
    assert 'action="/resenas/nueva"' in cliente_normal.get("/").get_data(as_text=True)
    anonimo = cliente.get("/").get_data(as_text=True)
    assert 'action="/resenas/nueva"' not in anonimo and "necesitas una cuenta" in anonimo


def test_borrar_usuario_borra_sus_resenas(app, cliente_normal, admin_cliente):
    dejar(cliente_normal)
    u = Usuario.query.filter_by(correo="cliente@noir.co").first()
    admin_cliente.post(f"/admin/usuarios/{u.id}/eliminar", data={"token": TOKEN})
    assert Resena.query.count() == 0
