import os
import uuid
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from pymongo import MongoClient
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_india_mongo_2026'

# --- MongoDB Atlas Connection ---
# Make sure you add MONGO_URI to your Vercel Environment Variables
client = MongoClient(os.environ.get('MONGO_URI'))
db = client['safwat_mail_system']
users_col = db['users']
messages_col = db['messages']

login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.email = user_data['email']

@login_manager.user_loader
def load_user(user_id):
    user_data = users_col.find_one({"_id": user_id})
    return User(user_data) if user_data else None

@app.route('/')
@login_required
def dashboard():
    # Fetch messages received by current user
    inbox = list(messages_col.find({"recipient": current_user.email}).sort("timestamp", -1))
    return render_template('dashboard.html', emails=inbox)

@app.route('/sent')
@login_required
def sent():
    # Fetch messages sent by current user
    outbox = list(messages_col.find({"sender": current_user.email}).sort("timestamp", -1))
    return render_template('sent.html', emails=outbox)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        
        if users_col.find_one({"email": email}):
            flash("This ID is already taken!")
            return redirect(url_for('register'))
        
        user_id = str(uuid.uuid4())
        users_col.insert_one({
            "_id": user_id,
            "email": email,
            "password": generate_password_hash(request.form.get('password'))
        })
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').lower().strip()
        user_data = users_col.find_one({"email": email})
        
        if user_data and check_password_hash(user_data['password'], request.form.get('password')):
            login_user(User(user_data), remember=True)
            return redirect(url_for('dashboard'))
        flash("Invalid Login Credentials")
    return render_template('login.html')

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    file = request.files.get('attachment')
    file_url = None
    if file and file.filename != '':
        # Use the 'safwat' token from Environment Variables
        blob = put(file.filename, file.read(), {
            "access": "public", 
            "token": os.environ.get('safwat')
        })
        file_url = blob['url']

    messages_col.insert_one({
        "sender": current_user.email,
        "recipient": request.form.get('recipient').lower().strip(),
        "subject": request.form.get('subject'),
        "body": request.form.get('body'),
        "file_url": file_url,
        "timestamp": datetime.now(),
        "time_display": datetime.now().strftime("%d %b, %H:%M")
    })
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))
