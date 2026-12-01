"""Job application tracker: a small command-line tool."""

import argparse
import csv
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

DATA_FILE = Path("data/applications.csv")
SAMPLE_FILE = Path("data/sample_applications.csv")
FIELDS = ["id", "company", "role", "source", "status", "applied_date", "notes"]
STATUSES = ["Applied", "In process", "Offer", "Rejected", "Withdrawn"]


def active_file():
    """Use the private data file if it exists, otherwise the sample file."""
    return DATA_FILE if DATA_FILE.exists() else SAMPLE_FILE


def load_applications(path):
    """Read all applications from a CSV file."""
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def list_applications(applications):
    """Print one line for each application."""
    for app in applications:
        print(f"{app['id']:>3}  {app['status']:<11}  {app['company']} - {app['role']}")

def filter_by_status(applications, status):
    """Return only the applications with the given status."""
    return [app for app in applications if app["status"] == status]    


def show_stats(applications):
    """Print the total and the number of applications for each status."""
    counts = Counter(app["status"] for app in applications)
    print(f"Total applications: {len(applications)}")
    for status, count in counts.most_common():
        print(f"{status:<11}  {count}")


def next_id(applications):
    """Return the next free application number."""
    return max((int(app["id"]) for app in applications), default=0) + 1


def add_application(path, company, role, source, notes):
    """Save a new application and return it."""
    is_new_file = not path.exists()
    applications = [] if is_new_file else load_applications(path)
    application = {
        "id": next_id(applications),
        "company": company,
        "role": role,
        "source": source,
        "status": "Applied",
        "applied_date": date.today().isoformat(),
        "notes": notes,
    }
    with open(path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        if is_new_file:
            writer.writeheader()
        writer.writerow(application)
    return application


def save_applications(path, applications):
    """Write all applications back to the CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(applications)


def update_status(path, application_id, status):
    """Change the status of one application and return it."""
    applications = load_applications(path) if path.exists() else []
    for app in applications:
        if app["id"] == application_id:
            app["status"] = status
            save_applications(path, applications)
            return app
    return None


def import_applications(path, source_path):
    """Add applications from another CSV file and return how many were added."""
    applications = load_applications(path) if path.exists() else []
    new_rows = load_applications(source_path)
    for row in new_rows:
        application = {field: row.get(field) or "" for field in FIELDS}
        application["id"] = next_id(applications)
        if application["status"] not in STATUSES:
            application["status"] = "Applied"
        applications.append(application)
    save_applications(path, applications)
    return len(new_rows)


def needs_follow_up(applications, today, days=14):
    """Return applications still marked Applied after the given number of days."""
    result = []
    for app in applications:
        if app["status"] != "Applied":
            continue
        try:
            applied = date.fromisoformat(app["applied_date"])
        except ValueError:
            continue
        if (today - applied).days >= days:
            result.append(app)
    return result


def build_report(applications, today):
    """Return a short HTML report: totals by status, follow-ups and all applications."""
    counts = Counter(app["status"] for app in applications)
    status_rows = "".join(
        f"<tr><td>{escape(status)}</td><td>{count}</td></tr>" for status, count in counts.most_common()
    )
    follow_ups = "".join(
        f"<li>{escape(app['company'])} - {escape(app['role'])} (applied {escape(app['applied_date'])})</li>"
        for app in needs_follow_up(applications, today)
    ) or "<li>None</li>"
    app_rows = "".join(
        f"<tr><td>{escape(app['id'])}</td><td>{escape(app['company'])}</td><td>{escape(app['role'])}</td>"
        f"<td>{escape(app['status'])}</td><td>{escape(app['applied_date'])}</td></tr>"
        for app in applications
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Job application report</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 40px; }}
table {{ border-collapse: collapse; margin-bottom: 20px; }}
th, td {{ border: 1px solid #999; padding: 4px 10px; text-align: left; }}
</style>
</head>
<body>
<h1>Job application report</h1>
<p>Created on {today.isoformat()}. Total applications: {len(applications)}.</p>
<h2>By status</h2>
<table><tr><th>Status</th><th>Count</th></tr>{status_rows}</table>
<h2>Follow up (no reply after 14 days)</h2>
<ul>{follow_ups}</ul>
<h2>All applications</h2>
<table><tr><th>#</th><th>Company</th><th>Role</th><th>Status</th><th>Applied</th></tr>{app_rows}</table>
</body>
</html>
"""


def build_parser():
    """Define the commands the tool accepts."""
    parser = argparse.ArgumentParser(description="Track job applications.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    list_parser = subparsers.add_parser("list", help="show all applications")
    list_parser.add_argument("--status", choices=STATUSES, help="show only this status")
    subparsers.add_parser("stats", help="show totals by status")
    add_parser = subparsers.add_parser("add", help="add a new application")
    add_parser.add_argument("company", help="company name")
    add_parser.add_argument("role", help="job title")
    add_parser.add_argument("--source", default="", help="where you found the job")
    add_parser.add_argument("--notes", default="", help="a short note")
    update_parser = subparsers.add_parser("update", help="change an application status")
    update_parser.add_argument("id", help="application number")
    update_parser.add_argument("status", choices=STATUSES, help="new status")
    import_parser = subparsers.add_parser("import", help="add applications from another CSV file")
    import_parser.add_argument("file", help="path to the CSV file")
    remind_parser = subparsers.add_parser("remind", help="show applications that need a follow-up")
    remind_parser.add_argument("--days", type=int, default=14, help="days without a reply (default 14)")
    report_parser = subparsers.add_parser("report", help="save a short HTML report")
    report_parser.add_argument("--output", default="data/report.html", help="where to save the report")
    return parser


def main():
    args = build_parser().parse_args()
    if args.command == "add":
        application = add_application(DATA_FILE, args.company, args.role, args.source, args.notes)
        print(f"Added application {application['id']}: {application['company']}")
    elif args.command == "list":
        applications = load_applications(active_file())
        if args.status:
            applications = filter_by_status(applications, args.status)
        list_applications(applications)
    elif args.command == "stats":
        show_stats(load_applications(active_file()))
    elif args.command == "update":
        application = update_status(DATA_FILE, args.id, args.status)
        if application:
            print(f"Updated application {application['id']}: {application['status']}")
        else:
            print(f"No application found with id {args.id}")
    elif args.command == "import":
        source = Path(args.file)
        if not source.exists():
            print(f"File not found: {source}")
            return
        count = import_applications(DATA_FILE, source)
        print(f"Imported {count} applications into {DATA_FILE}")
    elif args.command == "remind":
        waiting = needs_follow_up(load_applications(active_file()), date.today(), args.days)
        if not waiting:
            print(f"No applications have waited {args.days} days or more.")
        for app in waiting:
            print(f"{app['id']:>3}  applied {app['applied_date']}  {app['company']} - {app['role']}")
    elif args.command == "report":
        output = Path(args.output)
        output.write_text(build_report(load_applications(active_file()), date.today()), encoding="utf-8")
        print(f"Report saved to {output}. To get a PDF, open it in a browser and choose Print > Save as PDF.")


if __name__ == "__main__":
    main()