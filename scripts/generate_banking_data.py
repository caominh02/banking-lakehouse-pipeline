import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from faker import Faker
from dotenv import load_dotenv

# 1. Đọc thông tin kết nối từ file .env
load_dotenv()

DB_HOST = "localhost"
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "core_banking")
DB_USER = os.getenv("POSTGRES_USER", "bank_admin")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "bank_secret_123")

# Quy mô dữ liệu giai đoạn phát triển (Tuần 8 sẽ tăng lên 5_000_000)
NUM_CUSTOMERS = 1_000
NUM_ACCOUNTS = 1_500
NUM_TRANSACTIONS = 10_000

fake = Faker("vi_VN")
Faker.seed(42)
np.random.seed(42)
random.seed(42)


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )


def generate_customers(n: int) -> list[tuple]:
    """Sinh danh sách khách hàng, cố tình để ~5% thiếu CCCD (national_id = None)."""
    cities = ["Ho Chi Minh", "Ha Noi", "Da Nang", "Can Tho", "Hai Phong", "Binh Duong"]
    kyc_choices = ["VERIFIED", "PENDING", "EXPIRED"]
    risk_choices = ["LOW", "MEDIUM", "HIGH"]

    rows = []
    for i in range(1, n + 1):
        customer_id = f"CUST{i:06d}"
        full_name = fake.name()
        dob = fake.date_of_birth(minimum_age=18, maximum_age=70)
        city = random.choice(cities)

        # Cài cắm lỗi 1: ~5% khách hàng thiếu số CCCD (KYC chưa hoàn tất)
        if random.random() < 0.05:
            national_id = None
            kyc_status = random.choice(["PENDING", "EXPIRED"])
        else:
            national_id = f"0{random.randint(10000000000, 99999999999)}"
            kyc_status = np.random.choice(kyc_choices, p=[0.90, 0.06, 0.04]).item()

        risk_segment = np.random.choice(risk_choices, p=[0.75, 0.20, 0.05]).item()
        rows.append((customer_id, full_name, national_id, dob, city, kyc_status, risk_segment))

    return rows


def generate_accounts(n: int, customer_ids: list[str]) -> list[tuple]:
    """Sinh danh sách tài khoản gắn với khách hàng đã tạo."""
    account_types = ["CHECKING", "SAVINGS", "CREDIT"]
    branches = ["HCM01", "HCM02", "HN01", "HN02", "DN01", "CT01"]
    statuses = ["ACTIVE", "DORMANT", "FROZEN"]

    rows = []
    for i in range(1, n + 1):
        account_id = f"ACC{i:08d}"
        customer_id = random.choice(customer_ids)
        acc_type = np.random.choice(account_types, p=[0.60, 0.30, 0.10]).item()
        branch = random.choice(branches)
        status = np.random.choice(statuses, p=[0.90, 0.07, 0.03]).item()
        opened_date = fake.date_between(start_date="-5y", end_date="-10d")

        rows.append((account_id, customer_id, acc_type, branch, "VND", status, opened_date))

    return rows


def generate_transactions(n: int, account_ids: list[str]) -> list[tuple]:
    """Sinh giao dịch trải đều 7 ngày gần đây kèm dữ liệu bẩn để test pipeline."""
    txn_types = ["TRANSFER_OUT", "TRANSFER_IN", "PAYMENT", "WITHDRAWAL", "DEPOSIT"]
    channels = ["MOBILE_APP", "WEB", "ATM", "COUNTER"]
    statuses = ["SUCCESS", "FAILED", "REVERSED"]

    # Sinh đồng loạt bằng numpy để chạy nhanh kể cả khi lên hàng triệu dòng
    chosen_accounts = np.random.choice(account_ids, size=n)
    chosen_types = np.random.choice(txn_types, size=n, p=[0.35, 0.25, 0.20, 0.10, 0.10])
    chosen_channels = np.random.choice(channels, size=n, p=[0.65, 0.15, 0.12, 0.08])
    chosen_statuses = np.random.choice(statuses, size=n, p=[0.93, 0.05, 0.02])

    # Phân bổ giao dịch trong 7 ngày gần đây (tính đến hôm qua)
    base_day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=7)
    day_offsets = np.random.randint(0, 7, size=n)
    second_offsets = np.random.randint(0, 86400, size=n)

    # Số tiền giao dịch thông thường (từ 50.000 đến 50.000.000 VND)
    amounts = np.round(np.random.lognormal(mean=14.0, sigma=1.1, size=n), -3)
    amounts = np.clip(amounts, 50_000, 50_000_000)

    # Cài cắm lỗi 2: ~0.5% giao dịch có số tiền âm hoặc bằng 0 (lỗi hệ thống nguồn)
    bad_amount_idx = np.random.choice(n, size=max(1, int(n * 0.005)), replace=False)
    for idx in bad_amount_idx:
        amounts[idx] = random.choice([-250_000.0, -1_500_000.0, 0.0])

    # Cài cắm lỗi 3: ~1% giao dịch giá trị cực lớn (500 triệu - 2 tỷ) để test luật AML/Fraud
    aml_idx = np.random.choice(n, size=max(1, int(n * 0.01)), replace=False)
    for idx in aml_idx:
        if idx not in bad_amount_idx:
            amounts[idx] = float(random.randint(500, 2000) * 1_000_000)

    rows = []
    for i in range(n):
        txn_id = f"TXN{i + 1:010d}"
        acc_id = str(chosen_accounts[i])
        txn_ts = base_day + timedelta(days=int(day_offsets[i]), seconds=int(second_offsets[i]))
        txn_date = txn_ts.date()
        t_type = str(chosen_types[i])
        channel = str(chosen_channels[i])
        amount = float(amounts[i])
        counterparty = f"EXT{random.randint(10000000, 99999999)}" if "TRANSFER" in t_type else None
        status = str(chosen_statuses[i])

        rows.append((txn_id, acc_id, txn_ts, txn_date, t_type, channel, amount, "VND", counterparty, status))

    # Cài cắm lỗi 4: ~1% bản ghi bị trùng lặp (duplicate txn_id)
    dup_count = max(1, int(n * 0.01))
    duplicates = random.sample(rows, dup_count)
    rows.extend(duplicates)
    random.shuffle(rows)

    return rows


def main():
    print("1. Đang sinh dữ liệu giả lập trong bộ nhớ...")
    customers = generate_customers(NUM_CUSTOMERS)
    customer_ids = [c[0] for c in customers]

    accounts = generate_accounts(NUM_ACCOUNTS, customer_ids)
    account_ids = [a[0] for a in accounts]

    transactions = generate_transactions(NUM_TRANSACTIONS, account_ids)

    print(f"   -> Đã chuẩn bị: {len(customers):,} customers | {len(accounts):,} accounts | {len(transactions):,} transactions (đã gồm bản ghi trùng)")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            print("2. Đang làm sạch dữ liệu cũ trên PostgreSQL (nếu có)...")
            cur.execute("TRUNCATE TABLE transactions, accounts, customers CASCADE;")

            print("3. Đang nạp dữ liệu vào PostgreSQL...")
            execute_values(
                cur,
                """
                INSERT INTO customers (customer_id, full_name, national_id, date_of_birth, city, kyc_status, risk_segment)
                VALUES %s
                """,
                customers,
                page_size=2000,
            )

            execute_values(
                cur,
                """
                INSERT INTO accounts (account_id, customer_id, account_type, branch_code, currency, account_status, opened_date)
                VALUES %s
                """,
                accounts,
                page_size=2000,
            )

            execute_values(
                cur,
                """
                INSERT INTO transactions (txn_id, account_id, txn_timestamp, txn_date, txn_type, channel, amount, currency, counterparty_acc, txn_status)
                VALUES %s
                """,
                transactions,
                page_size=5000,
            )

        conn.commit()
        print("4. HOÀN TẤT! Dữ liệu đã được nạp thành công vào database core_banking.")
    except Exception as e:
        conn.rollback()
        print(f"LỖI khi nạp dữ liệu: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()