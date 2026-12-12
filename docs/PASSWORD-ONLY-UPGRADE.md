# Password-only upgrade (issue #47)

This release removes PIN sign-in and permits short passwords, including numbers,
common words and values resembling a username. A password must contain at least
one non-whitespace character and must be at most 256 characters when set through
supported setup, admin and change/reset flows. There is no new minimum length or
character-mix rule. Password confirmation and the existing admin review remain.
This is an intentional convenience tradeoff: short passwords are easier to guess,
even on a private network. Hashing and account authorization remain necessary.

## Existing accounts and data

Current account passwords remain valid without resetting or re-enrolling. The
migration never updates account rows, permissions, bills, loans, payments, receipts,
QR configuration, audit history, push subscriptions, or offline browser storage.
An already signed-in session stays signed in. Normal password changes continue to
invalidate other sessions using Django's existing behavior. Disabled accounts and
unusable passwords remain unable to sign in. No shared/default password is assigned.

Only PIN authentication is removed. Login throttling, CSRF, HTTPS, private bill
access, emergency password verification, audit triggers and payment confirmations
remain. No router, DNS, certificate, NAS exposure or database volume setting changes.

## Before deploying

1. Run the existing **complete backup helper**, which pauses web/worker writes and
   includes the database, private media (receipts/QR), settings and recovery metadata.
   Follow [backup and restore](OPERATIONS.md). Copy the whole backup folder to
   a protected location outside the NAS. A database dump alone is insufficient.
2. Keep the matching previous source/image and `.env`. Do not regenerate secrets or
   remove volumes, accounts or media. A restore rehearsal in an isolated deployment
   is the way to verify recoverability.
3. Upload the release's source files, preserving `.env`, media, backups and volumes.
   Rebuild the application image and recreate the application services using the
   existing [Synology update guide](OPERATIONS.md). Merely restarting the old image
   does not deploy new source.

## Migration 0008

The normal one-shot init service runs `0008_retire_pin_credentials`. Within a single
transaction it clears every retained nonempty PIN hash and revokes every active
PIN device. Existing audit triggers record those changes with one migration
transaction reference and reason, without logging credentials. A failure rolls
back both retirement and its audit entries. Retrying is safe.

PIN tables and their historical metadata remain so audit references are preserved.
Device verifier metadata is retained in revoked records and cannot authenticate.
The retired backend does not accept PINs even if an older, not-yet-migrated database
or cached client still has an active PIN record.

## Phones and verification

The service worker cache advances to **fbt-shell-v23**. While on home Wi-Fi, accept
the app's available update after finishing any draft, then reopen the installed app.
Offline devices receive the new UI when they reconnect and update. A cached PIN
page or direct request to `/login/pin/` or `/api/security/pin/` cannot authenticate:
these routes return HTTP 410 with instructions to use the password. The PIN cookie
is expired in those responses. CSRF checks still apply to POST requests.

After deployment, verify init exited successfully, web/database/worker are healthy,
your existing password signs in, PIN options are gone, private records and receipts
are accessible only to permitted users, offline viewing still works, and a push test
arrives on a registered device. New short numeric passwords can be set voluntarily;
this release does not shorten anyone's existing password.

## Rollback

Migration 0008 does not drop schema or business records. Reversing its migration
record deliberately does **not** restore PIN hashes or un-revoke devices. A source
rollback leaves existing passwords usable but PIN login remains unavailable until
explicit fresh enrollment in an older PIN-capable version. Do not rely on reversing
this migration as a credential recovery procedure.

To return to the exact earlier state, restore the matching complete pre-upgrade
backup into an isolated deployment first, following the restore guide, then plan a
controlled replacement. That snapshot can include old PIN credentials; protect it
as sensitive data. Restoring an older snapshot loses changes made after the backup.
Do not overwrite a live database or media folder merely to undo this UI feature.
