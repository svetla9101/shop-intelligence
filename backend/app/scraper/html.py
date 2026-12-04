from typing import Optional

from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node


def parse_html(html: str) -> HTMLParser:
    return HTMLParser(html)


def extract_text(node: Optional[Node]) -> Optional[str]:
    if node is None:
        return None
    text = node.text(strip=True)
    return text if text else None


def extract_attr(node: Optional[Node], attr: str) -> Optional[str]:
    if node is None:
        return None
    value = node.attributes.get(attr)
    return value if value else None


def make_absolute_url(base_url: str, url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    if url.startswith("http://") or url.startswith("https://"):
        return url
    from urllib.parse import urljoin

    return urljoin(base_url, url)
