# HTML from users

Texts and addresses of links from users need nothing from this file. They are escaped, and an address with `javascript:` does nothing.

- **HTML that users wrote:** clean it first with a library made for that, and only then wrap it in `Safe`. With htmx 2, put it into an element with `hx_disable=True`, with htmx 4 `hx_ignore=True`, so that attributes such as `hx-get` in it do nothing.
- `Safe(...)` is not escaped, so nothing else from users may be in it, not even a part. The results of `markupsafe.Markup` and of `mark_safe` of Django are trusted as children in the same way.
- For `srcdoc` of an `iframe`, pass an element or a t-string with elements, not `to_html()`.
