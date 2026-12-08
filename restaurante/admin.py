from django.contrib import admin
from .models import Mesa, Platillo, Comanda, Pedido, Ticket

admin.site.register(Mesa)
admin.site.register(Platillo)
admin.site.register(Comanda)
admin.site.register(Pedido)
admin.site.register(Ticket)