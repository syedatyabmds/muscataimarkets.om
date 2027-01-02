"""The rules here must match the form pages in the website repository."""

from html.parser import HTMLParser
from pathlib import Path

import pytest

from samples import FORMS

WEBSITE = Path("/website")


class FormPage(HTMLParser):
    """Collects each field's choices, whether it is required, and its length limit."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.fields: dict[str, dict] = {}
        self.select = self.group_required = None
        self.in_option = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "fieldset":
            self.group_required = "data-required" in attrs
        elif tag in ("input", "textarea", "select"):
            field = self.fields.setdefault(attrs["name"], {"choices": [], "max_length": None})
            grouped = attrs.get("type") in ("checkbox", "radio")
            field["required"] = self.group_required if grouped else "required" in attrs
            if "maxlength" in attrs:
                field["max_length"] = int(attrs["maxlength"])
            if "value" in attrs:
                field["choices"].append(attrs["value"])
            self.select = attrs["name"] if tag == "select" else None
        elif tag == "option":
            self.in_option = "value" not in attrs

    def handle_endtag(self, tag):
        if tag == "option":
            self.in_option = False

    def handle_data(self, data):
        if self.in_option:
            self.fields[self.select]["choices"].append(data)


def rules(model) -> dict[str, dict]:
    schema = model.model_json_schema()
    found = {}
    for name, field in schema["properties"].items():
        kind = next((o for o in field.get("anyOf", []) if o.get("type") != "null"), field)
        found[name] = {
            "choices": kind.get("items", kind).get("enum", []),
            "max_length": kind.get("maxLength"),
            "required": name in schema["required"],
        }
    return found


@pytest.mark.parametrize("form", FORMS)
def test_rules_match_the_web_page(form):
    model, page, _ = FORMS[form]
    if not (WEBSITE / page).exists():
        pytest.skip("the website's form pages are not available")
    assert FormPage((WEBSITE / page).read_text(encoding="utf-8")).fields == rules(model)
