import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import FlaggedEvent
from .serializers import FlaggedEventListSerializer, FlaggedEventDetailSerializer
PAGESIZE = 5

class FlaggedEventListView(APIView):


    def get(self, request):
        flagged_events = (FlaggedEvent.objects
                          .prefetch_related('flags')
                          .order_by('-created_at', '-id'))


        severity = request.query_params.get('severity')
        event_status = request.query_params.get('status')
        stream_type = request.query_params.get('stream_type')
        cursor_str = request.query_params.get('next_cursor')

        if severity:
            if severity not in FlaggedEvent.Severity.values:
                return Response(
                    {'error': f'Invalid severity. Choices: {FlaggedEvent.Severity.values}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            flagged_events = flagged_events.filter(max_severity=severity)

        if event_status:
            if event_status not in FlaggedEvent.Status.values:
                return Response(
                    {'error': f'Invalid status. Choices: {FlaggedEvent.Status.values}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            flagged_events = flagged_events.filter(status=event_status)

        if stream_type:
            if stream_type not in FlaggedEvent.StreamType.values:
                return Response(
                    {'error': f'Invalid stream type. Choices: {FlaggedEvent.StreamType.values}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            flagged_events = flagged_events.filter(stream_type=stream_type)

        if cursor_str:
            cursor_date = parse_datetime(cursor_str)
            if cursor_date is None:
                return Response(
                    {'error': 'Invalid cursor format. Use ISO-8601 datetime.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            flagged_events = flagged_events.filter(created_at__lt=cursor_date)

        has_next = flagged_events.count() > PAGESIZE
        items = list(flagged_events[: PAGESIZE])
        count = len(items)
        next_cursor = None
        if has_next:
            next_cursor = items[-1].created_at.isoformat()

        serialized = FlaggedEventListSerializer(items, many=True,
                                                context={'request': request}).data
        payload = {
            'count': count,
            'items': serialized,
            'has_next': has_next,
            'next_cursor': next_cursor,
        }
        return Response(payload)


class FlaggedEventDetailView(APIView):

    def get(self, request, pk: int):
        try:
            flagged_event = (FlaggedEvent
                             .objects
                             .prefetch_related('flags')
                             .get(pk=pk)
                             )
        except FlaggedEvent.DoesNotExist:
            return Response(
                {'error': f'Flagged event {pk} not found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = FlaggedEventDetailSerializer(flagged_event, context={'request': request})
        return Response(serializer.data)


@csrf_exempt
def review_event(request):
    if request.method == "POST":
        try:
            body = json.loads(request.body)
            event_id = body.get('event_id')
            reviewed_by = body.get('reviewed_by')
            notes = body.get('notes')

            event = get_object_or_404(FlaggedEvent, id=event_id)

            event.reviewed_by = reviewed_by
            event.reviewed_at = timezone.now()
            event.notes = notes
            event.save()


            return JsonResponse({'review_event': True}, status=status.HTTP_200_OK)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    return JsonResponse({"error": "Method not allowed"}, status=405)
