"""Rich fields cross the server boundary independently of editor controls."""
import pytest

from core.bootstrap import create_app
from core.config import load_settings
from core.richtext import RichTextError, editor_html, image_ids, sanitize_html


FIRST = "21a2d8abf4194e3ba8ff7000072fdec2"
SECOND = "c174ccb0c9784164b3b40b04a87df9c1"
IMAGE = f'<img data-upload-id="{FIRST}" width="320" alt="A &amp; B" data-align="right">'


@pytest.fixture
def render(tmp_path):
    settings = load_settings(data_dir=tmp_path / "data")
    settings.values["features"].update(database=True, uploads=True)
    app = create_app(settings)
    return app.jinja_env.from_string("{{ value|richtext(image_url=url) }}{{ ordinary }}").render


def test_disabled_uploads_skip_image_lookup(tmp_path):
    app = create_app(load_settings(data_dir=tmp_path / "data"))
    template = app.jinja_env.from_string("{{ value|richtext(image_url=url) }}")
    assert template.render(value=IMAGE, url=lambda uid: pytest.fail("disabled")) == "A &amp; B"


def test_round_trip_and_local_images(render):
    body = ('<h2 data-align="center">Έλεγχος  A</h2><blockquote><p><strong>A <em>B</em></strong>'
            '<br><u>Motor</u> <s>old</s></p></blockquote><ol start="3"><li><ul><li>x</li></ul></li></ol>'
            '<table><tbody><tr><td><a href="/detail">Link</a></td></tr></tbody></table>')
    source = body + IMAGE + f'<img data-upload-id="{SECOND}">' + IMAGE
    clean = sanitize_html(source)
    assert type(clean) is str and clean == source
    assert editor_html(clean) == sanitize_html(clean) == clean
    assert image_ids(clean) == [FIRST, SECOND]
    assert render(value=source, url=None) == body + "A &amp; BA &amp; B"
    def unavailable(uid):
        raise OSError("private lookup failed")

    assert render(value=IMAGE, url=unavailable) == "A &amp; B"
    assert render(value=source, url=lambda uid: "//outside.test") == body + "A &amp; BA &amp; B"
    output = render(value=source, url=lambda uid: "/photo?a=1&b=2" if uid == FIRST else None)
    assert output.count('src="/photo?a=1&amp;b=2"') == 2 and SECOND not in output


def test_direct_input_and_legacy_records(render):
    raw = ('<font color="red"><b>α</b><i>β</i><strike>γ</strike></font><script>hidden</script>'
           '<p style="color:red" onclick="run()" data-align="other"><a href="mailto:x">text</a></p>'
           '<ol start="0"><li><a href="https://example.org">site</a></li></ol>')
    clean = sanitize_html(raw)
    assert clean == ('<strong>α</strong><em>β</em><s>γ</s><p><a>text</a></p>'
                     '<ol><li><a href="https://example.org">site</a></li></ol>')
    assert render(value=raw, url=None) == clean
    assert render(value=None, url=None) == sanitize_html("") == ""
    assert render(ordinary="<b>") == "&lt;b&gt;"
    for attrs in ('src="https://example.org/photo"', 'src="data:image/png;base64,abc"',
                  'data-upload-id="not-an-id"', f'data-upload-id="{FIRST}" src="/old"'):
        saved = "before"
        value = f'caption<img {attrs} alt="&lt;image&gt;">'
        with pytest.raises(RichTextError):
            saved = sanitize_html(value)
        assert saved == "before"
        assert editor_html(value) == render(value=value, url=None) == "caption&lt;image&gt;"


def test_limits_before_and_after_normalization(render):
    for allowed, excess in [
        ("π" * 131072, "π" * 131073),
        ("<blockquote>" * 32 + "</blockquote>" * 32, "<blockquote>" * 33),
        ("<br>" * 5000, "<br>" * 5001),
        ("&" * 52428, "&" * 52429),
    ]:
        assert sanitize_html(allowed)
        with pytest.raises(RichTextError):
            sanitize_html(excess)
        assert render(value=excess, url=None) == ""


def test_display_urls_have_a_separate_budget(render):
    body = "x" * (256 * 1024 - len(IMAGE))
    saved = sanitize_html(body + IMAGE)
    url = f"/items/1/report/images/{FIRST}"
    assert render(value=saved, url=lambda uid: url) == body + IMAGE.replace(
        f'data-upload-id="{FIRST}"', f'src="{url}"')
    assert render(value=saved, url=lambda uid: "/" + body) == body + "A &amp; B"
    assert render(value=saved + "x", url=lambda uid: url) == ""
    many = render(value=IMAGE * 65, url=lambda uid: "/" + "x" * 4095)
    assert many.count("<img ") == 64 and many.endswith("A &amp; B")
