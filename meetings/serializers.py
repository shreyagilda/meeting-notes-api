from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import ActionItem, Meeting, Transcript

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")
        read_only_fields = ("id",)

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs.get("username", ""), email=attrs.get("email", "")))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ActionItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActionItem
        fields = ("id", "meeting", "description", "assignee", "due_date", "done", "created_at")
        read_only_fields = ("id", "created_at")

    def validate_meeting(self, meeting):
        request = self.context["request"]
        if meeting.owner_id != request.user.id:
            raise serializers.ValidationError("Meeting not found.")
        return meeting


class TranscriptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transcript
        fields = ("content", "language", "created_at", "updated_at")
        read_only_fields = ("created_at", "updated_at")


class MeetingSerializer(serializers.ModelSerializer):
    action_item_count = serializers.SerializerMethodField()
    has_transcript = serializers.SerializerMethodField()

    class Meta:
        model = Meeting
        fields = (
            "id", "title", "scheduled_at", "status", "participants", "summary",
            "has_transcript", "action_item_count", "created_at", "updated_at",
        )
        read_only_fields = ("id", "summary", "created_at", "updated_at")

    def get_action_item_count(self, obj) -> int:
        count = getattr(obj, "action_item_count", None)  # annotated in list/detail queries
        return count if count is not None else obj.action_items.count()

    def get_has_transcript(self, obj) -> bool:
        return hasattr(obj, "transcript")

    def validate_participants(self, value):
        if not isinstance(value, list) or not all(isinstance(p, str) for p in value):
            raise serializers.ValidationError("participants must be a list of strings.")
        return value


class SummarySerializer(serializers.Serializer):
    summary = serializers.CharField()
    action_items = ActionItemSerializer(many=True)
