"""Download only TACO images containing classes used by PlastiScan AI."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from prepare_dataset import map_class_name


def download_one(item):
    image, root = item
    rel_path = Path(image["file_name"])
    target = root / rel_path
    if target.exists() and target.stat().st_size > 0:
        return True, None
    target.parent.mkdir(parents=True, exist_ok=True)
    urls = [image.get("flickr_640_url"), image.get("flickr_url")]
    error = None
    for url in filter(None, urls):
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            temp = target.with_suffix(target.suffix + ".part")
            temp.write_bytes(response.content)
            temp.replace(target)
            return True, None
        except Exception as exc:
            error = str(exc)
    return False, f"{rel_path}: {error}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--taco-dir", type=Path, default=Path("raw_data/TACO/data"))
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()

    annotations_path = args.taco_dir / "annotations.json"
    data = json.loads(annotations_path.read_text(encoding="utf-8"))
    mapped_categories = {
        category["id"]
        for category in data["categories"]
        if map_class_name(category["name"]) is not None
    }
    positive_ids = {
        ann["image_id"]
        for ann in data["annotations"]
        if ann["category_id"] in mapped_categories
    }
    items = [
        (image, args.taco_dir)
        for image in data["images"]
        if image["id"] in positive_ids
    ]
    print(f"Downloading {len(items)} TACO images with mapped plastic classes...")
    failures = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(download_one, item) for item in items]
        for index, future in enumerate(as_completed(futures), start=1):
            ok, error = future.result()
            if not ok:
                failures.append(error)
            if index % 50 == 0 or index == len(items):
                print(f"Completed {index}/{len(items)}; failures={len(failures)}")
    for failure in failures[:20]:
        print(f"WARNING: {failure}")
    if failures:
        print(f"Finished with {len(failures)} failed downloads; rerun to retry them.")
    else:
        print("All mapped TACO images are ready.")


if __name__ == "__main__":
    main()
