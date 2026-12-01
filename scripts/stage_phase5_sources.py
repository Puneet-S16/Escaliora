"""Download candidate official artifacts for human review in a new staging directory."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html

MANIFEST = Path(__file__).resolve().parents[1] / "backend/app/phase5-sources.json"
HOSTS = {"consumeraffairs.gov.in", "consumerhelpline.gov.in", "e-jagriti.gov.in"}
LIMIT = 24 * 1024 * 1024


def official(url):
    address = urlsplit(url)
    if address.scheme != "https" or address.netloc not in HOSTS:
        raise ValueError("Expected an allowlisted official HTTPS destination")


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        official(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def stage(entry, directory):
    url = entry["url"]
    try:
        official(url)
        request = Request(url, headers={"User-Agent": "ESCALIORA official source review/1"})
        with build_opener(OfficialRedirect()).open(request, timeout=15) as response:
            data = response.read(LIMIT + 1)
            final = response.geturl()
        if len(data) > LIMIT:
            raise ValueError("Artifact exceeds size limit")
        suffix = ".pdf" if urlsplit(url).path.endswith(".pdf") else ".html"
        if suffix == ".pdf" and not (data.startswith(b"%PDF-") and b"%%EOF" in data[-2048:]):
            raise ValueError("Expected a complete PDF")
        if suffix == ".html":
            content = html.fromstring(data).text_content().lower()
            if "register via" not in content or "national consumer helpline" not in content:
                raise ValueError("Expected NCH registration guidance")
        digest = hashlib.sha256(data).hexdigest()
        filename = digest + suffix
        (directory / filename).write_bytes(data)
        return {
            **entry,
            "final_url": final,
            "sha256": digest,
            "file": filename,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "status": "pending_review",
        }
    except HTTPError as error:
        reason = f"HTTP {error.code}"
    except (URLError, OSError, ValueError) as error:
        reason = str(error)
    return {**entry, "status": "unavailable", "error": reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".evaluation/phase5"))
    root = parser.parse_args().root
    directory = root / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True, exist_ok=False)
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda entry: stage(entry, directory), entries))
    report = directory / "source-review.json"
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    ready = sum(item["status"] == "pending_review" for item in results)
    print(f"{ready}/{len(results)} staged for review: {report}")
    return int(ready != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
