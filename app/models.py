from datetime import date, datetime
from flask import url_for
from flask_login import UserMixin
from app.database import db


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    correo = db.Column(db.String(120), unique=True, nullable=False)
    contrasena = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.Enum("cliente", "admin", "socio"), nullable=False, default="cliente")
    estado = db.Column(db.SmallInteger, nullable=False, default=1)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=datetime.now)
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

    tamanos = db.relationship("Tamano", backref="perfume", cascade="all, delete-orphan")
    socio = db.relationship("Socio")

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
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.now)
    total = db.Column(db.Integer, nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="registrado")
    # subtotal = precio antes del descuento; total = subtotal - descuento (lo que paga el cliente)
    subtotal = db.Column(db.Integer, nullable=False, default=lambda contexto: contexto.get_current_parameters()["total"])
    descuento = db.Column(db.Integer, nullable=False, default=0)
    descuento_porcentaje = db.Column(db.SmallInteger)

    detalles = db.relationship("DetallePedido", backref="pedido", cascade="all, delete-orphan")
    abonos = db.relationship("Abono", backref="pedido", cascade="all, delete-orphan", order_by="Abono.fecha")

    @property
    def detalle(self):
        return self.detalles[0] if self.detalles else None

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
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.now)


class Socio(db.Model):
    __tablename__ = "socio"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    capital = db.Column(db.Integer, nullable=False)
    porcentaje = db.Column(db.SmallInteger, nullable=False, default=50)
    creado = db.Column(db.DateTime, nullable=False, default=datetime.now)


class Gasto(db.Model):
    __tablename__ = "gastos"

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    concepto = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(40), nullable=False)
    monto = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"))
    creado = db.Column(db.DateTime, nullable=False, default=datetime.now)
    # Si es el pago de un lote de perfumes, aquí queda el lote (se crea desde la pantalla Lotes)
    lote_id = db.Column(db.Integer, db.ForeignKey("lotes.id"))

    usuario = db.relationship("Usuario")


class Compra(db.Model):
    # Una compra de perfume = un lote de inventario con su costo
    __tablename__ = "compras"

    id = db.Column(db.Integer, primary_key=True)
    perfume_id = db.Column(db.Integer, db.ForeignKey("perfumes.id"), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    ml_comprados = db.Column(db.Integer, nullable=False)
    ml_restantes = db.Column(db.Integer, nullable=False)
    costo_total = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    creado = db.Column(db.DateTime, nullable=False, default=datetime.now)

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
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.now)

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
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    costo = db.Column(db.Integer, nullable=False)
    creado = db.Column(db.DateTime, nullable=False, default=datetime.now)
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
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    # 1 = dueño 1, 2 = dueño 2
    dueno = db.Column(db.SmallInteger, nullable=False)
    monto = db.Column(db.Integer, nullable=False)
    nota = db.Column(db.String(255))
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="SET NULL"))
    creado = db.Column(db.DateTime, nullable=False, default=datetime.now)

    usuario = db.relationship("Usuario")
