"""
Usage:
    python manage.py load_crime_data
    python manage.py load_crime_data --path /custom/path/to.csv --clear
"""
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand

from crimes.models import Crime
from django.utils import timezone


# IMPORTANT: this CSV mixes date formats across columns (verified by checking
# which token in each column exceeds 12, i.e. can only be a day, not a month):
#   - "Date of Occurrence"  -> MM-DD-YYYY
#   - "Date Reported"       -> DD-MM-YYYY
#   - "Time of Occurrence"  -> DD-MM-YYYY (date part) + HH:MM
#   - "Date Case Closed"    -> DD-MM-YYYY
# Parsing all four with one format string silently corrupts ~25% of rows
# (pandas coerces the impossible ones to NaT and mis-parses the rest).
COLUMN_DATE_FORMATS = {
    "Date Reported": "%d-%m-%Y %H:%M",
    "Date of Occurrence": "%m-%d-%Y %H:%M",
    "Time of Occurrence": "%d-%m-%Y %H:%M",
    "Date Case Closed": "%d-%m-%Y %H:%M",
}


class Command(BaseCommand):
    help = "Load the crime CSV dataset into the Crime table."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path", type=str, default=str(settings.CRIME_CSV_PATH),
            help="Path to the crime CSV file.",
        )
        parser.add_argument(
            "--clear", action="store_true",
            help="Delete existing Crime rows before loading.",
        )

    def handle(self, *args, **options):
        path = options["path"]
        self.stdout.write(f"Reading CSV from {path} ...")
        df = pd.read_csv(path)

        # Parse each column with ITS OWN format — see COLUMN_DATE_FORMATS note above.
        for col, fmt in COLUMN_DATE_FORMATS.items():
            df[col] = pd.to_datetime(df[col], format=fmt, errors="coerce")

        for col in COLUMN_DATE_FORMATS:
            df[col] = df[col].apply(lambda d: timezone.make_aware(d) if pd.notna(d) else d)


        n_bad = df["Date of Occurrence"].isna().sum()
        if n_bad:
            self.stdout.write(self.style.WARNING(
                f"{n_bad} rows had an unparseable Date of Occurrence and will be skipped."
            ))
            df = df.dropna(subset=["Date of Occurrence"])

        if options["clear"]:
            deleted, _ = Crime.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} existing rows."))

        existing_ids = set(Crime.objects.values_list("report_number", flat=True))

        objs = []
        skipped = 0
        for row in df.itertuples(index=False):
            report_number = row[0]
            if report_number in existing_ids:
                skipped += 1
                continue
            objs.append(Crime(
                report_number=row[0],
                date_reported=row[1],
                date_of_occurrence=row[2],
                time_of_occurrence=row[3],
                city=row[4],
                crime_code=row[5],
                crime_description=row[6],
                victim_age=row[7],
                victim_gender=row[8],
                weapon_used=None if pd.isna(row[9]) else row[9],
                crime_domain=row[10],
                police_deployed=row[11],
                case_closed=row[12],
                date_case_closed=None if pd.isna(row[13]) else row[13],
            ))

        Crime.objects.bulk_create(objs, batch_size=2000)
        self.stdout.write(self.style.SUCCESS(
            f"Loaded {len(objs)} new rows. Skipped {skipped} already-existing rows."
        ))
