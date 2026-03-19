from datetime import date
from typing import Any

import requests
from django.core.management.base import BaseCommand

from apps.politician.models import (
    CommitteeMembership,
    Constituency,
    ParliamentaryMembership,
    Party,
    PartyAffiliation,
    Politician,
)

API_URL = "https://api.oireachtas.ie/v1/members"
PARAMS = {
    "chamber_id": "https://data.oireachtas.ie/ie/oireachtas/house/dail/33",
    "limit": 200,
}


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


class Command(BaseCommand):
    help = "Fetch current Oireachtas members and save them to the database"

    def handle(self, *args: Any, **options: Any) -> None:
        self.stdout.write("Fetching Oireachtas members...")

        try:
            response = requests.get(API_URL, params=PARAMS, timeout=30)
            response.raise_for_status()
        except requests.exceptions.Timeout:
            self.stderr.write(self.style.ERROR("Request timed out."))
            return
        except requests.exceptions.RequestException as e:
            self.stderr.write(self.style.ERROR(f"API request failed: {e}"))
            return

        data = response.json()
        members = data.get("results", [])

        if not members:
            self.stderr.write(self.style.WARNING("No members found in API response."))
            return

        p_created = p_updated = m_created = m_updated = 0

        for item in members:
            member = item.get("member", {})

            uri: str = member.get("uri", "")
            if not uri:
                continue

            full_name: str = member.get("fullName", "")
            first_name: str = member.get("firstName", "")
            last_name: str = member.get("lastName", "")
            display_name: str = full_name or f"{first_name} {last_name}".strip()

            memberships: list = member.get("memberships", [])

            # Derive current party + constituency from first (most recent) membership
            current_party = ""
            current_constituency = ""
            for ms_item in memberships:
                ms = ms_item.get("membership", {})
                parties = ms.get("parties", [])
                if parties:
                    current_party = parties[0].get("party", {}).get("showAs", "")
                represents = ms.get("represents", [])
                if represents:
                    current_constituency = represents[0].get("represent", {}).get("showAs", "")
                if current_party or current_constituency:
                    break

            # image is a boolean in this API (true = image exists, false = none)
            has_image: bool = bool(member.get("image", False))
            # Construct image URL when available
            member_code: str = member.get("memberCode", "")
            image_url = (
                f"https://data.oireachtas.ie/ie/oireachtas/member/id/{member_code}/image/large"
                if has_image and member_code
                else ""
            )

            constituency_obj = None
            if current_constituency:
                constituency_obj, _ = Constituency.objects.get_or_create(
                    name=current_constituency, country="IE"
                )

            party_obj = None
            if current_party:
                party_obj, _ = Party.objects.get_or_create(name=current_party)

            politician, created = Politician.objects.update_or_create(
                uri=uri,
                defaults={
                    "p_id": member.get("pId", ""),
                    "member_code": member_code,
                    "name": display_name,
                    "full_name": full_name,
                    "first_name": first_name,
                    "last_name": last_name,
                    "gender": member.get("gender", ""),
                    "wiki_title": member.get("wikiTitle") or "",
                    "date_of_death": parse_date(member.get("dateOfDeath")),
                    "party": party_obj,
                    "country": "IE",
                    "constituency": constituency_obj,
                    "image_url": image_url,
                },
            )

            if created:
                p_created += 1
            else:
                p_updated += 1

            # ---- Parliamentary memberships ----
            for ms_item in memberships:
                ms = ms_item.get("membership", {})
                ms_uri: str = ms.get("uri", "")
                if not ms_uri:
                    continue

                house: dict = ms.get("house", {})
                date_range: dict = ms.get("dateRange", {})

                start = parse_date(date_range.get("start"))
                if not start:
                    continue

                represents: list = ms.get("represents", [])
                represent: dict = (
                    represents[0].get("represent", {}) if represents else {}
                )

                parl_ms, ms_created = ParliamentaryMembership.objects.update_or_create(
                    uri=ms_uri,
                    defaults={
                        "politician": politician,
                        "house_code": house.get("houseCode", ""),
                        "house_no": str(house.get("houseNo", "")),
                        "house_show_as": house.get("showAs", ""),
                        "start_date": start,
                        "end_date": parse_date(date_range.get("end")),
                        "represent_type": represent.get("representType", ""),
                        "constituency_code": represent.get("representCode", ""),
                        "constituency_name": represent.get("showAs", ""),
                        "constituency_uri": represent.get("uri", ""),
                    },
                )

                if ms_created:
                    m_created += 1
                else:
                    m_updated += 1

                # ---- Party affiliations ----
                for party_item in ms.get("parties", []):
                    party_data: dict = party_item.get("party", {})
                    p_range: dict = party_data.get("dateRange", {})
                    p_start = parse_date(p_range.get("start"))
                    if not p_start:
                        continue
                    PartyAffiliation.objects.update_or_create(
                        membership=parl_ms,
                        party_code=party_data.get("partyCode", ""),
                        start_date=p_start,
                        defaults={
                            "party_show_as": party_data.get("showAs", ""),
                            "party_uri": party_data.get("uri", ""),
                            "end_date": parse_date(p_range.get("end")),
                        },
                    )

                # ---- Committee memberships ----
                for committee in ms.get("committees", []):
                    c_code: str = str(committee.get("committeeCode", ""))
                    member_range: dict = committee.get("memberDateRange", {})
                    c_start = parse_date(member_range.get("start"))
                    if not c_code or not c_start:
                        continue

                    # Get English committee name from nested list
                    names: list = committee.get("committeeName", [])
                    name_en = (names[0].get("nameEn") or "").strip() if names else ""
                    name_ga = (names[0].get("nameGa") or "").strip() if names else ""

                    # Role may be a dict or an empty list
                    role_data = committee.get("role", {})
                    role_title = ""
                    role_start = None
                    if isinstance(role_data, dict):
                        role_title = role_data.get("title", "")
                        role_start = parse_date(
                            (role_data.get("dateRange") or {}).get("start")
                        )

                    committee_types: list = committee.get("committeeType", [])
                    committee_type_str = ", ".join(committee_types) if committee_types else ""

                    CommitteeMembership.objects.update_or_create(
                        membership=parl_ms,
                        committee_code=c_code,
                        member_start_date=c_start,
                        defaults={
                            "committee_id": committee.get("committeeID"),
                            "committee_uri": committee.get("uri", ""),
                            "committee_name_en": name_en,
                            "committee_name_ga": name_ga,
                            "committee_type": committee_type_str,
                            "expiry_type": committee.get("expiryType", ""),
                            "status": committee.get("mainStatus", ""),
                            "role_title": role_title,
                            "role_start_date": role_start,
                            "member_end_date": parse_date(member_range.get("end")),
                        },
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Politicians: {p_created} created, {p_updated} updated. "
                f"Memberships: {m_created} created, {m_updated} updated."
            )
        )
