import cv2
import face_recognition
import os
import numpy as np
import pandas as pd
import pickle
from datetime import datetime

KNOWN_FACES_DIR = "known_faces"
ATTENDANCE_FILE = "attendance.csv"
ENCODINGS_FILE = "encodings.pkl"


class AttendanceLogger:
    def __init__(self, path):
        self.path = path
        self.columns = ["Name", "Date", "FirstSeen", "LastSeen", "Detections", "Status"]
        if os.path.exists(path) and os.path.getsize(path) > 0:
            self.data = pd.read_csv(path)
            for column in self.columns:
                if column not in self.data.columns:
                    self.data[column] = "" if column not in ["Detections", "Status"] else ("Logged Out" if column == "Status" else 0)
            self.data = self.data[self.columns]
        else:
            self.data = pd.DataFrame(columns=self.columns)
            self.persist()
        self.data["Detections"] = pd.to_numeric(self.data["Detections"], errors="coerce").fillna(0).astype(int)
        self.memory = {}
        self.absent_timeout = 30 * 60  # 30 minutes in seconds

    def mark(self, name):
        now = datetime.now()
        last_snapshot = self.memory.get(name)
        if last_snapshot and (now - last_snapshot).total_seconds() < 5:
            return "Welcome back", last_snapshot.strftime("%H:%M:%S")
        self.memory[name] = now
        date_value = now.date().isoformat()
        time_value = now.strftime("%H:%M:%S")
        record = self.data[(self.data["Name"] == name) & (self.data["Date"] == date_value)]
        if record.empty:
            entry = pd.DataFrame([[name, date_value, time_value, "", 1, "Logged In"]], columns=self.columns)
            self.data = pd.concat([self.data, entry], ignore_index=True)
            status = "Logged In"
        else:
            idx = record.index[0]
            current_status = self.data.at[idx, "Status"]
            detections = int(self.data.at[idx, "Detections"])
            self.data.at[idx, "Detections"] = detections + 1
            last_seen_source = self.data.at[idx, "LastSeen"] if self.data.at[idx, "LastSeen"] else self.data.at[idx, "FirstSeen"]
            mark_absent = False
            if last_seen_source and current_status not in ["Present", "Absent"]:
                try:
                    last_seen_time = datetime.strptime(f"{self.data.at[idx, 'Date']} {last_seen_source}", "%Y-%m-%d %H:%M:%S")
                    mark_absent = (now - last_seen_time).total_seconds() > self.absent_timeout
                except ValueError:
                    mark_absent = False
            if mark_absent:
                self.data.at[idx, "LastSeen"] = time_value
                self.data.at[idx, "Status"] = "Absent"
                status = "Absent"
            elif current_status == "Logged In":
                self.data.at[idx, "LastSeen"] = time_value
                self.data.at[idx, "Status"] = "Logged Out"
                status = "Logged Out"
            elif current_status == "Logged Out":
                status = "Welcome back"
            else:
                status = "Welcome back"
        self.persist()
        return status, time_value

    def check_absent(self):
        now = datetime.now()
        warnings = []
        for idx, row in self.data.iterrows():
            if row["Status"] == "Logged In" and row["Status"] not in ["Present", "Absent"]:
                last_seen_str = row["LastSeen"] if row["LastSeen"] else row["FirstSeen"]
                last_seen = datetime.strptime(f"{row['Date']} {last_seen_str}", "%Y-%m-%d %H:%M:%S")
                if (now - last_seen).total_seconds() > self.absent_timeout:
                    self.data.at[idx, "Status"] = "Absent"
                    warnings.append(row["Name"])
        if warnings:
            self.persist()
        return warnings

    def persist(self):
        self.data.sort_values(["Date", "Name", "FirstSeen"], inplace=True)
        self.data.reset_index(drop=True, inplace=True)
        self.data.to_csv(self.path, index=False)


def format_name(value):
    return value.replace("_", " ").title()


def load_known_faces():
    if os.path.exists(ENCODINGS_FILE):
        with open(ENCODINGS_FILE, "rb") as f:
            data = pickle.load(f)
        return data["encodings"], data["names"]
    
    encodings = []
    names = []
    if not os.path.isdir(KNOWN_FACES_DIR):
        return encodings, names
    for file_name in sorted(os.listdir(KNOWN_FACES_DIR)):
        file_path = os.path.join(KNOWN_FACES_DIR, file_name)
        if not os.path.isfile(file_path):
            continue
        image = cv2.imread(file_path)
        if image is None:
            continue
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        face_encodings = face_recognition.face_encodings(rgb_image, num_jitters=5, model="large")
        if not face_encodings:
            continue
        encodings.append(face_encodings[0])
        names.append(os.path.splitext(file_name)[0])
    
    # Save encodings for next time
    with open(ENCODINGS_FILE, "wb") as f:
        pickle.dump({"encodings": encodings, "names": names}, f)
        
    return encodings, names


def announce(names):
    if not names:
        print("No familiar faces yet. Place images inside known_faces to get started.")
    elif len(names) == 1:
        print(f"Ready to greet {format_name(names[0])}.")
    else:
        friendly_names = ", ".join(format_name(name) for name in names)
        print(f"Ready to greet {friendly_names}.")


def match_face(known_encodings, known_names, encoding, tolerance=0.45):
    if not known_encodings:
        return None
    distances = face_recognition.face_distance(known_encodings, encoding)
    if not len(distances):
        return None
    best_index = np.argmin(distances)
    if distances[best_index] <= tolerance:
        return known_names[best_index]
    return None


def create_capture():
    capture = cv2.VideoCapture(0)
    if not capture.isOpened():
        raise RuntimeError("Unable to access the webcam.")
    return capture


def main():
    known_encodings, known_names = load_known_faces()
    announce(known_names)
    logger = AttendanceLogger(ATTENDANCE_FILE)
    capture = create_capture()
    last_check = datetime.now()
    try:
        while True:
            success, frame = capture.read()
            if not success:
                continue
            now = datetime.now()
            if (now - last_check).total_seconds() > 60:  # Check for absent every minute
                absent_names = logger.check_absent()
                if absent_names:
                    print(f"Warning: {', '.join(absent_names)} marked as absent due to no logout.")
                last_check = now
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_small)
            face_encodings = face_recognition.face_encodings(rgb_small, face_locations)
            for encoding, location in zip(face_encodings, face_locations):
                name = match_face(known_encodings, known_names, encoding)
                top, right, bottom, left = location
                top *= 4
                right *= 4
                bottom *= 4
                left *= 4
                label_color = (48, 209, 88) if name else (255, 69, 58)
                cv2.rectangle(frame, (left, top), (right, bottom), label_color, 2)
                label_y = top - 10
                if label_y < 25:
                    label_y = top + 25
                message_y = bottom + 25
                if message_y > frame.shape[0] - 10:
                    message_y = bottom - 10
                if name:
                    status, time_value = logger.mark(name)
                    display_name = format_name(name)
                    greeting = f"{status}, {display_name}!"
                    detail = f"Logged at {time_value}"
                   
                    record = logger.data[(logger.data["Name"] == name) & (logger.data["Date"] == now.date().isoformat())]
                    if not record.empty and record.iloc[0]["Status"] == "Absent":
                        detail += " (Absent - No logout)"
                else:
                    greeting = "Hello, friend!"
                    detail = "Please introduce yourself"
                cv2.putText(frame, greeting, (left, label_y), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)
                cv2.putText(frame, detail, (left, message_y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            cv2.imshow("Attendance", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
    finally: 
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
