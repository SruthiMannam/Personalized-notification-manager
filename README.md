# Personalized Notification Manager — Version 2.0

**Course:** CSE 518 — Human-Computer Interaction  
**Project type:** Research prototype  
**Architecture:** FastAPI + SQLite + HTML/CSS/JavaScript

A local-first notification-management prototype that gives users control over how notification categories interrupt them.

## Core interaction model

| User-selected priority | Delivery behavior | HCI rationale |
|---|---|---|
| **High** | Interruptive browser popup (when permitted) and native macOS notification (when running on macOS) | Interrupt only for notifications the user considers important |
| **Medium** | Short browser tone and macOS system beep | Provide a less visually disruptive cue |
| **Low** | Store silently in the notification inbox | Preserve access without interrupting the current task |

The user, not an ML classifier, assigns category priorities. The application records the selected priority at the time each notification arrives.

## Version 2.0 improvements

- Redesigned responsive dashboard and navigation.
- Summary metrics for total, High, Medium, and Low notifications.
- Visual delivery breakdown.
- Category priority settings with immediate saving and clear delivery descriptions.
- Notification inbox with search, priority/category filters, unread-only filter, and mark-as-read action.
- User feedback on an assigned priority. The user can optionally update the category's future default preference.
- Input validation, consistent API errors, database indexes, and a health-check endpoint.
- More careful AppleScript argument handling for native macOS notifications.
- Updated documentation and GitHub-ready ignore rules.

## Project structure

```text
personalized_notification_hci_v2/
├── app.py                         # FastAPI routes, SQLite, priority and delivery logic
├── desktop.py                     # Optional macOS desktop wrapper
├── requirements.txt               # Python dependencies
├── README.md                      # Setup, architecture, API and limitations
├── .gitignore                     # Excludes local data and secrets from Git
├── notifications.db               # Created automatically at first run (not committed)
├── research_data/
│   └── synthetic/                # Fictional examples for testing only
├── integrations/
│   ├── __init__.py
│   └── gmail_calendar.py           # Optional read-only Gmail/Calendar polling
└── static/
    ├── index.html                  # Application screens
    ├── style.css                   # Responsive visual design
    └── app.js                      # UI behavior and API calls
```

## Requirements

- Python 3.10 or newer (Python 3.12 is a good choice for compatibility).
- macOS for native macOS notifications and optional desktop wrapper. The browser UI also runs on Windows/Linux.
- A modern browser such as Chrome, Safari, or Firefox.

## Install and run on macOS

Open Terminal and navigate to the folder where you extracted this project. For example:

```bash
cd ~/Downloads/personalized_notification_hci_v2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser. Keep the Terminal window running while you use the app.

Optional desktop wrapper (requires pywebview):

```bash
python desktop.py
```

If port 8000 is already in use, run `python -m uvicorn app:app --host 127.0.0.1 --port 8001` and open `http://127.0.0.1:8001`.

## How to use

1. Open **Priority settings** and choose High, Medium, or Low for each category.
2. Open **Try a notification** and send a test notification.
3. Observe the delivery behavior: High popup, Medium sound, Low silent inbox entry.
4. Open **Notification inbox** to search, filter, and mark messages as read.
5. Use the feedback controls to correct an assigned priority. Select **Update category setting** if you want that correction to change the category's default for future notifications.
6. Review the dashboard to see notification counts and the delivery breakdown.

## Notification sources

### Test notifications

The built-in test screen creates fictional notifications and marks them as simulated. The **Load all 8 demo examples** button is useful for a repeatable demonstration.

### Generic webhook

A local endpoint is available at `POST http://127.0.0.1:8000/api/webhook`.

```bash
curl -X POST http://127.0.0.1:8000/api/webhook \
  -H 'Content-Type: application/json' \
  -d '{"source":"My App","category":"University","title":"Deadline","message":"Due tonight"}'
```

The webhook is local-only by default. Do not expose it to the public internet without authentication, authorization, and HTTPS.

### Optional Gmail and Google Calendar integration

The optional adapter imports recent unread Gmail messages and upcoming Google Calendar events using read-only OAuth scopes. To enable it:

1. Create a project in Google Cloud Console.
2. Enable Gmail API and Google Calendar API.
3. Create OAuth credentials for a Desktop application.
4. Save the downloaded file as `client_secret.json` in the project root.
5. Run the app and select **Poll Google services** in Integrations.

The OAuth token is saved locally as `google_token.json`. Never commit `client_secret.json` or `google_token.json`. Polling is manual and repeated polls can import duplicates; this is a prototype adapter, not a production push integration.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Application health and version |
| GET | `/api/settings` | Read category preferences |
| PUT | `/api/settings/{category}` | Update a category preference |
| POST | `/api/notifications` | Create a notification |
| GET | `/api/notifications` | List notifications; supports `limit`, `priority`, `category`, `search`, `unread_only` filters |
| POST | `/api/notifications/{id}/read` | Mark a notification as read |
| POST | `/api/notifications/{id}/feedback` | Save priority feedback and optionally update category preference |
| GET | `/api/stats` | Read notification counts and feedback count |
| DELETE | `/api/notifications` | Clear notification and feedback history |
| POST | `/api/demo/seed` | Add eight fictional examples |
| POST | `/api/webhook` | Receive an external event |
| POST | `/api/integrations/google/poll` | Poll configured Google services |

Interactive API documentation is available at **http://127.0.0.1:8000/docs**.

## Synthetic research data

The `research_data/synthetic/` folder contains the three previously prepared CSV datasets for notification examples, fictional preference profiles, and synthetic user-study rows. They are provided as testing/reference material only. The application does not load these CSVs automatically; live application data is stored in SQLite. Read the dataset README before using these files. In particular, never present synthetic participant rows as actual study results.

## Data and privacy

- `notifications.db` is created in the project folder and stores settings, notification records, and feedback.
- Test examples are fictional and marked as simulated.
- Google credentials and tokens must remain private and are excluded from Git by `.gitignore`.
- Before conducting a user study, obtain instructor approval and participant consent. Avoid collecting private personal notification content; use controlled test messages.

## Platform limitations

This prototype does **not** automatically intercept every notification from arbitrary macOS applications, messaging applications, or websites. macOS does not provide a general-purpose public API for third-party apps to read all notifications emitted by other apps. Real sources must connect through their official APIs, webhooks, or an explicitly configured bridge. The included Gmail/Calendar integration is optional and limited to read-only polling.

Native macOS alerts depend on macOS notification permissions and system settings. Browser notifications require browser permission and generally require localhost or HTTPS. Browser audio may require an initial user interaction before playback is allowed.

## HCI evaluation guidance

A possible comparison is:

- **Baseline condition:** notifications are delivered using a conventional, uniform notification behavior.
- **Personalized condition:** participants configure category priorities and receive High popup / Medium sound / Low silent delivery.

Potential measures include interruption count, task completion time, missed important notifications, perceived control, satisfaction, System Usability Scale (SUS), and NASA-TLX workload. Use actual participant responses for research findings. Any generated or synthetic data is for software testing only and must not be reported as real participant results.

## Troubleshooting

- **`externally-managed-environment`:** create and activate `.venv` as shown above. Do not use `--break-system-packages`.
- **`app.py` not found:** `cd` into the extracted `personalized_notification_hci_v2` directory before running Uvicorn.
- **No browser popup:** click Enable browser notifications and grant permission in browser settings.
- **No macOS popup:** check System Settings → Notifications and allow notifications for the process running the app (for example, Terminal or Python).
- **No sound:** click the page once, check system volume, and try a supported browser.
- **Google integration reports missing credentials:** follow the optional OAuth setup above; the rest of the application works without Google credentials.

## Publish the project to GitHub

After testing the project locally, create a new empty GitHub repository (do not add a README or license from GitHub if you already have these files locally). In Terminal, from this project folder:

```bash
git init
git add .
git status
git commit -m "Prepare personalized notification manager HCI prototype v2"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the remote URL with your own GitHub repository URL. Review `git status` before committing. The `.gitignore` excludes the SQLite database, Python environment, and Google OAuth credentials. Never upload private credentials or real participant data.
