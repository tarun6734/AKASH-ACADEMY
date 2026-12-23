# AKASH ACADEMY – Tuition Management & Learning Portal

A beginner-friendly Flask starter application for a tuition centre. It includes:
- First-run administrator setup and role-based sign-in (admin, teacher, student)
- Student records and student login accounts
- Daily attendance
- Fee payment records
- Learning material uploads and downloads
- Academy announcements
- Responsive layout for desktop and mobile browsers

## Requirements
- Python 3.10 or newer
- Visual Studio Code (recommended)

This starter uses SQLite so it runs immediately without database-server configuration. Your MySQL server/database can be connected in a later development step. The SQLite database is created automatically at `database/akash_academy.db`.

## Run on Windows

1. Extract the ZIP file.
2. Open the extracted `AKASH_ACADEMY` folder in VS Code.
3. Open Terminal → New Terminal.
4. Create a virtual environment:

   ```powershell
   python -m venv .venv
   ```

5. Activate it:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt terminal and run:
   ```cmd
   .venv\Scripts\activate.bat
   ```

6. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

7. Start the app:

   ```powershell
   python app.py
   ```

8. Open the local address printed in the terminal, usually:
   `http://127.0.0.1:5000`

9. On the first visit, create your administrator account on the setup page. Choose your own username and a strong password (at least 8 characters).

## First use
- Sign in with the admin account you just created.
- Open Students to create student accounts. Each student gets a username and password.
- Teachers can be added to the `users` table in a later admin-management update; this starter currently supports admin-created student accounts.
- Use Attendance, Fee management, Learning materials, and Announcements from the sidebar.

## Important security notes
- This is a local learning/demo starter, not yet ready for public deployment.
- Do not expose the Flask development server directly to the internet.
- Before deployment, set a strong random `SECRET_KEY`, add CSRF protection, stricter file access controls, backups, and production hosting.
- Keep uploaded files private and only upload material you have permission to share.
- Do not put real student data into a public demo.

## MySQL note
You already created a MySQL database named `akash_academy`. This starter deliberately uses SQLite first to make the first run simple and reliable. We can migrate it to your MySQL database after the app is running.
