import os
import uuid
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from upstash_redis import Redis
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_ultra_fixed_786'

# Connection to Vercel KV
# Vercel automatically provides KV_REST_API_URL and KV_REST_API_TOKEN
redis = Redis.from_env()

login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, user_data):
        self.id = user_data.get('id')
        self.email = user_data.get('email')

@login_manager.user_loader
def load_user(user_id):
    user_data = redis.hget('users', user_id)
    return User(user_data) if user_data else None

@app.route('/')
@login_required
def dashboard():
    all_msgs = redis.lrange('messages', 0, -1) or []
    inbox = [m for m in all_msgs if m['recipient'] == current_user.email]
    return render_template('dashboard.html', emails=inbox)

@app.route('/sent')
@login_required
def sent():
    all_msgs = redis.lrange('messages', 0, -1) or []
    outbox = [m for m in all_msgs if m['sender'] == current_user.email]
    return render_template('sent.html', emails=outbox)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        
        if redis.hget('email_to_id', email):
            flash("ID already exists!")
            return redirect(url_for('register'))
        
        user_id = str(uuid.uuid4())
        user_data = {
            "id": user_id,
            "email": email,
            "password": generate_password_hash(request.form.get('password'))
        }
        redis.hset('users', user_id, user_data)
        redis.hset('email_to_id', email, user_id)
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').lower().strip()
        user_id = redis.hget('email_to_id', email)
        if user_id:
            user_data = redis.hget('users', user_id)
            if user_data and check_password_hash(user_data['password'], request.form.get('password')):
                login_user(User(user_data), remember=True)
                return redirect(url_for('dashboard'))
        flash("Invalid Login Details")
    return render_template('login.html')

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    file = request.files.get('attachment')
    file_url = None
    if file and file.filename != '':
        # Using your 'safwat' token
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
        "time": datetime.now().strftime("%d %b, %H:%M")
    }
    redis.lpush('messages', message)
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))
