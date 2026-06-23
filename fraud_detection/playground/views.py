import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from datetime import datetime as dt, time
from django.http import HttpResponse
from django.utils.timezone import make_aware
from .report.report_generator import generate_fraud_report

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

# ── Use Case 3: Generate PDF report ───────────────────────────
class FlaggedEventReportView(APIView):
    """
    GET /api/flagged-events/report/

    Generates and downloads a PDF report of flagged events.

    Query params (all optional):
      date_from   YYYY-MM-DD  (inclusive, based on created_at)
      date_to     YYYY-MM-DD  (inclusive, based on created_at)
      severity    low | medium | high | critical
      status      OPEN | REVIEWED | RESOLVED | FALSE_POSITIVE
      stream_type medicine_production | stock_order | factory_transfer |
                  pharmacy_order | stock_transfer | prescription | dispensing

    Returns:
      application/pdf — downloaded as fraud_report_<timestamp>.pdf
    """

    def get(self, request):

        filters = {}
        errors = []

        # ── severity ──────────────────────────────────────────
        severity = request.query_params.get('severity')
        if severity:
            if severity not in FlaggedEvent.Severity.values:
                errors.append(f'Invalid severity. Choices: {FlaggedEvent.Severity.values}')
            else:
                filters['severity'] = severity

        # ── status ────────────────────────────────────────────
        event_status = request.query_params.get('status')
        if event_status:
            if event_status not in FlaggedEvent.Status.values:
                errors.append(f'Invalid status. Choices: {FlaggedEvent.Status.values}')
            else:
                filters['status'] = event_status

        # ── stream_type ───────────────────────────────────────
        stream_type = request.query_params.get('stream_type')
        if stream_type:
            if stream_type not in FlaggedEvent.StreamType.values:
                errors.append(f'Invalid stream_type. Choices: {FlaggedEvent.StreamType.values}')
            else:
                filters['stream_type'] = stream_type

        # ── date_from ─────────────────────────────────────────
        date_from = None
        date_from_str = request.query_params.get('date_from')
        if date_from_str:
            try:
                date_from = dt.strptime(date_from_str, '%Y-%m-%d').date()
                filters['date_from'] = date_from_str
            except ValueError:
                errors.append('Invalid date_from. Use YYYY-MM-DD format.')

        # ── date_to ───────────────────────────────────────────
        date_to = None
        date_to_str = request.query_params.get('date_to')
        if date_to_str:
            try:
                date_to = dt.strptime(date_to_str, '%Y-%m-%d').date()
                filters['date_to'] = date_to_str
            except ValueError:
                errors.append('Invalid date_to. Use YYYY-MM-DD format.')

        if errors:
            return Response({'errors': errors}, status=status.HTTP_400_BAD_REQUEST)

        # ── Build filtered queryset ────────────────────────────
        qs = (
            FlaggedEvent.objects
            .prefetch_related('flags')
            .order_by('-created_at', '-id')
        )

        if severity:
            qs = qs.filter(max_severity=severity)
        if event_status:
            qs = qs.filter(status=event_status)
        if stream_type:
            qs = qs.filter(stream_type=stream_type)
        if date_from:
            qs = qs.filter(created_at__gte=make_aware(dt.combine(date_from, time.min)))
        if date_to:
            qs = qs.filter(created_at__lte=make_aware(dt.combine(date_to, time.max)))

        # ── Generate PDF ────────────────────────────────────────
        pdf_buffer = generate_fraud_report(qs, filters)

        filename = f'fraud_report_{dt.utcnow().strftime("%Y%m%d_%H%M%S")}.pdf'
        response = HttpResponse(pdf_buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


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


