# Face Recognition Attendance System with Admin Panel

This project implements a face recognition-based attendance system with an admin panel for professors to manage student attendance records.

## Features

- **Face Recognition Attendance**: Automatically logs student attendance using face recognition.
- **Admin Panel**: Web interface for professors to view, filter, and edit attendance status.
- **User Authentication**: Role-based access with login for professors and admins.
- **Data Integrity**: Validation and logging of changes for accountability.
- **Accessibility**: Responsive design with accessibility features.

## Installation

1. Ensure Python 3.7+ is installed.
2. Clone or download the project.
3. Create and activate virtual environment:
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
4. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
   Or manually:
   ```
   pip install flask flask-login opencv-python face-recognition pandas
   ```

## Usage

### Running the Face Recognition System

To start the attendance logging via webcam:
```
python main.py
```
Press 'q' to quit.

### Running the Admin Panel

To start the web admin panel:
```
python admin.py
```
Open http://127.0.0.1:5000 in your browser.

Login credentials:
- Username: `professor` or `admin`, Password: `password`

### Admin Panel Features

- **Login**: Secure access with role-based permissions.
- **View Records**: Display all attendance records in a table.
- **Filter**: Search by student name or date.
- **Edit Status**: Change attendance status to 'Present' or 'Absent' with confirmation.
- **Change Logging**: All modifications are logged for accountability.
- **Responsive Design**: Works on desktop and mobile devices.

## Data Files

- `attendance.csv`: Stores attendance records.
- `change_log.csv`: Logs all changes made via the admin panel.
- `known_faces/`: Directory containing student face images.

## Security Notes

- Change default passwords in production.
- Use HTTPS in production.
- Implement proper user management and database.
- Ensure compliance with data protection regulations.

## Development

- The face recognition uses the `face_recognition` library.
- Web interface built with Flask.
- Templates use Jinja2 for rendering.