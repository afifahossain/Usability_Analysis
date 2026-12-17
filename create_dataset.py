import csv
import os
import sys
import time
import requests

input_file = sys.argv[1]

api_key = os.environ.get("GAFFA_API_KEY", "").strip()
if not api_key:
    raise RuntimeError("GAFFA_API_KEY environment variable is missing or empty.")


BASE_DIR = "dataset"

DOM_DIR = BASE_DIR + "/dom"
IMG_DIR = BASE_DIR + "/images"
MATCHING = BASE_DIR + "/matching.csv"
FAILED = BASE_DIR + "/failed.txt"


with open(input_file, "r", encoding="utf-8") as f:
    urls = [
        line.strip()
        for line in f
        if line.strip() and not line.startswith("#")
    ]

os.makedirs(DOM_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)


done_ids = set()
if os.path.exists(MATCHING):
    with open(MATCHING, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            done_ids.add(row["id"])

for i, url in enumerate(urls, start=1):
    item_id = f"{i:04d}"
    print(f"[{i}/{len(urls)}] {url}")

    if item_id in done_ids:
        print("    Already done, skipping")
        continue

    try:
        payload = {
            "url": url,
            "async": False,
            "settings": {
                "record_request": False,
                "actions": [
                    {"type": "generate_simplified_dom"},
                    {"type": "capture_screenshot", "size": "fullscreen"},
                ],
            },
        }

        response = requests.post(
            "https://api.gaffa.dev/v1/browser/requests",
            json=payload,
            headers={"X-API-Key": os.environ["GAFFA_API_KEY"]},
            timeout=180,
        )
        response.raise_for_status()
        result = response.json()

       
        outputs = {a["type"]: a["output"] for a in result["data"]["actions"]}

     
        dom_response = requests.get(outputs["generate_simplified_dom"], timeout=60)
        dom_response.raise_for_status()

        img_response = requests.get(outputs["capture_screenshot"], timeout=60)
        img_response.raise_for_status()

        content_type = img_response.headers.get("Content-Type", "").split(";")[0]
        ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(content_type, "png")

        dom_name = f"{item_id}.txt"
        img_name = f"{item_id}.{ext}"

        with open(f"{DOM_DIR}/{dom_name}", "w", encoding="utf-8") as f:
            f.write(dom_response.text)

        with open(f"{IMG_DIR}/{img_name}", "wb") as f:
            f.write(img_response.content)

        
        write_header = not os.path.exists(MATCHING)
        with open(MATCHING, "a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow(["id", "url", "dom_file", "image_file"])
            writer.writerow([item_id, url, f"dom/{dom_name}", f"images/{img_name}"])

        print(f"    Saved {dom_name} and {img_name}")

    except Exception as e:
        print(f"    Failed: {e}")
        with open(FAILED, "a", encoding="utf-8") as f:
            f.write(f"{url}\t{e}\n")

    time.sleep(1)  

print("Done")