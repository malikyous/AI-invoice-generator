"""
Database initialization script
Run this script to manually initialize the database schema
"""
import pymysql
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

db_config = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'invoice_generator'),
    'port': int(os.getenv('MYSQL_PORT', 3306)),
    'cursorclass': pymysql.cursors.DictCursor
}

def init_database():
    """Initialize database with required tables"""
    try:
        # First connect without database to create it if needed
        connection = pymysql.connect(
            host=db_config['host'],
            user=db_config['user'],
            password=db_config['password'],
            port=db_config['port']
        )
        
        with connection.cursor() as cursor:
            # Create database if it doesn't exist
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_config['database']}")
            connection.commit()
        
        connection.close()
        
        # Now connect to the database
        connection = pymysql.connect(**db_config)
        
        with connection.cursor() as cursor:
            # Create invoices table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    invoice_number VARCHAR(50) UNIQUE NOT NULL,
                    business_name VARCHAR(255),
                    business_address TEXT,
                    business_email VARCHAR(255),
                    business_phone VARCHAR(50),
                    client_name VARCHAR(255),
                    client_address TEXT,
                    client_email VARCHAR(255),
                    invoice_date DATE,
                    due_date DATE,
                    items JSON,
                    notes TEXT,
                    total DECIMAL(10, 2),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.commit()
            print("✓ Database initialized successfully")
            print(f"✓ Database: {db_config['database']}")
            print("✓ Table 'invoices' created/verified")
            return True
            
    except pymysql.Error as e:
        print(f"✗ Error initializing database: {e}")
        return False
    finally:
        if 'connection' in locals():
            connection.close()

if __name__ == '__main__':
    print("Initializing database...")
    init_database()
