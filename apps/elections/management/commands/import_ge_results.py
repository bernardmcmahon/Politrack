"""
Management command to import Irish General Election results from data.gov.ie.

Usage:
    python manage.py import_ge_results          # imports GE 2020
    python manage.py import_ge_results --year 2016

Data sourced from the Department of Housing, Local Government and Heritage
via opendata.housing.gov.ie (Creative Commons Attribution 4.0).
"""
import csv
import io
import logging
from datetime import date as date_type

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction

from apps.elections.models import Candidacy, Election
from apps.politician.models import Constituency, Party, Politician

logger = logging.getLogger(__name__)

ELECTION_SOURCES = {
    2020: {
        "name": "General Election 2020",
        "date": "2020-02-08",
        "candidate_csv": (
            "https://opendata.housing.gov.ie/dataset/9c55ef5e-5c2f-4f7e-9d26-2adc37dc3077"
            "/resource/6da62939-7748-4e10-8d35-4ec0043348a2"
            "/download/candidate_details_for_general_election_2020.csv"
        ),
        "count_csv": (
            "https://opendata.housing.gov.ie/dataset/a9d1a550-fbdb-46ce-84ee-24ae9199c406"
            "/resource/6feac8a2-85a6-46ae-ad22-0c77f8065e23"
            "/download/general_election_2020_count_details.csv"
        ),
    },
    2016: {
        "name": "General Election 2016",
        "date": "2016-02-26",
        "candidate_csv": (
            "https://opendata.housing.gov.ie/dataset"
            "/general-election-2016-candidate-details"
            "/resource/fc4a5ea5-05d9-4eb9-9e75-f9e6b0c1b00a"
            "/download/ge2016candidatedetails.csv"
        ),
        "count_csv": (
            "https://opendata.housing.gov.ie/dataset"
            "/general-election-2016-count-details"
            "/resource/0b9c1e52-7e1e-4e28-a8ef-42b3f50fc4d8"
            "/download/ge2016countdetails.csv"
        ),
    },
}


def _fetch_csv(url: str) -> list[dict]:
    """Download a CSV from a URL and return a list of dicts (DictReader)."""
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    # Irish gov CSVs are sometimes UTF-8 (with BOM), sometimes Windows-1252
    for encoding in ("utf-8-sig", "windows-1252", "latin-1"):
        try:
            text = resp.content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = resp.content.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


PARTY_CORRECTIONS = {
    "Sinn F\ufffdin": "Sinn Féin",
    "Fianna F\ufffdil": "Fianna Fáil",
    "Aont\ufffd": "Aontú",
    "Renua Ireland": "Renua Ireland",
    "The National Party - An P\ufffdirt\ufffd N\ufffdisi\ufffdnta": "The National Party",
}


def _fix_party(name: str) -> str:
    return PARTY_CORRECTIONS.get(name, name)


def _norm(s: str) -> str:
    """Normalise a name fragment for matching: uppercase, stripped."""
    return s.strip().upper()


def _accent_to_replacement(s: str) -> str:
    """Replace non-ASCII characters with U+FFFD, mirroring the garbling in
    opendata.housing.gov.ie CSVs (e.g. 'Á' → '\ufffd', 'Ó' → '\ufffd')."""
    return "".join("\ufffd" if ord(c) > 127 else c for c in s)


def _build_politician_index() -> dict[tuple[str, str], int]:
    """Return {(LAST, FIRST): pk} for every Politician with first/last names.

    Each name is indexed twice: once with the proper Unicode form and once
    with all non-ASCII chars replaced by U+FFFD.  The second form lets GE
    CSV rows (which have U+FFFD where Irish accented letters should be)
    match against properly-encoded Oireachtas API names already in the DB.
    """
    index: dict[tuple[str, str], int] = {}

    def _add(key: tuple[str, str], pk: int) -> None:
        index[key] = pk
        # Key with non-ASCII replaced by \ufffd (matches CSV accent garbling)
        garbled = (_accent_to_replacement(key[0]), _accent_to_replacement(key[1]))
        if garbled != key:
            index.setdefault(garbled, pk)
        # Key with apostrophes stripped (matches CSV apostrophe→\ufffd garbling)
        no_apos = (key[0].replace("'", ""), key[1].replace("'", ""))
        if no_apos != key:
            index.setdefault(no_apos, pk)
        # Garbled + apostrophe/space stripped — handles "Ó Snodaigh" in DB
        # matching "\ufffd'Snodaigh" in CSV (Ó→\ufffd, space→apostrophe convention)
        garbled_no_apos = (
            garbled[0].replace("'", "").replace(" ", ""),
            garbled[1].replace("'", "").replace(" ", ""),
        )
        if garbled_no_apos not in (key, garbled, no_apos):
            index.setdefault(garbled_no_apos, pk)

    for pk, first, last, name in Politician.objects.values_list(
        "pk", "first_name", "last_name", "name"
    ):
        if first and last:
            _add((_norm(last), _norm(first)), pk)
        # Also index by name parts as fallback ("Firstname Lastname")
        parts = name.strip().split()
        if len(parts) >= 2:
            _add((_norm(parts[-1]), _norm(parts[0])), pk)
    return index


class Command(BaseCommand):
    help = "Import Irish General Election results from data.gov.ie"

    def add_arguments(self, parser):
        parser.add_argument(
            "--year",
            type=int,
            default=2020,
            choices=list(ELECTION_SOURCES.keys()),
            help="Election year to import (default: 2020)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and report without writing to the database",
        )
        parser.add_argument(
            "--create-politicians",
            action="store_true",
            help="Create stub Politician records for candidates not already in the DB",
        )

    def handle(self, *args, **options):
        year = options["year"]
        dry_run = options["dry_run"]
        create_politicians = options["create_politicians"]
        source = ELECTION_SOURCES[year]

        self.stdout.write(f"Fetching candidate details for GE {year}…")
        try:
            candidates = _fetch_csv(source["candidate_csv"])
        except Exception as exc:
            raise CommandError(f"Failed to fetch candidate CSV: {exc}") from exc

        self.stdout.write(f"Fetching count details for GE {year}…")
        try:
            counts = _fetch_csv(source["count_csv"])
        except Exception as exc:
            raise CommandError(f"Failed to fetch count CSV: {exc}") from exc

        # ── Build first-preference vote lookup from count 1 ─────────────────
        # {candidate_id: first_pref_votes}
        fpv_by_candidate: dict[str, int] = {}
        # {constituency_name: total_valid_poll}
        tvp_by_constituency: dict[str, int] = {}

        for row in counts:
            cid = row.get("Candidate Id", "").strip()
            count_no = row.get("Count Number", "").strip()
            if count_no == "1" and cid:
                try:
                    votes = int(row.get("Votes", 0) or 0)
                except ValueError:
                    votes = 0
                fpv_by_candidate[cid] = votes
                constituency = row.get("Constituency Name", "").strip()
                tvp_by_constituency[constituency] = (
                    tvp_by_constituency.get(constituency, 0) + votes
                )

        # ── Build politician name index ──────────────────────────────────────
        politician_index = _build_politician_index()

        # ── FK caches (avoids repeated DB lookups) ──────────────────────────
        constituency_cache: dict[str, int] = {}  # name -> pk
        party_cache: dict[str, int] = {}  # name -> pk

        # ── Ensure Election record exists ────────────────────────────────────
        if not dry_run:
            y, m, d = source["date"].split("-")
            election, created = Election.objects.get_or_create(
                name=source["name"],
                defaults={
                    "date": date_type(int(y), int(m), int(d)),
                    "election_type": "general",
                    "country": "IE",
                },
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Created Election: {election}"))
            else:
                self.stdout.write(f"Using existing Election: {election}")
        else:
            self.stdout.write("[dry-run] Would create/get Election record")
            election = None

        # ── Process candidates ───────────────────────────────────────────────
        created_count = 0
        updated_count = 0
        politicians_created = 0
        unmatched: list[str] = []

        with transaction.atomic():
            for row in candidates:
                surname = _norm(row.get("Surname", ""))
                firstname = _norm(row.get("Firstname", ""))
                constituency_name = row.get("Constituency", "").strip()
                result_raw = (row.get("Result", "") or "").strip()
                cid = row.get("Candidate Id", "").strip()
                count_reached_raw = row.get("Count Number", "").strip()
                gender_raw = (row.get("Gender Id", "") or "").strip().upper()
                party_name = _fix_party((row.get("Party Id", "") or row.get("Party Abbreviation", "")).strip())

                # Map result
                if result_raw == "Elected":
                    result = "won"
                else:
                    result = "lost"

                # Votes
                fpv = fpv_by_candidate.get(cid, 0) or 0

                try:
                    count_reached = int(count_reached_raw) if count_reached_raw else None
                except ValueError:
                    count_reached = None

                tvp = tvp_by_constituency.get(constituency_name)

                # Resolve party FK (cached)
                party_obj = None
                if party_name and not dry_run:
                    if party_name not in party_cache:
                        obj, _ = Party.objects.get_or_create(name=party_name)
                        party_cache[party_name] = obj.pk
                    party_obj = Party(pk=party_cache[party_name])

                # Resolve constituency FK (cached)
                constituency_obj = None
                if constituency_name and not dry_run:
                    if constituency_name not in constituency_cache:
                        obj, _ = Constituency.objects.get_or_create(
                            name=constituency_name, country="IE"
                        )
                        constituency_cache[constituency_name] = obj.pk
                    constituency_obj_pk = constituency_cache[constituency_name]
                    constituency_obj = Constituency(pk=constituency_obj_pk)

                # Match to Politician
                politician_pk = politician_index.get((surname, firstname))
                if not politician_pk and "\ufffd" in surname + firstname:
                    # Strip \ufffd and apostrophes for compound name matching
                    # e.g. CSV "\ufffd'SNODAIGH" → "\ufffdSNODAIGH" → matches DB key
                    no_sep = (
                        surname.replace("\ufffd", "").replace("'", "").replace(" ", ""),
                        firstname.replace("\ufffd", "").replace("'", "").replace(" ", ""),
                    )
                    politician_pk = politician_index.get(no_sep)

                if not politician_pk:
                    if not create_politicians:
                        unmatched.append(f"{firstname} {surname} ({constituency_name})")
                        continue

                    if dry_run:
                        self.stdout.write(
                            f"  [dry-run] Would create politician: "
                            f"{firstname.title()} {surname.title()}"
                        )
                        continue

                    # Build a display name: "Firstname Lastname"
                    display_name = f"{firstname.title()} {surname.title()}"
                    gender = {"M": "male", "F": "female"}.get(gender_raw, "")
                    pol = Politician.objects.create(
                        name=display_name,
                        first_name=firstname.title(),
                        last_name=surname.title(),
                        gender=gender,
                        party=party_obj,
                        constituency=constituency_obj,
                        country="IE",
                    )
                    politician_pk = pol.pk
                    politicians_created += 1
                    # Update index so later rows for the same person match
                    politician_index[(surname, firstname)] = politician_pk
                else:
                    # Patch name if stored with bad encoding
                    Politician.objects.filter(pk=politician_pk).filter(
                        models.Q(name__contains="\ufffd") |
                        models.Q(first_name__contains="\ufffd") |
                        models.Q(last_name__contains="\ufffd")
                    ).update(
                        party=party_obj,
                        name=f"{firstname.title()} {surname.title()}",
                        first_name=firstname.title(),
                        last_name=surname.title(),
                    )

                if dry_run:
                    self.stdout.write(
                        f"  [dry-run] Would upsert: {firstname} {surname} "
                        f"— {constituency_name} — {result} — FPV={fpv}"
                    )
                    continue

                _, was_created = Candidacy.objects.update_or_create(
                    election=election,
                    politician_id=politician_pk,
                    defaults={
                        "constituency": constituency_obj,
                        "result": result,
                        "first_preference_votes": fpv or None,
                        "count_reached": count_reached,
                        "total_valid_poll": tvp or None,
                    },
                )
                if was_created:
                    created_count += 1
                else:
                    updated_count += 1

            if dry_run:
                transaction.set_rollback(True)

        # ── Summary ──────────────────────────────────────────────────────────
        self.stdout.write(
            self.style.SUCCESS(
                f"\nDone — {created_count} candidacies created, "
                f"{updated_count} updated"
                + (f", {politicians_created} stub politicians created" if politicians_created else "")
                + "."
            )
        )
        if unmatched:
            self.stdout.write(
                self.style.WARNING(
                    f"{len(unmatched)} candidates not matched to a Politician:\n"
                    + "\n".join(f"  {n}" for n in unmatched[:20])
                    + ("\n  …" if len(unmatched) > 20 else "")
                )
            )
            self.stdout.write(
                "Tip: run fetch_politicians first, or add these politicians manually."
            )
