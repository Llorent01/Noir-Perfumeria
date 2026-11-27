import os
from app import crear_app

app = crear_app()

if __name__ == "__main__":
    # En desarrollo: FLASK_DEBUG=1 en el .env. Para entregar o publicar, déjalo en 0.
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
