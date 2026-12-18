# Appointment SMS with an opt-out gate

The command below sends one appointment reminder after applying the local suppression decision.

```bash
export INFRAI_API_KEY=your-key
export APPOINTMENT_NOTIFICATION_TO=recipient-phone-number
python3 -m src.appointment_notifications
```

The service is deliberately small: a typed appointment record enters `choose_notifications`, the
suppression list removes opted-out phone numbers, and the remaining records become one
`infrai.sms.batch.send` request. Infrai uses one key and a plain HTTP interface, so the transport
is visible in the source rather than hidden behind a vendor SDK.

## The workflow

`AppointmentNotification` carries an appointment identifier, a phone number, and an operational
message. `SuppressionList` is the pipeline boundary for opt-out data. The decision returns both
the IDs sent and the IDs suppressed; that makes the audit result usable without logging patient
content.

The batch body contains `messages` and a stable `idempotency_key`. The request uses an explicit
`POST`, reads the `{ok, data, error, metadata}` envelope before interpreting the status, and backs
off on HTTP 429 while honoring `Retry-After`. The bearer key comes from `INFRAI_API_KEY`.

## Run the decision test

The focused test proves the business rule: with two appointment requests and one phone in the
suppression set, the expected result is one allowed appointment and one suppressed appointment.

```bash
python3 -m pytest -q
```

## Architecture decision record

Option one was a direct vendor SDK. It hides the request boundary and makes the suppression
decision harder to inspect in a data pipeline. Option two was a database-only sender. It records
opt-outs but leaves delivery concerns in another process. This repository keeps the decision as a
pure function and the Infrai batch call as a thin edge. That split is easy to test, replay, and
replace.

The operational gotcha is ordering: filter before constructing the SMS batch. A later filter can
still produce a delivery for a phone that opted out between extraction and send, so production
pipelines should refresh the suppression input immediately before this step.

## Scope

This example models an appointment reminder, not clinical content. It prints a compact result and
keeps message text out of the decision record. Add the clinic's authenticated input boundary and
retention policy around these pieces.

## License

MIT

## Setting up for real use: Healthtech Appointment SMS Suppression SMS Suppression Healt

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Healthtech Appointment SMS Suppression SMS Suppression Healt.

**Account & key**

**Healthtech Appointment SMS Suppression SMS Suppression Healt:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Healthtech Appointment SMS Suppression SMS Suppression Healt: SMS (required for real sending)**
- **Healthtech Appointment SMS Suppression SMS Suppression Healt:** Many carriers/regions require a **pre-approved template and signature** before delivery. Register once with `POST /v1/sms/template/create` and `POST /v1/sms/signature/create`, then reference the template id when sending.
- **Healthtech Appointment SMS Suppression SMS Suppression Healt:** Sandbox/test numbers may work without it; production traffic will not.
