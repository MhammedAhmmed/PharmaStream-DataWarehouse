"""
report_generator.py — Medical Fraud Detection Service
Generates a PDF report of FlaggedEvent records using reportlab.
"""

from io import BytesIO
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, HRFlowable,
)


_SEVERITY_COLOR = {
    'critical': colors.HexColor('#C0392B'),
    'high':     colors.HexColor('#E67E22'),
    'medium':   colors.HexColor('#F1C40F'),
    'low':      colors.HexColor('#27AE60'),
}

_SEVERITY_TEXT_COLOR = {
    'critical': colors.white,
    'high':     colors.white,
    'medium':   colors.black,
    'low':      colors.white,
}

_STATUS_LABEL = {
    'OPEN':           'Open',
    'REVIEWED':       'Reviewed',
    'RESOLVED':       'Resolved',
    'FALSE_POSITIVE': 'False Positive',
}

_STREAM_LABEL = {
    'medicine_production': 'Medicine Production',
    'stock_order':         'Stock Order',
    'factory_transfer':    'Factory Transfer',
    'pharmacy_order':      'Pharmacy Order',
    'stock_transfer':      'Stock Transfer',
    'prescription':        'Prescription',
    'dispensing':          'Dispensing',
}


PAGE_W, PAGE_H = landscape(A4)
MARGIN = 15 * mm

COL_WIDTHS = [
    18 * mm,   # #
    28 * mm,   # Severity
    42 * mm,   # Stream Type
    22 * mm,   # Stream ID
    50 * mm,   # Rule IDs
    28 * mm,   # Score
    30 * mm,   # Status
    49 * mm,   # Created At
]


def _styles():
    base = getSampleStyleSheet()
    cell = ParagraphStyle('cell', parent=base['Normal'], fontSize=7.5, leading=10)
    title = ParagraphStyle('report_title', parent=base['Title'], fontSize=16, spaceAfter=2 * mm)
    meta = ParagraphStyle('meta', parent=base['Normal'], fontSize=8,
                          textColor=colors.HexColor('#000000'))
    return cell, title, meta


def _build_filter_description(filters: dict) -> str:
    parts = []
    if filters.get('severity'):
        parts.append(f"Severity: <b>{filters['severity'].upper()}</b>")
    if filters.get('status'):
        parts.append(f"Status: <b>{_STATUS_LABEL.get(filters['status'], filters['status'])}</b>")
    if filters.get('stream_type'):
        parts.append(f"Stream: <b>{_STREAM_LABEL.get(filters['stream_type'], filters['stream_type'])}</b>")
    if filters.get('date_from'):
        parts.append(f"From: <b>{filters['date_from']}</b>")
    if filters.get('date_to'):
        parts.append(f"To: <b>{filters['date_to']}</b>")
    return '    |    '.join(parts) if parts else 'No filters applied — showing all records'


def generate_fraud_report(queryset, filters: dict) -> BytesIO:
    """
    Build a PDF fraud report and return it as a BytesIO buffer.

    Args:
        queryset:  FlaggedEvent queryset, already filtered, with
                   .prefetch_related('flags') applied by the caller
        filters:   dict of active filters, used only for the header text

    Returns:
        BytesIO — PDF bytes, seeked to position 0
    """
    cell_style, title_style, meta_style = _styles()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN,
        title='Fraud Detection Report',
        author='Medical Fraud Detection Service',
    )

    story = []
    story.append(Paragraph('Fraud Detection Report', title_style))
    story.append(Paragraph(
        f'Generated: {datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")}', meta_style))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(_build_filter_description(filters), meta_style))
    story.append(Spacer(1, 3 * mm))
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#CCCCCC')))
    story.append(Spacer(1, 3 * mm))

    events = list(queryset)
    total = len(events)
    story.append(Paragraph(f'Total records: <b>{total}</b>', meta_style))
    story.append(Spacer(1, 3 * mm))

    if total == 0:
        story.append(Paragraph('No flagged events match the selected filters.', cell_style))
        doc.build(story)
        buffer.seek(0)
        return buffer

    header = [
        Paragraph('<b>#</b>', cell_style),
        Paragraph('<b>Severity</b>', cell_style),
        Paragraph('<b>Stream Type</b>', cell_style),
        Paragraph('<b>Stream ID</b>', cell_style),
        Paragraph('<b>Rules Fired</b>', cell_style),
        Paragraph('<b>Score</b>', cell_style),
        Paragraph('<b>Status</b>', cell_style),
        Paragraph('<b>Created At</b>', cell_style),
    ]

    table_data = [header]
    row_styles = []

    for idx, event in enumerate(events, start=1):
        rule_ids = ', '.join(f.rule_id for f in event.flags.all())
        severity = event.max_severity
        bg_color = _SEVERITY_COLOR.get(severity, colors.grey)

        row = [
            Paragraph(str(idx), cell_style),
            Paragraph(f'<b>{severity.upper()}</b>', ParagraphStyle(
                f'sev_{idx}', parent=cell_style,
                textColor=_SEVERITY_TEXT_COLOR.get(severity, colors.white))),
            Paragraph(_STREAM_LABEL.get(event.stream_type, event.stream_type), cell_style),
            Paragraph(str(event.stream_id), cell_style),
            Paragraph(rule_ids or '—', cell_style),
            Paragraph(f'{float(event.fraud_score):.3f}', cell_style),
            Paragraph(_STATUS_LABEL.get(event.status, event.status), cell_style),
            Paragraph(
                event.created_at.strftime('%Y-%m-%d %H:%M') if event.created_at else '—',
                cell_style),
        ]
        table_data.append(row)
        row_styles.append((idx, bg_color))

    table = Table(table_data, colWidths=COL_WIDTHS, repeatRows=1)

    base_style = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 5),
        ('TOPPADDING', (0, 0), (-1, 0), 5),
        ('FONTSIZE', (0, 1), (-1, -1), 7.5),
        ('TOPPADDING', (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#DDDDDD')),
        ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor('#1A252F')),
        *[
            ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#F8F8F8'))
            for i in range(2, len(table_data), 2)
        ],
    ]

    for data_row_idx, bg_color in row_styles:
        base_style.append(('BACKGROUND', (1, data_row_idx), (1, data_row_idx), bg_color))

    table.setStyle(TableStyle(base_style))
    story.append(table)

    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(
        'This report is generated automatically by the Medical Fraud Detection Service. '
        'All flagged events require human review before any action is taken.',
        ParagraphStyle('footer', parent=meta_style, fontSize=7,
                       textColor=colors.HexColor('#888888')),
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer