# Overview, synchronization and offline launches

This release addresses #39–#44. It requires no database migration or new NAS,
router, DNS or certificate settings. Keep using complete database + media + settings
backups before updating. Rebuild/recreate the existing app services and preserve both
storage volumes and `.env`. The public shell cache is `fbt-shell-v22`.

## Overview

Select any upcoming bill to use the same details and actions as Bills & payments.
Select a summary to see its contributing bills, then select a bill for details.
The breakdown remains underneath when details are closed. Breakdowns are paginated.
Personal all-time, personal current-month and shared-family figures have separate,
labelled targets. All contributing loan installments are included, even though the
main Bills & payments list shows only the next unpaid installment. Amounts reconcile
in cents. Emergency-only records never enter ordinary Overview figures. Saved
snapshots support the same read-only breakdowns; receipt/QR images remain online-only.

## Live data and drafts

While active, the app revalidates authenticated snapshots about every 30 seconds.
Failures back off to 60 then 120 seconds. Each request times out after 6.5 seconds.
Focus, visibility and online events request a fresh check, coalescing overlapping
heartbeats. The backend response determines connectivity, not the browser's online flag.
Late responses cannot replace newer requests. There is no background financial-write
queue. A lost connection during a write still requires checking history before retrying.

Background updates preserve open drafts, their input/focus, and their original review
versions. Visible lists catch up after editing finishes; stale edits must be reviewed
again if the server rejects their original version. Successful local writes refresh
the affected views without a page reload. Genuine app-version updates have a separate
explicit button, hidden while a form is unfinished; bill changes do not cause version
prompts. Close a form before accepting an app-version update. Other open app tabs may
also need closing/reopening to finish activation.

## Current payer versus historical attribution

Every bill retains one primary-payer field. A loan's current payer label now uses its
unpaid installments, excluding settled assignments. Different unpaid installments may
legitimately have different current payers; editing one does not silently reassign the
entire loan. The full schedule still displays the payer for each installment.

For a monthly schedule, “current and future” updates the selected bill, already-created
later unpaid occurrences and the schedule's future default in one audited transaction.
Already settled occurrences, payment recorders and unrelated bills stay unchanged.
“Current only” continues to affect just the selected bill. Existing incorrect business
assignments are not guessed or bulk-rewritten by this release.

## Administrator bill editing

The Django administration bill link opens the existing reviewed application editor.
It uses exactly the same title, original amount, date, category, payer, notes,
validation, confirmations and audited correction endpoint as Bills & payments.
Direct Django bill POST writes remain blocked. Private records remain subject to the
existing visibility policy; emergency access never enables editing.

## Installed app while disconnected

A successful first visit over trusted HTTPS caches a public shell. It can then open
without waiting for DNS, mobile data, another Wi-Fi network or a sleeping NAS.
The app shows “Not connected to your home server” and Retry. With an opted-in,
unexpired, account-matching saved snapshot it shows timestamped read-only records.
Without one it shows the connection screen. Reconnection synchronizes data without
reopening the app and offers a saved-copy refresh. Clearing site storage, first-ever
visits, browser storage eviction and certificate errors remain browser-controlled;
the app cannot override those security/error screens. Server unreachability is not
proof that the device is outside the home network.

Test the installed Android/iPhone app on actual devices after deployment: launch on
home Wi-Fi, then on mobile data/airplane mode, then return home. Check notifications,
ordinary-member privacy, and saved-copy timestamps. Automated browser checks cover
network loss, cold launch with and without saved data, recovery and read-only controls;
they do not replace physical-device testing of DNS and OS behavior.

The History tab and its bill details no longer expose Pay using QR. The feature
remains in active bill/loan workflows and household configuration.
