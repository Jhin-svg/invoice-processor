"""Start the review pages on this computer only: python -m web"""

from .app import app

if __name__ == "__main__":
    print("Open http://127.0.0.1:8001 (press Control-C to stop)")
    # 127.0.0.1 means nobody else on the network can connect. debug must stay off: its
    # error page lets a visitor run code.
    app.run(host="127.0.0.1", port=8001, debug=False)
