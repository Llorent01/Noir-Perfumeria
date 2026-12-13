from datetime import date, datetime
from flask import url_for
from flask_login import UserMixin
from app.database import db
from app.utilidades import ahora, hoy


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    correo = db.Column(db.String(120), unique=True, nullable=False)
    contrasena = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.Enum("cliente", "admin", "socio"), nullable=False, default="cliente")
    estado = db.Column(db.SmallInteger, nullable=False, default=1)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=ahora)
    # Solo para las cuentas con rol socio: a cuál socio pertenece
    socio_id = db.Column(db.Integer, db.ForeignKey("socio.id", ondelete="SET NULL"))


class Perfume(db.Model):
    __tablename__ = "perfumes"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    marca = db.Column(db.String(80), nullable=False)
    genero = db.Column(db.String(20), nullable=False)
    familia = db.Column(db.String(80), nullable=False)
    familia_tag = db.Column(db.String(40), nullable=False)
    notas = db.Column(db.Text)
    descripcion = db.Column(db.Text)
    imagen = db.Column(db.String(255))
    mas_vendido = db.Column(db.SmallInteger, nullable=False, default=0)
    disponible = db.Column(db.SmallInteger, nullable=False, default=1)
    # Las fotos subidas desde el panel se guardan aquí, dentro de la base de datos
    imagen_tipo = db.Column(db.String(10))
    imagen_datos = db.deferred(db.Column(db.LargeBinary(16777215)))
    # Socio que puso el dinero para este perfume (vacío = es de Noir)
    socio_id = db.Column(db.Integer, db.ForeignKey("socio.id", ondelete="SET NULL"))
    # Oferta del frasco completo: precio rebajado y una etiqueta como "Precio navideño"
    precio_oferta = db.Column(db.Integer)
    etiqueta_oferta = db.Column(db.String(40))
    # arabe o disenador: sirve para las promociones de decants
    tipo = db.Column(db.String(12), nullable=False, default="arabe")
    # Datos extra que se muestran en la ficha: año de lanzamiento, país y clima sugerido
    anio = db.Column(db.SmallInteger)
    pais = db.Column(db.String(40))
    clima = db.Column(db.String(60))

    tamanos = db.relationship("Tamano", backref="perfume", cascade="all, delete-orphan")
    socio = db.relationship("Socio")
    # Pirámide olfativa: notas de salida, corazón y base
    piramide = db.relationship("PerfumeNota", backref="perfume", cascade="all, delete-orphan", order_by="PerfumeNota.orden")

    @property
    def frasco(self):
        # Frasco completo: el tamaño de más de 20 ML (puede ser 100, 75, etc.)
        grandes = [t for t in self.tamanos if t.ml > 20]
        return max(grandes, key=lambda t: t.ml) if grandes else None

    @property
    def url_imagen(self):
        # Si la foto está en la base de datos, imagen guarda "db:" y un código para que el navegador la actualice
        if self.imagen and self.imagen.startswith("db:"):
            return url_for("tienda.imagen_perfume", id=self.id, v=self.imagen[3:])
        if self.imagen:
            return url_for("static", filename=self.imagen)
        return ""


class Tamano(db.Model):
    __tablename__ = "tamanos"

    id = db.Column(db.Integer, primary_key=True)
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id", ondelete="CASCADE"), nullable=False)
    ml = db.Column(db.Integer, nullable=False)
    precio = db.Column(db.Integer, nullable=False)


class Pedido(db.Model):
    __tablename__ = "pedidos"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"))
    cliente_nombre = db.Column(db.String(100), nullable=False)
    fecha = db.Column(db.DateTime, nullable=False, default=ahora)
    total = db.Column(db.Integer, nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="registrado")
    # subtotal = precio antes del descuento; total = subtotal - descuento (lo que paga el cliente)
    subtotal = db.Column(db.Integer, nullable=False, default=lambda contexto: contexto.get_current_parameters()["total"])
    descuento = db.Column(db.Integer, nullable=False, default=0)
    descuento_porcentaje = db.Column(db.SmallInteger)

    detalles = db.relationship("DetallePedido", backref="pedido", cascade="all, delete-orphan")
    # quién registró la venta (un dueño o un socio)
    registrador = db.relationship("Usuario", foreign_keys=[usuario_id])
    abonos = db.relationship("Abono", backref="pedido", cascade="all, delete-orphan", order_by="Abono.fecha")

    @property
    def detalle(self):
        return self.detalles[0] if self.detalles else None

    def repartir(self, monto):
        """Reparte un monto (el total o lo cobrado) entre las líneas, según el valor de lista de cada una.
        La última línea se queda con lo que sobre, así la suma siempre da el monto exacto."""
        lineas = self.detalles
        partes = []
        resto = monto
        base = sum(l.precio * l.cantidad for l in lineas)
        for i, l in enumerate(lineas):
            if i == len(lineas) - 1:
                parte = resto
            elif base:
                parte = monto * l.precio * l.cantidad // base
            else:
                parte = monto // len(lineas)
            partes.append(parte)
            resto -= parte
        return partes

    def parte_de_monto(self, lineas, monto):
        """Lo que le toca a un grupo de líneas de un monto cualquiera (por ejemplo, un abono)."""
        ids = [id(l) for l in lineas]
        partes = self.repartir(monto)
        return sum(partes[i] for i, l in enumerate(self.detalles) if id(l) in ids)

    def parte_de(self, lineas):
        """(total, cobrado) que le tocan a un grupo de líneas de esta venta."""
        ids = [id(l) for l in lineas]
        totales = self.repartir(self.total)
        cobrados = self.repartir(self.abonado)
        total = sum(totales[i] for i, l in enumerate(self.detalles) if id(l) in ids)
        cobrado = sum(cobrados[i] for i, l in enumerate(self.detalles) if id(l) in ids)
        return total, cobrado

    @property
    def resumen(self):
        return " + ".join(str(l.cantidad) + " × " + str(l.ml) + " ML " + l.nombre for l in self.detalles)

    @property
    def ml_total(self):
        return sum(l.ml_total for l in self.detalles)

    @property
    def precio_por_ml(self):
        return round(self.subtotal / self.ml_total) if self.ml_total else 0

    @property
    def abonado(self):
        return sum(a.monto for a in self.abonos)

    @property
    def debe(self):
        return self.total - self.abonado

    @property
    def costo(self):
        return sum(d.costo for d in self.detalles)

    @property
    def utilidad(self):
        return self.total - self.costo


class DetallePedido(db.Model):
    __tablename__ = "detalle_pedido"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False)
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id"))
    ml = db.Column(db.Integer, nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    precio = db.Column(db.Integer, nullable=False)
    # Si se vendió un "Otro perfume" (que no está en el catálogo) su nombre y marca quedan aquí
    perfume_otro = db.Column(db.String(100))
    marca_otro = db.Column(db.String(60))
    # costo = lo que costó el producto vendido; ml_sin_stock = ML que se vendieron sin inventario cargado
    costo = db.Column(db.Integer, nullable=False, default=0)
    ml_sin_stock = db.Column(db.Integer, nullable=False, default=0)

    perfume = db.relationship("Perfume")
    lotes = db.relationship("VentaLote", backref="detalle", cascade="all, delete-orphan")

    @property
    def nombre(self):
        return self.perfume.nombre if self.perfume else (self.perfume_otro or "")

    @property
    def marca(self):
        return self.perfume.marca if self.perfume else (self.marca_otro or "")

    @property
    def ml_total(self):
        return self.ml * self.cantidad

    @property
    def precio_por_ml(self):
        return round(self.pedido.subtotal / self.ml_total) if self.ml_total else 0


class Abono(db.Model):
    __tablename__ = "abonos"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False)
    monto = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.DateTime, nullable=False, default=ahora)


class Socio(db.Model):
    __tablename__ = "socio"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    capital = db.Column(db.Integer, nullable=False)
    porcentaje = db.Column(db.SmallInteger, nullable=False, default=50)
    creado = db.Column(db.DateTime, nullable=False, default=ahora)


class Gasto(db.Model):
    __tablename__ = "gastos"

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, default=hoy)
    concepto = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(40), nullable=False)
    monto = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"))
    creado = db.Column(db.DateTime, nullable=False, default=ahora)
    # Si es el pago de un lote de perfumes, aquí queda el lote (se crea desde la pantalla Lotes)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"))
    # Si es la compra, el envío o un pago al prestamista de un crédito de cliente, aquí queda el crédito
    credito_id = db.Column(db.Integer, db.ForeignKey("creditos.id", ondelete="CASCADE"))

    usuario = db.relationship("Usuario")


class Compra(db.Model):
    # Una compra de perfume = un lote de inventario con su costo
    __tablename__ = "compras"

    id = db.Column(db.Integer, primary_key=True)
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id"), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=hoy)
    ml_comprados = db.Column(db.Integer, nullable=False)
    ml_restantes = db.Column(db.Integer, nullable=False)
    costo_total = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    creado = db.Column(db.DateTime, nullable=False, default=ahora)

    perfume = db.relationship("Perfume")

    @property
    def costo_por_ml(self):
        return self.costo_total / self.ml_comprados

    @property
    def valor_restante(self):
        return round(self.ml_restantes * self.costo_total / self.ml_comprados)


class VentaLote(db.Model):
    # De qué compra salieron los ML de cada venta (sirve para el costo y para devolver el stock)
    __tablename__ = "venta_lotes"

    id = db.Column(db.Integer, primary_key=True)
    detalle_id = db.Column(db.Integer, db.ForeignKey("detalle_pedido.id", ondelete="CASCADE"), nullable=False)
    compra_id = db.Column(db.Integer, db.ForeignKey("compras.id"), nullable=False)
    ml = db.Column(db.Integer, nullable=False)
    costo = db.Column(db.Integer, nullable=False)

    compra = db.relationship("Compra")


class Resena(db.Model):
    __tablename__ = "resenas"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    # Si perfume_id está vacío, la reseña es sobre la página
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id", ondelete="CASCADE"))
    estrellas = db.Column(db.SmallInteger, nullable=False)
    comentario = db.Column(db.String(500), nullable=False)
    fecha = db.Column(db.DateTime, nullable=False, default=ahora)

    usuario = db.relationship("Usuario")
    perfume = db.relationship("Perfume")

    @property
    def autor(self):
        # Solo se muestra el primer nombre
        return self.usuario.nombre.split()[0] if self.usuario and self.usuario.nombre.strip() else "Cliente"


class Lote(db.Model):
    __tablename__ = "lotes"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    # Desde esta fecha cuentan las ventas de sus perfumes
    fecha = db.Column(db.Date, nullable=False, default=hoy)
    costo = db.Column(db.Integer, nullable=False)
    creado = db.Column(db.DateTime, nullable=False, default=ahora)
    # Intereses del crédito, en pesos (si fue en porcentaje, ya se calculó sobre el costo)
    interes = db.Column(db.Integer, nullable=False, default=0)

    items = db.relationship("LotePerfume", backref="lote", cascade="all, delete-orphan")
    pagos = db.relationship("Gasto", backref="lote", order_by="Gasto.fecha")

    @property
    def perfumes(self):
        return sorted([i.perfume for i in self.items], key=lambda p: p.nombre)

    @property
    def total(self):
        # Lo que de verdad cuesta el lote: el costo más los intereses
        return self.costo + self.interes

    @property
    def pagado(self):
        return sum(g.monto for g in self.pagos)


class LotePerfume(db.Model):
    __tablename__ = "lote_perfumes"
    __table_args__ = (db.UniqueConstraint("lote_id", "perfume_id", name="lote_perfume"),)

    id = db.Column(db.Integer, primary_key=True)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id", ondelete="CASCADE"), nullable=False)
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id", ondelete="CASCADE"), nullable=False)

    perfume = db.relationship("Perfume")


class Retiro(db.Model):
    __tablename__ = "retiros"

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, default=hoy)
    # 1 = dueño 1, 2 = dueño 2
    dueno = db.Column(db.SmallInteger, nullable=False)
    monto = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"))
    creado = db.Column(db.DateTime, nullable=False, default=ahora)

    usuario = db.relationship("Usuario")


class Credito(db.Model):
    # Un perfume completo vendido en cuotas. La venta y las cuotas son un Pedido con sus abonos;
    # aquí queda lo que nos cuesta el perfume y con qué plata lo compramos.
    __tablename__ = "creditos"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False, unique=True)
    # Lo que nos sale el perfume al por mayor
    costo = db.Column(db.Integer, nullable=False)
    envio = db.Column(db.Integer, nullable=False, default=0)
    # Intereses del préstamo (solo cuando se compra con plata de Addi, Nu u otro)
    interes = db.Column(db.Integer, nullable=False, default=0)
    # noir = plata que ya teníamos; addi, nu, otro = préstamos que nos hacen a nosotros
    fuente = db.Column(db.String(10), nullable=False, default="noir")
    nota = db.Column(db.String(255))
    creado = db.Column(db.DateTime, nullable=False, default=ahora)

    pedido = db.relationship("Pedido", backref=db.backref("credito", uselist=False, cascade="all, delete-orphan"))
    gastos = db.relationship("Gasto", backref="credito", cascade="all, delete-orphan", order_by="Gasto.fecha")


class Nota(db.Model):
    # Cada nota se guarda una sola vez (ámbar, lavanda...) y se comparte entre todos los perfumes que la tienen
    __tablename__ = "notas"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(40), nullable=False)
    # Nombre sin tildes ni mayúsculas: "Ámbar" y "ambar" son la misma nota
    clave = db.Column(db.String(40), nullable=False, unique=True)


class PerfumeNota(db.Model):
    __tablename__ = "perfume_notas"

    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id", ondelete="CASCADE"), primary_key=True)
    nota_id = db.Column(db.Integer, db.ForeignKey("notas.id", ondelete="CASCADE"), primary_key=True)
    # salida, corazon o base
    nivel = db.Column(db.String(10), nullable=False)
    orden = db.Column(db.SmallInteger, nullable=False, default=0)

    nota = db.relationship("Nota")


TIPOS_PERFUME = {"arabe": "Árabe", "disenador": "Diseñador"}


class Promo(db.Model):
    # Combo de decants: por ejemplo 3 decants árabes de 5 ML por $65.000
    __tablename__ = "promos"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), nullable=False)
    ml = db.Column(db.SmallInteger, nullable=False)
    precio = db.Column(db.Integer, nullable=False)
    activa = db.Column(db.SmallInteger, nullable=False, default=1)

    reglas = db.relationship("PromoRegla", backref="promo", cascade="all, delete-orphan", order_by="PromoRegla.id")

    def cantidad(self, tipo):
        for r in self.reglas:
            if r.tipo == tipo:
                return r.cantidad
        return 0


class PromoRegla(db.Model):
    __tablename__ = "promo_reglas"

    id = db.Column(db.Integer, primary_key=True)
    promo_id = db.Column(db.Integer, db.ForeignKey("promos.id", ondelete="CASCADE"), nullable=False)
    tipo = db.Column(db.String(12), nullable=False)
    cantidad = db.Column(db.SmallInteger, nullable=False)
