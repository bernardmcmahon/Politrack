from django.contrib import admin
from .models import Constituency, Party, Politician, ParliamentaryMembership, PartyAffiliation, CommitteeMembership


class PartyAffiliationInline(admin.TabularInline):
    model = PartyAffiliation
    extra = 0
    fields = ("party_show_as", "party_code", "start_date", "end_date")


class CommitteeMembershipInline(admin.TabularInline):
    model = CommitteeMembership
    extra = 0
    fields = ("committee_name_en", "committee_type", "role_title", "member_start_date", "member_end_date", "status")


class ParliamentaryMembershipInline(admin.TabularInline):
    model = ParliamentaryMembership
    extra = 0
    fields = ("house_show_as", "house_no", "constituency_name", "start_date", "end_date")
    readonly_fields = ("house_show_as", "house_no", "constituency_name", "start_date", "end_date")
    show_change_link = True


@admin.register(Party)
class PartyAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    list_filter = ("country",)
    search_fields = ("name",)


@admin.register(Constituency)
class ConstituencyAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    list_filter = ("country",)
    search_fields = ("name",)


@admin.register(Politician)
class PoliticianAdmin(admin.ModelAdmin):
    list_display = ("name", "party", "constituency", "country", "gender", "created_at")
    list_filter = ("party", "country", "gender", "constituency")
    list_select_related = ("party", "constituency")
    search_fields = ("name", "full_name", "party__name", "uri", "member_code")
    readonly_fields = ("uri", "p_id", "member_code", "created_at")
    inlines = [ParliamentaryMembershipInline]
    fieldsets = (
        ("Identity", {
            "fields": ("uri", "p_id", "member_code", "name", "full_name", "first_name", "last_name", "gender", "wiki_title", "date_of_death")
        }),
        ("Current / Summary", {
            "fields": ("party", "country", "constituency")
        }),
        ("Media & Contact", {
            "fields": ("image_url", "photo", "website")
        }),
        ("Bio", {
            "fields": ("bio",),
            "classes": ("collapse",),
        }),
        ("Audit", {
            "fields": ("created_by", "created_at"),
            "classes": ("collapse",),
        }),
    )


@admin.register(ParliamentaryMembership)
class ParliamentaryMembershipAdmin(admin.ModelAdmin):
    list_display = ("politician", "house_show_as", "house_no", "constituency_name", "start_date", "end_date")
    list_filter = ("house_code", "house_no")
    search_fields = ("politician__name", "constituency_name", "house_show_as")
    raw_id_fields = ("politician",)
    inlines = [PartyAffiliationInline, CommitteeMembershipInline]


@admin.register(PartyAffiliation)
class PartyAffiliationAdmin(admin.ModelAdmin):
    list_display = ("party_show_as", "politician_name", "start_date", "end_date")
    list_filter = ("party_show_as",)
    search_fields = ("party_show_as", "party_code", "membership__politician__name")
    raw_id_fields = ("membership",)

    @admin.display(description="Politician")
    def politician_name(self, obj):
        return obj.membership.politician.name


@admin.register(CommitteeMembership)
class CommitteeMembershipAdmin(admin.ModelAdmin):
    list_display = ("committee_name_en", "politician_name", "role_title", "member_start_date", "member_end_date", "status")
    list_filter = ("status", "expiry_type")
    search_fields = ("committee_name_en", "committee_name_ga", "membership__politician__name")
    raw_id_fields = ("membership",)

    @admin.display(description="Politician")
    def politician_name(self, obj):
        return obj.membership.politician.name
