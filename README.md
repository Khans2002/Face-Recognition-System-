# CHEHRA NAMA (Face Recognition System)

**Chehra Nama** is a futuristic, high-tech attendance management system designed with a "Government Surveillance" aesthetic. It leverages advanced computer vision to recognize faces in real-time, log attendance, and manage employee records.

![Dashboard Preview](https://via.placeholder.com/800x450?text=Chehra+Nama+Dashboard) 
*(Note: Replace this with a real screenshot of your dashboard)*

## 🚀 Key Features

### 🎥 Live Surveillance Feed
-   **Cinematic HUD:** "Target Locked" brackets, rangefinder ticks, and a clean, professional look.
-   **Smart Stabilization:** Uses Hysteresis and Visual Debounce to prevent flickering and ensure solid recognition.
-   **EDITH Panel:** Holographic data panel displaying employee details (Photo, ID, Dept, Role) upon recognition.

### 📊 Admin Dashboard
-   **Real-time Stats:** Monitors Total Employees, Present Today, and Absent counts.
-   **Recent Activity:** Live feed of the last 5 check-ins.
-   **System Status:** Auto-checks Camera and Database connection health.

### 👥 Employee Management
-   **Full Control:** Add, Edit, and Delete employees easily.
-   **Photo Enrollment:** Upload photos directly through the UI for instant training.

### 📅 Attendance Tracking
-   **Automated Logging:** Records "First In", "Last Seen", and calculates "Total Work Time" and "Break Time".
-   **Status Tags:** Automatically marks employees as "Present", "Late", or "Absent".

## 🛠️ Tech Stack

-   **Frontend:** React (Vite), Tailwind CSS, Framer Motion, Lucide React
-   **Backend:** Python (Flask), OpenCV, MediaPipe
-   **Database:** MySQL
-   **Recognition:** ORB (Oriented FAST and Rotated BRIEF) with Lowe's Ratio Test

## ⚙️ Installation & Run

1.  **Clone the Repo:**
    ```bash
    git clone https://github.com/Khans2002/Face-Recognition-System-.git
    cd Face-Recognition-System-
    ```

2.  **Backend Setup:**
    ```bash
    # Install dependencies
    pip install -r requirements.txt
    
    # Run the server
    python app/server.py
    ```

3.  **Frontend Setup (Optional - Pre-built):**
    The frontend is already built and served by Flask. Just open `http://localhost:5001`.

## 👨‍💻 Developer

**Mohammed Sameer Khan**
*Full Stack Developer & AI Enthusiast*
