# app/server.py
import os
import threading
import time
import pickle
import json
from datetime import datetime, date

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import mysql.connector

# recognition imports
import cv2
import mediapipe as mp

# local helpers (enroll_orb.py)
from enroll_orb import build_known, IMAGES_DIR, KNOWN_PATH

# ---------- CONFIG ----------
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': "6303017992Sam_",
    'database': 'face_attendance'
}
CAMERA_INDEX = 0
ATTENDANCE_THROTTLE_SECONDS = 60 * 5 # 5 minutes throttle
# ----------------------------

app = Flask(__name__, static_folder='../frontend/dist', static_url_path='/')
CORS(app)

# Global State
latest = {
    'timestamp': None,
    'detections': []
}
DB_ONLINE = False
outputFrame = None
lock = threading.Lock()

# ensure data directories exist
# ensure data directories exist
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, '..', 'data')
os.makedirs(os.path.join(DATA_DIR, 'images'), exist_ok=True)

# Frontend Dist Path
DIST_DIR = os.path.join(ROOT, '..', 'frontend', 'dist')

# Initialize Flask with absolute path to dist
print(f"📂 Static Folder (DIST_DIR): {DIST_DIR}")
if os.path.exists(DIST_DIR):
    print("✅ DIST_DIR exists")
else:
    print("❌ DIST_DIR does NOT exist!")

app = Flask(__name__, static_folder=DIST_DIR)
CORS(app)
def check_db_connection():
    global DB_ONLINE
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        conn.close()
        DB_ONLINE = True
        print("✅ Database Connected Successfully.")
    except mysql.connector.Error as err:
        DB_ONLINE = False
        print(f"⚠️ Database Connection Failed: {err}")
        print("⚠️ System running in OFFLINE MODE. Attendance will not be saved to DB.")

def get_db():
    if not DB_ONLINE:
        return None
    return mysql.connector.connect(**DB_CONFIG)

# ---------------- API ROUTES ----------------

@app.route('/api/login', methods=['POST'])
def login():
    if not DB_ONLINE:
        # Fallback for offline mode testing
        data = request.json
        if data.get('username') == 'admin' and data.get('password') == 'admin123':
             return jsonify({'success': True, 'user': {'username': 'admin (offline)'}})
        return jsonify({'success': False, 'message': 'DB Offline & Invalid Default Creds'}), 401

    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    try:
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM admins WHERE username = %s AND password_hash = %s", (username, password))
        admin = cur.fetchone()
        conn.close()
        
        if admin:
            return jsonify({'success': True, 'user': {'username': admin['username']}})
        else:
            return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/employees', methods=['GET', 'POST'])
def manage_employees():
    if not DB_ONLINE:
        return jsonify([]) if request.method == 'GET' else jsonify({'error': 'DB Offline'}), 503

    if request.method == 'GET':
        try:
            conn = get_db()
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT * FROM employees ORDER BY created_at DESC")
            employees = cur.fetchall()
            conn.close()
            return jsonify(employees)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    elif request.method == 'POST':
        name = request.form.get('name')
        emp_id = request.form.get('employee_id')
        dept = request.form.get('department')
        desig = request.form.get('designation')
        email = request.form.get('email')
        f = request.files.get('file')
        
        if not f or not name or not emp_id:
            return jsonify({'error': 'Missing required fields'}), 400
            
        safe_name = name.strip().replace(' ', '_')
        ext = os.path.splitext(f.filename)[1] or '.jpg'
        filename = f"{emp_id}_{safe_name}{ext}"
        save_path = os.path.join(DATA_DIR, 'images', filename)
        f.save(save_path)
        
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO employees (name, employee_id, department, designation, email, image_path)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (name, emp_id, dept, desig, email, save_path))
            conn.commit()
            conn.close()
            build_known()
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

@app.route('/api/employees/<int:id>', methods=['PUT', 'DELETE'])
def employee_operations(id):
    if not DB_ONLINE: return jsonify({'error': 'DB Offline'}), 503

    if request.method == 'DELETE':
        try:
            conn = get_db()
            cur = conn.cursor(dictionary=True)
            # Get image path to delete file
            cur.execute("SELECT image_path FROM employees WHERE id = %s", (id,))
            emp = cur.fetchone()
            
            if emp and emp['image_path'] and os.path.exists(emp['image_path']):
                os.remove(emp['image_path'])
            
            cur.execute("DELETE FROM employees WHERE id = %s", (id,))
            conn.commit()
            conn.close()
            build_known()
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    elif request.method == 'PUT':
        data = request.json
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("""
                UPDATE employees 
                SET name=%s, employee_id=%s, department=%s, designation=%s, email=%s
                WHERE id=%s
            """, (data['name'], data['employee_id'], data['department'], data['designation'], data['email'], id))
            conn.commit()
            conn.close()
            # Note: If name/ID changes, we might need to rename the file to keep consistency, 
            # but for now we'll leave the file as is to avoid complexity. 
            # A full re-enrollment (delete + add) is better for name changes.
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

@app.route('/api/attendance/daily', methods=['GET'])
def daily_attendance():
    if not DB_ONLINE:
        return jsonify([])
        
    try:
        today = date.today()
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT a.*, e.name, e.department, e.image_path
            FROM attendance a 
            JOIN employees e ON a.employee_id = e.id 
            WHERE a.date = %s
        """, (today,))
        records = cur.fetchall()
        conn.close()
        
        for r in records:
            # Format Times
            if r['first_in']: r['first_in'] = str(r['first_in'])
            if r['last_seen']: r['last_seen'] = str(r['last_seen'])
            if r['date']: r['date'] = str(r['date'])
            
            # Calculate Work/Break
            # total_work_seconds is from DB
            work_sec = r.get('total_work_seconds', 0)
            
            # Break = (last_seen - first_in) - work
            # This is an approximation. 
            # Better: If we trust total_work_seconds, we can just display that.
            # But user asked for Break Time.
            # Let's calculate duration first.
            try:
                fmt = "%H:%M:%S"
                t1 = datetime.strptime(r['first_in'], fmt)
                t2 = datetime.strptime(r['last_seen'], fmt)
                duration = (t2 - t1).total_seconds()
                break_sec = max(0, duration - work_sec)
            except:
                break_sec = 0
                
            # Helper to format seconds to HH:MM
            def fmt_sec(s):
                h = int(s // 3600)
                m = int((s % 3600) // 60)
                return f"{h}h {m}m"
            
            r['work_hours'] = fmt_sec(work_sec)
            r['break_hours'] = fmt_sec(break_sec)
            
        return jsonify(records)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    if not DB_ONLINE:
        return jsonify({
            'total_employees': 0,
            'present_today': 0,
            'absent': 0,
            'recent_activity': []
        })

    try:
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        
        # Total Employees
        cur.execute("SELECT COUNT(*) as count FROM employees")
        total_employees = cur.fetchone()['count']
        
        # Present Today
        today = date.today()
        cur.execute("SELECT COUNT(DISTINCT employee_id) as count FROM attendance WHERE date = %s", (today,))
        present_today = cur.fetchone()['count']
        
        # Recent Activity (Using first_in)
        cur.execute("""
            SELECT a.first_in as check_in_time, e.name, e.employee_id 
            FROM attendance a 
            JOIN employees e ON a.employee_id = e.id 
            WHERE a.date = %s 
            ORDER BY a.first_in DESC 
            LIMIT 5
        """, (today,))
        recent = cur.fetchall()
        
        conn.close()
        
        for r in recent:
            if r['check_in_time']: r['check_in_time'] = str(r['check_in_time'])

        return jsonify({
            'total_employees': total_employees,
            'present_today': present_today,
            'absent': total_employees - present_today,
            'recent_activity': recent
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/latest')
def latest_json():
    return jsonify(latest)

def generate():
    global outputFrame, lock
    while True:
        with lock:
            if outputFrame is None:
                continue
            (flag, encodedImage) = cv2.imencode(".jpg", outputFrame)
            if not flag:
                continue
        yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + 
            bytearray(encodedImage) + b'\r\n')

@app.route("/video_feed")
def video_feed():
    return Flask.response_class(generate(),
        mimetype = "multipart/x-mixed-replace; boundary=frame")

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    full_path = os.path.join(app.static_folder, path)
    print(f"🔍 Request: {path} | Looking for: {full_path}")
    
    if path != "" and os.path.exists(full_path):
        print(f"   -> Found file: {path}")
        return send_from_directory(app.static_folder, path)
    else:
        print(f"   -> Not found, serving index.html")
        return send_from_directory(app.static_folder, 'index.html')

@app.route('/images/<path:filename>')
def serve_image(filename):
    images_dir = os.path.join(DATA_DIR, 'images')
    return send_from_directory(images_dir, filename)

# -------------- Recognition Logic --------------

# --- Advanced Attendance Logic ---
OFFICE_START_TIME = "09:00:00"

def mark_attendance(employee_id, name):
    if not DB_ONLINE: return

    try:
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        today = date.today()
        now = datetime.now()
        now_time = now.time()
        
        # Check for existing record
        cur.execute("SELECT * FROM attendance WHERE employee_id = %s AND date = %s", (employee_id, today))
        existing = cur.fetchone()
        
        if not existing:
            # First Entry
            status = 'Present'
            # Simple string comparison for time (HH:MM:SS) works for 24h format
            if str(now_time) > OFFICE_START_TIME:
                status = 'Late'
            
            cur.execute("""
                INSERT INTO attendance (employee_id, date, first_in, last_seen, total_work_seconds, status)
                VALUES (%s, %s, %s, %s, 0, %s)
            """, (employee_id, today, now_time, now_time, status))
            conn.commit()
            print(f"✅ First Entry: {name} ({status})")
            
        else:
            # Update Existing
            last_seen_time = existing['last_seen'] # timedelta or time object
            
            # Convert to datetime for diff
            # Note: last_seen from DB might be timedelta if using mysql-connector with TIME column
            if isinstance(last_seen_time, (datetime, date)):
                last_dt = datetime.combine(today, last_seen_time.time())
            elif isinstance(last_seen_time, (str)):
                 last_dt = datetime.combine(today, datetime.strptime(last_seen_time, "%H:%M:%S").time())
            else:
                # Handle timedelta (common in mysql connector for TIME fields)
                seconds = last_seen_time.total_seconds()
                last_dt = datetime.combine(today, datetime.min.time()) + last_seen_time
            
            diff_seconds = (now - last_dt).total_seconds()
            
            # Threshold: 5 minutes (300 seconds)
            # If seen within 5 mins, assume they were working continuously.
            # If > 5 mins, assume they were on break/away, so don't add that gap to work time.
            added_work = 0
            if diff_seconds < 300:
                added_work = diff_seconds
            
            cur.execute("""
                UPDATE attendance 
                SET last_seen = %s, 
                    total_work_seconds = total_work_seconds + %s
                WHERE id = %s
            """, (now_time, added_work, existing['id']))
            conn.commit()
            # print(f"🔄 Updated: {name} (+{int(added_work)}s work)")

        conn.close()
    except Exception as e:
        print(f"⚠️ Attendance DB error: {e}")

def recognition_loop():
    global latest, outputFrame, lock
    
    def load_known():
        if not os.path.exists(KNOWN_PATH): return []
        with open(KNOWN_PATH, 'rb') as f: return pickle.load(f)

    mp_face = mp.solutions.face_detection
    orb = cv2.ORB_create(1000)
    # CRITICAL FIX: crossCheck must be False for knnMatch
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("❌ Recognizer: cannot open camera. Please check permissions.")
        while True:
            time.sleep(5)
            cap.open(CAMERA_INDEX)
            if cap.isOpened(): break
    
    print("✅ Camera started.")
    known = load_known()
    last_known_mtime = os.path.getmtime(KNOWN_PATH) if os.path.exists(KNOWN_PATH) else 0
    last_seen = {} 
    last_recognized = {} # For per-person hysteresis

    with mp_face.FaceDetection(model_selection=0, min_detection_confidence=0.6) as detector:
        while True:
            try:
                # Hot-Reload Known Faces if file changes
                if os.path.exists(KNOWN_PATH):
                    mtime = os.path.getmtime(KNOWN_PATH)
                    if mtime > last_known_mtime:
                        print("🔄 Reloading known faces...")
                        known = load_known()
                        last_known_mtime = mtime

                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.5)
                    continue
                
                h, w = frame.shape[:2]
                img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = detector.process(img_rgb)

                detections_out = []
                if results.detections:
                    for det in results.detections:
                        box = det.location_data.relative_bounding_box
                        x1 = int(box.xmin * w)
                        y1 = int(box.ymin * h)
                        bw = int(box.width * w)
                        bh = int(box.height * h)
                        
                        # Validations to prevent crash
                        if bw < 32 or bh < 32: continue # Too small for ORB
                        if x1 < 0 or y1 < 0 or x1+bw > w or y1+bh > h: continue # Out of bounds

                        face = frame[y1:y1+bh, x1:x1+bw]
                        if face.size == 0: continue
                        
                        face_gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
                        kp2, desc2 = orb.detectAndCompute(face_gray, None)
                        
                        best_name = "Unknown"
                        best_score = 0.0
                        best_threshold_used = 12 # Default strict
                        
                        if desc2 is not None and known:
                            for person in known:
                                desc1 = person.get('desc')
                                if desc1 is None: continue
                                try:
                                    # --- Robust Matching: Lowe's Ratio Test ---
                                    matches = bf.knnMatch(desc1, desc2, k=2)
                                    
                                    good = []
                                    for m, n in matches:
                                        # Ratio Test: 0.75 (Relaxed slightly from 0.70)
                                        if m.distance < 0.75 * n.distance:
                                            good.append(m)
                                    
                                    # Weighted Score Calculation
                                    score = len(good)
                                    
                                    # Hysteresis: Check if this person was recognized recently
                                    # If yes, lower the threshold to maintain lock (Sticky)
                                    current_thresh = 12
                                    if time.time() - last_recognized.get(person['name'], 0) < 2.0:
                                        current_thresh = 8
                                    
                                    # Debug Print
                                    print(f"DEBUG: {person['name']} -> Good Matches: {score} (Thresh: {current_thresh})")

                                    # Threshold Check
                                    if score > current_thresh and score > best_score:
                                        best_score = score
                                        best_name = person['name']
                                        best_threshold_used = current_thresh
                                        print(f"   -> 🌟 New Best: {best_name} ({best_score})")
                                except: continue
                        
                        # Final Decision Threshold
                        if best_score < best_threshold_used: 
                            # --- Visual Debounce (Anti-Blink) ---
                            # If we lost the lock, check if we had it recently (within 0.5s)
                            # This prevents the UI from flashing Red during momentary score drops
                            recent_name = None
                            recent_time = 0
                            for name, ts in last_recognized.items():
                                if ts > recent_time:
                                    recent_time = ts
                                    recent_name = name
                            
                            if recent_name and (time.time() - recent_time < 0.5):
                                best_name = recent_name
                                # print(f"   -> 🔒 Holding Lock: {best_name}")
                            else:
                                best_name = "Unknown"
                        else:
                            # Update hysteresis timestamp for the confirmed person
                            last_recognized[best_name] = time.time()
                        
                        # --- Futuristic HUD Drawing ---
                        # Color: Neon Cyan (255, 255, 0) for known, Red (0, 0, 255) for unknown
                        base_color = (255, 255, 0) if best_name != "Unknown" else (0, 0, 255)
                        text_color = (255, 255, 255)
                        
                        # 1. Draw Corner Brackets (Cinematic Style)
                        # Thicker, shorter, with a "dot" at the vertex
                        line_len = int(min(bw, bh) * 0.2)
                        thick = 2
                        
                        # Helper to draw corner
                        def draw_corner(x, y, dx, dy):
                            # Line 1
                            cv2.line(frame, (x, y), (x + dx * line_len, y), base_color, thick)
                            # Line 2
                            cv2.line(frame, (x, y), (x, y + dy * line_len), base_color, thick)
                            # Corner Dot
                            cv2.circle(frame, (x, y), 2, base_color, -1)

                        # Top-Left
                        draw_corner(x1, y1, 1, 1)
                        # Top-Right
                        draw_corner(x1+bw, y1, -1, 1)
                        # Bottom-Left
                        draw_corner(x1, y1+bh, 1, -1)
                        # Bottom-Right
                        draw_corner(x1+bw, y1+bh, -1, -1)

                        # 2. Tech Decorators (No Crosshair)
                        # Add "Targeting Ticks" on the sides
                        cv2.line(frame, (x1, y1 + bh//2), (x1 + 5, y1 + bh//2), base_color, 1) # Left mid
                        cv2.line(frame, (x1 + bw, y1 + bh//2), (x1 + bw - 5, y1 + bh//2), base_color, 1) # Right mid
                        cv2.line(frame, (x1 + bw//2, y1), (x1 + bw//2, y1 + 5), base_color, 1) # Top mid
                        cv2.line(frame, (x1 + bw//2, y1 + bh), (x1 + bw//2, y1 + bh - 5), base_color, 1) # Bottom mid
                        
                        if best_name != "Unknown":
                            # Parse Name
                            parts = best_name.split('_', 1)
                            if len(parts) == 2:
                                emp_id_disp, name_disp = parts
                                name_disp = name_disp.replace('_', ' ')
                            else:
                                emp_id_disp = "N/A"
                                name_disp = best_name
                            
                            # Fetch extra details for HUD
                            dept_disp = "UNKNOWN"
                            desig_disp = "PERSONNEL"
                            img_path_disp = None
                            
                            if DB_ONLINE:
                                try:
                                    emp_id_str = best_name.split('_')[0]
                                    conn = get_db()
                                    if conn:
                                        cur = conn.cursor(dictionary=True)
                                        cur.execute("SELECT id, name, department, designation, image_path FROM employees WHERE employee_id = %s LIMIT 1", (emp_id_str,))
                                        emp_data = cur.fetchone()
                                        conn.close()
                                        
                                        if emp_data:
                                            dept_disp = emp_data['department'] or "N/A"
                                            desig_disp = emp_data['designation'] or "N/A"
                                            img_path_disp = emp_data['image_path']
                                            
                                            # Mark Attendance Logic
                                            now_ts = time.time()
                                            if now_ts - last_seen.get(emp_data['name'], 0) > ATTENDANCE_THROTTLE_SECONDS:
                                                mark_attendance(emp_data['id'], emp_data['name'])
                                                last_seen[emp_data['name']] = now_ts
                                except Exception: pass

                            # 3. Info Panel (Top)
                            cv2.line(frame, (x1, y1-20), (x1+bw, y1-20), base_color, 1)
                            cv2.putText(frame, f"IDENTITY VERIFIED", (x1, y1-25), cv2.FONT_HERSHEY_PLAIN, 0.9, base_color, 1)
                            
                            # Name & ID
                            cv2.putText(frame, name_disp.upper(), (x1, y1-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2)
                            
                            # 4. Extended Data Panel (Right Side - EDITH Style)
                            # Draw a vertical line connecting to the box
                            cv2.line(frame, (x1+bw, y1), (x1+bw+20, y1-20), base_color, 1)
                            cv2.line(frame, (x1+bw+20, y1-20), (x1+bw+300, y1-20), base_color, 1) # Widened line to 300
                            
                            # Data Rows
                            info_x = x1 + bw + 25
                            info_y = y1
                            line_height = 18 # Increased line height
                            panel_width = 300 # Widened panel
                            
                            # Background for text readability
                            cv2.rectangle(frame, (info_x-5, info_y-15), (info_x+panel_width, info_y+110), (0,0,0), -1)
                            
                            # Layout Config
                            thumb_h, thumb_w = 80, 80
                            text_x = info_x + 5
                            
                            # Employee Photo Overlay (Left Side)
                            if img_path_disp and os.path.exists(img_path_disp):
                                try:
                                    emp_img = cv2.imread(img_path_disp)
                                    if emp_img is not None:
                                        emp_img = cv2.resize(emp_img, (thumb_w, thumb_h))
                                        
                                        # Position: Left side of panel
                                        img_x = info_x
                                        img_y = info_y
                                        
                                        # Overlay
                                        if img_y + thumb_h < h and img_x + thumb_w < w:
                                            frame[img_y:img_y+thumb_h, img_x:img_x+thumb_w] = emp_img
                                            cv2.rectangle(frame, (img_x, img_y), (img_x+thumb_w, img_y+thumb_h), base_color, 1)
                                            
                                        # Push text to the right
                                        text_x = info_x + thumb_w + 10
                                except Exception: pass

                            # Text Details
                            # Truncate text if too long
                            def truncate(text, max_chars=18):
                                return text[:max_chars] + ".." if len(text) > max_chars else text

                            cv2.putText(frame, f"ID: {emp_id_disp}", (text_x, info_y + 10), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 200, 200), 1)
                            cv2.putText(frame, f"DEPT: {truncate(dept_disp.upper())}", (text_x, info_y + 10 + line_height), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 200, 200), 1)
                            cv2.putText(frame, f"ROLE: {truncate(desig_disp.upper())}", (text_x, info_y + 10 + line_height*2), cv2.FONT_HERSHEY_PLAIN, 0.9, (200, 200, 200), 1)
                            cv2.putText(frame, f"ACCESS: GRANTED", (text_x, info_y + 10 + line_height*3), cv2.FONT_HERSHEY_PLAIN, 0.9, (0, 255, 0), 1)

                            # Bottom Info (Match Score)
                            match_txt = f"MATCHES: {int(best_score)}"
                            cv2.putText(frame, match_txt, (x1, y1+bh+20), cv2.FONT_HERSHEY_PLAIN, 1.0, base_color, 1)
                            
                        else:
                            # Unknown UI
                            cv2.putText(frame, "SCANNING...", (x1, y1-10), cv2.FONT_HERSHEY_PLAIN, 1.0, base_color, 1)
                            cv2.putText(frame, "UNKNOWN PERSON", (x1, y1+bh+20), cv2.FONT_HERSHEY_PLAIN, 1.0, base_color, 1)
                            


                        detections_out.append({
                            'name': best_name,
                            'score': float(best_score),
                            'bbox': [x1, y1, bw, bh]
                        })

                latest['timestamp'] = time.time()
                latest['detections'] = detections_out
                
                # Update global frame
                with lock:
                    outputFrame = frame.copy()
                    
                time.sleep(0.05)
            except Exception as e:
                print(f"Loop Error: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(1)

# Start background thread
rec_thread = threading.Thread(target=recognition_loop, daemon=True)
rec_thread.start()

if __name__ == '__main__':
    print("Checking Database Connection...")
    check_db_connection()
    print("Server starting on http://localhost:5001 ...")
    app.run(debug=True, port=5001, use_reloader=False)