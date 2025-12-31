# project_name/celery.py
import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "invite_sender.settings")

app = Celery("invite_sender")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
