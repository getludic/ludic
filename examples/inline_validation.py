import re
from typing import Self, override

from examples import Page

from ludic.attrs import Attrs
from ludic.catalog.buttons import ButtonPrimary
from ludic.catalog.forms import Form, InputField
from ludic.catalog.headers import H1, H2
from ludic.catalog.messages import MessageSuccess
from ludic.catalog.quotes import Quote
from ludic.catalog.typography import Paragraph
from ludic.html import div, style
from ludic.web import Endpoint, LudicApp
from ludic.web.parsers import Parser

app = LudicApp(debug=True)
MAX_EMAIL_LENGTH = 254


class SignupAttrs(Attrs, total=False):
    email: str
    first_name: str
    last_name: str


def get_email_error(email: str) -> str | None:
    # Check the length first, the expression takes quadratic time on a long text.
    if len(email) > MAX_EMAIL_LENGTH or not re.fullmatch(
        r"[^\s@]+@[^\s@]+\.[^\s@]+", email
    ):
        return "Please enter a valid email address."
    if email != "test@test.com":
        return "That email is already taken. Please enter another email."
    return None


@app.get("/")
async def index() -> Page:
    return Page(
        H1("Inline Validation"),
        Quote(
            "This example shows how to do inline field validation, in this case "
            "of an email address.",
            source_url="https://htmx.org/examples/inline-validation/",
        ),
        H2("Demo"),
        Paragraph("The only email that will be accepted is test@test.com."),
        SignupForm(),
    )


@app.endpoint("/contact/")
class SignupForm(Endpoint[SignupAttrs]):
    @classmethod
    async def post(cls, data: Parser[SignupAttrs]) -> Self | MessageSuccess:
        attrs = data.validate()
        if get_email_error(attrs.setdefault("email", "")):
            return cls(**attrs)
        return MessageSuccess("Thank you for signing up!")

    @override
    def render(self) -> Form:
        first_name = self.attrs.get("first_name", "")
        last_name = self.attrs.get("last_name", "")
        return Form(
            EmailField(**self.attrs),
            InputField(label="First Name", name="first_name", value=first_name),
            InputField(label="Last Name", name="last_name", value=last_name),
            ButtonPrimary("Submit"),
            hx_post=self.url_for(SignupForm).path,
            hx_target="this",
            hx_swap="outerHTML",
        )


@app.endpoint("/contact/email/")
class EmailField(Endpoint[SignupAttrs]):
    styles = style.use(
        lambda theme: {
            ".error-message": {"color": theme.colors.danger},
            ".error input": {"box-shadow": f"0 0 3px {theme.colors.danger}"},
            ".valid input": {"box-shadow": f"0 0 3px {theme.colors.success.darken(1)}"},
        }
    )

    @classmethod
    async def post(cls, data: Parser[SignupAttrs]) -> Self:
        return cls(**data.validate())

    @override
    def render(self) -> div:
        email = self.attrs.get("email")
        error = None if email is None else get_email_error(email)
        status = [] if email is None else ["error" if error else "valid"]
        return div(
            InputField(
                label="Email Address",
                name="email",
                type="email",
                value=email or "",
                maxlength=MAX_EMAIL_LENGTH,
                hx_post=self.url_for(EmailField).path,
                hx_target="#email-field",
                hx_swap="outerHTML",
                # Submitting the form aborts the validation request of the field.
                hx_sync="closest form:abort",
            ),
            *([div(error, classes=["error-message"])] if error else []),
            id="email-field",
            classes=status,
        )
