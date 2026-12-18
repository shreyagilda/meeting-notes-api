from django.db.models import Count
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from . import services
from .filters import ActionItemFilter, MeetingFilter
from .models import ActionItem, Meeting, Transcript
from .serializers import (
    ActionItemSerializer, MeetingSerializer, RegisterSerializer, SummarySerializer, TranscriptSerializer,
)


@extend_schema(exclude=True)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    return JsonResponse({"status": "ok"})


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class MeetingViewSet(viewsets.ModelViewSet):
    """CRUD for the current user's meetings, plus transcript and summary actions."""

    serializer_class = MeetingSerializer
    filterset_class = MeetingFilter
    search_fields = ["title", "transcript__content", "summary"]
    ordering_fields = ["scheduled_at", "created_at", "title"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
            return Meeting.objects.none()
        return (
            Meeting.objects.filter(owner=self.request.user)
            .select_related("transcript")
            .annotate(action_item_count=Count("action_items"))
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(request=TranscriptSerializer, responses=TranscriptSerializer)
    @action(detail=True, methods=["get", "put"], url_path="transcript")
    def transcript(self, request, pk=None):
        meeting = self.get_object()
        if request.method == "GET":
            if not hasattr(meeting, "transcript"):
                return Response({"detail": "No transcript uploaded yet."}, status=status.HTTP_404_NOT_FOUND)
            return Response(TranscriptSerializer(meeting.transcript).data)
        serializer = TranscriptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transcript, created = Transcript.objects.update_or_create(meeting=meeting, defaults=serializer.validated_data)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(TranscriptSerializer(transcript).data, status=code)

    @extend_schema(request=None, responses=SummarySerializer)
    @action(detail=True, methods=["post"], url_path="summarize")
    def summarize(self, request, pk=None):
        meeting = self.get_object()
        if not hasattr(meeting, "transcript"):
            return Response({"detail": "Upload a transcript before summarizing."}, status=status.HTTP_400_BAD_REQUEST)
        result = services.summarize(meeting.transcript.content)
        meeting.summary = result.summary
        meeting.save(update_fields=["summary", "updated_at"])
        meeting.action_items.filter(done=False).delete()  # regenerate open items, keep completed ones
        created = ActionItem.objects.bulk_create(
            [ActionItem(meeting=meeting, description=i["description"], assignee=i["assignee"]) for i in result.action_items]
        )
        data = {"summary": meeting.summary, "action_items": ActionItemSerializer(created, many=True, context={"request": request}).data}
        return Response(data)


class ActionItemViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
    mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet,
):
    serializer_class = ActionItemSerializer
    filterset_class = ActionItemFilter
    search_fields = ["description", "assignee"]
    ordering_fields = ["due_date", "created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ActionItem.objects.none()
        return ActionItem.objects.filter(meeting__owner=self.request.user).select_related("meeting")
