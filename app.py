import sys
import subprocess
import time
import os
import sqlite3
import json
import random
from datetime import datetime, timedelta

# --- 🔧 AUTO-REPAIR BLOCK ---
def install(package):
    print(f"⚙️ Installing '{package}'...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
    except:
        print(f"❌ Failed to install '{package}'. Run terminal as Admin.")

required = {
    'flask': 'flask', 'flask_socketio': 'flask-socketio', 
    'eventlet': 'eventlet', 'flask_login': 'flask-login',
    'werkzeug': 'werkzeug', 'google.generativeai': 'google-generativeai',
    'markdown': 'markdown'
}
for mod, pkg in required.items():
    try: __import__(mod)
    except ImportError: install(pkg)

# --- IMPORTS ---
from flask import Flask, render_template_string, request, redirect, url_for, jsonify
from flask_socketio import SocketIO, emit, join_room
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import google.generativeai as genai

# ==========================================
# ⚙️ CONFIGURATION
GOOGLE_API_KEY = "YOUR_GEMINI_API_KEY"
DB_NAME = "chatflow_final_v3.db"
# ==========================================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'lakshdeep_chatflow_secure'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# AI Setup
HAS_AI = False
if GOOGLE_API_KEY != "YOUR_GEMINI_API_KEY":
    try:
        genai.configure(api_key=GOOGLE_API_KEY)
        model = genai.GenerativeModel('gemini-pro')
        HAS_AI = True
    except: pass

def get_db():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, avatar TEXT, about TEXT DEFAULT 'Using ChatFlow', is_google INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS messages 
                 (id INTEGER PRIMARY KEY, sender TEXT, receiver TEXT, message TEXT, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS stories 
                 (id INTEGER PRIMARY KEY, username TEXT, content TEXT, color TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --- USER CLASS ---
class User(UserMixin):
    def __init__(self, id, username, avatar=None, about=None):
        self.id = id
        self.username = username
        self.avatar = avatar or f"https://api.dicebear.com/9.x/micah/svg?seed={username}"
        self.about = about or "Using ChatFlow"

@login_manager.user_loader
def load_user(uid):
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    if u: return User(u['id'], u['username'], u['avatar'], u['about'])
    return None

# --- UI TEMPLATES (iOS 26 PROFESSIONAL STYLE) ---

LOGIN_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ChatFlow | Login</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        body {
            margin: 0; height: 100vh; display: flex; justify-content: center; align-items: center;
            background: url('https://images.unsplash.com/photo-1614850523459-c2f4c699c52e?q=80&w=2670&auto=format&fit=crop') center/cover;
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", Roboto, sans-serif;
            overflow: hidden;
            flex-direction: column;
        }
        .glass-card {
            width: 420px; padding: 50px; text-align: center;
            background: rgba(20, 20, 30, 0.65); 
            backdrop-filter: blur(40px); -webkit-backdrop-filter: blur(40px);
            border-radius: 30px; 
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 40px 80px rgba(0,0,0,0.5);
            animation: float 6s ease-in-out infinite;
        }
        h1 { color: white; font-weight: 200; font-size: 3rem; margin: 0 0 10px 0; letter-spacing: -1px; }
        p { color: rgba(255,255,255,0.6); margin-bottom: 40px; font-weight: 300; }
        
        .input-group { position: relative; margin-bottom: 20px; }
        .input-group i { position: absolute; left: 20px; top: 18px; color: rgba(255,255,255,0.5); }
        input {
            width: 100%; padding: 18px 20px 18px 50px; 
            background: rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.1);
            border-radius: 18px; color: white; outline: none; box-sizing: border-box; font-size: 1rem;
            transition: 0.3s;
        }
        input:focus { background: rgba(0,0,0,0.5); border-color: #0A84FF; }
        
        button {
            width: 100%; padding: 18px; margin-top: 10px; 
            background: #0A84FF; color: white; border: none; border-radius: 18px; 
            font-weight: 600; font-size: 1.05rem; cursor: pointer; transition: 0.3s;
        }
        button:hover { transform: scale(1.02); background: #0077ED; }
        
        .google-btn {
            background: white; color: #333; margin-top: 15px; display: flex; align-items: center; justify-content: center; gap: 10px;
        }
        .links { margin-top: 25px; color: #0A84FF; cursor: pointer; font-size: 0.9rem; }
        
        .footer-credit {
            position: fixed; bottom: 20px; width: 100%; text-align: center;
            color: rgba(255,255,255,0.3); font-size: 0.85rem; letter-spacing: 2px;
            font-weight: 500; text-transform: uppercase; pointer-events: none;
        }
        
        @keyframes float { 0% { transform: translateY(0px); } 50% { transform: translateY(-10px); } 100% { transform: translateY(0px); } }
        .hidden { display: none; }
    </style>
</head>
<body>
    <div class="glass-card" id="login-box">
        <h1>ChatFlow</h1>
        <p>Professional Workspace</p>
        <form action="/login" method="POST">
            <div class="input-group">
                <i class="fas fa-user"></i>
                <input type="text" name="username" placeholder="Username" required>
            </div>
            <div class="input-group">
                <i class="fas fa-lock"></i>
                <input type="password" name="password" placeholder="Password" required>
            </div>
            <button>Sign In</button>
        </form>
        <button class="google-btn" onclick="window.location.href='/login/google-simulated'">
            <img src="https://upload.wikimedia.org/wikipedia/commons/5/53/Google_%22G%22_Logo.svg" width="20"> Continue with Google
        </button>
        <div class="links" onclick="toggle()">Create New Account</div>
    </div>

    <div class="glass-card hidden" id="register-box">
        <h1>Join ChatFlow</h1>
        <p>Create your ID</p>
        <form action="/register" method="POST">
            <div class="input-group">
                <i class="fas fa-user-plus"></i>
                <input type="text" name="username" placeholder="Choose Username" required>
            </div>
            <div class="input-group">
                <i class="fas fa-key"></i>
                <input type="password" name="password" placeholder="Choose Password" required>
            </div>
            <button style="background: #30D158;">Sign Up</button>
        </form>
        <div class="links" onclick="toggle()" style="color: #ccc;">Back to Login</div>
    </div>

    <div class="footer-credit">CREATER - LAKSHDEEP SAINI</div>

    <script>
        function toggle() {
            document.getElementById('login-box').classList.toggle('hidden');
            document.getElementById('register-box').classList.toggle('hidden');
        }
    </script>
</body>
</html>
"""

APP_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ChatFlow Pro</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <style>
        :root {
            --glass-base: rgba(18, 18, 24, 0.75);
            --glass-border: rgba(255, 255, 255, 0.08);
            --accent: #0A84FF; 
            --text-primary: #FFFFFF;
            --text-secondary: rgba(255, 255, 255, 0.55);
            --msg-sent: linear-gradient(135deg, #0A84FF, #0063CC);
            --msg-received: rgba(255, 255, 255, 0.1);
        }
        
        body {
            margin: 0; height: 100vh; overflow: hidden;
            background: url('https://images.unsplash.com/photo-1614850523459-c2f4c699c52e?q=80&w=2670&auto=format&fit=crop') center/cover;
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
            display: flex; justify-content: center; align-items: center;
        }

        #os-window {
            width: 95vw; height: 90vh; /* Reduced slightly to make room for footer */
            background: var(--glass-base);
            backdrop-filter: blur(50px); -webkit-backdrop-filter: blur(50px);
            border-radius: 32px;
            border: 1px solid var(--glass-border);
            box-shadow: 0 50px 100px rgba(0,0,0,0.6);
            display: flex; overflow: hidden;
        }

        .footer-credit {
            position: fixed; bottom: 15px; width: 100%; text-align: center;
            color: rgba(255,255,255,0.4); font-size: 0.8rem; letter-spacing: 2px;
            font-weight: 600; text-transform: uppercase; pointer-events: none; z-index: 1000;
        }

        /* --- SIDEBAR --- */
        .sidebar {
            width: 340px; background: rgba(0,0,0,0.2);
            border-right: 1px solid var(--glass-border);
            display: flex; flex-direction: column;
        }

        .profile-bar {
            padding: 25px; display: flex; align-items: center; gap: 15px;
            cursor: pointer; transition: 0.2s; border-bottom: 1px solid var(--glass-border);
        }
        .profile-bar:hover { background: rgba(255,255,255,0.05); }
        .my-avatar { width: 50px; height: 50px; border-radius: 16px; object-fit: cover; box-shadow: 0 4px 12px rgba(0,0,0,0.3); }

        .stories-rail {
            padding: 20px; overflow-x: auto; display: flex; gap: 12px; scrollbar-width: none;
        }
        .story-node {
            min-width: 56px; height: 56px; border-radius: 20px; 
            background: linear-gradient(45deg, #0A84FF, #5E5CE6); padding: 2px;
            cursor: pointer; transition: transform 0.2s;
        }
        .story-node:hover { transform: scale(1.08); }
        .story-inner { 
            width: 100%; height: 100%; background: #1c1c1e; border-radius: 18px; 
            display: grid; place-items: center; overflow: hidden;
        }
        .story-inner img { width: 100%; height: 100%; object-fit: cover; }
        .add-btn { font-size: 1.2rem; color: white; }

        .chat-list { flex: 1; overflow-y: auto; padding: 10px; }
        .contact-card {
            display: flex; align-items: center; padding: 15px; margin: 5px 0;
            border-radius: 18px; cursor: pointer; transition: 0.2s; color: var(--text-primary);
        }
        .contact-card:hover, .contact-card.active { background: rgba(255,255,255,0.08); }
        .contact-card img { width: 48px; height: 48px; border-radius: 14px; margin-right: 15px; background: #fff; object-fit: cover; }
        
        /* --- CHAT AREA --- */
        .chat-stage { flex: 1; display: flex; flex-direction: column; position: relative; background: rgba(255,255,255,0.01); }
        
        .chat-header {
            height: 80px; padding: 0 30px; display: flex; align-items: center; justify-content: space-between;
            background: rgba(20, 20, 30, 0.4); border-bottom: 1px solid var(--glass-border);
            backdrop-filter: blur(10px); z-index: 10;
        }
        
        .messages-viewport {
            flex: 1; padding: 30px; overflow-y: auto; display: flex; flex-direction: column; gap: 15px;
        }
        
        .bubble {
            max-width: 65%; padding: 14px 20px; border-radius: 22px;
            font-size: 1rem; line-height: 1.5; color: white; position: relative;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1); animation: popIn 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
        }
        .bubble.sent { align-self: flex-end; background: var(--msg-sent); border-bottom-right-radius: 4px; }
        .bubble.received { align-self: flex-start; background: var(--msg-received); border-bottom-left-radius: 4px; backdrop-filter: blur(10px); }
        
        .input-dock {
            padding: 25px; display: flex; gap: 15px; align-items: center;
            background: rgba(20, 20, 30, 0.4); border-top: 1px solid var(--glass-border);
        }
        .glass-input {
            flex: 1; padding: 16px 24px; border-radius: 24px; border: none;
            background: rgba(255,255,255,0.08); color: white; font-size: 1rem; outline: none;
            transition: background 0.2s;
        }
        .glass-input:focus { background: rgba(255,255,255,0.12); }
        .action-btn {
            width: 52px; height: 52px; border-radius: 50%; border: none;
            background: var(--accent); color: white; font-size: 1.2rem; cursor: pointer;
            display: grid; place-items: center; transition: transform 0.2s;
        }
        .action-btn:hover { transform: scale(1.1); }

        /* --- MODALS --- */
        .modal-overlay {
            position: fixed; top:0; left:0; width:100%; height:100%;
            background: rgba(0,0,0,0.85); backdrop-filter: blur(5px);
            z-index: 999; display: flex; justify-content: center; align-items: center;
        }
        .pro-modal {
            width: 450px; background: #1c1c1e; border-radius: 24px; padding: 30px;
            border: 1px solid #333; position: relative; color: white;
        }
        .close-icon { position: absolute; top: 20px; right: 20px; cursor: pointer; color: #888; }
        .form-ctrl {
            width: 100%; padding: 14px; background: #2c2c2e; border: 1px solid #3a3a3c;
            border-radius: 12px; color: white; margin: 8px 0 20px 0; box-sizing: border-box; font-size: 1rem;
        }
        .btn-primary { width: 100%; padding: 14px; background: var(--accent); border: none; border-radius: 12px; color: white; font-weight: 600; cursor: pointer; }

        @keyframes popIn { from { opacity: 0; transform: scale(0.9) translateY(10px); } to { opacity: 1; transform: scale(1) translateY(0); } }
        .hidden { display: none !important; }
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.15); border-radius: 3px; }
    </style>
</head>
<body>

<div id="os-window">
    <div class="sidebar">
        <div class="profile-bar" onclick="openProfile()">
            <img src="{{ current_user.avatar }}" class="my-avatar">
            <div style="flex:1;">
                <div style="color:white; font-weight:600; font-size:1.1rem;">{{ current_user.username }}</div>
                <div style="color:var(--text-secondary); font-size:0.85rem;">Online</div>
            </div>
            <i class="fas fa-ellipsis-h" style="color:var(--text-secondary);"></i>
        </div>

        <div class="stories-rail" id="stories-rail">
            <div class="story-node" onclick="postStory()">
                <div class="story-inner"><i class="fas fa-plus add-btn"></i></div>
            </div>
            </div>

        <div class="chat-list" id="contact-list">
            <div class="contact-card" onclick="loadChat('AI_BOT', 'ChatFlow AI', 'https://media.tenor.com/N4sZ6qA-qMAAAAAi/cat-typing.gif')">
                <img src="https://media.tenor.com/N4sZ6qA-qMAAAAAi/cat-typing.gif">
                <div>
                    <div style="font-weight:600;">ChatFlow AI</div>
                    <div style="color: #0A84FF; font-size: 0.85rem;">🐱 Typing...</div>
                </div>
            </div>
        </div>
    </div>

    <div class="chat-stage">
        <div id="splash" style="height:100%; display:flex; flex-direction:column; justify-content:center; align-items:center; color:var(--text-secondary);">
            <i class="fas fa-wind" style="font-size: 4rem; margin-bottom: 20px; opacity:0.5;"></i>
            <h2>Welcome to ChatFlow</h2>
            <p>Select a contact to begin</p>
        </div>

        <div id="chat-ui" class="hidden" style="display:flex; flex-direction:column; height:100%;">
            <div class="chat-header">
                <div style="display:flex; align-items:center;">
                    <img id="head-img" src="" style="width:44px; height:44px; border-radius:14px; margin-right:15px; object-fit:cover;">
                    <div>
                        <div id="head-name" style="font-weight:600; font-size:1.1rem; color:white;">User</div>
                        <div style="font-size:0.8rem; color:var(--text-secondary);">Active Now</div>
                    </div>
                </div>
                <div>
                    <i class="fas fa-phone" style="margin-right:20px; color:var(--accent); font-size:1.2rem; cursor:pointer;"></i>
                    <i class="fas fa-video" style="color:var(--accent); font-size:1.2rem; cursor:pointer;"></i>
                </div>
            </div>

            <div class="messages-viewport" id="msg-viewport"></div>

            <div class="input-dock">
                <i class="fas fa-plus-circle" style="color:var(--accent); font-size:1.5rem; cursor:pointer;"></i>
                <input type="text" class="glass-input" id="msg-in" placeholder="Message...">
                <button class="action-btn" onclick="send()"><i class="fas fa-arrow-up"></i></button>
            </div>
        </div>
    </div>
</div>

<div class="footer-credit">CREATER - LAKSHDEEP SAINI</div>

<div id="profile-modal" class="modal-overlay hidden">
    <div class="pro-modal">
        <i class="fas fa-times close-icon" onclick="closeProfile()"></i>
        <h2 style="margin-top:0;">Edit Profile</h2>
        
        <label>Profile Picture URL</label>
        <input type="text" id="edit-avatar" class="form-ctrl" placeholder="https://...">
        
        <label>Bio / Status</label>
        <input type="text" id="edit-about" class="form-ctrl" placeholder="What's on your mind?">
        
        <button class="btn-primary" onclick="saveProfile()">Save Changes</button>
        <div style="text-align:center; margin-top:15px;">
            <a href="/logout" style="color:#FF453A; text-decoration:none; font-size:0.9rem;">Sign Out</a>
        </div>
    </div>
</div>

<div id="story-viewer" class="modal-overlay hidden" onclick="this.classList.add('hidden')">
    <div style="text-align:center; max-width:500px;">
        <div id="story-content" style="font-size:2.5rem; color:white; font-weight:300; margin-bottom:30px;"></div>
        <div style="width:100%; height:4px; background:rgba(255,255,255,0.2); border-radius:2px;">
            <div id="story-progress" style="height:100%; background:white; width:0%;"></div>
        </div>
    </div>
</div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
<script>
    const socket = io();
    const myUser = "{{ current_user.username }}";
    let activeChat = null;

    // --- INITIAL LOAD ---
    fetch('/api/users').then(r=>r.json()).then(users => {
        const list = document.getElementById('contact-list');
        users.forEach(u => {
            if(u.username === myUser) return;
            const div = document.createElement('div');
            div.className = 'contact-card';
            div.onclick = () => loadChat(u.username, u.username, u.avatar);
            div.innerHTML = `
                <img src="${u.avatar}">
                <div>
                    <div style="font-weight:600;">${u.username}</div>
                    <div style="color:var(--text-secondary); font-size:0.85rem;">${u.about}</div>
                </div>`;
            list.appendChild(div);
        });
    });

    // --- CHAT LOGIC ---
    function loadChat(uid, name, img) {
        activeChat = uid;
        document.getElementById('splash').classList.add('hidden');
        document.getElementById('chat-ui').classList.remove('hidden');
        document.getElementById('head-name').innerText = name;
        document.getElementById('head-img').src = img;
        document.getElementById('msg-viewport').innerHTML = '';

        if(uid !== 'AI_BOT') {
            socket.emit('join_room', {room: uid});
            fetch(`/api/history/${uid}`).then(r=>r.json()).then(data => {
                data.forEach(m => addMsg(m.text, m.sender===myUser?'sent':'received'));
            });
        } else {
            addMsg("Hello! I am ChatFlow AI. I can write code, answer questions, and help you! 🐱", 'received');
        }
    }

    function send() {
        const inp = document.getElementById('msg-in');
        const txt = inp.value;
        if(!txt) return;
        
        addMsg(txt, 'sent');
        inp.value = '';
        
        if(activeChat === 'AI_BOT') socket.emit('ai_chat', {text: txt});
        else socket.emit('private_msg', {to: activeChat, text: txt});
    }

    socket.on('msg_receive', d => { if(activeChat === d.sender) addMsg(d.text, 'received'); });
    socket.on('ai_reply', d => { if(activeChat === 'AI_BOT') addMsg(d.text, 'received', true); });

    function addMsg(txt, type, md=false) {
        const box = document.getElementById('msg-viewport');
        const div = document.createElement('div');
        div.className = `bubble ${type}`;
        if(md) div.innerHTML = marked.parse(txt);
        else div.innerText = txt;
        box.appendChild(div);
        box.scrollTop = box.scrollHeight;
    }

    // --- STORIES ---
    function refreshStories() {
        fetch('/api/stories').then(r=>r.json()).then(stories => {
            const rail = document.getElementById('stories-rail');
            while(rail.children.length > 1) rail.removeChild(rail.lastChild);
            stories.forEach(s => {
                const node = document.createElement('div');
                node.className = 'story-node';
                node.innerHTML = `<div class="story-inner"><img src="https://ui-avatars.com/api/?name=${s.username}&background=random"></div>`;
                node.onclick = () => showStory(s);
                rail.appendChild(node);
            });
        });
    }
    refreshStories();
    socket.on('new_story', refreshStories);

    function postStory() {
        const t = prompt("Add to Story:");
        if(t) {
            socket.emit('post_story', {content: t, color: '#0A84FF'});
            setTimeout(refreshStories, 500);
        }
    }
    function showStory(s) {
        document.getElementById('story-viewer').classList.remove('hidden');
        document.getElementById('story-content').innerText = s.content;
        const bar = document.getElementById('story-progress');
        bar.style.width = '0%';
        setTimeout(()=>bar.style.width='100%', 50);
        setTimeout(()=>document.getElementById('story-viewer').classList.add('hidden'), 3000);
    }

    // --- PROFILE ---
    function openProfile() {
        document.getElementById('profile-modal').classList.remove('hidden');
        document.getElementById('edit-avatar').value = "{{ current_user.avatar }}";
        document.getElementById('edit-about').value = "{{ current_user.about }}";
    }
    function closeProfile() { document.getElementById('profile-modal').classList.add('hidden'); }
    
    function saveProfile() {
        const av = document.getElementById('edit-avatar').value;
        const ab = document.getElementById('edit-about').value;
        fetch('/api/update_profile', {
            method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify({avatar: av, about: ab})
        }).then(() => location.reload());
    }

    document.getElementById('msg-in').addEventListener('keypress', e => { if(e.key==='Enter') send(); });
</script>
</body>
</html>
"""

# --- ROUTES ---
@app.route('/')
@login_required
def index(): return render_template_string(APP_HTML)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
        conn.close()
        if user and (user['is_google']==1 or check_password_hash(user['password'], p)):
            login_user(User(user['id'], user['username'], user['avatar'], user['about']), remember=True)
            return redirect(url_for('index'))
    return render_template_string(LOGIN_HTML)

@app.route('/login/google-simulated')
def google_sim():
    email = "judge@chatflow.com"
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE username=?", (email,)).fetchone()
    if not u:
        conn.execute("INSERT INTO users (username, password, avatar, is_google) VALUES (?, ?, ?, 1)",
                     (email, "mock", "https://api.dicebear.com/9.x/micah/svg?seed=Judge"))
        conn.commit()
        u = conn.execute("SELECT * FROM users WHERE username=?", (email,)).fetchone()
    conn.close()
    login_user(User(u['id'], u['username'], u['avatar'], u['about']), remember=True)
    return redirect(url_for('index'))

@app.route('/register', methods=['POST'])
def register():
    try:
        pw = generate_password_hash(request.form['password'])
        conn = get_db()
        conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", (request.form['username'], pw))
        conn.commit()
        conn.close()
        return redirect(url_for('login'))
    except: return "User exists"

@app.route('/logout')
def logout(): logout_user(); return redirect(url_for('login'))

@app.route('/api/users')
@login_required
def get_users_api():
    conn = get_db()
    users = conn.execute("SELECT username, avatar, about FROM users").fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])

@app.route('/api/history/<target>')
@login_required
def get_hist(target):
    me = current_user.username
    conn = get_db()
    msgs = conn.execute("SELECT * FROM messages WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)", (me,target,target,me)).fetchall()
    conn.close()
    return jsonify([{'sender': m['sender'], 'text': m['message']} for m in msgs])

@app.route('/api/update_profile', methods=['POST'])
@login_required
def update_profile():
    d = request.json
    conn = get_db()
    conn.execute("UPDATE users SET avatar=?, about=? WHERE username=?", (d['avatar'], d['about'], current_user.username))
    conn.commit()
    conn.close()
    return "OK"

@app.route('/api/stories')
def get_stories_api():
    conn = get_db()
    s = conn.execute("SELECT * FROM stories ORDER BY id DESC LIMIT 10").fetchall()
    conn.close()
    return jsonify([dict(i) for i in s])

# --- SOCKETS ---
@socketio.on('join_room')
def on_join(d): join_room(current_user.username)

@socketio.on('private_msg')
def on_msg(d):
    conn = get_db()
    conn.execute("INSERT INTO messages (sender, receiver, message, timestamp) VALUES (?, ?, ?, ?)",
                 (current_user.username, d['to'], d['text'], str(datetime.now())))
    conn.commit()
    conn.close()
    emit('msg_receive', {'sender': current_user.username, 'text': d['text']}, room=d['to'])

@socketio.on('ai_chat')
def on_ai(d):
    resp = "Meow! I am offline (Check API Key)."
    if HAS_AI:
        try: resp = model.generate_content(f"You are ChatFlow AI, a cute and professional assistant. Answer this: {d['text']}").text
        except: pass
    emit('ai_reply', {'text': resp})

@socketio.on('post_story')
def on_story(d):
    conn = get_db()
    conn.execute("INSERT INTO stories (username, content, color, timestamp) VALUES (?, ?, ?, ?)",
                 (current_user.username, d['content'], d['color'], str(datetime.now())))
    conn.commit()
    conn.close()
    emit('new_story', broadcast=True)

if __name__ == '__main__':
    print("🚀 ChatFlow Pro (Final) Running: http://localhost:5000")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)