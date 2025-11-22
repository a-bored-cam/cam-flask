from flask import Flask, request, session, render_template, redirect, jsonify, flash, url_for, abort, send_from_directory
from flask.typing import ResponseReturnValue
from typing import Any
import sqlite3
import requests
import urllib.parse
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename
from datetime import datetime
import os
from hashlib import sha512
import json
import glob
from titlecase import titlecase
from random import randrange
from markdown import markdown
from shutil import rmtree, make_archive, copyfile


login_info = {
                'd81d9885a9e237bf0a1ffe5d67af9bd8a1a359352773edfe4f06b64408420bacea976d22132497ac27654378b0c777dd89748d187ecd0603cfa0efb9fc77922d': '95dafae2ad64548970631e6a1f1e29d0455d9ecc96ad546c78c0615d2dda60e3a6b1fc3a88896ba1b5dddaed9396a24cdb53cd3acb9bea491057092ce86ab9bb',
                'd74a089e245dda6fe36d1d0d0821f4d1190465acfbcf932475fbd6bf222d9f1c2cb6852c56cb852df960ac598b69c1d7c35d0d4c2757db74b3e60cef17e00d5f': 'b29d6e68e133b28244c8e7bb9a541d01eefe97993be55df0b9d2db646e6dca2a4e50bbd8ec372cd6e70c62f8808598c409f10a2bcda571e002de01b8f848106b'
             }

ALLOWED_IMG_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.svg'}
ALLOWED_MD_EXTENSIONS = {'.md'}

BOOK_DIR = '/Users/cam/Books'

app = Flask(__name__)


# --- Directory Configuration ---
basedir = os.path.abspath(os.path.dirname(__file__))

# --- Flask-MDEditor Configuration ---
# This is the key for automatic image uploads
app.secret_key = b'J6tq dG4=~MH}{[jfh*&^(?<[,/.aksojIA>?<SDzp>I ,rE.?8 jiF-'
API_KEY = 'sk-hln#@RginXYEQ$QP3D}Qe0lY$@tOgoexz*SW5c4tqjlOG^/ZENRLMunJy'

#region helpers
def md_to_html(project_path, project_name):
    try:
        with open(os.path.join(project_path, 'project.md'), "r", encoding="utf-8") as input_file:
            text = input_file.read()

        replaced = text.replace('img/', f'/projects/{project_name}/img/')
        html = markdown(replaced)
        print(project_path)
        print(os.path.join('templates', 'projects', f'{project_name}.html'))
        output_dir = os.path.join('templates', 'projects')
        try:
            os.makedirs(output_dir, exist_ok=True)
        except Exception as e:
            print(f'Could not create output directory: {e}')
            return False
        output_path = os.path.join(output_dir, f'{project_name}.html')
        # Use "w" to write/overwrite the file; "x" would fail if the file already exists
        with open(output_path, "w", encoding="utf-8") as output_file:
            print(f'Opened {output_path}')
            chars_written = output_file.write(html)
            return bool(replaced and chars_written)
                
    except Exception as e:
        print('Error converting:  ' + str(e))
        return False  

def serve_error_image():
    image_filename = f'error_{randrange(1, 8)}.jpg'
    dir = os.path.join(app.root_path, 'error-images')

    return send_from_directory(dir, image_filename)

def is_logged_in():
    if 'username' in session and sha512(session['username']).hexdigest() in login_info:
        return True
    else:
        return False

def get_file_extension(filename):
    return os.path.splitext(filename)[1].lower()

def get_img_file(launch_id):
    #print('trying to get image file, funct called!')
    ALLOWED_PATTERNS = ['.jpg', '.jpeg', '.png']
    img_location = None # Initialize img_location to None
    img_filename = None # Initialize img_filename to None

    # 1. Define the base path and relative directory
    img_rel_dir = os.path.join('archive-data', 'flight-images')
    img_base_dir = os.path.join(app.root_path, img_rel_dir)

    # 2. Iterate through allowed extensions to search for a matching file
    for ext in ALLOWED_PATTERNS:
        # Construct the search pattern: e.g., 'path/to/archive-data/flight-images/launch_123.jpg'
        search_pattern = os.path.join(img_base_dir, f'launch_{launch_id}{ext}')
        #print(f'looking for image w/ id: {launch_id}.   path: {search_pattern}')
        
        # glob.glob returns a list of files matching the pattern.
        # Since we expect at most one match for this specific ID/extension combination,
        # we just check if the list is not empty.
        found_files = glob.glob(search_pattern)

        if found_files:
            # We found a file. Use the first one (and only one, due to the pattern)
            img_full_path = found_files[0]
            
            # 3. Extract the actual filename from the full path
            img_filename = os.path.basename(img_full_path)
            #print(f'found img file: {img_filename}')

            # 4. Construct the public URL path
            # Note: We use the extracted img_filename here
            img_location = f'/archive-data/flight-images/{img_filename}'

            return(img_location)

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
#endregion

#region public
@app.route('/', methods=['GET'])
def serve_index():
    return render_template('index.html', title='Home', show_gradient=True)

@app.route('/launches', methods=['GET'])
def serve_launches():
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()

    launch_id = request.args.get('launch-id')

    print('LAUNCH ID: ', launch_id)

    if not launch_id:
        res = cur.execute('SELECT * FROM launches')

        raw_launches = res.fetchall()

        launches = []
        for raw_launch in raw_launches:
            print('RAW LAUNCH: ', raw_launch)
            res = cur.execute('SELECT flight_id FROM flights WHERE launch_id=?', (raw_launch[0],))

            raw_flights = res.fetchall()

            num_flights = len(raw_flights)

            print('NUM FLIGHTS: ', num_flights)

            try:
                date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
            except Exception:
                date = datetime(0, 1, 1)

            launch_link = f'/launches?launch-id={raw_launch[0]}'

            launches.append({
                'launch_id': raw_launch[0],
                'launch_link': launch_link,
                'date_obj': date,
                'date': date.strftime('%a, %b %d, %Y'),
                'location': raw_launch[1],
                'num_flights': num_flights
            })

        launches.sort(key=lambda x: x['date_obj'], reverse=True)

        for launch in launches:
            del launch['date_obj']

        return render_template('launches.html', title='Launch Archive', launches=launches)
    

    else:
        is_not_unsorted = int(launch_id) != 0

        print(f'IS UNSORTED: {not is_not_unsorted}')
        print(f'LAUNCH ID: {launch_id}')

        res = cur.execute('SELECT * FROM launches WHERE launch_id=?', (launch_id,))
        
        raw_launch = res.fetchall()[0]

        try:
            date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
        except Exception:
                date = datetime(0, 1, 1)

        launch = {
            'date': date.strftime('%a, %b %d, %Y'),
            'location': raw_launch[1],
        }

        img_location = get_img_file(launch_id)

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
            print(f'ALL LAUNCH IDs: {all_launch_ids}')
            raw_flights = []
            for raw_flight in raw_all_flights:
                print(raw_flight[1])
                if raw_flight[1] not in all_launch_ids or raw_flight[1] == 0:
                    raw_flights.append(raw_flight)
            print(raw_flights)


        if not raw_flights:
            return render_template('flights.html', title='Launch Archive', launch=launch, img_location=img_location, is_not_unsorted=is_not_unsorted) 
        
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

        return render_template('flights.html', title='Launch Archive', launch=launch, flights=flights, img_location=img_location, is_not_unsorted=is_not_unsorted)

@app.route('/projects', methods=['GET'])
def serve_projects():
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()


    res = cur.execute('SELECT * FROM projects WHERE NOT display_order = 0 ORDER BY display_order DESC')

    raw_projects = res.fetchall()

    projects = []
    for raw_project in raw_projects:
        print('RAW PROJECT: ', raw_project)
        


        projects.append({
            'project_id': raw_project[0],
            'view_link': f'/projects/{raw_project[2]}',
            'project_name': raw_project[3],
            'dir_name': raw_project[2],
            'project_desc': raw_project[4]
        })


    return render_template('projects.html', title='Projects', projects=projects)

@app.route('/projects/<dir_name>', methods=['GET'])
def serve_project(dir_name):
    print(dir_name)
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()

    res = cur.execute('SELECT project_name FROM projects WHERE dir_name=?', (dir_name,))

    project_name = res.fetchall()[0][0]
    print(project_name)
    return render_template('project.html', dir_name=dir_name, title=project_name)

@app.route('/reviews', methods=['GET'])
def serve_reviews():
    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()


    res = cur.execute('SELECT * FROM reviews WHERE NOT display_order = 0 ORDER BY display_order DESC')

    raw_review = res.fetchall()

    reviews = []
    for raw_review in raw_review:
        print('RAW REVIEW: ', raw_review)
        


        reviews.append({
            'review_id': raw_review[0],
            'content_title': raw_review[2],
            'content_desc': raw_review[3],
            'review_text': raw_review[4]
        })
    return render_template('reviews.html', title='Reviews', reviews=reviews)
#endregion

#region launches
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
            #print('RAW LAUNCH: ', raw_launch)

            try:
                date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
            except Exception as e:
                date = datetime(0, 1, 1)

            img_path = get_img_file(raw_launch[0])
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
                'launch_key': f'key_{raw_launch[0]}',
                'has_or_needs_img': has_or_needs_img,
                'img_file_label': img_file_label
            })

            #print(f'\n\nLAUNCH:  {launches_metadata[-1]}')
            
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

                #print(f'FLIGHT WITH FILENAME: [{data_filename}]')
                #print(f'HAS CSV:  [{has_csv}]')
                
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

                #print(f'\nFLIGHT:  {flights[-1]}')
            
            flights_by_launch[f'key_{raw_launch[0]}'] = flights



        launches_metadata.sort(key=lambda x: x['date_obj'], reverse=True)

        flights_by_launch_sorted = flights_by_launch

        #print(datetime.now().strftime('%Y-%m-%d'))


        return render_template('edit-flights.html', title='Edit Launches', launches_metadata=launches_metadata, flights_by_launch=flights_by_launch_sorted, today=datetime.now().strftime('%Y-%m-%d'), now=datetime.now().strftime('%H:%M'))
    return redirect(f'/login?redirect-path={request.path}')


@app.route('/launches/edit/update/<edit_data>', methods=['POST'])
def update_launch_data(edit_data):
    if is_logged_in():
        info = str(edit_data).split('-')


        mode = info[0]
        flight_id = info[1]
        column_name = info[2]
        print(info)

        if mode == 'f' and column_name == 'flight_data':
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            print(file.filename)

            # 3. Save the file
            if file:
                # Use secure_filename to prevent directory traversal attacks
                filename = secure_filename(f'flight_{flight_id}.csv')
                save_path = os.path.join('archive-data', 'flight-data', filename)
                
                try:
                    file.save(save_path)
                    print(f"File saved to: {save_path}")
                    # Send a success response
                    return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
                except Exception as e:
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

        elif mode == 'l' and column_name == 'img':
            print('New image file!')
            if 'file' not in request.files:
                return jsonify({"error": "No file part in request"}), 400
            
            file = request.files['file']

            # 2. Check if a file was actually selected
            if file.filename == '' or file.filename == None:
                return jsonify({"error": "No file selected"}), 400
            
            print(file.filename)

            # 3. Save the file
            if file:
                # Use secure_filename to prevent directory traversal attacks
                file_extension = file.filename.split('.')[-1]
                filename = secure_filename(f'launch_{flight_id}.{file_extension}')
                save_path = os.path.join('archive-data', 'flight-images', filename)
                
                try:
                    file.save(save_path)
                    print(f"File saved to: {save_path}")
                    # Send a success response
                    return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
                except Exception as e:
                    return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

        print(mode, flight_id, column_name)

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
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_id', 'time', 'rocket_name', 'motor', 'apogee', 'notes'}
            if column_name not in allowed_cols:
                print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE flights SET {column_name} = ? WHERE flight_id = ?', (new_value, flight_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with flight_id={flight_id} found to update')
                    return jsonify({"error": "Flight ID not found"}), 404
                return jsonify({"message": f"Column '{column_name}' uploaded successfully!"}), 200
            except Exception as e:
                print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()

        elif mode == 'l':
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_date', 'location'}
            if column_name not in allowed_cols:
                print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE launches SET {column_name} = ? WHERE launch_id = ?', (new_value, flight_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with launch_id={flight_id} found to update')
                    return jsonify({"error": "Launch ID not found"}), 404
                return jsonify({"message": f"Column '{column_name}' uploaded successfully!"}), 200
            except Exception as e:
                print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()



        return jsonify({"error": "Could not update database"}), 500
    else:
        return jsonify({"error": "Unauthorized  D:"}), 401


@app.route('/launches/edit/delete/<launch_id>', methods=['POST'])
def delete_launch(launch_id):
    if is_logged_in():
        print('User wants to delete launch: ', launch_id)
        if launch_id == 0:
            return redirect('/launches/edit')
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM launches WHERE launch_id=?', (launch_id,))
            con.commit()
        except Exception as e:
            return redirect('/launches/edit')
        
        try:
            res = cur.execute('UPDATE flights SET launch_id = 0 WHERE launch_id=?', (launch_id,))
            con.commit()
        except Exception as e:
            return redirect('/launches/edit')
        
        return redirect('/launches/edit')
            
    return redirect('/login?redirect-path=/launches/edit')

@app.route('/launches/edit/delete-flight/<flight_id>', methods=['POST'])
def delete_flight(flight_id):
    if is_logged_in():
        print('User wants to delete flight: ', flight_id)
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM flights WHERE flight_id=?', (flight_id,))
            con.commit()
        except Exception as e:
            return redirect('/launches/edit')
        
        return redirect('/launches/edit')
            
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
            print('IMAGE AHHH ' + str(img))
        except KeyError:
            print('No flight data.')
            img = None

        print(img)

        print('User wants to create launch: ')

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO launches (launch_date, location) VALUES (?, ?)', (date, location))
            con.commit()
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/launches/edit')
        
        if img:
                launch_id = res.lastrowid
                ext = str(img.filename).split('.')[-1]
                print(f'PATHNAME: {ext}')
                filename = secure_filename(f'launch_{launch_id}.{ext}')
                save_path = os.path.join('archive-data', 'flight-images', filename)
                
                try:
                    img.save(save_path)
                    print(f"File saved to: {save_path}")
                    # Send a success response
                    return redirect('/launches/edit')
                except Exception as e:
                    return redirect('/launches/edit')
        
        return redirect('/launches/edit')
            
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
                print('No flight data.')
                flight_data = None

            print(flight_data)

        except Exception as e:
            return redirect('/launches/edit')
        

        print('User wants to create flight in launch: ', launch_id)

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', (launch_id, time, name, motor, apogee, notes))
            con.commit()
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/launches/edit')
        
        flight_id = res.lastrowid
        
        if flight_data:
                # Use secure_filename to prevent directory traversal attacks
                filename = secure_filename(f'flight_{flight_id}.csv')
                save_path = os.path.join('archive-data', 'flight-data', filename)
                
                try:
                    flight_data.save(save_path)
                    print(f"File saved to: {save_path}")
                    # Send a success response
                    return redirect('/launches/edit')
                except Exception as e:
                    return redirect('/launches/edit')
                

        return redirect('/launches/edit')
            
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
            print(raw_project[2])
            has_project_folder = os.path.exists(os.path.join('projects', raw_project[2]))
            has_md_file = os.path.exists(os.path.join('projects', raw_project[2], 'project.md'))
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
                'status': status
            })

        return render_template('edit-projects-list.html', title='Edit Projects', projects=projects)
    else:
        return redirect('/login?redirect-path=projects/edit')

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
            

            print(f"Mode: {mode}, ID: {project_id}, Dir: {project_dir_name}, Column: {column_name}")

        except Exception as e:
            return jsonify({
                "error": "Failed to parse project_info",
                "details": str(e)
            }), 400

        # 2. Check if this request is for project_files
        if column_name == 'project_files':

            
            if 'files' not in request.files:
                return jsonify({"error": "No 'files' part in the request"}), 400
                
            files = request.files.getlist('files')

            if not files:
                return jsonify({"error": "No files selected"}), 400

            saved_files = []
            errors = {}
            md_saved = False # Flag to ensure we only save one project.md

            # 3. Define and create target directories
            try:
                base_project_path = os.path.join('projects', project_dir_name)
                img_save_dir = os.path.join(base_project_path, 'img')

                if os.path.exists(base_project_path):
                    try:
                        rmtree(base_project_path)
                        print(f'Deleted path: {base_project_path}')
                    except Exception as e:
                        print(f'Error removing project directory. DIR: {base_project_path}  ERR: {e}')
                
                # Create directories recursively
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
                            else:
                                # A project.md already exists
                                errors[filename] = "Skipped (only one .md file is saved as project.md)"
                        
                        # 6. Handle IMAGE files
                        elif extension in ALLOWED_IMG_EXTENSIONS:
                            print(file.filename.split('.')[0])

                            is_thumbnail = True if file.filename.split('.')[0].lower() == 'thumbnail' else False

                            image_filename = file.filename

                            # Save with original (sanitized) name in 'img' subdir
                            save_path = os.path.join(img_save_dir, filename)
                            file.save(save_path)
                            saved_files.append(f"Image: {save_path}")
                            
                            if is_thumbnail:
                                print('Found a thumbnail!  ' + file.filename)
                                thumbnail_save_path = os.path.join(base_project_path, image_filename)

                                copyfile(save_path, thumbnail_save_path)

                        else:
                            errors[filename] = "File type not allowed"
                            
                    except Exception as e:
                        errors[filename] = f"Failed to save: {str(e)}"
            
            is_md_processed = False
            if md_saved and base_project_path:
                is_md_processed = md_to_html(base_project_path, project_dir_name)

            if not is_md_processed:
                return jsonify({
                    "message": "Error when processing "
                }), 500

            return jsonify({
                "message": "Files processed",
                "saved": saved_files,
                "errors": errors
            }), 200

        else:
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
            allowed_cols = {'display_order', 'project_name', 'project_desc'}
            if column_name not in allowed_cols:
                print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE projects SET {column_name} = ? WHERE project_id = ?', (new_value, project_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with project_id={project_id} found to update')
                    return jsonify({"error": "Flight ID not found"}), 404
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                print('DB update error:', e)
                return jsonify({"error": f"Database update error: {e}"}), 500
            finally:
                con.close()     
    else:
        return jsonify({"error": "Unauthorized"}), 401

@app.route('/projects/edit/<project_id>/delete', methods=['POST'])
def delete_project(project_id):
    if is_logged_in():
        print('User wants to delete project: ', project_id)
        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM projects WHERE project_id=?', (project_id,))
            con.commit()
            # TODO? - delete md file possibly
            print('deleted?')
        except Exception as e:
            print('exception: ' + str(e))
            return redirect('/projects/edit')
        
        return redirect('/projects/edit')
            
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

            if project_name == '' or project_name == None:
                project_name = f'Untitled Project {datetime.now().strftime('%d-%m-%Y, %H:%M:%D')}'

            project_name_url = format_project_url_text(project_name)


        except Exception as e:
            return redirect('/projects/edit')
        
        print('User wants to create project')

        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO projects (display_order, dir_name, project_name, project_desc) VALUES (?, ?, ?, ?)', (display_order, dir_name, project_name_url, project_desc))
            con.commit()
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/projects/edit')
                

        return redirect('/projects/edit')
            
    return redirect('/login?redirect-path=/projects/edit')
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
            print(raw_review[2])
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

        return render_template('edit-reviews-list.html', title='Edit Projects', reviews=reviews)
    else:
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
                print(info)
                print(len(info))
                return jsonify({
                    "error": "Invalid review_info format",
                    "info_received": review_info
                }), 400

            mode = info[0]
            review_id = info[1]
            # info contains 3 parts; indexes are 0,1,2 — use index 2 for column name
            column_name = info[2]


            print(f"Mode: {mode}, ID: {review_id}, Column: {column_name}")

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
            
            print(file.filename)

            # 3. Save the file
            if file:
                extension = file.filename.split('.')[-1]
                filename = secure_filename(f'review_{review_id}.{extension}')
                save_path = os.path.join('review-images', filename)
                
                try:
                    file.save(save_path)
                    print(f"File saved to: {save_path}")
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
                print(f'Attempt to update invalid column: {column_name}')
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE reviews SET {column_name} = ? WHERE review_id = ?', (new_value, review_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with review_id={review_id} found to update')
                    return jsonify({"error": "Flight ID not found"}), 404
                return jsonify({
                    "message": f"Column '{column_name}' uploaded successfully!",
                    "column_name": column_name.replace('_', ' ').capitalize()
                }), 200
            except Exception as e:
                print('DB update error:', e)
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

        except Exception as e:
            return redirect('/reviews/edit')
        
        print('User wants to create review')

        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO reviews (display_order, content_title, content_desc, review_text) VALUES (?, ?, ?, ?)', (display_order, content_title, content_desc, review_text))
            con.commit()
        except Exception as e:
            print(f'DB update error: {e}')
            return redirect('/reviews/edit')
                

        return redirect('/reviews/edit')
            
    return redirect('/login?redirect-path=/projreviewsects/edit')

@app.route('/reviews/edit/<review_id>/delete', methods=['POST'])
def delete_review(review_id):
    if is_logged_in():
        print('User wants to delete review: ', review_id)
        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM reviews WHERE review_id=?', (review_id,))
            con.commit()
        except Exception as e:
            print('exception: ' + str(e))
            return redirect('/reviews/edit')
        
        return redirect('/reviews/edit')
            
    return redirect('/login?redirect-path=/reviews/edit')


#endregion

#region kindle
@app.route('/download-book', methods=['POST'])
def download_kindle_book():
    # 1. FIX: Get JSON data safely
    # This won't crash if the Content-Type header is wrong
    data = request.get_json(silent=True) 

    # 2. VALIDATE: Check for data and API key
    if not data:
        return jsonify({"error": "Bad Request: No JSON data provided"}), 400

    if data.get('api_key') != API_KEY:
        return jsonify({"error": "Unauthorized: Invalid API key"}), 401

    book_url = data.get('book_url')
    if not book_url:
        return jsonify({"error": "Bad Request: 'book_url' not provided"}), 400

    # 3. DOWNLOAD LOGIC: Try to download the file
    try:
        # Use a 'with' block to manage the network connection
        with requests.get(book_url, stream=True, timeout=10) as r:
            # Check if the download link is valid (e.g., not 404)
            r.raise_for_status() 

            # 4. FILENAME LOGIC: Try to get a clean filename from the URL
            # Parse the URL to get just the path part
            parsed_path = urllib.parse.urlparse(book_url).path
            # Get the very last part of the path (e.g., 'book-title.epub')
            filename = os.path.basename(parsed_path)
            # Clean up URL-encoded characters (e.g., '%20' -> ' ')
            filename = urllib.parse.unquote(filename)

            # Fallback if no filename is found
            if not filename:
                filename = "downloaded_book.epub" # Default name

            # 5. SAVE FILE: Use os.path.join for the absolute path
            # This safely combines "/Users/cam/Books" + "book-title.epub"
            save_path = os.path.join(BOOK_DIR, filename)

            # Write the file to disk in chunks (good for large files)
            with open(save_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        
        # 6. SUCCESS: Report back to the user
        return jsonify({
            "message": "Download successful!",
            "filename": filename,
            "save_path": save_path
        }), 200

    except requests.exceptions.RequestException as e:
        # Handle network errors, bad links (404s), timeouts, etc.
        return jsonify({"error": f"Download failed: {str(e)}"}), 500
    except IOError as e:
        # Handle file permission errors (e.g., BOOK_DIR not writable)
        return jsonify({"error": f"File save failed: {str(e)}"}), 500
    except Exception as e:
        # Catch any other unexpected errors
        return jsonify({"error": f"An unexpected error occurred: {str(e)}"}), 500
#endregion

#region login
@app.route('/logout', methods=['GET'])
def logout():
    req = request
    redirect_path = req.args.get('redirect-path')
    redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
    if 'username' in session:
        session.clear()
    return redirect(redirect_path)   

@app.route('/login', methods=['GET', 'POST'])
def login():
    req = request
    if req.method == 'GET':
        print(f'Login GET request')
        redirect_path = req.args.get('redirect-path')
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            print(f'>> Alrerady logged in, sending to [{redirect_path}]')
            return redirect(redirect_path)

        return render_template('login.html', title='Login', redirect_source=redirect_path)
    else:
        print(f'Login POST request!!')
        form_dict = req.form.to_dict()
        print(form_dict)
        redirect_path = form_dict['redirect-path']
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        print(f'  Redirect Path: {redirect_path}')
        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            print(f'>> Alrerady logged in, sending to [{redirect_path}]')
            return redirect(redirect_path)
        
        username = form_dict['username-but-its-quirky'].encode('utf-8')
        password = form_dict['password-but-its-quirky'].encode('utf-8')

        try:
            cred_username = sha512(username).hexdigest()
            cred_password = sha512(password).hexdigest()
            if login_info[cred_username] == cred_password:
                print(f'  Credentials correct!')
            else:
                raise KeyError
        except KeyError:
            print(f'>> Credentials incorrect! Sending back to login page')
            if redirect_path:
                return redirect(f'/login?redirect-path={redirect_path}')
            else:
                return redirect(f'/login')


        session['username'] = username
        print(f'>> Logged in, cookie created and sending user to [{redirect_path}]')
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

@app.route('/get-login-status', methods=['GET'])
def send_login_status():

        if 'username' in session and sha512(session['username']).hexdigest() in login_info:
            login_status = True
        else:
            login_status = False
        
        jsonResp = {'login-status': login_status}
        print(jsonResp)
        return jsonify(jsonResp)

@app.route('/projects/<dir_name>/thumbnail', methods=['GET'])
def serve_thubmnail_image(dir_name):
    """
    Searches the specified directory for any file named 'thumbnail' followed 
    by a common image extension, and serves the first one found.
    """
    # Construct the full absolute path to the target directory.
    # app.root_path points to the directory where this script resides.

    print('Looking for thumbnail in ' + dir_name)
    directory = os.path.join(app.root_path, 'projects', dir_name)

    # 1. Check if the directory exists
    if not os.path.isdir(directory):
        print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = None

    # 2. Iterate through recognized image extensions to find a match.
    for ext in ALLOWED_IMG_EXTENSIONS:
        # Create a search pattern: e.g., '/path/to/project/thumbnail.jpg'
        search_pattern = os.path.join(directory, f'thumbnail{ext}')

        # glob.glob performs the search and returns a list of matching file paths.
        matches = glob.glob(search_pattern)

        print('Searching for: ' + search_pattern)

        if matches:
            # We found a file (e.g., matches[0] is the full path).
            # We need os.path.basename to extract just the filename
            # (e.g., 'thumbnail.jpg') for send_from_directory.
            found_filename = os.path.basename(matches[0])
            print(os.path.basename(matches[0]))
            break  # Stop searching after finding the first match

    # 3. Serve the file using the original directory and the discovered filename.
    if found_filename:
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()

@app.route('/projects/edit/<dir_name>/download', methods=['GET'])
def serve_project_zip(dir_name):
    if is_logged_in():
        directory = os.path.join('projects', dir_name)
        filename = 'project.zip'
        if not os.path.exists(directory):
            return abort(404)
        if not os.path.exists(os.path.join(directory, filename)):
            print('ZIP does NOT exist, making one now.')
            try:
                make_archive(os.path.join(directory, 'project'), 'zip', directory)
                print('Made archive file!')
            except Exception as e:
                print(f'Could not make archive file: {e}')
        if os.path.exists(os.path.join(directory, filename)):
            print('ZIP now exists, sending file...')
            return send_from_directory(directory, filename, as_attachment=True)
        else:
            return abort(500)
    else:
        return redirect('/login?redirect-path=projects/edit')

@app.route('/projects/<dir_name>/img/<img_name>', methods=['GET'])
def serve_project_image(dir_name, img_name):
    print('ajhhhahsd' + dir_name, img_name)
    directory = os.path.join(app.root_path, 'projects', dir_name, 'img')
    file_path = os.path.join(directory, img_name)
    if not os.path.exists(file_path):
        return serve_error_image()
    # serve image inline
    return send_from_directory(directory, img_name)

@app.route('/review-images/review_<review_id>', methods=['GET'])
def serve_review_image(review_id):
    """
    Searches the specified directory for any file named 'thumbnail' followed 
    by a common image extension, and serves the first one found.
    """
    # Construct the full absolute path to the target directory.
    # app.root_path points to the directory where this script resides.

    print('Looking for image: ' + review_id)
    directory = os.path.join(app.root_path, 'review-images')

    # 1. Check if the directory exists
    if not os.path.isdir(directory):
        print(f"Directory not found: {directory}, sending error image")
        return serve_error_image()

    found_filename = None

    # 2. Iterate through recognized image extensions to find a match.
    for ext in ALLOWED_IMG_EXTENSIONS:
        # Create a search pattern: e.g., '/path/to/project/thumbnail.jpg'
        search_pattern = os.path.join(directory, f'review_{review_id}{ext}')

        # glob.glob performs the search and returns a list of matching file paths.
        matches = glob.glob(search_pattern)

        print('Searching for: ' + search_pattern)

        if matches:
            # We found a file (e.g., matches[0] is the full path).
            # We need os.path.basename to extract just the filename
            # (e.g., 'thumbnail.jpg') for send_from_directory.
            found_filename = os.path.basename(matches[0])
            print(os.path.basename(matches[0]))
            break  # Stop searching after finding the first match

    # 3. Serve the file using the original directory and the discovered filename.
    if found_filename:
        # send_from_directory is secure because it ensures the file being sent 
        # is only within the specified 'directory'.
        return send_from_directory(directory, found_filename)
    else:
        # If the loop completes without finding a matching file.
        print(f"No thumbnail image found in: {directory}, sending error image.")
        return serve_error_image()


@app.route('/teapot', methods=['GET'])
def im_a_teapot():
    return abort(418)
#endregion

@app.errorhandler(HTTPException)
def handle_exception(e):
    error_code = e.code if hasattr(e, 'code') else 500
    error_description = e.description if hasattr(e, 'description') else str(e)
    print(f"Error {error_code}: {error_description}")
    return render_template('error.html', code=error_code, desc=error_description, title=f'Error {error_code}'), error_code