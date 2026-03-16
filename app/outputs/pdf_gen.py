"""
PDF & JSON Shopping List Generator

Produces:
  - shopping_list.pdf  (formatted report)
  - shopping_list.json (machine-readable)
"""

import json
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


def generate_pdf_and_json(
    meal_plan: dict,
    prices: dict,
    artifact_dir: str,
) -> tuple[str, str]:
    """
    Generate a PDF shopping list and a companion JSON file.

    Returns (pdf_path, json_path).
    """
    shopping_list = _build_shopping_list(meal_plan, prices)

    json_path = _write_json(shopping_list, artifact_dir)
    pdf_path = _write_pdf(shopping_list, meal_plan, artifact_dir)

    return pdf_path, json_path


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_shopping_list(meal_plan: dict, prices: dict) -> dict:
    """Aggregate all ingredients across the meal plan into a consolidated list."""
    aggregated: dict[str, dict] = {}

    for day in meal_plan.get("days", []):
        for meal in day.get("meals", []):
            for ingredient in meal.get("ingredients", []):
                name = ingredient["name"]
                qty = ingredient.get("quantity", 1)
                unit = ingredient.get("unit", "")
                price_per_unit = prices.get(name, 0.0)

                if name in aggregated:
                    aggregated[name]["quantity"] += qty
                    aggregated[name]["total_price"] = round(
                        aggregated[name]["quantity"] * price_per_unit, 2
                    )
                else:
                    aggregated[name] = {
                        "name": name,
                        "quantity": qty,
                        "unit": unit,
                        "price_per_unit": price_per_unit,
                        "total_price": round(qty * price_per_unit, 2),
                    }

    items = sorted(aggregated.values(), key=lambda x: x["name"])
    grand_total = round(sum(i["total_price"] for i in items), 2)

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "items": items,
        "grand_total": grand_total,
    }


def _write_json(shopping_list: dict, artifact_dir: str) -> str:
    path = os.path.join(artifact_dir, "shopping_list.json")
    with open(path, "w") as f:
        json.dump(shopping_list, f, indent=2)
    return path


def _write_pdf(shopping_list: dict, meal_plan: dict, artifact_dir: str) -> str:
    path = os.path.join(artifact_dir, "shopping_list.pdf")
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=20, spaceAfter=12)
    heading_style = ParagraphStyle("heading", parent=styles["Heading2"], fontSize=13, spaceAfter=6)
    body_style = styles["BodyText"]

    story = []

    # Title
    story.append(Paragraph("Smart Grocery Shopping List", title_style))
    story.append(Paragraph(
        f"Generated: {shopping_list['generated_at']}",
        ParagraphStyle("small", parent=body_style, fontSize=9, textColor=colors.grey)
    ))
    story.append(Spacer(1, 0.5*cm))

    # Shopping list table
    story.append(Paragraph("Shopping List", heading_style))
    table_data = [["Item", "Qty", "Unit", "Unit Price", "Total"]]
    for item in shopping_list["items"]:
        table_data.append([
            item["name"].title(),
            f"{item['quantity']:.1f}",
            item["unit"],
            f"${item['price_per_unit']:.2f}",
            f"${item['total_price']:.2f}",
        ])
    table_data.append(["", "", "", "Grand Total", f"${shopping_list['grand_total']:.2f}"])

    tbl = Table(table_data, colWidths=[7*cm, 2*cm, 2.5*cm, 3*cm, 3*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, 0), 11),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f1f8e9")]),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8f5e9")),
        ("FONTNAME",   (3, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID",       (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("ALIGN",      (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.8*cm))

    # Meal plan summary
    story.append(Paragraph("Weekly Meal Plan Overview", heading_style))
    for day in meal_plan.get("days", []):
        story.append(Paragraph(f"<b>{day['day']}</b>", body_style))
        for meal in day.get("meals", []):
            story.append(Paragraph(
                f"&nbsp;&nbsp;• <b>{meal['name']}:</b> {meal['description']}",
                body_style
            ))
        story.append(Spacer(1, 0.2*cm))

    doc.build(story)
    return path
