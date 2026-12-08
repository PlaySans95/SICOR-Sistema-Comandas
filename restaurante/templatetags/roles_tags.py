from django import template

register = template.Library()

@register.filter(name='es_rol')
def es_rol(user, nombre_rol):
    if user.is_superuser:
        return True
    return user.groups.filter(name=nombre_rol).exists()