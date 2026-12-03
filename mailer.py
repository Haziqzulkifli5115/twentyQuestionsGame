import smtplib
from email.message import EmailMessage

import settings


def send_reset(email, link):
    host = settings.setting("SMTP_HOST", "")
    if not host:
        print(f"\n[password reset for {email}] {link}\n", flush=True)
        return
    message = EmailMessage()
    message["Subject"] = "Reset your Twenty Questions password"
    message["From"] = settings.setting("SMTP_FROM", settings.setting("SMTP_USER", "no-reply@localhost"))
    message["To"] = email
    message.set_content(
        "Someone asked to reset the password for your Twenty Questions account.\n\n"
        f"Open this link within 30 minutes to choose a new password:\n{link}\n\n"
        "If this was not you, you can ignore this email."
    )
    with smtplib.SMTP(host, int(settings.setting("SMTP_PORT", "587")), timeout=15) as smtp:
        smtp.starttls()
        user = settings.setting("SMTP_USER", "")
        if user:
            smtp.login(user, settings.setting("SMTP_PASSWORD", ""))
        smtp.send_message(message)
