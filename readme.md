# Real-Time Drowsiness Detection System

This project, created as part of an end-of-year academic project, is an embedded system prototype designed to detect signs of driver drowsiness in real-time to prevent fatigue-related road accidents.

##  Key Features

- **Multi-Metric Detection:** Real-time analysis of EAR (Eye Aspect Ratio), MAR (Mouth Aspect Ratio), and PERCLOS (Percentage of Eyelid Closure) for a comprehensive assessment of the driver's alertness level.
- **Intelligent Alert Logic:** Distinguishes and alerts on three distinct levels of fatigue: microsleep (immediate danger), frequent yawning (emerging fatigue), and cumulative fatigue (PERCLOS).
- **Physical Alerts:** Triggers an audible alarm via a buzzer connected to the Raspberry Pi for unambiguous notification.
- **Cloud Connectivity:** Logs every alert event to a PostgreSQL database hosted on Microsoft Azure, enabling historical data storage and post-drive analysis.
- **Night-Time Operation:** Ensures 24/7 monitoring through the use of a NoIR camera and infrared illumination.

##  Technology Stack

- **Hardware:** Raspberry Pi 5, Raspberry Pi Camera NoIR V2, Infrared LEDs, Buzzer.
- **Language:** Python 3.10
- **Key Libraries:**
  - `OpenCV`: Image processing and video stream management.
  - `MediaPipe`: Facial landmark detection via the `FaceMesh` model.
  - `picamera2` & `gpiozero`: Control of Raspberry Pi-specific hardware.
  - `psycopg2-binary`: Database connection driver.
- **Cloud Infrastructure:**
  - **Database:** Azure Database for PostgreSQL
  - **Visualization:** Microsoft Power BI

##  Installation

Follow these steps to set up the development environment on a Raspberry Pi (or a similar Linux-based system).

**1. Clone the Repository**
```bash
git clone https://github.com/your-username/your-repository-name.git
cd your-repository-name
```
*(Note: Please replace the URL with your actual repository URL).*

**2. Create and Activate a Virtual Environment**
It is highly recommended to isolate the project's dependencies.
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**3. Install Dependencies**
All required libraries are listed in the `requirements.txt` file. Install them with a single command:
```bash
pip install -r requirements.txt
```
*Note: On a desktop operating system, `picamera2` and `gpiozero` cannot be installed. The code would need to be slightly adapted to use a standard webcam.*

##  Usage

**IMPORTANT:** Before running the script, you must configure your database connection credentials in the constants section at the top of the `main.py` file. Replace the placeholder values (`VOTRE_SERVEUR`, etc.) with your own.

To start the monitoring system, run the following command:
```bash
python main.py
The camera's video feed will be displayed on the screen. Press the `q` key to stop the program cleanly.