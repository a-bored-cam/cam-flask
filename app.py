from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.exceptions import HTTPException

# Import global configurations and utilities
from config import SECRET_KEY
from utils import print_error

# Import all Blueprints
from routes.auth import auth_bp
from routes.main import main_bp
from routes.projects import projects_bp
from routes.launches import launches_bp
from routes.reviews import reviews_bp
from routes.photography import photography_bp
from routes.reading import reading_bp
from routes.backups import backups_bp

# Initialize Application
app = Flask(__name__)

# Application Configuration
app.secret_key = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB max file size (for high-res photos & eBooks)

# Trust reverse proxy headers (Nginx/Apache) so request.remote_addr shows the real user IP
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# ==========================================
# REGISTER BLUEPRINTS
# ==========================================
app.register_blueprint(auth_bp)
app.register_blueprint(main_bp)
app.register_blueprint(projects_bp)
app.register_blueprint(launches_bp)
app.register_blueprint(reviews_bp)
app.register_blueprint(photography_bp)
app.register_blueprint(reading_bp)
app.register_blueprint(backups_bp)


# ==========================================
# GLOBAL ERROR HANDLING
# ==========================================
@app.errorhandler(HTTPException)
def handle_exception(e):
    """Catch all HTTP errors (404, 403, 500, etc.) and route them to a custom error page."""
    error_code = e.code if hasattr(e, 'code') else 500
    error_description = e.description if hasattr(e, 'description') else str(e)
    
    print_error(f'HTTP Exception - Error {error_code}', error_description)
    
    return render_template(
        'error.html', 
        code=error_code, 
        desc=error_description, 
        title=f'Error {error_code}'
    ), error_code


# ==========================================
# RUN APPLICATION
# ==========================================
if __name__ == "__main__":
    # Note: When deploying with Gunicorn/Waitress, this block is bypassed.
    # It will only trigger when running `python3 app.py` directly.
    app.run(debug=True, host='0.0.0.0')