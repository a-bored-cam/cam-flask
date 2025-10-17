import flask as f
import sqlite3
from werkzeug.exceptions import HTTPException
from datetime import datetime
import os
from hashlib import sha512

login_info = {
                'd81d9885a9e237bf0a1ffe5d67af9bd8a1a359352773edfe4f06b64408420bacea976d22132497ac27654378b0c777dd89748d187ecd0603cfa0efb9fc77922d': '95dafae2ad64548970631e6a1f1e29d0455d9ecc96ad546c78c0615d2dda60e3a6b1fc3a88896ba1b5dddaed9396a24cdb53cd3acb9bea491057092ce86ab9bb',
                'd74a089e245dda6fe36d1d0d0821f4d1190465acfbcf932475fbd6bf222d9f1c2cb6852c56cb852df960ac598b69c1d7c35d0d4c2757db74b3e60cef17e00d5f': 'b29d6e68e133b28244c8e7bb9a541d01eefe97993be55df0b9d2db646e6dca2a4e50bbd8ec372cd6e70c62f8808598c409f10a2bcda571e002de01b8f848106b'
             }

def send_to_login(req):
    print('Path: ', req.path)
    return f.redirect(f'/login?redirect-path={req.path}')

app = f.Flask(__name__)

app.secret_key = b'J6tq dG4=~MH}{[jfh*&^(?<[,/.aksojIA>?<SDzp>I ,rE.?8\2 jiF-'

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

            date = datetime.strptime(raw_launch[2], "%m-%d-%y")

            launch_link = f'/launches?launch-id={raw_launch[0]}'

            launches.append({
                # store just the URL here; render the <td> and <a> in the template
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
        # ensure the SQL parameter is passed as a single-element tuple
        res = cur.execute('SELECT * FROM launches WHERE launch_id=?', (launch_id,))

        raw_launch = res.fetchall()[0]


        date = datetime.strptime(raw_launch[2], "%m-%d-%y")

        launch = {
            'date': date.strftime('%a, %b %d, %Y'),
            'location': raw_launch[1],
        }

        img_filename = f'flight_{launch_id}.jpg'
        img_rel_dir = os.path.join('archive-data', 'flight-images')
        img_full_path = os.path.join(app.root_path, img_rel_dir, img_filename)
        img_location = f'/archive-data/flight-images/{img_filename}' if os.path.exists(img_full_path) else None

        res = cur.execute('SELECT * FROM flights WHERE launch_id=?', (raw_launch[0],))

        raw_flights = res.fetchall()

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

        return f.render_template('flights.html', title='Launch Archive', launch=launch, flights=flights, img_location=img_location)

@app.route('/launches/edit', methods=['GET'])
def serve_edit_launches():
    if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
        return f'logged in as {f.session["username"]}'
    return send_to_login(f.request)

@app.route('/login', methods=['GET', 'POST'])
def login():
    req = f.request
    if req.method == 'GET':
        print(f'Login GET request')
        redirect_path = req.args.get('redirect-path')
        if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
            if redirect_path:
                print(f'>> Alrerady logged in, sending to [{redirect_path}]')
                return f.redirect(redirect_path)
            else:
                print(f'>> Alrerady logged in, sending to [/]')
                return f.redirect('/')
        return f.render_template('login.html', title='Login', redirect_source=redirect_path)
    elif req.method == 'POST':
        print(f'Login POST request!!')
        form_dict = req.form.to_dict()
        print(form_dict)
        redirect_path = form_dict['redirect-path']
        redirect_path = None if redirect_path == 'None' else redirect_path
        print(f'  Redirect Path: {redirect_path}')
        if 'username' in f.session and sha512(f.session['username']).hexdigest() in login_info:
            if redirect_path:
                print(f'>> Alrerady logged in, sending to [{redirect_path}]')
                return f.redirect(redirect_path)
            else:
                print(f'>> Alrerady logged in, sending to [/]')
                return f.redirect('/')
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
        if redirect_path:
            print(f'>> Logged in, cookie created and sending user to [{redirect_path}]')
            return f.redirect(redirect_path)
        else:
            print(f'>> Logged in, cookie created and sending user to [/]')
            return f.redirect('/')
        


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

@app.errorhandler(HTTPException)
def handle_exception(e):
    error_code = e.code if hasattr(e, 'code') else 500
    error_description = e.description if hasattr(e, 'description') else str(e)
    print(f"Error {error_code}: {error_description}")
    return f.render_template('error.html', code=error_code, desc=error_description, title=f'Error {error_code}'), error_code