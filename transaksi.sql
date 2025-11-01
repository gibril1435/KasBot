-- Create the database (if it doesn't exist)
CREATE DATABASE IF NOT EXISTS petty_cash_bot
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

-- Switch to the new database
USE petty_cash_bot;

-- ---
-- Table 1: Member
-- Stores information about your community members
-- ---
CREATE TABLE IF NOT EXISTS Member (
    -- The user's unique Telegram ID. This is the best Primary Key.
    telegram_id BIGINT PRIMARY KEY,
    
    -- The user's Telegram @username. Can be null if they don't have one.
    username VARCHAR(255) NULL UNIQUE,
    
    -- The user's full name, as provided by them.
    full_name VARCHAR(255) NOT NULL,
    
    -- 'true' (or 1) if they are a current member, 'false' (or 0) if they've left.
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Automatically records when the member was added to the bot.
    join_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    
) ENGINE=InnoDB;


-- ---
-- Table 2: Invoice
-- Acts as a ledger for all monthly payments owed
-- ---
CREATE TABLE IF NOT EXISTS Invoice (
    -- A simple, auto-incrementing unique ID for this specific bill.
    invoice_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    
    -- This links to the 'telegram_id' in the 'Member' table.
    member_id BIGINT NOT NULL,
    
    -- The month this payment is for (e.g., 1 for January, 11 for November).
    due_month INT NOT NULL,
    
    -- The year this payment is for (e.g., 2025).
    due_year SMALLINT NOT NULL,
    
    -- The amount owed in the smallest currency unit (e.g., 10000 for Rp. 10.000).
    amount_due INT NOT NULL,
    
    -- The current payment status, to be managed by the operator.
    -- UNPAID: Newly created
    -- PENDING: User submitted a receipt, awaiting operator
    -- PAID: Operator confirmed
    status ENUM('UNPAID', 'PENDING', 'PAID') NOT NULL DEFAULT 'UNPAID',
    
    -- A link to the receipt image (e.g., URL or file path)
    receipt_url VARCHAR(512) NULL,
    
    -- A timestamp for when the user submitted their proof of payment.
    submitted_at TIMESTAMP NULL DEFAULT NULL,
    
    -- ---
    -- Constraints and Indexes
    -- ---
    
    -- This creates the link between Invoice.member_id and Member.telegram_id.
    FOREIGN KEY (member_id) 
        REFERENCES Member(telegram_id)
        ON DELETE RESTRICT, -- Prevents deleting a member if they have invoices
        
    -- Add an index for faster queries when checking a user's debt
    INDEX idx_member_status (member_id, status),
    
    -- Add an index for faster queries when finding all users to remind for a specific month
    INDEX idx_due_date (due_year, due_month, status)
        
) ENGINE=InnoDB;