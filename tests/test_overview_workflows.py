import json
import uuid
from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from tracker.models import Bill, Recurrence, Payment, AuditEvent
from tests.test_audit import unavailable_audit_storage
from tracker.versions import bill_version, recurrence_version


@override_settings(SECURE_SSL_REDIRECT=False)
class OverviewWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin=get_user_model().objects.create_superuser('qa-admin',password='Fictional-QA-passphrase-123!')
        cls.a=get_user_model().objects.create_user('payer-a')
        cls.b=get_user_model().objects.create_user('payer-b')
        cls.c=get_user_model().objects.create_user('payer-c')
        cls.schedule=Recurrence.objects.create(title='Internet',amount='100',next_due=date(2028,4,1),anchor_day=1,responsible=cls.a,created_by=cls.admin)
        cls.first=Bill.objects.create(title='Internet March',amount='100',due_date=date(2028,3,1),recurrence=cls.schedule,responsible=cls.a,created_by=cls.admin)
        cls.future=Bill.objects.create(title='Internet April',amount='100',due_date=date(2028,4,1),recurrence=cls.schedule,responsible=cls.a,created_by=cls.admin)
        cls.paid=Bill.objects.create(title='Internet May paid early',amount='100',due_date=date(2028,5,1),recurrence=cls.schedule,responsible=cls.a,created_by=cls.admin)
        Payment.objects.create(receipt_required=False,bill=cls.paid,amount='100',paid_date=date(2026,1,1),recorded_by=cls.a,request_key=uuid.uuid4())
        cls.unrelated=Bill.objects.create(title='Unrelated',amount='10',due_date=date(2028,4,1),responsible=cls.a,created_by=cls.admin)

    def setUp(self):self.client.force_login(self.admin)

    def assign(self,payer,scope='future'):
        self.first.refresh_from_db();self.schedule.refresh_from_db()
        return self.client.post(f'/api/bills/{self.first.pk}/payer/',json.dumps({'responsible':payer.pk,'scope':scope,'confirmed':True,'expected_version':bill_version(self.first),'recurrence_version':recurrence_version(self.schedule)}),content_type='application/json')

    def test_future_assignment_replaces_precreated_unpaid_occurrences_and_retains_history(self):
        for payer in (self.b,self.c,self.c):
            response=self.assign(payer);self.assertEqual(response.status_code,200,response.content)
            self.future.refresh_from_db();self.first.refresh_from_db()
            self.assertEqual((self.first.responsible_id,self.future.responsible_id),(payer.pk,payer.pk))
        self.paid.refresh_from_db();self.unrelated.refresh_from_db()
        self.assertEqual(self.paid.responsible_id,self.a.pk)
        self.assertEqual(self.unrelated.responsible_id,self.a.pk)
        self.assertEqual(Payment.objects.get().recorded_by_id,self.a.pk)
        events=AuditEvent.objects.filter(entity_type='bill',entity_id=str(self.future.pk),action='update')
        self.assertTrue(events.exists())
        self.assertEqual(events.first().actor_id,self.admin.pk)

    def test_current_scope_does_not_change_other_occurrences(self):
        self.assertEqual(self.assign(self.b,'current').status_code,200)
        self.future.refresh_from_db();self.schedule.refresh_from_db()
        self.assertEqual(self.future.responsible_id,self.a.pk)
        self.assertEqual(self.schedule.responsible_id,self.a.pk)

    def test_assignment_audit_failure_rolls_back_entire_schedule(self):
        with unavailable_audit_storage():
            self.assertEqual(self.assign(self.b).status_code,409)
        self.first.refresh_from_db();self.future.refresh_from_db();self.schedule.refresh_from_db()
        self.assertEqual({self.first.responsible_id,self.future.responsible_id,self.schedule.responsible_id},{self.a.pk})

    def test_admin_bill_uses_shared_reviewed_editor_and_cannot_write_directly(self):
        path=f'/admin/tracker/bill/{self.first.pk}/change/'
        self.assertRedirects(self.client.get(path),f'/app/#bills?bill={self.first.pk}&edit=1',fetch_redirect_response=False)
        self.assertEqual(self.client.post(path,{'title':'Bypass'}).status_code,405)
        self.first.refresh_from_db();self.assertEqual(self.first.title,'Internet March')
        private=Bill.objects.create(title='Private',amount='10',due_date=date(2028,1,1),owner=self.a,visibility='private',responsible=self.a,created_by=self.a)
        self.assertEqual(self.client.get(f'/admin/tracker/bill/{private.pk}/change/').status_code,404)
        self.assertEqual(self.client.get('/admin/tracker/bill/invalid/change/').status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(path).status_code,302)
