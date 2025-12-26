"""
Database Setup - SQLite with Sample Business Data
Creates tables: sales, customers, products, dates
"""
import sqlite3
import os
import random
from datetime import datetime, timedelta
from pathlib import Path


DB_PATH = Path(__file__).parent / "study_analytics.db"


def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def get_schema_description() -> str:
    """Get human-readable schema for LLM prompts"""
    return """
DATABASE SCHEMA:

TABLE: products
- product_id (INTEGER, PRIMARY KEY)
- product_name (TEXT) - e.g., "Laptop Pro", "Wireless Mouse"
- category (TEXT) - e.g., "Electronics", "Accessories", "Software"
- unit_price (REAL) - Price per unit
- cost_price (REAL) - Cost to company

TABLE: customers
- customer_id (INTEGER, PRIMARY KEY)
- customer_name (TEXT)
- email (TEXT)
- city (TEXT) - e.g., "New York", "Los Angeles", "Chicago"
- state (TEXT) - e.g., "NY", "CA", "IL"
- join_date (DATE) - When customer joined

TABLE: sales
- sale_id (INTEGER, PRIMARY KEY)
- product_id (INTEGER, FOREIGN KEY -> products)
- customer_id (INTEGER, FOREIGN KEY -> customers)
- quantity (INTEGER)
- sale_date (DATE)
- total_amount (REAL)
- discount_percent (REAL)

TABLE: dates (Date dimension for analytics)
- date_id (INTEGER, PRIMARY KEY)
- full_date (DATE)
- year (INTEGER)
- month (INTEGER)
- month_name (TEXT) - e.g., "January", "February"
- quarter (INTEGER)
- day_of_week (INTEGER)
- day_name (TEXT) - e.g., "Monday", "Tuesday"
- is_weekend (INTEGER) - 0 or 1

RELATIONSHIPS:
- sales.product_id -> products.product_id
- sales.customer_id -> customers.customer_id
"""


def create_tables(conn):
    """Create database tables"""
    cursor = conn.cursor()
    
    # Products table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL,
            cost_price REAL NOT NULL
        )
    """)
    
    # Customers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            email TEXT,
            city TEXT,
            state TEXT,
            join_date DATE
        )
    """)
    
    # Sales table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            sale_date DATE NOT NULL,
            total_amount REAL NOT NULL,
            discount_percent REAL DEFAULT 0,
            FOREIGN KEY (product_id) REFERENCES products(product_id),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
    """)
    
    # Dates dimension table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dates (
            date_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_date DATE UNIQUE NOT NULL,
            year INTEGER,
            month INTEGER,
            month_name TEXT,
            quarter INTEGER,
            day_of_week INTEGER,
            day_name TEXT,
            is_weekend INTEGER
        )
    """)
    
    conn.commit()


def populate_sample_data(conn):
    """Insert sample business data"""
    cursor = conn.cursor()
    
    # Check if data already exists
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] > 0:
        return  # Data already exists
    
    # Products
    products = [
        ("Laptop Pro 15", "Electronics", 1299.99, 899.99),
        ("Laptop Basic 14", "Electronics", 699.99, 450.00),
        ("Wireless Mouse", "Accessories", 49.99, 25.00),
        ("Mechanical Keyboard", "Accessories", 129.99, 65.00),
        ("USB-C Hub", "Accessories", 79.99, 35.00),
        ("Monitor 27 inch", "Electronics", 449.99, 280.00),
        ("Webcam HD", "Accessories", 89.99, 45.00),
        ("Office Suite License", "Software", 149.99, 50.00),
        ("Antivirus Annual", "Software", 59.99, 15.00),
        ("Cloud Storage 1TB", "Software", 99.99, 30.00),
        ("Tablet Pro", "Electronics", 899.99, 600.00),
        ("Wireless Earbuds", "Accessories", 159.99, 80.00),
        ("Smart Watch", "Electronics", 299.99, 180.00),
        ("External SSD 1TB", "Accessories", 129.99, 70.00),
        ("Graphics Card", "Electronics", 599.99, 400.00),
    ]
    cursor.executemany(
        "INSERT INTO products (product_name, category, unit_price, cost_price) VALUES (?, ?, ?, ?)",
        products
    )
    
    # Customers
    cities = [
        ("New York", "NY"), ("Los Angeles", "CA"), ("Chicago", "IL"),
        ("Houston", "TX"), ("Phoenix", "AZ"), ("Philadelphia", "PA"),
        ("San Antonio", "TX"), ("San Diego", "CA"), ("Dallas", "TX"),
        ("San Jose", "CA"), ("Austin", "TX"), ("Seattle", "WA"),
        ("Denver", "CO"), ("Boston", "MA"), ("Miami", "FL")
    ]
    
    first_names = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", 
                   "Michael", "Linda", "William", "Elizabeth", "David", "Barbara",
                   "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah",
                   "Charles", "Karen", "Daniel", "Nancy", "Matthew", "Lisa"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
                  "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez",
                  "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore"]
    
    customers = []
    for i in range(50):
        fname = random.choice(first_names)
        lname = random.choice(last_names)
        city, state = random.choice(cities)
        join_date = datetime(2023, 1, 1) + timedelta(days=random.randint(0, 700))
        customers.append((
            f"{fname} {lname}",
            f"{fname.lower()}.{lname.lower()}{i}@email.com",
            city,
            state,
            join_date.strftime("%Y-%m-%d")
        ))
    
    cursor.executemany(
        "INSERT INTO customers (customer_name, email, city, state, join_date) VALUES (?, ?, ?, ?, ?)",
        customers
    )
    
    # Dates dimension (2023-2025)
    month_names = ["January", "February", "March", "April", "May", "June",
                   "July", "August", "September", "October", "November", "December"]
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2025, 12, 31)
    current = start_date
    
    dates = []
    while current <= end_date:
        dates.append((
            current.strftime("%Y-%m-%d"),
            current.year,
            current.month,
            month_names[current.month - 1],
            (current.month - 1) // 3 + 1,
            current.weekday(),
            day_names[current.weekday()],
            1 if current.weekday() >= 5 else 0
        ))
        current += timedelta(days=1)
    
    cursor.executemany(
        "INSERT INTO dates (full_date, year, month, month_name, quarter, day_of_week, day_name, is_weekend) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        dates
    )
    
    # Sales data (realistic patterns)
    sales = []
    sale_date = datetime(2023, 1, 1)
    
    # Generate sales with seasonal patterns
    for _ in range(2000):
        product_id = random.randint(1, 15)
        customer_id = random.randint(1, 50)
        
        # Get product price
        cursor.execute("SELECT unit_price FROM products WHERE product_id = ?", (product_id,))
        unit_price = cursor.fetchone()[0]
        
        # Seasonal quantity variation
        month = sale_date.month
        base_qty = random.randint(1, 5)
        
        # Higher sales in Q4 (holiday season)
        if month in [11, 12]:
            quantity = base_qty + random.randint(1, 3)
        # Lower in Q1
        elif month in [1, 2]:
            quantity = max(1, base_qty - 1)
        else:
            quantity = base_qty
        
        discount = random.choice([0, 0, 0, 5, 10, 15, 20])  # Most sales no discount
        total = unit_price * quantity * (1 - discount/100)
        
        sales.append((
            product_id,
            customer_id,
            quantity,
            sale_date.strftime("%Y-%m-%d"),
            round(total, 2),
            discount
        ))
        
        # Move to next sale (0-3 days gap)
        sale_date += timedelta(days=random.randint(0, 2))
        if sale_date > datetime(2025, 12, 25):
            sale_date = datetime(2023, 1, 1) + timedelta(days=random.randint(0, 30))
    
    cursor.executemany(
        "INSERT INTO sales (product_id, customer_id, quantity, sale_date, total_amount, discount_percent) VALUES (?, ?, ?, ?, ?, ?)",
        sales
    )
    
    conn.commit()
    print(f"✅ Database populated with sample data at {DB_PATH}")


def init_database():
    """Initialize the database with tables and sample data"""
    conn = get_db_connection()
    try:
        create_tables(conn)
        populate_sample_data(conn)
        return True
    except Exception as e:
        print(f"❌ Database init error: {e}")
        return False
    finally:
        conn.close()


def get_table_stats():
    """Get row counts for all tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    stats = {}
    for table in ["products", "customers", "sales", "dates"]:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        stats[table] = cursor.fetchone()[0]
    
    conn.close()
    return stats


if __name__ == "__main__":
    init_database()
    print("Database stats:", get_table_stats())
