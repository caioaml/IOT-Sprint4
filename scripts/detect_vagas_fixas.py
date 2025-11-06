# scripts/detect_vagas_fixas.py
import cv2
import numpy as np
import requests
import time
import argparse
import easyocr
import os

parser = argparse.ArgumentParser()
parser.add_argument("--source", type=str, required=True, help="Caminho do vídeo")
parser.add_argument("--api", type=str, default="http://127.0.0.1:5000/detect", help="URL da API")
parser.add_argument("--save-crops", type=str, default=None, help="pasta para salvar recortes")
parser.add_argument("--check-interval", type=int, default=10, help="Verificar ocupação a cada N frames")
parser.add_argument("--min-frames-ocupada", type=int, default=3, help="Confirmar ocupação após N verificações")
parser.add_argument("--simulate-plates", action="store_true", help="Simular placas para demonstração")
args = parser.parse_args()

API_URL = args.api
SOURCE = args.source
CHECK_INTERVAL = args.check_interval
MIN_FRAMES_OCUPADA = args.min_frames_ocupada

print("Carregando OCR...")
reader = easyocr.Reader(['en'], gpu=False)

if args.save_crops:
    os.makedirs(args.save_crops, exist_ok=True)

# DEFINA AS 4 VAGAS AQUI (ajuste as coordenadas após calibrar)
VAGAS = {
    "V1": {"rect": (78, 286, 364, 493), "ocupada": False, "placa": None},
    "V2": {"rect": (384, 286, 670, 493), "ocupada": False, "placa": None},
    "V3": {"rect": (690, 286, 976, 493), "ocupada": False, "placa": None},
    "V4": {"rect": (996, 286, 1282, 493), "ocupada": False, "placa": None},
}

def generate_fake_plate(vaga_id):
    """Gera placa simulada para demonstração"""
    plates = {
        "V1": "XHC2345",
        "V2": "MOT1289", 
        "V3": "ABC1234",
        "V4": "DEF5678"
    }
    return plates.get(vaga_id)

def detect_green_in_region(frame, x1, y1, x2, y2):
    """Verifica se há verde (moto) na região"""
    roi = frame[y1:y2, x1:x2]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    
    lower_green = np.array([35, 50, 50])
    upper_green = np.array([85, 255, 255])
    
    mask = cv2.inRange(hsv, lower_green, upper_green)
    green_pixels = cv2.countNonZero(mask)
    total_pixels = (x2 - x1) * (y2 - y1)
    
    percentage = (green_pixels / total_pixels) * 100
    return percentage > 5.0, mask

def ocr_plate_from_region(frame, x1, y1, x2, y2):
    """Tenta ler placa na região"""
    try:
        roi = frame[y1:y2, x1:x2]
        
        # Procura área branca (placa)
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        lower = np.array([0, 0, 180])
        upper = np.array([180, 50, 255])
        mask = cv2.inRange(hsv, lower, upper)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        
        # Pega maior contorno branco
        largest = max(contours, key=cv2.contourArea)
        px, py, pw, ph = cv2.boundingRect(largest)
        plate_roi = roi[py:py+ph, px:px+pw]
        
        # Aumenta 5x
        plate_roi = cv2.resize(plate_roi, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(plate_roi, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        res = reader.readtext(binary, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        if not res:
            return None
        
        best = max(res, key=lambda x: x[2])
        if best[2] < 0.2:
            return None
            
        text = best[1].replace(" ", "").upper()
        return text if len(text) >= 3 else None
    except:
        return None

def check_vagas(frame, vagas):
    """Verifica estado de todas as vagas"""
    results = {}
    
    for vaga_id, data in vagas.items():
        x1, y1, x2, y2 = data["rect"]
        
        ocupada, mask = detect_green_in_region(frame, x1, y1, x2, y2)
        
        placa = None
        if ocupada:
            if args.simulate_plates:
                placa = generate_fake_plate(vaga_id)
            else:
                placa = ocr_plate_from_region(frame, x1, y1, x2, y2)
        
        results[vaga_id] = {
            "ocupada": ocupada,
            "placa": placa,
            "bbox": [x1, y1, x2, y2]
        }
    
    return results

# Estado das vagas com contador de confirmação
vaga_state = {}
for vaga_id in VAGAS.keys():
    vaga_state[vaga_id] = {
        "ocupada_count": 0,
        "livre_count": 0,
        "confirmed_ocupada": False,
        "last_placa": None
    }

# Abre vídeo
cap = cv2.VideoCapture(SOURCE, cv2.CAP_FFMPEG)
if not cap.isOpened():
    cap = cv2.VideoCapture(SOURCE)

if not cap.isOpened():
    print(f"Erro ao abrir source: {SOURCE}")
    exit(1)

fps_video = cap.get(cv2.CAP_PROP_FPS)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

print("="*60)
print("Video carregado!")
print(f"Resolucao: {width}x{height}")
print(f"FPS: {fps_video:.1f} | Total frames: {total_frames}")
print(f"API: {API_URL}")
print(f"Verificacao: a cada {CHECK_INTERVAL} frames")
if args.simulate_plates:
    print("MODO: Placas simuladas (demonstracao)")
else:
    print("MODO: OCR real")
print("="*60)
print("\nAguardando janela do video abrir...")
print("Se a janela nao aparecer, pressione ALT+TAB")
print("Pressione 'q' na janela para sair\n")

# Cria janela e força vir para frente
cv2.namedWindow("MotoMap AI - Monitor de Vagas", cv2.WINDOW_NORMAL)
cv2.setWindowProperty("MotoMap AI - Monitor de Vagas", cv2.WND_PROP_TOPMOST, 1)

print("Iniciando monitoramento de vagas...\n")

prev = time.time()
frame_count = 0
api_success = 0
api_errors = 0

while True:
    ret, frame = cap.read()
    if not ret:
        print(f"\nVideo finalizado! Frame {frame_count}/{total_frames}")
        break
    
    frame_count += 1
    
    # Verifica vagas a cada CHECK_INTERVAL frames
    if frame_count % CHECK_INTERVAL == 0:
        results = check_vagas(frame, VAGAS)
        
        for vaga_id, info in results.items():
            x1, y1, x2, y2 = info["bbox"]
            
            # Sistema de confirmação
            if info["ocupada"]:
                vaga_state[vaga_id]["ocupada_count"] += 1
                vaga_state[vaga_id]["livre_count"] = 0
            else:
                vaga_state[vaga_id]["livre_count"] += 1
                vaga_state[vaga_id]["ocupada_count"] = 0
            
            was_occupied = vaga_state[vaga_id]["confirmed_ocupada"]
            is_now_occupied = vaga_state[vaga_id]["ocupada_count"] >= MIN_FRAMES_OCUPADA
            is_now_free = vaga_state[vaga_id]["livre_count"] >= MIN_FRAMES_OCUPADA
            
            if is_now_free and was_occupied:
                vaga_state[vaga_id]["confirmed_ocupada"] = False
                vaga_state[vaga_id]["last_placa"] = None
                print(f"[LIBERADA] {vaga_id}")
            
            elif is_now_occupied and not was_occupied:
                vaga_state[vaga_id]["confirmed_ocupada"] = True
                vaga_state[vaga_id]["last_placa"] = info["placa"]
                
                payload = {
                    "vaga_id": vaga_id,
                    "bbox": info["bbox"],
                    "confidence": 0.95,
                    "class": "motorcycle",
                    "placa": info["placa"],
                    "ts": time.time()
                }
                
                try:
                    response = requests.post(API_URL, json=payload, timeout=5.0)
                    if response.status_code == 201:
                        api_success += 1
                        placa_info = f" | {info['placa']}" if info['placa'] else " | Placa nao identificada"
                        print(f"[OCUPADA] {vaga_id}{placa_info}")
                    else:
                        api_errors += 1
                except Exception as e:
                    api_errors += 1
                    print(f"[ERRO API] {e}")
            
            # Desenha vaga
            color = (0, 255, 0) if vaga_state[vaga_id]["confirmed_ocupada"] else (0, 0, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            
            status = "OCUPADA" if vaga_state[vaga_id]["confirmed_ocupada"] else "LIVRE"
            label = f"{vaga_id}: {status}"
            if vaga_state[vaga_id]["last_placa"]:
                label += f" | {vaga_state[vaga_id]['last_placa']}"
            
            cv2.putText(frame, label, (x1+5, y1+25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    else:
        # Desenha vagas nos outros frames
        for vaga_id in VAGAS.keys():
            x1, y1, x2, y2 = VAGAS[vaga_id]["rect"]
            ocupada = vaga_state[vaga_id]["confirmed_ocupada"]
            color = (0, 255, 0) if ocupada else (100, 100, 100)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            
            status = "OCUPADA" if ocupada else "LIVRE"
            label = f"{vaga_id}: {status}"
            if vaga_state[vaga_id]["last_placa"]:
                label += f" | {vaga_state[vaga_id]['last_placa']}"
            
            cv2.putText(frame, label, (x1+10, y1+30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # FPS
    now = time.time()
    fps = 1.0 / (now - prev) if (now - prev) > 0 else 0
    prev = now
    
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30),
               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    cv2.putText(frame, f"Frame: {frame_count}/{total_frames}", (10, 60),
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(frame, f"Deteccoes: {api_success}", (10, 90),
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    
    cv2.imshow("MotoMap AI - Monitor de Vagas", frame)
    
    # waitKey de 30ms para melhor visualização
    if cv2.waitKey(30) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print(f"\n{'='*60}")
print(f"FINALIZADO!")
print(f"{'='*60}")
print(f"Total de deteccoes enviadas: {api_success}")
print(f"Erros de API: {api_errors}")