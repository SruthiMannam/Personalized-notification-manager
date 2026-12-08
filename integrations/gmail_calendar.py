"""Optional Gmail + Google Calendar polling. Requires OAuth client_secret.json.

Enable Gmail API and Google Calendar API in Google Cloud Console, download OAuth
Desktop credentials as client_secret.json into this project directory, then use
the Integrations tab's Poll Google services button. Token is saved locally.
"""
from pathlib import Path
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import base64, re
ROOT=Path(__file__).resolve().parents[1]
SCOPES=["https://www.googleapis.com/auth/gmail.readonly","https://www.googleapis.com/auth/calendar.readonly"]

def get_services():
    secret=ROOT/"client_secret.json"
    if not secret.exists():
        raise FileNotFoundError("Add client_secret.json from your Google Cloud OAuth Desktop app to the project folder. See README.")
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    token=ROOT/"google_token.json"
    creds=None
    if token.exists(): creds=Credentials.from_authorized_user_file(str(token),SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token: creds.refresh(Request())
        else: creds=InstalledAppFlow.from_client_secrets_file(str(secret),SCOPES).run_local_server(port=0)
        token.write_text(creds.to_json())
    return build("gmail","v1",credentials=creds),build("calendar","v3",credentials=creds)

def decode_header(payload):
    parts=[]
    def walk(p):
        if p.get("mimeType","").startswith("text/") and p.get("body",{}).get("data"):
            try: parts.append(base64.urlsafe_b64decode(p["body"]["data"]+"==").decode("utf-8","ignore"))
            except Exception: pass
        for x in p.get("parts",[]): walk(x)
    walk(payload)
    return re.sub(r"\s+"," "," ".join(parts))[:500]

def poll_google(add_notification, Incoming):
    gmail,cal=get_services()
    count=0
    # Gmail: recent unread messages; category mapping is user-configurable.
    msgs=gmail.users().messages().list(userId="me",q="is:unread newer_than:2d",maxResults=10).execute().get("messages",[])
    for m in msgs:
        msg=gmail.users().messages().get(userId="me",id=m["id"],format="full").execute()
        headers={h["name"].lower():h["value"] for h in msg.get("payload",{}).get("headers",[])}
        subject=headers.get("subject","New email")
        sender=headers.get("from","Gmail")
        snippet=msg.get("snippet","")
        add_notification(Incoming(source="Gmail",category="Email",title=subject,message=f"From {sender}: {snippet}",simulated=False)); count+=1
    now=datetime.now(timezone.utc)
    events=cal.events().list(calendarId="primary",timeMin=now.isoformat(),timeMax=(now+timedelta(days=1)).isoformat(),singleEvents=True,orderBy="startTime",maxResults=10).execute().get("items",[])
    for ev in events:
        start=ev.get("start",{}).get("dateTime",ev.get("start",{}).get("date",""))
        add_notification(Incoming(source="Google Calendar",category="Calendar",title=ev.get("summary","Calendar event"),message=f"Upcoming event: {start}. {ev.get('description','')[:200]}",simulated=False)); count+=1
    return {"imported":count,"gmail_messages":len(msgs),"calendar_events":len(events),"note":"Polling is manual; avoid repeated polling to prevent duplicate imports."}
