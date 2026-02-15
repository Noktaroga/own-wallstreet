
from binance.client import Client
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("BINANCE_API_KEY")
api_secret = os.getenv("BINANCE_API_SECRET")

try:
    client = Client(api_key, api_secret)
    print("Client initialized")
    
    # Check for Earn methods
    methods = [m for m in dir(client) if 'earn' in m.lower() or 'simple' in m.lower()]
    print("Earn/Simple methods found:", methods)
    
except Exception as e:
    print(f"Error: {e}")
