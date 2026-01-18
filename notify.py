import os, subprocess
from db import record_history

IMAGE_DIMENSION = '360x360'
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "amulstockbot-qwerty")

def notify(con, alias:str, name: str, baseUrl: str, image_link:str, quantity:str, available:int):
    imageUrl = f"{baseUrl}{image_link[:-4]}-{IMAGE_DIMENSION}.png"
    if available==0:
        message = f'OUT OF STOCK 🐮\nItem: {name}'
        actions = 'Actions:'
    elif available==1:
        message = f'IN STOCK 🐮\nItem: {name}\nQuantity:{quantity}'
        actions = f"Actions: view, Check it out, https://shop.amul.com/en/product/{alias}, clear=true"
    else:
        record_history(con=con, event_type="Error", remarks="Notify: Invalid available state received.")
        return        
    curl_command = [
        "curl",
        # "-H", f"Click: https://shop.amul.com/en/product/{alias}",
        "-H", f"Attach: {imageUrl}",
        "-H", actions,
        "-d", message,
        f"ntfy.sh/{NTFY_TOPIC}"
    ]
    result = subprocess.run(curl_command, capture_output=True, text=True)
    if result.returncode!=0:
        record_history(con=con, event_type="Error", remarks=f"Notify: Exited with returncode: {result.returncode} and Error: {result.stderr}")
        return
    record_history(con=con, event_type="Notified", remarks=f"Notified about the item: {name}. Available(0 if not in stock):{available}")
    return
