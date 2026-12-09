import os
from django import forms
from django.contrib.auth.models import User
from .models import (
    Project, Room, RoomImage, RoomAnalysis,
    RoomMaterialSelection, Material, Supplier, SupplierOffer,
    Quotation, Revision, ProjectMessage
)

class UserRegistrationForm(forms.ModelForm):
    ROLE_CHOICES = [
        ('client', 'Client / Homeowner'),
        ('designer', 'Interior Designer / Architect'),
    ]

    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.RadioSelect, initial='client')
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. +91 98765 43210'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Choose password (min 6 chars)'}),
        min_length=6,
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm password'}),
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. johndoe'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password')
        p2 = cleaned_data.get('confirm_password')
        if p1 and p2 and p1 != p2:
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned_data


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'style', 'description', 'budget', 'delivery_pincode', 'status']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Sobha Windsor 3BHK Penthouse'}),
            'style': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Japandi, Modern Minimalist, Neo-Classical'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Describe your design aspirations and key requirements'}),
            'budget': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 500000'}),
            'delivery_pincode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 560066'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class RoomForm(forms.ModelForm):
    room_type = forms.ChoiceField(
        choices=Room.ROOM_TYPE_CHOICES,
        required=False,
        initial='living_room',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    length = forms.DecimalField(required=False, initial=14.0, widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '14'}))
    width = forms.DecimalField(required=False, initial=12.0, widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '12'}))
    height = forms.DecimalField(required=False, initial=10.0, widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '10'}))

    class Meta:
        model = Room
        fields = ['name', 'room_type', 'length', 'width', 'height', 'requirements']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Master Bedroom'}),
            'requirements': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Specific preferences: e.g. Warm lighting, marble flooring, fluted accent wall'}),
        }

    def clean_room_type(self):
        return self.cleaned_data.get('room_type') or 'living_room'

    def clean_length(self):
        return self.cleaned_data.get('length') or 0.0

    def clean_width(self):
        return self.cleaned_data.get('width') or 0.0

    def clean_height(self):
        return self.cleaned_data.get('height') or 10.0


class RoomImageUploadForm(forms.ModelForm):
    class Meta:
        model = RoomImage
        fields = ['image', 'caption']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'caption': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Current living room from main doorway'}),
        }


class RoomAnalysisPromptForm(forms.Form):
    user_prompt = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'e.g. "Identify the design style of this room, tell me what it needs, and provide a detailed material breakdown and cost estimate to renovate it in a warm minimalist look."'
        }),
        required=False,
        label="Design & Cost Analysis Instructions"
    )
    image_id = forms.IntegerField(widget=forms.HiddenInput(), required=False)


class RoomMaterialSelectionForm(forms.ModelForm):
    class Meta:
        model = RoomMaterialSelection
        fields = ['quantity', 'wastage_percent', 'notes']
        widgets = {
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Area or units needed'}),
            'wastage_percent': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '10.0'}),
            'notes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Main floor area with 10% cutting wastage'}),
        }


class MaterialExcelImportForm(forms.Form):
    excel_file = forms.FileField(
        label="Materials Excel File (.xlsx)",
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx'})
    )
    images_zip = forms.FileField(
        required=False,
        label="Optional Product Images ZIP (.zip)",
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.zip'})
    )

    def clean_excel_file(self):
        uploaded = self.cleaned_data['excel_file']
        if not uploaded.name.lower().endswith('.xlsx'):
            raise forms.ValidationError("Please upload an Excel workbook saved as .xlsx.")
        return uploaded

    def clean_images_zip(self):
        uploaded = self.cleaned_data.get('images_zip')
        if uploaded and not uploaded.name.lower().endswith('.zip'):
            raise forms.ValidationError("Images archive must be a .zip file.")
        return uploaded


class MaterialForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = [
            'name', 'category', 'brand', 'product_code',
            'dimensions', 'finish', 'unit', 'unit_price',
            'description', 'image', 'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Statuario Gold Vitrified Tile'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'brand': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Kajaria Eternity'}),
            'product_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. KJ-STAT-8016 (optional)'}),
            'dimensions': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 800x1600 mm'}),
            'finish': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Polished Glossy / Matte'}),
            'unit': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'sq.ft, piece, box'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '125.00'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Key material properties & room suitability'}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_product_code(self):
        code = (self.cleaned_data.get('product_code') or '').strip()
        return code or None


class MaterialImageForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = ['image']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'form-control form-control-sm', 'accept': 'image/*'}),
        }


class AdminSupplierOfferForm(forms.ModelForm):
    new_supplier_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Or enter a new supplier name'}),
        label="New Supplier Name (Optional)"
    )
    new_supplier_store_type = forms.ChoiceField(
        required=False,
        choices=Supplier.STORE_TYPE_CHOICES,
        initial='specialist',
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = SupplierOffer
        fields = ['material', 'supplier', 'price', 'unit', 'moq', 'gst_included', 'delivery_charge', 'availability', 'serviceable_pincodes']
        widgets = {
            'material': forms.Select(attrs={'class': 'form-select'}),
            'supplier': forms.Select(attrs={'class': 'form-select'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '120.00'}),
            'unit': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'sq.ft'}),
            'moq': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'gst_included': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'delivery_charge': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'availability': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'In Stock'}),
            'serviceable_pincodes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '* or 560001,560066'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['supplier'].required = False

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('supplier') and not (cleaned.get('new_supplier_name') or '').strip():
            raise forms.ValidationError("Please choose an existing supplier or enter a new supplier name.")
        return cleaned


ALLOWED_MESSAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.pdf'}
MAX_MESSAGE_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB


class QuotationForm(forms.ModelForm):
    """Formal project quotation submitted by a designer to the client."""

    class Meta:
        model = Quotation
        fields = ['title', 'total_amount', 'notes']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Complete Living & Bedroom Execution Quote',
            }),
            'total_amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '1',
                'placeholder': 'e.g. 240000.00',
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Include scope of work, timeline, milestones, and material inclusions...',
            }),
        }


class ProjectMessageForm(forms.ModelForm):
    """Chat message and optional design/floor-plan attachment for approved projects."""

    class Meta:
        model = ProjectMessage
        fields = ['body', 'attachment']
        widgets = {
            'body': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Write a message to discuss site schedule, finishes, or quotation details...',
            }),
            'attachment': forms.FileInput(attrs={
                'class': 'form-control form-control-sm',
                'accept': '.jpg,.jpeg,.png,.webp,.pdf',
            }),
        }

    def clean_body(self):
        body = (self.cleaned_data.get('body') or '').strip()
        if not body:
            raise forms.ValidationError("Please enter a message before sending.")
        return body

    def clean_attachment(self):
        attachment = self.cleaned_data.get('attachment')
        if not attachment:
            return attachment
        ext = os.path.splitext(attachment.name)[1].lower()
        if ext not in ALLOWED_MESSAGE_EXTENSIONS:
            raise forms.ValidationError(
                "Unsupported attachment type. Upload JPG, PNG, WEBP, or PDF files only."
            )
        if attachment.size > MAX_MESSAGE_ATTACHMENT_BYTES:
            raise forms.ValidationError("Attachment must be 10 MB or smaller.")
        return attachment


class RevisionRequestForm(forms.ModelForm):
    """Client or designer tracked revision item on an approved project."""

    class Meta:
        model = Revision
        fields = ['title', 'details']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Swap living room accent laminate to warm oak',
            }),
            'details': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Describe the change, room affected, or updated preference...',
            }),
        }
