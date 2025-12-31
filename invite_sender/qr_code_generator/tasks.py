from celery import shared_task
import pandas as pd
import os
from django.conf import settings
from .models import Person, Invite
import qrcode
from PIL import Image, ImageDraw, ImageFilter
from django.core.files.base import ContentFile
from celery import shared_task
from django.core.mail import EmailMessage
from django.conf import settings
from email.mime.image import MIMEImage
from .models import Invite

@shared_task
def process_uploaded_file(file_path, event_id):
    import django
    django.setup()
    from django.apps import apps
    from django.conf import settings
    from django.core.files.base import ContentFile
    import os
    import pandas as pd
    import qrcode
    from PIL import Image, ImageDraw, ImageFilter

    # Get models dynamically
    Event = apps.get_model('qr_code_generator', 'Event')
    Person = apps.get_model('qr_code_generator', 'Person')
    Invite = apps.get_model('qr_code_generator', 'Invite')

    event = Event.objects.get(id=event_id)

    # Detect file type
    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path).fillna("")
    else:
        df = pd.read_excel(file_path).fillna("")

    qr_output_dir = os.path.join(settings.MEDIA_ROOT, "qrcodes")
    os.makedirs(qr_output_dir, exist_ok=True)

    for _, row in df.iterrows():
        identifiant = str(row.get("id_etudiant", "")).strip()
        matricule = str(row.get("MatriculeEtudiant", "")).strip()
        nom = str(row.get("Nom", "")).strip()
        prenom = str(row.get("Prenom", "")).strip()
        email = str(row.get("MailGEM", "")).strip()
        actif = str(row.get("Actif", "")).strip().lower()
        groupe = str(row.get("GROUPE", "")).strip()
        annee = str(row.get("ANNÉE", "")).strip()

        # Skip invalid or inactive entries
        if not identifiant or not email or actif not in ["oui", "yes", "true", "1"]:
            continue

        # Create or update the Person
        person, _ = Person.objects.update_or_create(
            identifiant=identifiant,
            defaults={
                "nom": nom,
                "prenom": prenom,
                "matriculeEtudiant": matricule,
                "groupe": groupe,
                "academic_year": annee,
            },
        )

        # Avoid duplicate invites
        if Invite.objects.filter(email=email, event=event).exists():
            continue

        # Create Invite
        invite = Invite.objects.create(
            email=email,
            event=event,
            sent=False,
            person=person,
        )

        # ---- QR CODE GENERATION ----
        qr_url = f"https://www.wize-ailien.com/qr_code/get_invitation/{invite.token}"
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4
        )
        qr.add_data(qr_url)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="#4adfda", back_color="white").convert("RGBA")

        # Transparent background
        new_data = [
            (255, 255, 255, 0) if r > 240 and g > 240 and b > 240 else (r, g, b, a)
            for r, g, b, a in qr_img.getdata()
        ]
        qr_img.putdata(new_data)

        # Background image
        background = Image.open("FINGER INVITATION.png").convert("RGBA")
        qr_size = int(min(background.size) * 0.44)
        qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.LANCZOS)

        # Add glow
        glow = qr_img.copy()
        glow_data = [(r, g, b, 100) if a > 0 else (r, g, b, a) for r, g, b, a in glow.getdata()]
        glow.putdata(glow_data)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=8))

        # Background rectangle
        margin = 5
        rect_width = qr_img.width - 2 * margin
        rect_height = qr_img.height - 2 * margin
        black_bg = Image.new("RGBA", (rect_width, rect_height), (0, 0, 0, 220))
        draw = ImageDraw.Draw(black_bg)
        draw.rectangle([0, 0, rect_width - 1, rect_height - 1], outline="#61dad5", width=5)

        bg_width, bg_height = background.size
        position_qr = ((bg_width - qr_img.width) // 2, (bg_height - qr_img.height) // 2 + 100)
        position_black = (position_qr[0] + margin, position_qr[1] + margin)

        background.paste(black_bg, position_black, black_bg)
        background.paste(glow, position_qr, glow)
        background.paste(qr_img, position_qr, qr_img)

        # Save final QR to media folder
        img_io = ContentFile(b'')
        qr_filename = f"invite_{invite.token}.png"
        background.save(img_io, format="PNG")
        invite.qr_code.save(qr_filename, img_io)
        invite.save()

    # Clean up
    os.remove(file_path)


@shared_task
def send_invite_email(invite_id):
    try:
        invite = Invite.objects.get(id=invite_id)

        if invite.used:
            invite.used = False
            invite.save()

        if invite.is_expired() or not invite.qr_code:
            return f"Invite {invite.email} cannot be sent (expired or no QR code)"

        if invite.confirmed != True :
            html_body = f"""
            <html>
            <body style="margin:0; padding:0; background-color:#f5f7fa; font-family:Arial,sans-serif; color:#333;">

                <!-- Wrapper table -->
                <table width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#f5f7fa; padding:20px 0;">
                    <tr>
                        <td align="center">

                            <!-- Main content table -->
                            <table width="600" cellpadding="0" cellspacing="0" border="0" style="background-color:#ffffff; border-radius:8px; box-shadow:0 0 10px rgba(0,0,0,0.1); overflow:hidden;">
                                
                                <!-- Banner Image -->
                                <tr>
                                    <td>
                                        <img src="cid:banner_image" alt="SESAME Banner" width="600" style="display:block; border-radius:8px 8px 0 0;">
                                    </td>
                                </tr>

                                <!-- Content -->
                                <tr>
                                    <td style="padding:20px;">
                                        <p>Chers diplômés,</p>

                                        <p>
                                            C’est avec une immense fierté que l’Université SESAME a le plaisir de vous convier à la <strong>Cérémonie de Remise des Diplômes de la promotion 2024–2025</strong>, un moment tant attendu qui vient couronner vos années d’efforts, de persévérance et de réussite.
                                        </p>

                                        <p>
                                            <strong>Date :</strong> Samedi 08 novembre 2025<br>
                                            <strong>Lieu :</strong> UTICA Rue Ferjani Belhaj Ammar n°4 Cité Elkhadhra<br>
                                            <strong>Horaire :</strong> à partir de 15h30
                                        </p>

                                        <p>
                                            Cet événement exceptionnel marque l’aboutissement de votre parcours académique, le fruit de votre engagement et de votre détermination tout au long de ces années d’études.
                                            Il s’agira d’un moment unique, empreint d’émotion, de reconnaissance et de partage.
                                        </p>

                                        <p>
                                            Veuillez confirmer votre présence en acceptant cette invitation :
                                        </p>

                                        <!-- Confirmation Button -->
                                        <p style="text-align:center; margin:20px 0;">
                                            <a href="https://www.wize-ailien.com/qr_code/get_invitation/{invite.token}" style="display:inline-block; background-color:#39c1bb; color:white; padding:12px 24px; text-decoration:none; border-radius:6px; font-weight:bold;">
                                                Confirmer votre présence
                                            </a>
                                        </p>

                                        <p>
                                            Une fois votre présence confirmée, vous recevrez ensuite un QR code qui vous permettra d’accéder à la cérémonie. Merci de le présenter à l’entrée lors de votre arrivée.
                                        </p>

                                        <p>
                                            <strong>NB :</strong> chaque invité peut être accompagné de deux personnes.
                                        </p>

                                        <p>
                                            Nous avons hâte de vous accueillir et de célébrer avec vous cette étape marquante de votre parcours.
                                            Votre réussite fait la fierté de toute la communauté SESAME !
                                        </p>

                                        <p>Avec toutes nos félicitations,<br><strong>Université SESAME</strong></p>
                                    </td>
                                </tr>

                                <!-- Footer -->
                                <tr>
                                    <td style="padding:15px; font-size:12px; text-align:center; color:#888;">
                                        Université SESAME, Technopole Elghazela, Ariana, Tunis 2088, Tunisia<br>
                                        <a href="#">Se désabonner</a> | <a href="#">Gérer les préférences</a>
                                    </td>
                                </tr>

                            </table>
                            <!-- End main content table -->

                        </td>
                    </tr>
                </table>
                <!-- End wrapper table -->

            </body>
            </html>
            """
            email = EmailMessage(
                subject="Invitation à la Cérémonie de Remise des Diplômes",
                body=html_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[invite.email],
            )
            email.content_subtype = "html"

            # Attach banner image
            with open("banner.jpg", "rb") as img:
                mime_img = MIMEImage(img.read())
                mime_img.add_header('Content-ID', '<banner_image>')
                mime_img.add_header('Content-Disposition', 'inline', filename='banner.png')
                email.attach(mime_img)
        else :
            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; color: #333; background-color: #f5f7fa; margin:0; padding:0;">
            <div style="max-width: 600px; margin: 20px auto; background-color: #ffffff; border-radius: 8px; overflow: hidden; box-shadow: 0 0 10px rgba(0,0,0,0.1);">

                <!-- Banner Image -->
                <img src="cid:banner_image" alt="SESAME Banner" style="width:100%; display:block;">

                <!-- Content -->
                <div style="padding: 25px; text-align:center;">
                    <p>Félicitations ! 🎉</p>
                    <p>Voici votre <strong>QR code personnel</strong> pour accéder à la 
                    <strong>Cérémonie de Remise des Diplômes 2024–2025</strong> :</p>
                    
                    <!-- QR Code -->
                    <div style="background-color:#f5f7fa; display:inline-block;">
                        <img src="cid:qr_code_image" alt="Invitation QR Code" style="width:350px; height:auto; margin:20px 0;">
                    </div>                        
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

            # Attach banner image
            with open("banner.jpg", "rb") as img:
                mime_img = MIMEImage(img.read())
                mime_img.add_header('Content-ID', '<banner_image>')
                mime_img.add_header('Content-Disposition', 'inline', filename='banner.jpg')
                email.attach(mime_img)

            # Attach QR code from Invite model
            if invite.qr_code and os.path.isfile(invite.qr_code.path):
                ext = os.path.splitext(invite.qr_code.name)[1][1:]  # png/jpg
                with open(invite.qr_code.path, "rb") as qr_img:
                    mime_qr = MIMEImage(qr_img.read(), _subtype=ext)
                    mime_qr.add_header('Content-ID', '<qr_code_image>')  # must match HTML cid
                    mime_qr.add_header('Content-Disposition', 'inline', filename=os.path.basename(invite.qr_code.name))
                    email.attach(mime_qr)

        email.send(fail_silently=False)

        invite.sent = True
        invite.save()
        return f"Invite sent to {invite.email} from {settings.DEFAULT_FROM_EMAIL}"

    except Invite.DoesNotExist:
        return f"Invite ID {invite_id} does not exist"