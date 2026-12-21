import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlencode

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import get_settings

LOG = logging.getLogger(__name__)
TEMPLATES = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "templates"),
    autoescape=select_autoescape(("html",)),
)


def action_url(token: str, purpose: str) -> str:
    settings = get_settings()
    return (
        settings.public_base_url.rstrip("/")
        + "/api/v1/auth/email-action?"
        + urlencode({"action": purpose, "token": token})
    )


COPY = {
    "verify": ("Activez votre compte", "Confirmer mon adresse", "Confirmez votre inscription."),
    "reset": (
        "Réinitialisez votre mot de passe",
        "Nouveau mot de passe",
        "Choisissez un nouveau mot de passe.",
    ),
    "change_email": (
        "Confirmez votre nouvelle adresse",
        "Confirmer mon adresse",
        "Validez cette nouvelle adresse.",
    ),
}


def send_action(recipient: str, purpose: str, token: str) -> None:
    settings = get_settings()
    title, button, description = COPY[purpose]
    link = action_url(token, purpose)
    message = EmailMessage()
    message["Subject"] = f"Rang Arena — {title}"
    message["From"] = settings.mail_from
    message["To"] = recipient
    message.set_content(
        f"{description}\n\n{link}\n\n"
        "Ignorez ce message si vous n'êtes pas à l'origine de la demande."
    )
    message.add_alternative(
        TEMPLATES.get_template("mail.html").render(
            title=title, description=description, button=button, link=link
        ),
        subtype="html",
    )
    try:
        cls = smtplib.SMTP_SSL if settings.smtp_mode == "ssl" else smtplib.SMTP
        kwargs = {"context": ssl.create_default_context()} if settings.smtp_mode == "ssl" else {}
        with cls(settings.smtp_host, settings.smtp_port, timeout=8, **kwargs) as smtp:
            if settings.smtp_mode == "starttls":
                smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        # The token is already committed. Users can request a new email.
        # Avoid recording email addresses, credentials or message contents.
        LOG.warning("SMTP delivery failed for %s", purpose)
