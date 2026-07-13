CREATE DATABASE IF NOT EXISTS hcp_crm;

CREATE USER IF NOT EXISTS 'hcp_user'@'localhost' IDENTIFIED BY 'hcp_password';
CREATE USER IF NOT EXISTS 'hcp_user'@'%' IDENTIFIED BY 'hcp_password';

GRANT ALL PRIVILEGES ON hcp_crm.* TO 'hcp_user'@'localhost';
GRANT ALL PRIVILEGES ON hcp_crm.* TO 'hcp_user'@'%';

FLUSH PRIVILEGES;

