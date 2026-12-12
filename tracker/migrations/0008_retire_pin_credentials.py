"""Retire PIN secrets without changing account passwords or business records."""
import uuid
from django.db import migrations


def retire_pins(apps, schema_editor):
    connection = schema_editor.connection
    alias = connection.alias
    values = {'actor_id': None, 'actor_name': 'System',
              'transaction_id': uuid.uuid4().hex, 'source': 'migration',
              'reason': 'Issue #47: retire PIN sign-in; account passwords unchanged'}
    Context = apps.get_model('tracker', 'AuditContext').objects.using(alias)
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            for key, value in values.items():
                cursor.execute('SELECT set_config(%s, %s, true)', [f'fbt.audit_{key}', str(value or '')])
    else:
        Context.get_or_create(pk=1)
        Context.filter(pk=1).update(**values)
    # Keep metadata and trigger-backed history. No reusable PIN hash survives.
    apps.get_model('tracker', 'PinCredential').objects.using(alias).exclude(pin_hash='').update(
        pin_hash='', failures=0, strikes=0, blocked_until=None)
    apps.get_model('tracker', 'PinDevice').objects.using(alias).filter(revoked=False).update(revoked=True)
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            for key in values:
                cursor.execute('SELECT set_config(%s, %s, true)', [f'fbt.audit_{key}', ''])
    else:
        Context.filter(pk=1).update(actor_id=None, actor_name='', transaction_id='', source='', reason='')


class Migration(migrations.Migration):
    dependencies = [('tracker', '0007_notes_receipts_and_qr')]
    # Reversing the migration record never restores retired secrets or enrollments.
    operations = [migrations.RunPython(retire_pins, migrations.RunPython.noop)]
