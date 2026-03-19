from django.contrib import admin
from .models import Election, Candidacy, ParliamentaryDivision, PoliticianVote


class CandidacyInline(admin.TabularInline):
    model = Candidacy
    extra = 0
    fields = ("politician", "constituency", "result", "first_preference_votes", "count_reached", "quota")
    raw_id_fields = ("politician",)


class PoliticianVoteInline(admin.TabularInline):
    model = PoliticianVote
    extra = 0
    fields = ("politician", "vote")
    raw_id_fields = ("politician",)


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = ("name", "election_type", "country", "date", "candidacy_count")
    list_filter = ("election_type", "country")
    search_fields = ("name", "description")
    inlines = [CandidacyInline]
    readonly_fields = ("created_at",)

    @admin.display(description="Candidates")
    def candidacy_count(self, obj):
        return obj.candidacies.count()


@admin.register(Candidacy)
class CandidacyAdmin(admin.ModelAdmin):
    list_display = ("politician", "election", "constituency", "result", "first_preference_votes", "count_reached")
    list_filter = ("result", "election")
    search_fields = ("politician__name", "election__name", "constituency")
    raw_id_fields = ("politician", "election")


@admin.register(ParliamentaryDivision)
class ParliamentaryDivisionAdmin(admin.ModelAdmin):
    list_display = ("date", "house_show_as", "subject_short", "outcome", "tally_ta", "tally_nil", "tally_staon")
    list_filter = ("outcome", "house_code", "is_bill")
    search_fields = ("subject", "debate_name", "vote_id")
    readonly_fields = ("uri", "vote_id", "datetime")
    inlines = [PoliticianVoteInline]

    @admin.display(description="Subject")
    def subject_short(self, obj):
        return obj.subject[:80] + "…" if len(obj.subject) > 80 else obj.subject


@admin.register(PoliticianVote)
class PoliticianVoteAdmin(admin.ModelAdmin):
    list_display = ("politician", "division_date", "division_subject_short", "vote")
    list_filter = ("vote",)
    search_fields = ("politician__name", "division__subject")
    raw_id_fields = ("politician", "division")

    @admin.display(description="Date", ordering="division__date")
    def division_date(self, obj):
        return obj.division.date

    @admin.display(description="Subject")
    def division_subject_short(self, obj):
        s = obj.division.subject
        return s[:60] + "…" if len(s) > 60 else s
