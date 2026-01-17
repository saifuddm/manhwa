---
name: Multi-Format Output Options
overview: Add multiple output format options to merge_images.py allowing the user to generate scaled PNGs, PDFs, or JPEGs - all configurable via command-line flags for easy experimentation.
todos:
  - id: add-args
    content: Add command-line arguments for --width, --pdf, --jpeg
    status: completed
  - id: resize-func
    content: Implement resize_image() function for width scaling
    status: completed
  - id: pdf-func
    content: Implement save_as_pdf() function for PDF output
    status: completed
  - id: save-logic
    content: Update save logic to handle all format options
    status: completed
  - id: requirements
    content: Update requirements.txt with reportlab dependency
    status: completed
---

# Multi-Format Output Options for iPhone Viewing

Add three output format options to [merge_images.py](merge_images.py) as command-line flags, allowing you to test which format works best on your iPhone.

## New Command-Line Options

| Flag | Description |

|------|-------------|

| `--width N` | Scale output to N pixels wide (e.g., `--width 1080` for iPhone-friendly width) |

| `--pdf` | Output as PDF instead of PNG (better iOS viewer support) |

| `--jpeg Q` | Output as JPEG with quality Q (1-100, e.g., `--jpeg 85`) |

## Implementation Changes

Modify `merge_images.py` to:

1. **Add new argument parsing** for `--width`, `--pdf`, and `--jpeg` flags

2. **Add `resize_image()` function** - Scale the merged image to a target width while maintaining aspect ratio

3. **Add `save_as_pdf()` function** - Convert the merged image to a PDF document using Pillow's PDF support

4. **Update save logic** - Apply the appropriate format based on flags provided

## Usage Examples

```bash
# Scaled width PNG (recommended starting point)
python merge_images.py data/chapter.json --width 1080

# PDF output
python merge_images.py data/chapter.json --pdf

# JPEG at 85% quality
python merge_images.py data/chapter.json --jpeg 85

# Combine: scaled + JPEG
python merge_images.py data/chapter.json --width 1080 --jpeg 85

# Combine: scaled + PDF
python merge_images.py data/chapter.json --width 1080 --pdf
```

## Dependencies

Add `reportlab` to [requirements.txt](requirements.txt) for better PDF generation (Pillow's built-in PDF support works but reportlab gives better results).