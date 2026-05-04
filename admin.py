from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import pandas as pd
import os
import pickle
from datetime import datetime
import logging

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this to a secure key

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

ATTENDANCE_FILE = "attendance.csv"
CHANGE_LOG_FILE = "change_log.csv"
ENCODINGS_FILE = "encodings.pkl"

def get_registered_names():
    if os.path.exists(ENCODINGS_FILE):
        with open(ENCODINGS_FILE, "rb") as f:
            data = pickle.load(f)
        return data.get("names", [])
    return []

# Simple user class for demo
class User(UserMixin):
    def __init__(self, id, username, password, role):
        self.id = id
        self.username = username
        self.password = password
        self.role = role

# Dummy users - in real app, use database
users = {
    'admin': User(1, 'admin', 'password', 'admin'),
    'professor': User(2, 'professor', 'password', 'professor')
}

@login_manager.user_loader
def load_user(user_id):
    for user in users.values():
        if user.id == int(user_id):
            return user
    return None

def load_attendance():
    if os.path.exists(ATTENDANCE_FILE):
        return pd.read_csv(ATTENDANCE_FILE)
    return pd.DataFrame(columns=["Name", "Date", "FirstSeen", "LastSeen", "Detections", "Status"])

def save_attendance(df):
    df.to_csv(ATTENDANCE_FILE, index=False)

def log_change(user, student_name, date, old_status, new_status):
    log_df = pd.DataFrame([[datetime.now().isoformat(), user.username, student_name, date, old_status, new_status]],
                          columns=["Timestamp", "User", "Student", "Date", "Old_Status", "New_Status"])
    if os.path.exists(CHANGE_LOG_FILE):
        existing = pd.read_csv(CHANGE_LOG_FILE)
        log_df = pd.concat([existing, log_df], ignore_index=True)
    log_df.to_csv(CHANGE_LOG_FILE, index=False)

@app.route('/')
@login_required
def index():
    if current_user.role != 'professor' and current_user.role != 'admin':
        return redirect(url_for('login'))
    return redirect(url_for('attendance'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = users.get(username)
        if user and user.password == password:
            login_user(user)
            return redirect(url_for('attendance'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/attendance', methods=['GET', 'POST'])
@login_required
def attendance():
    if current_user.role not in ['professor', 'admin']:
        return redirect(url_for('login'))

    df = load_attendance()
    filter_name = request.args.get('name', '')
    filter_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))

    # If post, handle update first
    if request.method == 'POST':
        student_name = request.form.get('student_name', '').strip()
        date = request.form.get('date', '').strip()
        new_status = request.form.get('status', '').strip()

        if not student_name or not date or new_status not in ['Present', 'Absent']:
            flash('Invalid input data')
        else:
            record = df[(df['Name'] == student_name) & (df['Date'] == date)]
            if not record.empty:
                idx = record.index[0]
                old_status = df.at[idx, 'Status']
                df.at[idx, 'Status'] = new_status
                try:
                    save_attendance(df)
                    log_change(current_user, student_name, date, old_status, new_status)
                    flash(f'Updated {student_name} status to {new_status}')
                except Exception as e:
                    flash('Error saving changes')
            else:
                # Create new record if it doesn't exist
                new_entry = pd.DataFrame([[student_name, date, "", "", 0, new_status]], columns=["Name", "Date", "FirstSeen", "LastSeen", "Detections", "Status"])
                df = pd.concat([df, new_entry], ignore_index=True)
                save_attendance(df)
                log_change(current_user, student_name, date, "N/A", new_status)
                flash(f'Created record for {student_name} as {new_status}')

    # Filter and augment with all registered names for the selected date
    registered_names = get_registered_names()
    
    # Filter by date for display
    display_df = df[df['Date'] == filter_date].copy() if not df.empty else pd.DataFrame(columns=df.columns)
    
    # Ensure all registered names are present for the selected date
    existing_names = display_df['Name'].tolist() if not display_df.empty else []
    missing_names = [name for name in registered_names if name not in existing_names]
    
    if missing_names and filter_date:
        for name in missing_names:
            new_row = {col: "" for col in df.columns}
            new_row.update({"Name": name, "Date": filter_date, "Status": "Absent", "Detections": 0})
            display_df = pd.concat([display_df, pd.DataFrame([new_row])], ignore_index=True)

    # Apply name filter if provided
    if filter_name and not display_df.empty:
        display_df = display_df[display_df['Name'].str.contains(filter_name, case=False, na=False)]

    # Add display status
    if not display_df.empty:
        display_df['Display_Status'] = display_df['Status'].apply(lambda x: 'Present' if x in ['Logged In', 'Logged Out', 'Present'] else ('Absent' if x == 'Absent' else 'Absent'))
    else:
        display_df['Display_Status'] = []

    return render_template('attendance.html', records=display_df.to_dict('records'), filter_name=filter_name, filter_date=filter_date)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)