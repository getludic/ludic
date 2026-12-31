r"""Values in JavaScript, JSON, CSS and addresses, where escaping does not help.

Browsers decode the HTML entities of an attribute before they run the code in it, and in
``script`` and ``style`` they do not decode them at all. So a value is not escaped for
HTML there, it is written as a value of that language. There is one rule:

    A value is only data. Between quotes it stays between them, and elsewhere it is
    a literal of its own. Only what the developer wrote or marked is code.

Two things keep it:

1. A small reader follows the code of the developer and says whether a value is inside
   of a text. It has to know only what can contain a quote: strings, comments, regular
   expressions and addresses in CSS.
2. In a text, everything but letters, digits and spaces is written as an escape, such as
   ``\u0027``. In JavaScript, the reader has to guess what a slash means after a block,
   after ``++``, after a few words and after a line break, and it does not know other
   languages. From there on, spaces are escaped too. So if it guessed wrong, a text is
   in the code as one name or number. That can read a variable of the page or break the
   script, but it cannot call anything, as ``new Foo`` would do.

This is about the code that the browser reads first. Code in a string that is run later,
as in ``setTimeout("f('{name}')")``, is a text here. Only the ones in ``x-data`` and
``x-bind`` of Alpine.js are known.

The functions with ``report`` call it with a message for the developer if they had to
change what the value means. Only ``ludic.code_checks`` uses it, during development.
"""

import json
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from decimal import Decimal
from functools import lru_cache
from html import unescape
from string.templatelib import Interpolation, Template, convert
from typing import Any, ClassVar, Final, Literal

from .utils import has_only_repr

type Language = Literal["js", "json", "css", "html", "htmx"]
type Report = Callable[[str], None] | None

# The directives of Alpine.js with a text or with nothing. Unknown ones are code,
# because own directives and plugins usually evaluate their value, as "x-tooltip" does.
# With ":dynamic", the plugins evaluate also their texts.
# A text written as code is a mistake to see, the other way round would be a hole.
_ALPINE_TEXTS: Final = (
    r"(?!.*:dynamic)"
    r"(ref|teleport|transition|cloak|ignore|collapse|mask|merge|target|sort:group)"
    r"([:.]|$)"
)
_LANGUAGES: Final[Mapping[Language, re.Pattern[str]]] = {
    "css": re.compile(r"style$"),
    "html": re.compile(r"srcdoc$"),
    "json": re.compile(r"(data-)?hx-(vals|headers)(:|$)"),
    # A text, which htmx 4 runs if it starts with "js:"
    "htmx": re.compile(
        r"(data-)?hx-(confirm|action|get|post|put|patch|delete|query)(:|$)"
    ),
    "js": re.compile(
        r"on-?[a-z]{3,}$"  # Events, but not "once" or "only"
        r"|(data-)?hx-(on([:-]|$)|(vars|request|config|live)(:|$))"
        rf"|[@:]|x-(?!{_ALPINE_TEXTS})"
    ),
}


_MAX_CACHED_NAME: Final = 100


def get_language(name: str) -> Language | None:
    """Get the language of an attribute, or None if it has a text."""
    if len(name) <= _MAX_CACHED_NAME:
        return _get_language(name)
    return _get_language.__wrapped__(name)


# The names can come from users, so only some of them are kept, and no long ones
@lru_cache(maxsize=512)
def _get_language(name: str) -> Language | None:
    for language, pattern in _LANGUAGES.items():
        if pattern.match(name.lower()):
            return language
    return None


_EVENT_RE: Final = re.compile(
    r"on|@|(data-)?hx-on|x-(on|init|effect)([:.]|$)", re.IGNORECASE
)


def is_event(name: str) -> bool:
    """Check if an attribute has statements that run, and not data or a condition."""
    return get_language(name) == "js" and bool(_EVENT_RE.match(name))


# Parts of t-strings


def is_escaped(value: Any) -> bool:
    """Check if the value is a text to escape, so it is not marked as ``Safe``.

    Only the class can say that. A field ``escape`` of an object, such as a row of
    a database or a dictionary with attributes, is data.
    """
    return bool(getattr(type(value), "escape", True))


def is_javascript(value: Any) -> bool:
    """Check if the value is marked as ``JavaScript``.

    ``Safe`` is not enough. It says that a text is safe as HTML, so it can be a comment
    of a user without dangerous tags, and that is still no code.
    """
    return bool(getattr(type(value), "is_javascript", False))


def format_interpolation(
    value: Any, conversion: Literal["a", "r", "s"] | None, format_spec: str
) -> str:
    """Apply a conversion and a format spec of a t-string like an f-string does.

    The result is always a plain ``str``, so it is escaped when rendered, even if the
    value is an element or ``Safe``. Neither ``repr()`` nor padding and truncating
    keeps markup valid, and a custom ``__format__`` can return anything, including
    a subclass of ``str`` marked as safe.

    Args:
        value: The interpolated value.
        conversion: The conversion, ``None`` if there is none.
        format_spec: The format spec, empty if there is none.

    Raises:
        TypeError: If the value does not support the format spec, which is the case
            for elements and nested t-strings, or if a nested t-string is converted
            with ``!s``.
    """
    if conversion == "s" and isinstance(value, Template):
        raise TypeError(
            "A nested t-string cannot be converted with !s, "
            "remove the conversion to render its content"
        )
    # Calling str() is not enough, it can return a subclass of str.
    return str.__str__(format(convert(value, conversion), format_spec))


def read_template(
    template: Template, is_code: Callable[[Any], bool]
) -> Iterator[tuple[str, Interpolation[Any] | None]]:
    """Get the parts of a t-string and of the t-strings nested in it.

    Args:
        template: The Template object from a t-string literal.
        is_code: Says which values the developer marked as code.

    Returns:
        The text and None for code, an empty text and the interpolation for a value.
    """
    for part in template:
        if isinstance(part, str):
            yield part, None
        elif part.conversion or part.format_spec:
            yield "", part
        elif isinstance(part.value, Template):
            yield from read_template(part.value, is_code)
        elif is_code(part.value):
            yield str(part.value), None
        else:
            yield "", part


def _to_text(value: Any) -> str:
    """Get the text of a value, also of a t-string in a dictionary."""
    if isinstance(value, Template):
        parts = read_template(value, is_code=lambda _: False)
        return "".join(
            [text if part is None else _get_text(part) for text, part in parts]
        )
    return str.__str__(value) if isinstance(value, str) else str(value)


def _get_text(part: Interpolation[Any]) -> str:
    if part.conversion or part.format_spec:
        return format_interpolation(part.value, part.conversion, part.format_spec)
    return _to_text(part.value)


# Reading code

_ESCAPE: Final = r"\\(?:\r\n|[\s\S])"


class _Reader:
    """Follows code to know whether its end is inside of a text.

    It reads every part only once and remembers just the place, so many values in a long
    script take no more time than the script itself.
    """

    # What starts a text, and what is in it together with its end. If the end is not
    # there, the pattern leaves out what can continue in the next part, as a backslash.
    starts: ClassVar[re.Pattern[str]]
    texts: ClassVar[Mapping[str, re.Pattern[str]]]

    def __init__(self) -> None:
        self.text = ""  # What started the text that is not closed yet
        self.rest = ""  # The end of the last part that can continue in the next one

    def is_in_text(self) -> bool:
        return bool(self.text)

    def read(self, part: str) -> None:
        part, position = self.rest + part, 0
        self.rest = ""
        while position < len(part):
            if self.text:
                match = self.texts[self.text].match(part, position)
                assert match  # The patterns match an empty text too
                position = match.end()
                if match["end"]:
                    self.end_text(match["end"])
                else:
                    self.rest = part[position:]
                    return
            elif match := self.starts.search(part, position):
                self.read_code(part[position : match.start()])
                position = match.end()
                self.start_text(match[0], is_last=position == len(part))
            else:
                self.read_code(part[position:], is_last=True)
                return

    def read_code(self, code: str, is_last: bool = False) -> None:
        raise NotImplementedError

    def start_text(self, start: str, is_last: bool) -> None:
        raise NotImplementedError

    def end_text(self, end: str) -> None:
        self.text = ""


def ascii_except(more: str) -> str:
    r"""Get the ASCII characters for a set, except ``more``, letters, digits and "_".

    So ``[^{ascii_except("-")}]`` is every character that can be in a name of CSS, and
    the same as ``[\w\x80-\U0010ffff-]``. For that one, Python makes a table with
    65,536 characters whenever it compiles a pattern, so the import would take twice
    as long.
    """
    known = f"_{more}"
    found = [x for x in map(chr, range(128)) if not x.isalnum() and x not in known]
    return re.escape("".join(found))


# JavaScript and JSON

# The spaces of JavaScript outside of ASCII. They are not the ones that Python knows.
_JS_WIDE_SPACES: Final = "\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_JS_SPACE: Final = rf"[ \t\r\n\v\f{_JS_WIDE_SPACES}]"
# Everything but letters, digits and the ordinary space. Others can have a meaning in
# a string, in a comment, in a regular expression, in HTML or in code.
_JS_CHARS_RE: Final = re.compile(f"[{ascii_except(' ')}{_JS_WIDE_SPACES}]")
_JS_NUMBER_RE: Final = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
# The start of a tag or of an entity, which the letters of a value could complete
_JS_TAG_RE: Final = re.compile(r"[<&][/!\w-]*\Z")


# A slash is a division after a value and starts a regular expression elsewhere. That is
# also after the brackets of a condition and after a block, but not after an object.
_JS_VALUE: Final = "]"
# A word is not a keyword after a dot, as in "stats.new". It is one after three dots.
_JS_WORD: Final = rf"(?<![\w$#])(?<!(?<!\.\.)\.)(?<!(?<!\.\.)\.{_JS_SPACE})"
_JS_BEFORE_VALUE: Final = rf"""(?: [(,=:\[!&|?*%~^</] | (?<!\+)\+ | (?<!-)- | {_JS_WORD}
    (?:return|typeof|instanceof|case|in|of|delete|void|throw|new|await|yield|default
    |extends) )"""
_JS_BEFORE_REGEX_RE: Final = re.compile(
    rf"(?: ^ | [>;{{}}] | {_JS_WORD}(?:do|else) | {_JS_BEFORE_VALUE} ){_JS_SPACE}*\Z",
    re.VERBOSE,
)
_JS_BEFORE_OBJECT_RE: Final = re.compile(
    rf"{_JS_BEFORE_VALUE}{_JS_SPACE}*\Z", re.VERBOSE
)
_JS_BEFORE_CONDITION_RE: Final = re.compile(
    rf"{_JS_WORD}(?:if|while|with|for(?:{_JS_SPACE}+await)?){_JS_SPACE}*\Z"
)
# Here a slash can mean both: after a block or an object, which look the same, after
# words that can be names too, and after "++", which can belong to the next value.
_JS_UNCLEAR_RE: Final = re.compile(
    rf"(?:\}}[;\]]|\+\+|--|{_JS_WORD}(?:of|await|yield)){_JS_SPACE}*\Z"
)
_JS_SPACES_RE: Final = re.compile(rf"{_JS_SPACE}+")
_JS_LINE_BREAK_RE: Final = re.compile(r"[\r\n\u2028\u2029]")


def _join_spaces(code: str) -> str:
    """Leave one character of all spaces in a row, a line break if it is in them."""
    return _JS_SPACES_RE.sub(
        lambda match: "\n" if _JS_LINE_BREAK_RE.search(match[0]) else " ", code
    )


class _JSReader(_Reader):
    starts = re.compile(r"//|/\*|<!--|-->|/|[\"'`(){}]")
    texts = {
        "'": re.compile(rf"(?:[^'\\\r\n]|{_ESCAPE})*+(?P<end>['\r\n])?"),
        '"': re.compile(rf'(?:[^"\\\r\n]|{_ESCAPE})*+(?P<end>["\r\n])?'),
        "`": re.compile(
            rf"(?:[^`\\$]|{_ESCAPE}|\$(?!\{{|\Z))*+(?P<end>`|\$\{{)?",
        ),
        "//": re.compile(r"[^\r\n\u2028\u2029]*+(?P<end>[\s\S])?"),
        "/*": re.compile(r"(?:[^*]|\*(?!/|\Z))*+(?P<end>\*/)?"),
        "/": re.compile(r"(?:[^/\\\r\n\[]|\\.)*+(?P<end>[/\r\n\[])?"),
        "[": re.compile(r"(?:[^\]\\\r\n]|\\.)*+(?P<end>[\]\r\n])?"),  # A class in it
    }

    def __init__(self) -> None:
        super().__init__()
        self.before = ""  # The last code, to know what a slash means
        self.after: list[str] = []  # What to have there after every open bracket
        self.has_guessed = False  # Whether the code could be read in another way too

    def is_in_text(self) -> bool:
        # A value cannot start with a slash or an asterisk, so this is no comment.
        return bool(self.text) or self.rest == "/" and self.is_before_regex()

    def is_before_regex(self) -> bool:
        """Check if a slash starts a regular expression here and is not a division."""
        before = _join_spaces(self.before)
        is_regex = bool(_JS_BEFORE_REGEX_RE.search(before))
        # After a line break, the slash can also start a new statement, as in "let a"
        if _JS_UNCLEAR_RE.search(before) or (not is_regex and before[-1:] == "\n"):
            self.has_guessed = True
        return is_regex

    def read_code(self, code: str, is_last: bool = False) -> None:
        self.before += code
        if len(self.before) > 200:
            self.before = _join_spaces(self.before)[-200:]

    def start_text(self, start: str, is_last: bool) -> None:
        if start in "({":
            before = _join_spaces(self.before)
            if start == "(":
                is_value = not _JS_BEFORE_CONDITION_RE.search(before)
            else:
                is_value = bool(_JS_BEFORE_OBJECT_RE.search(before))
            self.after.append(_JS_VALUE if is_value else ";")
            self.before = start
        elif start in ")}":
            if not self.after:
                self.has_guessed = True
            after = self.after.pop() if self.after else ";"
            if after == "`":  # The end of ${
                self.text = after
            else:
                self.before = after if start == ")" else start + after
        elif start == "/" and is_last:
            self.rest = start
        elif start == "/" and not self.is_before_regex():
            self.before = start
        elif start == "-->":  # A comment at the start of a line, but not in modules
            self.has_guessed = True
            self.before = ">"
        elif start == "<!--":
            self.has_guessed = True
            self.text = "//"
        else:
            self.text = start

    def end_text(self, end: str) -> None:
        text, self.text = self.text, ""
        if end == "[" or text == "[" and end == "]":
            self.text = "[" if end == "[" else "/"
        elif end == "${":
            self.before = ""
            self.after.append("`")
        elif text in ("//", "/*"):
            self.before += "\n"  # Also a line break inside of a comment is one
        else:
            self.before = _JS_VALUE


def _has_js_literal(value: Any) -> bool:
    """Check if the value is data or has a text of its own, as dates and enums do."""
    is_data = isinstance(value, Mapping | list | tuple | Template)
    return is_data or not has_only_repr(value)


def _get_js_advice(value: Any) -> str:
    """Get what to write instead of a value that has no text of its own."""
    if isinstance(value, bytes):
        return "Write .decode() to get its text."
    if isinstance(value, set | frozenset):
        return "It has no order, so write sorted(...) or list(...)."
    if isinstance(value, Iterable):
        return "Write list(...) to pass its items."
    if callable(value):
        return "Call it, or mark the name of a function as JavaScript(...)."
    return "Pass a dictionary with its data, or define __str__ in its class."


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float | Decimal)


def _format_js_number(value: Any, is_json: bool) -> str:
    if isinstance(value, Decimal):
        if value.is_finite():
            return Decimal.__str__(value)
        value = float(value)
    return json.dumps(value, allow_nan=not is_json)


def _format_js_key(key: Any, write: Callable[[str], str], is_json: bool) -> str:
    if key is None or isinstance(key, int | float):
        key = json.dumps(key)
    elif isinstance(key, Mapping | list | tuple) or has_only_repr(key):
        raise TypeError(f"The keys must be texts or numbers, not {type(key).__name__}")
    name = write(_to_text(key))
    # Without brackets, this one is not a key in JavaScript
    return f"[{name}]" if name == '"__proto__"' and not is_json else name


def format_js_data(value: Any, write: Callable[[str], str], is_json: bool) -> str:
    """Write a value as JSON, which is a literal of JavaScript too.

    A text is always a string, also if it looks like a number or like JSON.

    Args:
        value: The data. ``JavaScript`` in it is code.
        write: Writes a text as a string in quotes.
        is_json: Whether only JSON is allowed there and not any JavaScript.

    Raises:
        TypeError: If the value has only a ``repr`` for programmers.
    """
    if is_javascript(value):
        if is_json:
            raise TypeError(
                "JSON has only data, so JavaScript(...) cannot be in it. Pass the "
                'value itself. In htmx, code can be in hx_vals=t"js:{...}".'
            )
        return str(value)
    if isinstance(value, Mapping):
        items = [
            f"{_format_js_key(key, write, is_json)}: "
            f"{format_js_data(item, write, is_json)}"
            for key, item in value.items()
        ]
        return f"{{{', '.join(items)}}}"
    if isinstance(value, list | tuple):
        items = [format_js_data(item, write, is_json) for item in value]
        return f"[{', '.join(items)}]"
    if value is None or _is_number(value):
        return _format_js_number(value, is_json)
    if not _has_js_literal(value):
        name = "JSON" if is_json else "JavaScript"
        raise TypeError(
            f"{type(value).__name__} cannot be written in {name}. "
            f"{_get_js_advice(value)}"
        )
    return write(_to_text(value))


def _drop_repr(part: Interpolation[Any]) -> Interpolation[Any]:
    """Drop ``!r``, which people write to get quotes. A value gets them anyway."""
    is_repr = part.conversion == "r" and not part.format_spec
    return (
        Interpolation(part.value) if is_repr and _has_js_literal(part.value) else part
    )


# What the code before a value can be
_JS_KEY_RE: Final = re.compile(
    r"""[{,]\s*\[?\s*(?:([\w$]+)|"([^"\\]*)"|'([^'\\]*)')\s*\]?\s*:\s*\Z"""
)
_JS_TEXT_KEY_RE: Final = re.compile(
    r"""[{,]\s*\[?\s*(?:([\w$]+)|"([^"\\]*)"|'([^'\\]*)')\s*\]?\s*:\s*"""
    r"""(["'`])(?:(?!\4)[\s\S])*\Z"""
)
_JS_BEFORE_DOT_RE: Final = re.compile(r"(?<![\w$.\])\"'`])\Z")
_JS_DOT_RE: Final = re.compile(r"\.[^\W\d]|\.\$")

# Alpine.js runs a text under these keys of ``x-data``.
_ALPINE_HOOKS: Final = ("init", "destroy")
_ALPINE_DATA_RE: Final = re.compile(r"Alpine\s*\.\s*data\s*\(")


def _get_key(pattern: re.Pattern[str], code: str) -> str:
    """Get the key of an object for which the code ends with a value."""
    match = pattern.search(code)
    return (match[1] or match[2] or match[3] or "") if match else ""


class JSFormatter:
    """Writes values in one piece of JavaScript or JSON, which can have more parts.

    Args:
        is_json: Whether only JSON is allowed there and not any JavaScript.
        report: Called with a message if a value could be meant as code.
        name: The name of the attribute, in small letters.
        bind: Changes the attributes in a dictionary for ``x-bind``.
        has_other_language: Whether it is a language similar to JavaScript, for which
            the reader is only a guess.
    """

    def __init__(
        self,
        is_json: bool = False,
        report: Report = None,
        name: str = "",
        bind: Callable[[Mapping[Any, Any]], Mapping[str, Any]] | None = None,
        has_other_language: bool = False,
    ) -> None:
        self.is_json = is_json
        self.report = report
        self.name = name
        self.bind = bind
        self.reader = _JSReader()
        self.reader.has_guessed = has_other_language
        self.code: list[str] = []  # Not read yet, because no value came after it
        self.end = ""  # Of all code
        self.has_alpine_data = False  # Whether it can have objects for ``x-data``

    def read(self, code: str) -> None:
        """Read code of the developer."""
        self.has_alpine_data |= bool(_ALPINE_DATA_RE.search(code))
        self.code.append(code)
        self.end = f"{self.end}{code[-100:]}"[-100:]

    def write(self, value: Any) -> str:
        """Write code of the developer, a t-string with code, or data."""
        if isinstance(value, Template):
            return self.format(value)
        if isinstance(value, str):
            self.read(value)
            return value
        return self.format(Template(Interpolation(value)))

    def write_list(self, pieces: Iterable[Any]) -> str:
        """Write pieces of code. A line break ends a statement and a comment."""
        result: list[str] = []
        for piece in pieces:
            if piece is None:
                continue
            if result:
                self.reader.read("".join(self.code))
                self.code.clear()
                is_text = self.reader.is_in_text() and self.reader.text != "//"
                # In htmx 1, every line of "hx-on" can be another event
                is_line = not is_text and self.name not in ("hx-on", "data-hx-on")
                result.append("\n" if is_line else " ")
                self.read(result[-1])
            result.append(self.write(piece))
        return "".join(result)

    def format(self, template: Template) -> str:
        """Format a t-string with code."""
        if self.is_json and self.name and template.strings[0].lstrip()[:3] == "js:":
            self.is_json = False  # The values for htmx, which runs them
        parts = [*read_template(template, is_javascript)]
        result: list[str] = []
        for index, (code, part) in enumerate(parts):
            if part is None:
                self.read(code)
            else:
                after = parts[index + 1][0] if index + 1 < len(parts) else ";"
                self.reader.read("".join(self.code))
                self.code.clear()
                part = _drop_repr(part)
                if self.reader.is_in_text():
                    code = self._format_text(part)
                else:
                    code = self._format_literal(part, after)
                self.reader.read(code)
                self.end = f"{self.end}{code[-100:]}"[-100:]
            result.append(code)
        return "".join(result)

    def _escape(self, text: str) -> str:
        text = _JS_CHARS_RE.sub(lambda match: f"\\u{ord(match[0]):04x}", text)
        # Then a value in a wrong place is one name, and two could be "new Foo".
        return text.replace(" ", "\\u0020") if self.reader.has_guessed else text

    def _quote(self, text: str) -> str:
        return f'"{self._escape(text)}"'

    def _is_run_as_code(self, key: str) -> bool:
        """Check if Alpine.js runs the text with this key of an object."""
        if self.name == "x-data":
            return key in _ALPINE_HOOKS
        return self.name == "x-bind" and get_language(key) == "js"

    def _report_hook(self, key: str) -> None:
        if self.report:
            self.report(
                f"Alpine.js runs the text under the key {key!r} as code, so the value "
                "is left out. Write code there yourself, or mark it as JavaScript(...)."
            )

    def _format_url(self, text: str, key: str) -> str:
        """Keep a value from being an address with a script, as in ``:href``."""
        name = self.name.removeprefix("x-bind").removeprefix(":").partition(".")[0]
        if name in URL_ATTRS or self.name == "x-bind" and key in URL_ATTRS:
            return format_url(None, text, self.report, is_html=False)
        return text

    def _format_text(self, part: Interpolation[Any]) -> str:
        """Format a value inside of a text."""
        text = _get_text(part)
        if self.name and self.end.endswith(("'", '"', "`")):
            text = self._format_url(text, _get_key(_JS_TEXT_KEY_RE, self.end))
        if self.name in ("x-data", "x-bind"):
            key = _get_key(_JS_TEXT_KEY_RE, self.end)
            if self._is_run_as_code(key):
                self._report_hook(key)
                return ""
        if self.report and self.reader.text in ("/", "[", ""):
            report_js_pattern(text, self.report)
        if not text and self.reader.rest == "/":
            return "(?:)"  # Without a pattern, two slashes would be a comment
        text = self._escape(text)
        if text[:1].isalnum() and text[0].isascii() and _JS_TAG_RE.search(self.end):
            return f"\\u{ord(text[0]):04x}{text[1:]}"
        return text

    def _format_literal(self, part: Interpolation[Any], after: str) -> str:
        """Format a value outside of a text as a literal."""
        value, text = part.value, ""
        if part.conversion or part.format_spec:
            text = _get_text(part)
            # A number such as {price:.2f} is a number also when it is formatted.
            if not (_is_number(value) and _JS_NUMBER_RE.fullmatch(text)):
                value, text = text, ""
        elif self.report:
            report_js_value(value, self.report)
        value = self._adapt(value)
        if self.name and isinstance(value, str | Template) and not is_javascript(value):
            value = self._format_url(_to_text(value), _get_key(_JS_KEY_RE, self.end))
        text = text or format_js_data(value, self._quote, self.is_json)
        if self.report and text[0] == '"':
            report_js_place(self.end, after, self.report)
            has_statements = not self.name or is_event(self.name)
            if has_statements and is_escaped(part.value) and not self.is_json:
                report_js_statement(text, self.end, after, self.report)
        if text[0] == "-" and self.end.endswith("-"):
            return f" {text}"  # Two would be another operator
        if text[0] == "{" and self.end.rstrip().endswith("=>"):
            return f"({text})"  # The brackets of a function
        if (
            text.removeprefix("-").isdecimal()
            and _JS_DOT_RE.match(after)
            and _JS_BEFORE_DOT_RE.search(self.end)
        ):
            return f"({text})"  # The dot would belong to the number
        return text

    def _adapt(self, value: Any) -> Any:
        """Leave out or change what the attributes of Alpine.js do not take as data."""
        if self.has_alpine_data and isinstance(value, Mapping):
            return value if _get_key(_JS_KEY_RE, self.end) else self._drop_hooks(value)
        if self.name not in ("x-data", "x-bind", ":class", "x-bind:class"):
            return value
        key = _get_key(_JS_KEY_RE, self.end)
        if self._is_run_as_code(key):
            if self.bind:
                (text,) = self.bind({key: Template(Interpolation(value))}).values()
                return text
            self._report_hook(key)
            return None
        if key or not isinstance(value, Mapping):
            if self.report and key and self.name.endswith(":class"):
                report_js_class({key: value}, self.report)
            return value
        if self.bind:
            return self.bind(value)
        if self.name == "x-data":
            return self._drop_hooks(value)
        if self.report:
            report_js_class(value, self.report)
        return value

    def _drop_hooks(self, value: Mapping[Any, Any]) -> Mapping[Any, Any]:
        result = {**value}
        for name in _ALPINE_HOOKS:
            if name in result and not is_javascript(result[name]):
                self._report_hook(name)
                del result[name]
        return result


def format_js(template: Template, is_json: bool = False, report: Report = None) -> str:
    """Format a t-string with JavaScript or JSON.

    ``t"greet({name})"`` calls the function with a string, whatever the name is, and
    in ``t"greet('Hi {name}')"`` it stays between the quotes. Outside of quotes,
    numbers, booleans, None, dictionaries and lists are written as JSON. ``JavaScript``
    marks a part of the code, also inside of a dictionary or a list.

    Args:
        template: The Template object from a t-string literal.
        is_json: Whether only JSON is allowed there and not any JavaScript.
        report: Called with a message if a value could be meant as code.
    """
    return JSFormatter(is_json, report).format(template)


# Messages for the developer about values in JavaScript, see ``ludic.code_checks``

_JS_LIST_RE: Final = re.compile(r""",\s|["']\s*,|^[^,]*,[^,]*,""")
_JS_THOUSANDS_RE: Final = re.compile(r"-?\d{1,3}(,\d{3})+(\.\d+)?")
_JS_PATTERN_RE: Final = re.compile(
    r"\[[^\]]+\]|\\[dwsbDWSB]|\.[*+]|\(\?|[)\]][*+?{]|^\^|\w\|\w"
)
_JS_NAME_END_RE: Final = re.compile(r"[\w$]+\Z")
_JS_DECLARATION_RE: Final = re.compile(
    r"(?<![\w$.])(?:const|let|var|function|class)\s+\Z"
)
_JS_KEYWORDS: Final = frozenset(
    "return typeof instanceof case in of delete void throw new await yield else do "
    "default extends from import export as".split()
)
_JS_PROPERTY_RE: Final = re.compile(r"\s*(?:\?\.|\.(?!\.))\s*([^\W\d][\w$]*|\$[\w$]*)")
# What a string has, without the methods from the time when they made HTML
_JS_STRING_NAMES: Final = frozenset(
    "length at charAt charCodeAt codePointAt concat constructor endsWith includes "
    "indexOf isWellFormed lastIndexOf localeCompare match matchAll normalize padEnd "
    "padStart repeat replace replaceAll search slice split startsWith substr substring "
    "toLocaleLowerCase toLocaleString toLocaleUpperCase toLowerCase toString "
    "toUpperCase toWellFormed trim trimEnd trimLeft trimRight trimStart valueOf "
    "hasOwnProperty isPrototypeOf propertyIsEnumerable".split()
)


def _read_json(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError, RecursionError:
        return 0


def report_js_value(value: Any, report: Callable[[str], None]) -> None:
    """Report a text that looks like code or like data written by hand."""
    if not is_escaped(value):
        report(
            f"{type(value).__name__} in JavaScript is a text and not code, because it "
            "says only that the text is safe as HTML. Mark code as JavaScript(...)."
        )
        return
    if not isinstance(value, str):
        return
    text = value.strip()
    if text in ("true", "false", "null", "undefined"):
        report(
            f"The text {text!r} is a string in JavaScript too, and every string that "
            "is not empty counts as true. Pass True, False or None itself, without "
            "json.dumps(...) or str(...).lower()."
        )
    elif not isinstance(_read_json(text), int | float):
        report(
            "A text with JSON is a text in JavaScript too and not the data in it. "
            "Pass the data itself, without json.dumps(...)."
        )
    elif (
        _JS_LIST_RE.search(text)
        and not _JS_THOUSANDS_RE.fullmatch(text)
        and _read_json(f"[{text}]")
    ):
        report(
            "A text with a list is one string in JavaScript. Pass the list itself and "
            "without brackets around it, as in {ids}."
        )


def report_js_place(before: str, after: str, report: Callable[[str], None]) -> None:
    """Report a string that is in a place for a name."""
    name = _JS_NAME_END_RE.search(before)
    property_name = _JS_PROPERTY_RE.match(after)
    if (
        name
        and name[0] not in _JS_KEYWORDS
        or re.search(r"(?<!\.)\.\Z", before)
        or _JS_DECLARATION_RE.search(before)
        or (name := re.match(r"[\w$]+", after))
        and name[0] not in _JS_KEYWORDS
        or re.match(r"\s*(\?\.\s*)?\(|\s*=(?![=>])", after)
        or property_name
        and property_name[1] not in _JS_STRING_NAMES
    ):
        report(
            "A text in JavaScript is a string and not a name or a part of one, so it "
            "cannot be called, changed or be next to a dot or a letter. Mark a name "
            "that you wrote as JavaScript(...), or pass the text to a function."
        )


# What is around a statement. A line break ends one only between two words or values.
_JS_STATEMENT_RE: Final = re.compile(
    r"""(?:^|(?<!\$)\{|[;})]|([\w$]+|[\]"'`])[^\S\n]*\n)\s*\Z"""
)
_JS_STATEMENT_END_RE: Final = re.compile(r"\s*[;}]|[^\S\n]*\n\s*(?:[\w$]|\Z)")


def report_js_statement(
    text: str, before: str, after: str, report: Callable[[str], None]
) -> None:
    """Report a string that is a whole statement."""
    match = _JS_STATEMENT_RE.search(before)
    if (
        match
        and match[1] not in _JS_KEYWORDS
        and _JS_STATEMENT_END_RE.match(after)
        and text not in ('""', '"use strict"')
    ):
        report(
            "A text is a string in JavaScript, so this code does nothing. Mark code "
            "that you wrote as JavaScript(...)."
        )


def report_js_pattern(text: str, report: Callable[[str], None]) -> None:
    """Report a value in a regular expression that looks like a pattern."""
    if _JS_PATTERN_RE.search(text):
        report(
            "A value in a regular expression is a text to find and not a pattern. Mark "
            "a pattern that you wrote as JavaScript(...)."
        )


def report_js_class(classes: Mapping[Any, Any], report: Callable[[str], None]) -> None:
    """Report a condition of a class in Alpine.js that is a text."""
    for name, value in classes.items():
        if isinstance(value, str | Template) and value and not is_javascript(value):
            report(
                f"The condition of the class {str(name)!r} is a text, which is always "
                "true. Mark the condition as JavaScript(...)."
            )


# CSS

# Only these are spaces in CSS. Python has more of them, such as U+00A0, which is
# a letter there.
_CSS_SPACE: Final = r"[ \t\r\n\f]"
_CSS_CHARS_RE: Final = re.compile(f"[{ascii_except('-')}]")
# The start of a name, or of a comment, which can continue in the next part
_CSS_NAME_RE: Final = re.compile(
    rf"(?:[^{ascii_except('\0#@/<-')}]|\\(?:[0-9a-f]{{1,6}}{_CSS_SPACE}?|.?))*+\Z",
    re.DOTALL | re.IGNORECASE,
)
# Not in the end of another name, such as "#url(". Browsers read NUL as a letter.
_CSS_URL: Final = rf"(?<![^{ascii_except('\0#@&-')}])url\("
# They do not agree which characters outside of ASCII can be in a name, and "&" is
# replaced by the selector of the parent. "i", "k" and "s" are there because each is
# another case of a character outside of ASCII, such as "\u212a", the sign of Kelvin.
_CSS_UNCLEAR_URL: Final = r"(?<=[^\x00-\x7f]|[&iks])url\("
# What has a meaning for the CSS around it. The closed ones are whole and have none.
_CSS_PART_RE: Final = re.compile(
    rf"""
    (?P<closed>
        "(?:[^"\\\r\n\f]|{_ESCAPE})*+" | '(?:[^'\\\r\n\f]|{_ESCAPE})*+'
        | {_CSS_URL}{_CSS_SPACE}*+[^ \t\r\n\f"'()\\<*]*+{_CSS_SPACE}*+\)
        | /\*(?:[^*]|\*(?!/))*+\*/
    )
    | (?P<escape>\\[^\r\n\f])
    | /\* | {_CSS_URL}(?!{_CSS_SPACE}*["']) | {_CSS_UNCLEAR_URL} | <[a-z/!?]?
    | [;:@"'\\(){{}}\[\]]
    """,
    re.VERBOSE | re.IGNORECASE,
)
# An escape can hide the name "url", after which the rules for quotes are different.
_CSS_HIDDEN_NAME_RE: Final = re.compile(rf"\\.[^{ascii_except(' \t\r\n\f-')}]*+\(")
# The only place of "(" in a selector
_CSS_PSEUDO_CLASS_RE: Final = re.compile(rf":[^{ascii_except('-')}]+\Z")
# The end of a name, after which a value is a part of it, as in ".user-{name}". It can
# also be the name of the parent, as in "&-{name}".
_CSS_AFTER_NAME_RE: Final = re.compile(
    rf"(?:[^{ascii_except('\0.#&')}]|--|[^{ascii_except('&')}]-"
    r"|\\[0-9a-f]{1,6} |\\.)\Z",
    re.IGNORECASE,
)
_CSS_BEFORE_NAME_RE: Final = re.compile(f"[^{ascii_except('\0\\&-')}]")
_CSS_NAME_PART_RE: Final = re.compile(f"[^{ascii_except('-')}]*|%")
# Before a name, it can also be a number, or the start as in "{selector}__title"
_CSS_NAME_START_RE: Final = re.compile(
    rf"[+-]?\d+\.\d+|[+.#]?[^{ascii_except('-')}]*", re.ASCII
)
# Most values and names, for which nothing else has to be checked
_CSS_SIMPLE_RE: Final = re.compile(r"[a-zA-Z0-9 #.,%-]*")
_CSS_SIMPLE_NAME_RE: Final = re.compile(r"[a-zA-Z0-9 #.,%:>*_-]*")
_CSS_PAIRS: Final[Mapping[str, str]] = {"(": ")", "[": "]", "{": "}"}


class _CSSReader(_Reader):
    starts = re.compile(
        rf"[\"']|/\*|(?:{_CSS_URL}|{_CSS_UNCLEAR_URL})(?!{_CSS_SPACE}*[\"'])|\\[\s\S]",
        re.IGNORECASE,
    )
    texts = {
        "'": re.compile(rf"(?:[^'\\\r\n\f]|{_ESCAPE})*+(?P<end>['\r\n\f])?"),
        '"': re.compile(rf'(?:[^"\\\r\n\f]|{_ESCAPE})*+(?P<end>["\r\n\f])?'),
        "/*": re.compile(r"(?:[^*]|\*(?!/|\Z))*+(?P<end>\*/)?"),
        "url(": re.compile(rf"(?:[^)\\]|{_ESCAPE})*+(?P<end>\))?"),
    }

    def __init__(self) -> None:
        super().__init__()
        self.code = ""  # The last code since a text

    def read_code(self, code: str, is_last: bool = False) -> None:
        self.code = f"{self.code}{code}"[-100:]
        if is_last and (match := _CSS_NAME_RE.search(self.code)):
            self.code, self.rest = self.code[: match.start()], match[0]

    def start_text(self, start: str, is_last: bool) -> None:
        if start[0] == "\\":  # An escaped character, which starts nothing
            self.read_code(start, is_last)
        else:
            self.text, self.code = start.lower(), ""


@lru_cache(maxsize=1024)  # The styles of components are the same for every page
def _read_css_value(
    css: str,
    has_blocks: bool = False,
    is_name: bool = False,
    is_part: bool = False,
    selector: str | None = None,
) -> bool:
    """Check that CSS cannot end or change what is around it.

    Args:
        css: The value of a property, the name of one, or a selector.
        has_blocks: Whether it can have ``{}``, as the values of custom properties can.
        is_name: Whether it can have escapes, as in the selector ``.md\\:flex``.
        is_part: Whether it is a part of a t-string, where ``a: b`` would be a property
            and not a value.
        selector: The end of the selector before the CSS, None if it is not in one.
            Selectors of nested rules are joined, and there ``(`` could get the name
            ``url`` from the other one, after which the rules for quotes are different.
    """
    if not is_name:
        # It is written as an escape, which joins the name after it, as in "&url("
        css = css.replace("&", "_")
    elif (
        "\\" in css
        and _CSS_HIDDEN_NAME_RE.search(css)
        or "&" in css
        and unescape(css) != css  # An entity, which style has in svg
    ):
        return False
    ends: list[str] = []
    end = 0  # Of the last closed part
    for match in _CSS_PART_RE.finditer(css):
        char = match[0]
        # In "@media (400px<width)" it is an operator. Elsewhere it can start a tag.
        is_operator = char[0] == "<" and char != "</"
        if selector is not None and (
            char == "("
            and not _CSS_PSEUDO_CLASS_RE.search(
                f"{selector}{css[: match.start()]}"[-100:]
            )
            or char[0] in "uU"
        ):
            return False
        if match["closed"]:
            end = match.end()
        elif is_name and (match["escape"] or is_operator):
            continue
        elif char in _CSS_PAIRS and (char != "{" or has_blocks):
            ends.append(_CSS_PAIRS[char])
        elif char in (":", "@") and not (is_part and not ends) or char == ";" and ends:
            continue
        elif not ends or ends.pop() != char:
            return False
    # The next character of the CSS could start a comment or be escaped.
    return not ends and not css[end:].endswith(("/", "<", "\\"))


def _is_css_value(css: str, **options: Any) -> bool:
    # Long values are probably not repeated, so they are not kept in the memory
    check = _read_css_value if len(css) < 2000 else _read_css_value.__wrapped__
    return check(css, **options)


def _keep_ampersands(css: str) -> str:
    """Keep the ampersands of a value from being entities, which style has in svg."""
    return css.replace("&", "\\26 ") if "&" in css else css


def _is_css_name(text: str, before: str, after: str) -> bool:
    """Check that a value next to a name cannot add anything but a part of this name."""
    if _CSS_AFTER_NAME_RE.search(before):
        return bool(_CSS_NAME_PART_RE.fullmatch(text))
    return not _CSS_BEFORE_NAME_RE.match(after) or bool(
        _CSS_NAME_START_RE.fullmatch(text)
    )


def _escape_css(text: str, report: Report = None) -> str:
    """Write a text with escapes. Outside of a string, browsers ignore it then."""
    escaped = _CSS_CHARS_RE.sub(lambda match: f"\\{ord(match[0]):x} ", text)
    if report and escaped != text:
        short = text if len(text) <= 60 else f"{text[:60]}..."
        report(
            f"{short!r} is not one value or name in CSS, so its special characters are "
            "escaped and browsers ignore it. Write every property on its own, or mark "
            "CSS that you wrote as Safe(...)."
        )
    return escaped


def format_css_value(name: Any, value: Any, report: Report = None) -> Any:
    """Format the value of a CSS property, so that it stays the value of this property.

    A value with a semicolon, or with a bracket or a quote that has no pair, would add
    other properties and rules. Only a semicolon at its end is left out, because people
    write it there. ``Safe`` is written as it is.
    """
    if isinstance(value, str) and _CSS_SIMPLE_RE.fullmatch(value):
        return str.__str__(value)  # Of a subclass, such as ``Color``
    if isinstance(value, Template):
        return format_css(value, report)
    if isinstance(value, int | float) or not is_escaped(value):
        return value
    text = css = _to_text(value)
    if css.rstrip(" \t\r\n\f").endswith(";"):
        css = css.rstrip("; \t\r\n\f")
    if _is_css_value(css, has_blocks=str(name).startswith("--")):
        return _keep_ampersands(css)
    return _escape_css(text, report)


def format_css_name(name: Any, report: Report = None) -> Any:
    """Format the name of a CSS property or a selector, see ``format_css_value``.

    In a t-string, such as ``t"#card-{id}"``, the value is only a part of the name.
    """
    if type(name) is str and _CSS_SIMPLE_NAME_RE.fullmatch(name):
        return name
    if isinstance(name, Template):
        return format_css(name, report, is_name=True)
    if not isinstance(name, str) or not is_escaped(name):
        return name
    selector = None if name.startswith("@") else ""
    if _is_css_value(str.__str__(name), is_name=True, selector=selector):
        return name
    return _escape_css(name, report)


def _report_css_value(value: Any, report: Report) -> Report:
    """Report a value without a meaning in CSS, for which one message is enough."""
    if not (
        value is None or isinstance(value, Mapping | list | tuple | set | frozenset)
    ):
        return report
    if report:
        name = "None" if value is None else type(value).__name__
        report(
            f"{name} has no meaning in CSS, so browsers ignore it. Write a text, for "
            "example with ', '.join(...), or an empty one."
        )
    return None


def _is_in_css_name(text: str, before: str, after: str) -> bool:
    """Check if a value with escapes is a part of a selector, which works then."""
    if not _CSS_AFTER_NAME_RE.search(before) or not re.match(r"[^;}]*\{", after):
        return False
    if before.endswith("&-"):  # After the name of the parent
        return True
    name = f"{_CSS_CHARS_RE.split(before)[-1]}{text}"
    return bool(re.match(r"--|-?[^\W\d]", name))


def format_css(template: Template, report: Report = None, is_name: bool = False) -> str:
    """Format a t-string with CSS.

    A value is a value of a property or a part of it, also inside of a string. ``Safe``
    marks CSS with more properties or rules.

    Args:
        template: The Template object from a t-string literal.
        report: Called with a message if something is not only a value.
        is_name: Whether it is a selector or the name of a property.
    """
    reader = _CSSReader()
    result: list[str] = []
    end = ""  # Of the result
    parts = [*read_template(template, lambda value: not is_escaped(value))]
    is_selector = is_name and not parts[0][0].startswith("@") if parts else False
    for index, (text, part) in enumerate(parts):
        if part is not None:
            text = _get_text(part)
            after, next_part = (
                parts[index + 1] if index + 1 < len(parts) else ("", None)
            )
            if next_part is not None:
                after = _get_text(next_part)
            is_formatted = part.conversion or part.format_spec
            add = report if is_formatted else _report_css_value(part.value, report)
            if reader.is_in_text():
                text = _escape_css(text)
            elif _is_css_name(text, end, after) and _is_css_value(
                reader.rest + text,
                is_part=True,
                selector=end.removesuffix(reader.rest) if is_selector else None,
            ):
                text = _keep_ampersands(text)
            else:
                rest = "".join([text for text, _ in parts[index + 1 :]]) if add else ""
                if is_name:
                    rest += "{"
                text = _escape_css(
                    text, None if _is_in_css_name(text, end, rest) else add
                )
        reader.read(text)
        result.append(text)
        end = f"{end}{text[-20:]}"[-20:]
    return "".join(result)


# HTML in srcdoc

_HTML_CHARS_RE: Final = re.compile(f"[{ascii_except('.,-')}]")


def escape_html(text: str) -> str:
    """Escape a text in HTML that the developer wrote as a text.

    It can be anywhere there, also in an attribute without quotes or in a script, so
    everything that can have a meaning is written as an entity.
    """
    return _HTML_CHARS_RE.sub(lambda match: f"&#{ord(match[0])};", text)


# Addresses

# Attributes with an address that the browser opens
URL_ATTRS: Final = frozenset(
    {"href", "src", "action", "formaction", "data", "xlink:href"}
)
# Browsers ignore spaces and control characters before it and line breaks inside of it.
# For links and buttons with "hx-boost", htmx 4 runs "js:" too.
_SCRIPT_URL_RE: Final = re.compile(
    r"[\x00-\x20]*(?:js:|" + r"[\t\n\r]*".join("javascript:") + ")", re.IGNORECASE
)
# Every address that ``is_script_url`` can refuse starts with one of these. Nearly all
# others do not, and looking at one character is much faster.
SCRIPT_URL_START: Final = frozenset("jJ") | frozenset(map(chr, range(0x21)))
# These do nothing. People write them for links that have an event.
_EMPTY_SCRIPT_RE: Final = re.compile(r"javascript:(void(\(0\)| 0))?;?")
_HTMX_SCRIPT_RE: Final = re.compile(r"[\x00-\x20]*(js|javascript):", re.IGNORECASE)
_URL_START_RE: Final = re.compile(
    rf"(?:{'|'.join(sorted(URL_ATTRS))})\s*=\s*[\"']?\s*\Z", re.IGNORECASE
)


def starts_url(html: str) -> bool:
    """Check if an address starts at the end of HTML that the developer wrote."""
    return bool(_URL_START_RE.search(html))


def is_script_url(text: str) -> bool:
    """Check if browsers run the address as a script instead of opening it."""
    return bool(_SCRIPT_URL_RE.match(text)) and not _EMPTY_SCRIPT_RE.fullmatch(text)


def runs_in_htmx(text: str) -> bool:
    """Check if htmx 4 runs the text of an attribute, such as ``hx-confirm``."""
    return bool(_HTMX_SCRIPT_RE.match(text))


def format_url(
    value: Any, text: str, report: Report = None, is_html: bool = True
) -> str:
    """Make sure that an address does not run a script.

    An address with ``javascript:`` gets a scheme that browsers do not know, unless it
    is marked as ``JavaScript``.

    Args:
        value: The value of the attribute.
        text: The value formatted to a text, which can be escaped for HTML.
        report: Called with a message if the address is changed.
        is_html: Whether the text can have entities, which browsers decode.
    """
    # A plain text cannot have them, only one marked as safe.
    plain = text if type(value) is str or not is_html else unescape(text)
    if is_javascript(value) or not is_script_url(plain):
        return text
    if report:
        short = plain if len(plain) <= 60 else f"{plain[:60]}..."
        report(
            f"The address {short!r} would run a script, so it does nothing. Use an "
            "event such as on_click, or mark an address that you wrote as "
            "JavaScript(...)."
        )
    return f"unsafe:{text}"
