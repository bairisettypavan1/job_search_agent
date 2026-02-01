import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging
import yaml

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

def send_email_alert(jobs_df):
    """
    Sends an email with the list of found jobs in a clean, minimalistic format.
    """
    config = load_config()
    email_config = config.get("email", {})
    
    smtp_server = email_config.get("smtp_server", "smtp.gmail.com")
    smtp_port = email_config.get("smtp_port", 587)
    sender_email = email_config.get("sender_email")
    sender_password = email_config.get("sender_password")
    recipient_email = email_config.get("recipient_email")

    if not sender_email or not sender_password or sender_email == "your_email@gmail.com":
        logging.warning("Email credentials not set. Skipping email alert.")
        return

    if jobs_df.empty:
        logging.info("No jobs to notify about.")
        return

    # Define the columns we want in order
    desired_columns = [
        "job_title", "company", "location", "experience", "employment_type",
        "required_skills", "match_score", "short_description", "apply_link",
        "source", "date_found"
    ]
    
    # Filter to only desired columns that exist
    available_columns = [col for col in desired_columns if col in jobs_df.columns]
    display_df = jobs_df[available_columns].copy()

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = recipient_email
    msg["Subject"] = f"Job Alert: {len(jobs_df)} Jobs Found | All Matches"

    # Build HTML table rows
    table_rows = ""
    for _, row in display_df.iterrows():
        apply_link = row.get("apply_link", "#")
        table_rows += f"""
        <tr>
            <td style="padding: 12px; border-bottom: 1px solid #eee;">
                <strong style="color: #1a73e8; font-size: 15px;">{row.get('job_title', 'N/A')}</strong><br>
                <span style="color: #555;">{row.get('company', 'N/A')}</span>
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; color: #666;">
                {row.get('location', 'N/A')}
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; color: #666;">
                {row.get('experience', 'N/A')}
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; color: #666;">
                {row.get('employment_type', 'N/A')}
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee;">
                <span style="background: #e8f0fe; color: #1a73e8; padding: 2px 6px; border-radius: 4px; font-size: 12px;">
                    {row.get('required_skills', 'N/A')[:60]}{'...' if len(str(row.get('required_skills', ''))) > 60 else ''}
                </span>
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; text-align: center;">
                <span style="background: {'#34a853' if row.get('match_score', 0) >= 70 else '#fbbc04' if row.get('match_score', 0) >= 40 else '#ea4335'}; 
                       color: white; padding: 4px 10px; border-radius: 12px; font-weight: bold;">
                    {row.get('match_score', 0)}
                </span>
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; color: #666; font-size: 13px; max-width: 250px;">
                {str(row.get('short_description', ''))[:150]}{'...' if len(str(row.get('short_description', ''))) > 150 else ''}
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; text-align: center;">
                <a href="{apply_link}" style="background: #1a73e8; color: white; padding: 8px 16px; 
                   border-radius: 6px; text-decoration: none; font-size: 13px;">Apply</a>
            </td>
            <td style="padding: 12px; border-bottom: 1px solid #eee; color: #888; font-size: 12px;">
                {row.get('source', 'N/A')}<br>{row.get('date_found', 'N/A')}
            </td>
        </tr>
        """

    body = f"""
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="utf-8">
        <style>
          body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f5f5f5; margin: 0; padding: 20px; }}
          .container {{ max-width: 1200px; margin: 0 auto; background: white; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
          .header {{ background: linear-gradient(135deg, #1a73e8, #4285f4); color: white; padding: 24px 32px; border-radius: 12px 12px 0 0; }}
          .header h1 {{ margin: 0; font-size: 24px; font-weight: 500; }}
          .header p {{ margin: 8px 0 0 0; opacity: 0.9; }}
          .content {{ padding: 24px; }}
          table {{ width: 100%; border-collapse: collapse; }}
          th {{ background: #f8f9fa; padding: 14px 12px; text-align: left; font-weight: 600; color: #333; border-bottom: 2px solid #e0e0e0; font-size: 13px; }}
          .footer {{ padding: 20px 32px; background: #f8f9fa; border-radius: 0 0 12px 12px; text-align: center; color: #666; font-size: 13px; }}
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>Job Search Results</h1>
            <p>{len(display_df)} jobs found matching your profile (sorted by match score)</p>
          </div>
          <div class="content">
            <table>
              <thead>
                <tr>
                  <th>Job Title / Company</th>
                  <th>Location</th>
                  <th>Experience</th>
                  <th>Type</th>
                  <th>Skills</th>
                  <th>Match</th>
                  <th>Description</th>
                  <th>Apply</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {table_rows}
              </tbody>
            </table>
          </div>
          <div class="footer">
            <p>Generated by AI Job Search Agent | Full results saved to jobs_found.csv</p>
          </div>
        </div>
      </body>
    </html>
    """
    msg.attach(MIMEText(body, "html"))

    context = ssl.create_default_context()

    try:
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls(context=context)
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())
        logging.info(f"Email sent successfully to {recipient_email}")
    except Exception as e:
        logging.error(f"Failed to send email: {e}")
