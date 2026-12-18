"""Generate searchable fictional policy fixtures for demos and extraction tests."""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "policy-fixtures"
NAVY = colors.HexColor("#0B1220")
SLATE = colors.HexColor("#111C2E")
BLUE = colors.HexColor("#2563EB")
PORCELAIN = colors.HexColor("#F8FAFC")
MUTED = colors.HexColor("#526176")
GREEN = colors.HexColor("#10B981")
AMBER = colors.HexColor("#F59E0B")


def money(paise: int | None) -> str:
    if paise is None:
        return "Unknown"
    return f"Rs. {paise / 100:,.0f}"


POLICIES = [
    {
        "filename": "standard-health-insurance-policy.pdf",
        "policy_id": "insuretwin-demo-policy",
        "name": "InsureTwin Standard Health Insurance Policy",
        "type": "Individual indemnity health policy",
        "sum_insured_paise": 50_000_000,
        "remaining_coverage_paise": 50_000_000,
        "engine_profile": "phase2-deterministic-v1 / insuretwin-demo-policy",
        "benchmark_mapping": {"deluxe_insurer_paise": 7_200_000, "deluxe_patient_paise": 9_800_000, "standard_insurer_paise": 12_600_000, "standard_patient_paise": 2_400_000},
        "clauses": [
            {"id": "P-01", "title": "Total sum insured", "value": "Rs. 5,00,000", "source": "The total sum insured available under this synthetic policy is Rs. 5,00,000."},
            {"id": "P-02", "title": "Remaining available coverage", "value": "Rs. 5,00,000", "source": "The remaining available coverage for this synthetic illustration is Rs. 5,00,000."},
            {"id": "P-03", "title": "Daily eligible room rent", "value": "Rs. 4,000 per day", "source": "Eligible room rent is limited to Rs. 4,000 per day."},
            {"id": "P-04", "title": "Proportionate deduction conditions", "value": "Eligible ratio applies", "source": "When the selected room exceeds the eligible daily limit, the eligible ratio is the lesser of 1 or eligible daily room rent divided by actual daily room rent. The ratio applies to specified treatment charges."},
            {"id": "P-05", "title": "Co-payment", "value": "10 percent", "source": "A 10 percent co-payment applies after eligible expenses are calculated."},
            {"id": "P-06", "title": "Non-payable consumables", "value": "Excluded", "source": "Specified non-payable consumables are not included in eligible expenses."},
            {"id": "P-07", "title": "Treatment expense eligibility", "value": "Subject to eligible ratio", "source": "Specified treatment expenses are eligible subject to the proportionate deduction condition."},
            {"id": "P-08", "title": "Applicable coverage ceiling", "value": "Remaining coverage", "source": "Eligible insurer contribution cannot exceed remaining available coverage."},
        ],
        "exclusions": ["Non-payable consumables listed in the bill", "Cosmetic treatment", "Expenses without supporting documents"],
        "conditions": ["Human review is required before a policy becomes an executable financial model.", "This document is synthetic and is not an insurance contract.", "The proportionate deduction rule applies only to the configured treatment category in the benchmark profile."],
    },
    {
        "filename": "premium-health-insurance-policy.pdf",
        "policy_id": "insuretwin-premium-synthetic-policy",
        "name": "InsureTwin Premium Health Insurance Policy",
        "type": "Individual indemnity health policy",
        "sum_insured_paise": 100_000_000,
        "remaining_coverage_paise": 100_000_000,
        "engine_profile": "synthetic-premium-profile",
        "benchmark_mapping": None,
        "clauses": [
            {"id": "PR-01", "title": "Total sum insured", "value": "Rs. 10,00,000", "source": "The total sum insured under this synthetic premium policy is Rs. 10,00,000."},
            {"id": "PR-02", "title": "Room rent", "value": "Rs. 7,500 per day", "source": "Eligible room rent is limited to Rs. 7,500 per day, subject to the selected room category."},
            {"id": "PR-03", "title": "Co-payment", "value": "5 percent", "source": "A 5 percent co-payment applies to eligible expenses after admissibility checks."},
            {"id": "PR-04", "title": "Annual deductible", "value": "Rs. 25,000", "source": "The first Rs. 25,000 of eligible expenses in a policy year is payable by the insured as an annual deductible."},
            {"id": "PR-05", "title": "Non-payable items", "value": "As listed in schedule", "source": "Items specifically listed as non-payable in the benefit schedule are excluded."},
            {"id": "PR-06", "title": "Coverage ceiling", "value": "Remaining coverage", "source": "The insurer contribution cannot exceed the remaining coverage available at the time of treatment."},
        ],
        "exclusions": ["Experimental treatment without listed coverage", "Personal comfort items", "Unverified or duplicate charges"],
        "conditions": ["Deductible and co-payment are applied only after eligible expense determination.", "Synthetic sample for document extraction and review workflows.", "No legal entitlement is established by this document."],
    },
    {
        "filename": "family-floater-policy.pdf",
        "policy_id": "insuretwin-family-floater-synthetic-policy",
        "name": "InsureTwin Family Floater Health Insurance Policy",
        "type": "Family floater indemnity health policy",
        "sum_insured_paise": 150_000_000,
        "remaining_coverage_paise": 150_000_000,
        "engine_profile": "synthetic-family-floater-profile",
        "benchmark_mapping": None,
        "clauses": [
            {"id": "FF-01", "title": "Family floater sum insured", "value": "Rs. 15,00,000 aggregate", "source": "The family floater sum insured is Rs. 15,00,000 in aggregate for all covered members."},
            {"id": "FF-02", "title": "Room rent", "value": "Rs. 6,000 per day", "source": "Eligible room rent is limited to Rs. 6,000 per day for a covered hospitalization."},
            {"id": "FF-03", "title": "Co-payment", "value": "No co-payment in network hospitals", "source": "No co-payment applies for eligible treatment at listed network hospitals; out-of-network treatment requires review."},
            {"id": "FF-04", "title": "Shared aggregate coverage", "value": "All members share limit", "source": "All covered family members draw from the same aggregate remaining coverage balance."},
            {"id": "FF-05", "title": "Non-payable consumables", "value": "Excluded", "source": "Non-payable consumables and personal convenience items are excluded from eligible expenses."},
            {"id": "FF-06", "title": "Maternity waiting period", "value": "24 months", "source": "Maternity benefits are subject to a 24-month waiting period and require additional eligibility review."},
        ],
        "exclusions": ["Treatment for an ineligible family member", "Non-payable consumables", "Maternity expenses before the waiting period ends"],
        "conditions": ["The shared aggregate balance must be checked against prior approved claims.", "Network status is a financially significant condition requiring verification.", "Synthetic sample for family-policy extraction and claim review."],
    },
    {
        "filename": "complex-health-insurance-policy.pdf",
        "policy_id": "insuretwin-complex-synthetic-policy",
        "name": "InsureTwin Complex Health Insurance Policy",
        "type": "Synthetic multi-condition health policy",
        "sum_insured_paise": 200_000_000,
        "remaining_coverage_paise": 125_000_000,
        "engine_profile": "unsupported-condition-review-profile",
        "benchmark_mapping": None,
        "clauses": [
            {"id": "CX-01", "title": "Total sum insured", "value": "Rs. 20,00,000", "source": "The total sum insured for this synthetic complex policy is Rs. 20,00,000."},
            {"id": "CX-02", "title": "Room category restriction", "value": "Rs. 8,000 per day", "source": "Eligible room rent is limited to Rs. 8,000 per day, with category restrictions in the benefit schedule."},
            {"id": "CX-03", "title": "Treatment sub-limit", "value": "Rs. 6,00,000", "source": "Treatment expenses are subject to a sub-limit of Rs. 6,00,000 per hospitalization."},
            {"id": "CX-04", "title": "Deductible", "value": "Rs. 50,000", "source": "A deductible of Rs. 50,000 applies before eligible insurer contribution is calculated."},
            {"id": "CX-05", "title": "Co-insurance", "value": "20 percent", "source": "A 20 percent co-insurance applies to selected specialist treatment categories."},
            {"id": "CX-06", "title": "Coverage exhaustion", "value": "Remaining balance", "source": "The available coverage balance is Rs. 12,50,000 after prior synthetic claims and must not be exceeded."},
            {"id": "CX-07", "title": "Network and medical management condition", "value": "Requires manual review", "source": "Network status, pre-authorization and medical management conditions may affect payable amounts and are not executable in the current deterministic profile."},
        ],
        "exclusions": ["Unapproved specialist treatment", "Expenses above treatment sub-limit", "Claims affected by unsupported network or medical management conditions"],
        "conditions": ["This policy intentionally includes unsupported financially significant conditions.", "The audit engine must abstain from presenting a complete expected settlement until those conditions are reviewed.", "Synthetic document for uncertainty and evidence-grounding tests."],
    },
]


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=NAVY, spaceAfter=8),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontName="Helvetica", fontSize=11, leading=16, textColor=MUTED, spaceAfter=18),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=NAVY, spaceBefore=13, spaceAfter=8),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=BLUE, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.2, leading=14, textColor=SLATE, spaceAfter=7),
        "small": ParagraphStyle("small", parent=base["BodyText"], fontName="Helvetica", fontSize=8, leading=11, textColor=MUTED),
        "notice": ParagraphStyle("notice", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=9, leading=13, textColor=BLUE, alignment=TA_CENTER),
        "clause": ParagraphStyle("clause", parent=base["BodyText"], fontName="Helvetica", fontSize=8.5, leading=12, textColor=SLATE),
        "clause_id": ParagraphStyle("clause_id", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=8.5, leading=12, textColor=BLUE),
        "footer": ParagraphStyle("footer", parent=base["BodyText"], fontName="Helvetica", fontSize=7.5, leading=9, textColor=MUTED, alignment=TA_CENTER),
    }


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D8E1EF"))
    canvas.line(18 * mm, 15 * mm, 192 * mm, 15 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "InsureTwin AI - Synthetic document - Not an insurance contract")
    canvas.drawRightString(192 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def table(data, widths, header=True):
    result = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E1EF")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        commands += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    for row in range(1 if header else 0, len(data)):
        if row % 2 == 0:
            commands.append(("BACKGROUND", (0, row), (-1, row), PORCELAIN))
    result.setStyle(TableStyle(commands))
    return result


def build(policy: dict):
    out = ROOT / policy["filename"]
    s = styles()
    doc = BaseDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=21 * mm, title=policy["name"], author="InsureTwin AI")
    doc.addPageTemplates([PageTemplate(id="main", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")], onPage=footer)])
    story = [Paragraph("INSURETWIN AI", ParagraphStyle("brand", parent=s["small"], fontName="Helvetica-Bold", fontSize=9, textColor=BLUE, spaceAfter=15)), Paragraph(policy["name"], s["title"]), Paragraph("Synthetic policy fixture for document intelligence, human review and deterministic financial simulation", s["subtitle"]), Table([[Paragraph("FICTIONAL / SYNTHETIC", s["notice"])]], colWidths=[doc.width], style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EAF1FF")), ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#AFC7F7")), ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)])), Spacer(1, 12), Paragraph("Policy profile", s["h2"])]
    profile = [[Paragraph("Policy ID", s["small"]), Paragraph(policy["policy_id"], s["body"])], [Paragraph("Policy type", s["small"]), Paragraph(policy["type"], s["body"])], [Paragraph("Total sum insured", s["small"]), Paragraph(money(policy["sum_insured_paise"]), s["body"])], [Paragraph("Remaining coverage", s["small"]), Paragraph(money(policy["remaining_coverage_paise"]), s["body"])], [Paragraph("Calculation profile", s["small"]), Paragraph(policy["engine_profile"], s["body"])]]
    story += [table(profile, [42 * mm, 130 * mm], header=False), Paragraph("This document is intentionally fictional. It contains no real policyholder, hospital or insurer information. Financial outputs are estimates under supported rules and do not establish legal entitlement or guaranteed reimbursement.", s["body"]), Paragraph("Coverage clauses", s["h2"])]
    clause_rows = [[Paragraph("Clause", s["small"]), Paragraph("Condition", s["small"]), Paragraph("Documented wording", s["small"])]]
    for c in policy["clauses"]:
        clause_rows.append([Paragraph(c["id"], s["clause_id"]), Paragraph(f"<b>{c['title']}</b><br/>{c['value']}", s["clause"]), Paragraph(c["source"], s["clause"])])
    story += [table(clause_rows, [21 * mm, 50 * mm, 101 * mm]), PageBreak(), Paragraph("Exclusions and operating conditions", s["h2"])]
    story += [Paragraph("The following items are included to make the fixture useful for extraction and review testing. They are not universal insurance rules.", s["body"]), Paragraph("Exclusions", s["h3"])]
    for item in policy["exclusions"]:
        story.append(Paragraph(f"- {item}", s["body"]))
    story += [Paragraph("Review conditions", s["h3"])]
    for item in policy["conditions"]:
        story.append(Paragraph(f"- {item}", s["body"]))
    story += [Spacer(1, 10), Paragraph("Evidence and review checklist", s["h2"]), table([[Paragraph("Review field", s["small"]), Paragraph("Expected handling", s["small"])], [Paragraph("Source evidence", s["clause"]), Paragraph("Capture clause ID, page number and exact quotation where readable.", s["clause"])], [Paragraph("Financial values", s["clause"]), Paragraph("Store amounts as integer paise and preserve unknown values as unknown.", s["clause"])], [Paragraph("Unsupported conditions", s["clause"]), Paragraph("Require human review and abstain from complete settlement claims when financially significant.", s["clause"])], [Paragraph("Consent", s["clause"]), Paragraph("Send content to Gemini only after explicit user consent.", s["clause"]) ]], [45 * mm, 127 * mm]), PageBreak(), Paragraph("Illustrative benefit schedule", s["h2"]), Paragraph("This page provides realistic searchable context for multimodal extraction. It is not a rate card and does not override the structured ground truth shipped with this fixture.", s["body"])]
    schedule = [[Paragraph("Expense area", s["small"]), Paragraph("Rule signal", s["small"]), Paragraph("Review note", s["small"])], [Paragraph("Room accommodation", s["clause"]), Paragraph(next((c["value"] for c in policy["clauses"] if "Room" in c["title"] or "room" in c["title"]), "See clauses"), s["clause"]), Paragraph("Compare actual room tariff with eligible limit and retain the bill evidence.", s["clause"])], [Paragraph("Treatment", s["clause"]), Paragraph("Subject to applicable restrictions", s["clause"]), Paragraph("Check proportionate rules, sub-limits, deductible and unsupported conditions.", s["clause"])], [Paragraph("Consumables", s["clause"]), Paragraph("Some items may be non-payable", s["clause"]), Paragraph("Do not force unknown items into a supported category.", s["clause"])], [Paragraph("Coverage balance", s["clause"]), Paragraph(money(policy["remaining_coverage_paise"]), s["clause"]), Paragraph("Historical audits must not mutate the policy balance.", s["clause"])]]
    story += [table(schedule, [43 * mm, 48 * mm, 81 * mm]), Spacer(1, 15), Paragraph("Document provenance", s["h2"]), Paragraph("Generated by the InsureTwin AI synthetic fixture generator. Use this policy for local development, extraction evaluation, evidence review and browser demonstrations only.", s["body"]), PageBreak(), Paragraph("Ground-truth extraction guide", s["h2"]), Paragraph("The adjacent JSON file is authoritative for automated comparison. The PDF intentionally uses human-readable prose and repeated clause context to test searchable extraction while preserving explicit source evidence.", s["body"]), table([[Paragraph("Field", s["small"]), Paragraph("Ground-truth value", s["small"])], [Paragraph("Policy name", s["clause"]), Paragraph(policy["name"], s["clause"])], [Paragraph("Currency", s["clause"]), Paragraph("INR / Rs.", s["clause"])], [Paragraph("Synthetic marker", s["clause"]), Paragraph("Present on every page footer and cover notice", s["clause"])], [Paragraph("Clause count", s["clause"]), Paragraph(str(len(policy["clauses"])), s["clause"])]] , [55 * mm, 117 * mm]), Spacer(1, 18), Paragraph("Limitations", s["h2"]), Paragraph("This fixture is not a policy contract, legal advice, medical advice or evidence of actual coverage. The standard fixture is the only one mapped to the existing deterministic benchmark profile. Premium, family floater and complex fixtures are designed for review and extraction workflows; unsupported conditions must remain visible.", s["body"])]
    doc.build(story)
    json_path = out.with_name(out.stem + "-ground-truth.json")
    json_path.write_text(json.dumps({"dataset_version": "policy-fixtures-v1", "synthetic": True, **policy}, indent=2) + "\n")


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    for policy in POLICIES:
        build(policy)
    aggregate = {"dataset_version": "policy-fixtures-v1", "synthetic": True, "policies": [p["filename"] for p in POLICIES], "ground_truth_files": [Path(p["filename"]).with_suffix("").name + "-ground-truth.json" for p in POLICIES]}
    (ROOT / "ground-truth.json").write_text(json.dumps(aggregate, indent=2) + "\n")
    print(f"Generated {len(POLICIES)} policy PDFs and ground-truth JSON files in {ROOT}")


if __name__ == "__main__":
    main()
