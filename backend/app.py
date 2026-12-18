from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from flask_socketio import SocketIO
from functools import wraps
import datetime
import csv
import os
import threading
import time

app = Flask(__name__, template_folder='../frontend/templates')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
socketio = SocketIO(app, cors_allowed_origins="*")

pending_calls = []
call_history  = []
missed_calls  = []
ai_calls      = []

# ── Login Credentials ────────────────────────────────
USERS = {
    "admin" : generate_password_hash("admin123"),
    "agent" : generate_password_hash("agent123")
}

# ── Login Required Decorator ─────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ── Log Call to CSV ──────────────────────────────────
def log_call(call):
    file_exists = os.path.isfile('call_logs.csv')
    with open('call_logs.csv', 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'id', 'caller_id', 'transcript',
            'intent', 'confidence', 'timestamp',
            'status', 'notes'
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            'id'         : call['id'],
            'caller_id'  : call['caller_id'],
            'transcript' : call['transcript'],
            'intent'     : call['intent'],
            'confidence' : call['confidence'],
            'timestamp'  : call['timestamp'],
            'status'     : call['status'],
            'notes'      : call['notes']
        })

# ── Log AI-Handled Call to CSV ───────────────────────
def log_ai_call(call):
    file_exists = os.path.isfile('ai_calls.csv')
    with open('ai_calls.csv', 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'id', 'caller_id', 'transcript',
            'ai_reply', 'intent', 'confidence', 'timestamp'
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            'id'         : call['id'],
            'caller_id'  : call['caller_id'],
            'transcript' : call['transcript'],
            'ai_reply'   : call['ai_reply'],
            'intent'     : call['intent'],
            'confidence' : call['confidence'],
            'timestamp'  : call['timestamp']
        })

# ── Save Feedback ────────────────────────────────────
def save_feedback(call):
    if call['status'] != 'Resolved' or not call['notes']:
        return
    file_exists = os.path.isfile('feedback_data.csv')
    with open('feedback_data.csv', 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'question', 'answer', 'intent', 'timestamp'
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            'question'  : call['transcript'],
            'answer'    : call['notes'],
            'intent'    : call['intent'],
            'timestamp' : call['timestamp']
        })
    print(f"Feedback saved for: {call['transcript']}")

# ── Auto Detect Missed Calls ─────────────────────────
MISSED_CALL_TIMEOUT = 60  # seconds

def check_missed_calls():
    while True:
        time.sleep(10)
        now = datetime.datetime.now()
        for call in list(pending_calls):
            if call['status'] == 'Pending':
                try:
                    call_time = datetime.datetime.strptime(
                        call['timestamp'], '%H:%M:%S'
                    ).replace(
                        year=now.year,
                        month=now.month,
                        day=now.day
                    )
                    elapsed = (now - call_time).total_seconds()
                    if elapsed > MISSED_CALL_TIMEOUT:
                        call['status'] = 'Missed'
                        missed_calls.append(call)
                        pending_calls.remove(call)
                        log_call(call)
                        socketio.emit('call_missed', call)
                        print(f"Missed call: {call['caller_id']}")
                except Exception as e:
                    print(f"Error checking missed call: {e}")

missed_thread        = threading.Thread(target=check_missed_calls)
missed_thread.daemon = True
missed_thread.start()

# ── Routes ───────────────────────────────────────────

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username in USERS and check_password_hash(USERS[username], password):
            session['username'] = username
            return redirect(url_for('index'))
        else:
            error = "Invalid username or password. Please try again."
    return render_template('login.html', error=error)

# Logout
@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

# Dashboard
@app.route('/')
@login_required
def index():
    return render_template('index.html', username=session.get('username'))

# Handoff
@app.route('/handoff', methods=['POST'])
def handoff():
    data = request.json
    call = {
        'id'         : len(pending_calls) + len(call_history) + len(missed_calls) + 1,
        'caller_id'  : data.get('caller_id', 'Unknown'),
        'transcript' : data.get('transcript', ''),
        'intent'     : data.get('intent', 'Unknown'),
        'confidence' : data.get('confidence', 0),
        'timestamp'  : datetime.datetime.now().strftime('%H:%M:%S'),
        'status'     : 'Pending',
        'notes'      : ''
    }
    pending_calls.append(call)
    log_call(call)
    socketio.emit('new_call', call)
    return jsonify({'status': 'received', 'call_id': call['id']})

# AI Handoff — logs calls Sara resolved on her own (no human involved)
@app.route('/ai-handoff', methods=['POST'])
def ai_handoff():
    data = request.json
    call = {
        'id'         : len(ai_calls) + 1,
        'caller_id'  : data.get('caller_id', 'Unknown'),
        'transcript' : data.get('transcript', ''),
        'ai_reply'   : data.get('ai_reply', ''),
        'intent'     : data.get('intent', 'Unknown'),
        'confidence' : data.get('confidence', 0),
        'timestamp'  : datetime.datetime.now().strftime('%H:%M:%S')
    }
    ai_calls.append(call)
    log_ai_call(call)
    socketio.emit('new_ai_call', call)
    return jsonify({'status': 'logged'})

# Accept
@app.route('/accept/<int:call_id>', methods=['POST'])
@login_required
def accept_call(call_id):
    for call in pending_calls:
        if call['id'] == call_id:
            call['status'] = 'Accepted'
            socketio.emit('call_accepted', {'call_id': call_id})
            return jsonify({'status': 'accepted'})
    return jsonify({'status': 'not found'}), 404

# Resolve
@app.route('/resolve/<int:call_id>', methods=['POST'])
@login_required
def resolve_call(call_id):
    data = request.json
    for call in pending_calls:
        if call['id'] == call_id:
            call['status'] = 'Resolved'
            call['notes']  = data.get('notes', '')
            call_history.append(call)
            pending_calls.remove(call)
            log_call(call)
            save_feedback(call)
            socketio.emit('call_resolved', call)
            return jsonify({'status': 'resolved'})
    return jsonify({'status': 'not found'}), 404

# Download Logs — Admin Only
@app.route('/download-logs')
@login_required
def download_logs():
    if session.get('username') != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    if os.path.isfile('call_logs.csv'):
        return send_file(
            'call_logs.csv',
            mimetype='text/csv',
            as_attachment=True,
            download_name='call_logs.csv'
        )
    return jsonify({'error': 'No logs found'}), 404

# Download Feedback — Admin Only
@app.route('/download-feedback')
@login_required
def download_feedback():
    if session.get('username') != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    if os.path.isfile('feedback_data.csv'):
        return send_file(
            'feedback_data.csv',
            mimetype='text/csv',
            as_attachment=True,
            download_name='feedback_data.csv'
        )
    return jsonify({'error': 'No feedback found'}), 404

# Download AI Calls — Admin Only
@app.route('/download-ai-calls')
@login_required
def download_ai_calls():
    if session.get('username') != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    if os.path.isfile('ai_calls.csv'):
        return send_file(
            'ai_calls.csv',
            mimetype='text/csv',
            as_attachment=True,
            download_name='ai_calls.csv'
        )
    return jsonify({'error': 'No AI calls found'}), 404

# Missed Calls
@app.route('/missed-calls', methods=['GET'])
@login_required
def get_missed_calls():
    return jsonify(missed_calls)

# History
@app.route('/history', methods=['GET'])
@login_required
def get_history():
    return jsonify(call_history)

# AI Calls — for dashboard load on page refresh
@app.route('/ai-calls', methods=['GET'])
@login_required
def get_ai_calls():
    return jsonify(ai_calls)

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)