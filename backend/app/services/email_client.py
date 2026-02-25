import smtplib
import imaplib
import email
from email.header import decode_header
from email.message import EmailMessage
import logging
import time

from app.config import settings

logger = logging.getLogger(__name__)

def get_imap_connection():
    """Establish and return an IMAP connection."""
    if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
        logger.warning("EMAIL_ADDRESS or EMAIL_PASSWORD not set in environment.")
        return None
    try:
        mail = imaplib.IMAP4_SSL(settings.IMAP_SERVER)
        mail.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
        return mail
    except Exception as e:
        logger.error(f"Failed to connect to IMAP server {settings.IMAP_SERVER}: {e}")
        return None

def fetch_unread_emails():
    """
    Connects to the inbox, fetches unread emails, and marks them as read.
    Returns a list of dictionaries containing the sender, subject, and body.
    """
    mail = get_imap_connection()
    if not mail:
        return []

    emails_fetched = []
    try:
        mail.select("inbox")
        status, messages = mail.search(None, "UNSEEN")
        
        if status != "OK" or not messages[0]:
            return emails_fetched

        email_ids = messages[0].split()
        for idx in email_ids:
            # fetch the email body (RFC822) for the given ID
            res, msg_data = mail.fetch(idx, "(RFC822)")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    # parse a bytes email into a message object
                    msg = email.message_from_bytes(response_part[1])
                    
                    # decode the email subject
                    subject_header, encoding = decode_header(msg["Subject"])[0]
                    if isinstance(subject_header, bytes):
                        subject = subject_header.decode(encoding if encoding else "utf-8", errors="replace")
                    else:
                        subject = subject_header

                    # decode the email sender
                    sender_header, encoding = decode_header(msg.get("From"))[0]
                    if isinstance(sender_header, bytes):
                        sender = sender_header.decode(encoding if encoding else "utf-8", errors="replace")
                    else:
                        sender = sender_header

                    # extract the body
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            content_type = part.get_content_type()
                            content_disposition = str(part.get("Content-Disposition"))
                            
                            if content_type == "text/plain" and "attachment" not in content_disposition:
                                body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                                break
                    else:
                        body = msg.get_payload(decode=True).decode("utf-8", errors="replace")
                        
                    emails_fetched.append({
                        "id": idx.decode(),
                        "sender": sender,
                        "subject": subject,
                        "body": body
                    })
                    
            # Mark the email as read (SEEN)
            mail.store(idx, '+FLAGS', '\\Seen')

    except Exception as e:
        logger.error(f"Error fetching emails: {e}")
    finally:
        try:
            mail.close()
            mail.logout()
        except:
            pass

    return emails_fetched


def fetch_inbox_emails(limit: int = 50):
    """
    Fetch recent emails from the inbox WITHOUT marking them as read.
    Uses BODY.PEEK to avoid changing the \\Seen flag.
    Returns a list of dicts: {id, sender, subject, body, date, is_read}.
    """
    mail = get_imap_connection()
    if not mail:
        return []

    emails_fetched = []
    try:
        mail.select("inbox", readonly=True)
        # Search ALL emails (not just UNSEEN)
        status, messages = mail.search(None, "ALL")

        if status != "OK" or not messages[0]:
            return emails_fetched

        email_ids = messages[0].split()
        # Take the most recent `limit` emails (last N ids)
        recent_ids = email_ids[-limit:] if len(email_ids) > limit else email_ids
        recent_ids = list(reversed(recent_ids))  # newest first

        for idx in recent_ids:
            try:
                # BODY.PEEK avoids setting the \Seen flag
                res, msg_data = mail.fetch(idx, "(BODY.PEEK[] FLAGS)")
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        raw_email = response_part[1]
                        msg = email.message_from_bytes(raw_email)

                        # Check flags for read status
                        flags_str = response_part[0].decode() if isinstance(response_part[0], bytes) else str(response_part[0])
                        is_read = "\\Seen" in flags_str

                        # Decode subject
                        subject_header, enc = decode_header(msg["Subject"] or "")[0]
                        if isinstance(subject_header, bytes):
                            subject = subject_header.decode(enc if enc else "utf-8", errors="replace")
                        else:
                            subject = subject_header or ""

                        # Decode sender
                        sender_header, enc = decode_header(msg.get("From", ""))[0]
                        if isinstance(sender_header, bytes):
                            sender = sender_header.decode(enc if enc else "utf-8", errors="replace")
                        else:
                            sender = sender_header or ""

                        # Get date
                        date_str = msg.get("Date", "")

                        # Extract body
                        body = ""
                        if msg.is_multipart():
                            for part in msg.walk():
                                content_type = part.get_content_type()
                                content_disposition = str(part.get("Content-Disposition"))
                                if content_type == "text/plain" and "attachment" not in content_disposition:
                                    payload = part.get_payload(decode=True)
                                    if payload:
                                        body = payload.decode("utf-8", errors="replace")
                                    break
                        else:
                            payload = msg.get_payload(decode=True)
                            if payload:
                                body = payload.decode("utf-8", errors="replace")

                        emails_fetched.append({
                            "id": idx.decode() if isinstance(idx, bytes) else str(idx),
                            "sender": sender,
                            "subject": subject,
                            "body": body,
                            "date": date_str,
                            "is_read": is_read,
                        })
            except Exception as e:
                logger.error(f"Error fetching email id {idx}: {e}")
                continue

    except Exception as e:
        logger.error(f"Error fetching inbox: {e}")
    finally:
        try:
            mail.close()
            mail.logout()
        except:
            pass

    return emails_fetched


def send_email(to_address: str, subject: str, body: str):
    """
    Sends an email using the SMTP settings configured in .env.
    """
    if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
        logger.warning("Simulating email send since EMAIL_ADDRESS or EMAIL_PASSWORD are not configured.")
        logger.info(f"Would have sent email to: {to_address} | Subject: {subject}")
        return True

    try:
        msg = EmailMessage()
        msg.set_content(body)
        msg['Subject'] = subject
        msg['From'] = settings.EMAIL_ADDRESS
        msg['To'] = to_address

        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
            server.send_message(msg)
            
        logger.info(f"Successfully sent email to {to_address}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_address}: {e}")
        return False
