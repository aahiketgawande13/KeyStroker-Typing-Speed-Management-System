# KEYSTROKER — Typing Speed Management System

A Flask + Firebase Firestore typing practice application, rebranded from the user's existing TypePro Firebase project. It includes account registration/login, admin and learner dashboards, 23 Indian languages, passage management, timed tests, live WPM/CPM/accuracy/errors, custom text, word/sentence/paragraph practice, result history, leaderboard, CSV export, printable personal-best certificate, dark/light theme and a browser-only offline practice pad.

## Requirements
- Python 3.11+
- Firebase project with Cloud Firestore enabled
- Firebase service-account JSON (server-side only)

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:FIREBASE_SERVICE_ACCOUNT_JSON = Get-Content "serviceAccountKey.json" -Raw
python app.py
```
Open http://127.0.0.1:5000.

Never commit `serviceAccountKey.json` or expose `FIREBASE_SERVICE_ACCOUNT_JSON` in frontend code or GitHub.

## Firebase setup
1. Create a Firebase project and enable Cloud Firestore.
2. In Project settings → Service accounts, generate a private key.
3. On Render, add `FIREBASE_SERVICE_ACCOUNT_JSON` with the complete JSON content as its value.
4. Keep Firestore access restricted to the server service account. The browser does not connect directly to Firestore.

## Deploy to GitHub + Render
1. Create a GitHub repository named `Keystroker` (or use your preferred repository name).
2. Extract this ZIP and upload all files/folders to the repository root.
3. Create a Render **Web Service** connected to that repository.
4. Build command: `pip install -r requirements.txt`
5. Start command: `gunicorn app:app --workers 1 --threads 4 --timeout 120`
6. Add environment variables:
   - `SECRET_KEY`: long random secret
   - `FIREBASE_SERVICE_ACCOUNT_JSON`: complete service-account JSON
7. Deploy. Firestore stores users, passages and results, so a Render persistent disk is not required.

## Admin account
On a new Firestore database, the app seeds:
- Email: `admin@keystroker.app`
- Temporary password: `Admin@123`

Change the password immediately after the first login. Existing Firestore user records are retained; this rebrand does not rename or delete your database collections.

## Current feature notes
- Test durations: 15 seconds, 30 seconds, 1, 2, 5 and 10 minutes, plus custom 15–600 seconds.
- WPM is calculated from correctly typed characters / 5 / elapsed minutes; CPM uses correctly typed characters / elapsed minutes. Accuracy and errors are calculated from typed characters.
- Supported passage languages are the 23 seeded Indian languages/English already present in the project. For accurate input, enable the corresponding OS keyboard/input method.
- The certificate page uses the browser's Print → Save as PDF function.
- Offline practice is browser-local and does not sync its result to Firestore.

## Features that need a separate integration/next development pass
Google OAuth sign-in, real-time multiplayer typing races, automated daily challenge scheduling, persisted per-user daily goals/streak rewards, complete key-by-key heatmap visualization, full PDF generation, password reset email, and automated Firestore backups are not represented as fully implemented in this ZIP. Google sign-in requires Firebase Web app configuration and OAuth provider setup; real-time race functionality requires a coordinated real-time session design. Do not advertise these as live until configured and tested.

## Data collections
- `users`
- `passages`
- `results`

The Firebase Admin SDK runs only on the server. Never put service-account credentials in client-side JavaScript.


## Certificate authenticity verification

- A learner can generate a certificate after completing at least one typing test.
- A mobile number is saved to the learner profile and linked to the certificate record. Existing accounts are asked to add a number the first time they issue a certificate.
- Each certificate receives a unique `KS-YYYY-XXXXXXXX` certificate number and a QR code.
- Scanning the QR code opens the public verification page at `/verify/<certificate-number>`.
- Visitors can also open `/verify` and search by certificate number or registered mobile number.
- Certificate records are stored in the Firestore `certificates` collection. Do not delete this collection if you need verification history.
- The certificate is a KEYSTROKER platform-issued typing practice achievement record, not a government or externally accredited qualification.

The QR code uses the deployed site's external URL. Set the correct public Render URL as the service URL before issuing certificates. If the Render service URL changes, previously printed QR codes will point to the old URL.


### Admin passage management
Admins can open **Admin dashboard → Existing passages** and use **Select / Edit** to load and update an existing passage (title, language, level, and text), or **Delete** to remove it from Firestore. Deletion requires confirmation and cannot be undone.
