import os, subprocess, sqlite3, time, json
from db import *
from notify import notify

DATABASE_PATH = os.getenv("DATABASE_PATH", "state_and_history.db")
INTERVAL = int(os.getenv("INTERVAL", "60"))
CURL_COMMAND = [
    "curl",
    "--location",
    "--globoff",
    "https://shop.amul.com/api/1/entity/ms.products?fields[name]=1&fields[brand]=1&fields[categories]=1&fields[collections]=1&fields[alias]=1&fields[sku]=1&fields[price]=1&fields[compare_price]=1&fields[original_price]=1&fields[images]=1&fields[metafields]=1&fields[discounts]=1&fields[catalog_only]=1&fields[is_catalog]=1&fields[seller]=1&fields[available]=1&fields[inventory_quantity]=1&fields[net_quantity]=1&fields[num_reviews]=1&fields[avg_rating]=1&fields[inventory_low_stock_quantity]=1&fields[inventory_allow_out_of_stock]=1&fields[default_variant]=1&fields[variants]=1&fields[lp_seller_ids]=1&filters[0][field]=categories&filters[0][value][0]=protein&filters[0][operator]=in&filters[0][original]=1&facets=true&facetgroup=default_category_facet&limit=32&total=1&start=0&cdc=1m&substore=66505ff5145c16635e6cc74d"
    #blr url in case del down: "https://shop.amul.com/api/1/entity/ms.products?fields[name]=1&fields[brand]=1&fields[categories]=1&fields[collections]=1&fields[alias]=1&fields[sku]=1&fields[price]=1&fields[compare_price]=1&fields[original_price]=1&fields[images]=1&fields[metafields]=1&fields[discounts]=1&fields[catalog_only]=1&fields[is_catalog]=1&fields[seller]=1&fields[available]=1&fields[inventory_quantity]=1&fields[net_quantity]=1&fields[num_reviews]=1&fields[avg_rating]=1&fields[inventory_low_stock_quantity]=1&fields[inventory_allow_out_of_stock]=1&fields[default_variant]=1&fields[variants]=1&fields[lp_seller_ids]=1&filters[0][field]=categories&filters[0][value][0]=protein&filters[0][operator]=in&filters[0][original]=1&facets=true&facetgroup=default_category_facet&limit=24&total=1&start=0&cdc=1m&substore=66505ff0998183e1b1935c75"
    #del url: "https://shop.amul.com/api/1/entity/ms.products?fields[name]=1&fields[brand]=1&fields[categories]=1&fields[collections]=1&fields[alias]=1&fields[sku]=1&fields[price]=1&fields[compare_price]=1&fields[original_price]=1&fields[images]=1&fields[metafields]=1&fields[discounts]=1&fields[catalog_only]=1&fields[is_catalog]=1&fields[seller]=1&fields[available]=1&fields[inventory_quantity]=1&fields[net_quantity]=1&fields[num_reviews]=1&fields[avg_rating]=1&fields[inventory_low_stock_quantity]=1&fields[inventory_allow_out_of_stock]=1&fields[default_variant]=1&fields[variants]=1&fields[lp_seller_ids]=1&filters[0][field]=categories&filters[0][value][0]=protein&filters[0][operator]=in&filters[0][original]=1&facets=true&facetgroup=default_category_facet&limit=32&total=1&start=0&cdc=1m&substore=66505ff5145c16635e6cc74d"
]

con = sqlite3.connect(DATABASE_PATH)
init_database(con=con)

def main(connection):
    if is_items_empty(con=connection) == 0:
        raise RuntimeError("Items table is empty. Run ingest_items.py first.")
    result = subprocess.run(CURL_COMMAND, capture_output=True, text=True)
    if result.returncode!=0:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: Exited with returncode: {result.returncode}")
        return
    try:
        data = json.loads(result.stdout)
        fileBaseUrl = data['fileBaseUrl']
        data = data['data']
    except Exception as e:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: API response not parseable: {e}")
        return
    if len(data)==0:
        record_history(con=connection, event_type="Error", remarks=f"Main Function: Data Field Empty")
        #TODO: Check other substore ids here
        return 
    items_to_notify = fetch_to_notify_items(connection)
    current_items = {item['sku']: item for item in data} # {'sku1': item1, 'sku2': item2}
    # item['sku'], item['name'], item['price'], item['inventory_quantity'], item['available']
    for item in items_to_notify:
        current = current_items.get(item)
        if current == None:
            record_history(con=connection, event_type="Error", remarks=f"Main Function: Cannot find {item} in the API response.")
            return
        prev = load_current_state(con=connection, sku=item)
        upsert_state(con=connection, sku=item, is_in_stock=current['available'], quantity=current['inventory_quantity'])
        if prev == 0 and current['available']==1: #prev == 0 and load_current_state() 
            print(f"{item} is available now")
            notify(con=connection, alias=current['alias'], name=current['name'], baseUrl=fileBaseUrl, image_link=current['images'][0]['image'], quantity=current['inventory_quantity'], available=current['available'])
            record_history(con=connection, event_type='Item In Stock', remarks=f"{current['name']} is now in stock. Quantiity: {current['inventory_quantity']}")
        elif prev==1 and current['available']==0:
            print(f"{item} is NOT available now")
            notify(con=connection, alias=current['alias'], name=current['name'], baseUrl=fileBaseUrl, image_link=current['images'][0]['image'], quantity=current['inventory_quantity'], available=current['available'])
            record_history(con=connection, event_type='Item Out Of Stock', remarks=f"{current['name']} is now out of stock. Quantiity: {current['inventory_quantity']}")
while True:
    main(connection=con)
    print(f"Executed. Re-running in {INTERVAL} seconds")
    time.sleep(INTERVAL)