from flask import Flask

def create_app():
    app = Flask(__name__, static_folder="../static")
    app.config.from_pyfile("config.py")
    app.config["MAX_CONTENT_LENGTH"] = app.config.get("MAX_CONTENT_LENGTH", 16384)
    
    with app.app_context():
        from app.security import init_security
        init_security(app)
        from app import routes
        
    return app
