import io
import json

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.domain.services.segment_meta import segment_action


def build_run_report_pdf(run, segment_rows):
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        title=f"SME Segmentor Report - {run.filename or run.run_id}",
    )

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    title_style.textColor = colors.HexColor("#0d6efd")
    title_style.fontSize = 22

    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["BodyText"],
        fontSize=10,
        textColor=colors.HexColor("#5f6b7a"),
        spaceAfter=12,
    )

    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1f2937"),
        spaceBefore=8,
        spaceAfter=8,
    )

    body_style = styles["BodyText"]
    body_style.leading = 15

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10,
        textColor=colors.white,
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=10,
        textColor=colors.HexColor("#1f2937"),
        splitLongWords=True,
    )

    metrics = json.loads(run.metrics_json) if run.metrics_json else {}
    selected_index = None
    if metrics.get("k_values") and run.num_clusters in metrics["k_values"]:
        selected_index = metrics["k_values"].index(run.num_clusters)

    story = [
        Paragraph("SME Segmentor Report", title_style),
        Paragraph(
            f"Run ID: {run.run_id}<br/>Dataset: {run.filename or 'Uploaded dataset'}<br/>Generated from segmentation run on "
            f"{run.created_at.strftime('%d %b %Y, %I:%M %p') if run.created_at else 'Unknown date'}",
            subtitle_style,
        ),
        Paragraph("Run Summary", section_style),
    ]

    summary_table = Table(
        [
            ["Metric", "Value"],
            ["Customers Segmented", f"{run.total_customers:,}" if run.total_customers is not None else "N/A"],
            ["Selected Number of Segments (K)", str(run.num_clusters)],
            ["Silhouette Score", f"{float(run.silhouette_score):.2f}" if run.silhouette_score is not None else "N/A"],
            ["Davies-Bouldin Index", f"{float(run.davies_bouldin):.2f}" if run.davies_bouldin is not None else "N/A"],
            ["WCSS", f"{float(run.wcss):,.0f}" if run.wcss is not None else "N/A"],
        ],
        colWidths=[70 * mm, 90 * mm],
        repeatRows=1,
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7f1ff")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0b57d0")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dce3ea")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([summary_table, Spacer(1, 10)])

    if selected_index is not None:
        story.extend(
            [
                Paragraph("Evaluation Snapshot", section_style),
                Paragraph(
                    "The selected cluster count was chosen from the evaluation sweep stored for this run. "
                    f"For K = {run.num_clusters}, the silhouette score was "
                    f"{metrics['silhouette'][selected_index]:.2f}, the Davies-Bouldin index was "
                    f"{metrics['davies_bouldin'][selected_index]:.2f}, and the WCSS was "
                    f"{metrics['wcss'][selected_index]:,.0f}.",
                    body_style,
                ),
                Spacer(1, 10),
            ]
        )

    story.append(Paragraph("Segment Profiles", section_style))
    segment_table_rows = [[
        Paragraph("Segment", table_header_style),
        Paragraph("Customers", table_header_style),
        Paragraph("Avg Recency", table_header_style),
        Paragraph("Avg Frequency", table_header_style),
        Paragraph("Avg Monetary", table_header_style),
        Paragraph("Recommended Action", table_header_style),
    ]]
    for row in segment_rows:
        segment_table_rows.append(
            [
                Paragraph(str(row["archetype_name"]), table_cell_style),
                Paragraph(f"{row['count']:,}", table_cell_style),
                Paragraph(f"{row['avg_recency']:.0f} days", table_cell_style),
                Paragraph(f"{row['avg_frequency']:.0f}", table_cell_style),
                Paragraph(f"N{row['avg_monetary']:,.2f}", table_cell_style),
                Paragraph(segment_action(row["archetype_name"]), table_cell_style),
            ]
        )

    segment_table = Table(
        segment_table_rows,
        colWidths=[22 * mm, 18 * mm, 21 * mm, 21 * mm, 25 * mm, 71 * mm],
        repeatRows=1,
    )
    segment_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d6efd")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dce3ea")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(segment_table)

    document.build(story)
    return buffer.getvalue()
