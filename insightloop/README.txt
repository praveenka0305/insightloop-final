=====================================================================
 INSIGHTLOOP - COMPLETE PROJECT (backend + frontend)
 AI customer feedback platform: FastAPI + SQLite + React (Vite)
=====================================================================
NEEDS:  Python 3.9+   and   Node.js 18+

QUICK START (Windows)
  1. Double-click  run-backend.bat    -> API on http://127.0.0.1:8000
  2. Double-click  run-frontend.bat   -> website on http://localhost:5173
  3. Open http://localhost:5173

TERMINAL WAY
  Terminal 1:   cd backend
                python -m venv venv
                venv\Scripts\activate
                pip install -r requirements.txt
                uvicorn main:app --reload
  Terminal 2:   cd frontend
                npm install
                npm run dev

LOGIN
  - Type your email, press SEND CODE, type the 6-digit code, press SIGN IN.
  - FORGOT? = reset/create a password.   USE PASSWORD = sign in with a password.
  - Until you do the email setup below, the code is printed in the BACKEND terminal.

GET THE CODE IN YOUR GMAIL INBOX (one-time setup)
  1. Google Account -> Security -> turn on 2-Step Verification
  2. Open myaccount.google.com/apppasswords -> create "InsightLoop" -> copy the 16 letters
  3. In the backend folder run:   copy .env.example .env     then     notepad .env
     Put your Gmail in SMTP_USER and SMTP_FROM, the 16 letters in SMTP_PASS. Save.
  4. Test:  python test_email.py     (backend folder, venv active)
  5. Restart the backend (Ctrl+C, then uvicorn main:app --reload)
  Optional: add  ALLOWED_EMAILS=you@gmail.com  to .env so only you can log in.
  Never share or upload the .env file.

FEATURES
  Dashboard, Feedback (add + upload PDF/CSV/TXT, up to 5000 rows), Analytics,
  AI Insights, Human Review, Reports (CSV export), Settings.
  Email-code login, password login, forgot password, rate limits.
  Responsive layout (laptop, tablet, phone).

FILES
  backend\main.py   API + sentiment/category rules      backend\auth.py   login system
  backend\test_email.py   checks your email settings     frontend\src\   React pages
  Data is stored in backend\insightloop.db (created on first run; delete it to reset).
=====================================================================
