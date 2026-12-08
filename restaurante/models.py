from django.db import models

class Mesa(models.Model):
    ESTADOS_MESA = [
        ('Libre', 'Libre'),
        ('Ocupada', 'Ocupada'),
        ('Pendiente Pago', 'Pendiente de Pago'),
    ]
    nombre = models.CharField(max_length=50, default='Mesa')
    numero = models.IntegerField(unique=True)
    capacidad = models.IntegerField(default=4)
    estado = models.CharField(max_length=20, choices=ESTADOS_MESA, default='Libre')

    def __str__(self):
        return f"{self.nombre} #{self.numero} ({self.estado})"

class Platillo(models.Model):
    CATEGORIAS = [
        ('Entradas', 'Entradas'),
        ('Platos Fuertes', 'Platos Fuertes'),
        ('Bebidas', 'Bebidas'),
        ('Postres', 'Postres'),
    ]
    nombre = models.CharField(max_length=100)
    descripcion = models.CharField(max_length=200, blank=True, default='Preparación de la casa')
    categoria = models.CharField(max_length=30, choices=CATEGORIAS, default='Platos Fuertes')
    precio = models.DecimalField(max_digits=8, decimal_places=2)
    stock_disponible = models.IntegerField(default=20)
    disponible = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} - ${self.precio}"

class Inventario(models.Model):
    nombre_producto = models.CharField(max_length=100)
    cantidad_disponible = models.IntegerField(default=0)
    unidad_medida = models.CharField(max_length=30, default='piezas')

    def __str__(self):
        return f"{self.nombre_producto} ({self.cantidad_disponible} {self.unidad_medida})"

class Comanda(models.Model):
    ESTADOS_COMANDA = [
        ('Pendiente', 'Pendiente'),
        ('En preparacion', 'En preparación'),
        ('Listo', 'Listo para entregar'),
        ('Entregado', 'Entregado'),
        ('Pagado', 'Pagado'),
        ('Cancelado', 'Cancelado'),
    ]
    mesa = models.ForeignKey(Mesa, on_delete=models.CASCADE)
    mesero = models.CharField(max_length=100, default='Mesero General')
    num_personas = models.IntegerField(default=1)
    estado = models.CharField(max_length=20, choices=ESTADOS_COMANDA, default='Pendiente')
    fecha_hora = models.DateTimeField(auto_now_add=True)
    vista_cancelacion_cocina = models.BooleanField(default=False)

    def total(self):
        return sum(item.subtotal() for item in self.pedidos.filter(cancelado=False))

    def total_pendiente(self):
        return sum(item.subtotal() for item in self.pedidos.filter(cancelado=False, pagado=False))

    def __str__(self):
        return f"Comanda #{self.id} - {self.mesa.nombre} {self.mesa.numero} [{self.estado}]"

class Pedido(models.Model):
    comanda = models.ForeignKey(Comanda, related_name='pedidos', on_delete=models.CASCADE)
    platillo = models.ForeignKey(Platillo, on_delete=models.CASCADE)
    cantidad = models.IntegerField(default=1)
    persona_num = models.IntegerField(default=1)
    notas = models.CharField(max_length=200, blank=True, null=True)
    cancelado = models.BooleanField(default=False)
    pagado = models.BooleanField(default=False)
    entregado = models.BooleanField(default=False)

    def subtotal(self):
        if self.cancelado:
            return 0
        return self.platillo.precio * self.cantidad

    def __str__(self):
        return f"{self.cantidad}x {self.platillo.nombre} (Persona {self.persona_num})"

class Ticket(models.Model):
    METODOS_PAGO = [
        ('Efectivo', 'Efectivo'),
        ('Tarjeta', 'Tarjeta de Crédito/Débito'),
        ('PayPal', 'PayPal / En línea'),
    ]
    comanda = models.ForeignKey(Comanda, on_delete=models.CASCADE)
    detalle_persona = models.CharField(max_length=50, default='Cuenta completa')
    subtotal = models.DecimalField(max_digits=8, decimal_places=2)
    propina = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total_pagado = models.DecimalField(max_digits=8, decimal_places=2)
    metodo_pago = models.CharField(max_length=20, choices=METODOS_PAGO, default='Efectivo')
    fecha_pago = models.DateTimeField(auto_now_add=True)
    corte_realizado = models.BooleanField(default=False)
    cierre_dia_realizado = models.BooleanField(default=False)

    def __str__(self):
        return f"Venta/Ticket #{self.id} - Comanda #{self.comanda.id} ({self.detalle_persona})"

class CorteTurno(models.Model):
    fecha_corte = models.DateTimeField(auto_now_add=True)
    cajero = models.CharField(max_length=100)
    cantidad_tickets = models.IntegerField(default=0)
    total_turno = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"Corte Turno #{self.id} - ${self.total_turno}"

class CierreDia(models.Model):
    fecha_cierre = models.DateTimeField(auto_now_add=True)
    administrador = models.CharField(max_length=100)
    cantidad_tickets = models.IntegerField(default=0)
    total_dia = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"Cierre Día #{self.id} - ${self.total_dia}"

class RegistroInventario(models.Model):
    fecha_registro = models.DateTimeField(auto_now_add=True)
    administrador = models.CharField(max_length=100)
    nombre_producto = models.CharField(max_length=100)
    cantidad_agregada = models.IntegerField()
    unidad_medida = models.CharField(max_length=30)

    def __str__(self):
        return f"{self.nombre_producto} (+{self.cantidad_agregada} {self.unidad_medida})"