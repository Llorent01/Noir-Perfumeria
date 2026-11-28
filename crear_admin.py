"""Crea (o actualiza) una cuenta de administrador sin escribir contraseñas en el código.

Uso:  python crear_admin.py
"""
import getpass
from app import crear_app
from app.auth import hash_clave
from app.database import db
from app.models import Usuario

app = crear_app()

with app.app_context():
    nombre = input("Nombre del administrador: ").strip()
    correo = input("Correo: ").strip().lower()

    if nombre == "" or "@" not in correo or "." not in correo:
        raise SystemExit("Nombre o correo no válidos.")

    clave = getpass.getpass("Contraseña (mínimo 6 caracteres): ")
    repetir = getpass.getpass("Repite la contraseña: ")
    if len(clave) < 6 or clave != repetir:
        raise SystemExit("La contraseña es muy corta o no coincide.")

    existente = Usuario.query.filter_by(correo=correo).first()
    if existente:
        respuesta = input("Ese correo ya existe. ¿Convertirlo en administrador y cambiar su contraseña? (s/n): ")
        if respuesta.strip().lower() != "s":
            raise SystemExit("No se hizo ningún cambio.")
        existente.nombre = nombre
        existente.rol = "admin"
        existente.estado = 1
        existente.contrasena = hash_clave(clave)
    else:
        db.session.add(Usuario(nombre=nombre, correo=correo, contrasena=hash_clave(clave), rol="admin"))

    db.session.commit()
    print("Listo: el administrador", correo, "quedó guardado.")
