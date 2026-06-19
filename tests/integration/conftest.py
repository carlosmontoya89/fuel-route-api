import os

import pytest


if os.environ.get("DJANGO_SETTINGS_MODULE") != "config.settings.dev":
    pytest.skip("PostGIS integration tests require DJANGO_SETTINGS_MODULE=config.settings.dev", allow_module_level=True)
