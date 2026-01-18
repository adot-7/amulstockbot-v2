import datetime

def init_database(con):
    cursor = con.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            sku TEXT PRIMARY KEY,
            name TEXT UNIQUE,
            price INT,
            notify INT NOT NULL DEFAULT 0
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_items_notify 
        ON items(notify)
    """) #AI helped me with this statement to improve performance by indexing this attribute because i check for notify=1 every minute in the script

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS current_state (
            sku TEXT PRIMARY KEY,
            is_in_stock INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            last_updated TEXT NOT NULL,
            FOREIGN KEY (sku) REFERENCES items(sku)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            created_at TEXT NOT NULL,
            remarks TEXT
        )
    """)

    con.commit()
def load_current_state(con, sku:str):
    """
    0 [not in stock] 
    """
    cursor = con.cursor()
    result = cursor.execute(f"SELECT is_in_stock FROM current_state WHERE sku=?", (sku, )).fetchone() #AI helped me here realise that SQL injection can be performed if i used formatted strings so i followed the ? and then tuple input method
    if result is None: return None #Item's last state is not known
    return int(result[0])
def upsert_state(con, sku:str, is_in_stock:int, quantity:int):
    """
    is_in_stock: 0[if not in stock] 
    """
    cursor = con.cursor()
    cursor.execute(f"""
        INSERT INTO current_state (sku, is_in_stock, quantity, last_updated)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(sku) DO UPDATE SET
            quantity = excluded.quantity,
            is_in_stock = excluded.is_in_stock,
            last_updated = excluded.last_updated
    """, (sku, is_in_stock, quantity, datetime.datetime.now(tz=datetime.timezone(datetime.timedelta(hours=5, minutes=30))))
    )
    con.commit()
def record_history(con, event_type:str, remarks:str = ""):
    cursor = con.cursor()
    cursor.execute("""
        INSERT INTO history (event_type, created_at, remarks) 
        VALUES (?, ?, ?)
    """, (event_type, datetime.datetime.now(tz=datetime.timezone(datetime.timedelta(hours=5, minutes=30))), remarks))
    con.commit()
def fetch_to_notify_items(con):
    """
    Docstring for fetch_to_notify_items
    
    :param con: sqlite3 connection object

    output: ['DBDCP45_02', 'DBDCP45_01', etc]
    """
    cursor = con.cursor()
    result = cursor.execute("SELECT sku FROM items WHERE notify=1").fetchall()
    result = [i[0] for i in result] 
    return result
def is_items_empty(con):
    """
    Docstring for is_items_empty
    
    :param con: sqlite3 connection object
    
    Returns 0 if the items table is empty
    """
    cursor = con.cursor()
    result = cursor.execute("SELECT EXISTS (SELECT 1 FROM items)").fetchone()[0]
    return result