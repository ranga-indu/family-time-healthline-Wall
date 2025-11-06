# app.py
from health_dashboard import app, server

# ✅ Render uses this file as the entry point.
# Your Dash app and server are imported from health_dashboard.py

if __name__ == "__main__":
    app.run_server(host="0.0.0.0", port=8080, debug=True)
