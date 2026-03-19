from django import forms
from django.contrib.auth import get_user_model
from django_countries.fields import CountryField
from .models import UserProfile

User = get_user_model()


class SignupForm(forms.ModelForm):
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)
    country = CountryField().formfield(required=False)

    class Meta:
        model = User
        fields = ["username", "email"]

    def clean_password2(self):
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Passwords don't match.")
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            UserProfile.objects.create(
                user=user,
                country=self.cleaned_data.get("country", ""),
            )
        return user


class ProfileForm(forms.ModelForm):
    country = CountryField().formfield(required=False)

    class Meta:
        model = UserProfile
        fields = ["country", "bio", "avatar"]
