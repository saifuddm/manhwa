# Manhwa Image Extractor

Extract and merge chapter images from AsuraScans into multi-page PDFs optimized for phone reading.

## Getting Started

### 1. Create a Virtual Environment

```bash
python -m venv venv
```

### 2. Activate the Virtual Environment

**Windows:**
```bash
venv\Scripts\activate
```

**macOS/Linux:**
```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## Usage

### Extract & Merge (Primary Script)

Download a single chapter:
```bash
python extract_images.py "https://asuracomic.net/series/murim-login-3236662a/chapter/1"
```

Download multiple consecutive chapters:
```bash
python extract_images.py "https://asuracomic.net/series/murim-login-3236662a/chapter/1" -n 10
```

Speed up downloads with parallel workers:
```bash
python extract_images.py "https://asuracomic.net/series/murim-login-3236662a/chapter/1" -w 4
```

Extract JSON only (skip merging):
```bash
python extract_images.py "https://asuracomic.net/series/murim-login-3236662a/chapter/1" --skip-merge
```

#### Options

| Flag                | Description                                               |
| ------------------- | --------------------------------------------------------- |
| `-n N, --next N`    | Download the next N chapters after the specified one      |
| `-w N, --workers N` | Number of parallel download workers (default: 1)          |
| `--skip-merge`      | Only extract image URLs to JSON, skip downloading/merging |

### Merge to PDF (Standalone)

If you already have extracted JSON data:

```bash
python merge_images.py data/chapter.json
```

Specify output path:
```bash
python merge_images.py data/chapter.json -o output/chapter.pdf
```

#### Options

| Flag                | Description                                      |
| ------------------- | ------------------------------------------------ |
| `-o, --output PATH` | Output path for merged PDF                       |
| `-w N, --workers N` | Number of parallel download workers (default: 1) |

## Output Structure

```
manhwa/
├── data/           # Extracted JSON files with image URLs
├── processed/      # Successfully merged chapter PDFs
└── failed/         # Partial merges + failure reports (if downloads failed)
```

## Retry Failed Downloads

If some images fail to download, the script will prompt you to retry. Failed chapters are saved to the `failed/` directory with a `_failures.json` report containing details about what went wrong.

## ⚠️ Disclaimer

This project is provided for **educational and personal use only**.

- **No affiliation**: This tool is not affiliated with, endorsed by, or associated with AsuraScans or any content providers.
- **User responsibility**: Users are solely responsible for ensuring their use of this tool complies with all applicable laws, regulations, and the terms of service of any websites they interact with.
- **No content hosted**: This tool does not host, store, or distribute any copyrighted content. It merely automates the downloading of publicly accessible web pages.
- **Respect content creators**: Please support the original creators and publishers of manhwa/webtoons through official channels when possible.
- **No warranty**: This software is provided "as is" without warranty of any kind. The author(s) shall not be held liable for any damages or legal issues arising from the use or misuse of this tool.

By using this tool, you acknowledge that you have read and understood this disclaimer and agree to use the software responsibly and in accordance with all applicable laws.