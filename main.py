

import smtplib,os

from email.message import EmailMessage

def enviar (destino, assunto, html) :
 msg = EmailMessage()
 msg["from"], msg["To"] , msg["Subject"] = os.getenv("SMTP_USER"),destino, assunto

 msg.set_content("Seu cliente de e-mail não suporta HTML.")
 msg.add_alternative(html, subtype = "html")

 with smtplib.SMTP_SSL(os.getenv("SMTP_HOST"), 465) as s :
  s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"))
  s.send_message(msg)

 

 
