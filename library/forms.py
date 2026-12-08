from datetime import date
import re

from django import forms
from django.utils import timezone

from .models import Books, Members


class BookForm(forms.ModelForm):
    """Form for adding and editing library books with copy-count and ISBN validation."""

    class Meta:
        model = Books
        fields = [
            'title',
            'author',
            'category',
            'isbn',
            'publisher',
            'publication_year',
            'total_copies',
            'available_copies',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Clean Code',
                'maxlength': 150,
                'required': True,
            }),
            'author': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Robert C. Martin',
                'maxlength': 100,
                'required': True,
            }),
            'category': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Programming, AI, Database',
                'maxlength': 50,
            }),
            'isbn': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 978-0132350884',
                'maxlength': 30,
            }),
            'publisher': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Prentice Hall',
                'maxlength': 100,
            }),
            'publication_year': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 2023',
                'min': 1400,
                'max': date.today().year + 1,
            }),
            'total_copies': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'required': True,
            }),
            'available_copies': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'required': True,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields['total_copies'].initial = 1
            self.fields['available_copies'].initial = 1

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise forms.ValidationError('Book title is required.')
        return title

    def clean_author(self):
        author = (self.cleaned_data.get('author') or '').strip()
        if not author:
            raise forms.ValidationError('Author name is required.')
        return author

    def clean_category(self):
        category = (self.cleaned_data.get('category') or '').strip()
        return category or None

    def clean_isbn(self):
        # Convert blank ISBN to None so MySQL UNIQUE allows multiple books without an ISBN.
        isbn = (self.cleaned_data.get('isbn') or '').strip()
        return isbn or None

    def clean_publisher(self):
        publisher = (self.cleaned_data.get('publisher') or '').strip()
        return publisher or None

    def clean_publication_year(self):
        year = self.cleaned_data.get('publication_year')
        max_year = date.today().year + 1
        if year is not None and (year < 1400 or year > max_year):
            raise forms.ValidationError(f'Publication year must be between 1400 and {max_year}.')
        return year

    def clean_total_copies(self):
        total = self.cleaned_data.get('total_copies')
        if total is None or total < 0:
            raise forms.ValidationError('Total copies must be 0 or greater.')
        return total

    def clean_available_copies(self):
        available = self.cleaned_data.get('available_copies')
        if available is None or available < 0:
            raise forms.ValidationError('Available copies must be 0 or greater.')
        return available

    def clean(self):
        cleaned_data = super().clean()
        total = cleaned_data.get('total_copies')
        available = cleaned_data.get('available_copies')
        if total is not None and available is not None and available > total:
            self.add_error(
                'available_copies',
                'Available copies cannot exceed total copies.',
            )
        return cleaned_data


class MemberForm(forms.ModelForm):
    """Form for registering and editing library members."""

    email = forms.EmailField(
        required=False,
        max_length=100,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g. member@example.com',
            'maxlength': 100,
        }),
    )

    class Meta:
        model = Members
        fields = [
            'member_name',
            'email',
            'phone',
            'address',
            'join_date',
        ]
        widgets = {
            'member_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Ananya Nair',
                'maxlength': 100,
                'required': True,
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 9876543210',
                'maxlength': 15,
            }),
            'address': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Trivandrum, Kerala',
                'maxlength': 255,
            }),
            'join_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields['join_date'].initial = timezone.localdate()

    def clean_member_name(self):
        name = (self.cleaned_data.get('member_name') or '').strip()
        if not name:
            raise forms.ValidationError('Member name is required.')
        return name

    def clean_email(self):
        # Convert blank email to None so MySQL UNIQUE allows multiple members without an email.
        email = (self.cleaned_data.get('email') or '').strip().lower()
        return email or None

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if not phone:
            return None
        if not re.fullmatch(r'[0-9+\-\s()]{7,15}', phone):
            raise forms.ValidationError('Enter a valid phone number (7–15 characters, digits/+- only).')
        digits_only = re.sub(r'\D', '', phone)
        if len(digits_only) < 7:
            raise forms.ValidationError('Phone number must contain at least 7 digits.')
        return phone

    def clean_address(self):
        address = (self.cleaned_data.get('address') or '').strip()
        return address or None


class AvailableBookChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f'{obj.title} by {obj.author} - {obj.available_copies} available'


class IssueBookForm(forms.Form):
    member = forms.ModelChoiceField(
        queryset=Members.objects.order_by('member_name'),
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    book = AvailableBookChoiceField(
        queryset=Books.objects.filter(available_copies__gt=0).order_by('title'),
        widget=forms.Select(attrs={'class': 'form-control'}),
        empty_label='Select an available book',
    )
    due_date = forms.DateField(
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        }),
    )

    def clean_due_date(self):
        due_date = self.cleaned_data['due_date']
        if due_date < timezone.localdate():
            raise forms.ValidationError('The due date cannot be before today.')
        return due_date
