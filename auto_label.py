import pandas as pd

WORK_KEYWORDS = ['Code', 'Studio', 'Word', 'Excel', 'PDF', 'Docs', 'IntelliJ', 'Setup']
CHILL_KEYWORDS = ['Chrome', 'Edge', 'YouTube', 'Netflix', 'Spotify', 'Cốc Cốc']
GAME_KEYWORDS = ['Steam', 'Riot', 'Garena', 'Liên Quân', 'League of Legends', 'Fifa', 'Valorant', 'PUBG']
OFF_KEYWORDS = ['Lock Screen']

# 2. Hàm phân loại dựa trên từ khóa
def assign_label(window_name):
    # Xử lý trường hợp dòng bị trống (NaN)
    if pd.isna(window_name):
        return 'Unknown'
    window_name = str(window_name) # Đảm bảo dữ liệu là chuỗi
    
    # Kiểm tra xem tên cửa sổ có chứa từ khóa nào không
    if any(keyword.lower() in window_name.lower() for keyword in WORK_KEYWORDS):
        return 'Focused'
    elif any(keyword.lower() in window_name.lower() for keyword in GAME_KEYWORDS):
        return 'Gaming'
    elif any(keyword.lower() in window_name.lower() for keyword in CHILL_KEYWORDS):
        return 'Chilling'
    elif any(keyword.lower() in window_name.lower() for keyword in OFF_KEYWORDS):
        return 'Off'
    else:
        return 'Unknown' # Trả về Unknown nếu là App lạ chưa từng thấy
# 3. Thực thi Data Pipeline
def process_csv(input_file, output_file):
    print(f"Đang đọc dữ liệu từ: {input_file}...")
    
    # Đọc file CSV vào DataFrame
    df = pd.read_csv(input_file)
    
    # Dùng hàm .apply() để áp dụng logic gán nhãn cho toàn bộ cột
    # Cách này nhanh hơn gấp nhiều lần so với dùng vòng lặp for
    df['State'] = df['Focused_Window'].apply(assign_label)
    
    # (Tùy chọn) Lọc bỏ những dòng vẫn còn là 'Unknown' để data train thật sạch
    clean_df = df[df['State'] != 'Unknown']
    
    # Lưu lại thành file CSV mới
    clean_df.to_csv(output_file, index=False)
    
    print(f"Hoàn tất! Đã lưu dữ liệu sạch vào: {output_file}")
    print(f"Số lượng dữ liệu sẵn sàng train: {len(clean_df)} dòng.")

# Chạy script
if __name__ == "__main__":
    process_csv("raw_data.csv", "labeled_data.csv")