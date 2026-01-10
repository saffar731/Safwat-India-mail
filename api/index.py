import os
import uuid
import psycopg2
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_ultimate_fix_2026'

# --- THE DATABASE CONNECTION ---
def get_db():
    # This looks for the "DATABASE_URL" you set in Vercel Settings
    db_url = os.environ.get('DATABASE_URL')
    if not db_url:
        raise ValueError("DATABASE_URL variable is missing in Vercel Settings!")
    return psycopg2.connect(db_url)

# Initialize Tables (Creates users and messages tables in Supabase)
def init_db():
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE, password TEXT)')
        cur.execute('CREATE TABLE IF NOT EXISTS messages (id SERIAL PRIMARY KEY, sender TEXT, recipient TEXT, subject TEXT, body TEXT, file_url TEXT, time_display TEXT, timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Database Init Error: {e}")

# This runs every time the serverless function starts
init_db()

login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, user_id, email):
        self.id = user_id
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT id, email FROM users WHERE id = %s', (user_id,))
        data = cur.fetchone()
        cur.close()
        conn.close()
        return User(data[0], data[1]) if data else None
    except:
        return None

@app.route('/')
@login_required
def dashboard():
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT sender, subject, body, file_url, time_display FROM messages WHERE recipient = %s ORDER BY timestamp DESC', (current_user.email,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        emails = [{"sender": r[0], "subject": r[1], "body": r[2], "file_url": r[3], "time": r[4]} for r in rows]
        return render_template('dashboard.html', emails=emails)
    except Exception as e:
        return f"Dashboard Error: {e}"

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username').lower().strip()
        email = f"{username}@safwatindia.com"
        pwd = generate_password_hash(request.form.get('password'))
        uid = str(uuid.uuid4())
        
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute('INSERT INTO users (id, email, password) VALUES (%s, %s, %s)', (uid, email, pwd))
            conn.commit()
            cur.close()
            conn.close()
            return redirect(url_for('login'))
        except Exception as e:
            flash(f"Database Error: {str(e)}")
            return redirect(url_for('register'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').lower().strip()
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute('SELECT id, email, password FROM users WHERE email = %s', (email,))
            user_data = cur.fetchone()
            cur.close()
            conn.close()
            if user_data and check_password_hash(user_data[2], request.form.get('password')):
                login_user(User(user_data[0], user_data[1]), remember=True)
                return redirect(url_for('dashboard'))
        except Exception as e:
            flash(f"Login Error: {e}")
        flash("Invalid login details")
    return render_template('login.html')

@app.route('/send', methods=['POST'])
@login_required
def send_mail():
    file = request.files.get('attachment')
    f_url = None
    if file and file.filename != '':
        # Requires 'safwat' blob token in Vercel Env Variables
        blob = put(file.filename, file.read(), {"access": "public", "token": os.environ.get('safwat')})
        f_url = blob['url']
    
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('INSERT INTO messages (sender, recipient, subject, body, file_url, time_display) VALUES (%s, %s, %s, %s, %s, %s)',
                    (current_user.email, request.form.get('recipient').strip(), request.form.get('subject'), 
                     request.form.get('body'), f_url, datetime.now().strftime("%d %b, %H:%M")))
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        flash(f"Send Error: {e}")
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))
