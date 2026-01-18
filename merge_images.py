"""
Script to download images from extracted_images.json and create a multi-page PDF.

Can be used standalone or imported by extract_images.py.
"""

import json
import argparse
import requests
from pathlib import Path
from io import BytesIO
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def load_image_data(json_path: str | Path) -> list[dict]:
    """Load image data from JSON file."""
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def download_image(url: str, headers: dict = None) -> tuple[Image.Image | None, dict]:
    """
    Download an image from URL and return as PIL Image.

    Returns:
        Tuple of (Image or None, failure_info dict)
        failure_info contains request/response details if failed, empty dict if success
    """
    if headers is None:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
            "Referer": "https://asuracomic.net/",
        }

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        return Image.open(BytesIO(response.content)), {}
    except Exception as e:
        failure_info = {
            "url": url,
            "request_headers": headers,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }
        # Try to capture response info if available
        try:
            failure_info["response_status"] = response.status_code
            failure_info["response_headers"] = dict(response.headers)
            # First 1000 chars
            failure_info["response_body"] = response.text[:1000]
        except:
            pass
        return None, failure_info


def prepare_image_for_pdf(img: Image.Image) -> Image.Image:
    """Convert image to RGB mode suitable for PDF."""
    if img.mode == 'RGBA':
        # Create white background
        background = Image.new('RGB', img.size, (255, 255, 255))
        # Use alpha channel as mask
        background.paste(img, mask=img.split()[3])
        return background
    elif img.mode != 'RGB':
        return img.convert('RGB')
    return img


def save_images_as_pdf(images: list[Image.Image], output_path: Path) -> None:
    """
    Save a list of images as a multi-page PDF document.

    Images are placed sequentially on pages. When an image doesn't fit
    on the remaining page space, a new page is started. Images taller
    than a page are split across multiple pages.

    Uses 16:9 aspect ratio pages (good for phone viewing).

    Args:
        images: List of PIL Images to save
        output_path: Path to save the PDF
    """
    if not images:
        raise ValueError("No images to save")

    # Calculate page dimensions
    # Use min width (bigger images are usually banners)
    page_width = min(img.width for img in images)
    page_height = int(page_width * 16 / 9)  # 16:9 aspect ratio

    print(f"Creating PDF with page size {page_width}x{page_height}...")

    c = canvas.Canvas(str(output_path), pagesize=(page_width, page_height))

    # Track position on current page (from top, so 0 = top of page)
    y_used = 0
    page_num = 1

    for img in images:
        img = prepare_image_for_pdf(img)

        # Scale image to fit page width if needed
        if img.width != page_width:
            scale = page_width / img.width
            new_height = int(img.height * scale)
            img = img.resize((page_width, new_height),
                             Image.Resampling.LANCZOS)

        img_height = img.height
        img_offset = 0  # How much of this image we've drawn

        while img_offset < img_height:
            remaining_page_space = page_height - y_used
            remaining_img_height = img_height - img_offset

            # If no space left on page, start a new one
            if remaining_page_space <= 0:
                c.showPage()
                page_num += 1
                y_used = 0
                remaining_page_space = page_height

            # Calculate how much of the image to draw on this page
            draw_height = min(remaining_page_space, remaining_img_height)

            # Crop the portion of the image to draw
            if draw_height < remaining_img_height:
                # Need to crop - take from current offset
                crop_box = (0, img_offset, page_width,
                            img_offset + draw_height)
                img_chunk = img.crop(crop_box)
            else:
                # Draw remaining portion
                if img_offset > 0:
                    crop_box = (0, img_offset, page_width, img_height)
                    img_chunk = img.crop(crop_box)
                else:
                    img_chunk = img

            # Convert to ImageReader
            img_buffer = BytesIO()
            img_chunk.save(img_buffer, format='JPEG',
                           quality=85, optimize=True)
            img_buffer.seek(0)
            img_reader = ImageReader(img_buffer)

            # PDF coordinates start from bottom, so calculate y position
            # We want to draw at (page_height - y_used - draw_height) from bottom
            pdf_y = page_height - y_used - draw_height

            c.drawImage(
                img_reader,
                0, pdf_y,
                width=page_width,
                height=draw_height
            )

            y_used += draw_height
            img_offset += draw_height

    c.save()
    print(f"Created {page_num} page PDF.")


def download_and_merge(json_path: str | Path, output_path: str | Path, failed_dir: str | Path = None, workers: int = 1) -> bool:
    """
    Download images from JSON file and save as a multi-page PDF.

    Args:
        json_path: Path to JSON file containing image data
        output_path: Path to save the PDF
        failed_dir: Directory to save failed downloads (default: "failed" next to output)
        workers: Number of parallel download workers (default: 1)

    Returns:
        True if all images downloaded successfully, False if any failed
    """
    json_path = Path(json_path)
    output_path = Path(output_path)

    if failed_dir is None:
        failed_dir = output_path.parent.parent / "failed"
    else:
        failed_dir = Path(failed_dir)

    print(f"Loading image data from {json_path}...")
    image_data = load_image_data(json_path)

    # Sort by order just to be safe
    image_data.sort(key=lambda x: x["order"])

    total = len(image_data)
    print(f"Found {total} images to download.")
    if workers > 1:
        print(f"Using {workers} parallel workers.\n")
    else:
        print()

    # Download all images
    # Use dict to maintain order: {order: (image, failure_info)}
    results = {}
    failures = []

    if workers == 1:
        # Sequential download
        for item in image_data:
            order = item["order"]
            url = item["url"]

            print(f"  Downloading image {order}/{total}...", end=" ")
            img, failure_info = download_image(url)

            if img is not None:
                results[order] = img
                print(f"OK ({img.width}x{img.height})")
            else:
                failure_info["order"] = order
                failures.append(failure_info)
                print(f"FAILED: {failure_info.get('error', 'Unknown error')}")
    else:
        # Parallel download
        def download_task(item):
            order = item["order"]
            url = item["url"]
            img, failure_info = download_image(url)
            return order, img, failure_info

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(
                download_task, item): item for item in image_data}
            completed = 0

            for future in as_completed(futures):
                completed += 1
                order, img, failure_info = future.result()

                if img is not None:
                    results[order] = img
                    print(
                        f"  [{completed}/{total}] Image {order}: OK ({img.width}x{img.height})")
                else:
                    failure_info["order"] = order
                    failures.append(failure_info)
                    print(
                        f"  [{completed}/{total}] Image {order}: FAILED - {failure_info.get('error', 'Unknown error')}")

    # Build ordered list of images
    downloaded_images = [results[item["order"]]
                         for item in image_data if item["order"] in results]

    if not downloaded_images:
        print("\nNo images were downloaded successfully!")
        return False

    # Determine where to save based on failures
    has_failures = len(failures) > 0

    # Always output as PDF
    output_path = output_path.with_suffix(".pdf")

    if has_failures:
        # Save to failed directory
        failed_dir.mkdir(parents=True, exist_ok=True)
        final_output_path = failed_dir / output_path.name

        # Save failure report
        report_path = failed_dir / f"{output_path.stem}_failures.json"
        failure_report = {
            "timestamp": datetime.now().isoformat(),
            "total_images": len(image_data),
            "successful": len(downloaded_images),
            "failed": len(failures),
            "failures": failures
        }
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(failure_report, f, indent=2)
        print(f"\nFailure report saved to {report_path}")
    else:
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_output_path = output_path

    # Save directly to PDF
    print(f"\nSaving {len(downloaded_images)} images to PDF...")
    save_images_as_pdf(downloaded_images, final_output_path)

    print(f"\nSaved to {final_output_path}")

    if has_failures:
        print(
            f"WARNING: {len(failures)}/{len(image_data)} images failed to download!")

    return not has_failures


def main():
    parser = argparse.ArgumentParser(
        description="Download images from JSON and save as a multi-page PDF."
    )
    parser.add_argument(
        "json_path",
        help="Path to JSON file containing image data"
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output path for PDF (default: based on input filename)"
    )
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=1,
        metavar="N",
        help="Number of parallel download workers (default: 1)"
    )
    args = parser.parse_args()

    json_path = Path(args.json_path)

    if args.output:
        output_path = Path(args.output)
    else:
        # Default: same name as JSON but with .pdf extension
        output_path = json_path.with_suffix(".pdf")

    download_and_merge(json_path, output_path, workers=args.workers)


if __name__ == "__main__":
    main()
