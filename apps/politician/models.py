from django.db import models
from django.contrib.auth import get_user_model
from django_countries.fields import CountryField

User = get_user_model()


class Party(models.Model):
    name = models.CharField(max_length=200, unique=True)
    country = CountryField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "parties"

    def __str__(self) -> str:
        return self.name


class Constituency(models.Model):
    name = models.CharField(max_length=200)
    country = CountryField(blank=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("name", "country")]

    def __str__(self) -> str:
        return self.name


class Politician(models.Model):
    # Core identity
    uri = models.CharField(max_length=500, unique=True, blank=True, null=True)
    p_id = models.CharField(max_length=200, blank=True)
    member_code = models.CharField(max_length=200, blank=True)
    name = models.CharField(max_length=200)
    full_name = models.CharField(max_length=300, blank=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    gender = models.CharField(max_length=20, blank=True)
    wiki_title = models.CharField(max_length=300, blank=True)
    date_of_death = models.DateField(blank=True, null=True)

    # Current / summary fields (denormalised for list display)
    party = models.ForeignKey(
        Party, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="politicians"
    )
    country = CountryField(blank=True)
    constituency = models.ForeignKey(
        Constituency, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="politicians"
    )

    # Media
    image_url = models.URLField(max_length=500, blank=True)
    photo = models.ImageField(upload_to="politicians/", blank=True, null=True)

    # Extra info
    bio = models.TextField(blank=True)
    website = models.URLField(blank=True)

    # Audit
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="politicians_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.party})"


class ParliamentaryMembership(models.Model):
    """A single term in a house (Dáil or Seanad)."""

    HOUSE_CHOICES = [
        ("dail", "Dáil Éireann"),
        ("seanad", "Seanad Éireann"),
    ]

    politician = models.ForeignKey(
        Politician, on_delete=models.CASCADE, related_name="parliamentary_memberships"
    )
    uri = models.CharField(max_length=500, unique=True)
    house_code = models.CharField(max_length=20, choices=HOUSE_CHOICES)
    house_no = models.CharField(max_length=10)
    house_show_as = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)

    # Constituency / panel represented
    represent_type = models.CharField(max_length=50, blank=True)   # constituency / panel
    constituency_code = models.CharField(max_length=100, blank=True)
    constituency_name = models.CharField(max_length=200, blank=True)
    constituency_uri = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return f"{self.politician.name} — {self.house_show_as}"


class PartyAffiliation(models.Model):
    """Party membership within a parliamentary term."""

    membership = models.ForeignKey(
        ParliamentaryMembership, on_delete=models.CASCADE,
        related_name="party_affiliations"
    )
    party_code = models.CharField(max_length=200)
    party_show_as = models.CharField(max_length=200)
    party_uri = models.CharField(max_length=500, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return f"{self.party_show_as} ({self.start_date} – {self.end_date or 'present'})"


class CommitteeMembership(models.Model):
    """Membership of a committee within a parliamentary term."""

    membership = models.ForeignKey(
        ParliamentaryMembership, on_delete=models.CASCADE,
        related_name="committee_memberships"
    )
    committee_code = models.CharField(max_length=50)
    committee_id = models.IntegerField(blank=True, null=True)
    committee_uri = models.CharField(max_length=500, blank=True)
    committee_name_en = models.CharField(max_length=300)
    committee_name_ga = models.CharField(max_length=300, blank=True)
    committee_type = models.CharField(max_length=200, blank=True)
    expiry_type = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=50, blank=True)
    role_title = models.CharField(max_length=100, blank=True)
    role_start_date = models.DateField(blank=True, null=True)
    member_start_date = models.DateField()
    member_end_date = models.DateField(blank=True, null=True)

    class Meta:
        ordering = ["-member_start_date"]
        unique_together = [("membership", "committee_code", "member_start_date")]

    def __str__(self) -> str:
        role = f" ({self.role_title})" if self.role_title else ""
        return f"{self.committee_name_en}{role}"
