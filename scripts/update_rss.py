"""Publish new demos from the Frontend Tools & Widgets catalog."""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit

REPOSITORY = "https://monapdx.github.io/Frontend-Widgets/"
FEED_URL = "https://raw.githubusercontent.com/monapdx/Frontend-Widgets/main/feed.xml"
ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "feed.xml"
SEEN = ROOT / "scripts" / "rss-seen-urls.json"
def plain_text(markup):
    return " ".join(unescape(re.sub(r"<[^>]*>", "", markup)).split())


def entries(markup):
    for card in re.findall(r"<article\b[^>]*>(.*?)</article\s*>", markup, re.I | re.S):
        title = re.search(r"<h3\b[^>]*>(.*?)</h3\s*>", card, re.I | re.S)
        demo = re.search(r"""<a\b[^>]*\bhref\s*=\s*["']([^"']+)["'][^>]*>\s*Open Demo\s*</a\s*>""",
                         card, re.I)
        if not title or not demo:
            continue
        url = urljoin(REPOSITORY, unescape(demo[1]))
        if urlsplit(url).scheme not in {"http", "https"}:
            continue
        description = re.search(r"<p\b[^>]*>(.*?)</p\s*>", card, re.I | re.S)
        category = re.search(r"<code\b[^>]*>(.*?)</code\s*>", card, re.I | re.S)
        yield (plain_text(title[1]), url, plain_text(description[1]) if description else "",
               plain_text(category[1]) if category else "")


def initialize_feed():
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Frontend Tools & Widgets"
    ET.SubElement(channel, "link").text = REPOSITORY
    ET.SubElement(channel, "description").text = "New demos from Frontend Tools & Widgets."
    namespace = "http://www.w3.org/2005/Atom"
    ET.SubElement(channel, f"{{{namespace}}}link", {
        "href": FEED_URL, "rel": "self", "type": "application/rss+xml",
    })
    return ET.ElementTree(rss)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--initialize", action="store_true")
    args = parser.parse_args()

    current = list(entries((ROOT / "index.html").read_text(encoding="utf-8")))
    if not current:
        raise SystemExit("No list entries found in index.html.")

    namespace = "http://www.w3.org/2005/Atom"
    ET.register_namespace("atom", namespace)
    if args.initialize:
        if FEED.exists() or SEEN.exists():
            raise SystemExit("Feed or URL history already exists.")
        seen = {url for _, url, _, _ in current}
        tree = initialize_feed()
    else:
        seen = set(json.loads(SEEN.read_text(encoding="utf-8")))
        tree = ET.parse(FEED)
        channel = tree.getroot().find("channel")
        published = format_datetime(datetime.now(timezone.utc), usegmt=True)
        new_items = []
        for title, url, description, category in current:
            if url in seen:
                continue
            seen.add(url)
            item = ET.Element("item")
            ET.SubElement(item, "title").text = title
            ET.SubElement(item, "link").text = url
            ET.SubElement(item, "guid", isPermaLink="true").text = url
            ET.SubElement(item, "description").text = description
            if category:
                ET.SubElement(item, "category").text = category
            ET.SubElement(item, "pubDate").text = published
            new_items.append(item)
        if not new_items:
            return
        first_item = next((i for i, element in enumerate(channel) if element.tag == "item"), len(channel))
        channel[first_item:first_item] = new_items

    ET.indent(tree, space="  ")
    FEED.write_bytes(ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True) + b"\n")
    SEEN.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
