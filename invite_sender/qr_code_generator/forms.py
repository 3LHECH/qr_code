from django import forms
from .models import Person,Event
from django.utils import timezone
from django.core.exceptions import ValidationError
import re


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['event_name', 'expiration_date']
        widgets = {
            'event_name': forms.TextInput(attrs={
                'class': 'border rounded-lg px-3 py-2 w-full text-black bg-gray-100 focus:outline-none focus:ring-2 focus:ring-gray-300 focus:border-gray-400',
                'placeholder': 'Event Name'
            }),
            'expiration_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'border rounded-lg px-3 py-2 w-full text-black bg-gray-100 focus:outline-none focus:ring-2 focus:ring-gray-300 focus:border-gray-400'
            }),
        }
        labels = {
            'event_name': 'Event Name',
            'expiration_date': 'Event Date'
        }

    def clean_expiration_date(self):
        expiration_date = self.cleaned_data.get('expiration_date')
        today = timezone.now().date()
        if expiration_date < today:
            raise forms.ValidationError("Event date must be in the future.")
        return expiration_date



class UploadFileForm(forms.Form):
    file = forms.FileField(
        label="",
        widget=forms.ClearableFileInput(attrs={
            'accept': '.xlsx',
            'class': 'hidden',  
            'id': 'file-upload'  
        })
    )
    event = forms.ModelChoiceField(
        queryset=Event.objects.all(),
        empty_label="Select an Event",
        widget=forms.Select(attrs={
            'class': 'border rounded-xl px-4 py-3 w-full sm:w-80 text-lg font-medium text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500'
        })
    )




class PersonForm(forms.ModelForm):
    class Meta:
        model = Person
        fields = ['nom', 'prenom', 'identifiant']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'border rounded px-3 py-2 w-full text-gray-800 focus:outline-none focus:ring-2 focus:ring-[#39c1bb]'
            }),
            'prenom': forms.TextInput(attrs={
                'class': 'border rounded px-3 py-2 w-full text-gray-800 focus:outline-none focus:ring-2 focus:ring-[#39c1bb]'
            }),
            'identifiant': forms.TextInput(attrs={
                'class': 'border rounded px-3 py-2 w-full text-gray-800 focus:outline-none focus:ring-2 focus:ring-[#39c1bb]'
            }),
        }

    def clean_nom(self):
        nom = self.cleaned_data.get('nom', '')
        if len(nom) < 3:
            raise forms.ValidationError("Le nom doit contenir au moins 3 caractères.")
        return nom

    def clean_prenom(self):
        prenom = self.cleaned_data.get('prenom', '')
        if len(prenom) < 3:
            raise forms.ValidationError("Le prénom doit contenir au moins 3 caractères.")
        return prenom

    def clean_identifiant(self):
        identifiant = self.cleaned_data.get('identifiant', '')
        if len(identifiant) ==0 :
            raise forms.ValidationError("Le CIN should not be empty")
        return identifiant