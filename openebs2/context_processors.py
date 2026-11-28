from django.conf import settings


def social_login(request):
    return {'SOCIAL_LOGIN_ENABLED': settings.SOCIAL_LOGIN_ENABLED}


def dataowners(request):
    """ Operators a superuser can switch to, for the menu in base.html. Lazy: only queried when used. """
    if not getattr(request, 'user', None) or not request.user.is_superuser:
        return {}
    from kv1.models import DataOwner
    return {'switchable_dataowners': DataOwner.objects.filter(active=True)}
