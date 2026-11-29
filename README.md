# Noir · Tienda de decants de perfume

Aplicación web de **Noir**, un negocio de decants (porciones de 5 ML y 10 ML) y frascos de 100 ML.
Tiene dos partes: una **tienda pública** para ver el catálogo y una **zona de administración** donde se
manejan perfumes, ventas con abonos, gastos, reportes y usuarios, con un dashboard del dinero del negocio.

## Funcionalidades

**Tienda (pública):** catálogo con filtros y búsqueda, ficha de cada perfume, carrito y pedido por WhatsApp.
Los perfumes, precios y disponibilidad se leen de la base de datos.

**Administración (solo rol `admin`):**

| Módulo | Qué permite |
|---|---|
| Dashboard | Dinero en mano, ganancia total, gastos, cobrado, por cobrar y vendido; gráfico de ingresos contra gastos de los últimos 6 meses; gastos por categoría; últimas ventas, mayores deudas y últimos movimientos. |
| Ventas | Registrar ventas (cliente, perfume, presentación, cantidad, total, cuánto pagó), ver lo que debe cada cliente, historial de abonos, búsqueda y filtro de "solo con deuda". |
| Gastos | Registrar, editar y eliminar gastos por categoría, con filtros por concepto, categoría y fechas. |
| Historial | Libro de movimientos: todo el dinero que entra (abonos) y sale (gastos), con filtros y exportación a CSV. |
| Reportes | Ventas filtradas por fechas, perfume, marca y presentación, con totales por período, gráfico y exportación a CSV con los mismos filtros. |
| Perfumes | Listar, buscar, agregar, editar y eliminar perfumes, con imagen y precios por presentación. |
| Usuarios | Listar, buscar, crear, editar (nombre, correo, rol, estado, contraseña) y eliminar usuarios. |

### Cómo se calcula el dinero

Todo se maneja en pesos enteros (sin decimales) para evitar errores de redondeo.

| Concepto | Fórmula |
|---|---|
| Vendido | Suma del total de todas las ventas |
| Cobrado | Suma de todos los abonos (dinero que realmente entró) |
| Por cobrar | Vendido − Cobrado |
| Gastos | Suma de todos los gastos registrados |
| **Dinero en mano** | **Cobrado − Gastos** |
| Ganancia total | Vendido − Gastos (cuando se cobre todo lo pendiente) |

> Para que la ganancia sea realista, registra como gasto también la **compra de perfumes** (categoría "Compra de perfumes").

### Reglas importantes

- Un administrador no puede eliminarse ni quitarse su propio rol ni desactivarse.
- Al eliminar un usuario **se conservan sus ventas** (solo se desvincula la cuenta).
- Un perfume con ventas registradas no se puede eliminar.
- Un abono no puede ser mayor que lo que el cliente debe; el pago de una venta no puede superar su total.
- Un gasto no puede tener fecha futura ni monto menor o igual a cero.

## Tecnologías

- **Backend:** Python 3.10+, Flask 3, Flask-SQLAlchemy, Flask-Login, Jinja2, PyMySQL, bcrypt.
- **Base de datos:** MySQL / MariaDB (XAMPP + phpMyAdmin).
- **Frontend:** HTML5 semántico, CSS3 propio, JavaScript sin librerías (eventos, validaciones, `fetch`), gráficos en SVG generados sin librerías.
- **Fuentes:** Cormorant Garamond y Jost, incluidas en `public/static/fonts` (el sitio no necesita internet para verse bien).
- **Pruebas:** pytest.

## Estructura

```
noir_flask/
├── run.py                 # arranca la aplicación
├── crear_admin.py         # crea o actualiza un administrador (pide los datos por consola)
├── requirements.txt       # dependencias
├── requirements-dev.txt   # dependencias + pytest
├── .env.example           # plantilla de configuración (copiar a .env)
├── app/
│   ├── __init__.py        # crea la app, registra módulos y páginas de error
│   ├── database.py        # arma la URL de MySQL con las variables del .env
│   ├── models.py          # MODELO: tablas
│   ├── auth.py            # login, registro, cuenta, roles
│   ├── tienda.py          # tienda pública y API del catálogo
│   ├── admin.py           # CRUD de perfumes
│   ├── ventas.py          # ventas y abonos
│   ├── gastos.py          # gastos
│   ├── usuarios.py        # CRUD de usuarios
│   ├── dashboard.py       # dashboard e historial
│   ├── reportes.py        # reportes y exportación CSV
│   ├── api.py             # búsquedas JSON para fetch
│   ├── finanzas.py        # cálculos de dinero
│   ├── seguridad.py       # token anti-CSRF
│   ├── utilidades.py      # fechas, pesos y CSV
│   ├── templates/         # VISTAS (Jinja2)
│   └── (los estáticos están en public/static)
├── database/
│   ├── schema.sql         # esquema completo (base nueva)
│   └── migracion.sql      # actualización para una base que ya tiene datos
├── docs/modelo_er.png     # diagrama entidad-relación
└── tests/                 # pruebas automáticas
```

Arquitectura **MVT**: los modelos están en `models.py`, la lógica en los módulos de rutas y las plantillas
solo muestran datos (los cálculos viven en `finanzas.py`, no en las plantillas).

## Instalación (Windows + XAMPP)

1. **Requisitos:** Python 3.10 o superior y XAMPP.
2. **Base de datos:** abre XAMPP, inicia **MySQL** y entra a `http://localhost/phpmyadmin`.
   - *Base nueva:* pestaña **SQL** → pega el contenido de `database/schema.sql` → Continuar.
   - *Ya tienes la base `noir` con datos:* haz primero una copia (pestaña **Exportar**) y ejecuta `database/migracion.sql`.
3. **Entorno de Python**, dentro de la carpeta del proyecto:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. **Configuración:** copia `.env.example` a `.env` y ajusta los valores:
   ```
   copy .env.example .env
   ```
   | Variable | Para qué sirve |
   |---|---|
   | `MYSQL_HOST`, `MYSQL_PORT` | Dónde está MySQL (en XAMPP: `localhost` y `3306`) |
   | `MYSQL_USER`, `MYSQL_PASSWORD` | Usuario y contraseña de MySQL (XAMPP: `root` sin contraseña) |
   | `MYSQL_DATABASE` | Nombre de la base (`noir`) |
   | `SECRET_KEY` | Frase larga y secreta para firmar las sesiones. **Cámbiala.** |
   | `FLASK_DEBUG` | `1` solo mientras desarrollas; `0` para entregar o publicar |
5. **Primer administrador** (si tu base no tiene uno):
   ```
   python crear_admin.py
   ```
6. **Ejecutar:**
   ```
   python run.py
   ```
   Abre `http://127.0.0.1:5000/` (tienda) y `http://127.0.0.1:5000/login` (entrar al panel).

Para comprobar la conexión con la base: `http://127.0.0.1:5000/prueba-bd`.

## Actualizar una base de datos que ya tiene datos

1. Exporta una copia de la base `noir` desde phpMyAdmin.
2. Ejecuta `database/migracion.sql`. Solo crea las tablas que faltan (`abonos` y `gastos`); no borra ni cambia perfumes, usuarios ni ventas, y se puede correr varias veces.
3. Opcional: el archivo trae, comentada, la instrucción para quitar la columna `stock_ml`, que ya no se usa. Esa sí borra los datos de esa columna.

Los usuarios creados antes con PHP siguen funcionando: sus contraseñas están guardadas con bcrypt (`$2y$`) y Flask las reconoce.

## Pruebas

```
pip install -r requirements-dev.txt
python -m pytest
```

Las pruebas usan una base SQLite en memoria; **no tocan tu MySQL**. Cubren login y roles, CRUD de usuarios, perfumes,
ventas, abonos y gastos, los cálculos de dinero con cifras exactas, reportes y CSV, búsquedas JSON, páginas de error y que
`database/schema.sql` coincida con `app/models.py`.

## Rutas principales

| Ruta | Descripción |
|---|---|
| `/` | Tienda |
| `/login`, `/registro`, `/cuenta` | Acceso y cuenta (el cierre de sesión es por POST) |
| `/admin/` | Dashboard |
| `/admin/ventas/` | Ventas, `/admin/ventas/nueva`, `/admin/ventas/<id>` (abonos) |
| `/admin/gastos/` | Gastos, `/admin/gastos/nuevo` |
| `/admin/historial` | Historial de movimientos (`/admin/historial.csv` lo exporta) |
| `/admin/reportes/` | Reportes (`/admin/reportes/exportar.csv` los exporta) |
| `/admin/perfumes/` | Perfumes |
| `/admin/usuarios/` | Usuarios |
| `/admin/api/perfumes?q=`, `/admin/api/ventas?q=` | Búsquedas JSON usadas por `fetch` |

Los archivos CSV usan `;` como separador y codificación UTF-8 con BOM, para que Excel en español los abra bien con tildes y ñ.

## Seguridad

- Contraseñas con **bcrypt**; consultas con SQLAlchemy (parametrizadas).
- Sesiones con Flask-Login; el rol `admin` se valida **siempre en el servidor**.
- Token anti-CSRF en todos los formularios que cambian datos, incluidos login, registro y cierre de sesión.
- Subida de imágenes validada por contenido (JPG, PNG o WEBP) y tamaño (máximo 2 MB).
- Mensajes de error para el usuario sin detalles técnicos; los errores de base de datos se capturan.
- Las credenciales viven solo en `.env` (no se sube al repositorio, ver `.gitignore`).

## Publicar en línea (orientación)

El proyecto necesita un hosting con **Python y MySQL** (por ejemplo PythonAnywhere). En general:

1. Sube el proyecto y crea el entorno virtual con `pip install -r requirements.txt`.
2. Crea la base de datos MySQL del hosting e importa `database/schema.sql`.
3. Crea el archivo `.env` en el servidor con los datos de conexión del hosting, una `SECRET_KEY` nueva y `FLASK_DEBUG=0`.
4. Configura la aplicación WSGI para que use `from app import crear_app` y `application = crear_app()`.
5. Ejecuta `python crear_admin.py` en la consola del servidor.

Los pasos exactos dependen del hosting; revisa su documentación.

## Modelo de datos

![Modelo entidad-relación](docs/modelo_er.png)

## Solución de problemas

- **`/prueba-bd` da error:** revisa que MySQL esté encendido en XAMPP y que el `.env` tenga los datos correctos.
- **phpMyAdmin dice "Host 'localhost' is not allowed to connect":** los usuarios internos de MariaDB se dañaron (suele pasar tras un cierre brusco). Haz una copia de `C:\xampp\mysql\data` y restaura la carpeta `mysql` desde `C:\xampp\mysql\backup`, sin tocar la carpeta `noir` ni `ibdata1`.
- **Las imágenes de un perfume no salen:** copia las fotos a `public/static/img/Perfume 100ml/` o súbelas desde el formulario del perfume (las subidas se guardan en la base de datos).

## Fotos de perfumes y publicación en línea

- **Dónde se guardan las fotos:** las que se suben desde el panel se guardan **dentro de la base de datos**
  (columnas `imagen_tipo` e `imagen_datos` de `perfumes`). Así no se pierden cuando el servicio se reinicia o se
  vuelve a desplegar. Las fotos originales del catálogo siguen en `public/static/img/`.
- **Base que ya existe (Aiven o XAMPP):** ejecuta una sola vez `database/migracion_imagenes.sql`.
- **Fotos que ya se perdieron:** hay que subirlas de nuevo desde el formulario del perfume.

### Vercel
1. Sube el proyecto a GitHub (sin `.env` ni `venv`).
2. En Vercel: *Add New → Project* y elige el repositorio. Vercel detecta Flask por `index.py`.
3. En *Settings → Environment Variables* copia las mismas variables que usabas en Render
   (`DATABASE_URL` o las `MYSQL_*`, y `SECRET_KEY`).
4. En Aiven, en *Allowed IP addresses*, deja `0.0.0.0/0`: Vercel no tiene una IP fija.
5. Despliega. Los archivos estáticos se sirven desde `public/static`.
