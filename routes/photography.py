import os
import io
import json
import sqlite3
from datetime import datetime

from flask import Blueprint, request, render_template, redirect, jsonify, abort, current_app, send_from_directory
from werkzeug.utils import secure_filename
from PIL import Image

from config import IMAGE_DIR, ALLOWED_IMG_EXTENSIONS
from utils import (
    is_logged_in, 
    print_public_page_visit, 
    print_info, 
    print_warning,
    print_unauth, 
    print_update_db, 
    print_error, 
    format_bytes,
    format_shutter_speed,
    optimize_and_save_image,
    serve_error_image
)

photography_bp = Blueprint('photography', __name__)

# ==========================================
# EXIF CONSTANTS
# ==========================================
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


# ==========================================
# PUBLIC ROUTES
# ==========================================

@photography_bp.route('/photography', methods=['GET'])
def serve_photography():
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM collections ORDER BY display_order')
        raw_collections = res.fetchall()
    except Exception as e:
        print_error('Failed to fetch photography collections', str(e))
        raw_collections = []


    collections = []
    for collection in raw_collections:
        # Exclude hidden collections (display_order == 0)
        if collection[1] != 0:
            collections.append({
                'id': collection[0],
                'display_order': collection[1],
                'url_title': collection[2],
                'title': collection[3],
                'thumbnail_id': collection[4],
            })




    con.close()

    print_public_page_visit('Photography', request.path)
    return render_template(os.path.join('portfolio', 'photography', 'photography.html'), collections=collections, title='Photography')


@photography_bp.route('/photography/<url_title>', methods=['GET'])
def serve_photography_collection(url_title):
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM collections WHERE url_title=?', (url_title,))
        raw_collection = res.fetchone()

        if not raw_collection:
            abort(404)

        collection = {
                'id': raw_collection[0],
                'display_order': raw_collection[1],
                'url_title': raw_collection[2],
                'title': raw_collection[3],
                'thumbnail_id': raw_collection[4],
                'type': raw_collection[5]
            }

        if collection['type'] == 'basic':
            res_images = cur.execute('SELECT image_id FROM collection_images WHERE collection_id=?', (collection['id'],))
            image_data = res_images.fetchall()
            # Flatten the list of tuples [(1,), (2,)] into a clean list of IDs [1, 2]
            images = [row[0] for row in image_data]

            rows = []

        elif collection['type'] == 'custom':
            rows, images = [], []
            raw_rows = cur.execute('SELECT * FROM custom_collection_rows WHERE collection_id=? ORDER BY display_order', (collection['id'],))

            for raw_row in raw_rows:
                rows.append({
                    'row_id': raw_row[0],
                    'collection_id': raw_row[1],
                    'display_order': raw_row[2],
                    'row_type': raw_row[3],
                    'image1_id': raw_row[4],
                    'image2_id': raw_row[5],
                    'image3_id': raw_row[6],
                    'forced_height': raw_row[7],
                    'margin_px': raw_row[8],
                    'text_title': raw_row[9],
                    'text_body': raw_row[10],
                })
            print(rows)
        else:
            rows, images = [], []



    except Exception as e:
        print_error(f'Failed to fetch specific collection: {url_title}', str(e))
        abort(500)
    finally:
        con.close()

    print_public_page_visit(f"Photography Collection ({collection['title']})", request.path)

    return render_template(
        os.path.join('portfolio', 'photography', 'photography-collection.html'),
        images=images,
        rows=rows,
        collection=collection,
        title=collection['title']
    )


# ==========================================
# ASSET SERVING ROUTES
# ==========================================

# We add a second @route decorator with a default value to catch trailing slashes / blank IDs
@photography_bp.route('/photography/raw-image/', defaults={'image_id': ''})
@photography_bp.route('/photography/raw-image/<image_id>')
def serve_photography_image(image_id):
    if not image_id or not os.path.isdir(IMAGE_DIR):
        return serve_error_image()

    safe_id = secure_filename(str(image_id))
    found_filename = f'{safe_id}.webp'
    file_path = os.path.join(IMAGE_DIR, found_filename)

    if os.path.exists(file_path):
        return send_from_directory(IMAGE_DIR, found_filename)
    else:
        return serve_error_image()


@photography_bp.route('/photography/raw-image//full-qual', defaults={'image_id': ''})
@photography_bp.route('/photography/raw-image/<image_id>/full-qual')
def serve_photography_image_full_qual(image_id):
    if not image_id or not os.path.isdir(IMAGE_DIR):
        return serve_error_image()

    safe_id = secure_filename(str(image_id))
    found_filename = f'{safe_id}_high-res.webp'
    file_path = os.path.join(IMAGE_DIR, found_filename)

    if os.path.exists(file_path):
        return send_from_directory(IMAGE_DIR, found_filename)
    else:
        return serve_error_image()

@photography_bp.route('/photography/raw-image//thumb', defaults={'image_id': ''})
@photography_bp.route('/photography/raw-image/<image_id>/thumb')
def serve_photography_image_thumb(image_id):
    if not image_id or not os.path.isdir(IMAGE_DIR):
        return serve_error_image()

    safe_id = secure_filename(str(image_id))
    found_filename = f'{safe_id}_thumb.webp'
    file_path = os.path.join(IMAGE_DIR, found_filename)

    if os.path.exists(file_path):
        return send_from_directory(IMAGE_DIR, found_filename)
    else:
        return serve_error_image()



# ==========================================
# ADMIN / EDIT ROUTES
# ==========================================

@photography_bp.route('/photography/edit', methods=['GET'])
def serve_edit_photography():
    if not is_logged_in():
        print_unauth('Access edit photography')
        return redirect('/login?redirect-path=/photography/edit')

    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        raw_collections = cur.execute('SELECT * FROM collections').fetchall()
        raw_images = cur.execute('SELECT * FROM images').fetchall()
        raw_collection_images = cur.execute('SELECT * FROM collection_images').fetchall()
    except Exception as e:
        print_error('Failed to fetch DB data for photography editor', str(e))
        raw_collections, raw_images, raw_collection_images = [], [], []
    finally:
        con.close()

    # Map collections for easy counting
    collections = []
    for collection in raw_collections:
        collections.append({
            'id': collection[0],
            'display_order': collection[1],
            'url_title': collection[2],
            'title': collection[3],
            'thumbnail_id': collection[4],
            'image_count': 0,
            'type': collection[5]
        })

    images = []
    for image in raw_images:
        image_id = image[0]
        
        # Find which collections this image belongs to
        current_collections = [ci[1] for ci in raw_collection_images if ci[0] == image_id]
        
        # Increment the count on the collections array
        for col in collections:
            if col['id'] in current_collections:
                col['image_count'] += 1

        images.append({
            'id': image_id,
            'datetime': datetime.strptime(image[1], '%Y-%m-%d %H:%M:%S').strftime('%b %d, %Y %I:%M:%S %p') if image[1] else '',
            'res': f'{image[2]}x{image[3]}',
            'size': format_bytes(image[4], 1),
            'has_cam_info': bool(image[5]),
            'camera_model': image[5],
            'focal_length': image[6],
            'aperture': round(image[7], 1) if image[7] else None,
            'shutter_speed': format_shutter_speed(image[8]),
            'ISO': image[9],
            'lens': image[10],
            'current_collections': current_collections,
            'full_qual_url': f'/photography/raw-image/{image_id}/full-qual'
        })

    return render_template(os.path.join('portfolio', 'photography', 'edit-photography.html'), images=images, collections=collections, title='Edit Photography')


@photography_bp.route('/photography/edit/custom-collection/<collection_id>')
def serve_edit_custom_collection(collection_id):
    if not is_logged_in():
        print_unauth('Access edit photography')
        return redirect(f'/login?redirect-path=/photography/edit/custom-collection/{collection_id}')

    if not collection_id.isdigit():
        return abort(404)

    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()

    try:
        raw_collection = cur.execute('SELECT * FROM collections WHERE collection_id = ?', (collection_id,)).fetchone()
        raw_rows = cur.execute('SELECT * FROM custom_collection_rows WHERE collection_id = ? ORDER BY display_order ASC', (collection_id,)).fetchall()
    except Exception as e:
        print_error('Failed to fetch DB data for photography editor', str(e))
        return abort(500)
    finally:
        con.close()

    # Map collections for easy counting
    collection = {
        'id': raw_collection[0],
        'display_order': raw_collection[1],
        'url_title': raw_collection[2],
        'title': raw_collection[3],
        'thumbnail_id': raw_collection[4],
        'image_count': 0,
        'type': raw_collection[5]
    }
    print(f'searched for rows w collection id {collection_id}, got {raw_rows}')


    rows = []
    for raw_row in raw_rows:
        rows.append({
            'id': raw_row[0],
            'collection_id': raw_row[1],
            'display_order': raw_row[2],
            'type': raw_row[3],
            'image1_id': raw_row[4],
            'image2_id': raw_row[5],
            'image3_id': raw_row[6],
            'forced_height': raw_row[7],
            'margin_px': raw_row[8],
            'text_title': raw_row[9],
            'text_body': raw_row[10],
        })
    print(rows)

    return render_template(os.path.join('portfolio', 'photography', 'edit-custom-collection.html'), collection=collection, rows=rows, title='Edit Custom Collection')




@photography_bp.route('/photography/edit/new/custom-collection-row/<collection_id>', methods=['POST'])
def add_custom_collection_row(collection_id):
    if not is_logged_in():
        print_unauth('Add custom collection row')
        return redirect('/login?redirect-path=/photography/edit')
        
    form = request.form
    try:
        type = form.get('row_type')
    except Exception as e:
        print_error('Failed to parse collection form', str(e))
        return redirect(f'/photography/edit/custom-collection/{collection_id}')

        
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()

    try:
        cur.execute('SELECT display_order FROM custom_collection_rows WHERE collection_id=?', (collection_id,))
        res = cur.fetchall()
    except Exception as e:
        print_error('Failed to insert new collection (getting other display orders)', str(e))
        return redirect(f'/photography/edit/custom-collection/{collection_id}') # yeah didn't work but whatever

    m = 0
    for d in res:
        disp = d[0]
        if disp is None: continue

        m = max(disp, m)

    display_order = m + 1

    try:
        cur.execute('INSERT INTO custom_collection_rows (collection_id, row_type, display_order) VALUES (?, ?, ?)', 
                    (collection_id, type, display_order))
        con.commit()
        print_update_db('Photography', 'Created collection row')
    except Exception as e:
        print_error('Failed to insert new collection', str(e))
    finally:
        con.close()

    return redirect(f'/photography/edit/custom-collection/{collection_id}')


@photography_bp.route('/photography/edit/reorder-custom-collection/<row_id>/<direction>')
def reorder_custom_collection(row_id, direction):
    if not is_logged_in():
        print_unauth('Reorder custom collection row')
        return redirect('/login?redirect-path=/photography/edit')

    if direction not in ['up', 'down']:
        return abort(404)

    # Using the 'with' context manager automatically handles closing the connection
    with sqlite3.connect('databases/photography.db') as con:
        cur = con.cursor()

        try:
            # 1. Get the current row's collection_id AND display_order simultaneously
            cur.execute('SELECT collection_id, display_order FROM custom_collection_rows WHERE row_id=?', (row_id,))
            res = cur.fetchone()
            
            if not res:
                return abort(404)
            
            collection_id, current_disp_order = res

            # 2. Find the row to swap with based on display_order
            # Note: This assumes a smaller display_order means "higher up" visually (e.g., 1 is top, 2 is below it).
            # If your UI is the opposite, simply swap the '<' and '>' operators.
            if direction == 'up':
                cur.execute('''
                    SELECT row_id, display_order FROM custom_collection_rows 
                    WHERE collection_id=? AND display_order < ? 
                    ORDER BY display_order DESC LIMIT 1
                ''', (collection_id, current_disp_order))
            else: # down
                cur.execute('''
                    SELECT row_id, display_order FROM custom_collection_rows 
                    WHERE collection_id=? AND display_order > ? 
                    ORDER BY display_order ASC LIMIT 1
                ''', (collection_id, current_disp_order))

            other_row_res = cur.fetchone()

            # If no result, it means it's already at the absolute top or bottom
            if not other_row_res:
                return redirect(f'/photography/edit/custom-collection/{collection_id}')
            
            other_row_id, other_disp_order = other_row_res

            # 3. Perform the swap
            cur.execute('UPDATE custom_collection_rows SET display_order = ? WHERE row_id = ?', (other_disp_order, row_id))
            cur.execute('UPDATE custom_collection_rows SET display_order = ? WHERE row_id = ?', (current_disp_order, other_row_id))

            # 4. Save the transaction to the database
            con.commit()

        except Exception as e:
            print_error('Failed to reorder cc rows', str(e))
            # con.rollback() happens automatically if an exception is thrown inside the 'with' block
            return redirect('/photography/edit')

    return redirect(f'/photography/edit/custom-collection/{collection_id}')


@photography_bp.route('/photography/edit/update/<collection_info>', methods=['POST'])
def update_collections(collection_info):
    if not is_logged_in():
        return jsonify({"error": "Unauthorized"}), 401
        
    try:
        info = str(collection_info).split('-')
        if len(info) != 3:
            return jsonify({"error": "Invalid target format"}), 400
        mode, record_id, column_name = info[0], info[1], info[2]
    except Exception as e:
        return jsonify({"error": "Failed to parse info", "details": str(e)}), 400
        
    try:
        value = request.get_json(force=True)
    except Exception:
        raw = request.get_data(as_text=True)
        try:
            value = json.loads(raw) if raw else {}
        except Exception:
            return jsonify({"error": "Invalid JSON data"}), 400
            
    new_value = value.get('value', None)
    if new_value is None:
        return jsonify({"error": "Missing value in request"}), 400

    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        # MODE 'c': Standard collection text/metadata update
        if mode == 'c':
            allowed_cols = {'display_order', 'url_title', 'collection_title', 'collection_type', 'thumbnail_image_id', 'type'}
            if column_name not in allowed_cols:
                return jsonify({"error": "Invalid column"}), 400

            res = cur.execute(f'UPDATE collections SET {column_name} = ? WHERE collection_id = ?', (new_value, record_id))
            con.commit()
            
            if res.rowcount == 0:
                return jsonify({"error": "Collection ID not found"}), 404
                
            print_update_db('Photography (Collections)', column_name)
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200

        # MODE 'ic': Image-to-Collection relationship mapping (checkbox toggles)
        elif mode == 'ic':
            image_id = record_id
            collection_id = column_name

            if new_value == 'true':
                cur.execute('INSERT INTO collection_images (image_id, collection_id) VALUES (?, ?)', (image_id, collection_id))
                con.commit()
                print_update_db('Photography (Collections)', f'Linked img {image_id} to col {collection_id}')
                return jsonify({"message": "Connection added successfully!", "column_name": "Connections"}), 200
                
            elif new_value == 'false':
                cur.execute('DELETE FROM collection_images WHERE collection_id=? AND image_id=?', (collection_id, image_id))
                con.commit()
                print_update_db('Photography (Collections)', f'Unlinked img {image_id} from col {collection_id}')
                return jsonify({"message": "Connection deleted successfully!", "column_name": "Connections"}), 200
                
            else:
                return jsonify({"error": f"Not a valid checkbox value ({new_value})"}), 400


        elif mode == 'ccr': # custom collection row update
            row_id = record_id
            allowed_cols = {'display_order', 'row_type', 'image1_id', 'image2_id', 'image3_id', 'forced_height', 'margin_px', 'text_title', 'text_body'}
            if column_name not in allowed_cols:
                return jsonify({"error": "Invalid column"}), 400

            if new_value == '':
                new_value = None

            res = cur.execute(f'UPDATE custom_collection_rows SET {column_name} = ? WHERE row_id = ?', (new_value, row_id))
            con.commit()
            
            if res.rowcount == 0:
                return jsonify({"error": "Row ID not found"}), 404
                
            print_update_db('Photography (Custom Collection Rows)', column_name)
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200
            

        else:
            return jsonify({"error": f"Not a valid mode ({mode})"}), 400

    except Exception as e:
        print_error('Database update error for photography', str(e))
        return jsonify({"error": f"Database update error: {e}"}), 500
    finally:
        con.close()


@photography_bp.route('/photography/edit/new/collections', methods=['POST'])
def add_collection():
    if not is_logged_in():
        print_unauth('Add collection')
        return redirect('/login?redirect-path=/photography/edit')
        
    form = request.form
    try:
        display_order = form.get('display_order')
        collection_title = str(form.get('collection_title')).strip()
        url_title = str(collection_title).replace(' ', '_').lower()
        thumbnail_image_id = form.get('thumbnail_image_id')
        c_type = form.get('type'.lower())
    except Exception as e:
        print_error('Failed to parse collection form', str(e))
        return redirect('/photography/edit')
        
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        cur.execute('INSERT INTO collections (display_order, url_title, collection_title, thumbnail_image_id, type) VALUES (?, ?, ?, ?, ?)', 
                    (display_order, url_title, collection_title, thumbnail_image_id, c_type))
        con.commit()
        print_update_db('Photography', f'Created collection: {collection_title}')
    except Exception as e:
        print_error('Failed to insert new collection', str(e))
    finally:
        con.close()

    return redirect('/photography/edit')


@photography_bp.route('/photography/edit/delete/collections/<collection_id>', methods=['POST'])
def delete_collection(collection_id):
    if not is_logged_in():
        print_unauth('Delete collection')
        return redirect('/login?redirect-path=/photography/edit')
        
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM collections WHERE collection_id=?', (collection_id,))
        con.commit()
        print_update_db('Photography (Collections)', f'Collection {collection_id} deleted')
    except Exception as e:
        print_error('Failed to delete collection from DB', str(e), f'id={collection_id}')
    finally:
        con.close()

    return redirect('/photography/edit')


@photography_bp.route('/photography/edit/delete/custom-collection-row/<row_id>', methods=['POST'])
def delete_custom_collection_row(row_id):
    if not is_logged_in():
        print_unauth('Delete custom collection row')
        return redirect('/login?redirect-path=/photography/edit')
        
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()

    try:
        cur.execute('SELECT collection_id FROM custom_collection_rows WHERE row_id=?', (row_id,))
        res = cur.fetchone()
        # print(res)
        collection_id = res[0]

    except Exception as e:
        print_error('Failed to insert new collection (getting collection id)', str(e))
        collection_id = None


    try:
        cur.execute('DELETE FROM custom_collection_rows WHERE row_id=?', (row_id,))
        con.commit()
        print_update_db('Photography (Custom Collection Rows)', f'Custom collection row {row_id} deleted')
    except Exception as e:
        print_error('Failed to delete custom collection row from DB', str(e), f'id={row_id}')
    finally:
        con.close()

    if collection_id is not None:
        return redirect(f'/photography/edit/custom-collection/{collection_id}')
    else:
        return redirect('/photography/edit')


@photography_bp.route('/photography/edit/delete/images/<image_id>', methods=['POST'])
def delete_image(image_id):
    if not is_logged_in():
        print_unauth('Delete photo')
        return redirect('/login?redirect-path=/photography/edit')
        
    con = sqlite3.connect('databases/photography.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM images WHERE image_id=?', (image_id,))
        cur.execute('DELETE FROM collection_images WHERE image_id=?', (image_id,))
        con.commit()
        print_update_db('Photography', f'Image {image_id} deleted from DB and mappings')
    except Exception as e:
        print_error('Failed to delete image references from DB', str(e), f'id={image_id}')
    finally:
        con.close()
        
    # Delete the physical WebP files
    try:
        os.remove(os.path.join(IMAGE_DIR, f'{image_id}.webp'))
        os.remove(os.path.join(IMAGE_DIR, f'{image_id}_high-res.webp'))
    except OSError as e:
        print_error('Error deleting physical image files', str(e), f'id={image_id}')

    return redirect('/photography/edit')


@photography_bp.route('/photography/edit/upload', methods=['POST'])
def upload_img():
    if not is_logged_in():
        return jsonify({"error": "Unauthorized"}), 401

    if not request.files:
        return jsonify({'error': 'No files in request'}), 400
        
    saved_images = []
    errors = []
    
    con = None
    try:
        con = sqlite3.connect('databases/photography.db')
        cur = con.cursor()
        
        for key in request.files.keys():
            for file in request.files.getlist(key):
                
                # Validation
                if not file or not file.filename:
                    continue
                    
                ext = file.filename.split('.')[-1].lower()
                if f'.{ext}' not in ALLOWED_IMG_EXTENSIONS:
                    errors.append(f"Skipped {file.filename}: Invalid extension")
                    continue

                # Initialize DB Defaults
                db_datetime, camera, lens, focal_length, aperture, shutter_speed, iso = None, None, None, None, None, None, None
                res_w, res_h, file_size = 0, 0, 0

                try:
                    # File Size Extraction
                    file.stream.seek(0, os.SEEK_END)
                    file_size = file.stream.tell()
                    file.stream.seek(0)

                    # EXIF Extraction via PIL
                    image = Image.open(file.stream)
                    res_w, res_h = image.size
                    exif = image.getexif()
                    
                    if exif:
                        camera = exif.get(TAG_MODEL)
                        date_str = exif.get(TAG_DATETIME)

                        sub_ifd = exif.get_ifd(TAG_EXIF_OFFSET)
                        if sub_ifd:
                            if sub_ifd.get(TAG_DATETIME_ORIG):
                                date_str = sub_ifd.get(TAG_DATETIME_ORIG)

                            focal_length = float(str(sub_ifd.get(TAG_FOCAL_LENGTH))) if sub_ifd.get(TAG_FOCAL_LENGTH) else None
                            aperture = float(str(sub_ifd.get(TAG_FNUMBER))) if sub_ifd.get(TAG_FNUMBER) else None
                            iso = int(str(sub_ifd.get(TAG_ISO))) if sub_ifd.get(TAG_ISO) else None
                            lens = str(sub_ifd.get(TAG_LENS_MODEL)) if sub_ifd.get(TAG_LENS_MODEL) else None
                            shutter_speed = float(str(sub_ifd.get(TAG_EXPTIME))) if sub_ifd.get(TAG_EXPTIME) else None

                        if date_str:
                            try:
                                db_datetime = datetime.strptime(str(date_str), '%Y:%m:%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')
                            except ValueError:
                                db_datetime = str(date_str)

                except Exception as e:
                    print_warning(f'Metadata warning for {file.filename}', str(e))
                
                # Reset stream position before saving to disk
                file.stream.seek(0)

                try:
                    # 1. Database Insertion
                    query = '''
                        INSERT INTO images 
                        (datetime, res_h, res_w, size, camera, focal_length, aperture, shutter_speed, iso, lens) 
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    '''
                    cur.execute(query, (db_datetime, res_h, res_w, file_size, camera, focal_length, aperture, shutter_speed, iso, lens))
                    image_id = cur.lastrowid
                    
                    # 2. File Optimization and Saving (3 Tiers)
                    
                    # Tier 1: Standard Web (2K - Max 2048px)
                    target_filename = str(image_id)
                    target_path = os.path.join(IMAGE_DIR, target_filename)
                    file.stream.seek(0) # Ensure stream is fresh for the helper
                    optimize_and_save_image(file, target_path, max_size=(2048, 2048), quality=85)

                    # Tier 2: High Res / Full Screen (4K - Max 3840px)
                    target_filename_hr = f'{str(image_id)}_high-res'
                    target_path_hr = os.path.join(IMAGE_DIR, target_filename_hr)
                    file.stream.seek(0)
                    # Quality 85-90 is indistinguishable from 100 for WebP on screen, but saves 60%+ file size
                    optimize_and_save_image(file, target_path_hr, max_size=(3840, 3840), quality=90) 
                    
                    # Tier 3: Mobile / Thumbnails (1K - Max 1024px)
                    target_filename_thumb = f'{str(image_id)}_thumb'
                    target_path_thumb = os.path.join(IMAGE_DIR, target_filename_thumb)
                    file.stream.seek(0)
                    optimize_and_save_image(file, target_path_thumb, max_size=(1024, 1024), quality=80)

                    # Commit this specific record
                    con.commit()
                    saved_images.append({'id': image_id, 'original_name': file.filename})

                except Exception as e:
                    print_error(f"Error saving processed image {file.filename}", str(e))
                    errors.append(f"Error processing {file.filename}: {str(e)}")

    except sqlite3.Error as db_err:
        print_error("Database connection error during batch image upload", str(db_err))
        return jsonify({'error': f"Database connection error: {str(db_err)}"}), 500
    finally:
        if con:
            con.close()
        
    return jsonify({
        'message': 'Upload process finished.',
        'uploaded': saved_images,
        'errors': errors
    }), 200