import os, io, math
from random import randrange
from hashlib import sha512
from PIL import Image, ImageOps
from colorama import Fore
from markdown import markdown
from titlecase import titlecase
from flask import request, session, current_app, send_from_directory, abort

from config import ALLOWED_EBOOK_EXTENSIONS, LOGIN_INFO

# --- Logging Helpers ---
def _get_log_context():
    ip = request.remote_addr if request else "UNKNOWN"
    logged_in = "Logged in" if is_logged_in() else "Not logged in"
    url = request.path if request else "NO_PATH"
    return ip, logged_in, url

def print_public_page_visit(page_name, url):
    ip, logged_in, _ = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTBLUE_EX}PUBLIC VISIT: {page_name}{Fore.RESET} - [{url}] [{ip}] [{logged_in}]{Fore.RESET}')

def print_info(action, details=""):
    ip, logged_in, url = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTBLUE_EX}INFO: {action}{Fore.RESET}' + (f' - {details}' if details else '') + f' [{url}] [{ip}]')

def print_warning(action, details=""):
    ip, logged_in, url = _get_log_context()
    current_app.logger.warning(f'{Fore.LIGHTYELLOW_EX}⚠ WARNING: {action}{Fore.RESET}' + (f' - {details}' if details else '') + f' [{url}] [{ip}] [{logged_in}]')

def print_error(action, error_msg="", details=""):
    ip, logged_in, url = _get_log_context()
    current_app.logger.error(f'{Fore.LIGHTRED_EX}ERROR: {action}' + (f' - {error_msg}' if error_msg else '') + (f' - {details}' if details else '') + f'{Fore.RESET} [{url}] [{ip}] [{logged_in}]')

def print_update_db(section, action):
    ip, logged_in, url = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTGREEN_EX}✓ DB UPDATE: {section}{Fore.RESET} - {action} [{url}] [{ip}] [{logged_in}]')

def print_file_saved(file_type, filename):
    ip, logged_in, url = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTGREEN_EX}✓ FILE SAVED: {file_type}{Fore.RESET} - {filename} [{ip}] [{logged_in}]')

def print_file_upload(filename, file_type, upload_location=""):
    ip, logged_in, url = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTGREEN_EX}✓ FILE UPLOADED: {file_type}{Fore.RESET} - {filename}' + (f" → {upload_location}" if upload_location else "") + f' [{url}] [{ip}] [{logged_in}]')

def print_file_deleted(filename, file_type):
    ip, logged_in, url = _get_log_context()
    current_app.logger.info(f'{Fore.LIGHTGREEN_EX}✓ FILE DELETED: {file_type}{Fore.RESET} - {filename} [{url}] [{ip}] [{logged_in}]')

def print_unauth(action):
    ip, logged_in, url = _get_log_context()
    current_app.logger.warning(f'{Fore.LIGHTYELLOW_EX}⚠ UNAUTHORIZED: {action}{Fore.RESET} [{url}] [{ip}] [{logged_in}]')

def print_backup(action, details=""):
    current_app.logger.info(f'{Fore.LIGHTCYAN_EX}{action}{Fore.RESET}' + (f' - {details}' if details else ''))

# --- Logic Helpers ---
def is_logged_in():
    return 'username' in session and sha512(session['username']).hexdigest() in LOGIN_INFO

def get_file_extension(filename):
    return os.path.splitext(filename)[1].lower()

def allowed_file(filename):
    return '.' in filename and ('.' + filename.rsplit('.', 1)[1].lower()) in ALLOWED_EBOOK_EXTENSIONS

def format_project_title(title: str):
    if not title or title.lower() in ('none', 'n-a', 'n/a'):
        return 'N/A'
    return titlecase(title.replace('_', ' '))

def format_project_url_text(title: str):
    if not title or title.lower() in ('none', 'n-a', 'n/a'):
        return ''
    return title.replace(' ', '_').lower()

def format_shutter_speed(speed_val):
    if not speed_val: return None
    try: val = float(speed_val)
    except (ValueError, TypeError): return str(speed_val)
    
    if val < 1:
        denominator = int(round(1.0 / val))
        return f"1/{denominator}"
    elif val < 60:
        if val.is_integer(): return f"{int(val)}\""
        return f"{round(val, 1)}\""
    else:
        m, s = int(val // 60), int(val % 60)
        return f"{m}'" if s == 0 else f"{m}' {s}\""

def optimize_and_save_image(image_input, target_path, max_size=(2000, 2000), quality=85):
    if isinstance(image_input, str): img = Image.open(image_input)
    elif isinstance(image_input, bytes): img = Image.open(io.BytesIO(image_input))
    else: img = Image.open(image_input)

    img = ImageOps.exif_transpose(img)
    if img.mode == 'P': img = img.convert('RGBA')
    if max_size: img.thumbnail(max_size, Image.Resampling.LANCZOS)

    final_save_path = f"{os.path.splitext(target_path)[0]}.webp"
    os.makedirs(os.path.dirname(final_save_path), exist_ok=True)
    img.save(final_save_path, 'WEBP', quality=quality)
    print_file_saved('WEBP Image', os.path.basename(final_save_path))
    return os.path.basename(final_save_path)

def get_folder_size(dir_path):
    return sum(os.path.getsize(os.path.join(dirpath, f)) for dirpath, _, filenames in os.walk(dir_path) for f in filenames)

def format_bytes(bytes_int, decimals=2):
    if bytes_int == 0: return "0 Bytes"
    units = ['Bytes', 'KB', 'MB', 'GB', 'TB', 'PB', 'EB', 'ZB', 'YB']
    i = max(0, min(math.floor(math.log(bytes_int, 1024)), len(units) - 1))
    return f"{bytes_int} {units[i]}" if i == 0 else f"{{0:.{decimals}f}} {{1}}".format(bytes_int / (1024 ** i), units[i])

def remake_all_project_html_files():
    for project_name in os.listdir('projects'):
        if os.path.join('portfolio', 'projects', project_name, 'project.md'):
            md_to_html(project_name)

def md_to_html(project_name):
    project_path = os.path.join('projects', project_name)
    try:
        with open(os.path.join(project_path, 'project.md'), "r", encoding="utf-8") as f:
            text = f.read()
        replaced = text.replace('img/', f'/projects/{project_name}/img/')
        output_dir = os.path.join('templates', 'portfolio', 'projects', 'project-html')
        os.makedirs(output_dir, exist_ok=True)
        
        with open(os.path.join(output_dir, f'{project_name}.html'), "w", encoding="utf-8") as f:
            chars_written = f.write(markdown(replaced))
            print_file_saved('Project HTML File', f'{project_name}.html')
            return bool(replaced and chars_written)
    except Exception as e:
        print_error('Error converting MD to HTML', str(e))
        return False  

def serve_error_image():
    return send_from_directory(os.path.join(current_app.root_path, 'error-images'), f'error_basic.webp')