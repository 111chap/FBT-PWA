"""Password re-authentication and retired PIN endpoint responses."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from .audit import _current
from .models import AuditEvent, LoginFailure

COOKIE = 'fbt_pin_device'


def digest(value):
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def event(user, action):
    AuditEvent.objects.create(actor_id=user.pk if user else None, actor_name=user.username if user else 'Sign-in',
        transaction_id=_current.get() or secrets.token_hex(16), source='app', action='update',
        entity_type='access', entity_id=str(user.pk) if user else '', entity_table='security', label=action)


def password_check(request, user, password):
    # Caller locks the account, serializing re-authentication attempts.
    key = digest('reauth:' + str(user.pk))
    recent = LoginFailure.objects.filter(key=key, created_at__gte=timezone.now()-timedelta(minutes=15))
    if recent.count() >= 5:
        return False
    if not user.is_active or not user.check_password(password):
        LoginFailure.objects.create(key=key)
        event(user, 'Password re-authentication failed')
        return False
    LoginFailure.objects.filter(key=key).delete()
    return True


@require_http_methods(['GET', 'POST'])
def pin_login(request):
    """Tombstone for old bookmarks and cached clients; never authenticate."""
    response = render(request, 'login.html', {'error': 'PIN sign-in has been removed. Sign in with your existing password.'}, status=410)
    response.delete_cookie(COOKIE, samesite='Strict')
    response['Cache-Control'] = 'no-store'
    return response


@require_POST
def pin_settings(request):
    response = JsonResponse({'ok': False, 'error': 'PIN sign-in has been removed. Update the app and sign in with your password.', 'login_url': '/login/'}, status=410)
    response.delete_cookie(COOKIE, samesite='Strict')
    response['Cache-Control'] = 'no-store'
    return response
