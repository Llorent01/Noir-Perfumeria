import unicodedata
from app.database import db
from app.models import Nota, PerfumeNota

NIVELES = ["salida", "corazon", "base"]
MAXIMO_POR_NIVEL = 10
MAXIMO_LETRAS = 40


def limpiar(texto):
    return " ".join(texto.split())


def clave_de(nombre):
    """Sin tildes ni mayúsculas, para que Ámbar, ámbar y ambar sean la misma nota."""
    sin_tildes = unicodedata.normalize("NFD", nombre)
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return limpiar(sin_tildes).lower()


def leer_lista(texto):
    """Pasa "manzana, lavanda, bergamota" a una lista sin repetidas. Devuelve (lista, error)."""
    notas = []
    vistas = set()
    for parte in texto.replace("\n", ",").split(","):
        nombre = limpiar(parte)
        if nombre == "" or clave_de(nombre) in vistas:
            continue
        if len(nombre) > MAXIMO_LETRAS:
            return [], "Cada nota debe tener máximo " + str(MAXIMO_LETRAS) + " letras."
        vistas.add(clave_de(nombre))
        notas.append(nombre)
    if len(notas) > MAXIMO_POR_NIVEL:
        return [], "Cada nivel puede tener hasta " + str(MAXIMO_POR_NIVEL) + " notas."
    return notas, ""


def guardar_piramide(perfume, por_nivel):
    """por_nivel: {"salida": [...], "corazon": [...], "base": [...]}.
    Una nota solo cuenta una vez por perfume (gana el primer nivel donde aparece)."""
    quiero = {}
    orden = 0
    for nivel in NIVELES:
        for nombre in por_nivel.get(nivel, []):
            clave = clave_de(nombre)
            if clave in quiero:
                continue
            quiero[clave] = (nombre, nivel, orden)
            orden += 1

    actuales = {fila.nota.clave: fila for fila in perfume.piramide}
    for clave, fila in actuales.items():
        if clave not in quiero:
            perfume.piramide.remove(fila)
    for clave, (nombre, nivel, orden) in quiero.items():
        if clave in actuales:
            actuales[clave].nivel = nivel
            actuales[clave].orden = orden
            continue
        nota = Nota.query.filter_by(clave=clave).first()
        if nota is None:
            nota = Nota(nombre=nombre.lower(), clave=clave)
            db.session.add(nota)
        perfume.piramide.append(PerfumeNota(nota=nota, nivel=nivel, orden=orden))


def texto_de_nivel(perfume, nivel):
    return ", ".join(f.nota.nombre for f in perfume.piramide if f.nivel == nivel)


def piramide_de(perfume):
    """Para la tienda: cada nota con su nombre y su clave (la clave sirve para buscar otros perfumes)."""
    datos = {nivel: [] for nivel in NIVELES}
    for fila in perfume.piramide:
        datos[fila.nivel].append({"n": fila.nota.nombre, "k": fila.nota.clave})
    return datos
