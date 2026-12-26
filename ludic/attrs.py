from collections.abc import Mapping
from typing import Annotated, Literal, Protocol, TypedDict

from .styles.types import CSSProperties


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


class HtmlAttrs(Attrs, total=False):
    """Common attributes for HTML elements."""

    id: str
    accesskey: str
    class_: Annotated[str, Alias("class")]
    contenteditable: Literal["true", "false", "plaintext-only"]
    dir: Literal["ltr", "rtl", "auto"]
    draggable: Literal["true", "false"]
    enterkeyhint: Literal["enter", "done", "go", "next", "previous", "search", "send"]
    # Any value hides the element, even "false", so use False to show it
    hidden: bool | Literal["hidden", "until-found", "true"]
    inert: bool
    inputmode: Literal[
        "none", "text", "search", "tel", "url", "email", "numeric", "decimal"
    ]
    lang: str
    popover: bool | Literal["auto", "manual", "hint"]  # True means "auto"
    role: str
    slot: str
    spellcheck: Literal["true", "false"]
    style: CSSProperties
    tabindex: int
    title: str
    translate: Literal["yes", "no"]

    # Accessibility (WAI-ARIA 1.2) attributes
    # "false" often differs from a missing attribute, so these take strings, not bool.
    # Leave the attribute out instead of using the value "undefined".
    aria_activedescendant: Annotated[str, Alias("aria-activedescendant")]
    aria_atomic: Annotated[Literal["true", "false"], Alias("aria-atomic")]
    aria_autocomplete: Annotated[
        Literal["none", "inline", "list", "both"], Alias("aria-autocomplete")
    ]
    aria_busy: Annotated[Literal["true", "false"], Alias("aria-busy")]
    aria_checked: Annotated[Literal["true", "false", "mixed"], Alias("aria-checked")]
    aria_colcount: Annotated[int, Alias("aria-colcount")]
    aria_colindex: Annotated[int, Alias("aria-colindex")]
    aria_colspan: Annotated[int, Alias("aria-colspan")]
    aria_controls: Annotated[str, Alias("aria-controls")]
    aria_current: Annotated[
        Literal["page", "step", "location", "date", "time", "true", "false"],
        Alias("aria-current"),
    ]
    aria_describedby: Annotated[str, Alias("aria-describedby")]
    aria_details: Annotated[str, Alias("aria-details")]
    aria_disabled: Annotated[Literal["true", "false"], Alias("aria-disabled")]
    aria_errormessage: Annotated[str, Alias("aria-errormessage")]
    aria_expanded: Annotated[Literal["true", "false"], Alias("aria-expanded")]
    aria_flowto: Annotated[str, Alias("aria-flowto")]
    aria_haspopup: Annotated[
        Literal["true", "false", "menu", "listbox", "tree", "grid", "dialog"],
        Alias("aria-haspopup"),
    ]
    aria_hidden: Annotated[Literal["true", "false"], Alias("aria-hidden")]
    aria_invalid: Annotated[
        Literal["true", "false", "grammar", "spelling"], Alias("aria-invalid")
    ]
    aria_keyshortcuts: Annotated[str, Alias("aria-keyshortcuts")]
    aria_label: Annotated[str, Alias("aria-label")]
    aria_labelledby: Annotated[str, Alias("aria-labelledby")]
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
    aria_owns: Annotated[str, Alias("aria-owns")]
    aria_placeholder: Annotated[str, Alias("aria-placeholder")]
    aria_posinset: Annotated[int, Alias("aria-posinset")]
    aria_pressed: Annotated[Literal["true", "false", "mixed"], Alias("aria-pressed")]
    aria_readonly: Annotated[Literal["true", "false"], Alias("aria-readonly")]
    # Space-separated tokens, for example "additions text"
    aria_relevant: Annotated[str, Alias("aria-relevant")]
    aria_required: Annotated[Literal["true", "false"], Alias("aria-required")]
    aria_roledescription: Annotated[str, Alias("aria-roledescription")]
    aria_rowcount: Annotated[int, Alias("aria-rowcount")]
    aria_rowindex: Annotated[int, Alias("aria-rowindex")]
    aria_rowspan: Annotated[int, Alias("aria-rowspan")]
    aria_selected: Annotated[Literal["true", "false"], Alias("aria-selected")]
    aria_setsize: Annotated[int, Alias("aria-setsize")]
    aria_sort: Annotated[
        Literal["none", "ascending", "descending", "other"], Alias("aria-sort")
    ]
    aria_valuemax: Annotated[float, Alias("aria-valuemax")]
    aria_valuemin: Annotated[float, Alias("aria-valuemin")]
    aria_valuenow: Annotated[float, Alias("aria-valuenow")]
    aria_valuetext: Annotated[str, Alias("aria-valuetext")]

    # Special attributes
    classes: Annotated[list[str], Alias("class")]  # merged with class_
    dataset: Mapping[str, str | int | bool | float]  # renders data-* attributes
    attrs: Mapping[str, str | int | bool | float | list[str]]  # raw attributes


class HtmxAttrs(Attrs, total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """

    hx_get: Annotated[URLType, Alias("hx-get")]
    hx_post: Annotated[URLType, Alias("hx-post")]
    hx_put: Annotated[URLType, Alias("hx-put")]
    hx_delete: Annotated[URLType, Alias("hx-delete")]
    hx_patch: Annotated[URLType, Alias("hx-patch")]

    hx_on: Annotated[str, Alias("hx-on")]
    hx_include: Annotated[str, Alias("hx-include")]
    hx_confirm: Annotated[str, Alias("hx-confirm")]
    hx_trigger: Annotated[str, Alias("hx-trigger")]
    hx_target: Annotated[Literal["this", "next", "previous"] | str, Alias("hx-target")]
    hx_select: Annotated[str, Alias("hx-select")]
    hx_select_oob: Annotated[str, Alias("hx-select-oob")]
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
        | str,
        Alias("hx-swap"),
    ]
    hx_swap_oob: Annotated[Literal[True] | str, Alias("hx-swap-oob")]
    hx_vals: Annotated[str, Alias("hx-vals")]
    hx_sync: Annotated[str, Alias("hx-sync")]
    # A string is a config in htmx 4, for example "swap:outerSync target:#main"
    hx_boost: Annotated[bool | str, Alias("hx-boost")]
    hx_indicator: Annotated[str, Alias("hx-indicator")]
    hx_push_url: Annotated[URLType | bool, Alias("hx-push-url")]
    hx_history: Annotated[bool, Alias("hx-history")]
    hx_history_elt: Annotated[Literal[True] | str, Alias("hx-history-elt")]
    hx_ext: Annotated[str, Alias("hx-ext")]
    # htmx 2: do not process this element, htmx 4: selector of elements to disable
    # Like hx_ignore below, it applies in htmx 2 even as "false"
    hx_disable: Annotated[Literal[True] | str, Alias("hx-disable")]
    hx_disabled_elt: Annotated[str, Alias("hx-disabled-elt")]
    hx_disinherit: Annotated[str, Alias("hx-disinherit")]
    hx_encoding: Annotated[str, Alias("hx-encoding")]
    hx_headers: Annotated[str, Alias("hx-headers")]
    hx_params: Annotated[str, Alias("hx-params")]
    # Applies whenever it is present, even as "false", so only True is allowed
    hx_preserve: Annotated[Literal[True], Alias("hx-preserve")]
    hx_prompt: Annotated[str, Alias("hx-prompt")]
    hx_replace_url: Annotated[URLType, Alias("hx-replace-url")]
    hx_request: Annotated[str, Alias("hx-request")]
    hx_validate: Annotated[bool, Alias("hx-validate")]
    hx_ws: Annotated[str, Alias("hx-ws")]
    hx_sse: Annotated[str, Alias("hx-sse")]

    # New in htmx 4
    hx_query: Annotated[URLType, Alias("hx-query")]
    hx_action: Annotated[URLType, Alias("hx-action")]
    hx_method: Annotated[
        Literal["get", "post", "put", "patch", "delete", "query"] | str,
        Alias("hx-method"),
    ]
    hx_config: Annotated[str, Alias("hx-config")]
    # These apply whenever they are present, even as "false", so only True is allowed
    hx_ignore: Annotated[Literal[True], Alias("hx-ignore")]
    hx_morph_skip: Annotated[Literal[True], Alias("hx-morph-skip")]
    hx_morph_skip_children: Annotated[Literal[True], Alias("hx-morph-skip-children")]

    # Extensions
    ws_connect: Annotated[str, Alias("ws-connect")]
    ws_send: Annotated[str, Alias("ws-send")]
    sse_connect: Annotated[str, Alias("sse-connect")]
    sse_send: Annotated[str, Alias("sse-send")]
    sse_swap: Annotated[str, Alias("sse-swap")]


class WindowEventAttrs(Attrs, total=False):
    """Event Attributes for HTML elements."""

    on_afterprint: Annotated[str, Alias("onafterprint")]
    on_beforeprint: Annotated[str, Alias("onbeforeprint")]
    on_beforeunload: Annotated[str, Alias("onbeforeunload")]
    on_error: Annotated[str, Alias("onerror")]
    on_hashchange: Annotated[str, Alias("onhashchange")]
    on_load: Annotated[str, Alias("onload")]
    on_message: Annotated[str, Alias("onmessage")]
    on_offline: Annotated[str, Alias("onoffline")]
    on_online: Annotated[str, Alias("ononline")]
    on_pagehide: Annotated[str, Alias("onpagehide")]
    on_pageshow: Annotated[str, Alias("onpageshow")]
    on_popstate: Annotated[str, Alias("onpopstate")]
    on_resize: Annotated[str, Alias("onresize")]
    on_storage: Annotated[str, Alias("onstorage")]
    on_unhandledrejection: Annotated[str, Alias("onunhandledrejection")]
    on_unload: Annotated[str, Alias("onunload")]


class FormEventAttrs(Attrs, total=False):
    """Event Attributes for HTML Form elements."""

    on_blur: Annotated[str, Alias("onblur")]
    on_change: Annotated[str, Alias("onchange")]
    on_contextmenu: Annotated[str, Alias("oncontextmenu")]
    on_focus: Annotated[str, Alias("onfocus")]
    on_input: Annotated[str, Alias("oninput")]
    on_invalid: Annotated[str, Alias("oninvalid")]
    on_reset: Annotated[str, Alias("onreset")]
    on_search: Annotated[str, Alias("onsearch")]
    on_select: Annotated[str, Alias("onselect")]
    on_submit: Annotated[str, Alias("onsubmit")]


class KeyboardEventAttrs(Attrs, total=False):
    """Event Attributes for Keyboard events."""

    on_keydown: Annotated[str, Alias("onkeydown")]
    on_keypress: Annotated[str, Alias("onkeypress")]
    on_keyup: Annotated[str, Alias("onkeyup")]


class MouseEventAttrs(Attrs, total=False):
    """Event Attributes for Mouse events."""

    on_click: Annotated[str, Alias("onclick")]
    on_dblclick: Annotated[str, Alias("ondblclick")]
    on_mousedown: Annotated[str, Alias("onmousedown")]
    on_mousemove: Annotated[str, Alias("onmousemove")]
    on_mouseout: Annotated[str, Alias("onmouseout")]
    on_mouseover: Annotated[str, Alias("onmouseover")]
    on_mouseup: Annotated[str, Alias("onmouseup")]
    on_wheel: Annotated[str, Alias("onwheel")]


class DragEventAttrs(Attrs, total=False):
    """Event Attributes for Drag events."""

    on_drag: Annotated[str, Alias("ondrag")]
    on_dragend: Annotated[str, Alias("ondragend")]
    on_dragenter: Annotated[str, Alias("ondragenter")]
    on_dragleave: Annotated[str, Alias("ondragleave")]
    on_dragover: Annotated[str, Alias("ondragover")]
    on_dragstart: Annotated[str, Alias("ondragstart")]
    on_drop: Annotated[str, Alias("ondrop")]


class ClipboardEventAttrs(Attrs, total=False):
    """Event Attributes for Clipboard events."""

    on_copy: Annotated[str, Alias("oncopy")]
    on_cut: Annotated[str, Alias("oncut")]
    on_paste: Annotated[str, Alias("onpaste")]


class EventAttrs(
    WindowEventAttrs,
    FormEventAttrs,
    KeyboardEventAttrs,
    MouseEventAttrs,
    DragEventAttrs,
    ClipboardEventAttrs,
    total=False,
):
    """Event Attributes for HTML elements."""


class HtmlAndEventAttrs(HtmlAttrs, EventAttrs, total=False):
    """Common HTML and event attributes."""


class GlobalAttrs(HtmxAttrs, HtmlAndEventAttrs, total=False):
    """Global attributes for HTML elements."""


class HtmlTagAttrs(HtmlAttrs, total=False):
    xmlns: str


class MetaAttrs(HtmlAttrs, total=False):
    charset: str
    content: str
    http_equiv: Annotated[str, Alias("http-equiv")]
    media: str
    name: str
    property: str


class StyleAttrs(HtmlAndEventAttrs, total=False):
    blocking: str
    media: str
    nonce: str
    type: Literal["text/css"]


class ScriptAttrs(HtmlAttrs, total=False):
    async_: bool
    blocking: str
    crossorigin: Literal["anonymous", "use-credentials"]
    defer: bool
    fetchpriority: Literal["high", "low", "auto"]
    integrity: str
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
    src: str
    type: str


class HeadLinkAttrs(HtmlAttrs, total=False):
    as_: Annotated[str, Alias("as")]
    blocking: str
    crossorigin: Literal["anonymous", "use-credentials", True]
    fetchpriority: Literal["high", "low", "auto"]
    href: str
    hreflang: str
    imagesizes: str
    imagesrcset: str
    integrity: str
    media: str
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
    rel: str  # space-separated link types
    sizes: str
    type: str


class InputAttrs(GlobalAttrs, total=False):
    accept: str
    alt: str
    autocomplete: str  # "on", "off" or space-separated autofill tokens
    autofocus: bool
    capture: Literal["user", "environment"]
    checked: bool
    dirname: str
    disabled: bool
    form: str
    formaction: str
    formenctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    formmethod: Literal["get", "post", "dialog"]
    formnovalidate: bool
    formtarget: str
    height: int
    list: str
    max: float | str  # a number, or a date or time such as "2026-12-31"
    maxlength: int
    min: float | str
    minlength: int
    multiple: bool
    name: str
    pattern: str
    placeholder: str
    popovertarget: str
    popovertargetaction: Literal["show", "hide", "toggle"]
    readonly: bool
    required: bool
    size: int
    src: str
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
    value: str
    width: int


class OutputAttrs(GlobalAttrs, total=False):
    for_: Annotated[str, "for"]
    form: str
    name: str


class OptionAttrs(GlobalAttrs, total=False):
    disabled: bool
    label: str
    selected: bool
    value: str


class OptgroupAttrs(GlobalAttrs, total=False):
    disabled: bool
    label: str


class SelectAttrs(GlobalAttrs, total=False):
    autocomplete: str
    autofocus: bool
    disabled: bool
    form: str
    multiple: bool
    name: str
    required: bool
    size: int


class TextAreaAttrs(GlobalAttrs, total=False):
    autocomplete: str
    autofocus: bool
    cols: int
    dirname: str
    disabled: bool
    form: str
    maxlength: int
    minlength: int
    name: str
    placeholder: str
    readonly: bool
    required: bool
    rows: int
    wrap: Literal["hard", "soft"]


class FieldsetAttrs(GlobalAttrs, total=False):
    disabled: bool
    form: str
    name: str


class BlockquoteAttrs(GlobalAttrs, total=False):
    cite: str


class FormAttrs(GlobalAttrs, total=False):
    accept_charset: str
    action: str
    autocomplete: Literal["on", "off"]
    enctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    method: Literal["get", "post", "dialog"]
    name: str
    novalidate: bool
    rel: str  # space-separated link types
    target: str


class HyperlinkAttrs(GlobalAttrs, total=False):
    download: str
    href: str
    hreflang: str
    media: str
    ping: str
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
    rel: str  # space-separated link types
    target: str
    type: str


class ButtonAttrs(GlobalAttrs, total=False):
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
        | str
    )  # built-in keywords or custom "--*" commands
    commandfor: str
    disabled: bool
    form: str
    formaction: str
    formenctype: Literal[
        "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
    ]
    formmethod: Literal["get", "post", "dialog"]
    formnovalidate: bool
    formtarget: str
    popovertarget: str
    popovertargetaction: Literal["show", "hide", "toggle"]
    name: str
    type: Literal["submit", "reset", "button"]
    value: str


class LabelAttrs(GlobalAttrs, total=False):
    for_: Annotated[str, "for"]
    form: str


class TdAttrs(GlobalAttrs, total=False):
    colspan: int
    headers: str
    rowspan: int


class ThAttrs(GlobalAttrs, total=False):
    abbr: str
    colspan: int
    headers: str
    rowspan: int
    scope: Literal["col", "colgroup", "row", "rowgroup"]


class LiAttrs(GlobalAttrs, total=False):
    value: int


class ImgAttrs(GlobalAttrs, total=False):
    alt: str
    crossorigin: Literal["anonymous", "use-credentials"]
    decoding: Literal["sync", "async", "auto"]
    fetchpriority: Literal["high", "low", "auto"]
    height: int
    ismap: bool
    loading: Literal["eager", "lazy"]
    longdesc: str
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
    sizes: str
    src: str
    srcset: str
    usemap: str
    width: int


class SvgAttrs(GlobalAttrs, total=False):
    version: str
    xmlns: str
    height: float | str  # a number, or a length such as "2em" or "100%"
    width: float | str
    view_box: Annotated[str, Alias("viewBox")]
    clip_path: Annotated[str, Alias("clip-path")]
    clip_rule: Annotated[str, Alias("clip-rule")]
    fill: str
    fill_rule: Annotated[str, Alias("fill-rule")]
    stroke: str
    stroke_dasharray: Annotated[str, Alias("stroke-dasharray")]
    stroke_dashoffset: Annotated[str, Alias("stroke-dashoffset")]
    stroke_linecap: Annotated[str, Alias("stroke-linecap")]
    stroke_linejoin: Annotated[str, Alias("stroke-linejoin")]
    stroke_miterlimit: Annotated[str, Alias("stroke-miterlimit")]
    stroke_opacity: Annotated[str, Alias("stroke-opacity")]
    stroke_width: Annotated[str, Alias("stroke-width")]
    transform: str


class CircleAttrs(SvgAttrs, total=False):
    cx: str
    cy: str
    r: str


class LineAttrs(SvgAttrs, total=False):
    x1: str
    x2: str
    y1: str
    y2: str


class PathAttrs(SvgAttrs, total=False):
    d: str


class PolylineAttrs(SvgAttrs, total=False):
    points: str


class IframeAttrs(GlobalAttrs, total=False):
    allow: str
    allowfullscreen: bool
    allowpaymentrequest: bool
    csp: str
    credentialless: bool
    frameborder: str
    height: int
    loading: Literal["eager", "lazy"]
    name: str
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
    sandbox: str
    scrolling: str
    src: str
    srcdoc: str
    width: int


class ColAttrs(GlobalAttrs, total=False):
    span: int


class DelAttrs(GlobalAttrs, total=False):
    cite: str
    datetime: str


class InsAttrs(GlobalAttrs, total=False):
    cite: str
    datetime: str


class AreaAttrs(GlobalAttrs, total=False):
    alt: str
    coords: str
    download: str
    href: str
    hreflang: str
    media: str
    ping: str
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
    rel: str  # space-separated link types
    shape: Literal["rect", "circle", "poly", "default"]
    target: str
    type: str


class SlotAttrs(GlobalAttrs, total=False):
    name: str


class SourceAttrs(GlobalAttrs, total=False):
    height: int
    media: str
    sizes: str
    src: str
    srcset: str
    type: str
    width: int


class AudioAttrs(GlobalAttrs, total=False):
    autoplay: bool
    controls: bool
    controlslist: str
    crossorigin: Literal["anonymous", "use-credentials"]
    loop: bool
    mediagroup: str
    muted: bool
    preload: Literal["auto", "metadata", "none"]
    src: str


class BaseAttrs(GlobalAttrs, total=False):
    href: str
    target: str


class CanvasAttrs(GlobalAttrs, total=False):
    width: int
    height: int


class DataAttrs(GlobalAttrs, total=False):
    value: str


class DetailsAttrs(GlobalAttrs, total=False):
    name: str
    open: bool


class DialogAttrs(GlobalAttrs, total=False):
    closedby: Literal["any", "closerequest", "none"]
    open: bool


class EmbedAttrs(GlobalAttrs, total=False):
    height: int
    src: str
    type: str
    width: int


class MapAttrs(GlobalAttrs, total=False):
    name: str


class MeterAttrs(GlobalAttrs, total=False):
    form: str
    high: float
    low: float
    max: float
    min: float
    optimum: float
    value: float


class ObjectAttrs(GlobalAttrs, total=False):
    data: str
    form: str
    height: int
    name: str
    type: str
    typemustmatch: bool
    usemap: str
    width: int


class OlAttrs(GlobalAttrs, total=False):
    reversed: bool
    start: int
    type: Literal["1", "a", "A", "i", "I"]


class ParamAttrs(GlobalAttrs, total=False):
    name: str
    value: str


class ProgressAttrs(GlobalAttrs, total=False):
    max: float
    value: float


class QAttrs(HtmlAttrs, total=False):
    cite: str


class TimeAttrs(GlobalAttrs, total=False):
    datetime: str


class TrackAttrs(GlobalAttrs, total=False):
    default: bool
    kind: Literal["subtitles", "captions", "descriptions", "chapters", "metadata"]
    label: str
    src: str
    srclang: str


class VideoAttrs(GlobalAttrs, total=False):
    autoplay: bool
    controls: bool
    controlslist: str
    crossorigin: Literal["anonymous", "use-credentials"]
    disablepictureinpicture: bool
    disableremoteplayback: bool
    height: int
    loop: bool
    muted: bool
    playsinline: bool
    poster: str
    preload: Literal["auto", "metadata", "none"]
    src: str
    width: int
