# Mailjet outgoing email

ERPNext can send outgoing email through Mailjet's SMTP relay using its native
Email Account. This keeps Frappe's normal email queue and does not require
Mailjet-specific application code.

Before configuring ERPNext, rotate the Mailjet API key and secret that were
shared in chat. Verify
`tinkamanyire.gilber@student.utamu.ac.ug` as an active sender in Mailjet.

In ERPNext, open **Email Account** and create an account with:

| Setting | Value |
| --- | --- |
| Email Address | `tinkamanyire.gilber@student.utamu.ac.ug` |
| Enable Outgoing | Enabled |
| Default Outgoing | Enabled, if this should send the site's outgoing email |
| Outgoing Server | `in-v3.mailjet.com` |
| Port | `587` |
| Use TLS | Enabled (STARTTLS) |
| Use SSL for Outgoing | Disabled |
| Use different Email ID | Enabled |
| Alternative Email ID | The rotated Mailjet API key |
| Password | The rotated Mailjet secret key |
| No SMTP Authentication | Disabled |

Leave incoming email disabled unless a separate incoming mailbox is configured.
Send a test email from ERPNext and check its delivery in Mailjet before relying
on the account for production notifications.

Mailjet's SMTP documentation identifies `in-v3.mailjet.com` as the server and
the API key/secret as the SMTP username/password. Mailjet documents TLS on port
587. See [Mailjet SMTP configuration](https://documentation.mailjet.com/hc/en-us/articles/360043229473-How-can-I-configure-my-SMTP-parameters)
and [Mailjet SMTP port guidance](https://www.mailjet.com/blog/email-best-practices/which-smtp-port-mailjet/).
