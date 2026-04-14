import phonenumbers
from django import forms
from django.conf import settings
from .models import EnrollmentRecord

CFG = settings.PROJECT_CONFIG

_input_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white"
_select_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white appearance-none cursor-pointer"
_textarea_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white resize-none"
_file_cls = "w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:cursor-pointer"


def validate_ng_phone(value: str) -> str:
    """Validate and return E.164 phone. Raises ValidationError if invalid."""
    try:
        parsed = phonenumbers.parse(value, "NG")
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        pass
    raise forms.ValidationError("Enter a valid Nigerian phone number (e.g. 0812 345 6789).")


class PhoneLoginForm(forms.Form):
    phone = forms.CharField(
        max_length=20,
        label="Phone Number",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. 0812 345 6789",
            "class": _input_cls,
            "autofocus": True,
        }),
    )

    def clean_phone(self):
        return validate_ng_phone(self.cleaned_data["phone"])


class PfLoginForm(forms.Form):
    """Staff login: PF number + OTP flow."""
    pf_no = forms.CharField(
        max_length=50,
        label="PF Number",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. PF/C001",
            "class": _input_cls,
            "autofocus": True,
            "autocomplete": "username",
        }),
    )

    def clean_pf_no(self):
        return self.cleaned_data["pf_no"].strip().upper()


class AdminEmailLoginForm(forms.Form):
    """Admin login: email + password, then OTP is sent to admin's phone."""
    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={
            "placeholder": "admin@example.com",
            "class": _input_cls,
            "autofocus": True,
            "autocomplete": "email",
        }),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter your password",
            "class": _input_cls,
            "autocomplete": "current-password",
        }),
    )


class OTPForm(forms.Form):
    token = forms.CharField(
        max_length=6,
        min_length=6,
        label="Verification Code",
        widget=forms.TextInput(attrs={
            "placeholder": "6-digit code",
            "class": _input_cls + " text-center text-2xl tracking-widest font-bold",
            "inputmode": "numeric",
            "autocomplete": "one-time-code",
            "autofocus": True,
        }),
    )


class StaffImportForm(forms.Form):
    file = forms.FileField(
        label="Excel File (.xlsx)",
        widget=forms.FileInput(attrs={"accept": ".xlsx", "class": _file_cls}),
    )


class EnrollmentStep1Form(forms.ModelForm):
    class Meta:
        model = EnrollmentRecord
        fields = ["first_name", "middle_name", "last_name", "email",
                  "membership", "cooperative", "cmn"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["membership"].widget = forms.Select(choices=[("", "— Select membership —")] + CFG["MEMBERSHIP_CHOICES"])
        self.fields["cooperative"].widget = forms.Select(choices=[("", "— Select cooperative —")] + CFG["COOPERATIVE_CHOICES"])
        self.fields["email"].required = False
        self.fields["cmn"].required = False
        self.fields["cmn"].widget.attrs["readonly"] = True
        for field in self.fields.values():
            field.widget.attrs["class"] = _input_cls
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = _select_cls


class EnrollmentStep2Form(forms.ModelForm):
    class Meta:
        model = EnrollmentRecord
        fields = ["pf_no", "department", "grade_level", "ippis_no", "housing_mortgage_no"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["grade_level"].widget = forms.Select(
            choices=[("", "— Select grade level —")] + CFG["GRADE_LEVEL_CHOICES"]
        )
        self.fields["housing_mortgage_no"].required = False
        self.fields["pf_no"].widget.attrs["readonly"] = True
        self.fields["grade_level"].widget.attrs["disabled"] = True
        self.fields["grade_level"].required = False
        for field in self.fields.values():
            field.widget.attrs["class"] = _input_cls
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = _select_cls

    def clean_grade_level(self):
        # disabled select won't POST — preserve the saved value
        return self.instance.grade_level if self.instance else self.cleaned_data.get("grade_level")


class EnrollmentStep3Form(forms.ModelForm):
    class Meta:
        model = EnrollmentRecord
        fields = ["nok_name", "nok_phone", "nok_relationship", "nok_address"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nok_relationship"].widget = forms.Select(
            choices=[("", "— Select relationship —")] + CFG["RELATIONSHIP_CHOICES"]
        )
        self.fields["nok_address"].widget = forms.Textarea(attrs={"rows": 3})
        for field in self.fields.values():
            field.widget.attrs["class"] = _input_cls
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = _select_cls
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["class"] = _textarea_cls


class EnrollmentStep4Form(forms.ModelForm):
    class Meta:
        model = EnrollmentRecord
        fields = ["id_card_type", "id_card_number", "id_card_upload", "face_capture"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["id_card_type"].widget = forms.Select(
            choices=[("", "— Select ID type —")] + CFG["ID_TYPE_CHOICES"]
        )
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = _select_cls
            elif isinstance(field.widget, forms.ClearableFileInput):
                field.widget.attrs["class"] = _file_cls
            else:
                field.widget.attrs["class"] = _input_cls
