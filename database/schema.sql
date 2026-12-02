CREATE DATABASE IF NOT EXISTS fop_forysyak_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE fop_forysyak_db;

-- 1. Категорії товарів
CREATE TABLE categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- 2. Постачальники
CREATE TABLE suppliers (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    contact_person VARCHAR(120),
    phone VARCHAR(30),
    email VARCHAR(120),
    avg_delivery_days INT NOT NULL DEFAULT 3
);

-- 3. Товари
CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    category_id INT NOT NULL,
    unit VARCHAR(20) NOT NULL DEFAULT 'шт.',
    purchase_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    markup_percent DECIMAL(6, 2) NOT NULL DEFAULT 25.00,
    retail_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    stock_qty DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    safety_stock DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    last_sale_date DATE,
    FOREIGN KEY (category_id) REFERENCES categories(category_id)
);

-- 4. Користувачі системи
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    login VARCHAR(60) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'продавець-консультант'
);

-- 5. Прибуткові накладні
CREATE TABLE purchase_invoices (
    invoice_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_number VARCHAR(60) NOT NULL,
    supplier_id INT NOT NULL,
    receipt_date DATE NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    note VARCHAR(255),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
);

-- 6. Позиції прибуткових накладних
CREATE TABLE purchase_invoice_items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity DECIMAL(12, 3) NOT NULL,
    batch_purchase_price DECIMAL(12, 2) NOT NULL,
    line_total DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (invoice_id) REFERENCES purchase_invoices(invoice_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- 7. Продажі (чеки)
CREATE TABLE sales (
    sale_id INT AUTO_INCREMENT PRIMARY KEY,
    sale_datetime DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id INT NOT NULL,
    payment_method VARCHAR(30) NOT NULL DEFAULT 'готівка',
    total_amount DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    gross_profit DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 8. Позиції продажів
CREATE TABLE sale_items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity DECIMAL(12, 3) NOT NULL,
    sale_price DECIMAL(12, 2) NOT NULL,
    purchase_price_at_sale DECIMAL(12, 2) NOT NULL,
    line_total DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (sale_id) REFERENCES sales(sale_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
