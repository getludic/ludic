"""The decorator ``compiled``, which writes the constant HTML of a function only once.

It changes the calls of the elements of :mod:`ludic.html` and :mod:`ludic.svg` in its
source::

    return tr(td(name), td(b("Role: "), role))
    return fill(tr, td, name, b, role)  # Simplified

The generated ``fill`` formats an f-string if the names still mean the same elements and
the values are texts and numbers. Otherwise the values wait for the normal renderer.

Only the text of the program is remembered, no other value is known at that time. Every
expression is evaluated in every call and in the same order. What cannot be compiled
stays in the function as it is.
"""

import ast
import linecache
import warnings
from collections.abc import Callable, Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from functools import cache, lru_cache
from types import CodeType, FunctionType, ModuleType
from typing import Any, Final

from . import html as elements
from . import svg
from .base import (
    _INHERITED,
    WRITERS,
    BaseElement,
    Context,
    _get_context,
    _write_base_element,
)
from .checks import check_call
from .contexts import SCRIPT_URL_START, URL_ATTRS, is_script_url
from .elements import Blank
from .format import PLAIN, RenderedHTML, escape, expand, format_html_attrs
from .types import Safe

# Constants with this prefix are replaced by objects in the compiled code.
_MARKER: Final = "ludic.compiler:"
# These values cannot change before they are rendered and f-strings write them as str().
_SIMPLE_TYPES: Final = frozenset({str, int, float, bool, type(None)})
_NOT_CONSTANT: Final = object()


class _Parts(tuple[Any, ...]):
    """More children from one expression: a t-string, a list or ``*children``."""


@dataclass
class _Slot:
    """The place of an expression that is evaluated in every call."""

    index: int
    is_text: bool = True  # Only a hint, the value is always checked

    @property
    def name(self) -> str:
        return f"v{self.index}"


@dataclass
class _Tag:
    """An element in the source. Its children and attributes are constants or slots."""

    cls: type[BaseElement]
    index: int  # The class is evaluated in every call too
    children: list[Any]
    attrs: dict[str, Any]
    html: Safe | None = None  # Of an element that has no slots

    def build(self, values: Any, light: bool = False) -> Any:
        """Create the element from the values of the slots as the source does.

        A light element has the HTML of constant elements instead of them.
        """
        children: list[Any] = []
        for child in self.children:
            if isinstance(child, _Tag):
                html = light and child.html
                children.append(html or child.build(values, light))
            elif not isinstance(child, _Slot):
                children.append(child)
            elif type(value := values[child.index]) is _Parts:
                children += value
            else:
                children.append(value)
        attrs = {
            key: values[value.index]
            if isinstance(value, _Slot)
            # A list of classes can be changed later, so every element has its own.
            else deepcopy(value)
            for key, value in self.attrs.items()
        }
        return values[self.index](*children, **attrs)


def _expand(element: Any) -> Any:
    """Change the element to the normal one, which has children and attributes."""
    if state := getattr(element, "_state", None):
        tag, values, _ = state
        normal = tag.build(values)
        # Threads can share an element, so all of them have to get the same objects.
        element.__dict__.setdefault("children", normal.children)
        element.__dict__.setdefault("attrs", normal.attrs)
        element.__class__ = tag.cls
        element.__dict__.pop("_state", None)
    return element


def _write_compiled(element: Any, out: list[str], context: Context) -> None:
    tag, values, html = getattr(element, "_state", None) or (None, (), None)
    if html:
        out.append(html)
        return
    if tag:  # If not, another thread has just expanded the element
        context = _get_context(element, context)
        element = tag.build(values, light=True)
    _write_base_element(element, out, context)


@cache
def _get_compiled_class(cls: Any) -> Any:
    """Get a subclass for elements which have only the values or the HTML so far."""

    def to_html(self: Any) -> str:
        out: list[str] = []
        _write_compiled(self, out, _INHERITED.contexts.get(id(self)))
        return RenderedHTML("".join(out))

    def get_property(name: str) -> property:
        return property(
            lambda self: _expand(self).__dict__[name],
            lambda self, value: setattr(_expand(self), name, value),
        )

    WRITERS[to_html] = _write_compiled
    namespace = {
        "__module__": cls.__module__,
        "__qualname__": cls.__qualname__,
        "__eq__": lambda self, other: _expand(self) == other,
        "__reduce_ex__": lambda self, version: _expand(self).__reduce_ex__(version),
        "children": get_property("children"),
        "attrs": get_property("attrs"),
        "to_html": to_html,
    }
    return type(cls)(cls.__name__, (cls,), namespace)


def _finish(value: Any) -> Any:
    """Do with a child what an element does when it is created: expand it."""
    if type(value) in PLAIN:
        return value
    if type(value) is _Parts:
        return value if PLAIN.issuperset(map(type, value)) else _Parts(expand(value))
    value = _Parts(expand((value,)))
    return value[0] if len(value) == 1 else value


def _get_finish(indexes: Sequence[int]) -> Callable[..., Any]:
    """Get a function for the children of an element that are not known to be texts."""

    def finish(*values: Any) -> list[Any]:
        result = [*values]
        for index in indexes:
            result[index] = _finish(values[index])
        return result

    return finish


def _get_format(cls: type[BaseElement], key: str) -> Callable[[Any], str]:
    """Get a function that formats one attribute with a space before it."""

    def format(value: Any) -> str:
        text = format_html_attrs({key: value}, cls.html_name)
        return f" {text}" if text else ""

    texts = {value: format(value) for value in (True, False)}
    return lambda value: texts[value] if type(value) is bool else format(value)


class _Writer:
    """Collects the parts of an f-string with the HTML of an element."""

    def __init__(self, tag: _Tag) -> None:
        self.nodes: list[ast.expr] = []
        self.tests: list[str] = []
        self.probe = ""  # The values that could need escaping or leaving out
        self.escapes: list[str] = []
        self.objects: dict[str, Any] = {}
        self.add_tag(tag)

    def add_html(self, html: str) -> None:
        if self.nodes and isinstance(last := self.nodes[-1], ast.Constant):
            last.value = f"{last.value!s}{html}"
        else:
            self.nodes.append(ast.Constant(str.__str__(html)))

    def add_value(self, name: str, test: str, escape: str) -> None:
        self.nodes.append(ast.FormattedValue(ast.Name(name), -1))
        self.tests.append(test)
        self.probe += f"{{{name}}}"
        self.escapes.append(f"{name} = {escape}")

    def add_tag(self, tag: _Tag) -> None:
        if tag.html:
            self.add_html(tag.html)
            return
        header = f"{tag.cls.html_header}\n" if tag.cls.html_header else ""
        self.add_html(f"{header}<{tag.cls.html_name}")
        self.add_attrs(tag)
        self.add_html(">")
        for child in tag.children:
            if isinstance(child, _Tag):
                self.add_tag(child)
            elif isinstance(child, _Slot):
                name = child.name
                # The most common types go first, looking in the set is slower.
                types = f"type({name}) is str or type({name}) is int"
                test = f"({types} or type({name}) in simple)"
                escaped = f"escape({name}) if type({name}) is str else {name}"
                escaped = f"'' if {name} is None else {escaped}"
                self.add_value(name, test, escaped)
            else:
                self.add_html(Blank(child).to_html())
        if not tag.cls.void_element:
            self.add_html(f"</{tag.cls.html_name}>")

    def add_attrs(self, tag: _Tag) -> None:
        """Add the attributes one by one, which is right if no two are related."""
        starts = set()
        if "dataset" in tag.attrs or "attrs" in tag.attrs:
            raise ValueError("The attributes are not known")
        for key, value in tag.attrs.items():
            format = _get_format(tag.cls, key)
            start = format("x").removesuffix('x"')
            # An empty value of an input depends on its type.
            is_related = tag.cls is elements.input and start == ' value="'
            if start in starts:
                raise ValueError("The attributes can be joined")
            starts.add(start)
            if not isinstance(value, _Slot):
                self.add_html(text := format(value))
                if not text and is_related:
                    raise ValueError("The attributes are related")
                continue
            name = value.name
            self.objects[f"format_{name}"] = format
            if value.is_text or is_related:
                self.add_html(start)
                test = f"type({name}) is str and {name}"
                if start[1:-2] in URL_ATTRS:
                    test += f" and ({name}[:1] not in script_start"
                    test += f" or not is_script_url({name}))"
                self.add_value(
                    name,
                    test,
                    f"format_{name}({name})[{len(start)}:-1]",
                )
                self.add_html('"')
            else:
                self.tests.append(f"type({name}) in simple")
                call = ast.Call(ast.Name(f"format_{name}"), [ast.Name(name)])
                self.nodes.append(ast.FormattedValue(call, -1))


_FILL: Final = """
def fill({args}):
    {unpack}
    values = ({values},)
    if not ({same}):
        return tag.build(values)
    html = None
    if {tests}:
        try:
            probe = f"{probe}"
            if escape(probe) is not probe or '"' in probe or "None" in probe:
                {escapes}
            html = HTML
        except ValueError:  # The integer has too many digits, which is raised later
            pass
    element = new(cls)
    element._state = tag, values, html
    return element
"""


def _get_fill(tag: _Tag, args: list[str], call: _Call) -> Callable[..., Any]:
    """Generate the function that is called with the values instead of the elements."""
    try:
        writer = _Writer(tag)
        tests = " and ".join(writer.tests) or "True"
    except ValueError:  # The normal renderer writes it
        writer, tests = _Writer(_Tag(elements.br, 0, [], {})), "False"
    # The values of an element with t-strings come together, see ``_get_finish``.
    names = [arg if arg.isidentifier() else f"group{i}" for i, arg in enumerate(args)]
    groups = [f"{arg} = group{i}" for i, arg in enumerate(args) if arg[0] == "("]
    source = _FILL.format(
        args=", ".join(names),
        unpack="; ".join(groups) or "pass",
        values=", ".join(f"v{index}" for index in range(call.count)),
        same=" and ".join(f"v{index} is class{index}" for index in call.classes),
        tests=tests,
        probe=writer.probe,
        escapes="; ".join(writer.escapes) or "pass",
    )
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and ast.unparse(node.value) == "HTML":
            node.value = ast.JoinedStr(writer.nodes)
    module = compile(ast.fix_missing_locations(tree), "<ludic.compiler>", "exec")
    objects = {
        **writer.objects,
        **{f"class{index}": cls for index, cls in call.classes.items()},
        "cls": _get_compiled_class(tag.cls),
        "tag": tag,
        "new": object.__new__,
        "simple": _SIMPLE_TYPES,
        "escape": escape,
        "is_script_url": is_script_url,
        "script_start": SCRIPT_URL_START,
    }
    return FunctionType(next(_get_nested(module)), objects)


# An expression, the name to which the generated function assigns it, and whether it can
# be a t-string or a list that the element has to expand.
type _Arguments = list[tuple[ast.expr, str, bool]]


@dataclass
class _Call:
    """What is known about the expressions in one compiled call."""

    count: int = 0
    classes: dict[int, type[BaseElement]] = field(default_factory=dict)
    # Names that nothing could change since they were evaluated
    known: dict[str, int] = field(default_factory=dict)


def _get_constant(node: ast.expr) -> Any:
    """Get the value if it is written in the source and ``_NOT_CONSTANT`` if not."""
    try:
        return ast.literal_eval(node)
    except ValueError, TypeError:
        return _NOT_CONSTANT


def _get_nested(code: CodeType) -> Iterator[CodeType]:
    """Get the code of all functions and classes in the code."""
    for item in code.co_consts:
        if isinstance(item, CodeType):
            yield item
            yield from _get_nested(item)


class _Compiler(ast.NodeTransformer):
    def __init__(self, function: FunctionType) -> None:
        self.globals = function.__globals__
        self.file = function.__code__.co_filename
        self.locals: set[str] = set()
        for code in (function.__code__, *_get_nested(function.__code__)):
            self.locals.update(code.co_varnames, code.co_cellvars, code.co_freevars)
        self.objects: dict[str, Any] = {}
        self.skipped: dict[str, None] = {}  # Without duplicates
        self.is_changed = False

    def get_object(self, value: Any) -> ast.expr:
        """Get an expression for any object, see ``_replace_constants``."""
        marker = f"{_MARKER}{len(self.objects)}"
        self.objects[marker] = value
        return ast.Constant(marker)

    def skip(self, node: ast.Call, reason: object) -> None:
        reason = f"line {node.lineno}: {ast.unparse(node.func)}: {reason}"
        self.skipped[reason] = None

    def get_class(self, node: ast.AST) -> Any:
        """Get the class if the node is a call of an element that can be compiled."""
        if not isinstance(node, ast.Call):
            return None
        scope, _, name = ast.unparse(node.func).partition(".")
        cls: Any = self.globals.get(scope)
        if type(cls) is ModuleType and name:
            cls, name = getattr(cls, name, None), ""
        if name or not isinstance(cls, type) or not issubclass(cls, BaseElement):
            return None

        if reason := self.get_reason(node, cls, scope):
            self.skip(node, reason)
            return None
        return cls

    def get_reason(self, node: ast.Call, cls: Any, scope: str) -> str | None:
        """Get the reason why the call has to stay as it is."""
        name = cls.__name__
        if cls not in (getattr(elements, name, None), getattr(svg, name, None)):
            return "it is not an element of ludic.html"
        writer = WRITERS.get(cls.to_html)
        # The checks during development wrap the writers of some elements.
        if getattr(writer, "__wrapped__", writer) is not _write_base_element:
            return "it has its own to_html()"
        if scope in self.locals:
            return f"{scope} is also a local name"
        if cls is elements.script and not all(
            isinstance(arg, ast.Constant | ast.JoinedStr) for arg in node.args
        ):
            return "a t-string in it is JavaScript and not a text"
        if cls.void_element and node.args:
            return "it cannot have children"
        if not all(keyword.arg for keyword in node.keywords):
            return "its attributes are unpacked"
        if [type(arg) for arg in node.args] == [ast.Starred]:
            # Python iterates a single *argument after it evaluates the keywords.
            if any(_get_constant(k.value) is _NOT_CONSTANT for k in node.keywords):
                return "it has only unpacked children and an attribute with a value"
        return None

    def add_tag(
        self, node: ast.Call, cls: type[BaseElement], call: _Call, parent: _Arguments
    ) -> _Tag:
        """Add the expressions in an element to the arguments of its parent.

        An element expands the t-strings and lists in its children after all its
        arguments are evaluated and before the next element is.
        """
        keys = [keyword.arg for keyword in node.keywords if keyword.arg]
        check_call(cls, keys, self.file, node.lineno, self.globals)
        slots = call.count - len(call.classes)
        args: _Arguments = []
        name = ast.unparse(node.func)
        if name not in call.known:
            call.known[name] = call.count
            call.classes[call.count] = cls
            parent.append((node.func, f"v{call.count}", False))
            call.count += 1
        class_index = call.known[name]

        children: list[Any] = []
        for arg in node.args:
            self.add_child(arg, children, call, args)
        attrs: dict[str, Any] = {}
        for keyword in node.keywords:
            assert keyword.arg
            value = _get_constant(keyword.value)
            if value is _NOT_CONSTANT:
                value = self.add_slot(keyword.value, call, args)
            attrs[keyword.arg] = value
        if unfinished := [index for index, arg in enumerate(args) if arg[2]]:
            single = len(args) == 1
            finish = _finish if single else _get_finish(unfinished)
            target = args[0][1] if single else f"({', '.join(arg[1] for arg in args)})"
            value = ast.Call(self.get_object(finish), [arg[0] for arg in args], [])
            args = [(ast.copy_location(value, node), target, False)]
        parent += args
        tag = _Tag(cls, class_index, children, attrs)
        if call.count - len(call.classes) == slots:
            tag.html = Safe(tag.build(call.classes).to_html())
        return tag

    def add_slot(
        self, node: ast.expr, call: _Call, args: _Arguments, unfinished: bool = False
    ) -> _Slot:
        is_text = not isinstance(node, ast.Compare | ast.UnaryOp | ast.IfExp)
        slot = _Slot(call.count, is_text)
        args.append((self.visit(node), slot.name, unfinished))
        call.count += 1
        call.known.clear()
        return slot

    def add_child(
        self, node: ast.expr, children: list[Any], call: _Call, args: _Arguments
    ) -> None:
        if isinstance(node, ast.Constant):
            children.append(node.value)
        elif cls := self.get_class(node):
            assert isinstance(node, ast.Call)
            children.append(self.add_tag(node, cls, call, args))
        elif isinstance(node, ast.TemplateStr):
            for part in node.values:
                if not isinstance(part, ast.Interpolation):
                    self.add_child(part, children, call, args)
                elif part.conversion == -1 and part.format_spec is None:
                    self.add_child(part.value, children, call, args)
                else:
                    slot = self.add_slot(ast.TemplateStr([part]), call, args, True)
                    children.append(slot)
        elif isinstance(node, ast.Starred):
            node = ast.Tuple([node], ast.Load())
            parts = ast.Call(self.get_object(_Parts), [node], [])
            children.append(self.add_slot(parts, call, args, True))
        else:
            unfinished = not isinstance(node, ast.JoinedStr)
            children.append(self.add_slot(node, call, args, unfinished))

    def visit_Call(self, node: ast.Call) -> ast.AST:
        if not (cls := self.get_class(node)):
            return self.generic_visit(node)
        original, call = deepcopy(node), _Call()
        args: _Arguments = []
        try:
            tag = self.add_tag(node, cls, call, args)
        except Exception as error:  # Wrong constants, the same error comes later
            self.skip(node, error)
            return self.generic_visit(original)
        if not (tag.html or tag.attrs or _Tag in map(type, tag.children)):
            return self.generic_visit(original)  # Nothing would be faster

        fill = _get_fill(tag, [arg[1] for arg in args], call)
        self.is_changed = True
        result = ast.Call(self.get_object(fill), [arg[0] for arg in args], [])
        return ast.copy_location(result, original)


@lru_cache(maxsize=1)  # Functions in the same file are usually compiled one by one
def _parse(source: str) -> tuple[list[ast.stmt], list[Any]]:
    """Get the imports and the functions in the source."""
    nodes = [*ast.walk(ast.parse(source))]
    return (
        [node for node in nodes if isinstance(node, ast.Import | ast.ImportFrom)],
        [node for node in nodes if isinstance(node, ast.FunctionDef)],
    )


def _compile(node: Any, imports: list[ast.stmt], original: CodeType) -> CodeType:
    """Compile the function in the same scopes. Nothing of the result is executed.

    Python compiles the calls of imported names in another way, so it has to see them.
    """
    args = [ast.arg(name) for name in original.co_freevars]
    scopes = original.co_qualname.split(".")[:-1]
    while scopes:
        name = scopes.pop()
        if name == "<locals>":
            node = ast.FunctionDef(scopes.pop(), ast.arguments(args=args), [node])
        else:
            node = ast.ClassDef(name, body=[node])
    module = ast.fix_missing_locations(ast.Module([*imports, node]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # Python has already shown them
        code = compile(module, original.co_filename, "exec", dont_inherit=True)
    place = (original.co_name, original.co_firstlineno)
    codes = _get_nested(code)
    return next(item for item in codes if (item.co_name, item.co_firstlineno) == place)


def _replace_constants(code: CodeType, objects: dict[str, Any]) -> CodeType:
    return code.replace(
        co_consts=tuple(
            _replace_constants(item, objects)
            if isinstance(item, CodeType)
            else objects.get(item, item)
            if type(item) is str
            else item
            for item in code.co_consts
        )
    )


def _compile_function(function: FunctionType) -> None:
    """Replace the code of the function or raise an error with the reason why not."""
    code = function.__code__
    linecache.checkcache(code.co_filename)
    lines = linecache.getlines(code.co_filename, function.__globals__)
    imports, functions = _parse("".join(lines))
    for node in functions:
        first = min(item.lineno for item in (node, *node.decorator_list))
        if (node.name, first) == (code.co_name, code.co_firstlineno):
            node = deepcopy(node)
            break
    else:
        raise ValueError("its source is not available or it is not written with def")
    # The file can be newer than the running program, or another tool can have changed
    # the function. Then the source is not the one that would run.
    if _compile(node, imports, code) != code or _MARKER in ast.dump(node):
        raise ValueError("its source is not the code that runs")
    compiler = _Compiler(function)
    node = compiler.visit(node)
    if not compiler.is_changed:
        reason = "it has no element of ludic.html with constants or nested elements"
        raise ValueError("\n  ".join([reason, *compiler.skipped]))
    code = _compile(node, imports, code)
    function.__code__ = _replace_constants(code, compiler.objects)
    function.__dict__["__skipped__"] = [*compiler.skipped]


def compiled[**P, T: BaseElement](function: Callable[P, T]) -> Callable[P, T]:
    """Write the constant HTML in the source of a function only once.

    Use it for functions that render many times, such as the rows of a long table::

        @compiled
        def PersonRow(id: int, name: str) -> tr:
            return tr(td(name), td(button("Delete", hx_delete=f"/people/{id}")))

    The function returns the same HTML as without the decorator, because everything
    that is not a constant in its source is evaluated in every call. Only elements of
    :mod:`ludic.html` and :mod:`ludic.svg` are compiled. Components are rendered as
    usual. The ``render`` of a component with ``classes`` gets slower, because they are
    added to its element.

    Write attributes with values as f-strings. A t-string there gives the same HTML, but
    the normal renderer writes the element, which is slower.

    A warning says why if nothing could be compiled, for example when the source is not
    available. The function works in that case too. If only some of the elements are not
    compiled, the attribute ``__skipped__`` is a list of the reasons.

    Compiling takes as long as rendering a few hundred rows. Do not decorate a function
    inside of another one, which would compile it in every call.

    Args:
        function: The function that returns an element, it is changed in place.
    """
    try:
        if not isinstance(function, FunctionType):
            raise TypeError("it is not a function defined in Python")
        _compile_function(function)
    except Exception as error:
        name = getattr(function, "__qualname__", repr(function))
        warnings.warn(f"{name} is not compiled: {error}", stacklevel=2)
    return function
