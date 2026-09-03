import os
import json
import sqlite3
import shutil
from shutil import rmtree, make_archive
from datetime import datetime

from flask import Blueprint, request, render_template, redirect, abort, current_app, jsonify, send_file, send_from_directory
from werkzeug.utils import secure_filename

# Import constants and utilities
from config import ALLOWED_MD_EXTENSIONS, ALLOWED_IMG_EXTENSIONS
from utils import (
    is_logged_in, 
    print_public_page_visit, 
    print_info, 
    print_unauth, 
    print_update_db, 
    print_error, 
    print_file_saved,
    print_file_upload,
    get_file_extension, 
    format_project_url_text, 
    optimize_and_save_image,
    md_to_html,
    remake_all_project_html_files,
    serve_error_image
)

projects_bp = Blueprint('projects', __name__)

# ==========================================
# PUBLIC ROUTES
# ==========================================

@projects_bp.route('/projects', methods=['GET'])
def serve_projects(): 
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM projects WHERE NOT display_order = 0 ORDER BY display_order DESC')
        raw_projects = res.fetchall()
    except Exception as e:
        print_error('Failed to fetch projects', str(e))
        raw_projects = []
    finally:
        con.close()

    projects = []
    for raw_project in raw_projects:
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


@projects_bp.route('/projects/<dir_name>', methods=['GET'])
def serve_project(dir_name):
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM projects WHERE dir_name=?', (dir_name,))
        projects_list = res.fetchall()
    finally:
        con.close()

    if not projects_list:
        return abort(404)
        
    raw_project_info = projects_list[0]
    project = {
        'project_name': raw_project_info[3],
        'project_desc': raw_project_info[4],
        'date': datetime.strptime(raw_project_info[5], "%Y-%m-%d").strftime('%b %Y') if raw_project_info[5] else ''
    }

    html_file_path = os.path.join('templates', 'portfolio', 'projects', 'project-html', f'{dir_name}.html')
    if not os.path.exists(html_file_path):
        print_info('Generating project HTML on first visit', f'Project: {project["project_name"]}')
        md_to_html(dir_name)
        
    print_public_page_visit(f'Project ({project["project_name"]})', request.path)
    return render_template(os.path.join('portfolio', 'projects', 'project.html'), dir_name=dir_name, title=project['project_name'], project=project)


@projects_bp.route('/projects/<project_disp_name>/demo', methods=['GET'])
def serve_project_demo(project_disp_name):
    path = os.path.join('portfolio', 'projects', 'demos', f'{project_disp_name}.html')
    if not os.path.exists(os.path.join('templates', path)):
        abort(404)

    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT project_name FROM projects WHERE dir_name=?', (project_disp_name,))
        results = res.fetchall()
        if not results:
            abort(404)
        title = results[0][0]
    finally:
        con.close()

    return render_template(path, title=f'{title} Demo')


# ==========================================
# ADMIN / EDIT ROUTES
# ==========================================

@projects_bp.route('/projects/edit', methods=['GET'])
def serve_edit_projects_list():
    if not is_logged_in():
        print_unauth('Access edit projects')
        return redirect('/login?redirect-path=projects/edit')
        
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM projects')
        raw_projects = res.fetchall()
    finally:
        con.close()
        
    projects = []
    for raw_project in raw_projects:
        has_project_folder = os.path.exists(os.path.join('projects', raw_project[2]))
        has_md_file = os.path.exists(os.path.join('portfolio', 'projects', raw_project[2], 'project.md'))
        has_content = has_project_folder and has_md_file
        is_visible = raw_project[1] != 0
        
        if is_visible:
            status = 'Okay' if has_content else 'Missing Content'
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


@projects_bp.route('/projects/edit/refresh', methods=['POST'])
def reload_html_files_post():
    if not is_logged_in():
        print_unauth('Reload all html files')
        return redirect('/login?redirect-path=/projects/edit')
        
    print_info('Reloading all project HTML files')
    remake_all_project_html_files()
    print_update_db('Projects', 'All HTML files regenerated')
    return redirect('/projects/edit')


@projects_bp.route('/projects/edit/new-project', methods=['POST'])
def add_project():
    if not is_logged_in():
        print_unauth('Add project')
        return redirect('/login?redirect-path=/projects/edit')
        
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

        if not project_name:
            project_name = f"Untitled Project {datetime.now().strftime('%d-%m-%Y, %H:%M:%S')}"
            
        project_name_url = format_project_url_text(project_name)
    except Exception as e:
        print_error('Failed to parse project creation form', str(e))
        return redirect('/projects/edit')
        
    print_info('Creating new project', f'name={project_name}, date={date}')

    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        cur.execute('''
            INSERT INTO projects (
                display_order, dir_name, project_name, project_desc, 
                date, primary_link, secondary_link, primary_link_label, secondary_link_label
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (display_order, dir_name, project_name, project_desc, date, primary_link, secondary_link, primary_link_label, secondary_link_label))
        con.commit()
        print_update_db('Projects', f'Project created - {project_name_url}')
    except Exception as e:
        print_error('Failed to create project in database', str(e))
    finally:
        con.close()

    return redirect('/projects/edit')


@projects_bp.route('/projects/edit/<project_info>/update', methods=['POST'])
def update_project(project_info):
    if not is_logged_in():
        return jsonify({"error": "Unauthorized"}), 401
        
    try:
        # Expected format: p-{project_id}-{project_dir_name}-{column_name}
        info = str(project_info).split('-')
        if len(info) != 4:
            return jsonify({"error": "Invalid project_info format", "info_received": project_info}), 400

        mode, project_id, project_dir_name, column_name = info[0], info[1], info[2], info[3]
    except Exception as e:
        return jsonify({"error": "Failed to parse project_info", "details": str(e)}), 400

    # Handle project files upload (ZIP/Folder extraction logic)
    if column_name == 'project_files':
        if 'files' not in request.files:
            return jsonify({"error": "No 'files' part in the request"}), 400
            
        files = request.files.getlist('files')
        if not files:
            return jsonify({"error": "No files selected"}), 400

        saved_files = []
        errors = {}
        md_saved = False

        base_project_path = os.path.join('projects', project_dir_name)
        img_save_dir = os.path.join(base_project_path, 'img')

        try:
            if os.path.exists(base_project_path):
                rmtree(base_project_path)
            os.makedirs(img_save_dir, exist_ok=True)
        except Exception as e:
            return jsonify({"error": f"Could not create directories: {e}"}), 500

        for file in files:
            if file and file.filename:
                filename = secure_filename(file.filename)
                extension = get_file_extension(filename)
                
                try:
                    # Markdown file
                    if extension in ALLOWED_MD_EXTENSIONS:
                        if not md_saved:
                            save_path = os.path.join(base_project_path, 'project.md')
                            file.save(save_path)
                            saved_files.append(f"Markdown: {save_path}")
                            md_saved = True
                            print_file_saved('Project Markdown File', os.path.join(project_dir_name, 'project.md'))
                        else:
                            errors[filename] = "Skipped (only one .md file is saved as project.md)"
                            
                    # Images
                    elif extension in ALLOWED_IMG_EXTENSIONS:
                        is_thumbnail = (filename.split('.')[0].lower() == 'thumbnail')
                        save_path = os.path.join(img_save_dir, f"{filename.split('.')[0]}.webp")
                        
                        optimize_and_save_image(file, save_path)
                        saved_files.append(f"Image: {save_path}")
                        
                        if is_thumbnail:
                            thumbnail_save_path = os.path.join(base_project_path, 'thumbnail.webp')
                            shutil.copy(save_path, thumbnail_save_path)
                    else:
                        errors[filename] = "File type not allowed"
                        
                except Exception as e:
                    errors[filename] = f"Failed to save: {str(e)}"
        
        is_md_processed = False
        if md_saved and base_project_path:
            is_md_processed = md_to_html(project_dir_name)

        if not is_md_processed:
            return jsonify({"message": "Error when processing markdown to HTML"}), 500

        return jsonify({"message": "Files processed", "saved": saved_files, "errors": errors}), 200

    # Handle fallback image
    elif column_name == 'fallback_img':
        if 'file' not in request.files:
            return jsonify({"error": "No file part in request"}), 400
            
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({"error": "No file selected"}), 400
            
        file_extension = file.filename.split('.')[-1]
        filename = secure_filename(f'{project_dir_name}.{file_extension}')
        save_path = os.path.join('project-fallback-images', filename)
        
        try:
            optimize_and_save_image(file, save_path)
            print_file_upload(filename, 'Project Fallback Image', 'project-fallback-images')
            return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
        except Exception as e:
            print_error('Failed to save project fallback image', str(e), f'proj id={project_id}')
            return jsonify({"error": f"Failed to save file: {str(e)}"}), 500
            
    # Standard DB Data Update
    else: 
        try:
            value = request.get_json(force=True)
        except Exception:
            raw = request.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else {}
            except Exception:
                return jsonify({"error": 'Invalid JSON data'}), 400

        con = sqlite3.connect('databases/project-list.db')
        cur = con.cursor()

        allowed_cols = {'display_order', 'project_name', 'project_desc', 'date', 'primary_link', 'secondary_link', 'primary_link_label', 'secondary_link_label'}
        if column_name not in allowed_cols:
            return jsonify({"error": "Invalid column"}), 400

        new_value = value.get('value', None)

        try:
            res = cur.execute(f'UPDATE projects SET {column_name} = ? WHERE project_id = ?', (new_value, project_id))
            con.commit()
            print_update_db('Projects', f'{column_name} updated for project {project_id}')
            
            if res.rowcount == 0:
                print_error('Project not found during update', f'project_id={project_id}')
                return jsonify({"error": "Project ID not found"}), 404
                
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200
        except Exception as e:
            print_error('Failed to update project field', str(e), f'project_id={project_id}, column={column_name}')
            return jsonify({"error": f"Database update error: {e}"}), 500
        finally:
            con.close()


@projects_bp.route('/projects/edit/<project_id>/delete', methods=['POST'])
def delete_project(project_id):
    if not is_logged_in():
        print_unauth('Delete project')
        return redirect('/login?redirect-path=/projects/edit')
        
    con = sqlite3.connect('databases/project-list.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM projects WHERE project_id=?', (project_id,))
        con.commit()
        print_update_db('Projects', f'Project {project_id} deleted')
    except Exception as e:
        print_error('Failed to delete project', str(e), f'project_id={project_id}')
    finally:
        con.close()
        
    return redirect('/projects/edit')


# ==========================================
# ASSET / DATA SERVING ROUTES
# ==========================================

@projects_bp.route('/projects/<dir_name>/thumbnail', methods=['GET'])
def serve_thumbnail_image(dir_name):
    directory = os.path.join(current_app.root_path, 'projects', dir_name)
    fallback_path = os.path.join(current_app.root_path, 'project-fallback-images', f'{dir_name}.webp')
    
    if not os.path.isdir(directory):
        if os.path.exists(fallback_path):
            return send_file(path_or_file=fallback_path)
        return serve_error_image()

    path = os.path.join(directory, 'thumbnail.webp')
    if os.path.exists(path):
        return send_file(path_or_file=path)
    elif os.path.exists(fallback_path):
        return send_file(path_or_file=fallback_path)
    else:
        return serve_error_image()


@projects_bp.route('/projects/<dir_name>/img/<img_name>', methods=['GET'])
def serve_project_image(dir_name, img_name):
    img_name_webp = img_name.split('.')[0] + '.webp'
    directory = os.path.join(current_app.root_path, 'projects', dir_name, 'img')
    file_path = os.path.join(directory, img_name_webp)
    
    if not os.path.exists(file_path):
        return serve_error_image()
    return send_from_directory(directory, img_name_webp)


@projects_bp.route('/projects/edit/<dir_name>/download', methods=['GET'])
def serve_project_zip(dir_name):
    if not is_logged_in():
        print_unauth('Download project zip')
        return redirect('/login?redirect-path=projects/edit')
        
    directory = os.path.join('projects', dir_name)
    filename = 'project.zip'
    
    if not os.path.exists(directory):
        return abort(404)
        
    if not os.path.exists(os.path.join(directory, filename)):
        try:
            make_archive(os.path.join(directory, 'project'), 'zip', directory)
        except Exception as e:
            print_error('Could not make project archive file', str(e), f'dir={dir_name}')
            return abort(500)
            
    if os.path.exists(os.path.join(directory, filename)):
        return send_from_directory(directory, filename, as_attachment=True)
    else:
        return abort(500)