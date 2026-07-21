#!/usr/bin/env python3
"""
Send Markdown files to a Kindle device as EPUBs.

Converts .md → .epub via markdown + EbookLib, then emails each EPUB
to the user's Kindle via Amazon's Send-to-Kindle email gateway.

Usage:
    send_to_kindle.py article.md
    send_to_kindle.py chapter1.md chapter2.md notes.md
    send_to_kindle.py --reconfigure article.md
"""

import argparse
import json
import mimetypes
import os
import re
import smtplib
import stat
import sys
import urllib.request
import uuid
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CONFIG_DIR = Path.home() / ".config" / "send-to-kindle"
CONFIG_PATH = CONFIG_DIR / "config.json"

CONFIG_PROMPTS = [
    ("kindle_email", "Kindle email address (@kindle.com)", str),
    ("smtp_host", "SMTP server hostname (e.g., smtp.gmail.com)", str),
    ("smtp_port", "SMTP port (usually 587)", int),
    ("smtp_username", "SMTP username (usually your email)", str),
    ("smtp_password", "SMTP password (app password for Gmail)", "password"),
    ("sender_email", "Sender email (must be Amazon-approved)", str),
]


def load_config() -> Optional[dict]:
    """Load saved config, or return None if not found."""
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH) as fh:
                return json.load(fh)
        except (json.JSONDecodeError, OSError) as exc:
            print(f"⚠  Config file is corrupted ({exc}). Re-running setup.", file=sys.stderr)
            return None
    return None


def save_config(cfg: dict) -> None:
    """Write config to disk with owner-only permissions."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    with open(tmp, "w") as fh:
        json.dump(cfg, fh, indent=2)
    tmp.replace(CONFIG_PATH)
    # chmod 600
    os.chmod(CONFIG_PATH, stat.S_IRUSR | stat.S_IWUSR)


def prompt_config(existing: Optional[dict] = None) -> dict:
    """Interactively collect config, pre-filling with existing values."""
    cfg = {}
    for key, label, kind in CONFIG_PROMPTS:
        default = existing.get(key) if existing else None
        if default is not None:
            if kind == "password":
                prompt = f"{label} [****]: "
            else:
                prompt = f"{label} [{default}]: "
        else:
            prompt = f"{label}: "

        while True:
            if kind == "password":
                raw = input(prompt).strip()
            else:
                raw = input(prompt).strip()

            if not raw and default is not None:
                cfg[key] = default
                break
            if not raw and default is None:
                print("  This field is required.")
                continue

            try:
                cfg[key] = int(raw) if kind is int else raw
            except ValueError:
                print("  Please enter a number.")
                continue
            break

    return cfg


def get_config(reconfigure: bool = False) -> dict:
    """Return config, prompting on first run or when reconfigure is set."""
    existing = load_config()
    if existing and not reconfigure:
        return existing
    cfg = prompt_config(existing if not reconfigure else None)
    save_config(cfg)
    print(f"✓ Config saved to {CONFIG_PATH}")
    return cfg


# ---------------------------------------------------------------------------
# EPUB conversion
# ---------------------------------------------------------------------------

CSS = """
body {
    font-family: Georgia, 'Times New Roman', serif;
    line-height: 1.6;
    margin: 1.5em;
    color: #1a1a1a;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Helvetica Neue', Arial, sans-serif;
    margin-top: 1.2em;
    margin-bottom: 0.4em;
    line-height: 1.3;
}
h1 { font-size: 1.8em; }
h2 { font-size: 1.5em; border-bottom: 1px solid #ccc; padding-bottom: 0.15em; }
h3 { font-size: 1.25em; }
h4 { font-size: 1.1em; }
p { margin: 0.6em 0; }
blockquote {
    margin: 1em 0;
    padding: 0.5em 1em;
    border-left: 3px solid #999;
    color: #555;
    font-style: italic;
}
pre, code {
    font-family: 'Courier New', Courier, monospace;
    font-size: 0.9em;
}
pre {
    background: #f5f5f5;
    padding: 0.8em;
    overflow-x: auto;
    border-radius: 4px;
}
code {
    background: #f0f0f0;
    padding: 0.1em 0.3em;
    border-radius: 3px;
}
pre code {
    background: none;
    padding: 0;
}
table {
    border-collapse: collapse;
    width: 100%;
    margin: 1em 0;
}
th, td {
    border: 1px solid #ddd;
    padding: 0.5em 0.7em;
    text-align: left;
}
th {
    background: #f0f0f0;
    font-weight: 600;
}
img { max-width: 100%; height: auto; }
hr { border: none; border-top: 1px solid #ccc; margin: 1.5em 0; }
"""


# File extensions that EbookLib / EPUB readers can render inline
IMAGE_MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
}


def _process_images(raw_md: str, md_dir: Path, book) -> str:
    """
    Find ![...](path) references in raw Markdown, embed local images into
    the EPUB book, and rewrite paths to EPUB-internal references.

    Remote URLs (https://...) are downloaded if possible; failures are
    warned about and the reference is left unchanged so the Kindle can
    try to fetch them over Wi-Fi.

    Returns the rewritten Markdown string.
    """
    # Match ![alt](path) — handles paths with spaces, query strings, etc.
    img_pattern = re.compile(r'!\[([^\]]*)\]\(([^)\s]+(?:\s[^)]*)?)\)')
    img_count = 0

    def _replace(match: re.Match) -> str:
        nonlocal img_count
        alt = match.group(1)
        src = match.group(2).strip()

        # Skip data URIs (already embedded)
        if src.startswith("data:"):
            return match.group(0)

        if src.startswith(("http://", "https://")):
            # Remote image — try to download
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "send-to-kindle/1.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    img_data = resp.read()
                # Guess extension from URL or Content-Type
                ext = Path(src.split("?")[0]).suffix.lower()
                if ext not in IMAGE_MIME_MAP:
                    ext = ".png"  # fallback
                mime = IMAGE_MIME_MAP.get(ext, "image/png")
            except Exception as exc:
                print(f"    ⚠  Could not download {src}: {exc}", file=sys.stderr)
                print(f"       Leaving remote reference — Kindle may fetch it over Wi-Fi.", file=sys.stderr)
                return match.group(0)
        else:
            # Local image — resolve relative to the .md file
            img_path = (md_dir / src).resolve()
            if not img_path.exists():
                print(f"    ⚠  Local image not found: {img_path}", file=sys.stderr)
                return match.group(0)
            ext = img_path.suffix.lower()
            if ext not in IMAGE_MIME_MAP:
                print(f"    ⚠  Unsupported image format '{ext}' in {img_path.name}", file=sys.stderr)
                return match.group(0)
            mime = IMAGE_MIME_MAP[ext]
            with open(img_path, "rb") as fh:
                img_data = fh.read()

        img_count += 1
        uid = f"img_{img_count:03d}"
        fname = f"images/{uid}{ext}"

        from ebooklib import epub
        img_item = epub.EpubItem(
            uid=uid,
            file_name=fname,
            media_type=mime,
            content=img_data,
        )
        book.add_item(img_item)

        print(f"    🖼  Embedded: {src} → {fname} ({len(img_data) / 1024:.0f} KB)")
        return f"![{alt}]({fname})"

    result = img_pattern.sub(_replace, raw_md)
    return result


def extract_title(md_path: Path, html: str) -> str:
    """Derive a title: first H1 text in the markdown, or basename fallback."""
    with open(md_path) as fh:
        for line in fh:
            stripped = line.strip()
            if stripped.startswith("# ") and not stripped.startswith("## "):
                return stripped[2:].strip()
    return md_path.stem.replace("_", " ").replace("-", " ")


def md_to_epub(md_path: Path) -> Path:
    """Convert a .md file to .epub. Returns path to the new EPUB."""
    from markdown import markdown

    import ebooklib
    from ebooklib import epub

    # Check dependencies at call time (lazy, module-level imports would fail
    # before we have a chance to print a helpful message).
    raw = md_path.read_text(encoding="utf-8")

    book = epub.EpubBook()
    book.set_identifier(str(uuid.uuid4()))
    book.set_language("en")
    book.add_author("Send to Kindle")

    # Process images BEFORE markdown → HTML conversion.
    # Local images get embedded in the EPUB; remote ones are downloaded
    # if possible. Paths are rewritten to EPUB-internal references.
    raw = _process_images(raw, md_path.parent, book)

    html_body = markdown(
        raw,
        extensions=["extra", "toc", "fenced_code", "codehilite"],
        output_format="html5",
    )
    title = extract_title(md_path, html_body)
    book.set_title(title)

    # Stylesheet
    style = epub.EpubItem(
        uid="style",
        file_name="style/default.css",
        media_type="text/css",
        content=CSS.encode("utf-8"),
    )
    book.add_item(style)

    # Split into chapters at ## headings
    chapter_parts = split_chapters(html_body, title)
    spine = ["nav"]
    toc_entries = []

    for idx, (ch_title, ch_body) in enumerate(chapter_parts):
        ch = epub.EpubHtml(
            title=ch_title,
            file_name=f"chap_{idx:03d}.xhtml",
            lang="en",
        )
        ch.content = (
            f"<h1>{ch_title}</h1>\n{ch_body}"
            if idx == 0
            else f"<h2>{ch_title}</h2>\n{ch_body}"
        ).encode("utf-8")
        ch.add_item(style)
        book.add_item(ch)
        spine.append(ch)
        toc_entries.append(epub.Link(f"chap_{idx:03d}.xhtml", ch_title, f"ch{idx}"))

    book.toc = toc_entries
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = spine

    epub_path = md_path.with_suffix(".epub")
    epub.write_epub(str(epub_path), book, {})
    return epub_path


def split_chapters(html_body: str, fallback_title: str) -> list:
    """
    Split HTML body into (title, body) pairs on <h2> boundaries.

    If no <h2> found, return a single chapter with the fallback title.
    """
    # Match <h2>...</h2> tags inserted by the markdown parser
    h2_pattern = re.compile(r"<h2[^>]*>(.+?)</h2>", re.IGNORECASE)

    parts = []
    last_pos = 0

    for match in h2_pattern.finditer(html_body):
        if last_pos > 0:
            # Close previous chapter
            parts[-1] = (parts[-1][0], html_body[parts[-1][1] : match.start()])
        ch_title = match.group(1).strip()
        parts.append((ch_title, match.end()))
        last_pos = match.end()

    if not parts:
        # No <h2> found — single chapter
        return [(fallback_title, html_body)]

    # Close last chapter
    parts[-1] = (parts[-1][0], html_body[parts[-1][1] :])

    # Prepend an intro chapter with everything before the first <h2>
    first_h2 = h2_pattern.search(html_body)
    if first_h2 and first_h2.start() > 0:
        intro_body = html_body[: first_h2.start()].strip()
        if intro_body:
            parts.insert(0, (fallback_title, intro_body))

    return parts


# ---------------------------------------------------------------------------
# SMTP send
# ---------------------------------------------------------------------------

AMAZON_SIZE_LIMIT = 50 * 1024 * 1024  # 50 MB


def send_epub(epub_path: Path, cfg: dict) -> bool:
    """Email a single EPUB to the Kindle address. Returns True on success."""
    title = epub_path.stem
    size = epub_path.stat().st_size

    if size > AMAZON_SIZE_LIMIT:
        print(
            f"⚠  {epub_path.name} is {size / 1024 / 1024:.1f} MB — "
            f"exceeds Amazon's 50 MB limit. Skipping.",
            file=sys.stderr,
        )
        return False

    msg = MIMEMultipart()
    msg["From"] = cfg["sender_email"]
    msg["To"] = cfg["kindle_email"]
    msg["Date"] = formatdate(localtime=True)
    msg["Subject"] = title

    body = (
        f"'{title}' — sent via send-to-kindle\n\n"
        "This document was automatically converted from Markdown to EPUB."
    )
    msg.attach(MIMEText(body, "plain", "utf-8"))

    with open(epub_path, "rb") as fh:
        part = MIMEApplication(fh.read(), _subtype="epub+zip")
        part.add_header(
            "Content-Disposition",
            "attachment",
            filename=epub_path.name,
        )
        msg.attach(part)

    try:
        if cfg["smtp_port"] == 465:
            # SSL
            server = smtplib.SMTP_SSL(cfg["smtp_host"], cfg["smtp_port"], timeout=30)
        else:
            server = smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=30)
            server.ehlo()
            if server.has_extn("STARTTLS"):
                server.starttls()
                server.ehlo()

        server.login(cfg["smtp_username"], cfg["smtp_password"])
        server.send_message(msg)
        server.quit()
        return True

    except smtplib.SMTPAuthenticationError:
        print(
            "✗ SMTP authentication failed. If using Gmail, make sure you're using "
            "an App Password (not your account password). Re-run with --reconfigure "
            "to update credentials.",
            file=sys.stderr,
        )
        return False
    except smtplib.SMTPRecipientsRefused:
        print(
            f"✗ Kindle rejected the recipient address '{cfg['kindle_email']}'. "
            "Double-check your Kindle email in Amazon settings.",
            file=sys.stderr,
        )
        return False
    except smtplib.SMTPResponseException as exc:
        code = exc.smtp_code
        msg_text = exc.smtp_error.decode(errors="replace") if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
        if code == 554 and ("not approved" in msg_text.lower() or "unauthorized" in msg_text.lower()):
            print(
                f"✗ Amazon rejected the sender. Add '{cfg['sender_email']}' to your "
                "Approved Personal Document E-mail List in Amazon's Content & Devices "
                "→ Preferences → Personal Document Settings.",
                file=sys.stderr,
            )
            return False
        print(f"✗ SMTP error ({code}): {msg_text}", file=sys.stderr)
        return False
    except (OSError, smtplib.SMTPException) as exc:
        print(f"✗ Failed to send '{epub_path.name}': {exc}", file=sys.stderr)
        return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send Markdown files to Kindle as EPUBs."
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="One or more .md files to convert and send",
    )
    parser.add_argument(
        "--reconfigure",
        action="store_true",
        help="Ignore saved config and re-prompt for all settings",
    )
    args = parser.parse_args()

    # 1. Config
    cfg = get_config(reconfigure=args.reconfigure)

    # 2. Resolve files
    md_paths: list[Path] = []
    for raw in args.files:
        p = Path(raw).expanduser().resolve()
        if not p.exists():
            print(f"⚠  Skipping '{raw}' — file not found.", file=sys.stderr)
            continue
        if p.suffix.lower() != ".md":
            print(
                f"⚠  Skipping '{p.name}' — not a .md file (send-to-kindle only converts Markdown).",
                file=sys.stderr,
            )
            continue
        md_paths.append(p)

    if not md_paths:
        print("No valid .md files to process.", file=sys.stderr)
        sys.exit(1)

    # 3. Convert and send
    print(f"Processing {len(md_paths)} file(s)...\n")

    successes = 0
    for md_path in md_paths:
        print(f"  📄 {md_path.name} → converting to EPUB...")
        try:
            epub_path = md_to_epub(md_path)
        except ImportError:
            print(
                "  ✗ Missing Python libraries. Install them with:\n"
                "      pip3 install markdown EbookLib",
                file=sys.stderr,
            )
            sys.exit(1)
        except Exception as exc:
            print(f"  ✗ Conversion failed: {exc}", file=sys.stderr)
            continue

        print(f"  📦 {epub_path.name} ({epub_path.stat().st_size / 1024:.0f} KB)")

        print(f"  ✉  Sending to {cfg['kindle_email']} ... ", end="", flush=True)
        if send_epub(epub_path, cfg):
            print("sent ✓")
            successes += 1
        else:
            print("failed ✗")

    # 4. Summary
    print(f"\n✓ {successes}/{len(md_paths)} sent successfully.")
    if successes < len(md_paths):
        print(
            "  Check the errors above. Common fixes:\n"
            "  - Verify the sender is in Amazon's Approved Sender list\n"
            "  - For Gmail, use an App Password (not your account password)\n"
            "  - Check your Kindle email in Amazon → Content & Devices\n"
            "  - Amazon may send a verification email to first-time senders"
        )

    sys.exit(0 if successes == len(md_paths) else 1)


if __name__ == "__main__":
    main()
