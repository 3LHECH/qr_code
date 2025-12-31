import secrets
from django.db import models
from django.utils import timezone
import os

class Event(models.Model):
    event_name = models.CharField(max_length=120)
    expiration_date = models.DateField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['event_name', 'expiration_date'], name='unique_event')
        ]

    def __str__(self):
        return f"{self.event_name} ({self.expiration_date})"


class Person(models.Model):
    nom = models.CharField(max_length=255)
    prenom = models.CharField(max_length=255)
    identifiant = models.CharField(max_length=255)
    matriculeEtudiant = models.CharField(max_length=255)
    groupe = models.CharField(max_length=255, null=True, blank=True)
    academic_year = models.CharField(max_length=30, null=True, blank=True)
    def __str__(self):
        return f"{self.prenom} {self.nom}"


class Invite(models.Model):
    person = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name='invite')
    token = models.CharField(max_length=64, unique=True, null=True, blank=True)
    email = models.EmailField()
    sent = models.BooleanField()
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='invites')
    used = models.BooleanField(default=False)
    qr_code = models.ImageField(upload_to='qrcodes/', null=True, blank=True)
    confirmed = models.BooleanField(default=False)
    def is_expired(self):
        today = timezone.now().date()  # convert to date
        return self.event.expiration_date < today 

    def __str__(self):
        return f"Invite for {self.email} to {self.event}"

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = self.generate_unique_token()
        super().save(*args, **kwargs)

    def generate_unique_token(self):
        while True:
            token = secrets.token_urlsafe(32)
            if not Invite.objects.filter(token=token).exists():
                return token
            
    def delete(self, *args, **kwargs):
        if self.qr_code and os.path.isfile(self.qr_code.path):
            os.remove(self.qr_code.path)
        
        if self.person:
            self.person.delete()

        super().delete(*args, **kwargs)



