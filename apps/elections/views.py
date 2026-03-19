from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Election, Candidacy
from .forms import ElectionForm, CandidacyForm


def election_list(request):
    country = request.GET.get("country", "")
    elections = Election.objects.select_related("created_by")
    if country:
        elections = elections.filter(country=country)
    return render(request, "elections/list.html", {"elections": elections, "active_country": country})


def election_detail(request, pk):
    election = get_object_or_404(Election, pk=pk)
    candidacies = election.candidacies.select_related("politician").order_by(
        "-first_preference_votes", "politician__name"
    )
    form = CandidacyForm(election=election) if request.user.is_authenticated else None
    return render(request, "elections/detail.html", {
        "election": election,
        "candidacies": candidacies,
        "form": form,
    })


@login_required
def election_create(request):
    if request.method == "POST":
        form = ElectionForm(request.POST)
        if form.is_valid():
            election = form.save(commit=False)
            election.created_by = request.user
            election.save()
            messages.success(request, "Election created.")
            return redirect("elections:detail", pk=election.pk)
    else:
        form = ElectionForm()
    return render(request, "elections/form.html", {"form": form, "title": "Create Election"})


@login_required
def election_edit(request, pk):
    election = get_object_or_404(Election, pk=pk)
    if request.method == "POST":
        form = ElectionForm(request.POST, instance=election)
        if form.is_valid():
            form.save()
            messages.success(request, "Election updated.")
            return redirect("elections:detail", pk=election.pk)
    else:
        form = ElectionForm(instance=election)
    return render(request, "elections/form.html", {"form": form, "title": "Edit Election", "election": election})


@login_required
def election_delete(request, pk):
    election = get_object_or_404(Election, pk=pk)
    if request.method == "POST":
        election.delete()
        messages.success(request, "Election deleted.")
        return redirect("elections:list")
    return render(request, "elections/confirm_delete.html", {"object": election, "type": "election"})


@login_required
def add_candidate(request, pk):
    election = get_object_or_404(Election, pk=pk)
    if request.method == "POST":
        form = CandidacyForm(request.POST, election=election)
        if form.is_valid():
            candidacy = form.save(commit=False)
            candidacy.election = election
            candidacy.save()
            messages.success(request, "Candidate added.")
    return redirect("elections:detail", pk=pk)


@login_required
def remove_candidate(request, pk, candidacy_pk):
    candidacy = get_object_or_404(Candidacy, pk=candidacy_pk, election_id=pk)
    if request.method == "POST":
        candidacy.delete()
        messages.success(request, "Candidate removed.")
    return redirect("elections:detail", pk=pk)


@login_required
def update_result(request, pk, candidacy_pk):
    candidacy = get_object_or_404(Candidacy, pk=candidacy_pk, election_id=pk)
    if request.method == "POST":
        result = request.POST.get("result")
        if result in dict(Candidacy.RESULT_CHOICES):
            candidacy.result = result
            candidacy.save()
    return redirect("elections:detail", pk=pk)
