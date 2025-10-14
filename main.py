# ------------------- Imports -------------------
import cv2
import mediapipe as mp
import math
import time
from collections import deque
import psycopg2
import sys
from picamera2 import Picamera2
from gpiozero import TonalBuzzer

# ------------------- Constantes et Identifiants -------------------
# Identifiants de connexion à la base de données
DB_HOST = "serveur-somnolence-n2025.postgres.database.azure.com"
DB_USER = "nouha_admin"
DB_PASSWORD = "Blue021020."
DB_NAME = "postgres"
DB_PORT = "5432"
DB_SSL_MODE = "require"

# Indices des points de repère faciaux de MediaPipe
RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]
MOUTH_LANDMARKS = [78, 82, 13, 312, 308, 317, 14, 87]

# Seuils pour la détection de somnolence
EAR_THRESHOLD = 0.2
MAR_THRESHOLD = 0.5
YAWN_COUNT_LIMIT = 3
YAWN_TIME_WINDOW = 300
MOUTH_OPEN_FRAMES = 60 # Nombre de frames consécutives pour confirmer un bâillement
PERCLOS_TIME_WINDOW_SECONDS = 60
PERCLOS_THRESHOLD = 80


def get_pix_coords(landmarks, indices, img_h, img_w) :
   points = []
   for idx in indices:
      lm = landmarks[idx]
      points.append((int(lm.x*img_w) , int(lm.y*img_h)))
   return points 

def calculate_distance(p1,p2):
   return math.sqrt((p2[0]-p1[0])**2 + (p2[1]-p1[1])**2)

def eye_aspect_ratio(eye):              
    A = calculate_distance(eye[1],eye[5])
    B = calculate_distance(eye[2],eye[4])
    C = calculate_distance(eye[0],eye[3])
    if C == 0.0:
       return 0.0
    ear = (A+B) / (2*C)
    return ear

def mouth_aspect_ratio(mouth):
   A = calculate_distance(mouth[1],mouth[7])
   B = calculate_distance(mouth[2],mouth[6])
   C = calculate_distance(mouth[3],mouth[5])
   D = calculate_distance(mouth[0],mouth[4])
   if D == 0.0:
      return 0.0
   mar = (A+B+C) / (3*D)
   return mar

def enregistrer_alerte_bd(driver_id, alert_name, metric_value, details=""):
   connection = None
   try:
    print(f"Tentative d'enregistrement de l'alerte: {alert_name}")
    connection = psycopg2.connect(         
        host = DB_HOST, database = DB_NAME, user = DB_USER,
        password = DB_PASSWORD, port = DB_PORT, sslmode = DB_SSL_MODE
    )
    cursor = connection.cursor()
    sql_select_query = "SELECT alert_type_id FROM alert_types WHERE alert_name = %s"
    cursor.execute(sql_select_query, (alert_name,))
    result = cursor.fetchone()
    if result is None:
       print(f"--- ERREUR : Le type d'alerte '{alert_name}' n'a pas été trouvé dans la BD.")
       return
    alert_type_id = result[0]
    sql_insert_query = "INSERT INTO drowsiness_events (driver_id, alert_type_id, metric_value, details) VALUES (%s, %s, %s, %s);"
    cursor.execute(sql_insert_query,(driver_id, alert_type_id, metric_value, details))
    connection.commit()
    print(f"Événement '{alert_name}' enregistré avec succès pour le conducteur ID {driver_id}.")
   except Exception as error:
      print(f"---ERREUR BD: {error}")
   finally:
        if connection:
            cursor.close()
            connection.close()

def declencher_alarme_sonore(buzzer, note="A4", duree=0.5):
    try:
        buzzer.play(note)
        time.sleep(duree)
        buzzer.stop()
    except Exception as e:
        print(f"Erreur lors de l'activation du buzzer: {e}")

# ------------------- Fonction Principale -------------------
def flux_video():
    
    buzzer = TonalBuzzer(4) 
    picam2 = Picamera2()
    picam2.configure(picam2.create_video_configuration(main={"format": 'XRGB8888', "size": (640, 480)}))
    picam2.start()
    
    print("Caméra initialisée avec succès. Appuyer sur 'q' pour quitter.")
    
    
    mp_face_mesh = mp.solutions.face_mesh
    face_mesh = mp_face_mesh.FaceMesh(
        static_image_mode=False, max_num_faces=1, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5
    )
    
    # Initialisation des variables de détection
    closure_counter = 0
    yawn_counter = 0
    yawn_start_time = None                                              
    is_yawning = False
    mouth_open_counter = 0
    perclos_alert_sent = False
    max_frames = int(20 * PERCLOS_TIME_WINDOW_SECONDS)
    eye_status_history = deque(maxlen=max_frames)
   
    prev_time = 0
    real_fps = 0

    cv2.namedWindow('Détection de somnolence', cv2.WINDOW_NORMAL)

    while True:
        current_time = time.time()
        if prev_time > 0:
            real_fps = 1 / (current_time - prev_time)
        prev_time = current_time
        
        CLOSED_THRESH_DYNAMIC = int(2 * max(10, real_fps))

        frame_rgba = picam2.capture_array()
        frame_bgr = cv2.cvtColor(frame_rgba, cv2.COLOR_RGBA2BGR)
        image_rgb_for_mediapipe = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        
        results = face_mesh.process(image_rgb_for_mediapipe)
        annotated_image = frame_bgr.copy()
        
        ear = 0.0   
        mar = 0.0
        perclos = 0.0

        if results.multi_face_landmarks:                        
           for face_landmarks in results.multi_face_landmarks:
              img_h, img_w, _ = annotated_image.shape
              
              right_eye_points = get_pix_coords(face_landmarks.landmark, RIGHT_EYE_LANDMARKS, img_h, img_w)
              left_eye_points = get_pix_coords(face_landmarks.landmark, LEFT_EYE_LANDMARKS, img_h, img_w)
              mouth_points = get_pix_coords(face_landmarks.landmark, MOUTH_LANDMARKS, img_h, img_w)
              
              if len(right_eye_points) == 6 and len(left_eye_points) == 6:
               ear = (eye_aspect_ratio(right_eye_points) + eye_aspect_ratio(left_eye_points)) / 2.0     
              if len(mouth_points) == 8:
                 mar = mouth_aspect_ratio(mouth_points)

              if ear < EAR_THRESHOLD and ear != 0.0:
                 closure_counter += 1
              else:
                 closure_counter = 0
            
              mp.solutions.drawing_utils.draw_landmarks(
                image=annotated_image, landmark_list=face_landmarks,
                connections=mp_face_mesh.FACEMESH_CONTOURS, landmark_drawing_spec=None,
                connection_drawing_spec=mp.solutions.drawing_styles.get_default_face_mesh_contours_style()
              )
        
        if results.multi_face_landmarks and ear < EAR_THRESHOLD:
            closure_counter += 1
            eye_status_history.append(1)
        else:
            closure_counter = 0
            eye_status_history.append(0)

        # Logique pour la bouche (Bâillements)
        if results.multi_face_landmarks and mar > MAR_THRESHOLD:
            mouth_open_counter += 1
        elif mouth_open_counter > 0 and not results.multi_face_landmarks:
             mouth_open_counter += 1
        else:
            mouth_open_counter = 0
            is_yawning = False

        if mouth_open_counter >= MOUTH_OPEN_FRAMES and not is_yawning:
            is_yawning = True
            yawn_counter += 1
            if yawn_counter == 1: yawn_start_time = time.time()
            mouth_open_counter = 0

        # Logique des alertes
        
        alert_text = ""
        DRIVER_ID_TEST = 1
        if len(eye_status_history) == max_frames:                      
            perclos = (sum(eye_status_history) / max_frames) * 100
        
        if closure_counter >= CLOSED_THRESH_DYNAMIC:
           alert_text = "ALERTE: MICROSOMMEIL"
           if closure_counter == CLOSED_THRESH_DYNAMIC:
              enregistrer_alerte_bd(DRIVER_ID_TEST, "microsleep", ear)
              declencher_alarme_sonore(buzzer, note="C5", duree=1.0) # Note moins aiguë
              
        elif yawn_counter >= YAWN_COUNT_LIMIT and yawn_start_time is not None and time.time() - yawn_start_time < YAWN_TIME_WINDOW:
            alert_text = "ALERTE: FATIGUE (BAILLEMENTS)"
            if yawn_counter == YAWN_COUNT_LIMIT:
              enregistrer_alerte_bd(DRIVER_ID_TEST, "yawn frequency", yawn_counter)
              declencher_alarme_sonore(buzzer, note="A4", duree=0.7)
              yawn_counter = 0
              yawn_start_time = None
              
        elif perclos >= PERCLOS_THRESHOLD and not perclos_alert_sent:
           alert_text = "ALERTE: FATIGUE (PERCLOS)"
           enregistrer_alerte_bd(DRIVER_ID_TEST, "fatigue", perclos)
           declencher_alarme_sonore(buzzer, note="G4", duree=0.7)
           perclos_alert_sent = True
        
        if perclos < PERCLOS_THRESHOLD:
            perclos_alert_sent = False
        if yawn_start_time is not None and time.time() - yawn_start_time >= YAWN_TIME_WINDOW:
            yawn_counter = 0
            yawn_start_time = None
        
        # Affichage des informations sur l'image
        if alert_text:
             cv2.putText(annotated_image, alert_text, (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        cv2.putText(annotated_image, f"EAR: {ear:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(annotated_image, f"MAR: {mar:.2f}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(annotated_image, f"Baillements: {yawn_counter}", (480, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        cv2.putText(annotated_image, f"PERCLOS: {perclos:.1f}%", (480, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        cv2.putText(annotated_image, f"FPS: {real_fps:.1f}", (540, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        cv2.imshow('Détection de somnolence', annotated_image)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
         print("Arrêt du programme")
         break
    
    # Libération des ressources
    picam2.stop()
    cv2.destroyAllWindows()
    face_mesh.close()
    buzzer.close()

# ------------------- Lancement du Script -------------------
if __name__ == '__main__':
    flux_video()