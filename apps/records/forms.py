"""Forms and strict server-side file validation (PDF/JPG/PNG, max 5 MB, magic bytes)."""
from pathlib import Path

from django import forms
from django.conf import settings

from apps.records.models import ReportFile

MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF-", "application/pdf"),
    ".jpg": (b"\xff\xd8\xff", "image/jpeg"),
    ".jpeg": (b"\xff\xd8\xff", "image/jpeg"),
    ".png": (b"\x89PNG\r\n\x1a\n", "image/png"),
}


class MedicalRecordForm(forms.Form):
    diagnosis = forms.CharField(
        max_length=4000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Enter primary diagnosis and observations"}),
    )
    prescription = forms.CharField(
        max_length=4000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Medications, dosage, and duration"}),
    )
    notes = forms.CharField(
        max_length=4000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Follow-up instructions or private clinical notes"}),
    )


class ReportFileUploadForm(forms.ModelForm):
    class Meta:
        model = ReportFile
        fields = ("file",)

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if not uploaded:
            raise forms.ValidationError("Please choose a file to upload.")

        if uploaded.size > settings.MAX_REPORT_FILE_SIZE:
            raise forms.ValidationError("File is too large. Maximum allowed size is 5 MB.")

        ext = Path(uploaded.name).suffix.lower()
        if ext not in settings.ALLOWED_REPORT_EXTENSIONS:
            raise forms.ValidationError("Only PDF, JPG, and PNG files are allowed.")

        # Validate file header magic bytes to reject renamed executables/scripts
        signature, detected_mime = MAGIC_SIGNATURES[ext]
        pos = uploaded.tell()
        header = uploaded.read(16)
        uploaded.seek(pos)
        if not header.startswith(signature):
            raise forms.ValidationError(
                "The uploaded file content does not match its extension. Please upload a valid PDF, JPG, or PNG file."
            )

        uploaded.detected_content_type = detected_mime
        return uploaded
