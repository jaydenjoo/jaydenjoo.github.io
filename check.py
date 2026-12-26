"""공개 전 검사: 파일 누락, 깨진 링크, 검색 차단, 개인정보."""
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

BASE = "https://jaydenjoo.github.io"
ROOT = pathlib.Path(__file__).resolve().parent
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|/Users/\w+|/Volumes/\w+|\bsk-[\w-]{10,}|chatsio", re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.links, self.canonical, self.noindex, self.title = [], [], None, False, ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        if tag == "a":
            self.links.append(a.get("href") or "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        if tag == "meta" and "noindex" in (a.get("content") or "").lower():
            self.noindex = True

    def handle_data(self, data):
        if self.tags and self.tags[-1] == "title":
            self.title += data


errors = []
pages = {p.name: p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("*.html"))}
# 구글 주인 확인 파일은 글이 아니므로 내용만 확인하고 글 검사에서 뺀다
for name in [n for n in pages if re.fullmatch(r"google[0-9a-f]{16}\.html", n)]:
    if pages.pop(name).strip() != f"google-site-verification: {name}":
        errors.append(f"{name}: 구글 확인 파일의 내용이 다름")
articles = set(pages) - {"index.html"}
if "index.html" not in pages or len(articles) != 6:
    errors.append(f"글 6편과 첫 화면이 있어야 함: {sorted(pages)}")

for name, text in pages.items():
    page = Page()
    page.feed(text)
    want = BASE + "/" + ("" if name == "index.html" else name)
    if page.canonical != want:
        errors.append(f"{name}: 대표 주소가 다름 {page.canonical}")
    if page.tags.count("h1") != 1 or not page.title.strip():
        errors.append(f"{name}: 제목이 없거나 여러 개")
    if page.noindex:
        errors.append(f"{name}: 검색 차단 표시가 있음")
    if PRIVATE.search(text):
        errors.append(f"{name}: 개인정보나 비밀값으로 보이는 글자가 있음")
    for link in page.links:
        if link.startswith("/"):
            if (link[1:] or "index.html") not in pages:
                errors.append(f"{name}: 깨진 링크 {link}")
        elif not link.startswith("https://"):
            errors.append(f"{name}: 허용하지 않은 링크 {link}")
    if name == "index.html" and {x[1:] for x in page.links if x != "/"} != articles:
        errors.append("첫 화면의 목록이 글과 다름")

urls = {x.text for x in ET.parse(ROOT / "sitemap.xml").iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
if urls != {BASE + "/"} | {f"{BASE}/{n}" for n in articles}:
    errors.append("sitemap.xml 이 글 목록과 다름")
robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
if re.search(r"^\s*Disallow:\s*\S", robots, re.M | re.I) or f"Sitemap: {BASE}/sitemap.xml" not in robots:
    errors.append("robots.txt 가 수집을 막거나 sitemap 주소가 없음")

print("\n".join("실패 " + x for x in errors) or f"통과: 글 {len(articles)}편")
sys.exit(bool(errors))
