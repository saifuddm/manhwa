"""
Script to extract image URLs from AsuraScans/AsuraComic chapter pages.
Extracts {"order": N, "url": "..."} objects from embedded Next.js data.

Usage:
    python extract_images.py <url>
    
Example:
    python extract_images.py "https://asuracomic.net/series/murim-login-3236662a/chapter/1"
"""

import re
import json
import argparse
import requests
from pathlib import Path
from bs4 import BeautifulSoup

from merge_images import download_and_merge


def fetch_page(url: str) -> str:
    """Fetch HTML content from the given URL."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.text


def extract_all_webp_urls(html: str) -> list[str]:
    """
    Simple extraction: find all .webp URLs in the HTML.
    """
    # Pattern to match any URL ending in .webp
    pattern = r'https?://[^\s"\'<>]+\.webp'

    matches = re.findall(pattern, html)

    # Remove duplicates while preserving order
    seen = set()
    unique_urls = []
    for url in matches:
        # Clean up escaped characters
        url = url.replace('\\/', '/')
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)

    return unique_urls


def extract_image_data(html: str) -> list[dict]:
    """
    Extract image objects with 'order' and 'url' fields from the HTML.
    These are embedded in Next.js script tags as JSON objects.
    """
    # The data contains escaped quotes like \" so we need to handle that
    # Pattern: "order":N,"url":"https://...webp"
    # In the HTML it appears as: \"order\":1,\"url\":\"https://...webp\"

    # Try both escaped and unescaped patterns
    patterns = [
        # escaped quotes
        r'\\"order\\":(\d+),\\"url\\":\\"(https?://[^"\\]+\.webp)\\"',
        r'"order":(\d+),"url":"(https?://[^"]+\.webp)"',  # normal quotes
    ]

    all_matches = []
    for pattern in patterns:
        matches = re.findall(pattern, html)
        all_matches.extend(matches)

    # Convert to list of dicts and sort by order
    images = [{"order": int(order), "url": url} for order, url in all_matches]

    # Remove duplicates based on order
    seen_orders = set()
    unique_images = []
    for img in images:
        if img["order"] not in seen_orders:
            seen_orders.add(img["order"])
            unique_images.append(img)

    unique_images.sort(key=lambda x: x["order"])

    return unique_images


def extract_page_title(html: str) -> str:
    """
    Extract page title from meta description tag.
    Expected format: "Murim Login Chapter 1 - Asura Scans"
    Returns: "Murim Login Chapter 1"
    """
    soup = BeautifulSoup(html, "html.parser")

    # Try meta description first
    meta_desc = soup.find("meta", {"name": "description"})
    if meta_desc and meta_desc.get("content"):
        title = meta_desc["content"]
        # Remove " - Asura Scans" suffix if present
        if " - Asura" in title:
            title = title.split(" - Asura")[0]
        return title.strip()

    # Fallback to <title> tag
    title_tag = soup.find("title")
    if title_tag and title_tag.string:
        title = title_tag.string
        if " - Asura" in title:
            title = title.split(" - Asura")[0]
        return title.strip()

    return "unknown_chapter"


def sanitize_filename(name: str) -> str:
    """Remove or replace characters that are invalid in filenames."""
    # Replace invalid characters with underscore
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')
    return name.strip()


def get_chapter_number(url: str) -> int | None:
    """Extract chapter number from URL."""
    # Pattern: /chapter/N or /chapter/N/
    match = re.search(r'/chapter/(\d+)(?:/|$)', url)
    if match:
        return int(match.group(1))
    return None


def build_chapter_url(base_url: str, chapter_num: int) -> str:
    """Build URL for a specific chapter number."""
    # Replace /chapter/N with /chapter/{chapter_num}
    return re.sub(r'/chapter/\d+', f'/chapter/{chapter_num}', base_url)


def process_chapter(url: str, data_dir: Path, processed_dir: Path, skip_merge: bool, workers: int = 1) -> tuple[bool, Path | None]:
    """
    Process a single chapter URL.

    Args:
        url: URL of the chapter page
        data_dir: Directory to save JSON data
        processed_dir: Directory to save merged images
        skip_merge: If True, skip merging images
        workers: Number of parallel download workers

    Returns:
        Tuple of (success, json_path)
        - success: True if all images downloaded successfully
        - json_path: Path to the saved JSON file (for retry purposes)
    """
    print(f"\nFetching: {url}")
    print("-" * 50)

    try:
        html = fetch_page(url)

        # Extract page title for filename
        page_title = extract_page_title(html)
        safe_title = sanitize_filename(page_title)
        print(f"Page title: {page_title}")

        # Extract structured image data
        print("\n=== Extracting image data ===\n")
        images = extract_image_data(html)

        if not images:
            print("No structured image data found (order + url pattern).")
            return False, None

        print(f"Found {len(images)} images")

        # Save JSON to data folder
        json_path = data_dir / f"{safe_title}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(images, f, indent=2)
        print(f"Saved to {json_path}")

        # Merge images unless skipped
        if not skip_merge:
            print("\n=== Merging images ===\n")
            output_path = processed_dir / f"{safe_title}.pdf"
            merge_success = download_and_merge(
                json_path, output_path, workers=workers)
            return merge_success, json_path

        return True, json_path

    except requests.exceptions.RequestException as e:
        print(f"Error fetching page: {e}")
        return False, None
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return False, None


def main():
    parser = argparse.ArgumentParser(
        description="Extract images from AsuraScans/AsuraComic chapter pages and merge into a single image."
    )
    parser.add_argument(
        "url", help="URL of the chapter page to extract images from")
    parser.add_argument("--skip-merge", action="store_true",
                        help="Skip merging images (only extract JSON)")
    parser.add_argument("-n", "--next", type=int, default=0, metavar="N",
                        help="Also download the next N chapters after the specified one")
    parser.add_argument("-w", "--workers", type=int, default=1, metavar="N",
                        help="Number of parallel download workers (default: 1)")
    args = parser.parse_args()

    url = args.url

    # Create output directories
    data_dir = Path("data")
    processed_dir = Path("processed")
    data_dir.mkdir(exist_ok=True)
    processed_dir.mkdir(exist_ok=True)

    # Get starting chapter number
    start_chapter = get_chapter_number(url)

    if args.next > 0 and start_chapter is None:
        print("Error: Could not extract chapter number from URL.")
        print("URL should contain /chapter/N pattern (e.g., /chapter/1)")
        return

    # Build list of chapters to process
    if args.next > 0:
        total_chapters = 1 + args.next
        chapters_to_process = [
            build_chapter_url(url, start_chapter + i)
            for i in range(total_chapters)
        ]
        print(
            f"Will download {total_chapters} chapters: {start_chapter} to {start_chapter + args.next}")
        print("=" * 60)
    else:
        chapters_to_process = [url]

    # Process each chapter
    successful = 0
    failed_chapters = []  # List of (chapter_url, json_path) for retry

    for chapter_url in chapters_to_process:
        success, json_path = process_chapter(
            chapter_url, data_dir, processed_dir, args.skip_merge, args.workers)
        if success:
            successful += 1
        else:
            failed_chapters.append((chapter_url, json_path))

        if len(chapters_to_process) > 1:
            print("\n" + "=" * 60)

    # Summary
    total = len(chapters_to_process)
    print(f"\n=== Summary ===")
    print(f"Successful: {successful}/{total}")
    if failed_chapters:
        print(f"Failed: {len(failed_chapters)}/{total}")

    # Retry loop for failed chapters
    while failed_chapters and not args.skip_merge:
        print(f"\n{len(failed_chapters)} chapter(s) had download failures.")
        try:
            response = input(
                "Do you want to retry failed chapters? [Y/n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nSkipping retry.")
            break

        if response in ('n', 'no'):
            break

        # Retry failed chapters
        still_failed = []
        retry_success = 0

        for chapter_url, json_path in failed_chapters:
            if json_path and json_path.exists():
                # JSON exists, just retry the merge
                print(f"\n=== Retrying: {json_path.stem} ===\n")
                output_path = processed_dir / f"{json_path.stem}.pdf"
                if download_and_merge(json_path, output_path, workers=args.workers):
                    retry_success += 1
                    successful += 1
                else:
                    still_failed.append((chapter_url, json_path))
            else:
                # Need to re-extract
                print(f"\n=== Retrying: {chapter_url} ===")
                success, json_path = process_chapter(
                    chapter_url, data_dir, processed_dir, args.skip_merge, args.workers)
                if success:
                    retry_success += 1
                    successful += 1
                else:
                    still_failed.append((chapter_url, json_path))

            print("=" * 60)

        failed_chapters = still_failed
        print(f"\n=== Retry Summary ===")
        print(f"Retry successful: {retry_success}")
        if still_failed:
            print(f"Still failed: {len(still_failed)}")

    # Final summary
    if len(chapters_to_process) > 1 or failed_chapters:
        print(f"\n=== Final Summary ===")
        print(f"Total successful: {successful}/{total}")
        if failed_chapters:
            print(f"Total failed: {len(failed_chapters)}/{total}")


if __name__ == "__main__":
    main()
