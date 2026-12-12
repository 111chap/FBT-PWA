"""Issue #47: password-only account paths and retirement regression tests."""
import json
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import TestCase, Client, override_settings
from django.utils import timezone
from tracker.models import PinCredential, PinDevice, Bill, PushSubscription, AuditEvent
from tracker.security import digest

User = get_user_model()


@override_settings(SECURE_SSL_REDIRECT=False, FBT_SETUP_TOKEN='fictional-setup-token')
class PasswordOnlyTests(TestCase):
    def test_validator_accepts_numeric_common_similar_and_single_character(self):
        user = User(username='member')
        for value in ('1', '123456', 'password', 'member', 'a phrase'):
            validate_password(value, user)
        for value in ('', '   ', 'a' * 257):
            with self.assertRaises(ValidationError):
                validate_password(value, user)
        validate_password('a' * 256, user)

    def test_bootstrap_short_password_and_bounds(self):
        payload = {'token': 'fictional-setup-token', 'family_name': 'Fictional family', 'username': 'owner'}
        for value in ('', '   ', 'a' * 257):
            response = self.client.post('/setup/', {**payload, 'password': value})
            self.assertEqual(response.status_code, 400)
            self.assertFalse(User.objects.exists())
        self.assertEqual(self.client.post('/setup/', {**payload, 'password': '6'}).status_code, 302)
        self.assertTrue(User.objects.get().check_password('6'))
        self.assertNotContains(self.client.get('/login/'), '/login/pin/')

    def test_admin_create_and_reset_accept_short_numeric_and_common_passwords(self):
        admin = User.objects.create_superuser('fixture-admin', password='Existing-Admin-passphrase!')
        self.client.force_login(admin)
        for value in ('', '   ', 'a' * 257):
            response = self.client.post('/admin/auth/user/add/', {'username': 'rejected-member', 'password1': value, 'password2': value, 'usable_password': 'true'})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(User.objects.filter(username='rejected-member').exists())
        response = self.client.post('/admin/auth/user/add/', {
            'username': 'member', 'password1': '1', 'password2': '1', 'usable_password': 'true'})
        self.assertEqual(response.status_code, 302, response.content)
        member = User.objects.get(username='member')
        self.assertTrue(member.check_password('1'))
        self.assertTrue(Client().login(username='member', password='1'))
        url = f'/admin/auth/user/{member.pk}/password/'
        for value in ('password', 'member', '123456'):
            token = self.client.get(url).context['record_version']
            response = self.client.post(url, {'password1': value, 'password2': value,
                'usable_password': 'true', '_record_version': token})
            self.assertEqual(response.status_code, 302, response.content)
            member.refresh_from_db()
            self.assertTrue(member.check_password(value))
            self.assertTrue(Client().login(username=member.username, password=value))
        for value in ('', '   ', 'a' * 257):
            token = self.client.get(url).context['record_version']
            before = member.password
            response = self.client.post(url, {'password1': value, 'password2': value,
                'usable_password': 'true', '_record_version': token})
            self.assertEqual(response.status_code, 200)
            member.refresh_from_db()
            self.assertEqual(member.password, before)
        events = AuditEvent.objects.filter(entity_table='auth_user', entity_id=str(member.pk), credentials_changed=True)
        self.assertTrue(events.exists())
        self.assertNotIn(member.password, json.dumps(list(events.values('before', 'after'))))

    def test_regular_change_and_reset_forms_share_bounds_and_keep_old_password_check(self):
        user = User.objects.create_user('member', password='Existing-member-passphrase!')
        for value in ('1', 'password', 'member'):
            form = PasswordChangeForm(user, {'old_password': 'wrong', 'new_password1': value, 'new_password2': value})
            self.assertFalse(form.is_valid())
            form = PasswordChangeForm(user, {'old_password': 'Existing-member-passphrase!', 'new_password1': value, 'new_password2': value})
            self.assertTrue(form.is_valid(), form.errors)
            reset = SetPasswordForm(user, {'new_password1': value, 'new_password2': value})
            self.assertTrue(reset.is_valid(), reset.errors)
        for value in ('', ' ', 'a' * 257):
            self.assertFalse(SetPasswordForm(user, {'new_password1': value, 'new_password2': value}).is_valid())

    def test_admin_own_password_change_keeps_session_and_uses_relaxed_policy(self):
        user = User.objects.create_superuser('fixture-admin', password='Existing-Admin-passphrase!')
        self.client.force_login(user)
        response = self.client.post('/admin/password_change/', {
            'old_password': 'Existing-Admin-passphrase!', 'new_password1': '2', 'new_password2': '2'})
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password('2'))
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_stale_pin_tokens_cannot_login_enroll_or_modify_data(self):
        user = User.objects.create_user('member', password='Existing-member-passphrase!')
        credential = PinCredential.objects.create(user=user, pin_hash=user.password)
        device = PinDevice.objects.create(user=user, verifier=digest('fictional-stale-device-token'),
            password_stamp=digest(user.password), expires_at=timezone.now()+timedelta(days=1))
        self.client.cookies['fbt_pin_device'] = 'fictional-stale-device-token'
        before = user.password
        for path in ('/login/pin/', '/api/security/pin/'):
            for action in ('enable', 'enroll', 'disable', 'revoke'):
                response = self.client.post(path, {'pin': '839274', 'action': action, 'confirmed': True, 'password': 'Existing-member-passphrase!'})
                self.assertEqual(response.status_code, 410)
                self.assertEqual(response.cookies['fbt_pin_device']['max-age'], 0)
                self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(self.client.get('/login/pin/'), 'Sign in with your existing password', status_code=410)
        user.refresh_from_db(); credential.refresh_from_db(); device.refresh_from_db()
        self.assertEqual(user.password, before)
        self.assertEqual(credential.pin_hash, before)
        self.assertFalse(device.revoked)  # Endpoints cannot mutate credentials even before migration.
        self.client.force_login(user)
        self.assertEqual(self.client.post('/api/security/pin/', {}).status_code, 410)
        self.assertNotContains(self.client.get('/app/'), 'pin-settings-open')

    def test_wrong_blank_passwords_throttle_and_disabled_accounts_stay_disabled(self):
        user = User.objects.create_user('member', password='1')
        for value in ('', ' ', 'wrong', 'wrong', 'wrong'):
            self.assertEqual(self.client.post('/login/', {'username': 'member', 'password': value}).status_code, 200)
            self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.post('/login/', {'username': 'member', 'password': '1'}).status_code, 429)
        user.is_active = False; user.save()
        self.assertFalse(Client().login(username='member', password='1'))
        user.is_active = True; user.set_unusable_password(); user.save()
        self.assertFalse(Client().login(username='member', password=''))

    def test_even_a_legacy_empty_hash_cannot_sign_in_without_a_password(self):
        User.objects.create_user('legacy-blank-fixture', password='')
        response = self.client.post('/login/', {'username': 'legacy-blank-fixture', 'password': ''})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_password_and_retired_routes_keep_csrf_protection(self):
        User.objects.create_user('member', password='1')
        client = Client(enforce_csrf_checks=True)
        for path in ('/login/', '/login/pin/', '/api/security/pin/'):
            self.assertEqual(client.post(path, {}).status_code, 403)
