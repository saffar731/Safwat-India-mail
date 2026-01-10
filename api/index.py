import os
import uuid
import psycopg2
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from vercel_blob import put
from datetime import datetime

app = Flask(__name__, template_folder='../templates')
app.config['SECRET_KEY'] = 'safwat_ultimate_fix_786'

# --- THE FIX: Using the URL from Environment Variables ---
def get_db():
    # Vercel Settings-la DATABASE_URL update pannunga (Port 6543 string)
    uri = os.environ.get('DATABASE_URL')
    return psycopg2.connect(uri)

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
        print(f"DB Init Error: {e}")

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

# Routes (Register, Login, Send) remain same as before...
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
            flash(f"Registration Error: {str(e)}")
    return render_template('register.html')
