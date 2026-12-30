"""The settings of Django for the tests."""

SECRET_KEY = "tests"  # noqa: S105
ROOT_URLCONF = "tests.contrib.urls"
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth"]
