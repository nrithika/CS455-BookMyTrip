import smtplib
from email.message import EmailMessage
from typing import Optional

from .config import settings


def send_email(subject: str, to_email: str, body: str) -> None:
    if not settings.smtp_host or not settings.smtp_port or not settings.smtp_from:
        # In dev, just print to console if SMTP not configured
        print(f"[DEV EMAIL] To: {to_email}\nSubject: {subject}\n\n{body}")
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg.set_content(body)

    try:
        print(f"[SMTP] Sending via {settings.smtp_host}:{settings.smtp_port} from {settings.smtp_from} to {to_email}")
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        print("[SMTP] Sent OK")
    except Exception as exc:
        print(f"[SMTP] Send failed: {exc}")
        raise

