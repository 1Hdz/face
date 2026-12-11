"""ASGI 配置。暴露 application 可调用对象。"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "face.settings")

application = get_asgi_application()
