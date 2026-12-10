from flask import Blueprint, request, redirect, url_for, abort
from flask_login import login_required, current_user
from app.database import db
from app.models import Resena, Perfume
from app.seguridad import token_valido
from app.tienda import url_de

resenas = Blueprint("resenas", __name__, url_prefix="/resenas")


def volver(codigo, perfume_id=None):
    # Regresa a las reseñas con un código para mostrar el mensaje: a la página del perfume
    # si la reseña se escribió ahí, y si no al inicio
    if perfume_id:
        perfume = db.session.get(Perfume, perfume_id)
        if perfume is not None:
            return redirect(url_for("tienda.perfume", id=perfume.id, slug=url_de(perfume).split("/")[-1], resena=codigo) + "#resenas")
    return redirect(url_for("tienda.inicio", resena=codigo) + "#resenas")


@resenas.route("/nueva", methods=["POST"])
@login_required
def nueva():
    perfume_id = request.form.get("perfume_id", "").strip()
    # Si la reseña se escribió en la página de un perfume, se vuelve a esa página
    destino = int(perfume_id) if perfume_id.isdigit() and request.form.get("desde") == "perfume" else None
    if not token_valido():
        return volver("token", destino)

    estrellas = request.form.get("estrellas", "").strip()
    comentario = request.form.get("comentario", "").strip()

    perfume = None
    if perfume_id != "":
        perfume = db.session.get(Perfume, int(perfume_id)) if perfume_id.isdigit() else None
        if perfume is None:
            return volver("perfume", destino)

    if not estrellas.isdigit() or not (1 <= int(estrellas) <= 5):
        return volver("estrellas", destino)
    if len(comentario) < 10 or len(comentario) > 500:
        return volver("comentario", destino)

    # Una reseña por persona para cada perfume (o para la página)
    ya = Resena.query.filter_by(usuario_id=current_user.id, perfume_id=perfume.id if perfume else None).first()
    if ya:
        return volver("repetida", destino)

    db.session.add(Resena(usuario_id=current_user.id, perfume_id=perfume.id if perfume else None,
                          estrellas=int(estrellas), comentario=comentario))
    db.session.commit()
    return volver("ok", destino)


@resenas.route("/<int:id>/eliminar", methods=["POST"])
@login_required
def eliminar(id):
    desde = request.form.get("desde_perfume", "")
    destino = int(desde) if desde.isdigit() else None
    if not token_valido():
        return volver("token", destino)

    resena = db.session.get(Resena, id)
    if resena is None:
        return volver("noexiste", destino)
    # La puede borrar quien la escribió o un administrador
    if resena.usuario_id != current_user.id and current_user.rol != "admin":
        abort(403)

    db.session.delete(resena)
    db.session.commit()
    return volver("borrada", destino)
