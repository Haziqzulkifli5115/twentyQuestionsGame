import smtplib
import ssl
from email.message import EmailMessage

from . import settings


class MailProblem(Exception):
    pass


def _send(config, to, subject, body):
    if config is None:
        raise MailProblem("Email is not set up. Add an email and app password in Settings.")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config["sender"]
    message["To"] = to
    message.set_content(body)
    context = ssl.create_default_context()
    try:
        if config["port"] == 465:
            with smtplib.SMTP_SSL(config["host"], config["port"], timeout=20, context=context) as smtp:
                smtp.login(config["user"], config["password"])
                smtp.send_message(message)
        else:
            with smtplib.SMTP(config["host"], config["port"], timeout=20) as smtp:
                smtp.starttls(context=context)
                smtp.login(config["user"], config["password"])
                smtp.send_message(message)
    except smtplib.SMTPAuthenticationError as error:
        raise MailProblem(
            "The mail server refused the address or app password. Use an app password, not your normal email password."
        ) from error
    except (smtplib.SMTPException, OSError) as error:
        raise MailProblem(f"Could not send the email ({error.__class__.__name__}). Check the email settings.") from error


def send_reset(email, link):
    _send(
        settings.smtp_config(),
        email,
        f"Reset your {settings.APP_TITLE} password",
        f"Someone asked to reset the password for your {settings.APP_TITLE} account.\n\n"
        f"Open this link within 30 minutes to choose a new password:\n{link}\n\n"
        "If this was not you, you can ignore this email.",
    )


def send_test(config):
    _send(
        config,
        config["user"] if config else "",
        f"{settings.APP_TITLE}: test email",
        f"This is a test from {settings.APP_TITLE}. Password reset emails will arrive like this one.",
    )
