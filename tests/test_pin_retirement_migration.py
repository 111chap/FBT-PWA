"""Upgrade/rollback checks against the real migration and database audit triggers."""
import importlib
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone
from tracker.audit import trigger_status
from tracker.models import Bill, Loan, Payment, PinCredential, PinDevice, PushSubscription, AuditEvent
from tests.media_helpers import receipt

OLD = [('tracker', '0007_notes_receipts_and_qr')]
NEW = [('tracker', '0008_retire_pin_credentials')]


class PinRetirementMigrationTests(TransactionTestCase):
    def test_upgrade_preserves_passwords_records_evidence_subscriptions_and_existing_history(self):
        try:
            MigrationExecutor(connection).migrate(OLD)
            user = get_user_model().objects.create_user('migration-owner', password='Existing-fixture-passphrase!')
            from django.contrib.auth.models import Group, Permission
            group = Group.objects.create(name='Fictional permissions group')
            permission = Permission.objects.first()
            group.permissions.add(permission); user.groups.add(group); user.user_permissions.add(permission)
            loan = Loan.objects.create(title='Fictional private loan', total='100', installments=1, owner=user, visibility='private', created_by=user)
            bill = Bill.objects.create(title='Fictional installment', amount='100', due_date=timezone.localdate(), owner=user, visibility='private', responsible=user, created_by=user, loan=loan, bill_type='loan')
            asset = receipt(bill, user)
            asset.finalized = True; asset.save()
            Payment.objects.create(bill=bill, amount='10', paid_date=timezone.localdate(), recorded_by=user, request_key='b22d7540-2861-47b1-b51c-acf8b0bc82c9', receipt=asset)
            PushSubscription.objects.create(user=user, endpoint='https://fcm.googleapis.com/fcm/send/fixture-preserve', keys={'auth': 'fixture', 'p256dh': 'fixture'})
            PinCredential.objects.create(user=user, pin_hash=user.password)
            PinDevice.objects.create(user=user, verifier='a'*64, password_stamp='b'*64, expires_at=timezone.now()+timedelta(days=1))
            state = MigrationExecutor(connection).loader.project_state(OLD).apps
            excluded = {'PinCredential', 'PinDevice', 'AuditEvent', 'AuditContext'}
            models = [m for m in state.get_models(include_auto_created=True) if m._meta.app_label in ('auth', 'tracker') and m.__name__ not in excluded]
            before = {m._meta.label: list(m.objects.order_by('pk').values()) for m in models}
            history = list(AuditEvent.objects.order_by('pk').values())
            from django.core.files.storage import default_storage
            with default_storage.open(asset.storage_name, 'rb') as image:
                image_bytes = image.read()
            MigrationExecutor(connection).migrate(NEW)
            for model in models:
                self.assertEqual(list(model.objects.order_by('pk').values()), before[model._meta.label], model._meta.label)
            self.assertEqual(list(AuditEvent.objects.filter(pk__in=[e['id'] for e in history]).order_by('pk').values()), history)
            self.assertEqual(PinCredential.objects.get().pin_hash, '')
            self.assertTrue(PinDevice.objects.get().revoked)
            events = AuditEvent.objects.filter(source='migration')
            self.assertEqual(events.count(), 2)
            self.assertEqual(len(set(events.values_list('transaction_id', flat=True))), 1)
            self.assertNotIn(user.password, str(list(events.values())))
            user.refresh_from_db()
            self.assertTrue(user.check_password('Existing-fixture-passphrase!'))
            with default_storage.open(asset.storage_name, 'rb') as image:
                self.assertEqual(image.read(), image_bytes)
            response = self.client.post('/login/', {'username': user.username, 'password': 'Existing-fixture-passphrase!'}, secure=True)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
            self.assertEqual(trigger_status()['state'], 'healthy')
            MigrationExecutor(connection).migrate(OLD)
            self.assertEqual(PinCredential.objects.get().pin_hash, '')
            self.assertTrue(PinDevice.objects.get().revoked)
        finally:
            MigrationExecutor(connection).migrate(NEW)

    def test_retirement_and_audit_entries_roll_back_together(self):
        MigrationExecutor(connection).migrate(NEW)
        user = get_user_model().objects.create_user('rollback-fixture', password='Existing-passphrase!')
        credential = PinCredential.objects.create(user=user, pin_hash=user.password)
        device = PinDevice.objects.create(user=user, verifier='c'*64, password_stamp='d'*64, expires_at=timezone.now()+timedelta(days=1))
        count = AuditEvent.objects.count()
        state = MigrationExecutor(connection).loader.project_state(NEW).apps
        migration = importlib.import_module('tracker.migrations.0008_retire_pin_credentials')
        with self.assertRaises(RuntimeError), transaction.atomic():
            with connection.schema_editor(atomic=False) as editor:
                migration.retire_pins(state, editor)
            raise RuntimeError('Simulated later migration failure')
        credential.refresh_from_db(); device.refresh_from_db()
        self.assertEqual(credential.pin_hash, user.password)
        self.assertFalse(device.revoked)
        self.assertEqual(AuditEvent.objects.count(), count)
