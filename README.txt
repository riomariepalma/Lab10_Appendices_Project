LAB 10 APPENDICES - COMPLETE FLASK PROJECT

SETUP IN VS CODE (Windows)
1. Extract this ZIP file.
2. In VS Code choose File > Open Folder and select Lab10_Appendices_Project.
3. Open Terminal > New Terminal.
4. Run:
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt

5. Create an admin:
   flask --app app create-admin
   Enter an email and password (at least 8 characters).
   If it says the email is already registered, that admin already exists.

6. Start the app:
   python app.py

7. Open http://127.0.0.1:5000/ in your browser.

TESTING
- Register a normal account: it is automatically a Viewer.
- Log in as the admin created in step 5 to add/delete student records.
- Log in as a Viewer to confirm the records are read-only.
- Open My Profile to update the display name and upload JPG/JPEG/PNG
  profile pictures (maximum 2 MB).

The SQLite database is stored in instance/app.db and is created automatically.
Do not delete it if you want to preserve your records.
This is a local classroom project; use a strong SECRET_KEY and CSRF protection
before any public deployment.
