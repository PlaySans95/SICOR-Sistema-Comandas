from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User, Group
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Q
from .models import (
    Mesa, Platillo, Comanda, Pedido, Ticket, Inventario,
    CorteTurno, CierreDia, RegistroInventario
)


def obtener_ruta_rol(user):
    if user.is_superuser or user.groups.filter(name='Administrador').exists():
        return 'admin_reportes'
    elif user.groups.filter(name='Cocinero').exists():
        return 'cocina'
    elif user.groups.filter(name='Cajero').exists():
        return 'caja'
    return 'mesero'


def tiene_permiso(user, rol_requerido):
    if user.is_superuser:
        return True
    return user.groups.filter(name=rol_requerido).exists()


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect(obtener_ruta_rol(request.user))

    error = None
    exito = request.GET.get('registrado')
    if request.method == 'POST':
        usuario = request.POST.get('username', '').strip()
        clave = request.POST.get('password')
        user = authenticate(request, username=usuario, password=clave)
        if user is not None:
            login(request, user)
            return redirect(obtener_ruta_rol(user))
        else:
            error = "Usuario o contraseña incorrectos."
    return render(request, 'restaurante/login.html', {'error': error, 'exito': exito})


def registrar_usuario(request):
    if request.user.is_authenticated:
        return redirect(obtener_ruta_rol(request.user))

    error = None
    if request.method == 'POST':
        nombre = request.POST.get('first_name', '').strip()
        apellido = request.POST.get('last_name', '').strip()
        rol = request.POST.get('rol')
        correo = request.POST.get('email', '').strip()
        pass1 = request.POST.get('password1')
        pass2 = request.POST.get('password2')

        username_completo = f"{nombre} {apellido}".strip()

        if pass1 != pass2:
            error = "Las contraseñas no coinciden. Inténtalo de nuevo."
        elif User.objects.filter(username__iexact=username_completo).exists():
            error = f"Ya existe un usuario registrado como '{username_completo}'."
        elif User.objects.filter(email__iexact=correo).exists():
            error = f"El correo '{correo}' ya está registrado con otro usuario."
        elif rol not in ['Mesero', 'Cocinero', 'Cajero', 'Administrador']:
            error = "Selecciona un rol válido."
        else:
            nuevo_user = User.objects.create_user(
                username=username_completo,
                email=correo,
                password=pass1,
                first_name=nombre,
                last_name=apellido
            )
            grupo, _ = Group.objects.get_or_create(name=rol)
            nuevo_user.groups.add(grupo)
            return redirect('/?registrado=1')

    return render(request, 'restaurante/registro.html', {'error': error})


def cerrar_sesion(request):
    logout(request)
    return redirect('login')


@login_required(login_url='login')
def vista_mesero(request):
    if not tiene_permiso(request.user, 'Mesero'):
        return redirect(obtener_ruta_rol(request.user))

    mesas = Mesa.objects.all().order_by('numero')
    platillos = Platillo.objects.filter(disponible=True)
    comandas_activas = Comanda.objects.exclude(estado__in=['Pagado', 'Cancelado']).order_by('-fecha_hora')

    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'crear_comanda':
            mesa = get_object_or_404(Mesa, id=request.POST.get('mesa_id'))
            comanda_existente = Comanda.objects.filter(
                mesa=mesa,
                estado__in=['Pendiente', 'En preparacion', 'Listo', 'Entregado']
            ).first()

            if comanda_existente:
                comanda = comanda_existente
                if comanda.estado in ['Listo', 'Entregado']:
                    comanda.estado = 'Pendiente'
                    comanda.save()
                num_personas = comanda.num_personas
            else:
                num_personas = int(request.POST.get('num_personas', 1))
                if num_personas < 1:
                    num_personas = 1
                if num_personas > mesa.capacidad:
                    num_personas = mesa.capacidad
                comanda = Comanda.objects.create(
                    mesa=mesa,
                    mesero=request.user.username,
                    num_personas=num_personas
                )

            persona_num = int(request.POST.get('persona_num', 1))
            if persona_num < 1:
                persona_num = 1
            if persona_num > num_personas:
                persona_num = num_personas

            mesa.estado = 'Ocupada'
            mesa.save()

            platillo = get_object_or_404(Platillo, id=request.POST.get('platillo_id'))
            cantidad = max(1, min(5, int(request.POST.get('cantidad', 1))))
            notas = request.POST.get('notas', '').strip()[:80]
            Pedido.objects.create(
                comanda=comanda,
                platillo=platillo,
                cantidad=cantidad,
                persona_num=persona_num,
                notas=notas
            )
            return redirect(f"/mesero/?mesa={mesa.id}")

        elif accion == 'entregar':
            comanda = get_object_or_404(Comanda, id=request.POST.get('comanda_id'))
            comanda.pedidos.filter(cancelado=False, entregado=False).update(entregado=True)
            comanda.estado = 'Entregado'
            comanda.save()
            comanda.mesa.estado = 'Pendiente Pago'
            comanda.mesa.save()

        elif accion == 'cancelar_pedido':
            pedido = get_object_or_404(Pedido, id=request.POST.get('pedido_id'))
            comanda = pedido.comanda
            if not pedido.entregado and comanda.estado != 'Entregado':
                pedido.cancelado = True
                pedido.save()
                if not comanda.pedidos.filter(cancelado=False).exists():
                    comanda.estado = 'Cancelado'
                    comanda.save()
                    comanda.mesa.estado = 'Libre'
                    comanda.mesa.save()
                elif not comanda.pedidos.filter(cancelado=False, entregado=False).exists():
                    comanda.estado = 'Entregado'
                    comanda.save()
                    comanda.mesa.estado = 'Pendiente Pago'
                    comanda.mesa.save()

        elif accion == 'cancelar_comanda':
            comanda = get_object_or_404(Comanda, id=request.POST.get('comanda_id'))
            if comanda.estado != 'Entregado':
                comanda.pedidos.filter(cancelado=False, entregado=False).update(cancelado=True)
                if comanda.pedidos.filter(cancelado=False, entregado=True).exists():
                    comanda.estado = 'Entregado'
                    comanda.save()
                    comanda.mesa.estado = 'Pendiente Pago'
                    comanda.mesa.save()
                else:
                    comanda.estado = 'Cancelado'
                    comanda.save()
                    comanda.mesa.estado = 'Libre'
                    comanda.mesa.save()

        return redirect('mesero')

    for c in comandas_activas:
        activos = c.pedidos.filter(cancelado=False)
        c.tiene_entregados = activos.filter(entregado=True).exists()
        c.tiene_nuevos = activos.filter(entregado=False).exists()

    comandas_por_mesa = {c.mesa_id: c.num_personas for c in comandas_activas}
    mesa_seleccionada = request.GET.get('mesa', '')
    for m in mesas:
        m.comensales_activos = comandas_por_mesa.get(m.id, 0)

    return render(request, 'restaurante/mesero.html', {
        'mesas': mesas,
        'platillos': platillos,
        'comandas': comandas_activas,
        'mesa_seleccionada': mesa_seleccionada
    })


@login_required(login_url='login')
def vista_cocina(request):
    if not tiene_permiso(request.user, 'Cocinero'):
        return redirect(obtener_ruta_rol(request.user))

    if request.method == 'POST':
        comanda = get_object_or_404(Comanda, id=request.POST.get('comanda_id'))
        nuevo_estado = request.POST.get('nuevo_estado')
        if nuevo_estado == 'descartar_cancelada':
            comanda.vista_cancelacion_cocina = True
            comanda.save()
        else:
            comanda.estado = nuevo_estado
            comanda.save()
        return redirect('cocina')

    pendientes = Comanda.objects.filter(
        Q(estado__in=['Pendiente', 'En preparacion', 'Listo']) |
        Q(estado='Cancelado', vista_cancelacion_cocina=False)
    ).order_by('fecha_hora')
    return render(request, 'restaurante/cocina.html', {'comandas': pendientes})


@login_required(login_url='login')
def vista_caja(request):
    if not tiene_permiso(request.user, 'Cajero'):
        return redirect(obtener_ruta_rol(request.user))

    if request.method == 'POST':
        accion = request.POST.get('accion')
        if accion == 'corte_caja':
            tickets_turno = Ticket.objects.filter(corte_realizado=False)
            if tickets_turno.exists():
                total = tickets_turno.aggregate(total=Sum('total_pagado'))['total'] or Decimal('0.00')
                CorteTurno.objects.create(
                    cajero=request.user.username,
                    cantidad_tickets=tickets_turno.count(),
                    total_turno=total
                )
                tickets_turno.update(corte_realizado=True)
            return redirect('caja')

        comanda = get_object_or_404(Comanda, id=request.POST.get('comanda_id'))
        if comanda.estado != 'Entregado':
            return redirect('caja')
        persona_cobrar = request.POST.get('persona_cobrar', 'todas')
        metodo = request.POST.get('metodo_pago', 'Efectivo')

        if persona_cobrar == 'todas':
            pedidos_pendientes = comanda.pedidos.filter(cancelado=False, pagado=False)
            subtotal = sum(Decimal(p.subtotal()) for p in pedidos_pendientes)
            if subtotal > 0:
                propina = (subtotal * Decimal('0.10')).quantize(Decimal('0.01'))
                Ticket.objects.create(
                    comanda=comanda,
                    cajero=request.user.username,
                    detalle_persona='Cuenta completa',
                    metodo_pago=metodo,
                    propina=propina,
                    total_pagado=subtotal + propina
                )
                pedidos_pendientes.update(pagado=True)
        else:
            p_num = int(persona_cobrar)
            pedidos_persona = comanda.pedidos.filter(cancelado=False, pagado=False, persona_num=p_num)
            subtotal = sum(Decimal(p.subtotal()) for p in pedidos_persona)
            if subtotal > 0:
                Ticket.objects.create(
                    comanda=comanda,
                    detalle_persona=f'Persona {p_num}',
                    subtotal=subtotal,
                    propina=propina,
                    total_pagado=subtotal + propina,
                    metodo_pago=metodo
                )
                pedidos_persona.update(pagado=True)

        if not comanda.pedidos.filter(cancelado=False, pagado=False).exists():
            comanda.estado = 'Pagado'
            comanda.save()
            comanda.mesa.estado = 'Libre'
            comanda.mesa.save()

        return redirect('caja')

    por_cobrar = Comanda.objects.filter(
        estado__in=['Entregado', 'Listo', 'Pendiente', 'En preparacion']
    ).order_by('-fecha_hora')

    for c in por_cobrar:
        cuentas_personas = []
        for num in range(1, c.num_personas + 1):
            items_p = c.pedidos.filter(cancelado=False, persona_num=num)
            pendientes_p = items_p.filter(pagado=False)
            subtotal_p = sum(Decimal(i.subtotal()) for i in pendientes_p)
            cuentas_personas.append({
                'numero': num,
                'items': items_p,
                'subtotal_pendiente': subtotal_p,
                'ya_pago': items_p.exists() and not pendientes_p.exists(),
                'sin_pedidos': not items_p.exists(),
            })
        c.cuentas_personas = cuentas_personas

    tickets = Ticket.objects.filter(corte_realizado=False).order_by('-fecha_pago')
    total_turno = tickets.aggregate(total=Sum('total_pagado'))['total'] or Decimal('0.00')

    return render(request, 'restaurante/caja.html', {
        'comandas': por_cobrar,
        'tickets': tickets,
        'total_turno': total_turno
    })

@login_required(login_url='login')
def vista_admin_reportes(request):
    if not tiene_permiso(request.user, 'Administrador'):
        return redirect(obtener_ruta_rol(request.user))

    if request.method == 'POST':
        if 'nuevo_insumo' in request.POST:
            peso_raw = float(request.POST.get('unidad_medida', 1) or 1)
            peso_val = max(1.0, min(20.0, peso_raw))
            peso_fmt = int(peso_val) if peso_val.is_integer() else peso_val
            unidad_formateada = f"{peso_fmt} kg"
            cant_val = max(1, min(20, int(request.POST.get('cantidad_disponible', 1))))
            Inventario.objects.create(
                nombre_producto=request.POST.get('nombre_producto'),
                cantidad_disponible=cant_val,
                unidad_medida=unidad_formateada
            )
        elif request.POST.get('accion') == 'eliminar_insumo':
            insumo = get_object_or_404(Inventario, id=request.POST.get('insumo_id'))
            insumo.delete()
        elif request.POST.get('accion') == 'guardar_inventario':
            items_actuales = Inventario.objects.all()
            for item in items_actuales:
                RegistroInventario.objects.create(
                    administrador=request.user.username,
                    nombre_producto=item.nombre_producto,
                    cantidad_agregada=item.cantidad_disponible,
                    unidad_medida=item.unidad_medida
                )
            items_actuales.delete()
        elif 'nueva_mesa' in request.POST:
            num_mesa = max(1, min(20, int(request.POST.get('numero', 1))))
            capacidad_val = max(1, min(8, int(request.POST.get('capacidad', 4))))
            nombre_mesa = (request.POST.get('nombre', '').strip() or 'Mesa')[:30]
            if Mesa.objects.count() < 20 and not Mesa.objects.filter(numero=num_mesa).exists():
                Mesa.objects.create(
                    nombre=nombre_mesa,
                    numero=num_mesa,
                    capacidad=capacidad_val
                )
        elif request.POST.get('accion') == 'eliminar_mesa':
            mesa = get_object_or_404(Mesa, id=request.POST.get('mesa_id'))
            if mesa.estado == 'Libre':
                mesa.delete()
        elif 'nuevo_platillo' in request.POST:
            precio_raw = Decimal(request.POST.get('precio') or '1')
            precio_val = max(Decimal('1.00'), min(Decimal('1000.00'), precio_raw))
            nombre_plat = request.POST.get('nombre_platillo', '').strip()[:80]
            Platillo.objects.create(
                nombre=nombre_plat,
                categoria=request.POST.get('categoria'),
                precio=precio_val
            )
        elif request.POST.get('accion') == 'eliminar_platillo':
            platillo = get_object_or_404(Platillo, id=request.POST.get('platillo_id'))
            platillo.delete()
        elif request.POST.get('accion') == 'cierre_dia':
            tickets_dia = Ticket.objects.filter(cierre_dia_realizado=False)
            if tickets_dia.exists():
                total = tickets_dia.aggregate(total=Sum('total_pagado'))['total'] or Decimal('0.00')
                CierreDia.objects.create(
                    administrador=request.user.username,
                    cantidad_tickets=tickets_dia.count(),
                    total_dia=total
                )
                tickets_dia.update(cierre_dia_realizado=True, corte_realizado=True)
        return redirect('admin_reportes')

    tickets_pendientes_cierre = Ticket.objects.filter(cierre_dia_realizado=False)
    total_ventas = tickets_pendientes_cierre.aggregate(total=Sum('total_pagado'))['total'] or Decimal('0.00')
    inventario = Inventario.objects.all()
    platillos = Platillo.objects.all()
    return render(request, 'restaurante/admin_reportes.html', {
        'total_ventas': total_ventas,
        'inventario': inventario,
        'platillos': platillos,
        'mesas': Mesa.objects.all().order_by('numero')
    })


@login_required(login_url='login')
def vista_reportes(request):
    if not tiene_permiso(request.user, 'Administrador'):
        return redirect(obtener_ruta_rol(request.user))

    cortes_turno = CorteTurno.objects.all().order_by('-fecha_corte')
    cierres_dia = CierreDia.objects.all().order_by('-fecha_cierre')
    registros_inventario = RegistroInventario.objects.all().order_by('-fecha_registro')

    return render(request, 'restaurante/reportes.html', {
        'cortes_turno': cortes_turno,
        'cierres_dia': cierres_dia,
        'registros_inventario': registros_inventario
    })