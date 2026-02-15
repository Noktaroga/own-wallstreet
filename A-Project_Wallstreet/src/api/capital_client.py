import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

class CapitalClient:
    def __init__(self):
        self.api_key = os.getenv("CAPITAL_API_KEY")
        self.password = os.getenv("CAPITAL_API_PASSWORD")
        self.account_id = os.getenv("CAPITAL_ACCOUNT_ID")
        self.base_url = "https://api-capital.backend-capital.com/api/v1"
        self.session_token = None
        self.cst_token = None

    def create_session(self):
        if not self.api_key or not self.password:
            return False
            
        try:
            headers = {
                "X-CAP-API-KEY": self.api_key,
                "Content-Type": "application/json"
            }
            body = {
                "identifier": self.account_id,  # Usually email or username which I assumed is account ID or key
                "password": self.password
            }
            # Note: The identifier might be separate from account ID. 
            # Assuming ACCOUNT_ID is the identifier for login.
            
            response = requests.post(f"{self.base_url}/session", json=body, headers=headers)
            if response.status_code == 200:
                self.session_token = response.headers.get("X-SECURITY-TOKEN")
                self.cst_token = response.headers.get("CST")
                return True
            return False
        except Exception as e:
            print(f"Capital.com auth error: {e}")
            return False

    def get_account_info(self):
        if not self.session_token:
            if not self.create_session():
                return {}
        
        headers = {
            "X-SECURITY-TOKEN": self.session_token,
            "CST": self.cst_token
        }
        try:
            response = requests.get(f"{self.base_url}/accounts", headers=headers)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 401:
                # Retry once
                if self.create_session():
                    headers["X-SECURITY-TOKEN"] = self.session_token
                    headers["CST"] = self.cst_token
                    response = requests.get(f"{self.base_url}/accounts", headers=headers)
                    return response.json()
            return {}
        except Exception:
            return {}

    def get_market_metrics(self, symbol="BTCUSD"):
        # Fetch generic market info
        try:
            # Public endpoint maybe? Or needs authenticated session
            pass 
        except:
             pass
        return {}
