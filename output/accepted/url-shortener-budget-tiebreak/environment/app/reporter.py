"""Allocation report generator for the URL shortener analytics."""


def generate_report(campaigns, allocation):
    """Generate a structured allocation report.

    Campaigns should be in creation order for chronological display.
    Returns a list of dicts with campaign info and allocation.
    """
    lines = []
    for c in campaigns:
        code = c["code"]
        units = allocation.get(code, 0)
        sched = c["click_schedule"]
        clicks = 0
        for u, cl in sched:
            if u <= units:
                clicks = cl
        lines.append({
            "code": code,
            "name": c["name"],
            "allocated_units": units,
            "predicted_clicks": clicks,
        })
    return lines


def format_report(report_lines):
    """Format report as a readable string."""
    header = f"{'Code':<12} {'Name':<20} {'Units':<8} {'Clicks':<10}"
    sep = "-" * 52
    rows = []
    for line in report_lines:
        rows.append(
            f"{line['code']:<12} {line['name']:<20} "
            f"{line['allocated_units']:<8} {line['predicted_clicks']:<10}"
        )
    return "\n".join([header, sep] + rows)
