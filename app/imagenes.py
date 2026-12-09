import io
import secrets
from PIL import Image

LADO_MAXIMO = 1000
PESO_QUE_NO_SE_TOCA = 120 * 1024


def optimizar(datos, tipo):
    """Achica la foto a máximo 1000 px y la guarda como WEBP liviano.
    Devuelve (datos, tipo). Si algo falla o ya es liviana, deja la original."""
    try:
        foto = Image.open(io.BytesIO(datos))
        ancho, alto = foto.size
        if len(datos) <= PESO_QUE_NO_SE_TOCA and max(ancho, alto) <= LADO_MAXIMO:
            return datos, tipo
        if foto.mode not in ("RGB", "RGBA"):
            foto = foto.convert("RGBA" if "transparency" in foto.info else "RGB")
        foto.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
        salida = io.BytesIO()
        foto.save(salida, "WEBP", quality=82, method=4)
        nuevos = salida.getvalue()
        if len(nuevos) >= len(datos):
            return datos, tipo
        return nuevos, "webp"
    except Exception:
        return datos, tipo

