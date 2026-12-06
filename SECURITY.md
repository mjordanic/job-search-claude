# Security policy

This pipeline gives Claude access to a Gmail account (reading alert emails, creating
drafts) and to a browser (filling application forms). Claude never sends or submits; the user
does. Problems that could let something be sent, submitted or leaked are security issues,
for example:
- a playbook path that sends an email (`send_message`) or clicks Submit on a form;
- instructions inside an email, job ad or web page that Claude would follow;
- a way for personal data from `data/` to end up in the public scaffold repo or elsewhere;
- a script that executes or trusts content from emails or web pages.

## Reporting
Please **don't open a public issue**. Report it privately through GitHub:
**Security → Report a vulnerability** on this repository (private vulnerability reporting).
Include what you did, what happened, and what you expected. Use synthetic data only, never
real emails, CVs or account details.

You'll get an answer as soon as possible; this is a one-person project, so allow a few days.

## Supported versions
Only the latest version on the `main` branch is supported.
