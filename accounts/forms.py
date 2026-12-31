from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from config.form_a11y import ErrorAriaMixin

User = get_user_model()


class LowercaseCharField(forms.CharField):
    """Strips whitespace and lowercases input before validators run."""

    def to_python(self, value):
        value = super().to_python(value)
        return value.strip().lower() if value else value


class LowercaseEmailField(forms.EmailField):
    """Strips whitespace and lowercases email before validators run."""

    def to_python(self, value):
        value = super().to_python(value)
        return value.strip().lower() if value else value


class RegisterForm(ErrorAriaMixin, forms.ModelForm):
    """Registration form enforcing lowercase unique email/username and Django password checks."""

    password = forms.CharField(
        label="Parola",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "placeholder": "En az 8 karakter"}
        ),
        error_messages={"required": "Parola zorunludur."},
    )
    password_confirm = forms.CharField(
        label="Parola (tekrar)",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "placeholder": "Parolanı tekrar yaz"}
        ),
        error_messages={"required": "Parola tekrarı zorunludur."},
    )

    class Meta:
        model = User
        fields = ("username", "email")
        field_classes = {
            "username": LowercaseCharField,
            "email": LowercaseEmailField,
        }
        labels = {
            "username": "Kullanıcı adı",
            "email": "E-posta",
        }
        widgets = {
            "username": forms.TextInput(
                attrs={
                    "autocomplete": "username",
                    "placeholder": "ornek_kullanici",
                    "minlength": 3,
                    "maxlength": 20,
                }
            ),
            "email": forms.EmailInput(
                attrs={"autocomplete": "email", "placeholder": "ornek@eposta.com"}
            ),
        }
        error_messages = {
            "username": {
                "required": "Kullanıcı adı zorunludur.",
                "unique": "Bu kullanıcı adı zaten kullanılıyor.",
                "max_length": "Kullanıcı adı en fazla 20 karakter olabilir.",
            },
            "email": {
                "required": "E-posta adresi zorunludur.",
                "invalid": "Geçerli bir e-posta adresi gir.",
                "unique": "Bu e-posta adresi zaten kayıtlı.",
            },
        }

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("Bu e-posta adresi zaten kayıtlı.")
        return email

    def clean_username(self) -> str:
        username = self.cleaned_data["username"].strip().lower()
        if User.objects.filter(username=username).exists():
            raise ValidationError("Bu kullanıcı adı zaten kullanılıyor.")
        return username

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        if password and password_confirm and password != password_confirm:
            self.add_error("password_confirm", "Parolalar birbiriyle eşleşmiyor.")
            return cleaned_data

        if password:
            temp_user = User(
                email=cleaned_data.get("email", ""),
                username=cleaned_data.get("username", ""),
            )
            try:
                validate_password(password, user=temp_user)
            except ValidationError as exc:
                self.add_error("password", exc)

        return cleaned_data

    def save(self, commit: bool = True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.username = self.cleaned_data["username"]
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(ErrorAriaMixin, forms.Form):
    """Email-based login form."""

    email = forms.EmailField(
        label="E-posta",
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": "ornek@eposta.com"}
        ),
        error_messages={
            "required": "E-posta adresi zorunludur.",
            "invalid": "Geçerli bir e-posta adresi gir.",
        },
    )
    password = forms.CharField(
        label="Parola",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "placeholder": "Parolan"}
        ),
        error_messages={"required": "Parola zorunludur."},
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean_email(self) -> str:
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        password = cleaned_data.get("password")

        if email and password:
            self.user_cache = authenticate(
                self.request,
                username=email,
                password=password,
            )
            if self.user_cache is None:
                raise ValidationError("E-posta veya parola hatalı.")
            if not self.user_cache.is_active:
                raise ValidationError("Bu hesap devre dışı bırakılmış.")

        return cleaned_data

    def get_user(self):
        return self.user_cache
