from django.conf import settings
from django.core.mail import send_mail

def send_verification_email(user, token):
    verification_url = (
        f"http://localhost:3000/verify-email?token={token}"
    )

    subject = "Verify your Sports Catalogue account"

    message = (
        f"Hello,\n\n"
        f"Thank you for registering with Sports Catalogue.\n\n"
        f"Please verify your email using this link:\n"
        f"{verification_url}\n\n"
        f"This link expires in 24 hours.\n\n"
        f"If you did not create this account, please ignore this email."
    )

    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )



