import os
import json
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_ultra_secure_2026'

# --- Auth Setup ---
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, u_dict):
        self.id = u_dict['id']
        self.username = u_dict['username']
        self.email = u_dict['email']
        self.password = u_dict['password']

@login_manager.user_loader
def load_user(uid):
    users = load_db('users.json')
    u = next((u for u in users if str(u['id']) == str(uid)), None)
    return User(u) if u else None

# --- Helpers (JSON files used for demo; use KV or Postgres for real production) ---
def load_db(file):
    if not os.path.exists(file): return []
    with open(file, 'r') as f: return json.load(f)

def save_db(file, data):
    with open(file, 'w') as f: json.dump(data, f, indent=4)

# --- Routes ---
@app.route('/')
@login_required
def dashboard():
    all_m = load_db('messages.json')
    inbox = [m for m in all_m if m['recipient'] == current_user.email]
    inbox.reverse()
    return render_template('dashboard.html', emails=inbox)

@app.route('/sent')
@login_required
def sent():
    all_m = load_db('messages.json')
    outbox = [m for m in all_m if m['sender'] == current_user.email]
    outbox.reverse()
    return render_template('sent.html', emails=outbox)

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    recipient = request.form.get('recipient').lower().strip()
    file = request.files.get('attachment')
    blob_url = None
    
    if file and file.filename != '':
        # Upload to Vercel Blob
        blob = put(file.filename, file.read(), {"access": "public"})
        blob_url = blob['url']
    
    msgs = load_db('messages.json')
    msgs.append({
        "sender": current_user.email,
        "recipient": recipient,
        "subject": request.form.get('subject'),
        "body": request.form.get('body'),
        "file_url": blob_url,
        "file_name": file.filename if file else None,
        "time": datetime.now().strftime("%d %b, %H:%M")
    })
    save_db('messages.json', msgs)
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        users = load_db('users.json')
        email = request.form.get('email').lower().strip()
        user = next((u for u in users if u['email'] == email), None)
        if user and check_password_hash(user['password'], request.form.get('password')):
            login_user(User(user))
            return redirect(url_for('dashboard'))
        flash('Invalid Credentials')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        users = load_db('users.json')
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        new_u = {"id": len(users)+1, "username": username, "email": email, "password": generate_password_hash(request.form.get('password'))}
        users.append(new_u); save_db('users.json', users)
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout(): logout_user(); return redirect(url_for('login'))

# Vercel requirement
app = app