# send-to-kindle

Send Markdown files to your Kindle as beautifully formatted EPUBs. Converts `.md` → `.epub` with automatic image embedding, chapter detection, and clean typography — then delivers it wirelessly via Amazon's Send-to-Kindle email service.

Works as a standalone CLI tool or as a skill for [pi](https://github.com/earendil-works/pi-coding-agent), Claude Code, and other AI coding agents.

## Quick Start — Just tell your agent

Copy and paste this into your AI agent. It handles everything: install, dependencies, and first-time setup.

> Install send-to-kindle from https://github.com/blaiseliu/send-to-kindle — clone it into my skills directory, install the Python dependencies (markdown and EbookLib), and help me set up my Kindle email and Gmail app password.

Then send your first file:

> Send this file to my Kindle: ~/Documents/my-article.md

That's it. Need more detail? Keep reading.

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

### Standalone CLI

```bash
git clone https://github.com/blaiseliu/send-to-kindle.git
cd send-to-kindle
pip3 install markdown EbookLib
```

### As a pi skill (recommended for pi users)

Clone directly into your skills directory — no extra config needed:

```bash
git clone https://github.com/blaiseliu/send-to-kindle.git ~/.pi/agent/skills/send-to-kindle
pip3 install markdown EbookLib
```

The skill is active immediately in every pi workspace. See [Using with AI Coding Agents](#using-with-ai-coding-agents) below for first-time setup.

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

## Using with AI Coding Agents

You can install `send-to-kindle` as a skill so your AI agent handles everything — you just say what you want in plain English.

### pi Coding Agent

1. **Install the skill:**

   ```bash
   cp /path/to/send-to-kindle.skill ~/.pi/agent/skills/
   ```

   Or just clone the repo into your skills directory:

   ```bash
   git clone https://github.com/blaiseliu/send-to-kindle.git ~/.pi/agent/skills/send-to-kindle
   ```

2. **First-time setup — give the skill your emails:**

   Open any pi session and say:

   > "I want to set up send-to-kindle. My Kindle email is `yourname_xyz@kindle.com`, my approved sender email is `you@gmail.com`, and my SMTP server is Gmail. Please save my configuration."

   The agent will save your settings to `~/.config/send-to-kindle/config.json`. Next, it will prompt for your **Gmail app password** (see Prerequisites above to generate one). Provide it when asked.

3. **Send your first test:**

   > "Send this file to my Kindle: ~/Documents/my-article.md"

   Or just paste the file path — even a casual prompt works:

   > "Kindle this for me: notes.md"

   > "Can you send chapter3.md to my Paperwhite?"

   The agent reads the skill, runs the conversion, and delivers the EPUB. You'll see it on your Kindle in a few minutes.

### Claude Code

1. **Install:** Copy the repo folder to your project.

2. **Register the skill** by adding to your `.claude/settings.json`:

   ```json
   {
     "skills": {
       "send-to-kindle": "./send-to-kindle/SKILL.md"
     }
   }
   ```

3. **Setup and send** the same way as pi — just tell Claude what you want:

   > "Set up send-to-kindle with mykindle@kindle.com and me@gmail.com"

   > "Send README.md to my Kindle"

### Any AI Agent (manual CLI)

If your agent doesn't support skills, give it these instructions:

> "Run `python3 scripts/send_to_kindle.py <file.md>` from the send-to-kindle repo. On first run it will prompt for Kindle email, SMTP host (smtp.gmail.com), port (587), username, app password, and sender email. Save these when prompted. Then it converts .md to .epub and emails it to the Kindle."

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "SMTP authentication failed" | Use an App Password, not your Google account password. Re-run with `--reconfigure`. |
| "Sender not approved" | Add your sender email to Amazon's Approved Sender list (see Prerequisites). |
| Kindle not receiving | Sync your device manually. Check your email — Amazon may have sent a verification link for a new sender. |
| Images missing | Supported formats: PNG, JPEG, GIF, SVG, WebP, BMP. Local images must be in the same directory as the `.md` file (or a relative subdirectory). |

## License

MIT
