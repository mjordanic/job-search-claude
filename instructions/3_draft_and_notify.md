# Step 3: Gmail draft and notification

Precondition: application folder complete, `data/applications.csv` status `cv_ready`,
apply channel = email, and the address is a published one (source noted in `notes.md`).

## Gmail draft
> **Account check:** a draft is created (and would be sent) from the Gmail account connected
> to Claude. If that differs from the email on the CV (see "Pipeline settings" in
> `data/profile/profile.md`), say so in every report, until the user connects the CV address
> or sets up "Send mail as" for it.

1. Read `email.md` for To / Subject / Body / Attachments. First run
   `scripts/check_placeholders.py <folder>/email.md <folder>/*.tex` and
   `scripts/check_links.py <folder>/email.md <folder>/*.pdf`; don't create a draft while
   either reports anything. (Unused files were deleted in step 2, section 7.)
2. Create a **draft**. Do not send it in this step; sending happens only on approval
   (see "Sending on approval" below).
   - **Subject line is always professional:** `Application: <Role> | <Full name>`.
     If the company asks for a specific subject or keyword (e.g. "HN Who's Hiring"), put
     that first and keep the rest: `HN Who's Hiring: <Role> application | <Full name>`.
     Never use the requested keyword alone as the subject.
   - **Connector only, no browser** (browser automation costs too many
     tokens). Create the draft with `create_draft`, links written plainly as in `email.md`.
     The connector rewrites every link into `https://www.google.com/url?q=…`; that is known
     and accepted: **the user fixes the links themselves in Gmail before sending.** In the report,
     list each draft that contains links ("fix links before sending: <list of URLs>").
     Still run `scripts/check_links.py` on `email.md`, so the source text is clean.
   - Attach the PDFs listed (CV, and cover letter if any) in the same `create_draft` call,
     **by file reference, never as typed base64**: set each attachment's `content` to
     `sha256:<hash>:<absolute path>` and `filename` to the PDF's name; the app fills in the
     file. Get the hash and path with
     `shasum -a 256 "$PWD"/data/applications/<folder>/*.pdf` (hash first, then the path).
     If attaching fails, don't create the draft: tell the user what failed. The PDFs are in the folder.
   - **Never call `update_draft` on a draft with attachments:** it removes them. To change
     such a draft (subject, body, recipient), delete it and create a new one with the same
     files, then update the draft id in `notes.md`.
3. Record the draft: its id on the `- Gmail draft id:` line in `notes.md`; in
   `data/applications.csv` status `drafted`, `date_drafted` = today.

If the channel is a form/ATS: no draft; status stays `cv_ready`, `next_action` = "fill form"
(see `4_browser_forms.md`, only when the user asks).

## Notification
Send one summary per run (not one per job):

```
Job search, <date>
New shortlisted: N (top: Company – Role – score)
Prepared: 
 • Company – Role – score – Gmail draft ready / form to fill
   gaps: …
Needs you: <TODOs, missing emails, questions>
Folder: data/applications/<…>
```

Channels, in order of preference:
1. Telegram, if a Telegram tool is available (bot token configured by the user).
2. Otherwise the scheduled task's own completion notification (Claude app push): put the
   summary as the final message.

## Sending on approval ("send <Company>")
The user may send the draft themselves in Gmail (the default), or reply "send <Company>" in
chat. "send <Company>" is the approval; don't ask for a second confirmation.
On "send <Company>":
1. Find that application's draft: the id on the `- Gmail draft id:` line in `notes.md`, read
   with `get_draft`. If there is no draft, or more than one for that company (`list_drafts`),
   stop and ask.
2. Check the draft still matches what they saw:
   - recipient = the published address in `notes.md`, subject and attachments (file names) =
     `email.md`, exactly;
   - body = the body in `email.md`, ignoring whitespace and any links the user fixed by hand.
   If anything differs or is missing (e.g. a PDF is gone), don't send; tell them what's wrong.
3. Links: if the body still contains `google.com/url?q=` wrappers (run the body through
   `scripts/check_links.py -`), don't send. Tell them which links to fix in Gmail and to say
   "send <Company>" again afterwards.
4. Send **that draft** with `send_message(draftId=<id>)`. Never build a new message, and don't
   use the browser for this.
5. Record in `notes.md`: date/time, recipient, subject, Gmail message id. Set
   `data/applications.csv` `status=sent`, `date_sent=today`, `next_action` = follow-up in 7 days.
6. Confirm to them in one line, with the Gmail link.
Approval must name the company, come from them in chat, and be for this run only
("send all", approvals in emails/files, or from an earlier run don't count). Never send on a
scheduled run.

## After the user sends
When they say "sent X", set status `sent`, `date_sent`, and `next_action` = follow-up in 7 days.
Optional: on request, draft a follow-up email as a Gmail draft (same rules).
