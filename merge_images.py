"""
Script to download images from extracted_images.json and merge them into a single vertical image.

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


def merge_images_vertical(images: list[Image.Image]) -> Image.Image:
    """Merge multiple images vertically into a single image."""
    if not images:
        raise ValueError("No images to merge")

    # Calculate total dimensions
    # Min width as the bigger images are banners
    max_width = min(img.width for img in images)
    total_height = sum(img.height for img in images)

    # Create new image with combined height
    # Use RGB mode for JPG output, or RGBA if any image has transparency
    has_alpha = any(img.mode in ('RGBA', 'LA', 'PA') for img in images)
    mode = 'RGBA' if has_alpha else 'RGB'

    merged = Image.new(mode, (max_width, total_height),
                       (255, 255, 255, 255) if has_alpha else (255, 255, 255))

    # Paste each image
    y_offset = 0
    for img in images:
        # Convert to appropriate mode if needed
        if img.mode != mode:
            img = img.convert(mode)

        # Center horizontally if image is narrower than max width
        x_offset = (max_width - img.width) // 2
        merged.paste(img, (x_offset, y_offset))
        y_offset += img.height

    return merged


def download_and_merge(json_path: str | Path, output_path: str | Path, failed_dir: str | Path = None, workers: int = 1) -> bool:
    """
    Download images from JSON file and merge into a single image.

    Args:
        json_path: Path to JSON file containing image data
        output_path: Path to save the merged image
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
    print(f"Found {total} images to download and merge.")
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

    print(f"\nMerging {len(downloaded_images)} images...")
    merged = merge_images_vertical(downloaded_images)

    print(f"Merged image size: {merged.width}x{merged.height}")

    # Determine where to save based on failures
    has_failures = len(failures) > 0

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

    # Save as PNG (lossless)
    merged.save(final_output_path, "PNG", optimize=True)
    print(f"\nSaved to {final_output_path}")

    if has_failures:
        print(
            f"WARNING: {len(failures)}/{len(image_data)} images failed to download!")

    return not has_failures


def main():
    parser = argparse.ArgumentParser(
        description="Download images from JSON and merge into a single vertical image."
    )
    parser.add_argument(
        "json_path",
        help="Path to JSON file containing image data (default: extracted_images.json)"
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output path for merged image (default: based on input filename)"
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
        # Default: same name as JSON but with .png extension
        output_path = json_path.with_suffix(".png")

    download_and_merge(json_path, output_path, workers=args.workers)


if __name__ == "__main__":
    main()
