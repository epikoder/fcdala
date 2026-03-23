from django import forms
from django.conf import settings
from .models import EnrollmentRecord

CFG = settings.PROJECT_CONFIG

_input_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white"
_select_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white appearance-none cursor-pointer"
_textarea_cls = "w-full px-4 py-2.5 rounded-lg border text-sm outline-none transition-all focus:ring-2 focus:ring-blue-300 bg-white resize-none"
_file_cls = "w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:cursor-pointer"


class EnrollmentStep1Form(forms.ModelForm):
    class Meta:
        model = EnrollmentRecord
        fields = ["first_name", "middle_name", "last_name", "email", "phone",
                  "membership", "cooperative", "cmn"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["membership"].widget = forms.Select(choices=[("", "— Select membership —")] + CFG["MEMBERSHIP_CHOICES"])
        self.fields["cooperative"].widget = forms.Select(choices=[("", "— Select cooperative —")] + CFG["COOPERATIVE_CHOICES"])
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
        for field in self.fields.values():
            field.widget.attrs["class"] = _input_cls
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = _select_cls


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
