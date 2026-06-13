from pynput import keyboard
from pynput import mouse
import pygetwindow as gw
import time
import threading
from collections import Counter
from collections import defaultdict
import csv
from datetime import datetime
import os
import queue

class ActivityMonitor():
    def __init__(self):
        self.lastTime = time.time()
        self.lock = threading.Lock()
        self.activeWindow = list()
        self.currentActiveApp = gw.getActiveWindow().title.split('-')[-1].strip()
        self.activityPerApp = defaultdict(lambda: defaultdict(int))
        self.q = queue.Queue()
    def keyPressed(self, key):
        with self.lock:
            if len(self.currentActiveApp) > 0 and self.currentActiveApp != "Idle" :
                self.activityPerApp[self.currentActiveApp]["Keys"] += 1
    def on_click(self, x, y, button, pressed):
        with self.lock:
              if len(self.currentActiveApp) > 0 and self.currentActiveApp != "Idle" :
                self.activityPerApp[self.currentActiveApp]["Clicks"] += 1
    def on_scroll(self, x, y, dx, dy):
        with self.lock:
              if len(self.currentActiveApp) > 0 and self.currentActiveApp != "Idle" :
                  self.activityPerApp[self.currentActiveApp]["Scrolls"] += 1
    def getCurrentActiveWindow(self):
        while(True):
            time.sleep(2)
            window = gw.getActiveWindow()
            # Phải kiểm tra window có tồn tại và có title không (tránh lỗi khi chuyển đổi tab hoặc màn hình khoá)
            with self.lock:
                if window and window.title:
                    # Cắt chuỗi bằng '-' và lấy phần cuối cùng, sau đó xóa khoảng trắng hai đầu bằng strip()
                    app_name = window.title.split('-')[-1].strip()
                    self.activeWindow.append(app_name)
                    self.currentActiveApp = app_name
                else:
                    self.activeWindow.append("Idle")
    def SensorHub(self):
        listenerKeyboard =  keyboard.Listener(on_press = self.keyPressed) 
        listenerMouse = mouse.Listener(on_click=self.on_click, on_scroll = self.on_scroll )
        listenerKeyboard.start()
        listenerMouse.start()
    def threadTwoToGetActiveWindow(self):
        t2 = threading.Thread(target=self.getCurrentActiveWindow)
        t2.daemon = True
        t2.start()

    def writeToCSV(self, windowName, tempDict):
        # 1. Tìm đường dẫn gốc đến thư mục Documents của người dùng hiện tại
        user_documents = os.path.join(os.path.expanduser('~'), 'Documents')
        
        # 2. Tạo một folder riêng cho app (Ví dụ: Documents/SmartLamp)
        app_folder = os.path.join(user_documents, 'SmartLamp')
        if not os.path.exists(app_folder):
            os.makedirs(app_folder) # Tự động tạo thư mục nếu chưa có
            
        # 3. Gắn tên file CSV vào đường dẫn đó
        csv_file_path = os.path.join(app_folder, 'sensor_activity_data.csv')
        
        # ĐOẠN DƯỚI NÀY GIỮ NGUYÊN CODE CỦA BẠN, CHỈ ĐỔI TÊN FILE
        header = ["Timestamp", "Keys", "Clicks", "Scrolls", "Focused_Window", "State"]
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        keys = tempDict[windowName]["Keys"]
        clicks = tempDict[windowName]["Clicks"]
        scrolls = tempDict[windowName]["Scrolls"]
        winnerApp = windowName
        state = "Unknown"
        
        row_data = [timestamp, keys, clicks, scrolls, winnerApp, state]
        file_exists = os.path.isfile('sensor_activity_data.csv') # <-- Đổi biến ở đây
        
        with open('sensor_activity_data.csv', mode='a', newline='', encoding='utf-8') as file: # <-- Đổi biến ở đây
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(header)
            writer.writerow(row_data)

    
    def controllerThread(self):
        while(True):
            time.sleep(60)
            with self.lock:
                tempAactivityPerApp = self.activityPerApp.copy()
                tempActiveWindow = self.activeWindow.copy()
                self.activityPerApp.clear()
                self.activeWindow.clear()
            if len(tempActiveWindow) <= 0:
                tempActiveWindow.append("Idle")
            counter = Counter(tempActiveWindow)
            rankedList = counter.most_common()
            sameRankKPMWindow = list()
            sameRankKPMWindow.append(rankedList[0][0])
            maxScore = rankedList[0][1]
            for app_name, score in rankedList[1:]:
                if score == maxScore:
            # Nếu điểm bằng với mức điểm sàn -> Trúng tuyển, ném TÊN APP vào Chung kết
                        sameRankKPMWindow.append(app_name)
                else:
                        # Nhờ tính chất đã sắp xếp từ cao xuống thấp của Counter
                        # Ngay khi gặp kẻ đầu tiên có điểm < max_score, ta DỪNG vòng lặp luôn cho nhẹ máy
                    break
            finalWinnerWindow = ""  
            if len(sameRankKPMWindow) >= 2:
                maxAactivityPerApp = 0
                
                for window in sameRankKPMWindow:
                    totalScoreActivityPerApp = tempAactivityPerApp[window]["Keys"] + tempAactivityPerApp[window]["Scrolls"] +tempAactivityPerApp[window]["Clicks"]
                    if maxAactivityPerApp < totalScoreActivityPerApp:
                        maxAactivityPerApp = totalScoreActivityPerApp
                        finalWinnerWindow = window
            else: finalWinnerWindow = rankedList[0][0]
            self.writeToCSV(finalWinnerWindow, tempAactivityPerApp)
    def startSystem(self):
        self.SensorHub()
        self.threadTwoToGetActiveWindow()
        self.controllerThread()
a = ActivityMonitor()
a.startSystem()