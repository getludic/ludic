from collections.abc import Mapping
from string.templatelib import Template
from typing import (
    Annotated,
    Any,
    Literal,
    Never,
    Protocol,
    TypeAlias,
    TypedDict,
    TypeVar,
)

from .styles.types import CSSProperties

AttrText: TypeAlias = str | Template
"""Text of an attribute, which can be written as a t-string.

Every TypedDict here has two forms. ``GlobalAttrs`` is the one to use for the attributes
of your components: its texts are ``str``, so ``render()`` can work with them. The
generic ``GlobalAttrsOf[AttrText]`` also takes t-strings, for a component that only
passes the texts on to an element.

The fields are in ``_GlobalAttrs[T, N]``, which is not for applications. ``N`` is
``None`` in the ``__init__`` of elements, where ``None`` leaves an attribute out, and
``Never`` everywhere else, so nobody has to expect ``None`` in ``self.attrs``. Its bound
is ``Literal[None]``, because ``None`` is the same as no bound when ``Parser`` reads it.
"""

_X = TypeVar("_X")
_N = TypeVar("_N", bound=Literal[None])
_OrNone: TypeAlias = _X | _N
"""``X | N`` for a TypedDict. Only the alias keeps mypy fast.

mypy replaces ``CSSProperties | Never`` with a copy of all its keys, which it then goes
through for every attribute of a call with ``**self.attrs``.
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


class _HtmlAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Common attributes for HTML elements."""

    id: T | N
    accesskey: T | N
    class_: Annotated[T | N, Alias("class")]
    # False is written as "false", unlike in the boolean attributes
    contenteditable: bool | Literal["true", "false", "plaintext-only"] | N
    dir: Literal["ltr", "rtl", "auto"] | N
    draggable: bool | Literal["true", "false"] | N
    enterkeyhint: (
        Literal["enter", "done", "go", "next", "previous", "search", "send"] | N
    )
    # Any value hides the element, even "false", so use False to show it
    hidden: bool | Literal["hidden", "until-found", "true"] | N
    inert: bool | N
    inputmode: (
        Literal["none", "text", "search", "tel", "url", "email", "numeric", "decimal"]
        | N
    )
    lang: T | N
    popover: bool | Literal["auto", "manual", "hint"] | N  # True means "auto"
    role: T | N
    slot: T | N
    spellcheck: bool | Literal["true", "false"] | N
    style: _OrNone[CSSProperties, N]
    tabindex: int | N
    title: T | N
    translate: Literal["yes", "no"] | N

    # Accessibility (WAI-ARIA 1.2) attributes
    # "false" often differs from a missing attribute, so most of these take strings, not
    # bool. The four that take bool write False as "false".
    # Leave the attribute out instead of using the value "undefined".
    aria_activedescendant: Annotated[T | N, Alias("aria-activedescendant")]
    aria_atomic: Annotated[Literal["true", "false"] | N, Alias("aria-atomic")]
    aria_autocomplete: Annotated[
        Literal["none", "inline", "list", "both"] | N, Alias("aria-autocomplete")
    ]
    aria_busy: Annotated[Literal["true", "false"] | N, Alias("aria-busy")]
    aria_checked: Annotated[
        bool | Literal["true", "false", "mixed"] | N, Alias("aria-checked")
    ]
    aria_colcount: Annotated[int | N, Alias("aria-colcount")]
    aria_colindex: Annotated[int | N, Alias("aria-colindex")]
    aria_colspan: Annotated[int | N, Alias("aria-colspan")]
    aria_controls: Annotated[T | N, Alias("aria-controls")]
    aria_current: Annotated[
        Literal["page", "step", "location", "date", "time", "true", "false"] | N,
        Alias("aria-current"),
    ]
    aria_describedby: Annotated[T | N, Alias("aria-describedby")]
    aria_details: Annotated[T | N, Alias("aria-details")]
    aria_disabled: Annotated[Literal["true", "false"] | N, Alias("aria-disabled")]
    aria_errormessage: Annotated[T | N, Alias("aria-errormessage")]
    aria_expanded: Annotated[
        bool | Literal["true", "false"] | N, Alias("aria-expanded")
    ]
    aria_flowto: Annotated[T | N, Alias("aria-flowto")]
    aria_haspopup: Annotated[
        Literal["true", "false", "menu", "listbox", "tree", "grid", "dialog"] | N,
        Alias("aria-haspopup"),
    ]
    aria_hidden: Annotated[Literal["true", "false"] | N, Alias("aria-hidden")]
    aria_invalid: Annotated[
        Literal["true", "false", "grammar", "spelling"] | N, Alias("aria-invalid")
    ]
    aria_keyshortcuts: Annotated[T | N, Alias("aria-keyshortcuts")]
    aria_label: Annotated[T | N, Alias("aria-label")]
    aria_labelledby: Annotated[T | N, Alias("aria-labelledby")]
    aria_level: Annotated[int | N, Alias("aria-level")]
    aria_live: Annotated[Literal["off", "polite", "assertive"] | N, Alias("aria-live")]
    aria_modal: Annotated[Literal["true", "false"] | N, Alias("aria-modal")]
    aria_multiline: Annotated[Literal["true", "false"] | N, Alias("aria-multiline")]
    aria_multiselectable: Annotated[
        Literal["true", "false"] | N, Alias("aria-multiselectable")
    ]
    aria_orientation: Annotated[
        Literal["horizontal", "vertical"] | N, Alias("aria-orientation")
    ]
    aria_owns: Annotated[T | N, Alias("aria-owns")]
    aria_placeholder: Annotated[T | N, Alias("aria-placeholder")]
    aria_posinset: Annotated[int | N, Alias("aria-posinset")]
    aria_pressed: Annotated[
        bool | Literal["true", "false", "mixed"] | N, Alias("aria-pressed")
    ]
    aria_readonly: Annotated[Literal["true", "false"] | N, Alias("aria-readonly")]
    # Space-separated tokens, for example "additions text"
    aria_relevant: Annotated[T | N, Alias("aria-relevant")]
    aria_required: Annotated[Literal["true", "false"] | N, Alias("aria-required")]
    aria_roledescription: Annotated[T | N, Alias("aria-roledescription")]
    aria_rowcount: Annotated[int | N, Alias("aria-rowcount")]
    aria_rowindex: Annotated[int | N, Alias("aria-rowindex")]
    aria_rowspan: Annotated[int | N, Alias("aria-rowspan")]
    aria_selected: Annotated[
        bool | Literal["true", "false"] | N, Alias("aria-selected")
    ]
    aria_setsize: Annotated[int | N, Alias("aria-setsize")]
    aria_sort: Annotated[
        Literal["none", "ascending", "descending", "other"] | N, Alias("aria-sort")
    ]
    aria_valuemax: Annotated[float | N, Alias("aria-valuemax")]
    aria_valuemin: Annotated[float | N, Alias("aria-valuemin")]
    aria_valuenow: Annotated[float | N, Alias("aria-valuenow")]
    aria_valuetext: Annotated[T | N, Alias("aria-valuetext")]

    # Special attributes
    classes: Annotated[list[str] | N, Alias("class")]  # merged with class_
    dataset: Mapping[str, T | int | bool | float] | N  # renders data-* attributes
    # Raw attributes. A dictionary or a list is data in names such as ``x-data``, and a
    # mapping cannot have a type for each name.
    attrs: Mapping[str, T | int | bool | float | Mapping[str, object] | list[Any]] | N


class HtmlAttrsOf[T: AttrText](_HtmlAttrs[T, Never], total=False):
    """Common attributes for HTML elements."""


class HtmlAttrs(HtmlAttrsOf[str], total=False):
    """Common attributes for HTML elements."""


class _HtmxAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """

    hx_get: Annotated[URLType | N, Alias("hx-get")]
    hx_post: Annotated[URLType | N, Alias("hx-post")]
    hx_put: Annotated[URLType | N, Alias("hx-put")]
    hx_delete: Annotated[URLType | N, Alias("hx-delete")]
    hx_patch: Annotated[URLType | N, Alias("hx-patch")]

    hx_on: Annotated[T | N, Alias("hx-on")]
    hx_include: Annotated[T | N, Alias("hx-include")]
    hx_confirm: Annotated[T | N, Alias("hx-confirm")]
    hx_trigger: Annotated[T | N, Alias("hx-trigger")]
    hx_target: Annotated[
        Literal["this", "next", "previous"] | T | N, Alias("hx-target")
    ]
    hx_select: Annotated[T | N, Alias("hx-select")]
    hx_select_oob: Annotated[T | N, Alias("hx-select-oob")]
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
            "innerMorph",  # This one and the next are new in htmx 4
            "outerMorph",
        ]
        | T
        | N,
        Alias("hx-swap"),
    ]
    hx_swap_oob: Annotated[Literal[True] | T | N, Alias("hx-swap-oob")]
    hx_vals: Annotated[
        T | Mapping[str, object] | N, Alias("hx-vals")
    ]  # Written as JSON
    hx_sync: Annotated[T | N, Alias("hx-sync")]
    # A string is a config in htmx 4, for example "swap:outerSync target:#main"
    hx_boost: Annotated[bool | T | N, Alias("hx-boost")]
    hx_indicator: Annotated[T | N, Alias("hx-indicator")]
    hx_push_url: Annotated[URLType | bool | N, Alias("hx-push-url")]
    hx_history: Annotated[bool | N, Alias("hx-history")]
    hx_history_elt: Annotated[Literal[True] | T | N, Alias("hx-history-elt")]
    hx_ext: Annotated[T | N, Alias("hx-ext")]
    # htmx 2: do not process this element, htmx 4: selector of elements to disable
    # Like hx_ignore below, it applies in htmx 2 even as "false"
    hx_disable: Annotated[Literal[True] | T | N, Alias("hx-disable")]
    hx_disabled_elt: Annotated[T | N, Alias("hx-disabled-elt")]
    hx_disinherit: Annotated[T | N, Alias("hx-disinherit")]
    hx_encoding: Annotated[T | N, Alias("hx-encoding")]
    hx_headers: Annotated[T | Mapping[str, object] | N, Alias("hx-headers")]
    hx_params: Annotated[T | N, Alias("hx-params")]
    # Applies whenever it is present, even as "false", so only True is allowed
    hx_preserve: Annotated[Literal[True] | N, Alias("hx-preserve")]
    hx_prompt: Annotated[T | N, Alias("hx-prompt")]
    hx_replace_url: Annotated[URLType | N, Alias("hx-replace-url")]
    hx_request: Annotated[T | N, Alias("hx-request")]
    hx_validate: Annotated[bool | N, Alias("hx-validate")]
    hx_ws: Annotated[T | N, Alias("hx-ws")]
    hx_sse: Annotated[T | N, Alias("hx-sse")]

    # New in htmx 4
    hx_query: Annotated[URLType | N, Alias("hx-query")]
    hx_action: Annotated[URLType | N, Alias("hx-action")]
    hx_method: Annotated[
        Literal["get", "post", "put", "patch", "delete", "query"] | T | N,
        Alias("hx-method"),
    ]
    hx_config: Annotated[T | N, Alias("hx-config")]
    # These apply whenever they are present, even as "false", so only True is allowed
    hx_ignore: Annotated[Literal[True] | N, Alias("hx-ignore")]
    hx_morph_skip: Annotated[Literal[True] | N, Alias("hx-morph-skip")]
    hx_morph_skip_children: Annotated[
        Literal[True] | N, Alias("hx-morph-skip-children")
    ]
    # Extensions that come with htmx 4
    hx_live: Annotated[T | N, Alias("hx-live")]
    hx_preload: Annotated[T | N, Alias("hx-preload")]

    # Extensions
    ws_connect: Annotated[T | N, Alias("ws-connect")]
    ws_send: Annotated[T | N, Alias("ws-send")]
    sse_connect: Annotated[T | N, Alias("sse-connect")]
    sse_close: Annotated[T | N, Alias("sse-close")]
    sse_send: Annotated[T | N, Alias("sse-send")]
    sse_swap: Annotated[T | N, Alias("sse-swap")]


class HtmxAttrsOf[T: AttrText](_HtmxAttrs[T, Never], total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """


class HtmxAttrs(HtmxAttrsOf[str], total=False):
    """HTMX attributes for HTML elements.

    See: https://htmx.org/
    """


class _WindowEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for HTML elements."""

    on_afterprint: Annotated[T | N, Alias("onafterprint")]
    on_beforeprint: Annotated[T | N, Alias("onbeforeprint")]
    on_beforeunload: Annotated[T | N, Alias("onbeforeunload")]
    on_error: Annotated[T | N, Alias("onerror")]
    on_hashchange: Annotated[T | N, Alias("onhashchange")]
    on_load: Annotated[T | N, Alias("onload")]
    on_message: Annotated[T | N, Alias("onmessage")]
    on_offline: Annotated[T | N, Alias("onoffline")]
    on_online: Annotated[T | N, Alias("ononline")]
    on_pagehide: Annotated[T | N, Alias("onpagehide")]
    on_pageshow: Annotated[T | N, Alias("onpageshow")]
    on_popstate: Annotated[T | N, Alias("onpopstate")]
    on_resize: Annotated[T | N, Alias("onresize")]
    on_storage: Annotated[T | N, Alias("onstorage")]
    on_unhandledrejection: Annotated[T | N, Alias("onunhandledrejection")]
    on_unload: Annotated[T | N, Alias("onunload")]


class WindowEventAttrsOf[T: AttrText](_WindowEventAttrs[T, Never], total=False):
    """Event Attributes for HTML elements."""


class WindowEventAttrs(WindowEventAttrsOf[str], total=False):
    """Event Attributes for HTML elements."""


class _FormEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for HTML Form elements."""

    on_blur: Annotated[T | N, Alias("onblur")]
    on_change: Annotated[T | N, Alias("onchange")]
    on_contextmenu: Annotated[T | N, Alias("oncontextmenu")]
    on_focus: Annotated[T | N, Alias("onfocus")]
    on_input: Annotated[T | N, Alias("oninput")]
    on_invalid: Annotated[T | N, Alias("oninvalid")]
    on_reset: Annotated[T | N, Alias("onreset")]
    on_search: Annotated[T | N, Alias("onsearch")]
    on_select: Annotated[T | N, Alias("onselect")]
    on_submit: Annotated[T | N, Alias("onsubmit")]


class FormEventAttrsOf[T: AttrText](_FormEventAttrs[T, Never], total=False):
    """Event Attributes for HTML Form elements."""


class FormEventAttrs(FormEventAttrsOf[str], total=False):
    """Event Attributes for HTML Form elements."""


class _KeyboardEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for Keyboard events."""

    on_keydown: Annotated[T | N, Alias("onkeydown")]
    on_keypress: Annotated[T | N, Alias("onkeypress")]
    on_keyup: Annotated[T | N, Alias("onkeyup")]


class KeyboardEventAttrsOf[T: AttrText](_KeyboardEventAttrs[T, Never], total=False):
    """Event Attributes for Keyboard events."""


class KeyboardEventAttrs(KeyboardEventAttrsOf[str], total=False):
    """Event Attributes for Keyboard events."""


class _MouseEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for Mouse events."""

    on_click: Annotated[T | N, Alias("onclick")]
    on_dblclick: Annotated[T | N, Alias("ondblclick")]
    on_mousedown: Annotated[T | N, Alias("onmousedown")]
    on_mousemove: Annotated[T | N, Alias("onmousemove")]
    on_mouseout: Annotated[T | N, Alias("onmouseout")]
    on_mouseover: Annotated[T | N, Alias("onmouseover")]
    on_mouseup: Annotated[T | N, Alias("onmouseup")]
    on_wheel: Annotated[T | N, Alias("onwheel")]


class MouseEventAttrsOf[T: AttrText](_MouseEventAttrs[T, Never], total=False):
    """Event Attributes for Mouse events."""


class MouseEventAttrs(MouseEventAttrsOf[str], total=False):
    """Event Attributes for Mouse events."""


class _DragEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for Drag events."""

    on_drag: Annotated[T | N, Alias("ondrag")]
    on_dragend: Annotated[T | N, Alias("ondragend")]
    on_dragenter: Annotated[T | N, Alias("ondragenter")]
    on_dragleave: Annotated[T | N, Alias("ondragleave")]
    on_dragover: Annotated[T | N, Alias("ondragover")]
    on_dragstart: Annotated[T | N, Alias("ondragstart")]
    on_drop: Annotated[T | N, Alias("ondrop")]


class DragEventAttrsOf[T: AttrText](_DragEventAttrs[T, Never], total=False):
    """Event Attributes for Drag events."""


class DragEventAttrs(DragEventAttrsOf[str], total=False):
    """Event Attributes for Drag events."""


class _ClipboardEventAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    """Event Attributes for Clipboard events."""

    on_copy: Annotated[T | N, Alias("oncopy")]
    on_cut: Annotated[T | N, Alias("oncut")]
    on_paste: Annotated[T | N, Alias("onpaste")]


class ClipboardEventAttrsOf[T: AttrText](_ClipboardEventAttrs[T, Never], total=False):
    """Event Attributes for Clipboard events."""


class ClipboardEventAttrs(ClipboardEventAttrsOf[str], total=False):
    """Event Attributes for Clipboard events."""


class _EventAttrs[T: AttrText, N: Literal[None]](
    _WindowEventAttrs[T, N],
    _FormEventAttrs[T, N],
    _KeyboardEventAttrs[T, N],
    _MouseEventAttrs[T, N],
    _DragEventAttrs[T, N],
    _ClipboardEventAttrs[T, N],
    total=False,
):
    """Event Attributes for HTML elements."""


class EventAttrsOf[T: AttrText](_EventAttrs[T, Never], total=False):
    """Event Attributes for HTML elements."""


class EventAttrs(EventAttrsOf[str], total=False):
    """Event Attributes for HTML elements."""


class _HtmlAndEventAttrs[T: AttrText, N: Literal[None]](
    _HtmlAttrs[T, N], _EventAttrs[T, N], total=False
):
    """Common HTML and event attributes."""


class HtmlAndEventAttrsOf[T: AttrText](_HtmlAndEventAttrs[T, Never], total=False):
    """Common HTML and event attributes."""


class HtmlAndEventAttrs(HtmlAndEventAttrsOf[str], total=False):
    """Common HTML and event attributes."""


class _GlobalAttrs[T: AttrText, N: Literal[None]](
    _HtmxAttrs[T, N], _HtmlAndEventAttrs[T, N], total=False
):
    """Global attributes for HTML elements."""


class GlobalAttrsOf[T: AttrText](_GlobalAttrs[T, Never], total=False):
    """Global attributes for HTML elements."""


class GlobalAttrs(GlobalAttrsOf[str], total=False):
    """Global attributes for HTML elements."""


class _HtmlTagAttrs[T: AttrText, N: Literal[None]](_HtmlAttrs[T, N], total=False):
    xmlns: T | N


class HtmlTagAttrsOf[T: AttrText](_HtmlTagAttrs[T, Never], total=False):
    pass


class HtmlTagAttrs(HtmlTagAttrsOf[str], total=False):
    pass


class _MetaAttrs[T: AttrText, N: Literal[None]](_HtmlAttrs[T, N], total=False):
    charset: T | N
    content: T | N
    http_equiv: Annotated[T | N, Alias("http-equiv")]
    media: T | N
    name: T | N
    property: T | N


class MetaAttrsOf[T: AttrText](_MetaAttrs[T, Never], total=False):
    pass


class MetaAttrs(MetaAttrsOf[str], total=False):
    pass


class _StyleAttrs[T: AttrText, N: Literal[None]](_HtmlAndEventAttrs[T, N], total=False):
    blocking: T | N
    media: T | N
    nonce: T | N
    type: Literal["text/css"] | N


class StyleAttrsOf[T: AttrText](_StyleAttrs[T, Never], total=False):
    pass


class StyleAttrs(StyleAttrsOf[str], total=False):
    pass


class _ScriptAttrs[T: AttrText, N: Literal[None]](_HtmlAttrs[T, N], total=False):
    async_: bool | N
    blocking: T | N
    crossorigin: Literal["anonymous", "use-credentials"] | N
    defer: bool | N
    fetchpriority: Literal["high", "low", "auto"] | N
    integrity: T | N
    nomodule: bool | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    src: T | N
    type: T | N


class ScriptAttrsOf[T: AttrText](_ScriptAttrs[T, Never], total=False):
    pass


class ScriptAttrs(ScriptAttrsOf[str], total=False):
    pass


class _HeadLinkAttrs[T: AttrText, N: Literal[None]](_HtmlAttrs[T, N], total=False):
    as_: Annotated[T | N, Alias("as")]
    blocking: T | N
    crossorigin: Literal["anonymous", "use-credentials", True] | N
    fetchpriority: Literal["high", "low", "auto"] | N
    href: T | N
    hreflang: T | N
    imagesizes: T | N
    imagesrcset: T | N
    integrity: T | N
    media: T | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    rel: T | N  # space-separated link types
    sizes: T | N
    type: T | N


class HeadLinkAttrsOf[T: AttrText](_HeadLinkAttrs[T, Never], total=False):
    pass


class HeadLinkAttrs(HeadLinkAttrsOf[str], total=False):
    pass


InputType: TypeAlias = Literal[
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


class _UntypedInputAttrs[T: AttrText, N: Literal[None]](
    _GlobalAttrs[T, N], total=False
):
    """The attributes of ``input`` except for its ``type``."""

    accept: T | N
    alt: T | N
    autocomplete: T | N  # "on", "off" or space-separated autofill tokens
    autofocus: bool | N
    capture: Literal["user", "environment"] | N
    checked: bool | N
    dirname: T | N
    disabled: bool | N
    form: T | N
    formaction: T | N
    formenctype: (
        Literal[
            "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
        ]
        | N
    )
    formmethod: Literal["get", "post", "dialog"] | N
    formnovalidate: bool | N
    formtarget: T | N
    height: int | N
    list: T | N
    max: float | T | N  # a number, or a date or time such as "2026-12-31"
    maxlength: int | N
    min: float | T | N
    minlength: int | N
    multiple: bool | N
    name: T | N
    pattern: T | N
    placeholder: T | N
    popovertarget: T | N
    popovertargetaction: Literal["show", "hide", "toggle"] | N
    readonly: bool | N
    required: bool | N
    size: int | N
    src: T | N
    step: float | Literal["any"] | N
    value: float | T | N
    width: int | N


class _InputAttrs[T: AttrText, N: Literal[None]](_UntypedInputAttrs[T, N], total=False):
    type: InputType | N


class InputAttrsOf[T: AttrText](_InputAttrs[T, Never], total=False):
    pass


class InputAttrs(InputAttrsOf[str], total=False):
    pass


class _OutputAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    for_: Annotated[T | N, "for"]
    form: T | N
    name: T | N


class OutputAttrsOf[T: AttrText](_OutputAttrs[T, Never], total=False):
    pass


class OutputAttrs(OutputAttrsOf[str], total=False):
    pass


class _OptionAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    disabled: bool | N
    label: T | N
    selected: bool | N
    value: float | T | N


class OptionAttrsOf[T: AttrText](_OptionAttrs[T, Never], total=False):
    pass


class OptionAttrs(OptionAttrsOf[str], total=False):
    pass


class _OptgroupAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    disabled: bool | N
    label: T | N


class OptgroupAttrsOf[T: AttrText](_OptgroupAttrs[T, Never], total=False):
    pass


class OptgroupAttrs(OptgroupAttrsOf[str], total=False):
    pass


class _SelectAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    autocomplete: T | N
    autofocus: bool | N
    disabled: bool | N
    form: T | N
    multiple: bool | N
    name: T | N
    required: bool | N
    size: int | N


class SelectAttrsOf[T: AttrText](_SelectAttrs[T, Never], total=False):
    pass


class SelectAttrs(SelectAttrsOf[str], total=False):
    pass


class _TextAreaAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    autocomplete: T | N
    autofocus: bool | N
    cols: int | N
    dirname: T | N
    disabled: bool | N
    form: T | N
    maxlength: int | N
    minlength: int | N
    name: T | N
    placeholder: T | N
    readonly: bool | N
    required: bool | N
    rows: int | N
    wrap: Literal["hard", "soft"] | N


class TextAreaAttrsOf[T: AttrText](_TextAreaAttrs[T, Never], total=False):
    pass


class TextAreaAttrs(TextAreaAttrsOf[str], total=False):
    pass


class _FieldsetAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    disabled: bool | N
    form: T | N
    name: T | N


class FieldsetAttrsOf[T: AttrText](_FieldsetAttrs[T, Never], total=False):
    pass


class FieldsetAttrs(FieldsetAttrsOf[str], total=False):
    pass


class _BlockquoteAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    cite: T | N


class BlockquoteAttrsOf[T: AttrText](_BlockquoteAttrs[T, Never], total=False):
    pass


class BlockquoteAttrs(BlockquoteAttrsOf[str], total=False):
    pass


class _FormAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    accept_charset: T | N
    action: T | N
    autocomplete: Literal["on", "off"] | N
    enctype: (
        Literal[
            "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
        ]
        | N
    )
    method: Literal["get", "post", "dialog"] | N
    name: T | N
    novalidate: bool | N
    rel: T | N  # space-separated link types
    target: T | N


class FormAttrsOf[T: AttrText](_FormAttrs[T, Never], total=False):
    pass


class FormAttrs(FormAttrsOf[str], total=False):
    pass


class _LinkedAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    """Attributes of ``a`` without ``href``, which a component can name differently."""

    download: T | N
    hreflang: T | N
    media: T | N
    ping: T | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    rel: T | N  # space-separated link types
    target: T | N
    type: T | N


class _HyperlinkAttrs[T: AttrText, N: Literal[None]](_LinkedAttrs[T, N], total=False):
    href: T | N


class HyperlinkAttrsOf[T: AttrText](_HyperlinkAttrs[T, Never], total=False):
    pass


class HyperlinkAttrs(HyperlinkAttrsOf[str], total=False):
    pass


class _ButtonAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    autofocus: bool | N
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
        | N
    )  # built-in keywords or custom "--*" commands
    commandfor: T | N
    disabled: bool | N
    form: T | N
    formaction: T | N
    formenctype: (
        Literal[
            "application/x-www-form-urlencoded", "multipart/form-data", "text/plain"
        ]
        | N
    )
    formmethod: Literal["get", "post", "dialog"] | N
    formnovalidate: bool | N
    formtarget: T | N
    popovertarget: T | N
    popovertargetaction: Literal["show", "hide", "toggle"] | N
    name: T | N
    type: Literal["submit", "reset", "button"] | N
    value: float | T | N


class ButtonAttrsOf[T: AttrText](_ButtonAttrs[T, Never], total=False):
    pass


class ButtonAttrs(ButtonAttrsOf[str], total=False):
    pass


class _LabelAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    for_: Annotated[T | N, "for"]
    form: T | N


class LabelAttrsOf[T: AttrText](_LabelAttrs[T, Never], total=False):
    pass


class LabelAttrs(LabelAttrsOf[str], total=False):
    pass


class _TdAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    colspan: int | N
    headers: T | N
    rowspan: int | N


class TdAttrsOf[T: AttrText](_TdAttrs[T, Never], total=False):
    pass


class TdAttrs(TdAttrsOf[str], total=False):
    pass


class _ThAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    abbr: T | N
    colspan: int | N
    headers: T | N
    rowspan: int | N
    scope: Literal["col", "colgroup", "row", "rowgroup"] | N


class ThAttrsOf[T: AttrText](_ThAttrs[T, Never], total=False):
    pass


class ThAttrs(ThAttrsOf[str], total=False):
    pass


class _LiAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    value: int | N


class LiAttrsOf[T: AttrText](_LiAttrs[T, Never], total=False):
    pass


class LiAttrs(LiAttrsOf[str], total=False):
    pass


class _ImgAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    alt: T | N
    crossorigin: Literal["anonymous", "use-credentials"] | N
    decoding: Literal["sync", "async", "auto"] | N
    fetchpriority: Literal["high", "low", "auto"] | N
    height: int | N
    ismap: bool | N
    loading: Literal["eager", "lazy"] | N
    longdesc: T | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    sizes: T | N
    src: T | N
    srcset: T | N
    usemap: T | N
    width: int | N


class ImgAttrsOf[T: AttrText](_ImgAttrs[T, Never], total=False):
    pass


class ImgAttrs(ImgAttrsOf[str], total=False):
    pass


class _SvgAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    version: T | N
    xmlns: T | N
    height: float | T | N  # a number, or a length such as "2em" or "100%"
    width: float | T | N
    view_box: Annotated[T | N, Alias("viewBox")]
    clip_path: Annotated[T | N, Alias("clip-path")]
    clip_rule: Annotated[T | N, Alias("clip-rule")]
    fill: T | N
    fill_rule: Annotated[T | N, Alias("fill-rule")]
    stroke: T | N
    stroke_dasharray: Annotated[float | T | N, Alias("stroke-dasharray")]
    stroke_dashoffset: Annotated[float | T | N, Alias("stroke-dashoffset")]
    stroke_linecap: Annotated[T | N, Alias("stroke-linecap")]
    stroke_linejoin: Annotated[T | N, Alias("stroke-linejoin")]
    stroke_miterlimit: Annotated[float | T | N, Alias("stroke-miterlimit")]
    stroke_opacity: Annotated[float | T | N, Alias("stroke-opacity")]
    stroke_width: Annotated[float | T | N, Alias("stroke-width")]
    transform: T | N


class SvgAttrsOf[T: AttrText](_SvgAttrs[T, Never], total=False):
    pass


class SvgAttrs(SvgAttrsOf[str], total=False):
    pass


class _CircleAttrs[T: AttrText, N: Literal[None]](_SvgAttrs[T, N], total=False):
    cx: float | T | N
    cy: float | T | N
    r: float | T | N


class CircleAttrsOf[T: AttrText](_CircleAttrs[T, Never], total=False):
    pass


class CircleAttrs(CircleAttrsOf[str], total=False):
    pass


class _LineAttrs[T: AttrText, N: Literal[None]](_SvgAttrs[T, N], total=False):
    x1: float | T | N
    x2: float | T | N
    y1: float | T | N
    y2: float | T | N


class LineAttrsOf[T: AttrText](_LineAttrs[T, Never], total=False):
    pass


class LineAttrs(LineAttrsOf[str], total=False):
    pass


class _PathAttrs[T: AttrText, N: Literal[None]](_SvgAttrs[T, N], total=False):
    d: T | N


class PathAttrsOf[T: AttrText](_PathAttrs[T, Never], total=False):
    pass


class PathAttrs(PathAttrsOf[str], total=False):
    pass


class _PolylineAttrs[T: AttrText, N: Literal[None]](_SvgAttrs[T, N], total=False):
    points: T | N


class PolylineAttrsOf[T: AttrText](_PolylineAttrs[T, Never], total=False):
    pass


class PolylineAttrs(PolylineAttrsOf[str], total=False):
    pass


class _IframeAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    allow: T | N
    allowfullscreen: bool | N
    allowpaymentrequest: bool | N
    csp: T | N
    credentialless: bool | N
    frameborder: T | N
    height: int | N
    loading: Literal["eager", "lazy"] | N
    name: T | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    # Space-separated tokens, for example "allow-forms allow-scripts".
    # An empty string is rendered and applies all restrictions.
    sandbox: T | N
    scrolling: T | N
    src: T | N
    srcdoc: T | N
    width: int | N


class IframeAttrsOf[T: AttrText](_IframeAttrs[T, Never], total=False):
    pass


class IframeAttrs(IframeAttrsOf[str], total=False):
    pass


class _ColAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    span: int | N


class ColAttrsOf[T: AttrText](_ColAttrs[T, Never], total=False):
    pass


class ColAttrs(ColAttrsOf[str], total=False):
    pass


class _DelAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    cite: T | N
    datetime: T | N


class DelAttrsOf[T: AttrText](_DelAttrs[T, Never], total=False):
    pass


class DelAttrs(DelAttrsOf[str], total=False):
    pass


class _InsAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    cite: T | N
    datetime: T | N


class InsAttrsOf[T: AttrText](_InsAttrs[T, Never], total=False):
    pass


class InsAttrs(InsAttrsOf[str], total=False):
    pass


class _AreaAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    alt: T | N
    coords: T | N
    download: T | N
    href: T | N
    hreflang: T | N
    media: T | N
    ping: T | N
    referrerpolicy: (
        Literal[
            "no-referrer",
            "no-referrer-when-downgrade",
            "origin",
            "origin-when-cross-origin",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
            "unsafe-url",
        ]
        | N
    )
    rel: T | N  # space-separated link types
    shape: Literal["rect", "circle", "poly", "default"] | N
    target: T | N
    type: T | N


class AreaAttrsOf[T: AttrText](_AreaAttrs[T, Never], total=False):
    pass


class AreaAttrs(AreaAttrsOf[str], total=False):
    pass


class _SlotAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    name: T | N


class SlotAttrsOf[T: AttrText](_SlotAttrs[T, Never], total=False):
    pass


class SlotAttrs(SlotAttrsOf[str], total=False):
    pass


class _SourceAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    height: int | N
    media: T | N
    sizes: T | N
    src: T | N
    srcset: T | N
    type: T | N
    width: int | N


class SourceAttrsOf[T: AttrText](_SourceAttrs[T, Never], total=False):
    pass


class SourceAttrs(SourceAttrsOf[str], total=False):
    pass


class _AudioAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    autoplay: bool | N
    controls: bool | N
    controlslist: T | N
    crossorigin: Literal["anonymous", "use-credentials"] | N
    loop: bool | N
    mediagroup: T | N
    muted: bool | N
    preload: Literal["auto", "metadata", "none"] | N
    src: T | N


class AudioAttrsOf[T: AttrText](_AudioAttrs[T, Never], total=False):
    pass


class AudioAttrs(AudioAttrsOf[str], total=False):
    pass


class _BaseAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    href: T | N
    target: T | N


class BaseAttrsOf[T: AttrText](_BaseAttrs[T, Never], total=False):
    pass


class BaseAttrs(BaseAttrsOf[str], total=False):
    pass


class _CanvasAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    width: int | N
    height: int | N


class CanvasAttrsOf[T: AttrText](_CanvasAttrs[T, Never], total=False):
    pass


class CanvasAttrs(CanvasAttrsOf[str], total=False):
    pass


class _DataAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    value: float | T | N


class DataAttrsOf[T: AttrText](_DataAttrs[T, Never], total=False):
    pass


class DataAttrs(DataAttrsOf[str], total=False):
    pass


class _DetailsAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    name: T | N
    open: bool | N


class DetailsAttrsOf[T: AttrText](_DetailsAttrs[T, Never], total=False):
    pass


class DetailsAttrs(DetailsAttrsOf[str], total=False):
    pass


class _DialogAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    closedby: Literal["any", "closerequest", "none"] | N
    open: bool | N


class DialogAttrsOf[T: AttrText](_DialogAttrs[T, Never], total=False):
    pass


class DialogAttrs(DialogAttrsOf[str], total=False):
    pass


class _EmbedAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    height: int | N
    src: T | N
    type: T | N
    width: int | N


class EmbedAttrsOf[T: AttrText](_EmbedAttrs[T, Never], total=False):
    pass


class EmbedAttrs(EmbedAttrsOf[str], total=False):
    pass


class _MapAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    name: T | N


class MapAttrsOf[T: AttrText](_MapAttrs[T, Never], total=False):
    pass


class MapAttrs(MapAttrsOf[str], total=False):
    pass


class _MeterAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    form: T | N
    high: float | N
    low: float | N
    max: float | N
    min: float | N
    optimum: float | N
    value: float | N


class MeterAttrsOf[T: AttrText](_MeterAttrs[T, Never], total=False):
    pass


class MeterAttrs(MeterAttrsOf[str], total=False):
    pass


class _ObjectAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    data: T | N
    form: T | N
    height: int | N
    name: T | N
    type: T | N
    typemustmatch: bool | N
    usemap: T | N
    width: int | N


class ObjectAttrsOf[T: AttrText](_ObjectAttrs[T, Never], total=False):
    pass


class ObjectAttrs(ObjectAttrsOf[str], total=False):
    pass


class _OlAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    reversed: bool | N
    start: int | N
    type: Literal["1", "a", "A", "i", "I"] | N


class OlAttrsOf[T: AttrText](_OlAttrs[T, Never], total=False):
    pass


class OlAttrs(OlAttrsOf[str], total=False):
    pass


class _ParamAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    name: T | N
    value: float | T | N


class ParamAttrsOf[T: AttrText](_ParamAttrs[T, Never], total=False):
    pass


class ParamAttrs(ParamAttrsOf[str], total=False):
    pass


class _ProgressAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    max: float | N
    value: float | N


class ProgressAttrsOf[T: AttrText](_ProgressAttrs[T, Never], total=False):
    pass


class ProgressAttrs(ProgressAttrsOf[str], total=False):
    pass


class _QAttrs[T: AttrText, N: Literal[None]](_HtmlAttrs[T, N], total=False):
    cite: T | N


class QAttrsOf[T: AttrText](_QAttrs[T, Never], total=False):
    pass


class QAttrs(QAttrsOf[str], total=False):
    pass


class _TimeAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    datetime: T | N


class TimeAttrsOf[T: AttrText](_TimeAttrs[T, Never], total=False):
    pass


class TimeAttrs(TimeAttrsOf[str], total=False):
    pass


class _TrackAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    default: bool | N
    kind: Literal["subtitles", "captions", "descriptions", "chapters", "metadata"] | N
    label: T | N
    src: T | N
    srclang: T | N


class TrackAttrsOf[T: AttrText](_TrackAttrs[T, Never], total=False):
    pass


class TrackAttrs(TrackAttrsOf[str], total=False):
    pass


class _VideoAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    autoplay: bool | N
    controls: bool | N
    controlslist: T | N
    crossorigin: Literal["anonymous", "use-credentials"] | N
    disablepictureinpicture: bool | N
    disableremoteplayback: bool | N
    height: int | N
    loop: bool | N
    muted: bool | N
    playsinline: bool | N
    poster: T | N
    preload: Literal["auto", "metadata", "none"] | N
    src: T | N
    width: int | N


class VideoAttrsOf[T: AttrText](_VideoAttrs[T, Never], total=False):
    pass


class VideoAttrs(VideoAttrsOf[str], total=False):
    pass
