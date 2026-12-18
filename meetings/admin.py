from django.contrib import admin

from .models import ActionItem, Meeting, Transcript


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "scheduled_at", "status")
    list_filter = ("status",)
    search_fields = ("title",)


admin.site.register(Transcript)
admin.site.register(ActionItem)
