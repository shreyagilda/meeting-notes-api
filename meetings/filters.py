import django_filters

from .models import ActionItem, Meeting


class MeetingFilter(django_filters.FilterSet):
    scheduled_after = django_filters.IsoDateTimeFilter(field_name="scheduled_at", lookup_expr="gte")
    scheduled_before = django_filters.IsoDateTimeFilter(field_name="scheduled_at", lookup_expr="lte")

    class Meta:
        model = Meeting
        fields = ["status", "scheduled_after", "scheduled_before"]


class ActionItemFilter(django_filters.FilterSet):
    class Meta:
        model = ActionItem
        fields = ["meeting", "done", "assignee"]
