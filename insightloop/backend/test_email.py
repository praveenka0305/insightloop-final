"""Checks your email settings in backend/.env by sending ONE test email to yourself.
Run inside the backend folder (venv active):   python test_email.py
"""
import os
import smtplib
import sys
from email.message import EmailMessage

import auth  # loads backend/.env

host = os.getenv("SMTP_HOST")
user = os.getenv("SMTP_USER")
pw = (os.getenv("SMTP_PASS") or "").replace(" ", "")

if not host or not user or not pw or "16-letter" in pw.lower() or "paste" in pw.lower():
    print("X  Not ready. Open backend\\.env and fill SMTP_USER and SMTP_PASS (see the steps), then save the file.")
    sys.exit(1)

print(f"Sending a test email from {user} to {user} using {host} ...")
try:
    msg = EmailMessage()
    msg["From"] = os.getenv("SMTP_FROM") or user
    msg["To"] = user
    msg["Subject"] = "InsightLoop test email"
    msg.set_content("Success! InsightLoop can send verification codes to your email.")
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as s:
        s.starttls()
        s.login(user, pw)
        s.send_message(msg)
    print("OK  Email sent. Check your inbox (and the Spam folder).")
except smtplib.SMTPAuthenticationError:
    print("X  Gmail refused the login. Use the 16-letter APP PASSWORD (not your normal Gmail password)")
    print("   and make sure 2-Step Verification is ON in your Google account.")
except Exception as e:
    print("X  Could not send:", repr(e))
    print("   Check your internet connection, SMTP_HOST and SMTP_PORT in .env.")
