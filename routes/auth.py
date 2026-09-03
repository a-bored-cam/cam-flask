from flask import Blueprint, request, session, redirect, jsonify, render_template
import os
from hashlib import sha512
from utils import print_info, print_warning, is_logged_in
from config import LOGIN_INFO

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/logout', methods=['GET'])
def logout():
    redirect_path = request.args.get('redirect-path', '/')
    if redirect_path == 'None': redirect_path = '/'
    
    if 'username' in session:
        print_info('User logged out', f'redirect_path={redirect_path}')
        session.clear()
    return redirect(redirect_path)   

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    redirect_path = request.args.get('redirect-path') if request.method == 'GET' else request.form.get('redirect-path')
    if redirect_path in ('None', None): redirect_path = '/'
    
    if is_logged_in():
        print_info('User already logged in', f'redirecting to {redirect_path}')
        return redirect(redirect_path)

    if request.method == 'GET':
        print_info('Login page accessed', f'from {request.remote_addr}')
        return render_template(os.path.join('admin', 'login.html'), title='Login', redirect_source=redirect_path)

    username = request.form['username-but-its-quirky'].encode('utf-8')
    password = request.form['password-but-its-quirky'].encode('utf-8')

    if LOGIN_INFO.get(sha512(username).hexdigest()) == sha512(password).hexdigest():
        print_info('User login successful', f'redirecting to {redirect_path}')
        session.permanent = True
        session['username'] = username
        return redirect(redirect_path)
    else:
        print_warning('Failed login attempt', f'credentials incorrect from {request.remote_addr}')
        return redirect(f'/login?redirect-path={redirect_path}' if redirect_path else '/login')

@auth_bp.route('/get-login-status', methods=['GET'])
def send_login_status():
    return jsonify({'login-status': is_logged_in()})