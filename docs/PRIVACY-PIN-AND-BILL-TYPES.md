# Private bills and one-time bills

PIN sign-in was retired by issue #47. See [password-only upgrade notes](PASSWORD-ONLY-UPGRADE.md) for the current credential policy and migration 0008.

This release implements issues #28, #30, and #27. It requires migration
`0006_privacy_pin_bill_types` before starting the updated web and worker containers.

## Before updating the NAS

1. Stop web and worker to pause writes and reminders; leave PostgreSQL running for backup.
2. Back up PostgreSQL with `pg_dump -Fc` and copy the existing `.env` to a protected
   location outside the NAS. Test restoration separately with reminders disabled.
3. Preserve the existing `.env`, Compose project name, database volume, hostname,
   reverse proxy, and certificate. This release adds no environment settings,
   router rules, external services, or media volumes.
4. Replace application files, rebuild the app image, run init/migrations successfully,
   then recreate/start web and worker. A restart alone may reuse an old image.
5. Check database, worker, and audit status. Refresh each installed app on home Wi-Fi.
   `/sw.js` now identifies `fbt-shell-v20`. Refresh saved bills as well.

The migration preserves existing records as **Family** and assigns ownership to
their original creators. Loan installments gain the Loan type. Existing utilities
stay Utilities even when they do not repeat. Amounts, dates, payments, and existing
audit entries are preserved. It does not infer privacy from the primary payer.

Once private records, PIN settings, emergency grants, or one-time bills exist,
the migration refuses a destructive downgrade. Restore the matching pre-upgrade
database and application version instead of dropping security fields. A source-only
rollback cannot safely undo the schema changes. PIN hashes and device verifiers
are in PostgreSQL; `.env` contains the key used to bind device verifiers. Protect both
backup files. Changing `DJANGO_SECRET_KEY` invalidates device credentials and sessions.

## Private and family records

New Utilities, Loan, and One-time entries default to **Private**. Choose **Family**
and review before saving to share with the household. Private entries belong to
their creator and use that owner as primary payer; choose Family to assign another
member. Owners can correct their private records with the existing review/reason workflow.
Family administrators retain correction access to shared records.

Loans and monthly schedules carry their ownership and visibility into every
installment or generated bill. Change sharing using **Change sharing** in the
bill/loan details. Linked installments change through their parent loan/schedule,
not independently. Only the owner can change sharing. Sharing exposes notes and
payment history too. Making a record private also assigns its payer to the owner.
Ownership cannot be transferred through the API. Disabled owners do not silently
transfer or share records; protected ownership prevents deleting a referenced owner.

Server access checks cover snapshots, direct IDs, corrections, payment recording,
exports, loan totals, schedules, audit queries, and Django admin. Private reminders
are sent only to the owner; family reminders go to opted-in active members.
Notification text contains no private bill name or amount. Mandatory receipts and
receipt downloads are not part of this release; future endpoints must reuse the
same access policy.

Privacy is enforced by the application. Administrators with account-recovery privileges can reset account passwords; those changes are audited. This feature does not protect against a malicious administrator. It does not hide data from someone with
NAS, database, or backup access, and is not end-to-end encryption. Offline snapshots
are unencrypted browser storage on the trusted device. A readable account-scope cookie contains only the public account ID and is not an authentication credential. It prevents loading another account's saved copy after switching accounts, including if the connection drops before the first snapshot. Refreshed snapshots remove
newly inaccessible records; previously downloaded copies cannot be remotely erased
while offline. Sign out on shared devices and use the phone's screen lock.

## Emergency access

In **Setup & devices → Emergency visibility**, an administrator supplies their
current password, a reason, and confirmation. Access lasts **10 minutes**, applies
only to that browser session, and shows a visible read-only banner with an exit button.
This requires password re-authentication. All business writes are
blocked while this mode is active. Ordinary APIs and Django admin continue to use
normal visibility; the separate emergency reader returns private records only while
the grant is active. Reloading the app returns to the normal view.

Emergency records are explicitly rejected by offline storage. Losing connection or
reaching the display expiry reloads the public shell and returns to the user's normal
snapshot. A browser that already received information cannot be made to forget it
by the server. Activation, private record reads, exit, and expiry are recorded in the
same transaction as the access metadata. The worker records expired idle grants.
Owners can review their access history under Setup & devices; administrators can
review access logs. No emergency export/download endpoint is provided.

## Password sign-in (PIN retired)

The current application supports password sign-in only. PIN enrollment, reset,
revocation controls, and PIN authentication are removed. Previously enrolled
PIN cookies cannot authenticate; old routes return a retirement message.
Migration 0008 clears PIN hashes and revokes PIN devices while preserving account
passwords and history. The PIN tables remain for historical metadata and audit
references. They are no longer an authentication mechanism.

Emergency access still requires the current password, reason, and confirmation.
Password re-authentication is limited to five failures per account per 15 minutes.
See [the upgrade guide](PASSWORD-ONLY-UPGRADE.md) before deploying or rolling back.

## One-time bills and validation

Choose Utilities for service bills (optionally recurring), Loan for monthly installments,
or One-time bill for a single obligation. One-time bills have no repetition/schedule controls
and support ordinary partial payments. Type and visibility are independent; type is shown
in lists, details, history, filters, and CSV exports.

Tests include PostgreSQL migration preservation and downgrade refusal, database constraints,
cross-account API/admin/export/audit denial, parent/child privacy, emergency expiry and
session isolation, reminders, retired PIN endpoints, password policy/CSRF/session protection, concurrent
stale requests, atomic rollback, one-time partial payments, offline emergency rejection, and mobile
browser flows. Passing checks is evidence for the tested behaviors, not a guarantee that
the app or household network has no vulnerabilities. Physical-device push delivery and
the household's backup restoration remain deployment checks.
