# Send the styles only once

`Head` contains the styles of all imported components. With one line, pages link to them, and browsers load them once. A `LudicApp` and `add_ludic(app)` in FastAPI do it without the line, and a middleware with a login does not stop the styles there.

- **Starlette:** `app.add_middleware(LinkedStyles)`, from `ludic.web`. Add it after a login and before `GZipMiddleware`, because what is added later runs first. If the app is mounted in another one, add it to that one.
- **Django:** `"ludic.contrib.django.LinkedStyles"` in `MIDDLEWARE`, before your own login and after `GZipMiddleware`.

What to know:

- The styles are under `/_ludic/styles/`. A proxy must let this path through. They are compressed also without `GZipMiddleware`, which the pages still need.
- A strict `Content-Security-Policy` is `style-src 'self'; style-src-attr 'unsafe-inline'; script-src 'self'`. Without the second part, `BarChart` and values such as `Grid(columns=3)` do nothing. A `dark_theme` needs the third.
- Create themes and import components at the start, not in a handler. What another process might not have stays in the page, and that needs `'unsafe-inline'` for styles.
- Only a page returned from a handler links, in Django one in a `LudicResponse`. A page with `to_html()`, for example for an e-mail, contains its styles.
- `Head(styles_url="")` keeps the styles in one page, and `LudicApp(link_styles=False)` in all.
- `Head(load_styles=False)` leaves out all styles, for a page with its own stylesheet. The catalog has no look then.
