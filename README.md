# send-to-kindle

Send Markdown files to your Kindle as beautifully formatted EPUBs. Converts `.md` → `.epub` with automatic image embedding, chapter detection, and clean typography — then delivers it wirelessly via Amazon's Send-to-Kindle email service.

Works as a standalone CLI tool or as a [pi](https://github.com/earendil-works/pi-coding-agent) skill.

## Features

- **One command:** `send_to_kindle.py article.md` — that's it
- **Markdown → EPUB:** Tables, code blocks, blockquotes, footnotes — all preserved
- **Image embedding:** Local `![images](photo.png)` are packed into the EPUB; remote URLs are downloaded automatically
- **Chapter detection:** Splits on `##` headings for native Kindle chapter navigation
- **Config persistence:** Kindle email and SMTP settings saved once, reused forever
- **Clean error messages:** Tells you exactly what went wrong (wrong password, sender not approved, etc.)

## Prerequisites

### 1. Amazon Send-to-Kindle setup

You need your Kindle's email address and an approved sender email:

1. Go to [Amazon Content & Devices → Preferences → Personal Document Settings](https://www.amazon.com/hz/mycd/digital-console/contentlist/pdocsSettings/)
2. Find your **Send-to-Kindle email** (looks like `name_xyz@kindle.com`)
3. Under **Approved Personal Document E-mail List**, add the email you'll send *from* (e.g., your Gmail address)
4. Save

### 2. Gmail App Password (if using Gmail)

Google blocks "less secure apps" by default. Generate an app-specific password:

1. Enable [2-Step Verification](https://myaccount.google.com/security) on your Google account
2. Go to [App Passwords](https://myaccount.google.com/apppasswords)
3. Select **Mail** → your device → **Generate**
4. Copy the 16-character password (spaces don't matter)

### 3. Python dependencies

```bash
pip3 install markdown EbookLib
```

Both are pure Python — no system packages needed.

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/send-to-kindle.git
cd send-to-kindle
pip3 install markdown EbookLib
```

## Configuration

On first run, the script prompts for:

| Setting | Example |
|---------|---------|
| Kindle email | `yourname_abc@kindle.com` |
| SMTP host | `smtp.gmail.com` |
| SMTP port | `587` |
| SMTP username | `you@gmail.com` |
| SMTP password | Your 16-char app password |
| Sender email | `you@gmail.com` (must be Amazon-approved) |

Settings are saved to `~/.config/send-to-kindle/config.json` with `chmod 600` (owner-only permissions). Subsequent runs skip the prompts.

To change settings later: `send_to_kindle.py --reconfigure`

## Usage

```bash
# Single file
python3 scripts/send_to_kindle.py article.md

# Multiple files
python3 scripts/send_to_kindle.py chapter1.md chapter2.md notes.md

# Change Kindle or credentials
python3 scripts/send_to_kindle.py --reconfigure article.md
```

The EPUB is generated next to the source `.md` file, then emailed. Your Kindle receives it in 2–5 minutes.

## Using as a pi skill

The included `SKILL.md` makes this a native pi skill. Install it:

```bash
cp send-to-kindle.skill ~/.pi/agent/skills/
```

Then in any pi session, just say:

> "Send this to my Kindle"

> "Kindle this article for me"

The skill triggers automatically and handles config, conversion, and delivery.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "SMTP authentication failed" | Use an App Password, not your Google account password. Re-run with `--reconfigure`. |
| "Sender not approved" | Add your sender email to Amazon's Approved Sender list (see Prerequisites). |
| Kindle not receiving | Sync your device manually. Check your email — Amazon may have sent a verification link for a new sender. |
| Images missing | Supported formats: PNG, JPEG, GIF, SVG, WebP, BMP. Local images must be in the same directory as the `.md` file (or a relative subdirectory). |

## License

MIT
