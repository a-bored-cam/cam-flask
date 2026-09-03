import os
import json
import glob
import sqlite3
from datetime import datetime

from flask import Blueprint, request, render_template, redirect, abort, current_app, jsonify
from werkzeug.utils import secure_filename

from config import ALLOWED_IMG_EXTENSIONS
from utils import (
    is_logged_in, 
    print_public_page_visit, 
    print_info, 
    print_unauth, 
    print_update_db, 
    print_error, 
    print_warning,
    print_file_upload,
    optimize_and_save_image
)

launches_bp = Blueprint('launches', __name__)

# ==========================================
# HELPERS
# ==========================================

def get_launch_img(launch_id):
    """Finds the image associated with a launch and returns its public URL path."""
    img_rel_dir = os.path.join('archive-data', 'flight-images')
    img_base_dir = os.path.join(current_app.root_path, img_rel_dir)

    search_pattern = os.path.join(img_base_dir, f'launch_{launch_id}.webp')
    found_files = glob.glob(search_pattern)

    if found_files:
        img_full_path = found_files[0]
        img_filename = os.path.basename(img_full_path)
        return f'/archive-data/flight-images/{img_filename}'
    return None


# ==========================================
# PUBLIC ROUTES
# ==========================================

@launches_bp.route('/launches', methods=['GET'])
def serve_launches():
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM launches')
        raw_launches = res.fetchall()
        
        launches = []
        for raw_launch in raw_launches:
            # Get flight count for this launch
            res_flights = cur.execute('SELECT flight_id FROM flights WHERE launch_id=?', (raw_launch[0],))
            num_flights = len(res_flights.fetchall())

            try:
                date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
            except Exception:
                date = datetime(0, 1, 1)

            launches.append({
                'launch_id': raw_launch[0],
                'launch_link': f'/launches/launch-{raw_launch[0]}',
                'date_obj': date,
                'date': date.strftime('%a, %b %d, %Y'),
                'location': raw_launch[1],
                'num_flights': num_flights,
                'goal': raw_launch[3]
            })

        has_unsorted_flights = len(cur.execute('SELECT flight_id FROM flights WHERE launch_id=0').fetchall()) > 0
    finally:
        con.close()

    # Sort launches by actual date
    launches.sort(key=lambda x: x['date_obj'], reverse=True)
    for launch in launches:
        del launch['date_obj']
    
    print_public_page_visit('Launch Archive (Launches)', request.path)
    return render_template(
        os.path.join('portfolio', 'launch-archive', 'launches.html'), 
        title='Launch Archive', 
        launches=launches, 
        has_unsorted_flights=has_unsorted_flights
    )


@launches_bp.route('/launches/<launch_id_info>', methods=['GET'])
def serve_single_launch(launch_id_info):
    if not launch_id_info.startswith('launch-'):
        abort(404)

    launch_id_str = str(launch_id_info)
    launch_id = launch_id_str.split('-')[-1]

    if not launch_id.isdigit() or not launch_id_str.split('-')[0] == 'launch':
        abort(404)

    is_not_unsorted = int(launch_id) != 0

    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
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
            # Find all flights belonging to unsorted launches (or those with missing launches)
            raw_all_flights = cur.execute('SELECT * FROM flights').fetchall()
            all_launch_ids = [id[0] for id in cur.execute('SELECT launch_id FROM launches').fetchall()]
            
            raw_flights = []
            for raw_flight in raw_all_flights:
                if raw_flight[1] not in all_launch_ids or raw_flight[1] == 0:
                    raw_flights.append(raw_flight)
    finally:
        con.close()

    print_public_page_visit(f'Viewing Launch (id: {launch_id})', request.path)
    
    if not raw_flights:
        return render_template(
            os.path.join('portfolio', 'launch-archive', 'flights.html'), 
            title=f"Viewing Launch on {launch['date']}", 
            launch=launch, 
            img_location=img_location, 
            is_not_unsorted=is_not_unsorted
        ) 
    
    flights = []
    for raw_flight in raw_flights:
        try:
            time = datetime.strptime(raw_flight[2], "%H:%M")
        except Exception:
            time = datetime(year=0, month=1, day=1, hour=0, minute=0)

        filename = f'flight_{raw_flight[0]}.csv'
        rel_dir = os.path.join('archive-data', 'flight-data')
        full_path = os.path.join(current_app.root_path, rel_dir, filename)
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

    return render_template(
        os.path.join('portfolio', 'launch-archive', 'flights.html'), 
        title=f"Viewing Launch on {launch['date']}", 
        launch=launch, 
        flights=flights, 
        img_location=img_location, 
        is_not_unsorted=is_not_unsorted
    )


# ==========================================
# ADMIN / EDIT ROUTES
# ==========================================

@launches_bp.route('/launches/edit', methods=['GET'])
def serve_edit_launches():
    if not is_logged_in():
        print_unauth('Access edit launches')
        return redirect(f'/login?redirect-path={request.path}')
        
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        raw_launches = cur.execute('SELECT * FROM launches').fetchall()
        all_flights = cur.execute('SELECT * FROM flights').fetchall()
    finally:
        con.close()

    flights_by_launch = {}
    launches_metadata = []
    
    for raw_launch in raw_launches:
        try:
            date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
        except Exception:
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

        # Organize flights for this launch
        if raw_launch[0] != 0:
            raw_flights = [f for f in all_flights if f[1] == raw_launch[0]]
        else:
            all_launch_ids = [l[0] for l in raw_launches]
            raw_flights = [f for f in all_flights if f[1] not in all_launch_ids or f[1] == 0]

        flights = []
        for raw_flight in raw_flights:
            filename = f'flight_{raw_flight[0]}.csv'
            data_filename = os.path.join(current_app.root_path, 'archive-data', 'flight-data', filename)
            has_or_needs_csv = 'Has' if os.path.exists(data_filename) else 'Needs'
            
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
        
        flights_by_launch[f'key_{raw_launch[0]}'] = flights

    launches_metadata.sort(key=lambda x: x['date_obj'], reverse=True)

    return render_template(
        os.path.join('portfolio', 'launch-archive', 'edit-flights.html'), 
        title='Edit Launches', 
        launches_metadata=launches_metadata, 
        flights_by_launch=flights_by_launch, 
        today=datetime.now().strftime('%Y-%m-%d'), 
        now=datetime.now().strftime('%H:%M')
    )


@launches_bp.route('/launches/edit/update/<edit_data>', methods=['POST'])
def update_launch_data(edit_data):
    if not is_logged_in():
        return jsonify({"error": "Unauthorized"}), 401
        
    info = str(edit_data).split('-')
    if len(info) != 3:
        return jsonify({"error": "Invalid target structure"}), 400

    mode, flight_id, column_name = info[0], info[1], info[2]

    # --- CSV Uploads for Flights ---
    if mode == 'f' and column_name == 'flight_data':
        if 'file' not in request.files or not request.files['file'].filename:
            return jsonify({"error": "No file selected"}), 400
            
        file = request.files['file']
        filename = secure_filename(f'flight_{flight_id}.csv')
        save_path = os.path.join('archive-data', 'flight-data', filename)
        
        try:
            file.save(save_path)
            print_file_upload(filename, 'Flight CSV Data', save_path)
            return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
        except Exception as e:
            print_error('Failed to save flight CSV', str(e), f'flight_id={flight_id}')
            return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

    # --- Image Uploads for Launches ---
    elif mode == 'l' and column_name == 'img':
        if 'file' not in request.files or not request.files['file'].filename:
            return jsonify({"error": "No file selected"}), 400
            
        file = request.files['file']
        file_extension = file.filename.split('.')[-1]
        filename = secure_filename(f'launch_{flight_id}.{file_extension}')
        save_path = os.path.join('archive-data', 'flight-images', filename)
        
        try:
            optimize_and_save_image(file, save_path)
            print_file_upload(filename, 'Launch Image', 'archive-data/flight-images')
            return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
        except Exception as e:
            print_error('Failed to save launch image', str(e), f'launch_id={flight_id}')
            return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

    # --- Database Standard Updates ---
    try:
        value = request.get_json(force=True)
    except Exception:
        raw = request.get_data(as_text=True)
        try:
            value = json.loads(raw) if raw else {}
        except Exception:
            return jsonify({"error": "Invalid JSON data"}), 400

    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        # Flights DB Update
        if mode == 'f':
            if column_name == 'clear_data':
                data_path = os.path.join('archive-data', 'flight-data', f'flight_{flight_id}.csv')
                if os.path.exists(data_path):
                    os.remove(data_path)
                return redirect('/launches/edit')
                
            allowed_cols = {'launch_id', 'time', 'rocket_name', 'motor', 'apogee', 'notes'}
            if column_name not in allowed_cols:
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)
            res = cur.execute(f'UPDATE flights SET {column_name} = ? WHERE flight_id = ?', (new_value, flight_id))
            con.commit()
            
            if res.rowcount == 0:
                return jsonify({"error": "Flight ID not found"}), 404
            
            print_update_db('Flights', column_name)
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200

        # Launches DB Update
        elif mode == 'l':
            if column_name == 'clear_img':
                for ext in ALLOWED_IMG_EXTENSIONS:
                    data_path = os.path.join('archive-data', 'flight-images', f'launch_{flight_id}{ext}')
                    if os.path.exists(data_path):
                        os.remove(data_path)
                return redirect('/launches/edit')
                
            allowed_cols = {'launch_date', 'location', 'goal'}
            if column_name not in allowed_cols:
                return jsonify({"error": "Invalid column"}), 400

            new_value = value.get('value', None)
            res = cur.execute(f'UPDATE launches SET {column_name} = ? WHERE launch_id = ?', (new_value, flight_id))
            con.commit()
            
            if res.rowcount == 0:
                return jsonify({"error": "Launch ID not found"}), 404
                
            print_update_db('Launches', column_name)
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200

    except Exception as e:
        return jsonify({"error": f"Database update error: {e}"}), 500
    finally:
        con.close()
    
    return jsonify({"error": "Could not update database"}), 500


@launches_bp.route('/launches/edit/delete/<launch_id>', methods=['POST'])
def delete_launch(launch_id):
    if not is_logged_in():
        print_unauth('Delete launch')
        return redirect('/login?redirect-path=/launches/edit')
        
    if int(launch_id) == 0:
        print_warning('Attempted to delete unsorted launch (id: 0)')
        return redirect('/launches/edit')
        
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM launches WHERE launch_id=?', (launch_id,))
        cur.execute('UPDATE flights SET launch_id = 0 WHERE launch_id=?', (launch_id,))
        con.commit()
        print_update_db('Launches', f'Launch {launch_id} deleted & flights reassigned')
    except Exception as e:
        print_error('Failed to delete launch from database', str(e), f'launch_id={launch_id}')
    finally:
        con.close()
        
    return redirect('/launches/edit')


@launches_bp.route('/launches/edit/delete-flight/<flight_id>', methods=['POST'])
def delete_flight(flight_id):
    if not is_logged_in():
        print_unauth('Delete flight')
        return redirect('/login?redirect-path=/launches/edit')
        
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM flights WHERE flight_id=?', (flight_id,))
        con.commit()
        print_update_db('Flights', f'Flight {flight_id} deleted')
    except Exception as e:
        print_error('Failed to delete flight', str(e), f'flight_id={flight_id}')
    finally:
        con.close()
        
    return redirect('/launches/edit')


@launches_bp.route('/launches/edit/dupe-flight/<flight_id>', methods=['POST'])
def dupe_flight(flight_id):
    if not is_logged_in():
        print_unauth('Dupe flight')
        return redirect('/login?redirect-path=/launches/edit')
        
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM flights WHERE flight_id=?', (flight_id,))
        raw_flight = res.fetchone()
        
        if not raw_flight:
            print_error('Failed to fetch flight data for duplication', 'Flight not found')
            return redirect('/launches/edit')

        launch_id, time, name, motor, apogee, notes = raw_flight[1], raw_flight[2], raw_flight[3], raw_flight[4], '', raw_flight[6]
        
        print_info('Creating duplicate flight', f'launch_id={launch_id}, rocket={name}')
        cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', 
                    (launch_id, time, name, motor, apogee, notes))
        con.commit()
        print_update_db('Flights', f'Flight duplicated - rocket: {name}, motor: {motor}')
    except Exception as e:
        print_error('Failed to create duplicated flight in database', str(e), f'launch_id={launch_id}')
    finally:
        con.close()
        
    return redirect('/launches/edit')


@launches_bp.route('/launches/edit/new', methods=['POST'])
def add_launch():
    if not is_logged_in():
        print_unauth('Add launch')
        return redirect('/login?redirect-path=/launches/edit')
        
    form = request.form
    date = form.get('date')
    location = form.get('location')
    img = request.files.get('img_file')

    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        res = cur.execute('INSERT INTO launches (launch_date, location) VALUES (?, ?)', (date, location))
        con.commit()
        launch_id = res.lastrowid
        print_update_db('Launches', f'Launch created - date: {date}, location: {location}')
    except Exception as e:
        print_error('Failed to create launch', str(e), f'date={date}, location={location}')
        con.close()
        return redirect('/launches/edit')
    finally:
        # Closing early because image processing doesn't need DB access
        con.close()

    if img and img.filename:
        ext = img.filename.split('.')[-1]
        filename = secure_filename(f'launch_{launch_id}.{ext}')
        save_path = os.path.join('archive-data', 'flight-images', filename)
        
        try:
            optimize_and_save_image(img, save_path)
            print_file_upload(filename, 'Launch Image', 'archive-data/flight-images')
        except Exception as e:
            print_error('Failed to save launch image on creation', str(e), f'launch_id={launch_id}')
            
    return redirect('/launches/edit')


@launches_bp.route('/launches/edit/new-flight', methods=['POST'])
def add_flight():
    if not is_logged_in():
        print_unauth('Add flight')
        return redirect('/login?redirect-path=/launches/edit')
        
    form = request.form
    try:
        launch_id = form.get('launch_id')
        time = form.get('time')
        name = form.get('name')
        motor = form.get('motor')
        apogee = form.get('apogee')
        notes = form.get('notes')
        flight_data = request.files.get('flight_data')
    except Exception as e:
        print_error('Failed to parse flight creation form', str(e))
        return redirect('/launches/edit')

    print_info('Creating new flight', f'launch_id={launch_id}, rocket={name}')

    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()
    try:
        res = cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', 
                          (launch_id, time, name, motor, apogee, notes))
        con.commit()
        flight_id = res.lastrowid
        print_update_db('Flights', f'Flight created - rocket: {name}, motor: {motor}')
    except Exception as e:
        print_error('Failed to create flight in database', str(e), f'launch_id={launch_id}')
        con.close()
        return redirect('/launches/edit')
    finally:
        con.close()

    if flight_data and flight_data.filename:
        filename = secure_filename(f'flight_{flight_id}.csv')
        save_path = os.path.join('archive-data', 'flight-data', filename)
        
        try:
            flight_data.save(save_path)
            print_file_upload(filename, 'Flight CSV Data', 'archive-data/flight-data')
        except Exception as e:
            print_error('Failed to save flight CSV on creation', str(e), f'flight_id={flight_id}')

    return redirect('/launches/edit')