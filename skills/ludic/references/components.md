# All components of the catalog

This list is complete, so do not read the source for a name or an argument. Write `c.Table` after `from ludic import catalog as c`.

- `...` are the children: elements, texts and lists of them. `None` is nothing.
- `name=` can be left out, `name` cannot. After it is the value that it has then, or its type, or nothing for a text. A `node` is one element or a text.
- Every component also takes the attributes of its HTML element: `id`, `class_`, `classes`, `style`, `hx_get`, `aria_label`.
- `c.Kind`: info success warning danger. `ButtonKind`: primary secondary info success warning danger. `ButtonSize`: small large. `Align`: start center end stretch baseline. `Justify`: start center end space-between space-around space-evenly. `Size` of `gap` and `padding`: none xxxxs xxxs xxs xs s m l xl xxl xxxl xxxxl, or as in CSS.

## Pages

- `HtmlPage(..., htmx_path=, htmx_enabled=bool, htmx_version=, title="Ludic App", description=, favicon=, charset="utf-8", viewport=, load_styles=True, style_plain_elements=True, styles_url=, tailwind=bool, htmx_config=dict, theme=Theme, dark_theme=Theme, compact=bool)`: the whole page. Search engines show the `description`
- `Head`, `Body`: its parts, with the same arguments. More in the head: `HtmlPage(Head(script(src="/a.js"), title=title), content)`
- `NavBar(..., invert=bool)`: the bar at the top, with the name of the page and a `Navigation`
- `Navigation(..., current=)`: `{"Home": "/"}` or items, `current=request.url` marks one
- `NavItem(..., to, active=bool, active_subsection=bool)`, `NavSection`, `NavHeader`: a menu in groups: `NavSection(NavHeader("Orders"), NavItem("New", to="/new"))`
- `Pagination(page: int | str, pages: int | str, url, previous="Previous", next="Next")`: links to the pages of a list. `url=request.url` keeps the query
- `TableOfContents(..., label=, max_level=2)`: links to the headings with an `id` in its children
- `ColorSchemeToggle(...)`: a button for the dark mode

## Layouts

- `Hero(..., padding=Size, invert=bool, transparent=bool, kind=ButtonKind, side=node)`: the opening of a page. Its `h1` says what people get, not the name from the bar. `side` is next to it: a few facts, a picture or two or three fields
- `Band(..., padding="xxxl", invert=bool, transparent=bool, kind=ButtonKind)`: a part with a background from edge to edge
- `Box(..., padding="m", invert=bool, transparent=bool)`: a gray box
- `Card(..., to=, kind=ButtonKind)`: a box with a frame, a link with `to`
- `Grid(..., cell_size="250px", columns=int, gap="xl")`: cards next to each other, at most `columns`
- `Cluster(..., gap="l", justify=Justify, align=Align, wrap=True)`: a row that wraps
- `Stack(..., gap="xl")`: a column
- `Switcher(..., threshold="40rem", gap="xl", align=Align)`: all next to each other, or all below each other
- `WithSidebar(..., side_width=, content_min_width="60%", gap="xxl", align=Align, wrap=True)`: two children, one is a `Sidebar(...)`
- `Center(..., max_width="70ch")`: as wide as a text
- `Cover(..., min_height="100vh")`: as high as the window, one card or form is in the middle
- `Reel(..., item_width=, gap="l")`: a row that scrolls to the side
- `Frame(..., ratio="16/9")`: cuts a picture, `ratio="4/3"`

## Contents

- `List(...)`, `NumberedList`: of texts or `Item`
- `Item(..., note=node, side=node)`: a row, with or without a picture: `Item(img(src="/a.jpg", alt=""), "Rye", note="Fresh", side="€5")`
- `Table(..., head_attrs=dict, body_attrs=dict, sort=dict, url=, empty=node, becomes_list=bool)`: of dictionaries, or a `TableHead` and `TableRow`s. `sort={"Total": "total"}` with `url` makes links `?sort=total` and `-total`
- `TableHead(...)`, `TableRow`: the children are the cells
- `Pairs(..., items=dict)`: labels and values from a dictionary
- `Stat(..., label=node, note=node, kind=Kind)`: a large number
- `BarChart(..., format=, kinds=dict)`: `{"Jan": 40}`, or `{"Jan": {"2025": 40, "2026": 45}}` for years. Names with more than five characters make rows. `format="{:,} kWh"`, `kinds={"Jan": "danger"}`
- `Badge(..., kind=Kind)`: a state
- `Message(..., kind=Kind)`: a notice, with `Title("Saved")` as its first child or without
- `Quote(..., source_url=, source_text=)`: what somebody said
- `Tabs(..., name=)`: `{"First": content}` or `Tab(content, label="First")`
- `LazyLoader(..., load_url, placeholder=node)`: gets its content after the page
- `Loading(...)`: moving dots
- `Icon()`, `WithIcon`: `WithIcon(Icon(src="/i.svg", alt=""), "Text")`
- `CodeBlock(..., language=, line_numbers=True, remove_whitespaces=True, copy_button=bool, label=)`: a program in colors
- `H1(..., anchor=bool)`, `H2`, `H3`, `H4`: headings, `anchor=True` adds a link to it
- `WithAnchor(..., anchor=bool)`, `Anchor`: the same for another heading
- `Paragraph`, `Link`, `Code`, `Key`, `Value`: `p`, `a` with `to`, `code`, `dt`, `dd`

## Buttons and forms

- `Button(..., kind=ButtonKind, size=ButtonSize)`: in a form, it sends the form
- `ButtonLink(..., to, external=bool, kind=ButtonKind, size=ButtonSize)`: a link that looks like a button
- `ButtonPrimary`, `ButtonSecondary`, `ButtonInfo`, `ButtonSuccess`, `ButtonWarning`, `ButtonDanger`, `MessageInfo`, `MessageSuccess`, `MessageWarning`, `MessageDanger`: the same as with `kind=`
- `Form(..., refresh=list)`: `refresh` has the ids that change when it is sent
- `Fields(values=, errors=, spec=)`: makes the function `field`
- `field(name, options=dict | list, type=, label=, error=, value=, checked=bool, ...)`: a label, a field and its error. `type` is one of `input`, or `textarea`, `checkbox`, and `radio` with `options`. `label=None` for none. Then what the element has: `rows`, `placeholder`, `autocomplete`, `required`, `maxlength`, `min`, `max`, `step`, `multiple`, `disabled`, `id`
- `InputField(label=, error=)`, `TextAreaField`, `SelectField`, `ChoiceField`: what `field` makes
- `Option(...)`: in a list of `options`: `Option("Full", value="3", disabled=True)`. A dictionary in another is a group in a select, `Item` is a choice
- `FormField(...)`, `FieldMeta`, `create_fields`: a form from a class, see `forms.md`
- `ColumnMeta(identifier=, label=, kind=, parser=)`, `create_rows`: a table from a class, see `editable-tables.md`
