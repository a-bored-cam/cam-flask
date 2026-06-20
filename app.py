from flask import Flask, request, session, render_template, redirect, jsonify, abort, send_from_directory, send_file, current_app
from typing import Any
import sqlite3
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix
from datetime import datetime, timedelta
import time
import os
import io
from hashlib import sha512, sha256
import json
import glob
from titlecase import titlecase
from random import randrange
from markdown import markdown
import shutil
from shutil import rmtree, make_archive
from slpp import slpp as lua
import ebookmeta
from PIL import Image, ImageOps
from socket import gethostname
import hmac
from colorama import Fore

# source "/Users/cam/Documents/Other Stuff/cam-flask/myenv/bin/activate"
# cam-flask % flask run --debug --host=0.0.0.0

login_info = {
                'd81d9885a9e237bf0a1ffe5d67af9bd8a1a359352773edfe4f06b64408420bacea976d22132497ac27654378b0c777dd89748d187ecd0603cfa0efb9fc77922d': '95dafae2ad64548970631e6a1f1e29d0455d9ecc96ad546c78c0615d2dda60e3a6b1fc3a88896ba1b5dddaed9396a24cdb53cd3acb9bea491057092ce86ab9bb',
                'd74a089e245dda6fe36d1d0d0821f4d1190465acfbcf932475fbd6bf222d9f1c2cb6852c56cb852df960ac598b69c1d7c35d0d4c2757db74b3e60cef17e00d5f': 'b29d6e68e133b28244c8e7bb9a541d01eefe97993be55df0b9d2db646e6dca2a4e50bbd8ec372cd6e70c62f8808598c409f10a2bcda571e002de01b8f848106b'
             }

app = Flask(__name__)

app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024 * 2 # 200 MB files

# Keep this so your visitor logs show real IPs instead of 127.0.0.1
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)




# --- File Type and Directory Configuration ---
ALLOWED_IMG_EXTENSIONS = {'.webp', '.png', '.jpg', '.jpeg'}
ALLOWED_MD_EXTENSIONS = {'.md'}
ALLOWED_EBOOK_EXTENSIONS = {'.epub', '.mobi'}

BOOK_DIRS = {'camerons-air': '/Users/cam/Books/Library/Books', 'raspberry-pi': '/home/cam/Books/Library/Books'}
TEMP_BOOK_DIRS = {'camerons-air': '/Users/cam/Books/Temp', 'raspberry-pi': '/home/cam/Books/Temp'}
METADATA_DIRS = {'camerons-air': '/Users/cam/Books/Metadata', 'raspberry-pi': '/home/cam/Books/Metadata'}
IMAGE_DIRS = {'camerons-air': '/Users/cam/Documents/Website Images', 'raspberry-pi': '/home/cam/Images'}


host_name = gethostname().split('.')[0]

if host_name != 'raspberry-pi':
    host_name = 'camerons-air'



BOOK_DIR = BOOK_DIRS[host_name]
TEMP_BOOK_DIR = TEMP_BOOK_DIRS[host_name]
METADATA_DIR = METADATA_DIRS[host_name]
IMAGE_DIR = IMAGE_DIRS[host_name]


COVER_CACHE_DIR = "cover-cache"

BACKUPS_DIR = 'backups'

BACKED_UP_DIRS = {'databases', 'projects', 'archive-data', 'cover-cache', 'review-images'}

basedir = os.path.abspath(os.path.dirname(__file__))

# --- Flask Configuration ---
app.secret_key = b'J6tq dG4=~MH}{[jfh*&^(?<[,/.aksojIA>?<SDzp>I ,rE.?8 jiF-' # shhhhhh, im not storing keys in plaintext, youre storing keys in plaintext
API_KEY = 'sk-hln#@RginXYEQ$QP3D}Qe0lY$@tOgoexz*SW5c4tqjlOG^/ZENRLMunJy'     # ^^^^
GITHUB_SECRET = b',<yN9X-?)kdwVI69{M%#&QD6?K)4EnV9](!O(F0Ngxu#`IK=Ck<qM'     # ^^^^

#region helpers

'''
╔════════════════════════════════════════════════════════════════════════════╗
║ COLOR KEY FOR LOGGING                                                      ║
├════════════════════════════════════════════════════════════════════════════┤
║ LIGHTBLUE_EX        Public page visits, general informational events       ║
║ LIGHTCYAN_EX        Backup operations, major system actions                ║
║ LIGHTGREEN_EX       Successful operations, file saves, DB commits          ║
║ LIGHTRED_EX         Errors, failed operations, exceptions                  ║
║ LIGHTYELLOW_EX      Warnings, unauthorized access attempts, missing data   ║
║ LIGHTMAGENTA_EX     Special events (teapot, pings, webhooks)               ║
║ GREEN               Site restart/deployment successful                     ║
╚════════════════════════════════════════════════════════════════════════════╝
'''

def _get_log_context():
    """Helper to get consistent context info for all logs"""
    ip = request.remote_addr if request else "UNKNOWN"
    logged_in = "Logged in" if is_logged_in() else "Not logged in"
    url = request.path if request else "NO_PATH"
    return ip, logged_in, url

def print_public_page_visit(page_name, url):
    """Log public page visits with full context"""
    ip, logged_in, _ = _get_log_context()
    message = f'{Fore.LIGHTBLUE_EX}PUBLIC VISIT: {page_name}{Fore.RESET} - [{url}] [{ip}] [{logged_in}]{Fore.RESET}'
    current_app.logger.info(message)

def print_info(action, details=""):
    """Log general info messages"""
    ip, logged_in, url = _get_log_context()
    if details:
        message = f'{Fore.LIGHTBLUE_EX}INFO: {action}{Fore.RESET} - {details} [{url}] [{ip}]'
    else:
        message = f'{Fore.LIGHTBLUE_EX}INFO: {action}{Fore.RESET} - [{url}] [{ip}]'
    current_app.logger.info(message)

def print_warning(action, details=""):
    """Log warning messages (e.g., unauthorized access, missing data)"""
    ip, logged_in, url = _get_log_context()
    if details:
        message = f'{Fore.LIGHTYELLOW_EX}⚠ WARNING: {action}{Fore.RESET} - {details} [{url}] [{ip}] [{logged_in}]'
    else:
        message = f'{Fore.LIGHTYELLOW_EX}⚠ WARNING: {action}{Fore.RESET} - [{url}] [{ip}] [{logged_in}]'
    current_app.logger.warning(message)

def print_error(action, error_msg="", details=""):
    """Log error messages with exception context"""
    ip, logged_in, url = _get_log_context()
    error_detail = f" - {error_msg}" if error_msg else ""
    detail_part = f" - {details}" if details else ""
    message = f'{Fore.LIGHTRED_EX}ERROR: {action}{error_detail}{detail_part}{Fore.RESET} [{url}] [{ip}] [{logged_in}]'
    current_app.logger.error(message)

def print_update_db(section, action):
    """Log database updates (CREATE, UPDATE, DELETE operations)"""
    ip, logged_in, url = _get_log_context()
    message = f'{Fore.LIGHTGREEN_EX}✓ DB UPDATE: {section}{Fore.RESET} - {action} [{url}] [{ip}] [{logged_in}]'
    current_app.logger.info(message)

def print_file_saved(file_type, filename):
    """Log file saves (images, documents, etc.)"""
    ip, logged_in, url = _get_log_context()
    message = f'{Fore.LIGHTGREEN_EX}✓ FILE SAVED: {file_type}{Fore.RESET} - {filename} [{ip}] [{logged_in}]'
    current_app.logger.info(message)

def print_file_upload(filename, file_type, upload_location=""):
    """Log file uploads with details"""
    ip, logged_in, url = _get_log_context()
    location = f" → {upload_location}" if upload_location else ""
    message = f'{Fore.LIGHTGREEN_EX}✓ FILE UPLOADED: {file_type}{Fore.RESET} - {filename}{location} [{url}] [{ip}] [{logged_in}]'
    current_app.logger.info(message)

def print_file_deleted(filename, file_type):
    """Log file deletions"""
    ip, logged_in, url = _get_log_context()
    message = f'{Fore.LIGHTGREEN_EX}✓ FILE DELETED: {file_type}{Fore.RESET} - {filename} [{url}] [{ip}] [{logged_in}]'
    current_app.logger.info(message)

def print_unauth(action):
    """Log unauthorized access attempts"""
    ip, logged_in, url = _get_log_context()
    message = f'{Fore.LIGHTYELLOW_EX}⚠ UNAUTHORIZED: {action}{Fore.RESET} [{url}] [{ip}] [{logged_in}]'
    current_app.logger.warning(message)

def print_backup(action, details=""):
    """Log backup operations"""
    message = f'{Fore.LIGHTCYAN_EX}{action}{Fore.RESET}'
    if details:
        message += f' - {details}'
    message += f'{Fore.RESET}'
    current_app.logger.info(message)

def format_shutter_speed(speed_val):
    """
    Converts a float exposure time (0.004) into a photography string (1/250).
    Handles fractions, seconds ("), and minutes (').
    """
    if not speed_val:
        return None

    try:
        val = float(speed_val)
    except (ValueError, TypeError):
        # If it's already a string or weird format, return as is
        return str(speed_val)

    # CASE 1: Sub-second (Standard 1/xxx)
    if val < 1:
        # We round the denominator to clean up floating point math 
        # (e.g. 1/60 might be 0.01666666)
        denominator = int(round(1.0 / val))
        return f"1/{denominator}"
    
    # CASE 2: 1 to 59 seconds (Standard 5")
    elif val < 60:
        # Use is_integer() to drop .0 for whole numbers
        if val.is_integer():
            return f"{int(val)}\""
        # Keep one decimal place for things like 1.6" or 2.5"
        return f"{round(val, 1)}\""
        
    # CASE 3: Minutes (Standard 2' 5")
    else:
        m = int(val // 60)
        s = int(val % 60)
        # If exactly on the minute mark (e.g. 5 mins)
        if s == 0:
            return f"{m}'"
        return f"{m}' {s}\""

def optimize_and_save_image(image_input, target_path, max_size=(2000, 2000), quality=85):
    """
    Optimizes an image (fixes orientation, resizes, converts to WebP).
    
    Args:
        image_input: Can be a file path (str), a Flask FileStorage object, or BytesIO.
        target_path: The full path where you want the file saved. 
                     (The extension will be automatically changed to .webp).
        max_size: Tuple (width, height) for max dimensions.
        quality: WebP quality (0-100).

    Returns:
        The new filename (e.g., 'image.webp').
    """
    
    # 1. Open the image based on input type
    if isinstance(image_input, str):
        # It's a file path
        img = Image.open(image_input)
    elif isinstance(image_input, bytes):
        # It's raw bytes (rare, but good fallback)
        img = Image.open(io.BytesIO(image_input))
    else:
        # It's a Flask FileStorage object or BytesIO stream
        # Pillow handles these file-like objects natively
        img = Image.open(image_input)

    # 2. Fix Orientation (Phone camera fix)
    img = ImageOps.exif_transpose(img)

    # 3. Convert mode if necessary (WebP handles RGBA, but P mode can be tricky)
    if img.mode == 'P':
        img = img.convert('RGBA')

    # 4. Resize (Thumbnail respects aspect ratio, only shrinks)
    if not max_size == False:
        img.thumbnail(max_size, Image.Resampling.LANCZOS)

    # 5. Construct the new file path with .webp extension
    # Remove any existing extension from the target path
    base_path = os.path.splitext(target_path)[0]
    final_save_path = f"{base_path}.webp"

    # 6. Save
    # Create directory if it doesn't exist (safety check)
    os.makedirs(os.path.dirname(final_save_path), exist_ok=True)
    img.save(final_save_path, 'WEBP', quality=quality)
    print_file_saved('WEBP Image', f'{final_save_path.split('/')[-1]}')

    # Return just the filename so you can store it in DB/Lists
    return os.path.basename(final_save_path)

def get_folder_size(dir_path):
    total_size = 0
    for dirpath, dirnames, filenames in os.walk(dir_path):
        for file in filenames:
            file_path = os.path.join(dirpath, file)
            total_size += os.path.getsize(file_path)

    return total_size

def format_bytes(bytes_int, decimals=2):
    """
    Converts an integer of bytes into a human-readable string 
    (KB, MB, GB, TB, etc.), choosing the best unit.

    Args:
        bytes_int (int): The number of bytes.
        decimals (int): The number of decimal places for the result.

    Returns:
        str: The formatted size string (e.g., "1.23 GB").
    """
    if bytes_int == 0:
        return "0 Bytes"
    
    # 1024 is the base for binary units (KiB, MiB, GiB, etc.)
    # For simplicity, we use the common abbreviation KB, MB, GB.
    unit_base = 1024
    
    # List of common unit suffixes
    units = ['Bytes', 'KB', 'MB', 'GB', 'TB', 'PB', 'EB', 'ZB', 'YB']
    
    # Calculate the unit index (e.g., 0 for Bytes, 1 for KB, 2 for MB)
    # math.floor ensures we get a whole number index
    import math
    i = math.floor(math.log(bytes_int, unit_base))
    
    # Protect against accessing an index outside the units list
    # The minimum is 0, the maximum is the last index
    i = max(0, min(i, len(units) - 1))
    
    # Calculate the final value and format the string
    # We only divide if the unit is not 'Bytes' (i > 0)
    if i == 0:
        return f"{bytes_int} {units[i]}"
    else:
        # Use an f-string to control decimal precision
        # {value:.2f} formats the value to 2 decimal places
        value = bytes_int / (unit_base ** i)
        return f"{{0:.{decimals}f}} {{1}}".format(value, units[i])

def remake_all_project_html_files():
    projects = os.listdir('projects')

    for project_name in projects:
        project_md_path = os.path.join('portfolio', 'projects', project_name, 'project.md')
        if project_md_path:
            md_to_html(project_name)

def md_to_html(project_name):
    project_path = os.path.join('projects', project_name)
    try:
        with open(os.path.join(project_path, 'project.md'), "r", encoding="utf-8") as input_file:
            text = input_file.read()

        replaced = text.replace('img/', f'/projects/{project_name}/img/')
        html = markdown(replaced)
        # print(project_path)
        # print(os.path.join('templates', 'projects', 'project-html', f'{project_name}.html'))
        output_dir = os.path.join('templates', 'portfolio', 'projects', 'project-html')
        try:
            os.makedirs(output_dir, exist_ok=True)
        except Exception as e:
            print(f'Could not create output directory: {e}')
            return False
        output_path = os.path.join(output_dir, f'{project_name}.html')
        # Use "w" to write/overwrite the file; "x" would fail if the file already exists
        with open(output_path, "w", encoding="utf-8") as output_file:
            # print(f'Opened {output_path}')
            chars_written = output_file.write(html)
            print_file_saved('Project HTML File', f'{project_name}.html')
            return bool(replaced and chars_written)
                
    except Exception as e:
        print('Error converting:  ' + str(e))
        return False  

def serve_error_image():
    image_filename = f'error_{randrange(1, 8)}.webp'
    dir = os.path.join(app.root_path, 'error-images')

    return send_from_directory(dir, image_filename)

def is_logged_in():
    if 'username' in session and sha512(session['username']).hexdigest() in login_info:
        return True
    else:
        return False

def get_file_extension(filename):
    return os.path.splitext(filename)[1].lower()

def format_project_title(title: str):
    if title == None or title.lower() == 'none' or title.lower() == 'n-a' or title.lower() == 'n/a':
        return 'N/A'
    spaced_title = title.replace('_', ' ')
    return titlecase(spaced_title)

def format_project_url_text(title: str):
    if title == None or title.lower() == 'none' or title.lower() == 'n-a' or title.lower() == 'n/a':
        return ''
    unspaced_title = title.replace(' ', '_')
    return unspaced_title.lower()

def allowed_file(filename):
    """Checks if the file extension is allowed"""
    return '.' in filename and \
           ('.' + filename.rsplit('.', 1)[1].lower()) in ALLOWED_EBOOK_EXTENSIONS
#endregion

#region public
@app.route('/', methods=['GET'])
def serve_index():
    # 1. Foolproof Subdomain Intercept
    if request.host.startswith('mrr.'):
        print_public_page_visit('BRC Home', request.path)
        return render_template(os.path.join('mrr', 'index.html'), title='Brookline Rocketry Club')

    # 2. Otherwise, serve the normal main site
    print_public_page_visit('Home', request.path)
    return render_template('index.html', title='Home', show_gradient=True, is_logged_in=is_logged_in())


@app.route('/rocketry', methods=['GET'])
def serve_rocketry():
    return render_template(os.path.join('portfolio', 'rocketry', 'rocketry.html'), title='Rocketry')

@app.route('/other', methods=['GET'])
def serve_other():
    return render_template(os.path.join('other', 'other.html'), title='Other')

@app.route('/portfolio', methods=['GET'])
def serve_portfolio():
    return render_template(os.path.join('portfolio', 'portfolio.html'), title='Portfolio')


@app.route('/projects/<project_disp_name>/demo', methods=['GET'])
def serve_project_demo(project_disp_name):

    path = os.path.join('portfolio', 'projects', 'demos', f'{project_disp_name}.html')
    if not os.path.exists(os.path.join('templates', path)):
        abort(404)

    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()

    res = cur.execute('SELECT project_name FROM projects WHERE dir_name=?', (project_disp_name,))

    title = res.fetchall()[0][0]

    return render_template(path, title=f'{title} Demo')

@app.route('/launches', methods=['GET'])
def serve_launch():
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()

    res = cur.execute('SELECT * FROM launches')

    raw_launches = res.fetchall()

    launches = []
    for raw_launch in raw_launches:
        # print('RAW LAUNCH: ', raw_launch)
        res = cur.execute('SELECT flight_id FROM flights WHERE launch_id=?', (raw_launch[0],))

        raw_flights = res.fetchall()

        num_flights = len(raw_flights)

        # print('NUM FLIGHTS: ', num_flights)

        try:
            date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
        except Exception:
            date = datetime(0, 1, 1)

        launch_link = f'/launches/launch-{raw_launch[0]}'

        launches.append({
            'launch_id': raw_launch[0],
            'launch_link': launch_link,
            'date_obj': date,
            'date': date.strftime('%a, %b %d, %Y'),
            'location': raw_launch[1],
            'num_flights': num_flights,
            'goal': raw_launch[3]
        })

    launches.sort(key=lambda x: x['date_obj'], reverse=True)

    for launch in launches:
        del launch['date_obj']
    
    has_unsorted_flights = len(cur.execute('SELECT flight_id FROM flights WHERE launch_id=0').fetchall()) > 0


    print_public_page_visit('Launch Archive (Launches)', request.path)
    return render_template(os.path.join('portfolio', 'launch-archive', 'launches.html'), title='Launch Archive', launches=launches, has_unsorted_flights=has_unsorted_flights)

@app.route('/launches/<launch_id_info>', methods=['GET'])
def serve_launche(launch_id_info):
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()

    if not launch_id_info.startswith('launch-'):
        abort(404)

    launch_id_str = str(launch_id_info)

    launch_id = launch_id_str.split('-')[-1]

    print(f'LAUNCH ID {launch_id}')

    if not launch_id.isdigit() or not launch_id_str.split('-')[0] == 'launch':
        abort(404)

    is_not_unsorted = int(launch_id) != 0

    # print(f'IS UNSORTED: {not is_not_unsorted}')
    # print(f'LAUNCH ID: {launch_id}')

    res = cur.execute('SELECT * FROM launches WHERE launch_id=?', (launch_id,))

    fetched_results = res.fetchall()

    if len(fetched_results) < 1:
        abort(404)
    
    raw_launch = fetched_results[0]

    try:
        date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
    except Exception:
        date = datetime(0, 1, 1)

    launch = {
        'date': date.strftime('%a, %b %d, %Y'),
        'location': raw_launch[1],
        'goal': raw_launch[3]
    }

    img_location = get_launch_img(launch_id)

    if is_not_unsorted:
        res = cur.execute('SELECT * FROM flights WHERE launch_id=?', (raw_launch[0],))
        raw_flights = res.fetchall()
    else:
        all_flights_res = cur.execute('SELECT * FROM flights')
        raw_all_flights = all_flights_res.fetchall()
        all_sorted_launch_ids_res = cur.execute('SELECT launch_id FROM launches')
        all_launch_ids = []
        for id in all_sorted_launch_ids_res.fetchall():
            all_launch_ids.append(id[0])
        # print(f'ALL LAUNCH IDs: {all_launch_ids}')
        raw_flights = []
        for raw_flight in raw_all_flights:
            # print(raw_flight[1])
            if raw_flight[1] not in all_launch_ids or raw_flight[1] == 0:
                raw_flights.append(raw_flight)
        # print(raw_flights)
    print_public_page_visit(f'Viewing Launch (id: {launch_id})', request.path)
    if not raw_flights:
        return render_template(os.path.join('portfolio', 'launch-archive', 'flights.html'), title=f'Viewing Launch on {launch['date']}', launch=launch, img_location=img_location, is_not_unsorted=is_not_unsorted) 
    
    flights = []
    for raw_flight in raw_flights:
        time = datetime.strptime(raw_flight[2], "%H:%M")

        # build absolute path to the archive file so existence is checked reliably
        filename = f'flight_{raw_flight[0]}.csv'
        rel_dir = os.path.join('archive-data', 'flight-data')
        full_path = os.path.join(app.root_path, rel_dir, filename)
        download_link = f'/{rel_dir}/{filename}' if os.path.exists(full_path) else None

        flights.append({
            'download_link': download_link,
            'time_obj': time,
            'time': time.strftime('%I:%M %p'),
            'rocket_name': raw_flight[3],
            'motor': raw_flight[4],
            'apogee': raw_flight[5],
            'notes': raw_flight[6],
        })

    flights.sort(key=lambda x: x['time_obj'], reverse=False)

    for flight in flights:
        del flight['time_obj']

    return render_template(os.path.join('portfolio', 'launch-archive', 'flights.html'), title=f'Viewing Launch on {launch['date']}', launch=launch, flights=flights, img_location=img_location, is_not_unsorted=is_not_unsorted)

@app.route('/projects', methods=['GET'])
def serve_projects(): 
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()


    res = cur.execute('SELECT * FROM projects WHERE NOT display_order = 0 ORDER BY display_order DESC')

    raw_projects = res.fetchall()

    projects = []
    for raw_project in raw_projects:
        # print('RAW PROJECT: ', raw_project)
        
        date = ''
        if raw_project[5]:
            date = datetime.strptime(raw_project[5], "%Y-%m-%d").strftime('%b %Y')


        projects.append({
            'project_id': raw_project[0],
            'view_link': f'/projects/{raw_project[2]}',
            'project_name': raw_project[3],
            'dir_name': raw_project[2],
            'project_desc': raw_project[4],
            'date': date,
            'primary_link': raw_project[6],
            'secondary_link': raw_project[7],
            'primary_link_label': raw_project[8],
            'secondary_link_label': raw_project[9],
            'has_files': os.path.exists(os.path.join('templates', 'portfolio', 'projects', 'project-html', f'{raw_project[2]}.html'))
        })


    print_public_page_visit('Projects', request.path)
    current_app.logger.info(f'Projects page loaded with {len(projects)} projects')
    return render_template(os.path.join('portfolio', 'projects', 'projects.html'), title='Projects', projects=projects)

@app.route('/projects/<dir_name>', methods=['GET'])
def serve_project(dir_name):
    # print(dir_name)
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()

    res = cur.execute('SELECT * FROM projects WHERE dir_name=?', (dir_name,))
    # print(f'res:')
    projects_list = res.fetchall()
    # print(projects_list)
    if not projects_list:
        return abort(404)
    raw_project_info = projects_list[0]
    # print(raw_project_info)
    project = {}

    project['project_name'] = raw_project_info[3]
    project['project_desc'] = raw_project_info[4]
    project['date'] = ''
    if raw_project_info[5]:
        project['date'] = datetime.strptime(raw_project_info[5], "%Y-%m-%d").strftime('%b %Y')


    # print(project['project_name'])
    if not os.path.exists(os.path.join('templates', 'portfolio', 'projects', 'project-html', f'{dir_name}.html')):
        # print('no project found for ' + dir_name + ', creating html file now')
        print_info('Generating project HTML on first visit', f'Project: {project["project_name"]}')
        md_to_html(dir_name)
    print_public_page_visit(f'Project ({project["project_name"]})', request.path)
    return render_template(os.path.join('portfolio', 'projects', 'project.html'), dir_name=dir_name, title=project['project_name'], project=project)

@app.route('/reviews', methods=['GET'])
def serve_reviews():
    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()


    res = cur.execute('SELECT * FROM reviews WHERE NOT display_order = 0 ORDER BY display_order DESC')

    raw_review = res.fetchall()

    reviews = []
    for raw_review in raw_review:
        # print('RAW REVIEW: ', raw_review)
        


        reviews.append({
            'review_id': raw_review[0],
            'content_title': raw_review[2],
            'content_desc': raw_review[3],
            'review_text': raw_review[4]
        })
    print_public_page_visit('Reviews', request.path)
    current_app.logger.info(f'Reviews page loaded with {len(reviews)} reviews')
    return render_template(os.path.join('other', 'reviews', 'reviews.html'), title='Reviews', reviews=reviews)

@app.route('/reading', methods=['GET'])
def serve_reading():
    all_books = get_all_book_data()

    time.sleep(0.1)


    stats = {
        'Books Read': 0,
        'Pages Read': 0,

    }
    
    books_sorted_by_date = sorted(
        all_books, 
        key=lambda b: b.get('date_finished') or '1970-01-01', 
        reverse=True
    )

    for book in all_books:
        if book['modified_date']:
            book['modified_date'] = datetime.strftime(datetime.strptime(book['modified_date'], '%Y-%m-%d'), '%b %d, %Y')
        if book['date_started']:
            book['date_started'] = datetime.strftime(datetime.strptime(book['date_started'], '%Y-%m-%d'), '%b %d, %Y')
        if book['date_finished']:
            book['date_finished'] = datetime.strftime(datetime.strptime(book['date_finished'], '%Y-%m-%d'), '%b %d, %Y')
        book['status'] = str(book['status']).title()
        

        if book['status'] == 'Reading':
            if book['date_started'] == datetime.now().strftime('%b %d, %Y'):
                book['date_started'] = 'Today'
            elif book['date_started'] == (datetime.now() - timedelta(days=1)).strftime('%b %d, %Y'):
                book['date_started'] = 'Yesterday'

            if book['modified_date'] == datetime.now().strftime('%b %d, %Y'):
                book['modified_date'] = 'Today'
            elif book['modified_date'] == (datetime.now() - timedelta(days=1)).strftime('%b %d, %Y'):
                book['modified_date'] = 'Yesterday'

        if book['status'] == 'Complete':
            stats['Books Read'] += 1
            # print(f'BOOKS READ {book['book_title']}')
            stats['Pages Read'] += int(book['page_count'].replace(',', ''))
        elif book['status'] == 'Reading':
            stats['Pages Read'] += int(book['progress_page'].replace(',', ''))


    stats_disp = {}
    stats_disp['Books Read'] = f'{stats['Books Read']:,}'
    stats_disp['Pages Read'] = f'{stats['Pages Read']:,}'


    # print(books_sorted_by_date)

    ## print(books_sorted_final)
    print_public_page_visit('Reading', request.path)
    current_app.logger.info(f'Reading page loaded with {len(books_sorted_by_date)} books')
    return render_template(os.path.join('other', 'reading', 'reading.html'), title='Library', ebooks=books_sorted_by_date, stats=stats_disp)
#endregion

#region launches
def get_launch_img(launch_id):
    ## print('trying to get image file, funct called!')
    img_location = None # Initialize img_location to None
    img_filename = None # Initialize img_filename to None

    # 1. Define the base path and relative directory
    img_rel_dir = os.path.join('archive-data', 'flight-images')
    img_base_dir = os.path.join(app.root_path, img_rel_dir)

    search_pattern = os.path.join(img_base_dir, f'launch_{launch_id}.webp')
    ## print(f'looking for image w/ id: {launch_id}.   path: {search_pattern}')
    
    # glob.glob returns a list of files matching the pattern.
    # Since we expect at most one match for this specific ID/extension combination,
    # we just check if the list is not empty.
    found_files = glob.glob(search_pattern)

    if found_files:
        # We found a file. Use the first one (and only one, due to the pattern)
        img_full_path = found_files[0]
        
        # 3. Extract the actual filename from the full path
        img_filename = os.path.basename(img_full_path)
        ## print(f'found img file: {img_filename}')

        # 4. Construct the public URL path
        # Note: We use the extracted img_filename here
        img_location = f'/archive-data/flight-images/{img_filename}'

        return(img_location)

@app.route('/launches/edit', methods=['GET'])
def serve_edit_launches():
    if is_logged_in():
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        res = cur.execute('SELECT * FROM launches')
        raw_launches = res.fetchall()

        flights_by_launch = {}
        launches_metadata = []
        flights = []
        for raw_launch in raw_launches:
            ## print('RAW LAUNCH: ', raw_launch)

            try:
                date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
                
            except Exception as e:
                date = datetime(0, 1, 1)

            img_path = get_launch_img(raw_launch[0])
            if img_path:
                img_file_label = f'Has Image: {os.path.basename(img_path)}'
                has_or_needs_img = 'Has'
            else:
                img_file_label = 'Upload Image File'
                has_or_needs_img = 'Needs'

            

            launches_metadata.append({
                'launch_id': raw_launch[0],
                'date_obj': date,
                'date': date.strftime('%Y-%m-%d'),
                'location': raw_launch[1],
                'goal': raw_launch[3],
                'launch_key': f'key_{raw_launch[0]}',
                'has_or_needs_img': has_or_needs_img,
                'img_file_label': img_file_label
            })

            ## print(f'\n\nLAUNCH:  {launches_metadata[-1]}')
            
            if raw_launch[0] != 0:
                res = cur.execute('SELECT * FROM flights WHERE launch_id=?', (raw_launch[0],))
                raw_flights = res.fetchall()
            else:
                all_flights_res = cur.execute('SELECT * FROM flights')
                raw_all_flights = all_flights_res.fetchall()
                all_sorted_launch_ids_res = cur.execute('SELECT launch_id FROM launches')
                all_launch_ids = []
                for id in all_sorted_launch_ids_res.fetchall():
                    all_launch_ids.append(id[0])
                raw_flights = []
                for raw_flight in raw_all_flights:
                    if raw_flight[1] not in all_launch_ids or raw_flight[1] == 0:
                        raw_flights.append(raw_flight)


            flights = []
            for raw_flight in raw_flights:
                filename = f'flight_{raw_flight[0]}.csv'
                rel_dir = os.path.join('archive-data', 'flight-data')
                data_filename = os.path.join(app.root_path, rel_dir, filename)

                has_csv = os.path.exists(data_filename)

                has_or_needs_csv = 'Has' if has_csv else 'Needs'

                ## print(f'FLIGHT WITH FILENAME: [{data_filename}]')
                ## print(f'HAS CSV:  [{has_csv}]')
                
                try:
                    time = datetime.strptime(raw_flight[2], "%H:%M")
                except Exception:
                    time = datetime(year=0, month=1, day=1, hour=0, minute=0)

                flights.append({
                    'flight_id': raw_flight[0],
                    'launch_id': raw_flight[1],
                    'time': time.strftime('%H:%M'),
                    'rocket_name': raw_flight[3],
                    'motor': raw_flight[4],
                    'apogee': raw_flight[5],
                    'notes': raw_flight[6],
                    'has_or_needs_csv': has_or_needs_csv
                })

                ## print(f'\nFLIGHT:  {flights[-1]}')
            
            flights_by_launch[f'key_{raw_launch[0]}'] = flights



        launches_metadata.sort(key=lambda x: x['date_obj'], reverse=True)

        flights_by_launch_sorted = flights_by_launch

        ## print(datetime.now().strftime('%Y-%m-%d'))


        return render_template(os.path.join('portfolio', 'launch-archive', 'edit-flights.html'), title='Edit Launches', launches_metadata=launches_metadata, flights_by_launch=flights_by_launch_sorted, today=datetime.now().strftime('%Y-%m-%d'), now=datetime.now().strftime('%H:%M'))
    print_unauth('Access edit launches')
    return redirect(f'/login?redirect-path={request.path}')

@app.route('/launches/edit/update/<edit_data>', methods=['POST'])
def update_launch_data(edit_data):
    if is_logged_in():
        info = str(edit_data).split('-')


        mode = info[0]
        flight_id = info[1]
        column_name = info[2]
        # print(info)

        if mode == 'f' and column_name == 'flight_data':
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            # print(file.filename)

            # 3. Save the file
            if file:
                # Use secure_filename to prevent directory traversal attacks
                filename = secure_filename(f'flight_{flight_id}.csv')
                save_path = os.path.join('archive-data', 'flight-data', filename)
                
                try:
                    file.save(save_path)
                    # print(f"File saved to: {save_path}")
                    # Send a success response
                    print_file_upload(filename, 'Flight CSV Data', save_path)
                    return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
                except Exception as e:
                    print_error('Failed to save flight CSV', str(e), f'flight_id={flight_id}')
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

        elif mode == 'l' and column_name == 'img':
            # print('New image file!')
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            # print(file.filename)

            # 3. Save the file
            if file:
                # Use secure_filename to prevent directory traversal attacks
                file_extension = file.filename.split('.')[-1]
                filename = secure_filename(f'launch_{flight_id}.{file_extension}')
                save_path = os.path.join('archive-data', 'flight-images', filename)
                
                try:
                    optimize_and_save_image(file, save_path)
                    # print(f"File saved to: {save_path}")
                    # Send a success response
                    print_file_upload(filename, 'Launch Image', 'archive-data/flight-images')
                    return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
                except Exception as e:
                    print_error('Failed to save launch image', str(e), f'launch_id={flight_id}')
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

        # print(mode, flight_id, column_name)

        try:
            value = request.get_json(force=True)
        except Exception:
            raw = request.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else {}
            except Exception:
                return 'Invalid JSON data', 400

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()

        if mode == 'f':
            # print(column_name)
            if column_name == 'clear_data':
                data_path = os.path.join('archive-data', 'flight-data', f'flight_{flight_id}.csv')
                if os.path.exists(data_path):
                    os.remove(data_path)
                else:
                    return redirect('/launches/edit')
                return redirect('/launches/edit')
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_id', 'time', 'rocket_name', 'motor', 'apogee', 'notes'}
            if column_name not in allowed_cols:
                # print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE flights SET {column_name} = ? WHERE flight_id = ?', (new_value, flight_id))
                con.commit()
                # print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    # print(f'No flight with flight_id={flight_id} found to update')
                    return jsonify({"error": "Flight ID not found"}), 404
                print_update_db('Flights', column_name)
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                # print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()

        elif mode == 'l':
            if column_name == 'clear_img':
                for ext in ALLOWED_IMG_EXTENSIONS:
                    data_path = os.path.join('archive-data', 'flight-images', f'launch_{flight_id}{ext}')
                    # print(data_path)
                    if os.path.exists(data_path):
                        os.remove(data_path)
                        
                return redirect('/launches/edit')
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_date', 'location', 'goal'}
            if column_name not in allowed_cols:
                # print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE launches SET {column_name} = ? WHERE launch_id = ?', (new_value, flight_id))
                con.commit()
                # print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    # print(f'No flight with launch_id={flight_id} found to update')
                    return jsonify({"error": "Launch ID not found"}), 404
                print_update_db('Launches', column_name)
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                # print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()



        return jsonify({"error": "Could not update database"}), 500
    else:
        return jsonify({"error": "Unauthorized  D:"}), 401

@app.route('/launches/edit/delete/<launch_id>', methods=['POST'])
def delete_launch(launch_id):
    if is_logged_in():
        # print('User wants to delete launch: ', launch_id)
        if launch_id == 0:
            print_warning('Attempted to delete unsorted launch (id: 0)')
            return redirect('/launches/edit')
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM launches WHERE launch_id=?', (launch_id,))
            con.commit()
        except Exception as e:
            print_error('Failed to delete launch from database', str(e), f'launch_id={launch_id}')
            return redirect('/launches/edit')
        
        try:
            res = cur.execute('UPDATE flights SET launch_id = 0 WHERE launch_id=?', (launch_id,))
            con.commit()
            print_update_db('Launches', f'Launch {launch_id} deleted')
        except Exception as e:
            print_error('Failed to update flights during launch deletion', str(e), f'launch_id={launch_id}')
            return redirect('/launches/edit')
        
        return redirect('/launches/edit')
    print_unauth('Delete launch')
    return redirect('/login?redirect-path=/launches/edit')

@app.route('/launches/edit/delete-flight/<flight_id>', methods=['POST'])
def delete_flight(flight_id):
    if is_logged_in():
        # print('User wants to delete flight: ', flight_id)
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM flights WHERE flight_id=?', (flight_id,))
            con.commit()
            print_update_db('Flights', f'Flight {flight_id} deleted')
        except Exception as e:
            print_error('Failed to delete flight', str(e), f'flight_id={flight_id}')
            return redirect('/launches/edit')
            return redirect('/launches/edit')
        
        return redirect('/launches/edit')
    print_unauth('Delete flight')
    return redirect('/login?redirect-path=/launches/edit')

@app.route('/launches/edit/dupe-flight/<flight_id>', methods=['POST'])
def dupe_launch(flight_id):
    if is_logged_in():
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('SELECT * FROM flights WHERE flight_id=?', (flight_id,))
            data = res.fetchall()
            raw_flight = data[0]
        except Exception as e:
            print_error('Failed to fetch flight data', str(e))
            return redirect('/launches/edit')

        launch_id = raw_flight[1]
        time = raw_flight[2]
        name = raw_flight[3]
        motor = raw_flight[4]
        apogee = ''
        notes = raw_flight[6]

        # print('User wants to create flight in launch: ', launch_id)
        print_info('Creating duplicate flight', f'launch_id={launch_id}, rocket={name}')

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', (launch_id, time, name, motor, apogee, notes))
            con.commit()
            print_update_db('Flights', f'Flight duplicated - rocket: {name}, motor: {motor}')
        except Exception as e:
            # print(f'DB update error: {e}')
            print_error('Failed to create flight in database', str(e), f'launch_id={launch_id}')
            return redirect('/launches/edit')
                

        return redirect('/launches/edit')
    print_unauth('Add flight')
    return redirect('/login?redirect-path=/launches/edit')


@app.route('/launches/edit/new', methods=['POST'])
def add_launch():
    if is_logged_in():
        form = request.form
        try:
            date = form.get('date')
            location = form.get('location')

        except Exception as e:
            return redirect('/launches/edit')

        try:
            img = request.files['img_file']
            # print('IMAGE AHHH ' + str(img))
        except KeyError:
            # print('No flight data.')
            img = None

        # print(img)

        # print('User wants to create launch: ')

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO launches (launch_date, location) VALUES (?, ?)', (date, location))
            con.commit()
            print_update_db('Launches', f'Launch created - date: {date}, location: {location}')
        except Exception as e:
            # print(f'DB update error: {e}')
            print_error('Failed to create launch', str(e), f'date={date}, location={location}')
            return redirect('/launches/edit')
        
        if img:
                launch_id = res.lastrowid
                ext = str(img.filename).split('.')[-1]
                # print(f'PATHNAME: {ext}')
                filename = secure_filename(f'launch_{launch_id}.{ext}')
                save_path = os.path.join('archive-data', 'flight-images', filename)
                
                try:
                    optimize_and_save_image(img, save_path)
                    print_file_upload(filename, 'Launch Image', 'archive-data/flight-images')
                    # print(f"File saved to: {save_path}")
                    # Send a success response
                    return redirect('/launches/edit')
                except Exception as e:
                    print_error('Failed to save launch image on creation', str(e), f'launch_id={launch_id}')
                    return redirect('/launches/edit')
        
        return redirect('/launches/edit')
    print_unauth('Add launch')
    return redirect('/login?redirect-path=/launches/edit')

@app.route('/launches/edit/new-flight', methods=['POST'])
def add_flight():
    if is_logged_in():
        form = request.form
        try:
            launch_id = form.get('launch_id')
            time = form.get('time')
            name = form.get('name')
            motor = form.get('motor')
            apogee = form.get('apogee')
            notes = form.get('notes')

            try:
                flight_data = request.files['flight_data']
            except KeyError:
                # print('No flight data.')
                flight_data = None

            # print(flight_data)

        except Exception as e:
            print_error('Failed to parse flight creation form', str(e))
            return redirect('/launches/edit')
        

        # print('User wants to create flight in launch: ', launch_id)
        print_info('Creating new flight', f'launch_id={launch_id}, rocket={name}')

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', (launch_id, time, name, motor, apogee, notes))
            con.commit()
            print_update_db('Flights', f'Flight created - rocket: {name}, motor: {motor}')
        except Exception as e:
            # print(f'DB update error: {e}')
            print_error('Failed to create flight in database', str(e), f'launch_id={launch_id}')
            return redirect('/launches/edit')
        
        flight_id = res.lastrowid
        
        if flight_data:
                # Use secure_filename to prevent directory traversal attacks
                filename = secure_filename(f'flight_{flight_id}.csv')
                save_path = os.path.join('archive-data', 'flight-data', filename)
                
                try:
                    flight_data.save(save_path)
                    print_file_upload(filename, 'Flight CSV Data', 'archive-data/flight-data')
                    # print(f"File saved to: {save_path}")
                    # Send a success response
                    return redirect('/launches/edit')
                except Exception as e:
                    print_error('Failed to save flight CSV on creation', str(e), f'flight_id={flight_id}')
                    return redirect('/launches/edit')
                

        return redirect('/launches/edit')
    print_unauth('Add flight')
    return redirect('/login?redirect-path=/launches/edit')
#endregion

#region projects
@app.route('/projects/edit', methods=['GET'])
def serve_edit_projects_list():
    if is_logged_in():
        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()

        res = cur.execute('SELECT * FROM projects')

        raw_projects = res.fetchall()
        
        projects = []
        for raw_project in raw_projects:
            # print(raw_project[2])
            has_project_folder = os.path.exists(os.path.join('projects', raw_project[2]))
            has_md_file = os.path.exists(os.path.join('portfolio', 'projects', raw_project[2], 'project.md'))
            has_content = has_project_folder and has_md_file

            is_visible = raw_project[1] != 0
            
            if is_visible:
                if has_content:
                    status = 'Okay'
                else:
                    status = 'Missing Content'
            else:
                status = 'Hidden'

            projects.append({
                'project_id': raw_project[0],
                'display_order': raw_project[1],
                'dir_name': raw_project[2],
                'project_name': raw_project[3],
                'project_desc': raw_project[4],
                'has_project_folder': has_project_folder,
                'download_link': f'/projects/edit/{raw_project[2]}/download',
                'date': raw_project[5],
                'status': status,
                'primary_link': raw_project[6],
                'secondary_link': raw_project[7],
                'primary_link_label': raw_project[8],
                'secondary_link_label': raw_project[9],
                'has_fallback_img': os.path.exists(os.path.join('project-fallback-images', f'{raw_project[2]}.webp'))
            })

        return render_template(os.path.join('portfolio', 'projects', 'edit-projects-list.html'), title='Edit Projects', projects=projects)
    else:
        print_unauth('Access edit projects')
        return redirect('/login?redirect-path=projects/edit')

@app.route('/projects/edit/refresh', methods=['POST'])
def reload_html_files_post():
    if is_logged_in():
        print_info('Reloading all project HTML files')
        remake_all_project_html_files()
        print_update_db('Projects', 'All HTML files regenerated')
        return redirect('/projects/edit')
    else:
        print_unauth('Reload all html files')
        return redirect('/login?redirect-path=/projects/edit')



@app.route('/projects/edit/<project_info>/update', methods=['POST'])
def update_project(project_info):
    """
    Handles file uploads for a specific project based on the project_info string.
    """
    if is_logged_in():
        
        try:
            # 1. Parse the project_info string
            # Expected format: p-{project_id}-{project_dir_name}-{column_name}
            info = str(project_info).split('-')
            
            # Ensure the ID format is correct before unpacking
            if len(info) != 4:
                return jsonify({
                    "error": "Invalid project_info format",
                    "info_received": project_info
                }), 400

            mode = info[0]
            project_id = info[1]
            project_dir_name = info[2]
            column_name = info[3]
            

            # print(f"Mode: {mode}, ID: {project_id}, Dir: {project_dir_name}, Column: {column_name}")

        except Exception as e:
            return jsonify({
                "error": "Failed to parse project_info",
                "details": str(e)
            }), 400

        # if this updates project files
        if column_name == 'project_files':

            
            if 'files' not in request.files:
                return jsonify({"error": "No 'files' part in the request"}), 400
                
            files = request.files.getlist('files') # files uploaded in a dir come as a big list, so must parse all

            if not files:
                return jsonify({"error": "No files selected"}), 400

            saved_files = []
            errors = {}
            md_saved = False

            # create target dirs
            try:
                base_project_path = os.path.join('projects', project_dir_name)
                img_save_dir = os.path.join(base_project_path, 'img')

                if os.path.exists(base_project_path):
                    try:
                        rmtree(base_project_path)
                        # print(f'Deleted path: {base_project_path}')
                    except Exception as e:
                        print(f'Error removing project directory. DIR: {base_project_path}  ERR: {e}')
                
                # crate img dirs
                os.makedirs(img_save_dir, exist_ok=True)
                
            except Exception as e:
                return jsonify({"error": f"Could not create directories: {e}"}), 500

            # 4. Loop through all uploaded files
            for file in files:
                if file and file.filename:
                    filename = secure_filename(file.filename)
                    extension = get_file_extension(filename)
                    
                    try:
                        # 5. Handle MARKDOWN files
                        if extension in ALLOWED_MD_EXTENSIONS:
                            if not md_saved:
                                # Save as 'project.md' as requested
                                save_path = os.path.join(base_project_path, 'project.md')
                                file.save(save_path)
                                saved_files.append(f"Markdown: {save_path}")
                                md_saved = True
                                print_file_saved('Project Markdown File', os.path.join(project_dir_name, 'project.md'))
                            else:
                                # A project.md already exists
                                errors[filename] = "Skipped (only one .md file is saved as project.md)"
                        
                        # 6. Handle IMAGE files
                        elif extension in ALLOWED_IMG_EXTENSIONS:
                            is_thumbnail = True if file.filename.split('.')[0].lower() == 'thumbnail' else False


                            # Save with original (sanitized) name in 'img' subdir
                            save_path = os.path.join(img_save_dir, f'{filename.split('.')[0]}.webp')
                            optimize_and_save_image(file, save_path)
                            saved_files.append(f"Image: {save_path}")
                            
                            if is_thumbnail:
                                # print('Found a thumbnail!  ' + file.filename)
                                thumbnail_save_path = os.path.join(base_project_path, 'thumbnail.webp')
                                # print(f'save path: {save_path}')
                                # print(f'thumbnail save path: {thumbnail_save_path}')
                                shutil.copy(save_path, thumbnail_save_path)

                        else:
                            errors[filename] = "File type not allowed"
                            
                    except Exception as e:
                        errors[filename] = f"Failed to save: {str(e)}"
            
            is_md_processed = False
            if md_saved and base_project_path:
                is_md_processed = md_to_html(project_dir_name)

            if not is_md_processed:
                return jsonify({
                    "message": "Error when processing "
                }), 500

            return jsonify({
                "message": "Files processed",
                "saved": saved_files,
                "errors": errors
            }), 200
        elif column_name == 'fallback_img':
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            # print(file.filename)

            # 3. Save the file
            if file:
                # Use secure_filename to prevent directory traversal attacks
                file_extension = file.filename.split('.')[-1]
                filename = secure_filename(f'{project_dir_name}.{file_extension}')
                save_path = os.path.join('project-fallback-images', filename)
                
                try:
                    optimize_and_save_image(file, save_path)
                    # print(f"File saved to: {save_path}")
                    # Send a success response
                    print_file_upload(filename, 'Project Fallback Image', 'project-fallback-images')
                    return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
                except Exception as e:
                    print_error('Failed to save launch image', str(e), f'proj id={project_id}')
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500
                
            return jsonify({"error": "idk something went wrong"}), 500
            
        else: # IF NORMAL UPDATE (DB)
            try:
                value = request.get_json(force=True)
            except Exception:
                raw = request.get_data(as_text=True)
                try:
                    value = json.loads(raw) if raw else {}
                except Exception:
                    return 'Invalid JSON data', 400

            con = sqlite3.connect('databases/project-list.db')
            cur = con.cursor()

            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'display_order', 'project_name', 'project_desc', 'date', 'primary_link', 'secondary_link', 'primary_link_label', 'secondary_link_label'}
            if column_name not in allowed_cols:
                # print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE projects SET {column_name} = ? WHERE project_id = ?', (new_value, project_id))
                con.commit()
                print_update_db('Projects', f'{column_name} updated for project {project_id}')
                # print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    # print(f'No flight with project_id={project_id} found to update')
                    print_error('Project not found during update', f'project_id={project_id}')
                    return jsonify({"error": "Flight ID not found"}), 404
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                # print('DB update error:', e)
                print_error('Failed to update project field', str(e), f'project_id={project_id}, column={column_name}')
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()     
    else:
        return jsonify({"error": "Unauthorized"}), 401

@app.route('/projects/edit/<project_id>/delete', methods=['POST'])
def delete_project(project_id):
    if is_logged_in():
        # print('User wants to delete project: ', project_id)
        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM projects WHERE project_id=?', (project_id,))
            con.commit()
            print_update_db('Projects', f'Project {project_id} deleted')
            # TODO? - delete md file possibly
            # print('deleted?')
        except Exception as e:
            # print('exception: ' + str(e))
            print_error('Failed to delete project', str(e), f'project_id={project_id}')
            return redirect('/projects/edit')
        
        return redirect('/projects/edit')
    print_unauth('Delete project')
    return redirect('/login?redirect-path=/projects/edit')

@app.route('/projects/edit/new-project', methods=['POST'])
def add_project():
    if is_logged_in():
        form = request.form
        try:
            display_order = form.get('display_order')
            project_name = form.get('project_name')
            project_desc = form.get('project_desc')
            dir_name = form.get('dir_name')
            date = form.get('date')
            primary_link = form.get('primary_link')
            secondary_link = form.get('secondary_link')
            primary_link_label = form.get('primary_link_label')
            secondary_link_label = form.get('secondary_link_label')
            print(secondary_link_label)

            if project_name == '' or project_name == None:
                project_name = f'Untitled Project {datetime.now().strftime('%d-%m-%Y, %H:%M:%D')}'

            project_name_url = format_project_url_text(project_name)


        except Exception as e:
            print_error('Failed to parse project creation form', str(e))
            return redirect('/projects/edit')
        
        # print('User wants to create project')
        print_info('Creating new project', f'name={project_name}, date={date}')

        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO projects (display_order, dir_name, project_name, project_desc, date, primary_link, secondary_link, primary_link_label, secondary_link_label) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (display_order, dir_name, project_name, project_desc, date, primary_link, secondary_link, primary_link_label, secondary_link_label))
            con.commit()
            print_update_db('Projects', f'Project created - {project_name_url}')
        except Exception as e:
            # print(f'DB update error: {e}')
            print_error('Failed to create project in database', str(e))
            return redirect('/projects/edit')
                

        return redirect('/projects/edit')
    print_unauth('Add project')
    return redirect('/login?redirect-path=/projects/edit')
#endregion

#region photography
@app.route('/photography', methods=['GET'])
def serve_photography():
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()

    res = cur.execute('SELECT * FROM collections')

    raw_collections = res.fetchall()

    collections = []

    for collection in raw_collections:
        if collection[1] != 0:
            collections.append([
                collection[0],
                collection[1],
                collection[2],
                collection[3],
                collection[4]])
    print(collections)

    return render_template(os.path.join('portfolio', 'photography', 'photography.html'), collections=collections, title='Photography')


@app.route('/photography/<url_title>', methods=['GET'])
def serve_photography_collection(url_title):
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()

    res = cur.execute('SELECT * FROM collections WHERE url_title=?', (url_title,))

    raw_collection = res.fetchall()[0]


    print(raw_collection)

    collection_id = raw_collection[0]
    collection_title = raw_collection[3]
    print(collection_title)

    res = cur.execute('SELECT image_id FROM collection_images WHERE collection_id=?', (collection_id,))

    images = res.fetchall()

    print(images)


    return render_template(os.path.join('portfolio', 'photography', 'photography-collection.html'), images=images, title=collection_title)



@app.route('/photography/edit', methods=['GET'])
def serve_edit_photography():
    if is_logged_in:
        con = sqlite3.connect('databases/photography.db')
        cur = con.cursor()

        res = cur.execute('SELECT * FROM collections')

        raw_collections = res.fetchall()

        collections = []

        for collection in raw_collections:
            collections.append([
                collection[0],
                collection[1],
                collection[2],
                collection[3],
                collection[4],
                0
                ])
        print(collections)

        res = cur.execute('SELECT * FROM images')

        raw_images = res.fetchall()
        images = []

        for i, image in enumerate(raw_images):
            res = cur.execute('SELECT collection_id FROM collection_images WHERE image_id=?', (image[0],))
            raw_collection_images = res.fetchall()

            current_collections = []
            for collection in raw_collection_images:
                current_collections.append(collection[0])
                print(f'image {image[0]} has collection {collection[0]}')
                for actual_collection in collections:
                    print(f'ac {actual_collection}     c imgs {collection}')
                    if actual_collection[0] == collection[0]:
                        print('hit')
                        actual_collection[5] += 1

            
            print(current_collections)
            


            images.append({
                'id': image[0],
                'datetime': datetime.strptime(image[1], '%Y-%m-%d %H:%M:%S').strftime('%b %d, %Y %I:%M:%S %p') if image[1] else '',
                'res': f'{image[2]}x{image[3]}',
                'size': format_bytes(image[4], 1),
                'has_cam_info': True if image[5] else False,
                'camera_model': image[5],
                'focal_length': image[6],
                'aperture': round(image[7], 1) if image[7] else None,
                'shutter_speed': format_shutter_speed(image[8]),
                'ISO': image[9],
                'lens': image[10],
                'current_collections': current_collections
            })
            

        
        print(raw_images)

        return render_template(os.path.join('portfolio', 'photography', 'edit-photography.html'), images=images, collections=collections, title='Edit Photography')
        
    else:
        return redirect('/login?redirect-path=/photography/edit')


@app.route('/photography/edit/update/<collection_info>', methods=['POST'])
def update_collections(collection_info):
    """
    Handles file uploads for a specific project based on the project_info string.
    """
    if is_logged_in():
        
        try:
            # 1. Parse the project_info string
            # Expected format: p-{project_id}-{project_dir_name}-{column_name}
            info = str(collection_info).split('-')
            
            # Ensure the ID format is correct before unpacking
            if len(info) != 3:
                # print(info)
                # print(len(info))
                return jsonify({
                    "error": "Invalid review_info format",
                    "info_received": collection_info
                }), 400

            mode = info[0]
            id = info[1]

            column_name = info[2]


            # print(f"Mode: {mode}, ID: {review_id}, Column: {column_name}")

        except Exception as e:
            return jsonify({
                "error": "Failed to parse project_info",
                "details": str(e)
            }), 400
        
        try:
            value = request.get_json(force=True)
        except Exception:
            raw = request.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else {}
            except Exception:
                return 'Invalid JSON data', 400
        
        try:
            new_value = value.get('value', None)
        except Exception:
            return 'Invalid JSON data', 400


        if mode == 'c':
            # 2. Check if this request is for project_files

            con = sqlite3.connect('databases/photography.db')
            cur = con.cursor()

            print(value)

            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'display_order', 'url_title', 'collection_title', 'collection_type', 'thumbnail_image_id'}
            if column_name not in allowed_cols:
                # print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400


            try:
                print(f'{id} is id,  {column_name} is column name, {new_value} is val')
                res = cur.execute(f'UPDATE collections SET {column_name} = ? WHERE collection_id = ?', (new_value, id))
                con.commit()
                print_update_db('Photography (Collections)', column_name)
                # print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    # print(f'No flight with review_id={review_id} found to update')
                    return jsonify({"error": "Collection ID not found"}), 404
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                # print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()
        elif mode == 'ic':
            con = sqlite3.connect('databases/photography.db')
            cur = con.cursor()

            image_id = id
            collection_id = column_name

            print(f'{image_id} is image id,  {collection_id} is collection id, {new_value} is val')
            if new_value == 'true':
                try:
                    res = cur.execute('INSERT INTO collection_images (image_id, collection_id) VALUES (?, ?)', (image_id, collection_id))
                    con.commit()
                    print_update_db('Photography (Collections)', column_name)
                    # print(res)
                    # Optional: check if any row was actually updated
                    return jsonify({
                        "message": f"Connection added successfully!",
                        "column_name": 'Connections'
                    }), 200
                except Exception as e:
                    # print('DB update error:', e)
                    return jsonify({"error": f"Database update error: {e}"}), 500
                finally:
                    con.close()
            elif new_value == 'false':
                try:
                    res = cur.execute('DELETE FROM collection_images WHERE collection_id=? AND image_id=?', (collection_id, image_id))
                    con.commit()
                    print_update_db('Photography (Collections)', column_name)
                    # print(res)
                    # Optional: check if any row was actually updated
                    return jsonify({
                        "message": f"Connection deleted successfully!",
                        "column_name": 'Connections'
                    }), 200
                except Exception as e:
                    # print('DB update error:', e)
                    return jsonify({"error": f"Database update error: {e}"}), 500
                finally:
                    con.close()
            else:
                return jsonify({"error": f"Not a valid checkbox value ({new_value})"}), 400

        else:
            return jsonify({"error": f"Not a valid mode ({mode})"}), 400


    else:
        return jsonify({"error": "Unauthorized"}), 401

@app.route('/photography/edit/new/collections', methods=['POST'])
def add_collection():
    if is_logged_in():
        form = request.form
        try:
            display_order = form.get('display_order')
            collection_title = str(form.get('collection_title')).strip()
            url_title = str(collection_title).replace(' ', '_').lower()
            thumbnail_image_id = form.get('thumbnail_image_id')

        except Exception as e:
            return redirect('/photography/edit')
        
        # print('User wants to create review')

        # print(f'book img path: {book_img_path}')

        con = sqlite3.connect('databases/photography.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO collections (display_order, url_title, collection_title, thumbnail_image_id) VALUES (?, ?, ?, ?)', (display_order, url_title, collection_title, thumbnail_image_id))
            con.commit()
            print_update_db('Photography', 'Created collection')
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/photography/edit')
        
        review_id = res.lastrowid

        return redirect('/photography/edit')
    print_unauth('Add collection')
    return redirect('/login?redirect-path=/photography/edit')

@app.route('/photography/edit/delete/collections/<collection_id>', methods=['POST'])
def delete_collection(collection_id):
    if is_logged_in():
        # print('User wants to delete review: ', review_id)
        con = sqlite3.connect('databases/photography.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM collections WHERE collection_id=?', (collection_id,))
            con.commit()
            print_update_db('Photography (Collections)', f'Collection {collection_id} deleted')
        except Exception as e:
            # print('exception: ' + str(e))
            return redirect('/photography/edit')
        
        try:
            os.remove(os.path.join(IMAGE_DIR, f'{collection_id}.webp'))
            os.remove(os.path.join(IMAGE_DIR, f'{collection_id}_full-qual.webp'))
        except Exception as e:
            print('')
            return redirect('/photography/edit')

        return redirect('/photography/edit')
    print_unauth('Delete collection')
    return redirect('/login?redirect-path=/photography/edit')

@app.route('/photography/edit/delete/images/<image_id>', methods=['POST'])
def delete_image(image_id):
    if is_logged_in():
        # print('User wants to delete review: ', review_id)
        con = sqlite3.connect('databases/photography.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM images WHERE image_id=?', (image_id,))
            con.commit()
            print_update_db('Photography (Image)', f'Image {image_id} deleted from images table')
        except Exception as e:
            # print('exception: ' + str(e))
            return redirect('/photography/edit')
        
        try:
            res = cur.execute('DELETE FROM collection_images WHERE image_id=?', (image_id,))
            con.commit()
            print_update_db('Photography (Collections)', f'Image {image_id} deleted from collection_images table')
        except Exception as e:
            # print('exception: ' + str(e))
            return redirect('/photography/edit')
        
        try:
            os.remove(os.path.join(IMAGE_DIR, f'{image_id}.webp'))
            os.remove(os.path.join(IMAGE_DIR, f'{image_id}_full-qual.webp'))
        except Exception as e:
            print('')
            return redirect('/photography/edit')

        return redirect('/photography/edit')
    print_unauth('Delete photo')
    return redirect('/login?redirect-path=/photography/edit')

# Standard EXIF Tag IDs
TAG_MODEL = 272 
TAG_DATETIME = 306
TAG_EXIF_OFFSET = 34665 # Pointer to the SubIFD where ISO/Aperture live

# SubIFD Tag IDs
TAG_EXPTIME = 33434     # Shutter Speed
TAG_FNUMBER = 33437     # Aperture
TAG_ISO = 34855         # ISO
TAG_DATETIME_ORIG = 36867
TAG_FOCAL_LENGTH = 37386
TAG_LENS_MODEL = 42036

@app.route('/photography/edit/upload', methods=['POST'])
def upload_img():
    if is_logged_in():
        files = request.files

        if not files:
            return jsonify({'error': 'No files in request'}), 400
        
        saved_images = []
        errors = []
        
        conn = None
        
        try:
            conn = sqlite3.connect('databases/photography.db')
            cursor = conn.cursor()
            
            for key in files.keys():
                for file in files.getlist(key):
                    
                    # 1. Validation
                    if not file or file.filename == '' or not file.filename:
                        continue
                        
                    ext = file.filename.split('.')[-1].lower()
                    if f'.{ext}' not in ALLOWED_IMG_EXTENSIONS:
                        errors.append(f"Skipped {file.filename}: Invalid extension")
                        continue

                    # Variables for DB (Initialize with Defaults)
                    # This ensures the DB insert works even if metadata fails
                    db_datetime = None
                    res_h = 0
                    res_w = 0
                    file_size = 0
                    camera = None
                    lens = None
                    focal_length = None
                    aperture = None
                    shutter_speed = None
                    iso = None

                    try:
                        # 2. Extract Metadata
                        # Calculate file size
                        file.stream.seek(0, os.SEEK_END)
                        file_size = file.stream.tell()
                        file.stream.seek(0) # Reset pointer to start

                        image = Image.open(file.stream)
                        
                        # Dimensions
                        res_w, res_h = image.size

                        # EXIF Extraction
                        exif = image.getexif()
                        
                        if exif:
                            # Base Tags
                            camera = exif.get(TAG_MODEL)
                            date_str = exif.get(TAG_DATETIME)

                            # Get SubIFD (Where the camera settings actually live)
                            # safely get the nested dictionary
                            sub_ifd = exif.get_ifd(TAG_EXIF_OFFSET)
                            
                            if sub_ifd:
                                # Overwrite generic date with 'Original' date if available
                                if sub_ifd.get(TAG_DATETIME_ORIG):
                                    date_str = sub_ifd.get(TAG_DATETIME_ORIG)

                                
                                focal_length = float(str(sub_ifd.get(TAG_FOCAL_LENGTH)))
                                aperture = float(str(sub_ifd.get(TAG_FNUMBER)))
                                iso = int(str(sub_ifd.get(TAG_ISO)))
                                lens = str(sub_ifd.get(TAG_LENS_MODEL))
                                
                                # Shutter speed often comes as float (0.004). 
                                # We convert to string per your schema.
                                shutter_speed = float(str(sub_ifd.get(TAG_EXPTIME)))

                            # Format Date for DB
                            if date_str:
                                try:
                                    # Standard EXIF format: 'YYYY:MM:DD HH:MM:SS'
                                    db_datetime = datetime.strptime(date_str, '%Y:%m:%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')
                                except ValueError:
                                    # Keep raw string if parse fails
                                    db_datetime = str(date_str)

                    except Exception as e:
                        print(f'Metadata warning for {file.filename}: {str(e)}')
                        # We continue processing even if metadata extraction fails

                    # Reset stream position before passing to save function
                    file.stream.seek(0)

                    try:
                        # 3. Create DB entry matching the SCHEMA
                        query = '''
                            INSERT INTO images 
                            (datetime, res_h, res_w, size, camera, focal_length, aperture, shutter_speed, iso, lens) 
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        '''
                        
                        cursor.execute(query, (
                            db_datetime, res_h, res_w, file_size, camera, focal_length, aperture, shutter_speed, iso, lens
                        ))
                        
                        image_id = cursor.lastrowid
                        
                        # 4. Save and Optimize
                        target_filename = str(image_id)
                        target_path = os.path.join(IMAGE_DIR, target_filename)
                        
                        # Standard web optimization
                        optimize_and_save_image(file, target_path, max_size=(1200, 1200))

                        # High Res version
                        target_filename_hr = f'{str(image_id)}_high-res'
                        target_path_hr = os.path.join(IMAGE_DIR, target_filename_hr)
                        optimize_and_save_image(file, target_path_hr, max_size=False, quality=100)
                        
                        conn.commit()
                        saved_images.append({'id': image_id, 'original_name': file.filename})

                    except Exception as e:
                        print(f"Error saving {file.filename}: {str(e)}")
                        errors.append(f"Error processing {file.filename}: {str(e)}")

        except sqlite3.Error as db_err:
            return jsonify({'error': f"Database connection error: {str(db_err)}"}), 500
        finally:
            if conn:
                conn.close()
        
        return jsonify({
            'message': 'Upload process finished.',
            'uploaded': saved_images,
            'errors': errors
        }), 200
        
    else:
        return jsonify({"error": "Unauthorized"}), 401       

#endregion

#region reviews
@app.route('/reviews/edit', methods=['GET'])
def serve_edit_reviews_list():
    if is_logged_in():
        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()

        res = cur.execute('SELECT * FROM reviews')

        raw_reviews = res.fetchall()
        
        reviews = []
        for raw_review in raw_reviews:
            # print(raw_review[2])
            # Check for any allowed image extension for this review (e.g., review_1.jpg, review_1.png, etc.)
            has_image = False
            try:
                for ext in ALLOWED_IMG_EXTENSIONS:
                    image_path = os.path.join('review-images', f'review_{raw_review[0]}{ext}')
                    if os.path.exists(image_path):
                        has_image = True
                        break
            except Exception:
                has_image = False

            reviews.append({
                'review_id': raw_review[0],
                'display_order': raw_review[1],
                'content_title': raw_review[2],
                'content_desc': raw_review[3],
                'review_text': raw_review[4],
                'has_image': has_image
            })

        return render_template(os.path.join('other', 'reviews', 'edit-reviews-list.html'), title='Edit Reviews', reviews=reviews)
    else:
        print_unauth('Access edit reviews')
        return redirect('/login?redirect-path=reviews/edit')

@app.route('/reviews/edit/<review_info>/update', methods=['POST'])
def update_reviews(review_info) -> Any:
    """
    Handles file uploads for a specific project based on the project_info string.
    """
    if is_logged_in():
        
        try:
            # 1. Parse the project_info string
            # Expected format: p-{project_id}-{project_dir_name}-{column_name}
            info = str(review_info).split('-')
            
            # Ensure the ID format is correct before unpacking
            if len(info) != 3:
                # print(info)
                # print(len(info))
                return jsonify({
                    "error": "Invalid review_info format",
                    "info_received": review_info
                }), 400

            mode = info[0]
            review_id = info[1]
            # info contains 3 parts; indexes are 0,1,2 — use index 2 for column name
            column_name = info[2]


            # print(f"Mode: {mode}, ID: {review_id}, Column: {column_name}")

        except Exception as e:
            return jsonify({
                "error": "Failed to parse project_info",
                "details": str(e)
            }), 400

        # 2. Check if this request is for project_files
        if column_name == 'review_image':
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            # print(file.filename)

            # 3. Save the file
            if file:
                extension = file.filename.split('.')[-1]
                review_base_name = f'review_{review_id}'
                filename = secure_filename(f'{review_base_name}.{extension}')
                save_path = os.path.join('review-images', filename)
                
                
                for filename in os.listdir('review-images'):
                    if filename.split('.')[0] == review_base_name:
                        try:
                            os.remove(os.path.join('review-images', filename))
                        except Exception as e:
                            print(f'error removing existing review img: {e}')

                try:
                    optimize_and_save_image(file, save_path)
                    # print(f"File saved to: {save_path}, deleting any other same review images")



                    # Send a success response
                    return jsonify({
                        "message": f"File '{filename}' uploaded successfully!"
                    }), 200
                
                except Exception as e:
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

        else:
            try:
                value = request.get_json(force=True)
            except Exception:
                raw = request.get_data(as_text=True)
                try:
                    value = json.loads(raw) if raw else {}
                except Exception:
                    return 'Invalid JSON data', 400

            con = sqlite3.connect('databases/review-list.db')
            cur = con.cursor()

            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'display_order', 'content_title', 'content_desc', 'review_text'}
            if column_name not in allowed_cols:
                # print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE reviews SET {column_name} = ? WHERE review_id = ?', (new_value, review_id))
                con.commit()
                print_update_db('Reviews', column_name)
                # print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    # print(f'No flight with review_id={review_id} found to update')
                    return jsonify({"error": "Review ID not found"}), 404
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                # print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()
    else:
        return jsonify({"error": "Unauthorized"}), 401

@app.route('/reviews/edit/new-review', methods=['POST'])
def add_review():
    if is_logged_in():
        form = request.form
        try:
            display_order = form.get('display_order')
            content_title = form.get('content_title')
            content_desc = form.get('content_desc')
            review_text = form.get('review_text')
            book_filename = str(form.get('image_filename'))
            book_img_filename = book_filename + '.webp'

        except Exception as e:
            return redirect('/reviews/edit')
        
        # print('User wants to create review')

        book_img_path = os.path.join(COVER_CACHE_DIR, book_img_filename)

        # print(f'book img path: {book_img_path}')

        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO reviews (display_order, content_title, content_desc, review_text) VALUES (?, ?, ?, ?)', (display_order, content_title, content_desc, review_text))
            con.commit()
            print_update_db('Reviews', 'Review created')
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/reviews/edit')
        
        review_id = res.lastrowid
        # print('LAST ROW ID')
        # print(review_id)

        # print('book img filename ', book_img_filename)

        # print('book img path ', book_img_path)

        # print(os.path.exists(book_img_path))

        if book_img_filename:
            if os.path.exists(book_img_path):
                # print('weve got a cover image!!')
                filename = f'review_{review_id}.jpg'
                shutil.copy(book_img_path, os.path.join('review-images', filename))
            else:
                filename = f'review_{review_id}.jpg'
                cached_cover_path = os.path.join('review-images', filename)

                # 1. Check if it's already in our cache
                if os.path.exists(cached_cover_path):
                    return redirect('/reviews/edit')


                try:
                    meta = ebookmeta.get_metadata(os.path.join(BOOK_DIR, book_filename)) 
                    
                    if meta and meta.cover_image_data:
                        # PASS IN-MEMORY BYTES: Wrap raw bytes in BytesIO
                        # This mimics a file object so Pillow can read it without saving to disk first
                        image_stream = io.BytesIO(meta.cover_image_data)
                        
                        optimize_and_save_image(
                            image_input=image_stream, 
                            target_path=cached_cover_path,
                            max_size=(600, 800)
                        )
                        return redirect('/reviews/edit')
                        
                except Exception as e:
                    # print(f"Could not extract cover for {book_filename} using get_metadata: {e}")
                    pass
        



        return redirect('/reviews/edit')
    print_unauth('Add review')
    return redirect('/login?redirect-path=/projreviewsects/edit')

@app.route('/reviews/edit/<review_id>/delete', methods=['POST'])
def delete_review(review_id):
    if is_logged_in():
        # print('User wants to delete review: ', review_id)
        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM reviews WHERE review_id=?', (review_id,))
            con.commit()
            print_update_db('Reviews', f'Review {review_id} deleted')
        except Exception as e:
            # print('exception: ' + str(e))
            return redirect('/reviews/edit')
        
        return redirect('/reviews/edit')
    print_unauth('Delete review')
    return redirect('/login?redirect-path=/reviews/edit')
#endregion

#region reading
@app.route('/reading/edit', methods=['GET'])
def serve_edit_books_list():
    #return abort(404)
    if is_logged_in():
        
        all_books = get_all_book_data()

        # --- START: New Sorting Logic ---

        # 1. Define the desired sort order for statuses.
        #    Lower numbers will be sorted first.
        STATUS_PRIORITY = {
            'reading': 1,
            'abandoned': 2,
            'finished': 3,
            'new': 4
            # Any other status (like 'archived') will get priority 5
        }

        # 2. Perform a multi-stage stable sort.
        #    We sort by the secondary key (date) FIRST, then the primary key (status).

        # Pass 1: Sort by modified date, descending (most recent first).
        # We use '1970-01-01' as a default for 'None' so that
        # books never opened sort to the very end.
        books_sorted_by_date = sorted(
            all_books, 
            key=lambda b: b.get('date_finished') or '1970-01-01', 
            reverse=True
        )

        # Pass 2: Sort by status priority, ascending (1, 2, 3, 4).
        # Because Python's sort is "stable," the date order from
        # Pass 1 is preserved *within* each status group.
        books_sorted_final = sorted(
            books_sorted_by_date,
            key=lambda b: STATUS_PRIORITY.get(b.get('status', 'new'), 5)
        )

        for book in books_sorted_final:
            if book['modified_date']:
                book['modified_date'] = datetime.strftime(datetime.strptime(book['modified_date'], '%Y-%m-%d'), '%-m/%-d/%-y')
            book['status'] = str(book['status']).title()

        ## print(books_sorted_final)

        return render_template(os.path.join('other', 'reading', 'edit-books-list.html'), title='Edit eBooks', ebooks=books_sorted_final)
    else:
        print_unauth('Access edit books')
        return redirect('/login?redirect-path=reading/edit')

@app.route('/reading/edit/update/<book_identifier>', methods=['POST'])
def update_books_list(book_identifier):
    if is_logged_in():
        con = sqlite3.connect('book-list.db')
        cur = con.cursor()
        data = str(book_identifier)
        # print(data)
        mode = data[:2]
        filename = data[2:]
        id = filename.split('.')[0]
        # print(mode, id)
        try:
            value = request.get_json(force=True)
        except Exception:
            raw = request.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else ''
            except Exception:
                return 'Invalid JSON data', 400
            
        new_value = value.get('value', None) #type: ignore

        if mode == 's-':
            # print('setting start')
            column_name = 'date_started'
        elif mode == 'f-':
            # print('setting finish')
            column_name = 'date_finished'
        elif mode == 'o-':
            column_name = 'finished_override'
        elif mode == 't-':
            path = os.path.join(BOOK_DIR, filename)
            if not os.path.exists(path):
                return jsonify({
                    "error": f"eBook file not found. Path: '{path}'!"
                }), 404
            meta = ebookmeta.get_metadata(path)
            title = new_value
            if title:
                meta.title = title
                ebookmeta.set_metadata(os.path.join(BOOK_DIR, filename), meta)
                
                return jsonify({
                    "message": f"Book title changed to '{title}'!",
                    "column_name": 'Title'
                }), 200
            else:
                return jsonify({
                    "error": f"No new book title in request!"
                }), 400
        else:
            return jsonify({"error": "Bad Request: Mode (1st 2 letters of id) not accepted"}), 400

        try:
            res = cur.execute(f'UPDATE books SET {column_name} = ? WHERE identifier = ?', (new_value, id))
            con.commit()
            print_update_db('Books', column_name)
            # print(res)
            # Optional: check if any row was actually updated
            if res.rowcount == 0:
                # print(f'No flight with identifier={id} found to update')
                return jsonify({"error": "Book not found"}), 404
            return jsonify({
                "message": f"Column '{column_name}' uploaded successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200
        except Exception as e:
            # print('DB update error:', e)
            return jsonify({"error": f"Database update error: {e}"}), 500
        finally:
            con.close()

    else:
        print_unauth('Update books')
        return jsonify({"error": "Unauthorized"}), 401

@app.route('/reading/edit/new', methods=['POST'])
def upload_book():
    # 1. VALIDATE API KEY (from header)
    # 'X-API-Key' is a common convention for custom headers
    if request.headers.get('X-API-Key') != API_KEY and not is_logged_in():
        # print('bad api key/not logged in')
        print_unauth('Upload book')
        return jsonify({"error": "Unauthorized"}), 401

    # 2. VALIDATE FILE (from 'request.files')
    # Check if the 'book_file' part is in the request
    # print(request.files)
    if 'book' not in request.files:
        # print('no "book" file found')
        return jsonify({"error": "Bad Request: No 'book_file' part in request"}), 400
    

    file = request.files['book']


    
    # Check if user submitted an empty file part
    if not file.filename:
        # print('no file selected')
        return jsonify({"error": "Bad Request: No file selected"}), 400

    # 4. SECURE AND SAVE THE FILE
    # Now we know file.filename is a non-empty string, 
    # so we can safely pass it to our helpers.
    if allowed_file(file.filename):
        
        # This line is now 100% safe and Pylance will be happy
        filename = secure_filename(file.filename)

        ext = filename.split('.')[-1]        
        
        temp_save_path = os.path.join(TEMP_BOOK_DIR, filename)

        
        try:
            # Save the file stream directly to the path
            file.save(temp_save_path)
            print_file_upload(filename, 'eBook File', TEMP_BOOK_DIR)

            # print(f'saved to temp: {temp_save_path}')

            meta = ebookmeta.get_metadata(temp_save_path)

            id = str(meta.identifier).split(':')[-1]

            old_title = str(meta.title)
            new_title = old_title.split('(')[0].strip().strip()
            # print(f'old title: {meta.title}, new title: {new_title}')

            meta.title = new_title # type: ignore

            ebookmeta.set_metadata(temp_save_path, meta)

            final_save_path = os.path.join(BOOK_DIR, f'{id}.{ext}')
            
            if os.path.exists(final_save_path):
                try:
                    os.remove(final_save_path)
                    print_warning('Overwriting existing eBook file', f'Removed existing: {final_save_path}')
                except Exception as e:
                    print_error('Failed to remove existing eBook file before overwrite', str(e), final_save_path)
                    return jsonify({"error": f"Failed to overwrite existing file: {str(e)}"}), 500

            os.rename(temp_save_path, final_save_path)

            print_file_saved('eBook File', new_title)
            print_info('eBook successfully processed', f'Title: {new_title}, ID: {id}')

            # print(f'saved to final: {final_save_path}')

            return jsonify({
                "message": "File uploaded successfully!",
                "filename": filename,
                "save_path": final_save_path
            }), 200
        
        except IOError as e:
            print_error('File IO error during eBook upload', str(e), filename)
            return jsonify({"error": f"File save failed: {str(e)}"}), 500
        except Exception as e:
            print_error('Unexpected error during eBook upload', str(e), filename)
            return jsonify({"error": f"An unexpected error occurred: {str(e)}"}), 500
    
    # If the file extension wasn't in ALLOWED_EXTENSIONS
    return jsonify({"error": "Bad Request: File type not allowed"}), 400

def _parse_lua_metadata(metadata_lua_path):
    """Helper function to safely parse a single Lua metadata file."""
    try:
        with open(metadata_lua_path, 'r', encoding='utf-8') as f:
            lua_content = f.read()
        #py_data_str = lua_content.strip().lstrip('return').strip()
        py_data_str = '{' + f'{lua_content.split('return {')[1].strip()}'
        ## print(py_data_str)


        parsed_data = lua.decode(py_data_str)

        # Bug fix: Ensure the parsed data is a dictionary
        if not isinstance(parsed_data, dict):
            # print(f"Skipping {metadata_lua_path}: parsed data is not a dictionary.")
            return None
        
        return parsed_data

    except Exception as e:
        # print(f"Error parsing Lua file {metadata_lua_path}: {e}")
        return None

def _build_metadata_map(metadata_dir):
    """
    Scans the METADATA_DIR and builds a map of all metadata,
    keyed by the book's base filename. (e.g., 'MyBook.epub': {...})
    """
    metadata_map = {}
    if not os.path.isdir(metadata_dir):
        # print(f"Error: METADATA_DIR '{metadata_dir}' not found.")
        return {}
    ## print(os.listdir(metadata_dir))
    for sdr_folder_name in os.listdir(metadata_dir):
        sdr_folder_path = os.path.join(metadata_dir, sdr_folder_name)
        
        if str(sdr_folder_name.split('.')[1]).startswith('sync-conflict-'):
            if str(sdr_folder_name).endswith('.DS_Store'):
                try:
                    os.remove(sdr_folder_path)
                except Exception as e:
                    print(f'Could not delete .DS_Store: {e}')
            try:
                rmtree(sdr_folder_path)
            except Exception as e:
                print(f'Could not delete conflicting metadata: {e}, skipping loop')
            continue

        if not os.path.isdir(sdr_folder_path) or not sdr_folder_name.endswith('.sdr'):
            continue

        metadata_lua_filename = None
        cover_filename = None
        
        try:
            for filename in os.listdir(sdr_folder_path):
                if filename.startswith('metadata.') and filename.endswith('.lua'):
                    metadata_lua_filename = filename
                if filename in ('cover.jpg', 'cover.png'):
                    cover_filename = filename
                if metadata_lua_filename and cover_filename:
                    break
        except OSError as e:
            # print(f"Could not read directory {sdr_folder_path}: {e}")
            continue

        if not metadata_lua_filename:
            # print('no lua file')
            continue

        metadata_lua_path = os.path.join(sdr_folder_path, metadata_lua_filename)
        parsed_data = _parse_lua_metadata(metadata_lua_path)
        ## print('pARSE Dasofdas:')
        ## print(parsed_data)

        if not parsed_data:
            continue
            
        doc_path_on_ereader = parsed_data.get('doc_path')
        if not doc_path_on_ereader:
            continue
            
        book_filename_key = os.path.basename(doc_path_on_ereader)
        
        metadata_map[book_filename_key] = {
            'parsed_data': parsed_data,
            'sdr_folder_name': sdr_folder_name,
            'cover_filename': cover_filename
        }
    
    return metadata_map

def _get_fallback_metadata(book_path):
    """
    Tries to get metadata from the book file itself using ebookmeta.
    If it fails, it just uses the filename.
    """
    book_filename = os.path.basename(book_path)
    # Default title is a cleaned-up filename
    simple_title = os.path.splitext(book_filename)[0].replace('_', ' ').replace('.', ' ')
    
    try:
        meta = ebookmeta.get_metadata(book_path)
        
        # Check if ebookmeta actually found anything
        if meta and meta.title:
            # --- Case 2: Found File Metadata ---
            authors = ", ".join(meta.author_list) if meta.author_list else 'Unknown Author'
            return {
                'title': meta.title,
                'authors': authors,
                'has_metadata': True,
                'metadata_source': 'file' # Source is the file itself
            }
        else:
            # Fall through to the 'except' block's logic
            raise ValueError("No metadata found in file")
            
    except Exception as e:
        # --- Case 3: No Metadata Found ---
        # This catches errors from ebookmeta (e.g., unsupported file, corrupt)
        # # print(f"ebookmeta failed for {book_filename}: {e}")
        return {
            'title': simple_title,
            'authors': 'Unknown',
            'has_metadata': False,
            'metadata_source': 'none' # No metadata source
        }

def _get_and_cache_cover(book_filename, server_book_path, koreader_sdr_path):
    """
    Finds a cover and saves it to the web-accessible cache.
    Returns the cached filename (e.g., 'MyBook.epub.webp') or None.
    """
    
    # Define the WebP target filename
    cached_filename = book_filename + ".webp"
    cached_cover_path = os.path.join(COVER_CACHE_DIR, cached_filename)

    # 1. Check if already cached
    if os.path.exists(cached_cover_path):
        return cached_filename

    # Ensure the cache directory exists
    os.makedirs(COVER_CACHE_DIR, exist_ok=True)

    # 2. Try to find a pre-generated KOReader cover
    if koreader_sdr_path:
        for cover_name in ('cover.jpg', 'cover.png'):
            koreader_cover_file = os.path.join(koreader_sdr_path, cover_name)
            if os.path.exists(koreader_cover_file):
                try:
                    # PASS THE PATH: The helper detects it is a string path
                    optimize_and_save_image(
                        image_input=koreader_cover_file,
                        target_path=cached_cover_path,
                        max_size=(600, 800) # Smaller size for covers
                    )
                    return cached_filename
                except Exception as e:
                    print(f"Failed to optimize KOReader cover {koreader_cover_file}: {e}")

    # 3. Try to extract cover from the book file metadata
    try:
        meta = ebookmeta.get_metadata(server_book_path) 
        
        if meta and meta.cover_image_data:
            # PASS IN-MEMORY BYTES: Wrap raw bytes in BytesIO
            # This mimics a file object so Pillow can read it without saving to disk first
            image_stream = io.BytesIO(meta.cover_image_data)
            
            optimize_and_save_image(
                image_input=image_stream, 
                target_path=cached_cover_path,
                max_size=(600, 800)
            )
            return cached_filename
            
    except Exception as e:
        # print(f"Could not extract cover for {book_filename} using get_metadata: {e}")
        pass

    # All attempts failed
    return None

def get_all_book_data():
    """
    Scans BOOKS_DIR for all book files and enriches them with metadata
    from either METADATA_DIR (KOReader) or the file itself (ebookmeta).
    """
    con = sqlite3.connect('book-list.db')
    cur = con.cursor()
        
    # 1. Build the map of all available KOReader metadata
    metadata_map = _build_metadata_map(METADATA_DIR)
    
    final_book_list = []
    
    if not os.path.isdir(BOOK_DIR):
        # print(f"Error: BOOKS_DIR '{BOOK_DIR}' not found.")
        return []
    
    ## print(metadata_map)

    # 2. Walk through the BOOKS_DIR to find all actual books
    for root, dirs, files in os.walk(BOOK_DIR):

        for book_filename in files:
            file_ext = os.path.splitext(book_filename)[1].lower()
            if file_ext not in ALLOWED_EBOOK_EXTENSIONS:
                continue
                
            server_book_path = os.path.join(root, book_filename)
            book_data = {}

            identifier = book_filename.split('.')[0]

            
            # 3. Check if we have KOReader metadata for this book
            if book_filename in metadata_map:
                # print(book_filename, 'has a rich metatada file, parsing now')
                # --- CASE 1: Book has KOReader metadata (Richest) ---
                
                # Get the metadata entry
                metadata_entry = metadata_map.pop(book_filename)
                data = metadata_entry['parsed_data']
                
                """
                title = data.get('stats', {}).get('title') or \
                        data.get('doc_props', {}).get('title', 'Unknown Title')
                
                authors = data.get('stats', {}).get('authors') or \
                          data.get('doc_props', {}).get('authors', 'Unknown Author')

                """
                fallback_data = _get_fallback_metadata(server_book_path)
                title = fallback_data['title']
                authors = fallback_data['authors']

                
                summary = data.get('summary', {})

                status = summary.get('status', 'new')
                modified_date = summary.get('modified')
                rating = summary.get('rating', 0)
                if rating == ',': rating = 0

                progress_percent = data.get('percent_finished', 0) * 100
                page_count = data.get('doc_pages') or data.get('stats', {}).get('pages', 0)

                progress_page = progress_percent * 0.01 * page_count
                
                sdr_path = os.path.join(METADATA_DIR, metadata_entry['sdr_folder_name'])

                cover_img_path = os.path.join('cover-cache', f'{book_filename}.webp')                
                if status == 'reading':
                    cover_cache_filename = _get_and_cache_cover(
                        book_filename, server_book_path, sdr_path
                    )
                elif os.path.exists(cover_img_path):
                    os.remove(cover_img_path)
                    cover_cache_filename = False
                else:
                    cover_cache_filename = False



                response = []
                try:
                    res = cur.execute('SELECT * FROM books WHERE identifier=?', (identifier,))
                    response = res.fetchall()
                except Exception as e:
                    print(f'failed to execute query for book: {title}  err: {e}')
                # print('RES: ' + str(response))
                if response: # if we have a db entry for this book, send the data straight to the server
                    # print('db entry for file found! :)')
                    date_started = response[0][1]
                    date_finished = response[0][2]
                    if not date_finished and status == 'complete':
                        date_finished = add_finished_date_to_book(con, cur, identifier)

                    finished_override = response[0][4]

                    if finished_override:
                        status = 'complete'
                    

                else: # NO DB ENTRY
                    # print('no db entry file found')
                    if status == 'reading': # create a db entry for the newly started book, which includes a date started
                        # print('making new file now')
                        date_started = create_books_db_entry(con, cur, identifier) 
                        date_finished = ''
                    elif status == 'complete':
                        # print('book finished, creating file WITH finished date')
                        date_started = create_books_db_entry(con, cur, identifier)
                        date_finished = add_finished_date_to_book(con, cur, identifier)
                    else: # for a new book which has not been started, don't give any info
                        # print('no file found, not making new one')
                        date_started = ''
                        date_finished = ''


                book_data = {
                    'title': str(title).strip(),
                    'authors': str(authors).replace('\\', ','),
                    'status': status,
                    'modified_date': modified_date,
                    'progress_percent': round(progress_percent),
                    'progress_page': '{:,}'.format(round(progress_page)),
                    'page_count': '{:,}'.format(page_count),
                    'rating': rating,
                    'has_cover': cover_cache_filename,
                    'has_metadata': True,
                    'metadata_source': 'koreader',

                    'date_started': date_started,
                    'date_finished': date_finished
                }
                # print(rating)
            else:
                # print(book_filename, 'has no rich metatada file, parsing epub metadata now')
                # --- CASE 2/3: No KOReader metadata, try ebookmeta ---
                
                # This function returns a dict with title, authors,
                # has_metadata, and metadata_source
                fallback_data = _get_fallback_metadata(server_book_path)

                ## print(fallback_data)
                
                # Add the other default fields
                fallback_data.update({
                    'status': 'new',
                    'modified_date': None,
                    'progress_percent': 0,
                    'progress_page': 0,
                    'page_count': 0, # ebookmeta doesn't reliably get this
                    'rating': 0,
                    'cover_path': None,

                    'date_started': None,
                    'date_finished': None
                })
                book_data = fallback_data

            # Add the fields that are true for all cases
            # print(book_data['title'])
            book_data['doc_path'] = server_book_path
            book_data['filename'] = book_filename
            book_data['filename_formatted_slash'] = f'{book_filename.replace('.', '&&7&')}'
            # print(book_filename)
            final_book_list.append(book_data)

    # Optional: Add any "orphaned" metadata (books in metadata but not in BOOKS_DIR)
    # for book_filename, metadata_entry in metadata_map.items():
    #     # print(f"Found orphaned metadata for {book_filename}")
    return final_book_list

def create_books_db_entry(con, cur, id):
    now = datetime.now()
    res = cur.execute('INSERT INTO books (identifier, date_started, date_finished) VALUES (?, ?, ?)', (id, now.strftime('%Y-%m-%d'), ''))
    con.commit()
    print_update_db('Books', f'Book entry created (id: {id})')
    # print(res)
    return now.strftime('%-m/%-d/%-y')

def add_finished_date_to_book(con, cur, id):
    now = datetime.now()
    today = now.strftime('%Y-%m-%d')
    res = cur.execute('UPDATE books SET date_finished = ? WHERE identifier = ?', (today, id))
    con.commit()
    print_update_db('Books', f'Finished date added to book (id: {id})')
    # print(res)
    return now.strftime('%-m/%-d/%-y')

@app.route('/reading/edit/delete/<book_filename>', methods=['POST'])
def delete_book(book_filename):
    if is_logged_in():
        # print('deleting book: ' + book_filename)
        print_info('Deleting book', f'filename={book_filename}')

        book_path = os.path.join(BOOK_DIR, book_filename)
        metadata_path = os.path.join(METADATA_DIR, book_filename.split('.')[0] + '.sdr')

        # print(f'book path: {book_path}')
        # print('metadata path: ' + metadata_path)

        try:
            if os.path.exists(book_path):
                os.remove(book_path)
                print_file_deleted(book_filename, 'eBook File')
            else:
                print_warning('No eBook file to delete', f'path={book_path}')
        except Exception as e:
            print_error('Failed to delete eBook file', str(e), f'path={book_path}')

        try:
            if os.path.exists(book_path):
                rmtree(metadata_path)
                print_file_deleted(f'{book_filename}.sdr', 'eBook Metadata')
            else:
                print_warning('No eBook metadata dir to delete', f'path={metadata_path}')
        except NotADirectoryError:
            pass
        except Exception as e:
            print_error('Failed to delete eBook metadata', str(e), f'path={metadata_path}')

        con = sqlite3.connect('book-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM books WHERE identification=?', (book_filename.split('.')[0],))
            con.commit()
            print_update_db('Books', f'Book entry deleted - {book_filename}')
        except Exception as e:
            print_error('Failed to delete book database entry', str(e), f'filename={book_filename}')

        return redirect('/reading/edit')

    else:
        print_unauth('Delete book')
        return redirect('/login?redirect-path=/reading/edit')

@app.route('/reading/edit/checkup', methods=['GET'])
def daily_checkup():
    if request.headers.get('X-API-Key') != API_KEY and not is_logged_in():
        # print('bad api key/not logged in')
        return jsonify({"error": "Unauthorized (frick off)"}), 401

    if get_all_book_data():
        return jsonify({'message': 'yea i think it worked :)'}), 200
    else:
        return jsonify({'error': 'Get all book data failed to run, idk lol'}), 500
#endregion

#region backups

# Helper function to ensure consistent DB access
def get_db_connection():
    con = sqlite3.connect('databases/backup-history.db')
    con.row_factory = sqlite3.Row  # Allows accessing columns by name
    return con

def clean_backups():
    """
    Syncs the database with the filesystem. 
    Removes DB entries if folder is missing, removes folders if DB entry is missing.
    """
    # 1. Connect, read data, and close immediately
    con = get_db_connection()
    cur = con.cursor()
    
    res = cur.execute('SELECT * FROM backups')
    raw_backups = res.fetchall()
    
    # We must collect IDs to delete and commit/close BEFORE deleting folders
    ids_to_delete = []
    timestamps_in_db = []

    for raw_backup in raw_backups:
        timestamp = raw_backup['timestamp'] # accessing by name thanks to row_factory
        timestamps_in_db.append(timestamp)
        
        backup_folder_path = os.path.join(BACKUPS_DIR, timestamp)
        
        if timestamp and not os.path.exists(backup_folder_path):
            ids_to_delete.append(raw_backup['id'])

    # Perform DB cleanups
    for _id in ids_to_delete:
        cur.execute('DELETE FROM backups WHERE id=?', (_id,))
    
    con.commit()
    con.close() # <--- CLOSE CONNECTION HERE

    # 2. Perform File System cleanups (Safe now that DB is closed)
    if os.path.exists(BACKUPS_DIR):
        for backup_dir_timestamp in os.listdir(BACKUPS_DIR):
            # Skip hidden files or non-folders if necessary
            if not os.path.isdir(os.path.join(BACKUPS_DIR, backup_dir_timestamp)):
                continue
                
            if backup_dir_timestamp not in timestamps_in_db:
                try:
                    shutil.rmtree(os.path.join(BACKUPS_DIR, backup_dir_timestamp))
                except Exception as e:
                    print(f"Error cleaning up folder {backup_dir_timestamp}: {e}")

def create_backup(backup_location=BACKUPS_DIR, dir_to_backup=None, save_to_db=True, notes='', return_status=False):
    """
    Creates a backup. Handles its own DB connection to prevent locks.
    """
    # Ensure environment is clean
    clean_backups()

    backup_size = 0
    timestamp = datetime.now().strftime('%Y-%m-%d %H-%M-%S')
    backup_path = os.path.join(backup_location, timestamp)
    
    # --- STEP 1: COPY FILES (No DB Connection Open) ---
    # We do this FIRST so if it takes 10 minutes, the DB isn't locked.
    for path in BACKED_UP_DIRS:
        if dir_to_backup:
            # If backing up a specific dir (like temp-backup), source is there
            current_path = os.path.join(dir_to_backup, path)
        else:
            # Otherwise source is the live directory
            current_path = path

        # Calculate size
        if os.path.exists(current_path):
            folder_size = get_folder_size(current_path)
            backup_size += folder_size

            new_path = os.path.join(backup_path, path) # e.g. backups/TIMESTAMP/static
            
            try:
                # Copy the tree
                shutil.copytree(current_path, new_path)
            except Exception as e:
                print_error('Failed to copy backup directory', str(e), f'source={current_path}')
                if return_status:
                    return False
        else:
             print_warning('Backup source path does not exist', f'path={current_path}')

    # --- STEP 2: SAVE TO DATABASE (Open, Write, Close) ---
    if save_to_db:
        con = get_db_connection()
        cur = con.cursor()
        try:
            cur.execute('INSERT INTO backups (timestamp, backup_size, notes) VALUES (?, ?, ?)', 
                        (timestamp, backup_size, notes))
            con.commit()
            print_update_db('Backups', f'Backup entry created - {format_bytes(backup_size)}')
        except sqlite3.Error as e:
            print_error('Database error during backup creation', str(e))
            if return_status:
                return False
        finally:
            con.close()

    print_backup(f'BACKUP CREATED', f'[{backup_path}] [{format_bytes(backup_size)}]')
    if return_status:
        return True
    else:
        return backup_path, timestamp

@app.route('/backups', methods=['GET'])
def serve_backups_page():
    if is_logged_in():
        clean_backups() # Handles its own connection

        # Clear temp folder if it exists
        if os.path.exists('temp-backup'):
            try:
                shutil.rmtree('temp-backup')
            except Exception as e:
                print(f'error deleting temp-backup: {e}')

        # Fetch data for display
        con = get_db_connection()
        cur = con.cursor()
        res = cur.execute('SELECT * FROM backups ORDER BY id DESC')
        raw_backups = res.fetchall()
        con.close() # Close immediately after fetching

        total_size = 0

        backups = []
        for raw_backup in raw_backups:
            print(raw_backup['backup_size'])
            total_size += int(raw_backup['backup_size'])
            print(total_size)
            backup = {
                'id': raw_backup['id'], # Using name access
                'timestamp': datetime.strptime(raw_backup['timestamp'], '%Y-%m-%d %H-%M-%S').strftime('%m/%d/%y %I:%M:%S %p'),
                'backup_size': format_bytes(raw_backup['backup_size']),
                'notes': raw_backup['notes']
            }
            backups.append(backup)

        return render_template(os.path.join('admin', 'edit-backups.html'), backups=backups, title='Edit Backups', total=format_bytes(total_size, 1))
    else:
        print_unauth('Access edit backups')
        return redirect('/login?redirect-path=/backups')
    
@app.route('/backups/new', methods=['POST'])
def new_backup():
    if is_logged_in():
        # create_backup now handles all DB logic safely internally
        create_backup() 
        return redirect('/backups')
    else:
        print_unauth('New backup')
        return redirect('/login?redirect-path=/backups')

@app.route('/backups/new/weekly', methods=['GET'])
def new_weekly_backup():
    if is_logged_in() or request.headers.get('X-API-Key') == API_KEY:
        # create_backup now handles all DB logic safely internally
        if create_backup(notes='Weekly save', return_status=True):
            return 'ok'
        else:
            return 'backup creation failed D:'
    else:
        print_unauth('New backup')
        return 'nope'

@app.route('/backups/<id>/delete', methods=['POST'])
def delete_backup(id):
    if is_logged_in():
        # 1. Get info (Connect -> Close)
        con = get_db_connection()
        cur = con.cursor()
        res = cur.execute('SELECT timestamp FROM backups WHERE id=?', (id,))
        row = res.fetchone()
        con.close() 

        if row:
            timestamp = row['timestamp']
            backup_path = os.path.join(BACKUPS_DIR, timestamp)

            # 2. Delete Files (No DB connection)
            try:
                shutil.rmtree(backup_path)
            except Exception as e:
                print(f'error when deleting backup: {e}')

            # 3. Delete DB Entry (Connect -> Close)
            con = get_db_connection()
            cur = con.cursor()
            cur.execute('DELETE FROM backups WHERE id=?', (id,))
            con.commit()
            con.close()
            
            print(f'{Fore.LIGHTCYAN_EX}BACKUP DELETED{Fore.RESET} - [{backup_path}]{Fore.RESET}')

        return redirect('/backups')
    else:
        print_unauth('Delete backups')
        return redirect('/login?redirect-path=/backups')

@app.route('/backups/<id>/restore', methods=['POST'])
def restore_to_backup(id):
    if is_logged_in():
        # --- 1. Get Target Backup Info ---
        con = get_db_connection()
        cur = con.cursor()
        res = cur.execute('SELECT timestamp FROM backups WHERE id=?', (id,))
        row = res.fetchone()
        con.close()

        if not row:
            print("Error: Backup ID not found.")
            return redirect('/backups')

        target_timestamp = row['timestamp']
        restore_source_path = os.path.join(BACKUPS_DIR, target_timestamp)

        # --- 2. Create "Pre-Restore" Snapshot ---
        # We copy LIVE files -> temp-backup
        temp_backup_dir = 'temp-backup'
        if os.path.exists(temp_backup_dir):
            shutil.rmtree(temp_backup_dir) 
            
        temp_backup_path_timestamp, _ = create_backup(backup_location=temp_backup_dir, save_to_db=False, return_status=False) # type: ignore
        
        # --- 3. SAFETY: Preserve the Current Backup History ---
        # We must save the current DB because restoring 'databases/' will overwrite it 
        # with an old version that doesn't know about recent backups.
        db_file_path = 'databases/backup-history.db'
        preserved_db_path = 'temp-backup-history.db.save'
        shutil.copy2(db_file_path, preserved_db_path)

        # --- 4. Restore Files (NO DB CONNECTION ACTIVE) ---
        for path in BACKED_UP_DIRS:
            source_path = os.path.join(restore_source_path, path)
            destination_path = path 

            if os.path.exists(source_path):
                # Delete existing live folder
                if os.path.exists(destination_path):
                    try:
                        shutil.rmtree(destination_path)
                    except Exception as e:
                        print(f"Skipping {destination_path} due to delete error: {e}")
                        continue
                
                # Copy backup -> live
                try:
                    shutil.copytree(source_path, destination_path)
                except Exception as e:
                    print(f"Restore failed for {path}: {e}")
            else:
                print(f"Warning: Backup {restore_source_path} missing folder {path}")

        # --- 5. SAFETY: Restore the Preserved History ---
        # Now that the restore (overwrite) is done, we put the "smart" DB back.
        # This overwrites the old DB that just came from the backup.
        shutil.move(preserved_db_path, db_file_path)

        # --- 6. Archive Snapshot & APPEND Note to Log ---
        day_formatted = datetime.now().strftime('%Y-%m-%d')
        
        # Archive the pre-restore snapshot
        create_backup(
            dir_to_backup=temp_backup_path_timestamp, 
            notes=f'Pre-restore on {day_formatted}',
            save_to_db=True
        )

        # Update the note on the backup we just restored FROM (Append, don't overwrite)
        con = get_db_connection()
        cur = con.cursor()
        
        # Fetch the current note first
        cur.execute('SELECT notes FROM backups WHERE timestamp = ?', (target_timestamp,))
        note_row = cur.fetchone()
        current_note = note_row['notes'] if note_row and note_row['notes'] else ""
        
        new_note_part = f"Restored on {day_formatted}"
        
        if new_note_part not in current_note:
            if current_note:
                final_note = f"{current_note} | {new_note_part}"
            else:
                final_note = new_note_part
                
            cur.execute('UPDATE backups SET notes = ? WHERE timestamp = ?', 
                        (final_note, target_timestamp))
            con.commit()
            
        con.close()

        # Clean up temp files
        if os.path.exists(temp_backup_dir):
            try:
                shutil.rmtree(temp_backup_dir)
            except Exception as e:
                print(f'error deleting temp-backup: {e}')

        print(f'{Fore.LIGHTCYAN_EX}BACKUP RESTORED{Fore.RESET} - [{restore_source_path}]{Fore.RESET}')

        remake_all_project_html_files()

        return redirect('/backups')
    else:
        print_unauth('Restore to backup')
        return redirect('/login?redirect-path=/backups')
#endregion

#region login
@app.route('/logout', methods=['GET'])
def logout():
    req = request
    redirect_path = req.args.get('redirect-path')
    redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
    if 'username' in session:
        print_info('User logged out', f'redirect_path={redirect_path}')
        session.clear()
    return redirect(redirect_path)   

@app.route('/login', methods=['GET', 'POST'])
def login():
    req = request
    if req.method == 'GET':
        # print(f'Login GET request')
        redirect_path = req.args.get('redirect-path')
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            print_info('User already logged in', f'redirecting to {redirect_path}')
            return redirect(redirect_path)
        print_info('Login page accessed', f'from {request.remote_addr}')
        return render_template(os.path.join('admin', 'login.html'), title='Login', redirect_source=redirect_path)
    else:
        # print(f'Login POST request!!')
        form_dict = req.form.to_dict()
        # print(form_dict)
        redirect_path = form_dict['redirect-path']
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        # print(f'  Redirect Path: {redirect_path}')
        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            print_info('User already logged in during POST', f'redirecting to {redirect_path}')
            return redirect(redirect_path)
        
        username = form_dict['username-but-its-quirky'].encode('utf-8')
        password = form_dict['password-but-its-quirky'].encode('utf-8')

        try:
            cred_username = sha512(username).hexdigest()
            cred_password = sha512(password).hexdigest()
            if login_info[cred_username] == cred_password:
                print_info('User login successful', f'redirecting to {redirect_path}')
            else:
                raise KeyError
        except KeyError:
            # print(f'Credentials incorrect! Sending back to login page')
            print_warning('Failed login attempt', f'credentials incorrect from {request.remote_addr}')
            if redirect_path:
                return redirect(f'/login?redirect-path={redirect_path}')
            else:
                return redirect(f'/login')

        session.permanent = True
        session['username'] = username
        # print(f'Logged in, cookie created and sending user to [{redirect_path}]')
        return redirect(redirect_path)
#endregion

#region static
@app.route('/archive-data/flight-data/<path:filename>', methods=['GET'])
def serve_archive_file(filename):
    directory = os.path.join(app.root_path, 'archive-data', 'flight-data')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    # send as attachment so browsers download the CSV by default
    return send_from_directory(directory, filename, as_attachment=True)

@app.route('/archive-data/flight-images/<path:filename>', methods=['GET'])
def serve_archive_image(filename):
    directory = os.path.join(app.root_path, 'archive-data', 'flight-images')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    # serve image inline
    return send_from_directory(directory, filename)

@app.route('/book-cover/<path:filename>', methods=['GET'])
def serve_cover_image(filename):
    directory = os.path.join(app.root_path, 'cover-cache')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return abort(404)
    # serve image inline
    return send_from_directory(directory, filename)

@app.route('/get-login-status', methods=['GET'])
def send_login_status():

        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            login_status = True
        else:
            login_status = False
        
        jsonResp = {'login-status': login_status}
        # print(jsonResp)
        return jsonify(jsonResp)

@app.route('/projects/<dir_name>/thumbnail', methods=['GET'])
def serve_thubmnail_image(dir_name):
    """
    Searches the specified directory for any file named 'thumbnail' followed 
    by a common image extension, and serves the first one found.
    """
    # Construct the full absolute path to the target directory.
    # app.root_path points to the directory where this script resides.

    # print('Looking for thumbnail in ' + dir_name)
    directory = os.path.join(app.root_path, 'projects', dir_name)

    fallback_path = os.path.join(app.root_path, 'project-fallback-images', f'{dir_name}.webp')
    print(fallback_path)
    print(os.path.exists(fallback_path))
    # 1. Check if the directory exists
    if not os.path.isdir(directory):
        # print(f"Directory not found: {directory}, sending error image")
        if os.path.exists(fallback_path):

            return send_file(path_or_file=fallback_path)
        return serve_error_image()

    path = os.path.join(directory, 'thumbnail.webp')

    # print(path)

    # 3. Serve the file using the original directory and the discovered filename.
    if os.path.exists(path):
        return send_file(path_or_file=path)
    else:
        # If the loop completes without finding a matching file.
        # print(f"No thumbnail image found in: {directory}, sending error image.")
        if os.path.exists(fallback_path):
            return send_file(path_or_file=fallback_path)
        return serve_error_image()

@app.route('/projects/edit/<dir_name>/download', methods=['GET'])
def serve_project_zip(dir_name):
    if is_logged_in():
        directory = os.path.join('projects', dir_name)
        filename = 'project.zip'
        if not os.path.exists(directory):
            return abort(404)
        if not os.path.exists(os.path.join(directory, filename)):
            # print('ZIP does NOT exist, making one now.')
            try:
                make_archive(os.path.join(directory, 'project'), 'zip', directory)
                # print('Made archive file!')
            except Exception as e:
                print(f'Could not make archive file: {e}')
        if os.path.exists(os.path.join(directory, filename)):
            # print('ZIP now exists, sending file...')
            return send_from_directory(directory, filename, as_attachment=True)
        else:
            return abort(500)
    else:
        print_unauth('Download project zip')
        return redirect('/login?redirect-path=projects/edit')

@app.route('/projects/<dir_name>/img/<img_name>', methods=['GET'])
def serve_project_image(dir_name, img_name):
    img_name_webp = img_name.split('.')[0] + '.webp'
    directory = os.path.join(app.root_path, 'projects', dir_name, 'img')
    file_path = os.path.join(directory, img_name_webp)
    if not os.path.exists(file_path):
        return serve_error_image()
    # serve image inline
    return send_from_directory(directory, img_name_webp)

@app.route('/review-images/review_<review_id>', methods=['GET'])
def serve_review_image(review_id):
    """
    Searches the specified directory for any file named 'thumbnail' followed 
    by a common image extension, and serves the first one found.
    """
    # Construct the full absolute path to the target directory.
    # app.root_path points to the directory where this script resides.

    # print('Looking for image: ' + review_id)
    directory = os.path.join(app.root_path, 'review-images')

    # 1. Check if the directory exists
    if not os.path.isdir(directory):
        # print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = None

    # 2. Iterate through recognized image extensions to find a match.
    for ext in ALLOWED_IMG_EXTENSIONS:
        # Create a search pattern: e.g., '/path/to/project/thumbnail.jpg'
        search_pattern = os.path.join(directory, f'review_{review_id}{ext}')

        # glob.glob performs the search and returns a list of matching file paths.
        matches = glob.glob(search_pattern)

        # print('Searching for: ' + search_pattern)

        if matches:
            # We found a file (e.g., matches[0] is the full path).
            # We need os.path.basename to extract just the filename
            # (e.g., 'thumbnail.jpg') for send_from_directory.
            found_filename = os.path.basename(matches[0])
            # print(os.path.basename(matches[0]))
            break  # Stop searching after finding the first match

    # 3. Serve the file using the original directory and the discovered filename.
    if found_filename:
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        # print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()

@app.route('/other-images/<image_name>', methods=['GET'])
def serve_other_image(image_name):
    """
    Searches the specified directory for any file named 'thumbnail' followed 
    by a common image extension, and serves the first one found.
    """
    # Construct the full absolute path to the target directory.
    # app.root_path points to the directory where this script resides.

    # print('Looking for image: ' + review_id)
    directory = os.path.join(app.root_path, 'other-images')

    # 1. Check if the directory exists
    if not os.path.isdir(directory):
        # print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = None

    # 2. Iterate through recognized image extensions to find a match.
    for ext in ALLOWED_IMG_EXTENSIONS:
        # Create a search pattern: e.g., '/path/to/project/thumbnail.jpg'
        search_pattern = os.path.join(directory, f'{image_name}{ext}')

        # glob.glob performs the search and returns a list of matching file paths.
        matches = glob.glob(search_pattern)

        # print('Searching for: ' + search_pattern)

        if matches:
            # We found a file (e.g., matches[0] is the full path).
            # We need os.path.basename to extract just the filename
            # (e.g., 'thumbnail.jpg') for send_from_directory.
            found_filename = os.path.basename(matches[0])
            # print(os.path.basename(matches[0]))
            break  # Stop searching after finding the first match

    # 3. Serve the file using the original directory and the discovered filename.
    if found_filename:
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        # print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()
    

@app.route('/photography/raw-image/<image_id>')
def serve_photography_image(image_id):
    directory = IMAGE_DIR
    if not os.path.isdir(directory):
        # print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = f'{image_id}.webp'

    # 3. Serve the file using the original directory and the discovered filename.
    if os.path.exists(os.path.join(directory, found_filename)):
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        # print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()


@app.route('/photography/raw-image/<image_id>/full-qual')
def serve_photography_image_full_qual(image_id):
    directory = IMAGE_DIR
    if not os.path.isdir(directory):
        # print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = f'{image_id}_high-res.webp'

    # Serve the file using the original directory and the discovered filename.
    if os.path.exists(os.path.join(directory, found_filename)):
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        # print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()

@app.route('/teapot', methods=['GET'])
def im_a_teapot():
    message = f"{Fore.LIGHTMAGENTA_EX}I'M A TEAPOT{Fore.RESET}"
    print(message)
    current_app.logger.info(message)
    return abort(418)

@app.route('/legal', methods=['GET'])
def legal():
    message = f"{Fore.LIGHTMAGENTA_EX}LEGAL REASONS{Fore.RESET}"
    print(message)
    current_app.logger.info(message)
    return abort(451)

@app.route('/reading/edit/download/<filename>', methods=['GET'])
def download_book(filename):
    if is_logged_in():
        path = os.path.join(BOOK_DIR, str(filename).replace('&&7&', '.'))
        print(path)
        if os.path.exists(path):
            return send_file(path)
        else:
            return abort(404)
    else:
        return abort(403)

@app.route('/fonts/<filename>', methods=['GET'])
def serve_font(filename):
    path = os.path.join('stars', 'fonts', filename)
    print(path)
    if os.path.exists(path):
        return send_file(path)
    else:
        return abort(404)

@app.route('/gradient')
def serve_grad_page():
    return render_template('gradient.html')


@app.route('/page')
def serve_page_page():
    return render_template('page.html', title='The Page Page')
#endregion

#region BRC
@app.route('/mrr')
def serve_mrr_main__():
    return render_template(os.path.join('mrr', 'index.html'))


#endregion

@app.route('/ping')
def pong():
    if request.headers.get('X-API-Key') != API_KEY and not is_logged_in():
        print_unauth('Ping endpoint access')
        return abort(404)
    else:
        message = f'{Fore.LIGHTMAGENTA_EX}RECEIVED PING{Fore.RESET} - [{request.remote_addr}]{Fore.RESET}'
        print(message)
        current_app.logger.info(message)
        return('pong')

@app.route('/deploy_webhook', methods=['POST'])
def deploy_webhook():
    # 1. Get the payload and signature from the request
    signature = request.headers.get('X-Hub-Signature-256')
    payload = request.data

    # 2. Check if the signature header is missing
    if not signature:
        abort(401) # Unauthorized

    # 3. Calculate the local hash using the stored secret key and the received payload
    # The signature format is 'sha256=<hash>'
    signature_parts = signature.split('=')
    if len(signature_parts) != 2 or signature_parts[0] != 'sha256':
        abort(401) # Invalid format

    # Calculate the HMAC hash of the payload
    local_hash = hmac.new(
        GITHUB_SECRET,
        payload,
        sha256
    ).hexdigest()

    # 4. Compare the hashes 
    # Use hmac.compare_digest() to prevent timing attacks
    if hmac.compare_digest(local_hash, signature_parts[1]):
        # print("Webhook signature verified. Deploying...")
        # Run the deployment script asynchronously
        os.system("/home/cam/website/deploy.sh &")
        message = f'{Fore.GREEN}WEBHOOK VERIFIED - RESTARTING SITE{Fore.RESET}'
        print(message)
        current_app.logger.info(message)
        return 'Deployment initiated.', 200
    else:
        # print("Webhook signature failed verification.")
        print_error('Webhook signature verification failed', 'Invalid HMAC signature')
        abort(403) # Forbidden

@app.route('/refresh-site') 
def refresh_site():
    if is_logged_in():
        # Convert other-images to WebP format
        other_images_dir = os.path.join(app.root_path, 'other-images')
        if os.path.isdir(other_images_dir):
            for filename in os.listdir(other_images_dir):
                file_path = os.path.join(other_images_dir, filename)
                if os.path.isfile(file_path):
                    ext = get_file_extension(filename)
                    if ext in ALLOWED_IMG_EXTENSIONS and ext != '.webp':
                        try:
                            optimize_and_save_image(file_path, file_path, max_size=(2000, 2000))
                            # Delete original if it's not already a WebP
                            if ext != '.webp':
                                os.remove(file_path)
                            print_file_saved('Other Image (WebP Conversion)', filename)
                        except Exception as e:
                            print_error('Failed to convert other-image to WebP', str(e), filename)
        print_info('Site refresh triggered by user')
        os.system("/home/cam/website/deploy.sh &")
        message = f'{Fore.GREEN}MANUAL RESTART INITIATED{Fore.RESET}'
        print(message)
        current_app.logger.info(message)
        return redirect('/')
    else:
        print_unauth('Refresh site')
        return redirect('/login?redirect-path=/')

@app.route('/.well-known/discord')
def discord_connect():
    return 'dh=75fc45a80dba4463503918f2e7c3ad274c476042'

@app.route('/resume')
def serve_resume_pdf():
    return send_file('static/Resume.pdf') 

@app.errorhandler(HTTPException)
def handle_exception(e):
    error_code = e.code if hasattr(e, 'code') else 500
    error_description = e.description if hasattr(e, 'description') else str(e)
    print_error(f'HTTP Exception - Error {error_code}', error_description)
    current_app.logger.error(f'HTTP {error_code}: {error_description}')
    return render_template('error.html', code=error_code, desc=error_description, title=f'Error {error_code}'), error_code

# test for deployment