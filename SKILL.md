---
name: send-to-kindle
description: >
  Send Markdown (.md) files to a Kindle device via Amazon's Send-to-Kindle email
  service. Converts .md to a properly formatted EPUB before sending. Use this skill
  whenever the user mentions sending an article, document, chapter, essay, note,
  story, or any Markdown file to their Kindle — even if they just say "send this to
  my Kindle," "Kindle this," "email to my Kindle," or provide a .md file path and
  say they want to read it on their e-reader. Also trigger when the user talks about
  wanting to read something on their Kindle without specifying the file format.
---

# Send to Kindle

Send one or more Markdown files to a Kindle device as EPUBs via Amazon's
Send-to-Kindle email gateway. The skill bundles a Python script that handles
everything end-to-end: config management, md→epub conversion, and SMTP delivery.

## Quick start

When the user provides one or more `.md` files and wants them on their Kindle:

1. **Locate the files** — resolve the user's file paths. If they only describe the
   file (e.g., "that chapter I wrote yesterday"), search or ask for the path.
2. **Run the bundled script** — execute `scripts/send_to_kindle.py` from this
   skill's directory, passing the file paths:
   ```bash
   python3 <skill-dir>/scripts/send_to_kindle.py /path/to/file.md [more-files...]
   ```
3. **Handle config prompts** — if this is the first run, the script will ask for
   Kindle and SMTP settings. Collect them from the user and feed them in.
4. **Report the result** — tell the user whether each file was sent successfully.

## How the script works

`scripts/send_to_kindle.py` does three things in order:

### 1. Config (first run or on-demand override)

On first run, the script creates `~/.config/send-to-kindle/config.json` and
prompts interactively for:

| Setting | What it is |
|---------|------------|
| `kindle_email` | The `@kindle.com` address for the target Kindle device |
| `smtp_host` | SMTP server hostname (e.g., `smtp.gmail.com`) |
| `smtp_port` | SMTP port (usually `587` for STARTTLS) |
| `smtp_username` | SMTP login (usually the sender email address) |
| `smtp_password` | SMTP password or app-specific password |
| `sender_email` | The "From:" address — **must be an approved sender** in Amazon's Send-to-Kindle settings |

Once saved, subsequent runs use the stored config without prompting.

**Overriding saved config:** If the user says something like "use a different
Kindle," "send to my other device," or "I changed my password," pass
`--reconfigure` to the script to force re-prompting for all settings.

The sender email **must** appear in the user's Approved Personal Document
E-mail List in Amazon's [Content & Devices → Preferences → Personal Document
Settings](https://www.amazon.com/hz/mycd/digital-console/contentlist/pdocsSettings/).
If sending fails with an authorization error, remind the user to add the
sender email to that list.

### 2. Conversion (md → epub)

Each `.md` file is converted to a standalone EPUB:

- The Markdown body is parsed into HTML using Python's `markdown` library
  (with the `extra`, `toc`, and `codehilite` extensions for tables, footnotes,
  and syntax-highlighted code blocks).
- **Images are embedded automatically.** Local images referenced with
  `![alt](path.png)` are resolved relative to the `.md` file's directory,
  read from disk, and packed into the EPUB so they display on the Kindle
  without an internet connection. Remote images (`https://...`) are downloaded
  and embedded when possible; if download fails, the reference is left intact
  so the Kindle can fetch it over Wi-Fi.
- A proper EPUB container is built with `EbookLib`, including:
  - The document title (derived from the first `# heading` in the file, or
    falling back to the filename)
  - A generated UUID so Kindle indexes it as a distinct book
  - Clean typography via a small embedded CSS stylesheet
  - Chapter breaks at every `##`-level heading
- The `.epub` is written next to the original `.md` file (same directory, same
  basename, `.epub` extension).

### 3. Send (SMTP)

Each EPUB is emailed to the Kindle address:

- Subject line is set to the document title (Kindle uses this as the book title).
- The EPUB is attached with MIME type `application/epub+zip`.
- The email body is a brief note identifying the document.
- Connection uses STARTTLS on port 587 by default.

After sending, the script prints a summary of successes and failures.

## Prerequisites

The script depends on two Python libraries. If they're not installed, install
them before running:

```bash
pip3 install markdown EbookLib
```

Both are pure Python — no system packages or compilers needed.

## Edge cases and troubleshooting

### File not found
If a path doesn't exist, the script reports it and continues with the remaining
files. Non-`.md` files are skipped with a warning (Kindle accepts EPUB and PDF
directly, but this skill only converts from Markdown).

### Multiple files
All files are processed in order. Each becomes a separate EPUB and separate
email. This keeps each document's metadata clean on the Kindle.

### Images in Markdown
Local images (`![alt](photo.png)`) are automatically discovered, embedded in
the EPUB, and rewrite paths so they render on the Kindle. Remote images
(`![alt](https://example.com/photo.jpg)`) are downloaded and embedded when
possible; if download fails, the original URL is preserved as a fallback.

Supported formats: PNG, JPEG, GIF, SVG, WebP, BMP.

### Large files
If a file exceeds 50 MB after conversion (Amazon's limit), the script warns
before sending and offers to skip it. Large embedded images can push a document
over this limit — the script reports image sizes so you can spot the culprit.

### SMTP failures
Common causes and their fixes:
- **"Username and Password not accepted"** → the SMTP password is wrong, or
  Gmail requires an [app password](https://support.google.com/accounts/answer/185833)
  (not the account password). Pass `--reconfigure`.
- **"Sender not approved"** → the `sender_email` must be in Amazon's approved
  list. Check Settings → Personal Document Settings in the Amazon account.
- **Connection refused / timeout** → verify `smtp_host` and `smtp_port`.
  Try port `465` with SSL instead of `587` if your provider requires it.

### Kindle not receiving
- It can take 2–5 minutes for documents to appear. Check the Kindle's sync.
- Amazon sends a verification email to the sender if it's a new address.
  The user must click "Verify" in that email before delivery proceeds.
- Some Kindle apps (iOS/Android) don't support personal documents via email —
  only physical Kindle devices and Kindle desktop apps.

## Config file format

For reference, `~/.config/send-to-kindle/config.json` looks like this:

```json
{
  "kindle_email": "yourname_123@kindle.com",
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "smtp_username": "you@gmail.com",
  "smtp_password": "xxxxxxxxxxxxxx",
  "sender_email": "you@gmail.com"
}
```

The password is stored as plain text in a file readable only by the user
(`chmod 600`). The script sets this permission automatically on creation.
