-- Очищення всіх даних у таблицях (зі скиданням AUTO_INCREMENT)
USE fop_forysyak_db;

SET FOREIGN_KEY_CHECKS = 0;

TRUNCATE TABLE sale_items;
TRUNCATE TABLE sales;
TRUNCATE TABLE purchase_invoice_items;
TRUNCATE TABLE purchase_invoices;
TRUNCATE TABLE products;
TRUNCATE TABLE suppliers;
TRUNCATE TABLE categories;
TRUNCATE TABLE users;

SET FOREIGN_KEY_CHECKS = 1;

-- Розкоментуй рядок нижче, щоб одразу створити адміністратора для входу в програму (логін admin, пароль admin123):
-- INSERT INTO users (full_name, login, password_hash, role) VALUES ('Форисяк В. В.', 'admin', SHA2('admin123', 256), 'адміністратор');
