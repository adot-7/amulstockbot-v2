import os, subprocess, sqlite3, time, json
from db import init_database, record_history, upsert_state

DATABASE_PATH = os.getenv("DATABASE_PATH", "state_and_history.db")
INTERVAL = int(os.getenv("INTERVAL", "60"))
CURL_COMMAND = [
    "curl",
    "--location",
    "--globoff",
    "https://shop.amul.com/api/1/entity/ms.products?fields[name]=1&fields[brand]=1&fields[categories]=1&fields[collections]=1&fields[alias]=1&fields[sku]=1&fields[price]=1&fields[compare_price]=1&fields[original_price]=1&fields[images]=1&fields[metafields]=1&fields[discounts]=1&fields[catalog_only]=1&fields[is_catalog]=1&fields[seller]=1&fields[available]=1&fields[inventory_quantity]=1&fields[net_quantity]=1&fields[num_reviews]=1&fields[avg_rating]=1&fields[inventory_low_stock_quantity]=1&fields[inventory_allow_out_of_stock]=1&fields[default_variant]=1&fields[variants]=1&fields[lp_seller_ids]=1&filters[0][field]=categories&filters[0][value][0]=protein&filters[0][operator]=in&filters[0][original]=1&facets=true&facetgroup=default_category_facet&limit=32&total=1&start=0&cdc=1m&substore=66505ff5145c16635e6cc74d"
]
connection = sqlite3.connect(database=DATABASE_PATH)
init_database(con=connection)

def ingest(con):
    cursor = con.cursor()
    result = subprocess.run(CURL_COMMAND, capture_output=True, text=True)
    if result.returncode!=0:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: Exited with returncode: {result.returncode}")
        return
    try:
        data = json.loads(result.stdout)['data']
    except Exception as e:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: API response not parseable: {e}")
    if len(data)==0:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: Data Field Empty")
        #TODO: Check other substore ids here
        return 
    for item in data:
        cursor.execute(f"""
            INSERT OR IGNORE INTO items (sku, name, price) 
            VALUES (?, ?, ?)
        """, (item['sku'], item['name'], item['price']))
        upsert_state(con=con, sku=item['sku'], is_in_stock=item['available'], quantity=item['inventory_quantity'])
    con.commit()
    record_history(con=con, event_type="Success", remarks=f"Successfully ingested/updated {len(data)} items")
    return 0

while True:
    if ingest(con=connection) == 0:
        connection.close()
        break
    time.sleep(INTERVAL)

