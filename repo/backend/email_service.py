import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from typing import List
from dotenv import load_dotenv
import markdown

load_dotenv()


class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.example.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")

    async def send_markdown_email(
        self,
        to_emails: List[str],
        subject: str,
        markdown_content: str,
        attachment_name: str = None,
        cc_emails: List[str] = None
    ) -> bool:
        msg = MIMEMultipart("alternative")
        msg["From"] = self.smtp_username
        msg["To"] = ", ".join(to_emails)
        if cc_emails:
            msg["Cc"] = ", ".join(cc_emails)
        msg["Subject"] = subject

        html_content = markdown.markdown(
            markdown_content,
            extensions=["tables", "fenced_code"]
        )

        html_template = f"""
        <!DOCTYPE html>
        <html lang="zh-CN">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{subject}</title>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 800px;
                    margin: 0 auto;
                    padding: 20px;
                    background-color: #f5f5f5;
                }}
                .container {{
                    background: white;
                    padding: 30px;
                    border-radius: 8px;
                    box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                }}
                h1 {{
                    color: #2c5f2d;
                    border-bottom: 2px solid #97bc62;
                    padding-bottom: 10px;
                }}
                h2 {{
                    color: #2c5f2d;
                    margin-top: 25px;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin: 15px 0;
                }}
                th, td {{
                    border: 1px solid #ddd;
                    padding: 12px;
                    text-align: left;
                }}
                th {{
                    background-color: #97bc62;
                    color: white;
                }}
                tr:nth-child(even) {{
                    background-color: #f9f9f9;
                }}
                .footer {{
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #eee;
                    color: #666;
                    font-size: 0.9em;
                }}
                .highlight {{
                    background-color: #fff3cd;
                    padding: 15px;
                    border-left: 4px solid #ffc107;
                    border-radius: 4px;
                    margin: 15px 0;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                {html_content}
                <div class="footer">
                    <p>此致</p>
                    <p>生态葬法推广研讨会组委会</p>
                </div>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(markdown_content, "plain", "utf-8"))
        msg.attach(MIMEText(html_template, "html", "utf-8"))

        if attachment_name:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(markdown_content.encode("utf-8"))
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= {attachment_name}"
            )
            msg.attach(part)

        all_recipients = to_emails + (cc_emails or [])

        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.sendmail(self.smtp_username, all_recipients, msg.as_string())
            return True
        except Exception as e:
            print(f"发送邮件失败: {e}")
            return False
