from datetime import date, datetime
from typing import Any

import requests
from django.core.management.base import BaseCommand
from django.utils.timezone import make_aware

from apps.elections.models import ParliamentaryDivision, PoliticianVote
from apps.politician.models import Politician

API_URL = "https://api.oireachtas.ie/v1/divisions"
PAGE_SIZE = 100


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = make_aware(dt)
        return dt
    except (ValueError, TypeError):
        return None


class Command(BaseCommand):
    help = "Fetch Dáil division (vote) records from the Oireachtas API"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--chamber",
            default="https://data.oireachtas.ie/ie/oireachtas/house/dail/33",
            help="Chamber URI to fetch divisions for",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=500,
            help="Maximum number of divisions to fetch (default: 500)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        chamber_id: str = options["chamber"]
        max_records: int = options["limit"]

        self.stdout.write(f"Fetching divisions (max {max_records})...")

        # Pre-load politician lookup by member URI
        politician_by_uri: dict[str, int] = dict(
            Politician.objects.filter(uri__isnull=False).values_list("uri", "pk")
        )
        self.stdout.write(f"  Loaded {len(politician_by_uri)} politician URIs.")

        div_created = div_updated = vote_created = vote_updated = 0
        offset = 0

        while offset < max_records:
            batch_size = min(PAGE_SIZE, max_records - offset)
            params = {
                "chamber_id": chamber_id,
                "limit": batch_size,
                "offset": offset,
            }

            try:
                response = requests.get(API_URL, params=params, timeout=30)
                response.raise_for_status()
            except requests.exceptions.Timeout:
                self.stderr.write(self.style.ERROR("Request timed out."))
                break
            except requests.exceptions.RequestException as e:
                self.stderr.write(self.style.ERROR(f"API request failed: {e}"))
                break

            data = response.json()
            results = data.get("results", [])
            if not results:
                break

            for item in results:
                div_data: dict = item.get("division", {})
                uri: str = div_data.get("uri", "")
                if not uri:
                    continue

                date_val = parse_date(div_data.get("date"))
                if not date_val:
                    continue

                house: dict = div_data.get("house", {})
                tallies: dict = div_data.get("tallies", {})
                subject_data: dict = div_data.get("subject", {})
                debate_data: dict = div_data.get("debate", {})

                ta_data: dict = tallies.get("taVotes", {})
                nil_data: dict = tallies.get("nilVotes", {})
                staon_data: dict = tallies.get("staonVotes", {})

                division, created = ParliamentaryDivision.objects.update_or_create(
                    uri=uri,
                    defaults={
                        "vote_id": div_data.get("voteId", ""),
                        "date": date_val,
                        "datetime": parse_datetime(div_data.get("datetime")),
                        "house_code": house.get("houseCode", ""),
                        "house_no": str(house.get("houseNo", "")),
                        "house_show_as": house.get("showAs", ""),
                        "subject": (subject_data.get("showAs") or "").strip(),
                        "debate_name": (debate_data.get("showAs") or "").strip(),
                        "debate_uri": debate_data.get("uri") or "",
                        "is_bill": bool(div_data.get("isBill", False)),
                        "tally_ta": ta_data.get("tally", 0) or 0,
                        "tally_nil": nil_data.get("tally", 0) or 0,
                        "tally_staon": staon_data.get("tally", 0) or 0,
                        "outcome": div_data.get("outcome", ""),
                        "tellers": div_data.get("tellers", "") or "",
                        "vote_note": div_data.get("voteNote", "") or "",
                    },
                )

                if created:
                    div_created += 1
                else:
                    div_updated += 1

                # ---- Individual politician votes ----
                for vote_label, vote_code in (
                    ("taVotes", "ta"),
                    ("nilVotes", "nil"),
                    ("staonVotes", "staon"),
                ):
                    members = tallies.get(vote_label, {}).get("members", [])
                    for member_item in members:
                        member_uri: str = member_item.get("member", {}).get("uri", "")
                        politician_pk = politician_by_uri.get(member_uri)
                        if not politician_pk:
                            continue

                        _, v_created = PoliticianVote.objects.update_or_create(
                            politician_id=politician_pk,
                            division=division,
                            defaults={"vote": vote_code},
                        )
                        if v_created:
                            vote_created += 1
                        else:
                            vote_updated += 1

            self.stdout.write(f"  Processed offset {offset}–{offset + len(results) - 1}")
            offset += len(results)

            # Stop if we got fewer results than requested (last page)
            if len(results) < batch_size:
                break

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Divisions: {div_created} created, {div_updated} updated. "
                f"Votes: {vote_created} created, {vote_updated} updated."
            )
        )
