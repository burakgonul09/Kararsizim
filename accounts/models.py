from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models

USERNAME_VALIDATOR = RegexValidator(
    regex=r"^[a-z0-9_]+$",
    message="Kullanıcı adı yalnızca küçük İngilizce harf (a-z), rakam (0-9) ve alt çizgi (_) içerebilir.",
)


class UserManager(BaseUserManager):
    """Custom manager using lowercase email as the login identifier."""

    def create_user(self, email: str, username: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError("E-posta adresi zorunludur.")
        if not username:
            raise ValueError("Kullanıcı adı zorunludur.")

        normalized_email = self.normalize_email(email).strip().lower()
        normalized_username = username.strip().lower()

        user = self.model(
            email=normalized_email,
            username=normalized_username,
            **extra_fields,
        )
        user.set_password(password)
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, username: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Süper kullanıcı için is_staff=True olmalıdır.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Süper kullanıcı için is_superuser=True olmalıdır.")

        return self.create_user(email=email, username=username, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user model with email login and public username."""

    email = models.EmailField(
        unique=True,
        max_length=254,
        verbose_name="E-posta",
    )
    username = models.CharField(
        unique=True,
        max_length=20,
        validators=[
            MinLengthValidator(3, message="Kullanıcı adı en az 3 karakter olmalıdır."),
            USERNAME_VALIDATOR,
        ],
        verbose_name="Kullanıcı adı",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Kayıt tarihi",
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Aktif",
    )
    is_staff = models.BooleanField(
        default=False,
        verbose_name="Yönetici",
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "Kullanıcı"
        verbose_name_plural = "Kullanıcılar"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.username

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()
        if self.username:
            self.username = self.username.strip().lower()

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.username:
            self.username = self.username.strip().lower()
        super().save(*args, **kwargs)
