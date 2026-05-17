from flask import Flask

def create_app():
    app = Flask(__name__, static_folder="../static")
    app.config.from_pyfile("config.py")
    
    with app.app_context():
        from app import routes
        
    return app
