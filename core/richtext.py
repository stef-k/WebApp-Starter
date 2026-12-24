"""One fixed HTML policy for explicit rich fields, independent of the editor."""
from html import escape
from html.parser import HTMLParser
import logging
import re
from urllib.parse import urlsplit

from jinja2 import Undefined
from markupsafe import Markup


class RichTextError(ValueError):
    """The submitted fragment cannot be saved as rich text."""


_BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6"}
_ALIASES = {"b": "strong", "i": "em", "strike": "s", "del": "s"}
_TAGS = _BLOCKS | set(_ALIASES) | set(
    "br strong em u s ol ul li blockquote a table thead tbody tfoot tr th td img".split()
)
_ATTRIBUTES = {tag: {"data-align"} for tag in _BLOCKS}
_ATTRIBUTES.update(a={"href"}, ol={"start"}, img={"data-upload-id", "alt", "width", "data-align", "src", "srcset"})
_VOID = set("area base br col embed hr img input link meta param source track wbr".split())
_IMAGE_ID = re.compile("[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}")
_ALIGN = {"left", "center", "right"}
_MAX_BYTES = 256 * 1024


def _image_id(attrs):
    value = attrs.get("data-upload-id") or ""
    if "src" not in attrs and "srcset" not in attrs and _IMAGE_ID.fullmatch(value):
        return value
    return None


def _check_size(value):
    if not isinstance(value, str) or len(value.encode("utf-8", errors="surrogatepass")) > _MAX_BYTES:
        raise RichTextError("Use at most 256 KiB of UTF-8 rich text.")


class _Limits(HTMLParser):
    """Bound the submitted markup and the tree repaired by the HTML5 sanitizer."""

    def __init__(self, submitting):
        super().__init__()
        self.submitting = submitting
        self.stack = []
        self.count = 0

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if self.count > 5000 or len(self.stack) >= 32:
            raise RichTextError("Reduce formatting to 5,000 elements and 32 nesting levels.")
        if tag not in _VOID:
            self.stack.append(tag)
        if self.submitting and tag == "img" and not _image_id(dict(attrs)):
            raise RichTextError("Remove unsupported images and use a local upload reference.")

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass


def _local(url):
    return (isinstance(url, str) and url.startswith("/") and not url.startswith("//")
            and not re.search(r"[\\\s\x00-\x1f\x7f]", url))


def _link(url):
    if _local(url):
        return True
    if re.search(r"[\\\s\x00-\x1f\x7f]", url):
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        return False


def _attributes(tag, attrs):
    if tag == "a" and _link(attrs.get("href", "")):
        return {"href": attrs["href"]}
    if tag == "ol" and re.fullmatch("[1-9][0-9]*", attrs.get("start", "")):
        return {"start": attrs["start"]}
    if tag in _BLOCKS and attrs.get("data-align") in _ALIGN | {"justify"}:
        return {"data-align": attrs["data-align"]}
    return {}


def _tag(tag, attrs):
    fields = "".join(f' {name}="{escape(value)}"' for name, value in attrs.items())
    return f"<{tag}{fields}>"


class _Fragment(_Limits):
    """Project only sanitizer output onto the shared storage and display vocabulary."""

    def __init__(self, submitting, display):
        super().__init__(submitting)
        self.display = display
        self.images = {}
        self.ids = {}
        self.output = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        values = dict(attrs)
        if tag == "img":
            self.output.append(self.image(values))
        else:
            self.output.append(_tag(_ALIASES.get(tag, tag), _attributes(tag, values)))

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        self.output.append(f"</{_ALIASES.get(tag, tag)}>")

    def handle_data(self, data):
        self.output.append(escape(data, quote=False))

    def image(self, attrs):
        uid = _image_id(attrs)
        alt = escape(attrs.get("alt", ""))
        if not uid:
            return alt
        self.ids[uid] = None
        fields = {"data-upload-id": uid}
        width = attrs.get("width", "")
        if re.fullmatch("[1-9][0-9]{0,3}", width) and int(width) <= 4096:
            fields["width"] = width
        for key in ("alt", "data-align"):
            if key in attrs and (key == "alt" or attrs[key] in _ALIGN):
                fields[key] = attrs[key]
        if self.display:
            self.images[len(self.output)] = fields
        return _tag("img", fields)

    def render_images(self, image_url):
        # Resolve only after checking the stored markup. Bound extra URL bytes
        # separately so later images can fall back without losing the report.
        remaining = _MAX_BYTES
        for index, fields in self.images.items():
            uid = fields["data-upload-id"]
            self.output[index] = escape(fields.get("alt", ""))
            try:
                url = image_url(uid) if image_url else None
                if not isinstance(url, str) or len(url) > 4096 or not _local(url):
                    continue
                size = len(escape(url).encode("utf-8"))
            except Exception:
                logging.getLogger(__name__).warning("Could not resolve a rich text image")
                continue
            if size <= remaining:
                remaining -= size
                del fields["data-upload-id"]
                self.output[index] = _tag("img", {"src": url, **fields})


def _clean(value, *, submitting=False, display=False, image_url=None):
    import nh3

    _check_size(value)
    limits = _Limits(submitting)
    fragment = _Fragment(submitting, display)
    try:
        limits.feed(value)
        limits.close()
        cleaned = nh3.clean(value, tags=_TAGS, attributes=_ATTRIBUTES, link_rel=None,
                            clean_content_tags={"script", "style", "iframe", "object", "svg", "math", "template"},
                            url_schemes={"http", "https", "data"})
        fragment.feed(cleaned)
        fragment.close()
    except (AssertionError, UnicodeError) as exc:
        raise RichTextError("Use valid Unicode and HTML formatting.") from exc
    result = "".join(fragment.output)
    _check_size(result)
    if fragment.images:
        fragment.render_images(image_url)
        result = "".join(fragment.output)
    return result, list(fragment.ids)


def sanitize_html(value: str) -> str:
    """Validate a submission before writing it. Image IDs still require app authorization."""
    return _clean(value, submitting=True)[0]


def editor_html(value: str | None) -> str:
    """Clean stored HTML for an autoescaped textarea, suppressing unsupported images."""
    return _clean("" if value is None else value)[0]


def image_ids(clean_html: str) -> list[str]:
    """Return unique referenced upload IDs in first appearance order."""
    return _clean(clean_html, submitting=True)[1]


def richtext(value, *, image_url=None) -> Markup:
    """Jinja body filter. Only the app can resolve authorized local image URLs."""
    if value is None or isinstance(value, Undefined):
        return Markup()
    try:
        return Markup(_clean(value, display=True, image_url=image_url)[0])
    except RichTextError:
        return Markup()
