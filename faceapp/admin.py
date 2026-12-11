"""后台注册模型，便于在 Django Admin 中查看数据。"""
from django.contrib import admin

from .models import Person, FaceTemplate, RecognizeRecord


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("name", "staff_no", "department", "created_at")
    search_fields = ("name", "staff_no")


@admin.register(FaceTemplate)
class FaceTemplateAdmin(admin.ModelAdmin):
    list_display = ("person", "updated_at")


@admin.register(RecognizeRecord)
class RecognizeRecordAdmin(admin.ModelAdmin):
    list_display = ("created_at", "result", "person", "confidence", "message")
    list_filter = ("result",)
