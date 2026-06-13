from pynput import keyboard, mouse
import pygetwindow as gw
import time
import threading
from collections import Counter, defaultdict
import csv
from datetime import datetime
import os
import pystray
from pystray import MenuItem as item
from PIL import Image, ImageDraw
from multiprocessing import Process, Queue, Event, freeze_support
import sys

# ==========================================
# TRẠM 1: GÁC CỔNG (PROCESS A)
# Chứa 3 hàm: Bắt phím, bắt chuột, và quét window
# ==========================================
def listener_station(q, sensing_event, exit_event):
    
    # Biến nội bộ của riêng Trạm 1 để lưu App đang mở
    class SensorState:
        def __init__(self):
            self.currentActiveApp = "Idle"
            
    state = SensorState()

    # Hàm 1: Quét Active Window
    def track_active_window():
        while not exit_event.is_set():
            time.sleep(2)
            if not sensing_event.is_set(): continue
            
            try:
                window = gw.getActiveWindow()
                if window and window.title:
                    state.currentActiveApp = window.title.split('-')[-1].strip()
                else:
                    state.currentActiveApp = "Idle"
            except:
                state.currentActiveApp = "Exeption"
                
            # Đẩy tên App vào Queue để Trạm 2 đếm giờ (thay cho self.activeWindow.append cũ)
            q.put({'msg_type': 'window_tick', 'app': state.currentActiveApp})

    # Hàm 2: Bắt Phím
    def on_press(key):
        if not sensing_event.is_set() or exit_event.is_set(): return
        q.put({'msg_type': 'action', 'app': state.currentActiveApp, 'action': 'Keys'})

    # Hàm 3: Bắt Chuột
    def on_click(x, y, button, pressed):
        if not sensing_event.is_set() or exit_event.is_set(): return
        if pressed:
            q.put({'msg_type': 'action', 'app': state.currentActiveApp, 'action': 'Clicks'})

    def on_scroll(x, y, dx, dy):
        if not sensing_event.is_set() or exit_event.is_set(): return
        q.put({'msg_type': 'action', 'app': state.currentActiveApp, 'action': 'Scrolls'})

    # Khởi động luồng quét Window bên trong Trạm 1
    t_win = threading.Thread(target=track_active_window, daemon=True)
    t_win.start()

    # Khởi động pynput
    k_listener = keyboard.Listener(on_press=on_press) 
    m_listener = mouse.Listener(on_click=on_click, on_scroll=on_scroll)
    k_listener.start()
    m_listener.start()

    # Giữ Trạm 1 sống cho đến khi có lệnh thoát từ Icon
    while not exit_event.is_set():
        time.sleep(1)
        
    k_listener.stop()
    m_listener.stop()

# ==========================================
# TRẠM 2: BỘ NÃO XỬ LÝ (PROCESS B)
# Chứa 2 hàm: Tiêu thụ Queue và Logic Controller
# ==========================================
def core_station(q, sensing_event, exit_event):
    
    # Tài sản riêng của Trạm 2 (Không sợ bị đụng độ)
    activityPerApp = defaultdict(lambda: defaultdict(int))
    activeWindow = list()
    local_lock = threading.Lock() # Lock nội bộ bảo vệ 2 luồng trong Trạm 2

    # Hàm ghi CSV (Bê nguyên xi của bạn)
    def writeToCSV(windowName, tempDict):
        appdata_dir = os.getenv('APPDATA')
        app_folder = os.path.join(appdata_dir, 'SmartLamp')
        if not os.path.exists(app_folder): os.makedirs(app_folder) 
            
        csv_file_path = os.path.join(app_folder, 'sensor_activity_data.csv')
        header = ["Timestamp", "Keys", "Clicks", "Scrolls", "Focused_Window", "State"]
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        window_activity = tempDict.get(windowName, {})
        keys = window_activity.get("Keys", 0)
        clicks = window_activity.get("Clicks", 0)
        scrolls = window_activity.get("Scrolls", 0)
        
        row_data = [timestamp, keys, clicks, scrolls, windowName, "Unknown"]
        file_exists = os.path.isfile(csv_file_path)
        
        # --- THÊM KHỐI TRY...EXCEPT BẢO VỆ TẠI ĐÂY ---
        try:
            with open(csv_file_path, mode='a', newline='', encoding='utf-8') as file: 
                writer = csv.writer(file)
                if not file_exists: writer.writerow(header)
                writer.writerow(row_data)
        except PermissionError:
            # Nếu người dùng đang mở file bằng Excel, lặng lẽ bỏ qua chu kỳ này.
            # App vẫn sống khỏe và sẽ thử ghi lại ở 60 giây tiếp theo.
            pass
        except Exception:
            # Bắt mọi lỗi ngoại lệ khác để Luồng Controller bất tử
            pass

    # Hàm 4: Tiêu thụ Queue
    def updateCountActiveApp():
        while not exit_event.is_set():
            try:
                data = q.get(timeout=1)
                with local_lock:
                    if data['msg_type'] == 'action':
                        activityPerApp[data['app']][data['action']] += 1
                    elif data['msg_type'] == 'window_tick':
                        activeWindow.append(data['app'])
            except Exception:
                continue # Nếu queue rỗng thì lặp lại

    # Hàm 5: Điều khiển và Ghi file
    def controllerThread():
        while not exit_event.is_set():
            for _ in range(60):
                if exit_event.is_set(): return
                time.sleep(1)

            if not sensing_event.is_set():
                with local_lock:
                    activityPerApp.clear()
                    activeWindow.clear()
                continue

            with local_lock:
                tempAactivityPerApp = {k: dict(v) for k, v in activityPerApp.items()}
                tempActiveWindow = activeWindow.copy()
                activityPerApp.clear()
                activeWindow.clear()
                
            if len(tempActiveWindow) <= 0: tempActiveWindow.append("Idle")
                
            counter = Counter(tempActiveWindow)
            rankedList = counter.most_common()
            
            sameRankKPMWindow = [rankedList[0][0]]
            maxScore = rankedList[0][1]
            
            for app_name, score in rankedList[1:]:
                if score == maxScore: sameRankKPMWindow.append(app_name)
                else: break
                    
            finalWinnerWindow = ""  
            if len(sameRankKPMWindow) >= 2:
                maxActivityScore = -1
                for window in sameRankKPMWindow:
                    totalScore = tempAactivityPerApp.get(window, {}).get("Keys", 0) + \
                                 tempAactivityPerApp.get(window, {}).get("Scrolls", 0) + \
                                 tempAactivityPerApp.get(window, {}).get("Clicks", 0)
                    if maxActivityScore < totalScore:
                        maxActivityScore = totalScore
                        finalWinnerWindow = window
            else: 
                finalWinnerWindow = rankedList[0][0]
                
            writeToCSV(finalWinnerWindow, tempAactivityPerApp)

    # Khởi động 2 luồng bên trong Trạm 2
    t_queue = threading.Thread(target=updateCountActiveApp, daemon=True)
    t_control = threading.Thread(target=controllerThread, daemon=True)
    t_queue.start()
    t_control.start()

    # Giữ Trạm 2 sống
    while not exit_event.is_set():
        time.sleep(1)

def resource_path(relative_path):
    """ Hàm này siêu quan trọng: Trích xuất đường dẫn file ảnh cả khi code chưa đóng gói lẫn khi đã biến thành .exe """
    try:
        # PyInstaller tạo ra thư mục tạm _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)
# ==========================================
# LUỒNG CHÍNH VÀ GIAO DIỆN (MAIN PROCESS)
# ==========================================
if __name__ == "__main__":
    freeze_support()
    # 1. Khởi tạo Đường ống và Công tắc điện (Events)
    communication_pipe = Queue()
    sensing_event = Event()
    exit_event = Event()
    
    sensing_event.set() # Mặc định là bật theo dõi
    
    # 2. Xây dựng 2 Trạm tiến trình
    p_sensor = Process(target=listener_station, args=(communication_pipe, sensing_event, exit_event))
    p_core = Process(target=core_station, args=(communication_pipe, sensing_event, exit_event))
    
    # 3. Cấp điện cho 2 Trạm chạy độc lập trên RAM
    p_sensor.start()
    p_core.start()
    

    # 4. Giao diện Taskbar (Hoạt động trên luồng chính)
    def create_image(color):
        image = Image.new('RGB', (64, 64), color)
        draw = ImageDraw.Draw(image)
        draw.rectangle((16, 16, 48, 48), fill="white")
        return image
    
    img_on = Image.open(resource_path("assets/icon_on.png"))
    img_off = Image.open(resource_path("assets/icon_off.png"))

    def toggle_sensing(icon, item):
        if sensing_event.is_set():
            sensing_event.clear()
            # Thay đổi icon thành màu xám (Tắt)
            icon.icon = img_off
            icon.notify("Đã TẠM DỪNG theo dõi", "Smart Lamp")
        else:
            sensing_event.set()
            # Thay đổi icon thành màu sáng (Bật)
            icon.icon = img_on
            icon.notify("Đã BẬT theo dõi", "Smart Lamp")

    def quit_app(icon, item):
        exit_event.set() # Bóp cò, 2 Tiến trình kia sẽ tự động thoát vòng lặp và tắt
        icon.stop()      

    menu = (
        item('Bật / Tắt Theo Dõi', toggle_sensing),
        item('Thoát Hoàn Toàn', quit_app)
    )

    icon = pystray.Icon("SmartLamp", img_on, "Smart Lamp Sensor", menu)
    icon.run() # Khóa giao diện ở đây
    
    # Khi người dùng bấm Thoát, dọn dẹp sạch sẽ 2 Tiến trình trước khi đóng App
    p_sensor.join()
    p_core.join()
    print("Đã đóng hệ thống an toàn.")