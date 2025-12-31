from django.contrib import admin

# Register your models here.
from .models import Invite,Person

admin.site.register(Invite)
admin.site.register(Person)