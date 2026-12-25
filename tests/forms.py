"""Read the data that a browser submits when nobody changes a form."""

from html.parser import HTMLParser


class _FormReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.data: dict[str, str] = {}
        self.name: str | None = None  # of the open select or textarea
        self.options: list[tuple[str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if tag in ("select", "textarea"):
            self.name, self.options = values["name"], []
            if tag == "textarea":
                self.data[self.name] = ""
        elif tag == "option":
            self.options.append((values["value"], "selected" in values))
        elif tag == "input" and "name" in values:
            if values.get("type") != "checkbox":
                self.data[values["name"]] = values.get("value", "")
            elif "checked" in values:
                self.data[values["name"]] = values.get("value", "on")

    def handle_data(self, data: str) -> None:
        if self.name in self.data:
            self.data[self.name] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "select" and self.name and self.options:
            selected = [value for value, is_selected in self.options if is_selected]
            self.data[self.name] = selected[-1] if selected else self.options[0][0]
        if tag in ("select", "textarea"):
            self.name = None


def submitted_data(html: str) -> dict[str, str]:
    reader = _FormReader()
    reader.feed(html)
    reader.close()
    return reader.data
