from collections.abc import Mapping
from string.templatelib import Template
from typing import Annotated, Literal, Protocol, TypeAlias, TypedDict

from .styles.types import CSSProperties

AttrText: TypeAlias = str | Template
"""Text of an attribute, which can be written as a t-string.

Every TypedDict here has two forms. ``GlobalAttrs`` is the one to use for the attributes
of your components: its texts are ``str``, so ``render()`` can work with them. The
generic ``GlobalAttrsOf[AttrText]`` also takes t-strings. The ``__init__`` of elements
uses it, and so can a component that only passes the texts on to an element.
"""


class URLType(Protocol):
    """Protocol for URL-like types."""

    def __str__(self) -> str: ...


class Alias(str):
    """Alias type for attributes."""


class Attrs(TypedDict, total=False):
    """Attributes of an element or component.

    Example usage::

        class PersonAttrs(Attributes):
            name: str
            age: NotRequired[int]

        class Person(Component[PersonAttrs]):
            @override
            def render(self) -> dl:
                return dl(
                    dt("Name"),
                    dd(self.attrs["name"]),
                    dt("Age"),
                    dd(self.attrs.get("age", "N/A")),
                )
    """


class NoAttrs(TypedDict):
    """Placeholder for element with no attributes."""


class HtmlAttrsOf[T: AttrText](Attrs, total=False):
    """Common attributes for HTML elements."""

    id: T
    accesskey: T
    class_: Annotated[T, Alias("class")]
    # False is written as "false", unlike in the boolean attributes
    contenteditable: bool | Literal["true", "false", "plaintext-only"]
    dir: Literal["ltr", "rtl", "auto"]
    draggable: bool | Literal["true", "false"]
    enterkeyhint: Literal["enter", "done", "go", "next", "previous", "search", "send"]
    # Any value hides the element, even "false", so use False to show it
    hidden: bool | Literal["hidden", "until-found", "true"]
    inert: bool
    inputmode: Literal[
        "none", "text", "search", "tel", "url", "email", "numeric", "decimal"
    ]
    lang: T
    popover: bool | Literal["auto", "manual", "hint"]  # True means "auto"
    role: T
    slot: T
    spellcheck: bool | Literal["true", "false"]
    style: CSSProperties
    tabindex: int
    title: T
    translate: Literal["yes", "no"]

    # Accessibility (WAI-ARIA 1.2) attributes
    # "false" often differs from a missing attribute, so most of these take strings, not
    # bool. The four that take bool write False as "false".
    # Leave the attribute out instead of using the value "undefined".
    aria_activedescendant: Annotated[T, Alias("aria-activedescendant")]
    aria_atomic: Annotated[Literal["true", "false"], Alias("aria-atomic")]
    aria_autocomplete: Annotated[
        Literal["none", "inline", "list", "both"], Alias("aria-autocomplete")
    ]
    aria_busy: Annotated[Literal["true", "false"], Alias("aria-busy")]
    aria_checked: Annotated[
        bool | Literal["true", "false", "mixed"], Alias("aria-checked")
    ]
    aria_colcount: Annotated[int, Alias("aria-colcount")]
    aria_colindex: Annotated[int, Alias("aria-colindex")]
    aria_colspan: Annotated[int, Alias("aria-colspan")]
    aria_controls: Annotated[T, Alias("aria-controls")]
    aria_current: Annotated[
        Literal["page", "step", "location", "date", "time", "true", "false"],
        Alias("aria-current"),
    ]
    aria_describedby: Annotated[T, Alias("aria-describedby")]
    aria_details: Annotated[T, Alias("aria-details")]
    aria_disabled: Annotated[Literal["true", "false"], Alias("aria-disabled")]
    aria_errormessage: Annotated[T, Alias("aria-errormessage")]
    aria_expanded: Annotated[bool | Literal["true", "false"], Alias("aria-expanded")]
    aria_flowto: Annotated[T, Alias("aria-flowto")]
    aria_haspopup: Annotated[
        Literal["true", "false", "menu", "listbox", "tree", "grid", "dialog"],
        Alias("aria-haspopup"),
    ]
    aria_hidden: Annotated[Literal["true", "false"], Alias("aria-hidden")]
    aria_invalid: Annotated[
        Literal["true", "false", "grammar", "spelling"], Alias("aria-invalid")
    ]
    aria_keyshortcuts: Annotated[T, Alias("aria-keyshortcuts")]
    aria_label: Annotated[T, Alias("aria-label")]
    aria_labelledby: Annotated[T, Alias("aria-labelledby")]
    aria_level: Annotated[int, Alias("aria-level")]
    aria_live: Annotated[Literal["off", "polite", "assertive"], Alias("aria-live")]
    aria_modal: Annotated[Literal["true", "false"], Alias("aria-modal")]
    aria_multiline: Annotated[Literal["true", "false"], Alias("aria-multiline")]
    aria_multiselectable: Annotated[
        Literal["true", "false"], Alias("aria-multiselectable")
    ]
    aria_orientation: Annotated[
        Literal["horizontal", "vertical"], Alias("aria-orientation")
    ]
    aria_owns: Annotated[T, Alias("aria-owns")]
    aria_placeholder: Annotated[T, Alias("aria-placeholder")]
    aria_posinset: Annotated[int, Alias("aria-posinset")]
    aria_pressed: Annotated[
        bool | Literal["true", "false", "mixed"], Alias("aria-pressed")
    ]
    aria_readonly: Annotated[Literal["true", "false"], Alias("aria-readonly")]
    # Space-separated tokens, for example "additions text"
    aria_relevant: Annotated[T, Alias("aria-relevant")]
    aria_required: Annotated[Literal["true", "false"], Alias("aria-required")]
    aria_roledescription: Annotated[T, Alias("aria-roledescription")]
    aria_rowcount: Annotated[int, Alias("aria-rowcount")]
    aria_rowindex: Annotated[int, Alias("aria-rowindex")]
    aria_rowspan: Annotated[int, Alias("aria-rowspan")]
    aria_selected: Annotated[bool | Literal["true", "false"], Alias("aria-selected")]
    aria_setsize: Annotated[int, Alias("aria-setsize")]
    aria_sort: Annotated[
        Literal["none", "ascending", "descending", "other"], Alias("aria-sort")
    ]
    aria_valuemax: Annotated[float, Alias("aria-valuemax")]
    aria_valuemin: Annotated[float, Alias("aria-valuemin")]
    aria_valuenow: Annotated[float, Alias("aria-valuenow")]
    aria_valuetext: Annotated[T, Alias("aria-valuetext")]

    # Special attributes
    classes: Annotated[list[str], Alias("class")]  # merged with class_
    dataset: Mapping[str, T | int | bool | float]  # renders data-* attributes
    attrs: Mapping[str, T | int | bool | float | list[str]]  # raw attributes


class HtmlAttrs(HtmlAttrsOf[str], total=False):
    """Common attributes for HTML elements."""


class HtmxAttrsOf[T: AttrText](Attrs, total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """

    hx_get: Annotated[URLType, Alias("hx-get")]
    hx_post: Annotated[URLType, Alias("hx-post")]
    hx_put: Annotated[URLType, Alias("hx-put")]
    hx_delete: Annotated[URLType, Alias("hx-delete")]
    hx_patch: Annotated[URLType, Alias("hx-patch")]

    hx_on: Annotated[T, Alias("hx-on")]
    hx_include: Annotated[T, Alias("hx-include")]
    hx_confirm: Annotated[T, Alias("hx-confirm")]
    hx_trigger: Annotated[T, Alias("hx-trigger")]
    hx_target: Annotated[Literal["this", "next", "previous"] | T, Alias("hx-target")]
    hx_select: Annotated[T, Alias("hx-select")]
    hx_select_oob: Annotated[T, Alias("hx-select-oob")]
    hx_swap: Annotated[
        Literal[
            "innerHTML",
            "outerHTML",
            "beforebegin",
            "afterbegin",
            "beforeend",
            "afterend",
            "delete",
            "none",
        ]
        | T,
        Alias("hx-swap"),
    ]
    hx_swap_oob: Annotated[Literal[True] | T, Alias("hx-swap-oob")]
    hx_vals: Annotated[T | Mapping[str, object], Alias("hx-vals")]  # Written as JSON
    hx_sync: Annotated[T, Alias("hx-sync")]
    # A string is a config in htmx 4, for example "swap:outerSync target:#main"
    hx_boost: Annotated[bool | T, Alias("hx-boost")]
    hx_indicator: Annotated[T, Alias("hx-indicator")]
    hx_push_url: Annotated[URLType | bool, Alias("hx-push-url")]
    hx_history: Annotated[bool, Alias("hx-history")]
    hx_history_elt: Annotated[Literal[True] | T, Alias("hx-history-elt")]
    hx_ext: Annotated[T, Alias("hx-ext")]
    # htmx 2: do not process this element, htmx 4: selector of elements to disable
    # Like hx_ignore below, it applies in htmx 2 even as "false"
    hx_disable: Annotated[Literal[True] | T, Alias("hx-disable")]
    hx_disabled_elt: Annotated[T, Alias("hx-disabled-elt")]
    hx_disinherit: Annotated[T, Alias("hx-disinherit")]
    hx_encoding: Annotated[T, Alias("hx-encoding")]
    hx_headers: Annotated[T | Mapping[str, object], Alias("hx-headers")]
    hx_params: Annotated[T, Alias("hx-params")]
    # Applies whenever it is present, even as "false", so only True is allowed
    hx_preserve: Annotated[Literal[True], Alias("hx-preserve")]
    hx_prompt: Annotated[T, Alias("hx-prompt")]
    hx_replace_url: Annotated[URLType, Alias("hx-replace-url")]
    hx_request: Annotated[T, Alias("hx-request")]
    hx_validate: Annotated[bool, Alias("hx-validate")]
    hx_ws: Annotated[T, Alias("hx-ws")]
    hx_sse: Annotated[T, Alias("hx-sse")]

    # New in htmx 4
    hx_query: Annotated[URLType, Alias("hx-query")]
    hx_action: Annotated[URLType, Alias("hx-action")]
    hx_method: Annotated[
        Literal["get", "post", "put", "patch", "delete", "query"] | T,
        Alias("hx-method"),
    ]
    hx_config: Annotated[T, Alias("hx-config")]
    # These apply whenever they are present, even as "false", so only True is allowed
    hx_ignore: Annotated[Literal[True], Alias("hx-ignore")]
    hx_morph_skip: Annotated[Literal[True], Alias("hx-morph-skip")]
    hx_morph_skip_children: Annotated[Literal[True], Alias("hx-morph-skip-children")]

    # Extensions
    ws_connect: Annotated[T, Alias("ws-connect")]
    ws_send: Annotated[T, Alias("ws-send")]
    sse_connect: Annotated[T, Alias("sse-connect")]
    sse_send: Annotated[T, Alias("sse-send")]
    sse_swap: Annotated[T, Alias("sse-swap")]


class HtmxAttrs(HtmxAttrsOf[str], total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """


class WindowEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for HTML elements."""

    on_afterprint: Annotated[T, Alias("onafterprint")]
    on_beforeprint: Annotated[T, Alias("onbeforeprint")]
    on_beforeunload: Annotated[T, Alias("onbeforeunload")]
    on_error: Annotated[T, Alias("onerror")]
    on_hashchange: Annotated[T, Alias("onhashchange")]
    on_load: Annotated[T, Alias("onload")]
    on_message: Annotated[T, Alias("onmessage")]
    on_offline: Annotated[T, Alias("onoffline")]
    on_online: Annotated[T, Alias("ononline")]
    on_pagehide: Annotated[T, Alias("onpagehide")]
    on_pageshow: Annotated[T, Alias("onpageshow")]
    on_popstate: Annotated[T, Alias("onpopstate")]
    on_resize: Annotated[T, Alias("onresize")]
    on_storage: Annotated[T, Alias("onstorage")]
    on_unhandledrejection: Annotated[T, Alias("onunhandledrejection")]
    on_unload: Annotated[T, Alias("onunload")]


class WindowEventAttrs(WindowEventAttrsOf[str], total=False):
    """Event Attributes for HTML elements."""


class FormEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for HTML Form elements."""

    on_blur: Annotated[T, Alias("onblur")]
    on_change: Annotated[T, Alias("onchange")]
    on_contextmenu: Annotated[T, Alias("oncontextmenu")]
    on_focus: Annotated[T, Alias("onfocus")]
    on_input: Annotated[T, Alias("oninput")]
    on_invalid: Annotated[T, Alias("oninvalid")]
    on_reset: Annotated[T, Alias("onreset")]
    on_search: Annotated[T, Alias("onsearch")]
    on_select: Annotated[T, Alias("onselect")]
    on_submit: Annotated[T, Alias("onsubmit")]


class FormEventAttrs(FormEventAttrsOf[str], total=False):
    """Event Attributes for HTML Form elements."""


class KeyboardEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for Keyboard events."""

    on_keydown: Annotated[T, Alias("onkeydown")]
    on_keypress: Annotated[T, Alias("onkeypress")]
    on_keyup: Annotated[T, Alias("onkeyup")]


class KeyboardEventAttrs(KeyboardEventAttrsOf[str], total=False):
    """Event Attributes for Keyboard events."""


class MouseEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for Mouse events."""

    on_click: Annotated[T, Alias("onclick")]
    on_dblclick: Annotated[T, Alias("ondblclick")]
    on_mousedown: Annotated[T, Alias("onmousedown")]
    on_mousemove: Annotated[T, Alias("onmousemove")]
    on_mouseout: Annotated[T, Alias("onmouseout")]
    on_mouseover: Annotated[T, Alias("onmouseover")]
    on_mouseup: Annotated[T, Alias("onmouseup")]
    on_wheel: Annotated[T, Alias("onwheel")]


class MouseEventAttrs(MouseEventAttrsOf[str], total=False):
    """Event Attributes for Mouse events."""


class DragEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for Drag events."""

    on_drag: Annotated[T, Alias("ondrag")]
    on_dragend: Annotated[T, Alias("ondragend")]
    on_dragenter: Annotated[T, Alias("ondragenter")]
    on_dragleave: Annotated[T, Alias("ondragleave")]
    on_dragover: Annotated[T, Alias("ondragover")]
    on_dragstart: Annotated[T, Alias("ondragstart")]
    on_drop: Annotated[T, Alias("ondrop")]


class DragEventAttrs(DragEventAttrsOf[str], total=False):
    """Event Attributes for Drag events."""


class ClipboardEventAttrsOf[T: AttrText](Attrs, total=False):
    """Event Attributes for Clipboard events."""

    on_copy: Annotated[T, Alias("oncopy")]
    on_cut: Annotated[T, Alias("oncut")]
    on_paste: Annotated[T, Alias("onpaste")]


class ClipboardEventAttrs(ClipboardEventAttrsOf[str], total=False):
    """Event Attributes for Clipboard events."""


class EventAttrsOf[T: AttrText](
    WindowEventAttrsOf[T],
    FormEventAttrsOf[T],
    KeyboardEventAttrsOf[T],
    MouseEventAttrsOf[T],
    DragEventAttrsOf[T],
    ClipboardEventAttrsOf[T],
    total=False,
):
    """Event Attributes for HTML elements."""


class EventAttrs(EventAttrsOf[str], total=False):
    """Event Attributes for HTML elements."""


class HtmlAndEventAttrsOf[T: AttrText](HtmlAttrsOf[T], EventAttrsOf[T], total=False):
    """Common HTML and event attributes."""


class HtmlAndEventAttrs(HtmlAndEventAttrsOf[str], total=False):
    """Common HTML and event attributes."""


class GlobalAttrsOf[T: AttrText](HtmxAttrsOf[T], HtmlAndEventAttrsOf[T], total=False):
    """Global attributes for HTML elements."""


class GlobalAttrs(GlobalAttrsOf[str], total=False):
    """Global attributes for HTML elements."""


class HtmlTagAttrsOf[T: AttrText](HtmlAttrsOf[T], total=False):
    xmlns: T


class HtmlTagAttrs(HtmlTagAttrsOf[str], total=False):
    pass


class MetaAttrsOf[T: AttrText](HtmlAttrsOf[T], total=False):
    charset: T
    content: T
    http_equiv: Annotated[T, Alias("http-equiv")]
    media: T
    name: T
    property: T


class MetaAttrs(MetaAttrsOf[str], total=False):
    pass


class StyleAttrsOf[T: AttrText](HtmlAndEventAttrsOf[T], total=False):
    blocking: T
    media: T
    nonce: T
    type: Literal["text/css"]


class StyleAttrs(StyleAttrsOf[str], total=False):
    pass


class ScriptAttrsOf[T: AttrText](HtmlAttrsOf[T], total=False):
    async_: bool
    blocking: T
    crossorigin: Literal["anonymous", "use-credentials"]
    defer: bool
    fetchpriority: Literal["high", "low", "auto"]
    integrity: T
    nomodule: bool
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    src: T
    type: T


class ScriptAttrs(ScriptAttrsOf[str], total=False):
    pass


class HeadLinkAttrsOf[T: AttrText](HtmlAttrsOf[T], total=False):
    as_: Annotated[T, Alias("as")]
    blocking: T
    crossorigin: Literal["anonymous", "use-credentials", True]
    fetchpriority: Literal["high", "low", "auto"]
    href: T
    hreflang: T
    imagesizes: T
    imagesrcset: T
    integrity: T
    media: T
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    rel: T  # space-separated link types
    sizes: T
    type: T


class HeadLinkAttrs(HeadLinkAttrsOf[str], total=False):
    pass


class InputAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    accept: T
    alt: T
    autocomplete: T  # "on", "off" or space-separated autofill tokens
    autofocus: bool
    capture: Literal["user", "environment"]
    checked: bool
    dirname: T
    disabled: bool
    form: T
    formaction: T
    formenctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    formmethod: Literal["get", "post", "dialog"]
    formnovalidate: bool
    formtarget: T
    height: int
    list: T
    max: float | T  # a number, or a date or time such as "2026-12-31"
    maxlength: int
    min: float | T
    minlength: int
    multiple: bool
    name: T
    pattern: T
    placeholder: T
    popovertarget: T
    popovertargetaction: Literal["show", "hide", "toggle"]
    readonly: bool
    required: bool
    size: int
    src: T
    step: float | Literal["any"]
    type: Literal[
        "checkbox",
        "button",
        "color",
        "date",
        "datetime-local",
        "email",
        "file",
        "hidden",
        "image",
        "month",
        "number",
        "password",
        "radio",
        "range",
        "reset",
        "search",
        "submit",
        "tel",
        "text",
        "time",
        "url",
        "week",
    ]
    value: T
    width: int


class InputAttrs(InputAttrsOf[str], total=False):
    pass


class OutputAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    for_: Annotated[T, "for"]
    form: T
    name: T


class OutputAttrs(OutputAttrsOf[str], total=False):
    pass


class OptionAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    disabled: bool
    label: T
    selected: bool
    value: T


class OptionAttrs(OptionAttrsOf[str], total=False):
    pass


class OptgroupAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    disabled: bool
    label: T


class OptgroupAttrs(OptgroupAttrsOf[str], total=False):
    pass


class SelectAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    autocomplete: T
    autofocus: bool
    disabled: bool
    form: T
    multiple: bool
    name: T
    required: bool
    size: int


class SelectAttrs(SelectAttrsOf[str], total=False):
    pass


class TextAreaAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    autocomplete: T
    autofocus: bool
    cols: int
    dirname: T
    disabled: bool
    form: T
    maxlength: int
    minlength: int
    name: T
    placeholder: T
    readonly: bool
    required: bool
    rows: int
    wrap: Literal["hard", "soft"]


class TextAreaAttrs(TextAreaAttrsOf[str], total=False):
    pass


class FieldsetAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    disabled: bool
    form: T
    name: T


class FieldsetAttrs(FieldsetAttrsOf[str], total=False):
    pass


class BlockquoteAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    cite: T


class BlockquoteAttrs(BlockquoteAttrsOf[str], total=False):
    pass


class FormAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    accept_charset: T
    action: T
    autocomplete: Literal["on", "off"]
    enctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    method: Literal["get", "post", "dialog"]
    name: T
    novalidate: bool
    rel: T  # space-separated link types
    target: T


class FormAttrs(FormAttrsOf[str], total=False):
    pass


class HyperlinkAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    download: T
    href: T
    hreflang: T
    media: T
    ping: T
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    rel: T  # space-separated link types
    target: T
    type: T


class HyperlinkAttrs(HyperlinkAttrsOf[str], total=False):
    pass


class ButtonAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    autofocus: bool
    command: (
        Literal[
            "show-modal",
            "close",
            "request-close",
            "show-popover",
            "hide-popover",
            "toggle-popover",
        ]
        | T
    )  # built-in keywords or custom "--*" commands
    commandfor: T
    disabled: bool
    form: T
    formaction: T
    formenctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    formmethod: Literal["get", "post", "dialog"]
    formnovalidate: bool
    formtarget: T
    popovertarget: T
    popovertargetaction: Literal["show", "hide", "toggle"]
    name: T
    type: Literal["submit", "reset", "button"]
    value: T


class ButtonAttrs(ButtonAttrsOf[str], total=False):
    pass


class LabelAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    for_: Annotated[T, "for"]
    form: T


class LabelAttrs(LabelAttrsOf[str], total=False):
    pass


class TdAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    colspan: int
    headers: T
    rowspan: int


class TdAttrs(TdAttrsOf[str], total=False):
    pass


class ThAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    abbr: T
    colspan: int
    headers: T
    rowspan: int
    scope: Literal["col", "colgroup", "row", "rowgroup"]


class ThAttrs(ThAttrsOf[str], total=False):
    pass


class LiAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    value: int


class LiAttrs(LiAttrsOf[str], total=False):
    pass


class ImgAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    alt: T
    crossorigin: Literal["anonymous", "use-credentials"]
    decoding: Literal["sync", "async", "auto"]
    fetchpriority: Literal["high", "low", "auto"]
    height: int
    ismap: bool
    loading: Literal["eager", "lazy"]
    longdesc: T
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    sizes: T
    src: T
    srcset: T
    usemap: T
    width: int


class ImgAttrs(ImgAttrsOf[str], total=False):
    pass


class SvgAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    version: T
    xmlns: T
    height: float | T  # a number, or a length such as "2em" or "100%"
    width: float | T
    view_box: Annotated[T, Alias("viewBox")]
    clip_path: Annotated[T, Alias("clip-path")]
    clip_rule: Annotated[T, Alias("clip-rule")]
    fill: T
    fill_rule: Annotated[T, Alias("fill-rule")]
    stroke: T
    stroke_dasharray: Annotated[T, Alias("stroke-dasharray")]
    stroke_dashoffset: Annotated[T, Alias("stroke-dashoffset")]
    stroke_linecap: Annotated[T, Alias("stroke-linecap")]
    stroke_linejoin: Annotated[T, Alias("stroke-linejoin")]
    stroke_miterlimit: Annotated[T, Alias("stroke-miterlimit")]
    stroke_opacity: Annotated[T, Alias("stroke-opacity")]
    stroke_width: Annotated[T, Alias("stroke-width")]
    transform: T


class SvgAttrs(SvgAttrsOf[str], total=False):
    pass


class CircleAttrsOf[T: AttrText](SvgAttrsOf[T], total=False):
    cx: T
    cy: T
    r: T


class CircleAttrs(CircleAttrsOf[str], total=False):
    pass


class LineAttrsOf[T: AttrText](SvgAttrsOf[T], total=False):
    x1: T
    x2: T
    y1: T
    y2: T


class LineAttrs(LineAttrsOf[str], total=False):
    pass


class PathAttrsOf[T: AttrText](SvgAttrsOf[T], total=False):
    d: T


class PathAttrs(PathAttrsOf[str], total=False):
    pass


class PolylineAttrsOf[T: AttrText](SvgAttrsOf[T], total=False):
    points: T


class PolylineAttrs(PolylineAttrsOf[str], total=False):
    pass


class IframeAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    allow: T
    allowfullscreen: bool
    allowpaymentrequest: bool
    csp: T
    credentialless: bool
    frameborder: T
    height: int
    loading: Literal["eager", "lazy"]
    name: T
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    # Space-separated tokens, for example "allow-forms allow-scripts".
    # An empty string is rendered and applies all restrictions.
    sandbox: T
    scrolling: T
    src: T
    srcdoc: T
    width: int


class IframeAttrs(IframeAttrsOf[str], total=False):
    pass


class ColAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    span: int


class ColAttrs(ColAttrsOf[str], total=False):
    pass


class DelAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    cite: T
    datetime: T


class DelAttrs(DelAttrsOf[str], total=False):
    pass


class InsAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    cite: T
    datetime: T


class InsAttrs(InsAttrsOf[str], total=False):
    pass


class AreaAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    alt: T
    coords: T
    download: T
    href: T
    hreflang: T
    media: T
    ping: T
    referrerpolicy: Literal[
        "no-referrer",
        "no-referrer-when-downgrade",
        "origin",
        "origin-when-cross-origin",
        "same-origin",
        "strict-origin",
        "strict-origin-when-cross-origin",
        "unsafe-url",
    ]
    rel: T  # space-separated link types
    shape: Literal["rect", "circle", "poly", "default"]
    target: T
    type: T


class AreaAttrs(AreaAttrsOf[str], total=False):
    pass


class SlotAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    name: T


class SlotAttrs(SlotAttrsOf[str], total=False):
    pass


class SourceAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    height: int
    media: T
    sizes: T
    src: T
    srcset: T
    type: T
    width: int


class SourceAttrs(SourceAttrsOf[str], total=False):
    pass


class AudioAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    autoplay: bool
    controls: bool
    controlslist: T
    crossorigin: Literal["anonymous", "use-credentials"]
    loop: bool
    mediagroup: T
    muted: bool
    preload: Literal["auto", "metadata", "none"]
    src: T


class AudioAttrs(AudioAttrsOf[str], total=False):
    pass


class BaseAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    href: T
    target: T


class BaseAttrs(BaseAttrsOf[str], total=False):
    pass


class CanvasAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    width: int
    height: int


class CanvasAttrs(CanvasAttrsOf[str], total=False):
    pass


class DataAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    value: T


class DataAttrs(DataAttrsOf[str], total=False):
    pass


class DetailsAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    name: T
    open: bool


class DetailsAttrs(DetailsAttrsOf[str], total=False):
    pass


class DialogAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    closedby: Literal["any", "closerequest", "none"]
    open: bool


class DialogAttrs(DialogAttrsOf[str], total=False):
    pass


class EmbedAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    height: int
    src: T
    type: T
    width: int


class EmbedAttrs(EmbedAttrsOf[str], total=False):
    pass


class MapAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    name: T


class MapAttrs(MapAttrsOf[str], total=False):
    pass


class MeterAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    form: T
    high: float
    low: float
    max: float
    min: float
    optimum: float
    value: float


class MeterAttrs(MeterAttrsOf[str], total=False):
    pass


class ObjectAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    data: T
    form: T
    height: int
    name: T
    type: T
    typemustmatch: bool
    usemap: T
    width: int


class ObjectAttrs(ObjectAttrsOf[str], total=False):
    pass


class OlAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    reversed: bool
    start: int
    type: Literal["1", "a", "A", "i", "I"]


class OlAttrs(OlAttrsOf[str], total=False):
    pass


class ParamAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    name: T
    value: T


class ParamAttrs(ParamAttrsOf[str], total=False):
    pass


class ProgressAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    max: float
    value: float


class ProgressAttrs(ProgressAttrsOf[str], total=False):
    pass


class QAttrsOf[T: AttrText](HtmlAttrsOf[T], total=False):
    cite: T


class QAttrs(QAttrsOf[str], total=False):
    pass


class TimeAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    datetime: T


class TimeAttrs(TimeAttrsOf[str], total=False):
    pass


class TrackAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    default: bool
    kind: Literal["subtitles", "captions", "descriptions", "chapters", "metadata"]
    label: T
    src: T
    srclang: T


class TrackAttrs(TrackAttrsOf[str], total=False):
    pass


class VideoAttrsOf[T: AttrText](GlobalAttrsOf[T], total=False):
    autoplay: bool
    controls: bool
    controlslist: T
    crossorigin: Literal["anonymous", "use-credentials"]
    disablepictureinpicture: bool
    disableremoteplayback: bool
    height: int
    loop: bool
    muted: bool
    playsinline: bool
    poster: T
    preload: Literal["auto", "metadata", "none"]
    src: T
    width: int


class VideoAttrs(VideoAttrsOf[str], total=False):
    pass
