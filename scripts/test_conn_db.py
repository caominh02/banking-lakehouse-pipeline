import os
import psycopg2
from dotenv import load_dotenv

# 1. Đọc tài khoản/mật khẩu từ file .env
load_dotenv()

# 2. Mở kết nối tới PostgreSQL
conn = psycopg2.connect(
    host="localhost",
    port=os.getenv("POSTGRES_PORT"),
    dbname=os.getenv("POSTGRES_DB"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
)

# 3. Mở Cursor và chạy thử 1 câu SQL
cur = conn.cursor()
cur.execute("SELECT COUNT(*) FROM customers;")
so_dong = cur.fetchone()[0]

print("Kết nối thành công! Số dòng bảng customers hiện tại:", so_dong)

# 4. Đóng Cursor và kết nối
cur.close()
conn.close()