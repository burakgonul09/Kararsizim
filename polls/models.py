from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models


class Poll(models.Model):
    """A poll created by an authenticated user with 2 to 5 options."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="polls",
        verbose_name="Oluşturan",
    )
    question = models.CharField(
        max_length=200,
        validators=[
            MinLengthValidator(5, message="Soru en az 5 karakter olmalıdır."),
        ],
        verbose_name="Soru",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Oluşturulma tarihi",
    )

    class Meta:
        verbose_name = "Anket"
        verbose_name_plural = "Anketler"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.question


class Option(models.Model):
    """A single selectable option belonging to a Poll."""

    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name="options",
        verbose_name="Anket",
    )
    text = models.CharField(
        max_length=80,
        validators=[
            MinLengthValidator(1, message="Seçenek boş bırakılamaz."),
        ],
        verbose_name="Seçenek",
    )
    position = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
        verbose_name="Sıra",
    )

    class Meta:
        verbose_name = "Seçenek"
        verbose_name_plural = "Seçenekler"
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["poll", "position"],
                name="unique_option_position_per_poll",
            ),
            models.CheckConstraint(
                condition=models.Q(position__gte=1, position__lte=5),
                name="option_position_1_to_5",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.position}. {self.text}"


class Vote(models.Model):
    """A single vote cast by a guest (via signed voter_token cookie) or an authenticated user."""

    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name="votes",
        verbose_name="Anket",
    )
    option = models.ForeignKey(
        Option,
        on_delete=models.CASCADE,
        related_name="votes",
        verbose_name="Seçenek",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="votes",
        verbose_name="Kullanıcı",
    )
    voter_token = models.UUIDField(verbose_name="Ziyaretçi belirteci")
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Oy tarihi",
    )

    class Meta:
        verbose_name = "Oy"
        verbose_name_plural = "Oylar"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["poll", "voter_token"],
                name="unique_vote_per_poll_token",
            ),
            models.UniqueConstraint(
                fields=["poll", "user"],
                condition=models.Q(user__isnull=False),
                name="unique_vote_per_poll_user",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.poll_id} -> {self.option_id}"

    def clean(self):
        super().clean()
        if self.poll_id and self.option_id and self.option.poll_id != self.poll_id:
            raise ValidationError("Seçenek bu ankete ait değil.")
