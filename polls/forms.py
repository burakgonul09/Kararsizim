from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction

from config.form_a11y import ErrorAriaMixin

from .models import Option, Poll

MIN_OPTIONS = 2
MAX_OPTIONS = 5


class PollCreateForm(ErrorAriaMixin, forms.Form):
    """Server-validated poll creation form supporting 2 to 5 options."""

    question = forms.CharField(
        label="Soru",
        max_length=200,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "maxlength": 200,
                "placeholder": "Bugün sinemaya mı gitsem, restorana mı?",
            }
        ),
        error_messages={
            "required": "Soru alanı zorunludur.",
            "max_length": "Soru en fazla 200 karakter olabilir.",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cleaned_options: list[str] = []

        if self.is_bound:
            raw_values = list(self.data.getlist("options")[:MAX_OPTIONS])
        else:
            raw_values = []

        # Always render 5 rows in HTML so non-JS users can add up to 5 options;
        # poll_form.js progressively collapses extra empty rows down to 2.
        padded = list(raw_values)
        while len(padded) < MAX_OPTIONS:
            padded.append("")
        self.option_values = padded

    def clean_question(self) -> str:
        question = self.cleaned_data["question"].strip()
        if len(question) < 5:
            raise ValidationError("Soru en az 5 karakter olmalıdır.")
        if len(question) > 200:
            raise ValidationError("Soru en fazla 200 karakter olabilir.")
        return question

    def clean(self):
        cleaned_data = super().clean()
        raw_options = self.data.getlist("options")
        errors: list[str] = []

        non_empty = [value.strip() for value in raw_options if value.strip()]

        if len(non_empty) < MIN_OPTIONS:
            errors.append("En az 2 seçenek eklemelisin.")
        elif len(non_empty) > MAX_OPTIONS:
            errors.append("En fazla 5 seçenek ekleyebilirsin.")

        seen: set[str] = set()
        for option_text in non_empty:
            if len(option_text) > 80:
                errors.append(
                    f"\"{option_text[:30]}...\" seçeneği en fazla 80 karakter olabilir."
                )
            key = option_text.casefold()
            if key in seen:
                errors.append("Aynı seçeneği birden fazla kez yazamazsın.")
                break
            seen.add(key)

        for msg in dict.fromkeys(errors):
            self.add_error(None, msg)

        if not errors:
            self.cleaned_options = non_empty

        return cleaned_data

    def save(self, owner) -> Poll:
        with transaction.atomic():
            poll = Poll.objects.create(
                owner=owner,
                question=self.cleaned_data["question"],
            )
            Option.objects.bulk_create(
                [
                    Option(poll=poll, text=text, position=index)
                    for index, text in enumerate(self.cleaned_options, start=1)
                ]
            )
        return poll
