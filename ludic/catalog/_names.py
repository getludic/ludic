"""All names of the catalog, for ``from ludic import catalog as c``.

A new component is added here and nowhere else, a test finds a forgotten one.
"""

# isort: off
from .badges import Badge as Badge
from .buttons import (
    Button as Button,
    ButtonDanger as ButtonDanger,
    ButtonInfo as ButtonInfo,
    ButtonLink as ButtonLink,
    ButtonPrimary as ButtonPrimary,
    ButtonSecondary as ButtonSecondary,
    ButtonSuccess as ButtonSuccess,
    ButtonWarning as ButtonWarning,
)
from .cards import Card as Card
from .charts import BarChart as BarChart
from .forms import (
    ChoiceField as ChoiceField,
    FieldMeta as FieldMeta,
    Fields as Fields,
    Form as Form,
    FormField as FormField,
    InputField as InputField,
    Option as Option,
    SelectField as SelectField,
    TextAreaField as TextAreaField,
    create_fields as create_fields,
)
from .headers import (
    H1 as H1,
    H2 as H2,
    H3 as H3,
    H4 as H4,
    Anchor as Anchor,
    WithAnchor as WithAnchor,
)
from .icons import Icon as Icon, WithIcon as WithIcon
from .items import Key as Key, Pairs as Pairs, Value as Value
from .layouts import (
    Band as Band,
    Box as Box,
    Center as Center,
    Cluster as Cluster,
    Cover as Cover,
    Frame as Frame,
    Grid as Grid,
    Hero as Hero,
    Reel as Reel,
    Sidebar as Sidebar,
    Stack as Stack,
    Switcher as Switcher,
    WithSidebar as WithSidebar,
)
from .lists import Item as Item, List as List, NumberedList as NumberedList
from .loaders import LazyLoader as LazyLoader, Loading as Loading
from .messages import (
    Message as Message,
    MessageDanger as MessageDanger,
    MessageInfo as MessageInfo,
    MessageSuccess as MessageSuccess,
    MessageWarning as MessageWarning,
    Title as Title,
)
from .navigation import (
    NavBar as NavBar,
    NavHeader as NavHeader,
    Navigation as Navigation,
    NavItem as NavItem,
    NavSection as NavSection,
    Pagination as Pagination,
    TableOfContents as TableOfContents,
)
from .pages import (
    Body as Body,
    ColorSchemeToggle as ColorSchemeToggle,
    Head as Head,
    HtmlPage as HtmlPage,
)
from .quotes import Quote as Quote
from .shared import Kind as Kind
from .stats import Stat as Stat
from .tables import (
    ColumnMeta as ColumnMeta,
    Table as Table,
    TableHead as TableHead,
    TableRow as TableRow,
    create_rows as create_rows,
)
from .tabs import Tab as Tab, Tabs as Tabs
from .typography import (
    Code as Code,
    CodeBlock as CodeBlock,
    Link as Link,
    Paragraph as Paragraph,
)
