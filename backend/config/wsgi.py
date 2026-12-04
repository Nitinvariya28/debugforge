"""WSGI application entrypoint."""

import os
from django.core.wsgi import get_wsgi_application

from config.mysql_compat import init_pymysql

init_pymysql()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
application = get_wsgi_application()
