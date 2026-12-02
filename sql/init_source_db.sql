-- 1. Bảng Khách hàng (Customers)
CREATE TABLE IF NOT EXISTS customers (
    customer_id      VARCHAR(20) PRIMARY KEY,
    full_name        VARCHAR(150) NOT NULL,
    national_id      VARCHAR(20),          -- Cố tình cho phép NULL để tuần sau giả lập lỗi thiếu KYC
    date_of_birth    DATE,
    city             VARCHAR(100),
    kyc_status       VARCHAR(20) DEFAULT 'VERIFIED', -- VERIFIED, PENDING, EXPIRED
    risk_segment     VARCHAR(20) DEFAULT 'LOW',      -- LOW, MEDIUM, HIGH
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Bảng Tài khoản (Accounts)
CREATE TABLE IF NOT EXISTS accounts (
    account_id       VARCHAR(25) PRIMARY KEY,
    customer_id      VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    account_type     VARCHAR(20) NOT NULL, -- SAVINGS, CHECKING, CREDIT
    branch_code      VARCHAR(10) NOT NULL, -- VD: HCM01, HN01, DN01
    currency         VARCHAR(3) DEFAULT 'VND',
    account_status   VARCHAR(20) DEFAULT 'ACTIVE', -- ACTIVE, DORMANT, FROZEN
    opened_date      DATE NOT NULL,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Bảng Giao dịch (Transactions)
-- Lưu ý: Không đặt constraint quá chặt (như CHECK amount > 0) ở bảng nguồn
-- để tuần sau chúng ta giả lập được dữ liệu bẩn chảy vào pipeline và xử lý ở tầng Silver.
CREATE TABLE IF NOT EXISTS transactions (
    txn_id           VARCHAR(40),          -- Cố tình chưa đặt PRIMARY KEY để giả lập lỗi giao dịch trùng (duplicate)
    account_id       VARCHAR(25) NOT NULL,
    txn_timestamp    TIMESTAMP NOT NULL,
    txn_date         DATE NOT NULL,        -- Dùng để lọc Incremental Extract theo ngày
    txn_type         VARCHAR(20) NOT NULL, -- DEPOSIT, WITHDRAWAL, TRANSFER_IN, TRANSFER_OUT, PAYMENT
    channel          VARCHAR(20) NOT NULL, -- MOBILE_APP, ATM, COUNTER, WEB
    amount           NUMERIC(18, 2) NOT NULL,
    currency         VARCHAR(3) DEFAULT 'VND',
    counterparty_acc VARCHAR(25),
    txn_status       VARCHAR(20) NOT NULL, -- SUCCESS, FAILED, REVERSED
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tạo Index trên cột txn_date để sau này Python kéo dữ liệu theo ngày cực nhanh
CREATE INDEX IF NOT EXISTS idx_transactions_txn_date ON transactions(txn_date);
CREATE INDEX IF NOT EXISTS idx_transactions_account_id ON transactions(account_id);