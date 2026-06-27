CREATE DATABASE IF NOT EXISTS college_enquiry;
USE college_enquiry;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS faqs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    question VARCHAR(255) NOT NULL,
    answer TEXT NOT NULL,
    category VARCHAR(80) NOT NULL DEFAULT 'General',
    keywords VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    matched_faq_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_chat_history_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_chat_history_faq FOREIGN KEY (matched_faq_id) REFERENCES faqs(id) ON DELETE SET NULL
);

INSERT INTO faqs (question, answer, category, keywords)
VALUES
    ('What is the admission process?', 'Admission is completed through the online application form, document verification, and fee payment after merit list approval.', 'Admissions', 'admission,apply,process,documents,merit'),
    ('How much are the course fees?', 'Fee details vary by program. Please check the fee structure page or contact the admissions office for the latest semester-wise breakdown.', 'Fees', 'fees,fee,course charges,tuition'),
    ('Which courses are available?', 'The college offers undergraduate and postgraduate programs in Computer Science, Commerce, Arts, and Science streams.', 'Courses', 'courses,programs,subjects,degree'),
    ('What are the college timings?', 'The college works from 9:00 AM to 4:00 PM on weekdays. Office hours may differ during exams and holidays.', 'Timings', 'timings,time,working hours,office hours')
ON DUPLICATE KEY UPDATE question = question;
