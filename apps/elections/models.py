from django.db import models
from django.contrib.auth import get_user_model
from django_countries.fields import CountryField

User = get_user_model()


class Election(models.Model):
    TYPE_CHOICES = [
        ("general", "General"),
        ("local", "Local"),
        ("presidential", "Presidential"),
        ("parliamentary", "Parliamentary"),
        ("regional", "Regional"),
        ("referendum", "Referendum"),
        ("european", "European"),
        ("by_election", "By-election"),
    ]

    name = models.CharField(max_length=200)
    country = CountryField()
    election_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="general")
    date = models.DateField()
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="elections_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.name} ({self.country.name}, {self.date.year})"


class Candidacy(models.Model):
    """A politician's candidacy in a specific election, with PR-STV result data."""

    RESULT_CHOICES = [
        ("pending", "Pending"),
        ("won", "Won"),
        ("lost", "Lost"),
    ]

    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="candidacies")
    politician = models.ForeignKey(
        "politician.Politician", on_delete=models.CASCADE, related_name="candidacies"
    )
    result = models.CharField(max_length=10, choices=RESULT_CHOICES, default="pending")

    # PR-STV fields
    constituency = models.ForeignKey(
        "politician.Constituency", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="candidacies"
    )
    first_preference_votes = models.PositiveIntegerField(blank=True, null=True)
    count_reached = models.PositiveIntegerField(
        blank=True, null=True,
        help_text="Count number at which this candidate was elected or eliminated"
    )
    quota = models.PositiveIntegerField(
        blank=True, null=True,
        help_text="Droop quota for this constituency in this election"
    )
    total_valid_poll = models.PositiveIntegerField(
        blank=True, null=True,
        help_text="Total valid first preference votes cast in this constituency"
    )

    class Meta:
        unique_together = ("election", "politician")

    def __str__(self) -> str:
        return f"{self.politician} — {self.election}"

    @property
    def first_pref_pct(self) -> float | None:
        if self.first_preference_votes and self.total_valid_poll:
            return round(self.first_preference_votes / self.total_valid_poll * 100, 1)
        return None


class ParliamentaryDivision(models.Model):
    """A recorded division (vote) in the Dáil or Seanad."""

    OUTCOME_CHOICES = [
        ("Carried", "Carried"),
        ("Lost", "Lost"),
    ]

    uri = models.CharField(max_length=500, unique=True)
    vote_id = models.CharField(max_length=50)
    date = models.DateField()
    datetime = models.DateTimeField(blank=True, null=True)

    house_code = models.CharField(max_length=20)
    house_no = models.CharField(max_length=10)
    house_show_as = models.CharField(max_length=100)

    subject = models.TextField()
    debate_name = models.CharField(max_length=500, blank=True)
    debate_uri = models.CharField(max_length=500, blank=True)

    is_bill = models.BooleanField(default=False)
    tally_ta = models.PositiveIntegerField(default=0, help_text="Tá (Yes) votes")
    tally_nil = models.PositiveIntegerField(default=0, help_text="Níl (No) votes")
    tally_staon = models.PositiveIntegerField(default=0, help_text="Staon (Abstain) votes")
    outcome = models.CharField(max_length=10, choices=OUTCOME_CHOICES, blank=True)

    tellers = models.TextField(blank=True)
    vote_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-date", "-datetime"]

    def __str__(self) -> str:
        return f"{self.house_show_as} — {self.date} — {self.subject[:80]}"


class PoliticianVote(models.Model):
    """How an individual politician voted in a division."""

    VOTE_CHOICES = [
        ("ta", "Tá (Yes)"),
        ("nil", "Níl (No)"),
        ("staon", "Staon (Abstain)"),
    ]

    politician = models.ForeignKey(
        "politician.Politician", on_delete=models.CASCADE, related_name="division_votes"
    )
    division = models.ForeignKey(
        ParliamentaryDivision, on_delete=models.CASCADE, related_name="politician_votes"
    )
    vote = models.CharField(max_length=5, choices=VOTE_CHOICES)

    class Meta:
        unique_together = ("politician", "division")

    def __str__(self) -> str:
        return f"{self.politician.name} — {self.get_vote_display()} — {self.division.date}"
