import os
import glob
import hmac
from hashlib import sha256

from flask import Blueprint, request, render_template, redirect, abort, current_app, send_from_directory, send_file
from colorama import Fore

from config import API_KEY, GITHUB_SECRET, ALLOWED_IMG_EXTENSIONS
from utils import (
    is_logged_in, 
    print_public_page_visit, 
    print_info, 
    print_unauth, 
    print_error, 
    serve_error_image,
    get_file_extension,
    optimize_and_save_image,
    print_file_saved
)

main_bp = Blueprint('main', __name__)

# ==========================================
# PUBLIC PAGES & SUBDOMAINS
# ==========================================

@main_bp.route('/', methods=['GET'])
def serve_index():
    # 1. Foolproof Subdomain Intercept
    if request.host.startswith('mrr.'):
        print_public_page_visit('BRC Home', request.path)
        return render_template(os.path.join('mrr', 'index.html'), title='Brookline Rocketry Club')

    # 2. Otherwise, serve the normal main site
    print_public_page_visit('Home', request.path)
    return render_template('index.html', title='Home', show_gradient=True, is_logged_in=is_logged_in())

@main_bp.route('/mrr')
def serve_mrr_main__():
    return render_template(os.path.join('mrr', 'index.html'))


@main_bp.route('/rocketry', methods=['GET'])
def serve_rocketry():
    return render_template(os.path.join('portfolio', 'rocketry', 'rocketry.html'), title='Rocketry')

@main_bp.route('/rocketry-test', methods=['GET'])
def serve_rocketry_test():
    return render_template(os.path.join('portfolio', 'rocketry', 'rocketry-rocket-list.html'), title='Rocketry')


@main_bp.route('/other', methods=['GET'])
def serve_other():
    return render_template(os.path.join('other', 'other.html'), title='Other')

@main_bp.route('/portfolio', methods=['GET'])
def serve_portfolio():
    return render_template(os.path.join('portfolio', 'portfolio.html'), title='Portfolio')

@main_bp.route('/gradient')
def serve_grad_page():
    return render_template('gradient.html')

@main_bp.route('/page')
def serve_page_page():
    return render_template('page.html', title='The Page Page')


# ==========================================
# STATIC ASSET & FILE SERVING
# ==========================================

@main_bp.route('/archive-data/flight-data/<path:filename>', methods=['GET'])
def serve_archive_file(filename):
    directory = os.path.join(current_app.root_path, 'archive-data', 'flight-data')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    # Send as attachment so browsers download the CSV by default
    return send_from_directory(directory, filename, as_attachment=True)

@main_bp.route('/archive-data/flight-images/<path:filename>', methods=['GET'])
def serve_archive_image(filename):
    directory = os.path.join(current_app.root_path, 'archive-data', 'flight-images')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    return send_from_directory(directory, filename)

@main_bp.route('/book-cover/<path:filename>', methods=['GET'])
def serve_cover_image(filename):
    directory = os.path.join(current_app.root_path, 'cover-cache')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    return send_from_directory(directory, filename)

@main_bp.route('/other-images/<image_name>', methods=['GET'])
def serve_other_image(image_name):
    directory = os.path.join(current_app.root_path, 'other-images')

    if not os.path.isdir(directory):
        return serve_error_image()

    # Iterate through recognized image extensions to find a match (e.g., if requesting 'logo', find 'logo.webp')
    for ext in ALLOWED_IMG_EXTENSIONS:
        search_pattern = os.path.join(directory, f'{image_name}{ext}')
        matches = glob.glob(search_pattern)

        if matches:
            found_filename = os.path.basename(matches[0])
            return send_from_directory(directory, found_filename)

    # If the loop completes without finding a matching file, send error image
    return serve_error_image()

@main_bp.route('/fonts/<filename>', methods=['GET'])
def serve_font(filename):
    path = os.path.join(current_app.root_path, 'stars', 'fonts', filename)
    if os.path.exists(path):
        return send_file(path)
    else:
        return abort(404)

@main_bp.route('/resume')
def serve_resume_pdf():
    resume_path = os.path.join(current_app.root_path, 'static', 'Resume.pdf')
    if os.path.exists(resume_path):
        return send_file(resume_path)
    return abort(404)


# ==========================================
# SYSTEM, DEPLOYMENT & WEBHOOKS
# ==========================================

@main_bp.route('/ping')
def pong():
    if request.headers.get('X-API-Key') != API_KEY and not is_logged_in():
        print_unauth('Ping endpoint access')
        return abort(404)
        
    message = f'{Fore.LIGHTMAGENTA_EX}RECEIVED PING{Fore.RESET} - [{request.remote_addr}]{Fore.RESET}'
    current_app.logger.info(message)
    return 'pong'

@main_bp.route('/deploy_webhook', methods=['POST'])
def deploy_webhook():
    # 1. Get the payload and signature from the request
    signature = request.headers.get('X-Hub-Signature-256')
    payload = request.data

    # 2. Check if the signature header is missing
    if not signature:
        abort(401)

    # 3. Verify format ('sha256=<hash>')
    signature_parts = signature.split('=')
    if len(signature_parts) != 2 or signature_parts[0] != 'sha256':
        abort(401)

    # Calculate the HMAC hash of the payload
    local_hash = hmac.new(GITHUB_SECRET, payload, sha256).hexdigest()

    # 4. Compare the hashes using compare_digest to prevent timing attacks
    if hmac.compare_digest(local_hash, signature_parts[1]):
        os.system("/home/cam/website/deploy.sh &")
        message = f'{Fore.GREEN}WEBHOOK VERIFIED - RESTARTING SITE{Fore.RESET}'
        current_app.logger.info(message)
        return 'Deployment initiated.', 200
    else:
        print_error('Webhook signature verification failed', 'Invalid HMAC signature')
        abort(403)

@main_bp.route('/refresh-site') 
def refresh_site():
    if not is_logged_in():
        print_unauth('Refresh site')
        return redirect('/login?redirect-path=/')

    # Convert anything in other-images to WebP format if it isn't already
    other_images_dir = os.path.join(current_app.root_path, 'other-images')
    if os.path.isdir(other_images_dir):
        for filename in os.listdir(other_images_dir):
            file_path = os.path.join(other_images_dir, filename)
            
            if os.path.isfile(file_path):
                ext = get_file_extension(filename)
                
                if ext in ALLOWED_IMG_EXTENSIONS and ext != '.webp':
                    try:
                        optimize_and_save_image(file_path, file_path, max_size=(2000, 2000))
                        os.remove(file_path) # Delete original
                        print_file_saved('Other Image (WebP Conversion)', filename)
                    except Exception as e:
                        print_error('Failed to convert other-image to WebP', str(e), filename)

    print_info('Site refresh triggered by user')
    os.system("/home/cam/website/deploy.sh &")
    
    message = f'{Fore.GREEN}MANUAL RESTART INITIATED{Fore.RESET}'
    current_app.logger.info(message)
    return redirect('/')


# ==========================================
# MISCELLANEOUS
# ==========================================

@main_bp.route('/.well-known/discord')
def discord_connect():
    return 'dh=75fc45a80dba4463503918f2e7c3ad274c476042'

@main_bp.route('/teapot', methods=['GET'])
def im_a_teapot():
    message = f"{Fore.LIGHTMAGENTA_EX}I'M A TEAPOT{Fore.RESET}"
    current_app.logger.info(message)
    return abort(418)

@main_bp.route('/legal', methods=['GET'])
def legal():
    message = f"{Fore.LIGHTMAGENTA_EX}LEGAL REASONS{Fore.RESET}"
    current_app.logger.info(message)
    return abort(451)