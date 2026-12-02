# Pandora SMS setup

ERPNext sends SMS through Pandora when this app's SMS hook is active. Configure
these variables in the environment of every ERPNext web and worker process:

```text
PANDORA_SMS_USERNAME=<Pandora account username>
PANDORA_SMS_PASSWORD=<Pandora account password>
```

Provide the values through your deployment's secret manager; do not commit them
to this repository or put them in `SMS Settings` static parameters. The
integration uses the Pandora-approved sender ID `Zureka Solutions` by default.
Set `PANDORA_SMS_SENDER_ID` only if you need to override it with another
approved sender ID. The request uses Pandora's documented POST field name
`sender_id`, and sends `message_type=non_customised` and
`message_category=bulk`.

The API currently documents a 160-character message limit and returns JSON with
a `success` boolean. ERPNext treats an explicit `success: false`, an invalid
response, or an HTTP/network error as a failed send. Messages are sent one
recipient at a time; partial failures are reported, and successful recipients
are recorded in SMS Log when that DocType is installed.

Pandora's documentation lists `sender` as a required field in its parameter
table, while its POST example uses `sender_id`. This integration follows the
POST example.

See the [Pandora API documentation](https://sms.thepandoranetworks.com/api).
