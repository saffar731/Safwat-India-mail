import os
import uuid
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from vercel_kv import kv
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_permanent_2026'

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# User object for Flask-Login
class User(UserMixin):
    def __init__(self, user_data):
        self.id = user_data['id']
        self.email = user_data['email']

@login_manager.user_loader
def load_user(user_id):
    # Retrieve user from persistent KV storage
    user_data = kv.hget('users', user_id)
    return User(user_data) if user_data else None

@app.route('/')
@login_required
def dashboard():
    all_msgs = kv.lrange('messages', 0, -1) or []
    inbox = [m for m in all_msgs if m['recipient'] == current_user.email]
    return render_template('dashboard.html', emails=reversed(inbox))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        
        # Check KV for existing email
        if kv.hget('email_to_id', email):
            flash("ID already exists")
            return redirect(url_for('register'))
        
        user_id = str(uuid.uuid4())
        user_data = {
            "id": user_id,
            "email": email,
            "password": generate_password_hash(request.form.get('password'))
        }
        # Save permanently to Vercel KV
        kv.hset('users', {user_id: user_data})
        kv.hset('email_to_id', {email: user_id})
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').lower().strip()
        user_id = kv.hget('email_to_id', email)
        if user_id:
            user_data = kv.hget('users', user_id)
            if user_data and check_password_hash(user_data['password'], request.form.get('password')):
                # remember=True keeps the user logged in even after browser closes/restarts
                login_user(User(user_data), remember=True)
                return redirect(url_for('dashboard'))
        flash("Invalid login")
    return render_template('login.html')

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    file = request.files.get('attachment')
    file_url = None
    if file and file.filename != '':
        # Using your 'safwat' token for Blob storage
        blob = put(file.filename, file.read(), {
            "access": "public", 
            "token": os.environ.get('safwat')
        })
        file_url = blob['url']

    message = {
        "sender": current_user.email,
        "recipient": request.form.get('recipient').lower().strip(),
        "subject": request.form.get('subject'),
        "body": request.form.get('body'),
        "file_url": file_url,
        "time": datetime.now().strftime("%H:%M")
    }
    kv.lpush('messages', message)
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))
