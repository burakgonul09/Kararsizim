from django.contrib import admin

from .models import Option, Poll, Vote


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0
    min_num = 2
    max_num = 5
    fields = ("position", "text")
    ordering = ("position",)


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "owner", "option_count", "vote_count", "created_at")
    list_filter = ("created_at",)
    search_fields = ("question", "owner__username")
    readonly_fields = ("created_at",)
    inlines = [OptionInline]

    @admin.display(description="Seçenek sayısı")
    def option_count(self, obj: Poll) -> int:
        return obj.options.count()

    @admin.display(description="Oy sayısı")
    def vote_count(self, obj: Poll) -> int:
        return obj.votes.count()


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("poll", "option", "user", "created_at")
    list_filter = ("created_at",)
    search_fields = ("poll__question", "option__text", "user__username")
    readonly_fields = ("poll", "option", "user", "voter_token", "created_at")
