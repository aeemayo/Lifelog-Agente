from app import create_app
from app.config import _int_env

app = create_app()

if __name__ == "__main__":
    debug = bool(_int_env("FLASK_DEBUG", 0))
    app.run(debug=debug, port=5000)
