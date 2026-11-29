from flask import Blueprint, request, redirect, url_for, abort
from flask_login import login_required, current_user
from app.database import db
from app.models import Resena, Perfume
from app.seguridad import token_valido

resenas = Blueprint("resenas", __name__, url_prefix="/resenas")


def volver(codigo):
    # Regresa a la sección de reseñas del inicio con un código para mostrar el mensaje
    return redirect(url_for("tienda.inicio", resena=codigo) + "#resenas")


@resenas.route("/nueva", methods=["POST"])
@login_required
def nueva():
    if not token_valido():
        return volver("token")

    perfume_id = request.form.get("perfume_id", "").strip()
    estrellas = request.form.get("estrellas", "").strip()
    comentario = request.form.get("comentario", "").strip()

    perfume = None
    if perfume_id != "":
        perfume = db.session.get(Perfume, int(perfume_id)) if perfume_id.isdigit() else None
        if perfume is None:
            return volver("perfume")

    if not estrellas.isdigit() or not (1 <= int(estrellas) <= 5):
        return volver("estrellas")
    if len(comentario) < 10 or len(comentario) > 500:
        return volver("comentario")

    # Una reseña por persona para cada perfume (o para la página)
    ya = Resena.query.filter_by(usuario_id=current_user.id, perfume_id=perfume.id if perfume else None).first()
    if ya:
        return volver("repetida")

    db.session.add(Resena(usuario_id=current_user.id, perfume_id=perfume.id if perfume else None,
                          estrellas=int(estrellas), comentario=comentario))
    db.session.commit()
    return volver("ok")


@resenas.route("/<int:id>/eliminar", methods=["POST"])
@login_required
def eliminar(id):
    if not token_valido():
        return volver("token")

    resena = db.session.get(Resena, id)
    if resena is None:
        return volver("noexiste")
    # La puede borrar quien la escribió o un administrador
    if resena.usuario_id != current_user.id and current_user.rol != "admin":
        abort(403)

    db.session.delete(resena)
    db.session.commit()
    return volver("borrada")
