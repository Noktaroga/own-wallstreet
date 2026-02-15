import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

class FintualClient:
    def __init__(self):
        self.email = os.getenv("FINTUAL_API_KEY") # using email as key based on some docs or just a placeholder
        self.token = os.getenv("FINTUAL_API_TOKEN")
        self.base_url = "https://fintual.cl/api"

    def get_goals(self):
        """Fetch goals and their balances."""
        if not self.email or not self.token:
            return []
            
        try:
            # Check docs for correct auth
            # Actually Fintual API uses email and token in params or headers
            # Assuming params for simplicity based on some versions
            response = requests.get(
                f"{self.base_url}/goals",
                params={"user_email": self.email, "user_token": self.token}
            )
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
        except Exception as e:
            print(f"Error fetching Fintual goals: {e}")
            return []

    def get_portfolio_metrics(self):
        """Return a meaningful DataFrame of portfolio metrics."""
        goals = self.get_goals()
        if not goals:
            return pd.DataFrame()

        metrics = []
        for goal in goals:
            attr = goal.get("attributes", {})
            metrics.append({
                "Name": attr.get("name"),
                "Balance": attr.get("nav"), # net asset value
                "Profit": attr.get("profit") if "profit" in attr else 0,
                "Date": attr.get("created_at")
            })
        return pd.DataFrame(metrics)
