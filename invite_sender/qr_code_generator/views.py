import os
import re
import copy
import secrets
import base64
from io import BytesIO

import pandas as pd
from PIL import Image, ImageStat,ImageFilter,ImageDraw
from openpyxl import load_workbook
from colorthief import ColorThief
import qrcode
from django.core.files.base import ContentFile
from django.core.mail import EmailMessage
from email.mime.image import MIMEImage

from django.db.models import Q
from django.http import HttpResponse
import csv

from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from django.core.mail import EmailMessage
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings
from django.utils.crypto import get_random_string
from django.urls import reverse, reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.contrib import messages

from .forms import UploadFileForm, PersonForm, EventForm
from .models import Invite, Person, Event

from django.core.files.storage import default_storage
from django.contrib import messages
from .tasks import process_uploaded_file ,send_invite_email

EMAIL_REGEX = re.compile(r"[^@]+@[^@]+\.[^@]+")


# List all events
class EventListView(LoginRequiredMixin, ListView):
    model = Event
    template_name = 'event/event_list.html'
    context_object_name = 'events'
    ordering = ['-expiration_date']
    login_url = '/login/'  

# Create new event
class EventCreateView(LoginRequiredMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = 'event/event_form.html'
    success_url = reverse_lazy('event-list')
    login_url = '/login/'

# Update existing event
class EventUpdateView(LoginRequiredMixin, UpdateView):
    model = Event
    form_class = EventForm
    template_name = 'event/event_form.html'
    success_url = reverse_lazy('event-list')
    login_url = '/login/'

# Delete event
class EventDeleteView(LoginRequiredMixin, DeleteView):
    model = Event
    template_name = 'event/event_confirm_delete.html'
    success_url = reverse_lazy('event-list')
    login_url = '/login/'

def upload_file_version_2(request):
    return render(request, 'fixing.html')


from django.shortcuts import redirect, render
from .forms import UploadFileForm
from .tasks import process_uploaded_file
import tempfile

@login_required
def upload_file(request):
    if request.method == "POST":
        form = UploadFileForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES["file"]
            event = form.cleaned_data["event"]

            # Save to temp file and pass path to Celery
            with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                for chunk in uploaded_file.chunks():
                    tmp.write(chunk)
                tmp_path = tmp.name

            # Enqueue Celery task
            process_uploaded_file.delay(tmp_path, event.id)

            # Immediately return HTTP
            return redirect(f"/invites/?event={event.id}")
    else:
        form = UploadFileForm()

    return render(request, "upload_file.html", {"form": form})

'''
@login_required
def upload_file(request):
    """
    Upload Excel file of students, create Person entries, invitations, and QR codes.
    """
    if request.method == "POST":
        form = UploadFileForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES["file"]
            event = form.cleaned_data["event"]

            try:
                df = pd.read_excel(uploaded_file)
                df = df.fillna("")

                qr_output_dir = os.path.join(settings.MEDIA_ROOT, "qrcodes")
                os.makedirs(qr_output_dir, exist_ok=True)

                for _, row in df.iterrows():
                    identifiant = str(row.get("id_etudiant", "")).strip()
                    nom = str(row.get("Nom", "")).strip()
                    prenom = str(row.get("Prenom", "")).strip()
                    email = str(row.get("MailGEM", "")).strip()

                    if not identifiant or not email:
                        continue

                    # 1️⃣ Create Person if not exists
                    person, created = Person.objects.get_or_create(
                        identifiant=identifiant,
                        defaults={"nom": nom, "prenom": prenom}
                    )

                    # 2️⃣ Skip if invite already exists
                    existing_invite = Invite.objects.filter(email=email, event=event).first()
                    if existing_invite:
                        continue

                    # 3️⃣ Create Invite
                    invite = Invite.objects.create(email=email, event=event, sent=False, person=person)

                    # 4️⃣ Generate QR URL
                    qr_url = f"http://localhost:8000/get_invitation/{invite.token}"

                    # ---------------- QR CODE GENERATION ----------------
                    qr = qrcode.QRCode(
                        version=1,
                        error_correction=qrcode.constants.ERROR_CORRECT_H,
                        box_size=10,
                        border=4
                    )
                    qr.add_data(qr_url)
                    qr.make(fit=True)
                    qr_img = qr.make_image(fill_color="#4adfda", back_color="white").convert("RGBA")

                    # Make white/near-white pixels transparent
                    new_data = [(255,255,255,0) if r>240 and g>240 and b>240 else (r,g,b,a) for r,g,b,a in qr_img.getdata()]
                    qr_img.putdata(new_data)

                    # Load background and resize QR
                    background = Image.open("FINGER INVITATION.png").convert("RGBA")
                    qr_size = int(min(background.size) * 0.44)
                    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.LANCZOS)

                    # Glow effect
                    glow = qr_img.copy()
                    glow_data = [(r,g,b,100) if a>0 else (r,g,b,a) for r,g,b,a in glow.getdata()]
                    glow.putdata(glow_data)
                    glow = glow.filter(ImageFilter.GaussianBlur(radius=8))

                    # Semi-transparent rectangle
                    margin = 5
                    rect_width = qr_img.width - 2*margin
                    rect_height = qr_img.height - 2*margin
                    black_bg = Image.new("RGBA", (rect_width, rect_height), (0,0,0,220))
                    draw = ImageDraw.Draw(black_bg)
                    draw.rectangle([0,0,rect_width-1,rect_height-1], outline="#61dad5", width=5)

                    # Paste layers
                    bg_width, bg_height = background.size
                    position_qr = ((bg_width - qr_img.width)//2, (bg_height - qr_img.height)//2 + 100)
                    position_black = (position_qr[0]+margin, position_qr[1]+margin)

                    background.paste(black_bg, position_black, black_bg)
                    background.paste(glow, position_qr, glow)
                    background.paste(qr_img, position_qr, qr_img)

                    # Save QR overlay to Invite.qr_code
                    img_io = ContentFile(b'')
                    qr_filename = f"invite_{invite.token}.png"
                    background.save(img_io, format="PNG")
                    invite.qr_code.save(qr_filename, img_io)
                    invite.save()

            except Exception as e:
                print("Error processing file:", e)

            return redirect(f"/invites/?event={event.id}")

    else:
        form = UploadFileForm()

    return render(request, "upload_file.html", {"form": form})'''
''''
@login_required
def upload_file(request):
    """
    Upload Excel file of guests, create invitations, generate QR codes,
    then redirect to /invites/ filtered by the selected event.
    """
    if request.method == "POST":
        form = UploadFileForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES["file"]
            event = form.cleaned_data["event"] 

            try:
                df = pd.read_excel(uploaded_file)
                wb = load_workbook(uploaded_file)
                ws = wb.active

                table_data = df.fillna("").to_dict(orient="records")
                images_map = {idx: {"b64": None, "color": (0, 0, 0)} for idx in range(len(table_data))}

                for img in ws._images:
                    try:
                        row_idx = img.anchor._from.row - 1
                        if row_idx < 0 or row_idx >= len(table_data):
                            continue
                        pil_img = Image.open(BytesIO(img._data())).convert("RGBA")
                        buffer = BytesIO()
                        pil_img.save(buffer, format="PNG")
                        img_b64 = base64.b64encode(buffer.getvalue()).decode()
                        buffer.seek(0)
                        color_thief = ColorThief(buffer)
                        dominant_color = color_thief.get_color(quality=1)
                        images_map[row_idx] = {"b64": img_b64, "color": dominant_color}
                    except Exception as e:
                        print("Error processing image:", e)

                qr_output_dir = os.path.join(settings.MEDIA_ROOT, "qrcodes")
                os.makedirs(qr_output_dir, exist_ok=True)

                for idx, row in enumerate(table_data):
                    email = row.get("email", "").strip()
                    if not email:
                        continue

                    existing_invite = Invite.objects.filter(email=email, event=event).first()
                    if existing_invite:
                        continue  

                    invite = Invite.objects.create(
                        email=email,
                        event=event,
                        sent=False
                    )

                    logo_image = None
                    fill_color = (0, 0, 0)
                    logo_data = images_map[idx]
                    if logo_data["b64"]:
                        logo_image = Image.open(BytesIO(base64.b64decode(logo_data["b64"]))).convert("RGBA")
                    fill_color = tuple(logo_data["color"])

                    qr_url = f"http://localhost:8000/get_invitation/{invite.token}"
                    qr = qrcode.QRCode(
                        version=1,
                        error_correction=qrcode.constants.ERROR_CORRECT_H,
                        box_size=10,
                        border=4
                    )
                    qr.add_data(qr_url)
                    qr.make(fit=True)
                    qr_img = qr.make_image(fill_color=fill_color, back_color="white").convert("RGBA")

                    if logo_image:
                        logo_size = qr_img.size[0] // 4
                        logo_image.thumbnail((logo_size, logo_size), Image.LANCZOS)
                        pos = ((qr_img.size[0] - logo_image.size[0]) // 2,
                               (qr_img.size[1] - logo_image.size[1]) // 2)
                        mask = logo_image.split()[3] if logo_image.mode == "RGBA" else None
                        qr_img.paste(logo_image, pos, mask=mask)

                    qr_filename = f"qr_{invite.id}_{event.event_name.replace(' ', '_')}.png"
                    qr_path = os.path.join(qr_output_dir, qr_filename)
                    qr_img.save(qr_path)

                    invite.qr_code.name = f"qrcodes/{qr_filename}"
                    invite.save()

            except Exception as e:
                print("Error reading file:", e)

            return redirect(f"/invites/?event={event.id}")

    else:
        form = UploadFileForm()

    return render(request, "upload_file.html", {"form": form})
'''

@login_required
def invite_list(request):
    selected_event_id = request.GET.get('event')
    status_filter = request.GET.get('status')
    used_filter = request.GET.get('used')
    confirmed_filter = request.GET.get('confirmed')
    search_query = request.GET.get('search', '').strip()

    events = Event.objects.order_by('-expiration_date')
    invites = Invite.objects.all()

    # Filters
    if selected_event_id:
        try:
            invites = invites.filter(event_id=int(selected_event_id))
        except ValueError:
            pass

    if status_filter == 'sent':
        invites = invites.filter(sent=True)
    elif status_filter == 'not_sent':
        invites = invites.filter(sent=False)

    if used_filter == 'yes':
        invites = invites.filter(used=True)
    elif used_filter == 'no':
        invites = invites.filter(used=False)

    if confirmed_filter == 'yes':
        invites = invites.filter(confirmed=True)
    elif confirmed_filter == 'no':
        invites = invites.filter(confirmed=False)

    if search_query:
        invites = invites.filter(
            Q(email__icontains=search_query) |
            Q(person__nom__icontains=search_query) |
            Q(person__prenom__icontains=search_query)
        )

    invites = invites.order_by('event__expiration_date', 'email')

    # Handle CSV export
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="invites.csv"'
        writer = csv.writer(response)
        # Header
        writer.writerow([
            "Email", "Event", "Status", "Last Name", "First Name",
            "Identifier", "Matricule", "Group", "Year", "Used", "Confirmed"
        ])
        for invite in invites:
            writer.writerow([
                invite.email,
                invite.event.event_name if invite.event else '',
                'Sent' if invite.sent else 'Not Sent',
                invite.person.nom if invite.person else '',
                invite.person.prenom if invite.person else '',
                invite.person.identifiant if invite.person else '',
                invite.person.matriculeEtudiant if invite.person else '',
                invite.person.groupe if invite.person else '',
                invite.person.academic_year if invite.person else '',
                'Yes' if invite.used else 'No',
                'Yes' if invite.confirmed else 'No'
            ])
        return response

    context = {
        "events": events,
        "invites": invites,
        "selected_event_id": int(selected_event_id) if selected_event_id and selected_event_id.isdigit() else None,
        "search_query": search_query,
        "invites_count": invites.count(),  # Add count here
    }

    return render(request, "invite/invite_list.html", context)

@login_required
def delete_selected_invites(request):
    if request.method == "POST":
        selected_ids = request.POST.getlist("selected_invites")
        if selected_ids:
            for invite in Invite.objects.filter(id__in=selected_ids):
                invite.delete()  
    event_id = request.GET.get('event')
    redirect_url = reverse('invite-list')
    if event_id:
        redirect_url += f'?event={event_id}'
    return redirect(redirect_url)




@login_required
@require_POST
def resend_selected_invites(request):
    selected_invites = request.POST.getlist("selected_invites")

    if not selected_invites:
        messages.warning(request, "No invites selected.")
        return redirect(reverse("invite-list"))

    for invite_id in selected_invites:
        send_invite_email.delay(invite_id)  # Queue Celery task

    messages.success(request, f"{len(selected_invites)} invite(s) queued for sending.")
    return redirect(reverse("invite-list"))
def get_invitation(request, key):
    invite = get_object_or_404(Invite, token=key)

    # 1️⃣ Already used
    if invite.used:
        return render(request, 'mark_entered.html', {
            'person': invite.person,
            'invite': invite
        })

    # 2️⃣ Already linked & confirmed
    if invite.person is not None and invite.confirmed:
        event = invite.event 
        return render(request, 'information.html', {
            'person': invite.person,
            'invite': invite,
            'event': event
        })

    # 3️⃣ Expired
    if invite.is_expired():
        return render(request, 'error.html', {
            'message': 'This invitation link is no longer valid. Please contact us to send you a new invitation.'
        })

    # 4️⃣ GET request → pre-fill form if person exists
    if request.method == "GET":
        if invite.person:
            # Pre-fill form with existing person data
            personForm = PersonForm(initial={
                'identifiant': invite.person.identifiant,
                'nom': invite.person.nom,
                'prenom': invite.person.prenom
            })
        else:
            personForm = PersonForm()

        return render(request, 'get_invitation.html', {
            'invite': invite,
            'personForm': personForm
        })

    # 5️⃣ POST request → process form
    elif request.method == "POST":
        personForm = PersonForm(request.POST)  # Bound form, retains data

        if personForm.is_valid():
            identifiant = personForm.cleaned_data['identifiant']
            try:
                person = Person.objects.get(identifiant=identifiant)

                # Optional: name match check
                if (person.nom != personForm.cleaned_data['nom'] or
                    person.prenom != personForm.cleaned_data['prenom']):
                    return render(request, 'get_invitation.html', {
                        'invite': invite,
                        'personForm': personForm,
                        'error_message': "Provided name does not match our records."
                    })

                # Link invite & mark confirmed
                invite.person = person
                invite.confirmed = True
                invite.save()

                # Mark other invites as confirmed
                Invite.objects.filter(person=person, event=invite.event).exclude(id=invite.id).update(confirmed=True)

                # Prepare HTML email
                html_body = f"""
                <html>
                <body style="font-family: Arial, sans-serif; color: #333; background-color: #f5f7fa; margin:0; padding:0;">
                <div style="max-width: 600px; margin: 20px auto; background-color: #ffffff; border-radius: 8px; overflow: hidden; box-shadow: 0 0 10px rgba(0,0,0,0.1);">


                    <!-- Content -->
                    <div style="padding: 25px; text-align:center;">
                        <p>Félicitations ! 🎉</p>
                        <p>Voici votre <strong>QR code personnel</strong> pour accéder à la 
                        <strong>Cérémonie de Remise des Diplômes 2024–2025</strong> :</p>
                        
                        <!-- QR Code -->
                        <img src="cid:qr_code_image" alt="Invitation QR Code" style="width:350px; height:auto; margin: 20px 0;">
                            
                        <p>Présentez ce QR code à l'entrée le jour de l'événement.</p>
                        <p>Nous avons hâte de vous accueillir !<br><strong>L’Équipe SESAME</strong></p>
                    </div>

                    <!-- Footer -->
                    <div style="padding: 20px; font-size: 12px; text-align: center; color: #888;">
                        Université SESAME, Tunis<br>
                        <a href="#">Se désabonner</a> | <a href="#">Gérer les préférences</a>
                    </div>

                </div>
                </body>
                </html>
                """

                # Create EmailMessage
                email = EmailMessage(
                    subject="QR de la Cérémonie",
                    body=html_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[invite.email],
                )
                email.content_subtype = "html"



                # Attach QR code from Invite model
                if invite.qr_code and os.path.isfile(invite.qr_code.path):
                    ext = os.path.splitext(invite.qr_code.name)[1][1:]  # png/jpg
                    with open(invite.qr_code.path, "rb") as qr_img:
                        mime_qr = MIMEImage(qr_img.read(), _subtype=ext)
                        mime_qr.add_header('Content-ID', '<qr_code_image>')  # must match HTML cid
                        mime_qr.add_header('Content-Disposition', 'inline', filename=os.path.basename(invite.qr_code.name))
                        email.attach(mime_qr)

                # Send email
                email.send(fail_silently=False)

                return render(request, 'thank.html', {
                    'person': person,
                    'invite': invite
                })

            except Person.DoesNotExist:
                return render(request, 'get_invitation.html', {
                    'invite': invite,
                    'personForm': personForm,
                    'error_message': "Identifiant not found. Please check your information."
                })

        # Invalid form → send filled form back
        return render(request, 'get_invitation.html', {
            'invite': invite,
            'personForm': personForm
        })

@login_required
def mark_as_entered(request, invite_id):
    invite = get_object_or_404(Invite, id=invite_id)
    if request.method == "POST":
        invite.used = 'used' in request.POST or request.POST.get('used') == '1'
        invite.save()
    return render(request, 'mark_entered.html', {
        'person':invite.person,
        'invite':invite
    })