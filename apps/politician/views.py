from datetime import date

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Max, Min, Q
from .models import Constituency, CommitteeMembership, Party, ParliamentaryMembership, Politician
from .forms import PoliticianForm


def home(request):
    return render(request, "politician/home.html")


def politician_list(request):
    country = request.GET.get("country", "")
    party_id = request.GET.get("party", "")
    constituency_id = request.GET.get("constituency", "")
    politicians = Politician.objects.select_related("party", "constituency")

    if country:
        politicians = politicians.filter(country=country)
    if party_id:
        politicians = politicians.filter(party_id=party_id)
    if constituency_id:
        politicians = politicians.filter(constituency_id=constituency_id)

    parties = Party.objects.all()
    constituencies = Constituency.objects.all()

    active_party = parties.filter(pk=party_id).first() if party_id else None
    active_constituency = constituencies.filter(pk=constituency_id).first() if constituency_id else None

    context = {
        "politicians": politicians,
        "parties": parties,
        "constituencies": constituencies,
        "active_party": active_party,
        "active_party_id": party_id,
        "active_country": country,
        "active_constituency": active_constituency,
        "active_constituency_id": constituency_id,
    }

    if request.headers.get("HX-Request"):
        return render(request, "politician/partials/politician_list.html", context)
    return render(request, "politician/list.html", context)


def politician_detail(request, pk):
    politician = get_object_or_404(Politician, pk=pk)
    elections = politician.candidacies.select_related("election").order_by("-election__date")
    parliamentary_memberships = (
        politician.parliamentary_memberships
        .prefetch_related("party_affiliations", "committee_memberships")
        .order_by("-start_date")
    )

    all_votes_qs = politician.division_votes.select_related("division")
    total_votes = all_votes_qs.count()

    if total_votes:
        ta_count   = all_votes_qs.filter(vote="ta").count()
        nil_count  = all_votes_qs.filter(vote="nil").count()
        staon_count = all_votes_qs.filter(vote="staon").count()
        with_majority = all_votes_qs.filter(
            Q(vote="ta",   division__outcome="Carried") |
            Q(vote="nil",  division__outcome="Lost")
        ).count()
        bill_count = all_votes_qs.filter(division__is_bill=True).count()
        vote_stats = {
            "total": total_votes,
            "ta": ta_count,
            "nil": nil_count,
            "staon": staon_count,
            "ta_pct": round(ta_count / total_votes * 100),
            "nil_pct": round(nil_count / total_votes * 100),
            "staon_pct": round(staon_count / total_votes * 100),
            "with_majority": with_majority,
            "with_majority_pct": round(with_majority / total_votes * 100),
            "bill_count": bill_count,
            "bill_pct": round(bill_count / total_votes * 100),
        }
    else:
        vote_stats = None

    division_votes = all_votes_qs.order_by("-division__date")[:100]

    # Per-term stats keyed by parliamentary membership pk
    term_stats = {}
    for ms in parliamentary_memberships:
        end = ms.end_date or date.today()
        qs = all_votes_qs.filter(division__date__gte=ms.start_date, division__date__lte=end)
        total = qs.count()
        if total:
            ta = qs.filter(vote="ta").count()
            nil = qs.filter(vote="nil").count()
            staon = qs.filter(vote="staon").count()
            wm = qs.filter(
                Q(vote="ta", division__outcome="Carried") |
                Q(vote="nil", division__outcome="Lost")
            ).count()
            term_stats[ms.pk] = {
                "total": total,
                "ta": ta, "nil": nil, "staon": staon,
                "ta_pct": round(ta / total * 100),
                "nil_pct": round(nil / total * 100),
                "staon_pct": round(staon / total * 100),
                "with_majority": wm,
                "with_majority_pct": round(wm / total * 100),
            }

    return render(request, "politician/detail.html", {
        "politician": politician,
        "elections": elections,
        "parliamentary_memberships": parliamentary_memberships,
        "division_votes": division_votes,
        "vote_stats": vote_stats,
        "term_stats": term_stats,
    })


@login_required
def politician_create(request):
    if request.method == "POST":
        form = PoliticianForm(request.POST, request.FILES)
        if form.is_valid():
            politician = form.save(commit=False)
            politician.created_by = request.user
            politician.save()
            messages.success(request, "Politician profile created.")
            return redirect("politician:detail", pk=politician.pk)
    else:
        form = PoliticianForm()
    return render(request, "politician/form.html", {"form": form, "title": "Add Politician"})


@login_required
def politician_edit(request, pk):
    politician = get_object_or_404(Politician, pk=pk)
    if request.method == "POST":
        form = PoliticianForm(request.POST, request.FILES, instance=politician)
        if form.is_valid():
            form.save()
            messages.success(request, "Politician profile updated.")
            return redirect("politician:detail", pk=politician.pk)
    else:
        form = PoliticianForm(instance=politician)
    return render(request, "politician/form.html", {"form": form, "title": "Edit Politician", "politician": politician})


@login_required
def politician_delete(request, pk):
    politician = get_object_or_404(Politician, pk=pk)
    if request.method == "POST":
        politician.delete()
        messages.success(request, "Politician profile deleted.")
        return redirect("politician:home")
    return render(request, "politician/confirm_delete.html", {"object": politician, "type": "politician"})


# ── Parliamentary sessions ───────────────────────────────────────────────────

def parliament_list(request):
    sessions = (
        ParliamentaryMembership.objects
        .values("house_code", "house_no", "house_show_as")
        .annotate(
            member_count=Count("politician", distinct=True),
            start=Min("start_date"),
            end=Max("end_date"),
        )
        .order_by("house_code", "-house_no")
    )
    return render(request, "politician/parliament_list.html", {"sessions": sessions})


def parliament_detail(request, house_code, house_no):
    memberships = (
        ParliamentaryMembership.objects
        .filter(house_code=house_code, house_no=str(house_no))
        .select_related("politician", "politician__party", "politician__constituency")
        .prefetch_related("party_affiliations")
        .order_by("politician__name")
    )
    if not memberships.exists():
        from django.http import Http404
        raise Http404
    first = memberships.first()
    context = {
        "house_show_as": first.house_show_as,
        "house_code": house_code,
        "house_no": house_no,
        "memberships": memberships,
    }
    return render(request, "politician/parliament_detail.html", context)


# ── Committees ───────────────────────────────────────────────────────────────

def committee_list(request):
    # Group committees by parliament session, newest first
    sessions = (
        ParliamentaryMembership.objects
        .values("house_code", "house_no", "house_show_as")
        .annotate(start=Min("start_date"))
        .order_by("house_code", "-house_no")
    )
    sessions_with_committees = []
    for session in sessions:
        committees = (
            CommitteeMembership.objects
            .filter(membership__house_code=session["house_code"], membership__house_no=session["house_no"])
            .values("committee_code", "committee_name_en", "committee_name_ga", "committee_type")
            .annotate(member_count=Count("membership__politician", distinct=True))
            .order_by("committee_name_en")
        )
        if committees.exists():
            sessions_with_committees.append({
                "session": session,
                "committees": committees,
            })
    return render(request, "politician/committee_list.html", {"sessions": sessions_with_committees})


def committee_detail(request, house_code, house_no, committee_code):
    from django.db.models import Prefetch
    from apps.elections.models import ParliamentaryDivision, PoliticianVote

    memberships = (
        CommitteeMembership.objects
        .filter(
            committee_code=committee_code,
            membership__house_code=house_code,
            membership__house_no=str(house_no),
        )
        .select_related(
            "membership__politician",
            "membership__politician__party",
            "membership__politician__constituency",
        )
        .prefetch_related("membership__party_affiliations")
        .order_by("membership__politician__name", "-member_start_date")
    )
    if not memberships.exists():
        from django.http import Http404
        raise Http404
    first = memberships.first()

    politician_ids = list(
        memberships.values_list("membership__politician_id", flat=True).distinct()
    )

    raw_divisions = (
        ParliamentaryDivision.objects
        .filter(house_code=house_code, house_no=str(house_no))
        .prefetch_related(
            Prefetch(
                "politician_votes",
                queryset=PoliticianVote.objects.filter(
                    politician_id__in=politician_ids
                ).select_related("politician"),
                to_attr="member_votes",
            )
        )
        .order_by("-date", "-datetime")
    )

    divisions = []
    for div in raw_divisions:
        if not div.member_votes:
            continue
        ta = sum(1 for v in div.member_votes if v.vote == "ta")
        nil = sum(1 for v in div.member_votes if v.vote == "nil")
        staon = sum(1 for v in div.member_votes if v.vote == "staon")
        divisions.append({
            "division": div,
            "member_votes": div.member_votes,
            "ta": ta,
            "nil": nil,
            "staon": staon,
        })
        if len(divisions) == 100:
            break

    context = {
        "house_code": house_code,
        "house_no": house_no,
        "house_show_as": first.membership.house_show_as,
        "committee_code": committee_code,
        "committee_name_en": first.committee_name_en,
        "committee_name_ga": first.committee_name_ga,
        "committee_type": first.committee_type,
        "memberships": memberships,
        "divisions": divisions,
    }
    return render(request, "politician/committee_detail.html", context)
