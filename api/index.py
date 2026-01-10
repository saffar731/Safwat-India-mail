import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_india_2026'

# --- Vercel Memory (Note: Resets when app sleeps) ---
users_db = []
messages_db = []

login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, user_data):
        self.id = user_data['id']
        self.email = user_data['email']

@login_manager.user_loader
def load_user(user_id):
    user_data = next((u for u in users_db if str(u['id']) == str(user_id)), None)
    return User(user_data) if user_data else None

@app.route('/')
@login_required
def dashboard():
    inbox = [m for m in messages_db if m['recipient'] == current_user.email]
    return render_template('dashboard.html', emails=reversed(inbox))

@app.route('/sent')
@login_required
def sent():
    outbox = [m for m in messages_db if m['sender'] == current_user.email]
    return render_template('sent.html', emails=reversed(outbox))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        if any(u['email'] == email for u in users_db):
            flash("ID already exists")
            return redirect(url_for('register'))
        
        user_data = {
            "id": len(users_db) + 1,
            "email": email,
            "password": generate_password_hash(request.form.get('password'))
        }
        users_db.append(user_data)
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').lower().strip()
        user_data = next((u for u in users_db if u['email'] == email), None)
        if user_data and check_password_hash(user_data['password'], request.form.get('password')):
            login_user(User(user_data))
            return redirect(url_for('dashboard'))
        flash("Invalid login")
    return render_template('login.html')

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    file = request.files.get('attachment')
    file_url = None
    if file and file.filename != '':
        # Using your 'safwat' token from environment variables
        blob = put(file.filename, file.read(), {
            "access": "public", 
            "token": os.environ.get('safwat')
        })
        file_url = blob['url']

    messages_db.append({
        "sender": current_user.email,
        "recipient": request.form.get('recipient'),
        "subject": request.form.get('subject'),
        "body": request.form.get('body'),
        "file_url": file_url,
        "time": datetime.now().strftime("%H:%M")
    })
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))
