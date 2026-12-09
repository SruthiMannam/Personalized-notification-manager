# Personalized Notification Manager

**Project type:** Human–Computer Interaction (HCI) prototype  
**Backend:** Python, FastAPI, Pydantic  
**Database:** SQLite  
**Frontend:** HTML, CSS, JavaScript  
**Optional integrations:** Gmail API and Google Calendar API

> **Implementation status:** The current application uses user-configured category priorities. Feedback can optionally change a category's saved priority for future notifications. The CSV research datasets are automatically loaded by the application upon the request of the user interest.

---

## 1. Project overview

The Personalized Notification Manager is a local prototype for giving users control over how notifications interrupt them. Instead of treating every notification in the same way, the user chooses a priority for each notification category.

| User-selected priority | Delivery behavior | Intended interaction |
|---|---|---|
| High | Popup | Interrupt the user for notifications they consider important |
| Medium | Sound | Provide an audio cue without relying on a popup |
| Low | Silent | Store the notification in the inbox without an interruptive alert |

The categories configured in the application are University, Email, Calendar, Team messages, Social media, Shopping, News, Banking, and Other.

The project supports a dashboard, notification inbox, category settings, test notifications, feedback, a generic webhook, and optional manual polling of Gmail and Google Calendar.

## 2. How the application works

The application follows a browser–server–database structure.

1. The user interacts with the web interface.
2. JavaScript sends an HTTP request to a FastAPI endpoint.
3. FastAPI validates the request and runs the relevant Python function.
4. The backend reads or writes records in SQLite.
5. The backend returns JSON to the browser.
6. JavaScript updates the page. For test notifications, the browser may also show a browser notification or play a short sound when permission and browser policies allow it.

```text
User
 |
 v
Browser
 |-- static/index.html  -> page structure
 |-- static/style.css   -> visual appearance
 |-- static/app.js      -> interaction and HTTP requests
 |
 | HTTP / JSON
 v
FastAPI server (app.py)
 |-- validate request data (Pydantic)
 |-- read category priority
 |-- choose popup / sound / silent
 |-- store notification and feedback
 |
 +---- SQLite database: notifications.db
 |
 +---- macOS native popup / beep (where supported)
 |
 +---- optional integrations/gmail_calendar.py
       Gmail and Google Calendar read-only polling
```

**Important distinction:** The application assigns priority from the saved category setting. 

## 3. Folder and file structure

```text
personalized_notification_hci_v2/
├── app.py
├── desktop.py
├── requirements.txt
├── README.md
├── .gitignore
├── integrations/
│   ├── __init__.py
│   └── gmail_calendar.py
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js
└── research_data/
    └── dataset/
        ├── README.md
        ├── 01_notification_dataset_150.csv
        ├── 02_user_preference_profiles_50.csv
        └── 03_user_study_synthetic_50.csv
```

| File/folder | Responsibility |
|---|---|
| `app.py` | Main backend: FastAPI setup, validation, SQLite operations, priority logic, delivery actions and API routes |
| `desktop.py` | Optional wrapper that starts the local server and opens a desktop window using pywebview, or a browser fallback |
| `requirements.txt` | Python packages required to run the project |
| `README.md` | Project and code documentation |
| `.gitignore` | Prevents local databases, credentials, virtual environments and cache files from being committed |
| `integrations/` | Optional external-service integration code |
| `integrations/gmail_calendar.py` | OAuth authentication and manual read-only Gmail/Calendar polling |
| `static/index.html` | HTML structure for the dashboard and other screens |
| `static/style.css` | Layout, colors, typography, responsive design and visual states |
| `static/app.js` | Browser-side behavior, API calls, rendering, filters and event handlers |
| `research_data/dataset/` | Synthetic CSV examples supplied as research/testing reference material |

The following are generated locally and should not be committed: `.venv/`, `__pycache__/`, `notifications.db` and its WAL/SHM files, `client_secret.json`, and `google_token.json`.

---

# 4. Backend: `app.py` explained

`app.py` is the central Python file. It starts the FastAPI application, creates the database tables, validates incoming data, assigns the category's saved priority, stores notifications, and exposes endpoints used by the frontend.

## 4.1 Imports

The imports at the beginning of the file provide these capabilities:

| Import | Why it is used |
|---|---|
| `platform` | Checks which operating system is running the application |
| `sqlite3` | Connects to and queries the SQLite database |
| `subprocess` | Starts macOS AppleScript commands for native alerts and sound |
| `datetime`, `timezone` | Creates timestamps for stored records |
| `Path` | Builds file paths relative to the project directory |
| `Literal` | Restricts accepted priority values to a fixed set |
| `FastAPI` | Creates the backend web application |
| `HTTPException` | Returns HTTP errors such as 400 or 404 |
| `Query` | Defines and validates query-string parameters |
| `Request` | Reads a raw incoming webhook request |
| `HTMLResponse` | Returns the HTML page from the home route |
| `StaticFiles` | Makes the frontend static files available to the browser |
| Pydantic classes and validators | Validate incoming JSON fields and values |

`from __future__ import annotations` enables postponed evaluation of type annotations. It does not change the application's notification behavior.

## 4.2 Project paths and constants

```python
ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "notifications.db"
```

- `ROOT` is the directory containing `app.py`.
- `DB_PATH` points to the local SQLite database in that directory.

`CATEGORIES` contains the allowed notification categories. `PRIORITIES` contains the three valid priority labels. `DELIVERY` maps each priority to a delivery method: High to `popup`, Medium to `sound`, and Low to `silent`.

`DEFAULTS` defines the initial category preferences inserted when the database is first created. For example, University and Banking begin as High, while Shopping and Social media begin as Low. These are starting values, not predictions made by a model. A user can later change them in Settings.

## 4.3 Creating the FastAPI application

The `FastAPI(...)` call creates the server application and sets its title, description and version. `app.mount("/static", ...)` exposes the `static` directory so the browser can load `style.css` and `app.js`.

## 4.4 `connect_db()`: opening the database

This function:

1. Opens `notifications.db` using SQLite.
2. Sets a timeout for database access.
3. Sets `sqlite3.Row` as the row factory so query results can be accessed by column name, such as `row["priority"]`.
4. Enables foreign-key checks.
5. Enables SQLite write-ahead logging (WAL), which helps manage concurrent database reads and writes.

The function returns the database connection. Most database operations use `with connect_db() as conn:` so the transaction is committed or rolled back appropriately and the connection context is closed.

## 4.5 `init_db()`: creating tables and defaults

`init_db()` creates the database tables if they do not already exist.

### Table: `settings`

Stores the user's current priority for each category.

| Column | Meaning |
|---|---|
| `category` | Category name and primary key |
| `priority` | High, Medium, or Low; a CHECK constraint rejects other values |
| `updated_at` | Time the preference was last updated |

### Table: `notifications`

Stores each notification at the time it is received.

| Column | Meaning |
|---|---|
| `id` | Unique auto-incrementing notification ID |
| `source` | Source or application name |
| `category` | Notification category |
| `title` | Notification title |
| `message` | Notification text |
| `priority` | Priority assigned when this record was created |
| `delivery` | `popup`, `sound`, or `silent` |
| `created_at` | Creation timestamp |
| `read` | 0 for unread, 1 for read |
| `simulated` | 1 for a fictional/demo item, 0 for a non-simulated item |

The priority and delivery are stored with the notification. Therefore, changing a category setting later does not rewrite the priority of older notification records.

### Table: `feedback`

Stores the user's response to a notification's assigned priority.

| Column | Meaning |
|---|---|
| `id` | Unique feedback ID |
| `notification_id` | Related notification ID; foreign key to `notifications.id` |
| `original_priority` | Priority assigned when the notification arrived |
| `corrected_priority` | Priority selected by the user in feedback |
| `update_preference` | 1 if the user asked to update the category setting; otherwise 0 |
| `created_at` | Feedback timestamp |

The foreign key uses `ON DELETE CASCADE`, so feedback linked to a deleted notification is also removed.

The function also creates indexes for notification creation time, priority, and category to help common list/filter queries. Finally, it inserts the `DEFAULTS` entries with `INSERT OR IGNORE`, which means existing user settings are preserved on later application starts.

`init_db()` is called when `app.py` is imported, so the database and required tables are initialized before the API handles requests.

## 4.6 `now_local()`: timestamps

This function gets the current UTC time, converts it to the computer's local timezone, and returns an ISO-formatted timestamp to the nearest second. It is used when creating notifications, settings updates and feedback records.

## 4.7 Pydantic request models

Pydantic models validate the JSON data received by API routes before the application uses it.

### `Incoming`

Represents a new notification. It defines:

- `source`: defaults to `Demo`; 1–80 characters.
- `category`: defaults to `Other`; 1–40 characters.
- `title`: defaults to `New notification`; 1–160 characters.
- `message`: required; 1–2000 characters.
- `simulated`: defaults to `True`.

`ConfigDict(str_strip_whitespace=True)` trims surrounding whitespace from string values. The `message_not_blank` validator rejects a message that contains only whitespace.

### `SettingUpdate`

Accepts one field, `priority`. `Literal["High", "Medium", "Low"]` restricts the value to the three supported priorities.

### `FeedbackInput`

Accepts `corrected_priority`, which must be High, Medium or Low, and `update_preference`, a Boolean that defaults to `False`.

These models help prevent malformed or unsupported values from entering the main application logic.

## 4.8 `get_priority(category)`: retrieving a category preference

This function queries the `settings` table for the selected category.

- If a saved row exists, it returns that row's priority.
- If no row exists, it returns the default priority for `Other`.

This is the lookup used by the notification-processing function. It is a database lookup.

## 4.9 `mac_notify(title, message)`: native macOS popup

This helper first checks `platform.system()`. If the operating system is not macOS (`Darwin`), it returns without doing anything.

On macOS, it runs `osascript` with an AppleScript command to display a native notification. The title and message are passed as command arguments rather than inserted into the AppleScript source. The helper limits their lengths and suppresses command output. If the command cannot be started, it ignores the `OSError`.

Whether the popup is visible also depends on macOS notification settings and permissions.

## 4.10 `mac_sound()`: native macOS beep

This helper also checks for macOS. On macOS it starts `osascript` with the command `beep 1`. On other operating systems it returns without action. An operating-system error is ignored.

## 4.11 `add_notification(item)`: the main processing function

This function is the central notification workflow. It receives a validated `Incoming` object.

**Processing sequence:**

1. **Check category:** If the category is in `CATEGORIES`, keep it. Otherwise, use `Other`.
2. **Read preference:** Call `get_priority(category)` to retrieve the saved category priority.
3. **Choose delivery:** Look up the priority in `DELIVERY`.
4. **Create timestamp:** Call `now_local()`.
5. **Store record:** Insert source, category, title, message, assigned priority, delivery, timestamp and simulated flag into `notifications`.
6. **Trigger native action:** Call `mac_notify()` for popup delivery or `mac_sound()` for sound delivery. Silent delivery does not trigger either helper.
7. **Return result:** Return the new record ID, category, assigned priority, delivery method and timestamp.

The function stores the priority at arrival time. Later changes to category settings affect future notifications only.

## 4.12 API routes: what each endpoint does

An API endpoint is a URL and HTTP method through which the frontend or another caller communicates with the backend.

| Method and endpoint | Python function | Explanation |
|---|---|---|
| `GET /` | `home()` | Reads and returns `static/index.html` |
| `GET /api/health` | `health()` | Returns a simple status, app version and database status label |
| `GET /api/settings` | `get_settings()` | Reads all category/priority pairs from `settings` and returns a JSON object |
| `PUT /api/settings/{category}` | `update_setting()` | Validates the category and saves the new priority and timestamp |
| `POST /api/notifications` | `create_notification()` | Validates an `Incoming` body and passes it to `add_notification()` |
| `GET /api/notifications` | `list_notifications()` | Returns notifications, optionally filtered by priority, category, search text and unread status |
| `POST /api/notifications/{notification_id}/read` | `mark_read()` | Sets the selected notification's `read` field to 1 |
| `POST /api/notifications/{notification_id}/feedback` | `submit_feedback()` | Records feedback and optionally changes the category's saved priority |
| `DELETE /api/notifications` | `clear_notifications()` | Deletes feedback and notification history |
| `GET /api/stats` | `stats()` | Calculates total, unread, per-priority, feedback and today's counts |
| `POST /api/demo/seed` | `seed_demo()` | Inserts eight fictional example notifications |
| `POST /api/webhook` | `webhook()` | Accepts JSON from an external caller, marks it non-simulated, validates it and processes it |
| `GET /api/integrations` | `integrations()` | Returns information about the webhook and optional Google integration |
| `POST /api/integrations/google/poll` | `google_poll()` | Calls the optional Gmail/Calendar polling module and converts integration errors to HTTP errors |

### Detailed explanation of important routes

**`update_setting()`**

- Checks that the URL category is one of the supported categories.
- Returns HTTP 404 for an unknown category.
- Uses an SQLite upsert: it inserts the setting if it is missing, or updates the existing row if it already exists.
- Returns the category, selected priority and corresponding delivery method.

**`list_notifications()`**

The query parameters are:

- `limit`: number of records to return; minimum 1, maximum 500, default 100.
- `priority`: optional High, Medium or Low filter.
- `category`: optional supported category filter.
- `search`: optional text searched in title, message or source.
- `unread_only`: when true, only rows with `read=0` are returned.

The function builds SQL conditions and parameter values, orders results by newest notification ID first, and returns rows as JSON-compatible dictionaries. Search values are passed as SQL parameters rather than inserted directly into SQL.

**`submit_feedback()`**

- Finds the notification and reads its category and original priority.
- Returns HTTP 404 if the notification does not exist.
- Inserts a row into `feedback`.
- If `update_preference` is true, updates the saved priority for that notification's category.
- Returns the original and corrected priorities and whether the preference was updated.

This is a user-controlled preference update. It does not train or update a machine-learning model.

**`clear_notifications()`**

Deletes feedback first, then notifications. Settings are not deleted, so the user's category preferences remain.

**`stats()`**

Runs SQL count queries to calculate the total number of notifications, unread count, feedback count, count for each priority, and count for the current day. It returns these values as JSON for the dashboard.

**`seed_demo()`**

Creates eight fictional sample notifications across the supported categories. Each sample is marked `simulated=True` and goes through the same `add_notification()` function as other notifications. The current category preferences determine their priority.

**`webhook()`**

Reads the incoming request body as JSON, sets `simulated=False`, validates it with `Incoming`, and calls `add_notification()`. Invalid payloads are returned as HTTP 400 errors. This endpoint is intended for local prototype integrations; it has no authentication and should not be exposed publicly as-is.

**`google_poll()`**

Imports the optional polling function only when the route is called. A missing OAuth credentials file becomes HTTP 400. Other integration errors become HTTP 502.

---

# 5. Frontend: `static/index.html`

HTML defines the structure and content of the browser interface. It does not perform database queries or assign priorities; it provides elements that JavaScript can update.

The page contains a sidebar, top header, navigation buttons and five main sections:

1. **Overview (`dashboard`):** summary cards for total, High, Medium and Low notifications; recent notifications; and delivery breakdown.
2. **Notification inbox (`inbox`):** search field, priority/category filters, unread-only checkbox, notification list and clear-history button.
3. **Priority settings (`settings`):** an area where JavaScript creates a priority selector for each category.
4. **Try a notification (`demo`):** form fields for category, source, title and message; sample buttons; and a button to load eight fictional examples.
5. **Integrations (`integrations`):** webhook instructions and the optional Google polling control.

The HTML uses IDs such as `totalCount`, `settingsList`, `demoForm`, and `inboxNotifications`. JavaScript selects these IDs to insert data, listen for actions, and update the page.

The page also includes status messages/toasts and buttons that call JavaScript functions such as `refreshAll()`, `switchTab()`, `seed()`, and `pollGoogle()`.

# 6. Frontend styling: `static/style.css`

CSS controls how the HTML elements look and respond to different screen sizes. Its responsibilities include:

- Overall page layout, sidebar and main content spacing.
- Typography, colors, borders, shadows and backgrounds.
- Dashboard metric cards and panels.
- Priority colors and labels for High, Medium and Low.
- Inbox notification cards and feedback controls.
- Buttons, forms, select boxes, filters and status messages.
- Responsive rules for narrower screens.

CSS is presentation-only. It does not send API requests, save preferences or make priority decisions.

# 7. Frontend behavior: `static/app.js`

`app.js` is the browser-side JavaScript file. It connects the HTML interface to the FastAPI backend and updates the page when the user interacts with it.

## 7.1 Shared variables and helper

- `categories` contains the category names used to populate dropdowns and settings.
- `priorityMeta` stores the display label, delivery label and CSS class for each priority.
- `audioContext` stores the browser audio context used for the short sound.
- `toastTimer` stores the timer used to hide a temporary status message.
- `$ (id)` is a small helper that returns an HTML element by its ID.

## 7.2 `api(path, options)`

This reusable asynchronous function sends a `fetch()` request to the backend.

1. It adds the JSON content-type header.
2. It sends the requested method/body/options.
3. It tries to parse the response as JSON.
4. If the response is not successful, it throws an error using the backend's detail message or HTTP status.
5. Otherwise, it returns the parsed response.

Other JavaScript functions use this helper instead of repeating fetch and error-handling code.

## 7.3 `showToast(message, isError)`

Displays a short status message in the page's toast element. It optionally applies an error style and hides the message after three seconds. If another toast appears, the previous timer is cleared.

## 7.4 `switchTab(name)`

Changes the visible application section:

- Updates which navigation button is active.
- Shows the page whose ID matches the requested tab.
- Updates the page title.
- Refreshes the inbox or dashboard when the user navigates to those sections.

A click listener on each sidebar navigation button calls this function.

## 7.5 `playShortSound()`

Uses the Web Audio API to create a short 660 Hz tone. It creates an oscillator and gain node, connects them to the audio output, and ramps the volume up and down to create a short sound. Browser autoplay rules may require the user to interact with the page first. If audio is unavailable, a warning is written to the browser console.

## 7.6 `enableBrowser()`

Checks whether the browser supports the Notifications API. If supported, it asks the user for notification permission and displays the resulting permission status. If the browser does not support notifications, it displays an explanatory message.

## 7.7 `populateCategorySelects()`

Fills the notification category and category-filter dropdowns using the shared `categories` array. It preserves the currently selected value when rebuilding the options.

## 7.8 `loadSettings()`

1. Requests `/api/settings`.
2. Clears the settings display container.
3. Creates one settings card for every category.
4. Displays the current priority and its delivery description.
5. Creates a dropdown with High, Medium and Low choices.
6. When the user changes a dropdown, sends a `PUT` request to `/api/settings/{category}`.
7. Updates the card and displays a success or error message.

This function creates the category settings interface dynamically rather than hard-coding each card in HTML.

## 7.9 `makeNotificationCard(item, options)`

Builds a notification card using a notification object returned by the API. It displays the title, priority, message, category, source, date/time and whether the item is a demo.

When `options.actions` is enabled, it also adds:

- A **Mark read** button for unread notifications.
- A feedback priority dropdown.
- An **Update category setting** checkbox.
- A **Submit feedback** button.

The feedback button sends the corrected priority and checkbox value to the feedback API endpoint. Text is assigned using DOM `textContent`, which treats notification content as text rather than HTML markup.

## 7.10 `refreshDashboard()`

Requests the latest five notifications and the statistics endpoint at the same time. It then:

- Updates the total, High, Medium, Low and unread counts.
- Updates the last-refreshed time.
- Renders recent notification cards.
- Builds the High/Medium/Low delivery breakdown and calculates each bar's percentage of the total.

## 7.11 `refreshInbox()`

Builds query parameters from the search box, priority dropdown, category dropdown and unread-only checkbox. It requests the matching notifications and current statistics, then renders the results and updates the inbox summary and unread badge.

## 7.12 `markRead(id)`

Sends a POST request to the read endpoint for the selected notification. On success, it refreshes the dashboard and inbox so the read state and unread count are updated.

## 7.13 `clearInbox()`

Asks the user to confirm before deleting history. If confirmed, it sends a DELETE request to `/api/notifications`, refreshes the interface and displays a success message. The backend keeps category settings.

## 7.14 `sendDemo(event)`

Handles submission of the test-notification form:

1. Prevents the browser's default form submission.
2. Reads and trims the source, title and message fields.
3. Creates a JSON payload with `simulated: true`.
4. Sends it to `POST /api/notifications`.
5. Displays the priority and delivery returned by the backend.
6. If the result is High and browser notification permission is already granted, it displays a browser notification.
7. If the result is Medium, it plays the browser sound.
8. Refreshes the dashboard and inbox.
9. Re-enables the submit button even if an error occurs.

The backend separately attempts the native macOS popup/beep. Thus, the browser-side and native operating-system delivery actions are distinct mechanisms.

## 7.15 `fill(category, title, message)`

Fills the test form with one of the scenarios and switches to the test-notification tab. 

## 7.16 `seed()`

Sends a request to `/api/demo/seed`. The backend creates eight or can create many notifications. The function refreshes the interface and reports how many examples were added.

## 7.17 `pollGoogle()`

Sends a POST request to the Google polling endpoint. If successful, it displays the number of imported Gmail messages and Calendar events and refreshes the interface. If authentication or integration fails, the error is displayed in the page.

## 7.18 `copyWebhook()`

Creates an example `curl` command for the local webhook and attempts to copy it to the clipboard. If clipboard access is unavailable, it displays the command on the page instead.

## 7.19 `refreshAll()`

Refreshes the dashboard and inbox together. If either request fails, it displays an error toast.

## 7.20 Event listeners and `initialize()`

The search box, priority filter, category filter and unread checkbox each receive event listeners. Search uses a short debounce delay so the inbox is not refreshed on every keystroke immediately. The test form receives a submit listener that calls `sendDemo()`.

When the page loads, `initialize()`:

1. Populates the category dropdowns.
2. Calls `/api/health` to check that the backend responds.
3. Loads saved category settings.
4. Refreshes the dashboard and inbox.

If the backend cannot be reached, an application connection error is shown.

---

# 8. Optional integrations: `integrations/gmail_calendar.py`

This module is separate from the core notification workflow. It provides manually initiated, read-only polling of Gmail and Google Calendar.

## 8.1 Constants and imports

- `ROOT` identifies the project root directory.
- `SCOPES` requests Gmail read-only and Calendar read-only access.
- `Path`, `datetime`, `timedelta`, and `timezone` are used for files and time ranges.
- `base64` decodes Gmail message body content.
- `re` normalizes whitespace in extracted text.

## 8.2 `get_services()`

This function:

1. Looks for `client_secret.json` in the project root. If it is missing, it raises a clear `FileNotFoundError`.
2. Loads the saved `google_token.json` if one exists.
3. Checks whether the OAuth credentials are valid.
4. Refreshes an expired token when a refresh token is available; otherwise, starts the installed-app OAuth flow in the browser.
5. Saves the authorized token locally.
6. Creates and returns Gmail and Calendar API service clients.

## 8.3 `decode_header(payload)`

Despite its name, this helper walks through the Gmail MIME payload and extracts available text parts. It base64-decodes text body data, combines the text, normalizes whitespace and limits the result to 500 characters. The current polling function uses Gmail's `snippet` field for its notification message, so this helper is available but is not called in that polling path.

## 8.4 `poll_google(add_notification, Incoming)`

This function receives the application's notification-creation function and Pydantic model so imported items use the same processing path as other notifications.

- **Gmail:** requests up to 10 unread messages from the last two days, retrieves their full message metadata, extracts sender, subject and snippet, and creates notifications in the Email category.
- **Google Calendar:** requests up to 10 upcoming events from the primary calendar in the next 24 hours and creates notifications in the Calendar category.
- Each imported item is passed to `add_notification()`, so the user's current category setting determines its priority and delivery.


# 9. Database workflow and feedback example

Suppose the University category is set to High.

1. A notification arrives with category `University`.
2. `add_notification()` calls `get_priority("University")`.
3. The database returns `High`.
4. `DELIVERY["High"]` returns `popup`.
5. The notification is saved with priority High and delivery popup.
6. The application attempts the native macOS popup. The browser may also display a browser notification for a notification submitted through the test form, if permission has been granted.

If the user later changes University to Low, only new University notifications receive Low priority. Older rows retain the priority and delivery that were saved when they arrived.

If the user submits feedback and checks **Update category setting**, the backend stores the feedback and updates the category's saved priority for future notifications. This is preference adaptation through a user-selected rule, not machine-learning training.

# 10. Research datasets

The current ZIP contains the following files under `research_data/dataset/`:

| File | Description |
|---|---|
| `01_notification_dataset_150.csv` | Synthetic notification examples |
| `02_user_preference_profiles_50.csv` | Synthetic user preference profiles |
| `03_user_study_synthetic_50.csv` | Fabricated participant-like rows for testing/analysis practice |
| `README.md` | Dataset notes and usage cautions |

These CSV files are not automatically read by `app.py`. The running application stores its live settings, notifications and feedback in `notifications.db`.


# 11. Installation and running

## Requirements

- Python 3.10 or newer is recommended.
- `pip`.
- A modern browser.
- macOS for the native popup/beep helpers and optional desktop wrapper. The browser interface can run on other platforms, but the native helpers return without action there.

## Create a virtual environment and install packages

Run these commands from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Start the web application

```bash
uvicorn app:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

Stop the server with `Control+C`.

## Optional desktop wrapper

On macOS, run:

```bash
python desktop.py
```

The wrapper starts Uvicorn in a background thread and attempts to open a pywebview desktop window. If pywebview is not installed, it opens the browser instead.


# 14. Technology summary

| Component | Technology |
|---|---|
| Backend language | Python |
| Web framework | FastAPI |
| Request validation | Pydantic |
| Local database | SQLite |
| Frontend structure | HTML |
| Frontend styling | CSS |
| Frontend interaction | JavaScript |
| Local server | Uvicorn |
| Optional Google services | Gmail API and Google Calendar API |
| Optional desktop wrapper | pywebview |
