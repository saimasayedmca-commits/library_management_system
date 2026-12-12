-- ============================================================================
-- Library Management System - MySQL 8.0+ schema and sample data
-- Run with:  mysql -u root -p < database/library.sql
-- (or open in MySQL Workbench and execute the whole script, or run
--  `python setup_database.py` from the project folder)
-- WARNING: this script DROPS and recreates all tables (data is reset).
-- ============================================================================

CREATE DATABASE IF NOT EXISTS library_management
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE library_management;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS fines;
DROP TABLE IF EXISTS `returns`;
DROP TABLE IF EXISTS issue_records;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS settings;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------------
-- 1. users (administrators)
-- ---------------------------------------------------------------------------
CREATE TABLE users (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    username       VARCHAR(50)  NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,
    full_name      VARCHAR(100) NOT NULL,
    role           ENUM('Admin','Librarian') NOT NULL DEFAULT 'Admin',
    created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_username UNIQUE (username)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 2. students
-- ---------------------------------------------------------------------------
CREATE TABLE students (
    student_id        INT AUTO_INCREMENT PRIMARY KEY,
    full_name         VARCHAR(100) NOT NULL,
    roll_number       VARCHAR(30)  NOT NULL,
    department        VARCHAR(100) NOT NULL,
    course            VARCHAR(100) NOT NULL,
    semester          TINYINT UNSIGNED NOT NULL,
    phone             VARCHAR(15)  NOT NULL,
    email             VARCHAR(120) NOT NULL,
    registration_date DATE NOT NULL,
    CONSTRAINT uq_students_roll UNIQUE (roll_number),
    CONSTRAINT ck_students_semester CHECK (semester BETWEEN 1 AND 12),
    INDEX idx_students_name (full_name)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 3. categories
-- ---------------------------------------------------------------------------
CREATE TABLE categories (
    category_id    INT AUTO_INCREMENT PRIMARY KEY,
    category_name  VARCHAR(80) NOT NULL,
    CONSTRAINT uq_categories_name UNIQUE (category_name)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 4. books
-- ---------------------------------------------------------------------------
CREATE TABLE books (
    book_id            INT AUTO_INCREMENT PRIMARY KEY,
    isbn               VARCHAR(20)  NOT NULL,
    title              VARCHAR(255) NOT NULL,
    author             VARCHAR(150) NOT NULL,
    publisher          VARCHAR(150) NULL,
    category_id        INT NOT NULL,
    publication_year   SMALLINT UNSIGNED NOT NULL,
    total_quantity     INT NOT NULL,
    available_quantity INT NOT NULL,
    CONSTRAINT uq_books_isbn UNIQUE (isbn),
    CONSTRAINT fk_books_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_books_total CHECK (total_quantity >= 0),
    CONSTRAINT ck_books_available CHECK (available_quantity >= 0 AND available_quantity <= total_quantity),
    INDEX idx_books_title (title),
    INDEX idx_books_author (author)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 5. issue_records
-- ---------------------------------------------------------------------------
CREATE TABLE issue_records (
    issue_id    INT AUTO_INCREMENT PRIMARY KEY,
    student_id  INT NOT NULL,
    book_id     INT NOT NULL,
    issue_date  DATE NOT NULL,
    due_date    DATE NOT NULL,
    status      ENUM('Issued','Returned') NOT NULL DEFAULT 'Issued',
    issued_by   INT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_issue_student FOREIGN KEY (student_id)
        REFERENCES students(student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_issue_book FOREIGN KEY (book_id)
        REFERENCES books(book_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_issue_user FOREIGN KEY (issued_by)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT ck_issue_dates CHECK (due_date >= issue_date),
    INDEX idx_issue_student_status (student_id, status),
    INDEX idx_issue_book_status (book_id, status),
    INDEX idx_issue_due (due_date)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 6. returns (one row per issue record - UNIQUE prevents double return)
-- ---------------------------------------------------------------------------
CREATE TABLE `returns` (
    return_id     INT AUTO_INCREMENT PRIMARY KEY,
    issue_id      INT NOT NULL,
    return_date   DATE NOT NULL,
    days_overdue  INT NOT NULL DEFAULT 0,
    fine_amount   DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    processed_by  INT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_returns_issue UNIQUE (issue_id),
    CONSTRAINT fk_returns_issue FOREIGN KEY (issue_id)
        REFERENCES issue_records(issue_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_returns_user FOREIGN KEY (processed_by)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT ck_returns_values CHECK (days_overdue >= 0 AND fine_amount >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 7. fines (created when a book is returned late; payment recorded later)
-- ---------------------------------------------------------------------------
CREATE TABLE fines (
    fine_id         INT AUTO_INCREMENT PRIMARY KEY,
    return_id       INT NOT NULL,
    student_id      INT NOT NULL,
    amount          DECIMAL(10,2) NOT NULL,
    status          ENUM('Pending','Paid') NOT NULL DEFAULT 'Pending',
    payment_date    DATETIME NULL,
    payment_method  VARCHAR(20) NULL,
    collected_by    INT NULL,
    CONSTRAINT uq_fines_return UNIQUE (return_id),
    CONSTRAINT fk_fines_return FOREIGN KEY (return_id)
        REFERENCES `returns`(return_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fines_student FOREIGN KEY (student_id)
        REFERENCES students(student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fines_user FOREIGN KEY (collected_by)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT ck_fines_amount CHECK (amount > 0),
    INDEX idx_fines_status (status)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- Extra table: settings (configurable fine per day, loan period, borrow limit)
-- ---------------------------------------------------------------------------
CREATE TABLE settings (
    setting_key    VARCHAR(50)  PRIMARY KEY,
    setting_value  VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

-- ============================================================================
-- SAMPLE DATA
-- Login:  admin / Admin@123
-- ============================================================================
INSERT INTO users (user_id, username, password_hash, full_name, role) VALUES
(1, 'admin', 'pbkdf2_sha256$200000$0936046c8db441090c3726e1bbf31ccd$c81632ba39b55291b5de91d2d856592f768147939c750613f1e3db345dfbb6de', 'Library Administrator', 'Admin');

INSERT INTO settings (setting_key, setting_value) VALUES
('fine_per_day', '2.00'),
('loan_period_days', '14'),
('max_books_per_student', '3'),
('theme', 'Light');

INSERT INTO categories (category_id, category_name) VALUES
(1, 'Computer Science'),
(2, 'Mathematics'),
(3, 'Physics'),
(4, 'Fiction'),
(5, 'Management'),
(6, 'Electronics'),
(7, 'History'),
(8, 'Biography');

INSERT INTO books (book_id, isbn, title, author, publisher, category_id, publication_year, total_quantity, available_quantity) VALUES
(1,  '9780262033848', 'Introduction to Algorithms', 'Thomas H. Cormen, Charles E. Leiserson', 'MIT Press', 1, 2009, 5, 5),
(2,  '9780132350884', 'Clean Code', 'Robert C. Martin', 'Prentice Hall', 1, 2008, 4, 4),
(3,  '9780134685991', 'Effective Java', 'Joshua Bloch', 'Addison-Wesley', 1, 2018, 3, 3),
(4,  '9780135957059', 'The Pragmatic Programmer', 'Andrew Hunt, David Thomas', 'Addison-Wesley', 1, 2019, 3, 3),
(5,  '9781491946008', 'Fluent Python', 'Luciano Ramalho', 'O''Reilly Media', 1, 2015, 4, 4),
(6,  '9780073523323', 'Database System Concepts', 'Abraham Silberschatz, Henry Korth', 'McGraw-Hill', 1, 2010, 5, 5),
(7,  '9780132126953', 'Computer Networks', 'Andrew S. Tanenbaum', 'Pearson', 1, 2010, 4, 4),
(8,  '9781118063330', 'Operating System Concepts', 'Abraham Silberschatz, Peter Galvin', 'Wiley', 1, 2012, 4, 4),
(9,  '9780073383095', 'Discrete Mathematics and Its Applications', 'Kenneth H. Rosen', 'McGraw-Hill', 2, 2011, 3, 3),
(10, '9780470458365', 'Advanced Engineering Mathematics', 'Erwin Kreyszig', 'Wiley', 2, 2011, 4, 4),
(11, '9780070529199', 'Concepts of Modern Physics', 'Arthur Beiser', 'McGraw-Hill', 3, 2002, 3, 3),
(12, '9788185986173', 'The Guide', 'R. K. Narayan', 'Indian Thought Publications', 4, 1958, 3, 3),
(13, '9788173711466', 'Wings of Fire', 'A. P. J. Abdul Kalam', 'Universities Press', 8, 1999, 4, 4),
(14, '9780134527604', 'Management', 'Stephen P. Robbins, Mary Coulter', 'Pearson', 5, 2017, 3, 3),
(15, '9780199339136', 'Microelectronic Circuits', 'Adel S. Sedra, Kenneth C. Smith', 'Oxford University Press', 6, 2014, 3, 3),
(16, '9780330396110', 'India After Gandhi', 'Ramachandra Guha', 'Picador', 7, 2007, 2, 2),
(17, '9780133943030', 'Software Engineering', 'Ian Sommerville', 'Pearson', 1, 2015, 4, 4),
(18, '9780134610993', 'Artificial Intelligence: A Modern Approach', 'Stuart Russell, Peter Norvig', 'Pearson', 1, 2020, 4, 4);

INSERT INTO students (student_id, full_name, roll_number, department, course, semester, phone, email, registration_date) VALUES
(1,  'Aarav Sharma',   'MCA2401', 'Computer Applications', 'MCA',            2, '9876543210', 'aarav.sharma@example.com',   CURDATE() - INTERVAL 120 DAY),
(2,  'Priya Nair',     'MCA2402', 'Computer Applications', 'MCA',            2, '9876543211', 'priya.nair@example.com',     CURDATE() - INTERVAL 118 DAY),
(3,  'Rahul Verma',    'MCA2403', 'Computer Applications', 'MCA',            2, '9876543212', 'rahul.verma@example.com',    CURDATE() - INTERVAL 117 DAY),
(4,  'Sneha Reddy',    'MCA2404', 'Computer Applications', 'MCA',            2, '9876543213', 'sneha.reddy@example.com',    CURDATE() - INTERVAL 115 DAY),
(5,  'Karthik Iyer',   'MCA2405', 'Computer Applications', 'MCA',            2, '9876543214', 'karthik.iyer@example.com',   CURDATE() - INTERVAL 110 DAY),
(6,  'Ananya Gupta',   'BCA2301', 'Computer Applications', 'BCA',            5, '9123456780', 'ananya.gupta@example.com',   CURDATE() - INTERVAL 300 DAY),
(7,  'Mohammed Faiz',  'BCA2302', 'Computer Applications', 'BCA',            5, '9123456781', 'mohammed.faiz@example.com',  CURDATE() - INTERVAL 298 DAY),
(8,  'Divya Menon',    'MSC2401', 'Mathematics',           'M.Sc Mathematics', 2, '9123456782', 'divya.menon@example.com',    CURDATE() - INTERVAL 90 DAY),
(9,  'Rohan Das',      'BTE2201', 'Electronics',           'B.Tech ECE',     7, '9123456783', 'rohan.das@example.com',      CURDATE() - INTERVAL 500 DAY),
(10, 'Neha Kulkarni',  'MBA2401', 'Management',            'MBA',            2, '9123456784', 'neha.kulkarni@example.com',  CURDATE() - INTERVAL 85 DAY),
(11, 'Vikram Singh',   'MCA2406', 'Computer Applications', 'MCA',            2, '9988776655', 'vikram.singh@example.com',   CURDATE() - INTERVAL 60 DAY),
(12, 'Lakshmi Pillai', 'BCA2303', 'Computer Applications', 'BCA',            5, '9988776656', 'lakshmi.pillai@example.com', CURDATE() - INTERVAL 45 DAY);

-- Issue records: ids 1-8 are already returned, ids 9-18 are currently issued
-- (some of them overdue). Loan period in the sample data is 14 days.
INSERT INTO issue_records (issue_id, student_id, book_id, issue_date, due_date, status, issued_by) VALUES
(1,  1,  4,  CURDATE() - INTERVAL 40 DAY, CURDATE() - INTERVAL 26 DAY, 'Returned', 1),
(2,  2,  1,  CURDATE() - INTERVAL 35 DAY, CURDATE() - INTERVAL 21 DAY, 'Returned', 1),
(3,  3,  2,  CURDATE() - INTERVAL 45 DAY, CURDATE() - INTERVAL 31 DAY, 'Returned', 1),
(4,  6,  7,  CURDATE() - INTERVAL 30 DAY, CURDATE() - INTERVAL 16 DAY, 'Returned', 1),
(5,  9,  15, CURDATE() - INTERVAL 22 DAY, CURDATE() - INTERVAL 8 DAY,  'Returned', 1),
(6,  11, 17, CURDATE() - INTERVAL 12 DAY, CURDATE() + INTERVAL 2 DAY,  'Returned', 1),
(7,  5,  10, CURDATE() - INTERVAL 50 DAY, CURDATE() - INTERVAL 36 DAY, 'Returned', 1),
(8,  12, 16, CURDATE() - INTERVAL 33 DAY, CURDATE() - INTERVAL 19 DAY, 'Returned', 1),
(9,  1,  1,  CURDATE() - INTERVAL 5 DAY,  CURDATE() + INTERVAL 9 DAY,  'Issued', 1),
(10, 1,  2,  CURDATE() - INTERVAL 20 DAY, CURDATE() - INTERVAL 6 DAY,  'Issued', 1),
(11, 2,  3,  CURDATE() - INTERVAL 3 DAY,  CURDATE() + INTERVAL 11 DAY, 'Issued', 1),
(12, 3,  6,  CURDATE() - INTERVAL 30 DAY, CURDATE() - INTERVAL 16 DAY, 'Issued', 1),
(13, 4,  18, CURDATE() - INTERVAL 2 DAY,  CURDATE() + INTERVAL 12 DAY, 'Issued', 1),
(14, 5,  5,  CURDATE() - INTERVAL 10 DAY, CURDATE() + INTERVAL 4 DAY,  'Issued', 1),
(15, 6,  12, CURDATE() - INTERVAL 18 DAY, CURDATE() - INTERVAL 4 DAY,  'Issued', 1),
(16, 7,  13, CURDATE() - INTERVAL 1 DAY,  CURDATE() + INTERVAL 13 DAY, 'Issued', 1),
(17, 8,  9,  CURDATE() - INTERVAL 7 DAY,  CURDATE() + INTERVAL 7 DAY,  'Issued', 1),
(18, 10, 14, CURDATE() - INTERVAL 25 DAY, CURDATE() - INTERVAL 11 DAY, 'Issued', 1);

-- Returns (fine rate in the sample data: 2.00 per overdue day)
INSERT INTO `returns` (return_id, issue_id, return_date, days_overdue, fine_amount, processed_by) VALUES
(1, 1, CURDATE() - INTERVAL 28 DAY, 0,  0.00,  1),
(2, 2, CURDATE() - INTERVAL 15 DAY, 6,  12.00, 1),
(3, 3, CURDATE() - INTERVAL 20 DAY, 11, 22.00, 1),
(4, 4, CURDATE() - INTERVAL 10 DAY, 6,  12.00, 1),
(5, 5, CURDATE() - INTERVAL 5 DAY,  3,  6.00,  1),
(6, 6, CURDATE() - INTERVAL 3 DAY,  0,  0.00,  1),
(7, 7, CURDATE() - INTERVAL 38 DAY, 0,  0.00,  1),
(8, 8, CURDATE() - INTERVAL 12 DAY, 7,  14.00, 1);

INSERT INTO fines (fine_id, return_id, student_id, amount, status, payment_date, payment_method, collected_by) VALUES
(1, 2, 2,  12.00, 'Paid',    NOW() - INTERVAL 14 DAY, 'Cash', 1),
(2, 3, 3,  22.00, 'Pending', NULL, NULL, NULL),
(3, 4, 6,  12.00, 'Paid',    NOW() - INTERVAL 9 DAY,  'UPI',  1),
(4, 5, 9,  6.00,  'Pending', NULL, NULL, NULL),
(5, 8, 12, 14.00, 'Paid',    NOW() - INTERVAL 11 DAY, 'Cash', 1);

-- Make available_quantity consistent with the currently issued records
UPDATE books b
SET b.available_quantity = b.total_quantity - (
    SELECT COUNT(*) FROM issue_records i
    WHERE i.book_id = b.book_id AND i.status = 'Issued'
)
WHERE b.book_id > 0;
