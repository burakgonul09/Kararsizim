from django.contrib import admin

from .models import Option, Poll


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0
    min_num = 2
    max_num = 5
    fields = ("position", "text")
    ordering = ("position",)


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "owner", "option_count", "created_at")
    list_filter = ("created_at",)
    search_fields = ("question", "owner__username")
    readonly_fields = ("created_at",)
    inlines = [OptionInline]

    @admin.display(description="Seçenek sayısı")
    def option_count(self, obj: Poll) -> int:
        return obj.options.count()
