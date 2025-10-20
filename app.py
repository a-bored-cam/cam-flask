import flask as f
from flask import after_this_request
import sqlite3
from werkzeug.exceptions import HTTPException
from datetime import datetime
import os
from hashlib import sha512
import json

login_info = {
                'd81d9885a9e237bf0a1ffe5d67af9bd8a1a359352773edfe4f06b64408420bacea976d22132497ac27654378b0c777dd89748d187ecd0603cfa0efb9fc77922d': '95dafae2ad64548970631e6a1f1e29d0455d9ecc96ad546c78c0615d2dda60e3a6b1fc3a88896ba1b5dddaed9396a24cdb53cd3acb9bea491057092ce86ab9bb',
                'd74a089e245dda6fe36d1d0d0821f4d1190465acfbcf932475fbd6bf222d9f1c2cb6852c56cb852df960ac598b69c1d7c35d0d4c2757db74b3e60cef17e00d5f': 'b29d6e68e133b28244c8e7bb9a541d01eefe97993be55df0b9d2db646e6dca2a4e50bbd8ec372cd6e70c62f8808598c409f10a2bcda571e002de01b8f848106b'
             }

app = f.Flask(__name__)

app.secret_key = b'J6tq dG4=~MH}{[jfh*&^(?<[,/.aksojIA>?<SDzp>I ,rE.?8 jiF-'

def is_logged_in():
    if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
        return True
    else:
        return False


@app.route('/', methods=['GET'])
def serve_index():
    return f.render_template('index.html', title='Home', show_gradient=True)



@app.route('/launches', methods=['GET'])
def serve_launches():
    con = sqlite3.connect('databases/launch-archive.db')
    cur = con.cursor()

    launch_id = f.request.args.get('launch-id')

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

        return f.render_template('launches.html', title='Launch Archive', launches=launches)
    

    else:
        is_not_unsorted = launch_id == 0

        print(is_not_unsorted)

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

        img_filename = f'flight_{launch_id}.jpg'
        img_rel_dir = os.path.join('archive-data', 'flight-images')
        img_full_path = os.path.join(app.root_path, img_rel_dir, img_filename)
        img_location = f'/archive-data/flight-images/{img_filename}' if os.path.exists(img_full_path) else None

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
            return f.render_template('flights.html', title='Launch Archive', launch=launch, img_location=img_location)
        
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

        return f.render_template('flights.html', title='Launch Archive', launch=launch, flights=flights, img_location=img_location, is_not_unsorted=is_not_unsorted)

@app.route('/launches/edit', methods=['GET'])
def serve_edit_launches():
    if is_logged_in():
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        res = cur.execute('SELECT * FROM launches')
        raw_launches = res.fetchall()

        flights_by_launch = []
        launches_metadata = []
        flights = []
        for raw_launch in raw_launches:
            print('RAW LAUNCH: ', raw_launch)

            try:
                date = datetime.strptime(raw_launch[2], "%Y-%m-%d")
            except Exception as e:
                date = datetime(0, 1, 1)

            print(date.strftime('%Y-%m-%d'))

            launches_metadata.append({
                'launch_id': raw_launch[0],
                'date_obj': date,
                'date': date.strftime('%Y-%m-%d'),
                'location': raw_launch[1],
                'now': date.now().strftime('%H:%M')
            })

            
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
                print(f'ALL LAUNCH IDs: {all_launch_ids}')
                raw_flights = []
                for raw_flight in raw_all_flights:
                    print(raw_flight[1])
                    if raw_flight[1] not in all_launch_ids or raw_flight[1] == 0:
                        raw_flights.append(raw_flight)
                print(raw_flights)


            flights = []
            for raw_flight in raw_flights:
                try:
                    time = datetime.strptime(raw_flight[2], "%H:%M")
                except Exception as e:
                    time = datetime(year=0, month=1, day=1, hour=0, minute=0)

                print(time)

                flights.append({
                    'flight_id': raw_flight[0],
                    'launch_id': raw_flight[1],
                    'time': time.strftime('%H:%M'),
                    'rocket_name': raw_flight[3],
                    'motor': raw_flight[4],
                    'apogee': raw_flight[5],
                    'notes': raw_flight[6]
                })
            
            flights_by_launch.append(flights)



        launches_metadata.sort(key=lambda x: x['date_obj'], reverse=True)

        flights_by_launch_sorted = flights_by_launch


        print(launches_metadata)
        print()
        print(flights_by_launch)


        return f.render_template('edit-flights.html', title='Edit Launches', launches_metadata=launches_metadata, flights_by_launch=flights_by_launch_sorted)
    return f.redirect(f'/login?redirect-path={f.request.path}')


@app.route('/launches/edit/update/<edit_data>', methods=['POST'])
def update_launch_data(edit_data):
    if is_logged_in():
        req = f.request

        try:
            value = req.get_json(force=True)
        except Exception:
            raw = req.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else {}
            except Exception:
                return 'Invalid JSON data', 400
        info = str(edit_data).split('-')
        print(info)

        print(value['value'])

        mode = info[0]
        flight_id = info[1]
        column_name = info[2]

        print(mode, flight_id, column_name)

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()

        if mode == 'f':
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_id', 'time', 'rocket_name', 'motor', 'apogee', 'notes'}
            if column_name not in allowed_cols:
                print(f'Attempt to update invalid column: {column_name}')
                return 'Invalid column', 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE flights SET {column_name} = ? WHERE flight_id = ?', (new_value, flight_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with flight_id={flight_id} found to update')
                    return 'Not found', 404
                return '', 200
            except Exception as e:
                print('DB update error:', e)
                return 'Could not update', 500
            finally:
                con.close()

        elif mode == 'l':
            # Only allow updating known columns to avoid SQL injection
            allowed_cols = {'launch_date', 'location'}
            if column_name not in allowed_cols:
                print(f'Attempt to update invalid column: {column_name}')
                return 'Invalid column', 400

            new_value = value.get('value', None)

            try:
                res = cur.execute(f'UPDATE launches SET {column_name} = ? WHERE launch_id = ?', (new_value, flight_id))
                con.commit()
                print(res)
                # Optional: check if any row was actually updated
                if res.rowcount == 0:
                    print(f'No flight with launch_id={flight_id} found to update')
                    return 'Not found', 404
                return '', 200
            except Exception as e:
                print('DB update error:', e)
                return 'Could not update', 500
            finally:
                con.close()



        return 'Could not update', 500
    else:
        return 'Unauthorized  D:', 401


@app.route('/launches/edit/delete/<launch_id>', methods=['POST'])
def delete_launch(launch_id):
    if is_logged_in():
        print('User wants to delete launch: ', launch_id)
        if launch_id == 0:
            return f.redirect('/launches/edit')
        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('DELETE FROM launches WHERE launch_id=?', (launch_id,))
            con.commit()
        except Exception as e:
            return f.redirect('/launches/edit')
        
        try:
            res = cur.execute('UPDATE flights SET launch_id = 0 WHERE launch_id=?', (launch_id,))
            con.commit()
        except Exception as e:
            return f.redirect('/launches/edit')
        
        return f.redirect('/launches/edit')
            
    return f.redirect('/login?redirect-path=/launches/edit')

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
            return f.redirect('/launches/edit')
        
        return f.redirect('/launches/edit')
            
    return f.redirect('/login?redirect-path=/launches/edit')


@app.route('/launches/edit/new-flight', methods=['POST'])
def add_flight():
    if is_logged_in():
        form = f.request.form
        try:
            launch_id = form.get('launch_id')
            time = form.get('time')
            name = form.get('name')
            motor = form.get('motor')
            apogee = form.get('apogee')
            notes = form.get('notes')

        except Exception as e:
            return f.redirect('/launches/edit')

        print('User wants to create flight in launch: ', launch_id)

        con = sqlite3.connect('databases/launch-archive.db')
        cur = con.cursor()
        try:
            res = cur.execute('INSERT INTO flights (launch_id, time, rocket_name, motor, apogee, notes) VALUES (?, ?, ?, ?, ?, ?)', (launch_id, time, name, motor, apogee, notes))
            con.commit()
        except Exception as e:
            print(f'DB update error: {e}')
            return f.redirect('/launches/edit')
        
        return f.redirect('/launches/edit')
            
    return f.redirect('/login?redirect-path=/launches/edit')


@app.route('/logout', methods=['GET'])
def logout():
    req = f.request
    redirect_path = req.args.get('redirect-path')
    redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
    if 'username' in f.session:
        f.session.clear()
    return f.redirect(redirect_path)   

@app.route('/login', methods=['GET', 'POST'])
def login():
    req = f.request
    if req.method == 'GET':
        print(f'Login GET request')
        redirect_path = req.args.get('redirect-path')
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
            print(f'>> Alrerady logged in, sending to [{redirect_path}]')
            return f.redirect(redirect_path)

        return f.render_template('login.html', title='Login', redirect_source=redirect_path)
    else:
        print(f'Login POST request!!')
        form_dict = req.form.to_dict()
        print(form_dict)
        redirect_path = form_dict['redirect-path']
        redirect_path = '/' if redirect_path == 'None' or redirect_path == None else redirect_path
        print(f'  Redirect Path: {redirect_path}')
        if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
            print(f'>> Alrerady logged in, sending to [{redirect_path}]')
            return f.redirect(redirect_path)
        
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
                return f.redirect(f'/login?redirect-path={redirect_path}')
            else:
                return f.redirect(f'/login')


        f.session['username'] = username
        print(f'>> Logged in, cookie created and sending user to [{redirect_path}]')
        return f.redirect(redirect_path)



@app.route('/archive-data/flight-data/<path:filename>', methods=['GET'])
def serve_archive_file(filename):
    directory = os.path.join(app.root_path, 'archive-data', 'flight-data')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return f.abort(404)
    # send as attachment so browsers download the CSV by default
    return f.send_from_directory(directory, filename, as_attachment=True)

@app.route('/archive-data/flight-images/<path:filename>', methods=['GET'])
def serve_archive_image(filename):
    directory = os.path.join(app.root_path, 'archive-data', 'flight-images')
    file_path = os.path.join(directory, filename)
    if not os.path.exists(file_path):
        return f.abort(404)
    # serve image inline
    return f.send_from_directory(directory, filename)


@app.route('/get-login-status', methods=['GET'])
def send_login_status():

        if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
            login_status = True
        else:
            login_status = False
        
        jsonResp = {'login-status': login_status}
        print(jsonResp)
        return f.jsonify(jsonResp)


@app.errorhandler(HTTPException)
def handle_exception(e):
    error_code = e.code if hasattr(e, 'code') else 500
    error_description = e.description if hasattr(e, 'description') else str(e)
    print(f"Error {error_code}: {error_description}")
    return f.render_template('error.html', code=error_code, desc=error_description, title=f'Error {error_code}'), error_code