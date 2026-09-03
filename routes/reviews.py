import os
import io
import json
import shutil
import sqlite3
import glob

from flask import Blueprint, request, render_template, redirect, jsonify, current_app, send_from_directory
from werkzeug.utils import secure_filename
import ebookmeta

from config import ALLOWED_IMG_EXTENSIONS, COVER_CACHE_DIR, BOOK_DIR
from utils import (
    is_logged_in, 
    print_public_page_visit, 
    print_info, 
    print_unauth, 
    print_update_db, 
    print_error, 
    optimize_and_save_image,
    serve_error_image
)

reviews_bp = Blueprint('reviews', __name__)

# ==========================================
# PUBLIC ROUTES
# ==========================================

@reviews_bp.route('/reviews', methods=['GET'])
def serve_reviews():
    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM reviews WHERE NOT display_order = 0 ORDER BY display_order DESC')
        raw_reviews = res.fetchall()
    except Exception as e:
        print_error('Failed to fetch reviews for public page', str(e))
        raw_reviews = []
    finally:
        con.close()

    reviews = []
    for raw_review in raw_reviews:
        reviews.append({
            'review_id': raw_review[0],
            'content_title': raw_review[2],
            'content_desc': raw_review[3],
            'review_text': raw_review[4]
        })
        
    print_public_page_visit('Reviews', request.path)
    current_app.logger.info(f'Reviews page loaded with {len(reviews)} reviews')
    return render_template(os.path.join('other', 'reviews', 'reviews.html'), title='Reviews', reviews=reviews)


# ==========================================
# ADMIN / EDIT ROUTES
# ==========================================

@reviews_bp.route('/reviews/edit', methods=['GET'])
def serve_edit_reviews_list():
    if not is_logged_in():
        print_unauth('Access edit reviews')
        return redirect('/login?redirect-path=reviews/edit')

    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('SELECT * FROM reviews')
        raw_reviews = res.fetchall()
    except Exception as e:
        print_error('Failed to fetch reviews for edit page', str(e))
        raw_reviews = []
    finally:
        con.close()
        
    reviews = []
    for raw_review in raw_reviews:
        # Check for any allowed image extension for this review
        has_image = False
        for ext in ALLOWED_IMG_EXTENSIONS:
            image_path = os.path.join('review-images', f'review_{raw_review[0]}{ext}')
            if os.path.exists(image_path):
                has_image = True
                break

        reviews.append({
            'review_id': raw_review[0],
            'display_order': raw_review[1],
            'content_title': raw_review[2],
            'content_desc': raw_review[3],
            'review_text': raw_review[4],
            'has_image': has_image
        })

    return render_template(os.path.join('other', 'reviews', 'edit-reviews-list.html'), title='Edit Reviews', reviews=reviews)


@reviews_bp.route('/reviews/edit/<review_info>/update', methods=['POST'])
def update_reviews(review_info):
    if not is_logged_in():
        return jsonify({"error": "Unauthorized"}), 401
        
    try:
        # Expected format: mode-review_id-column_name
        info = str(review_info).split('-')
        if len(info) != 3:
            return jsonify({
                "error": "Invalid review_info format",
                "info_received": review_info
            }), 400

        mode, review_id, column_name = info[0], info[1], info[2]
    except Exception as e:
        return jsonify({"error": "Failed to parse review_info", "details": str(e)}), 400

    # --- IMAGE UPLOAD LOGIC ---
    if column_name == 'review_image':
        if 'file' not in request.files or not request.files['file'].filename:
            return jsonify({"error": "No file selected"}), 400
            
        file = request.files['file']
        extension = file.filename.split('.')[-1]
        review_base_name = f'review_{review_id}'
        filename = secure_filename(f'{review_base_name}.{extension}')
        save_path = os.path.join('review-images', filename)
        
        # Ensure review-images directory exists
        os.makedirs('review-images', exist_ok=True)
        
        # Clean up any existing images for this review before saving the new one
        for existing_file in os.listdir('review-images'):
            if existing_file.startswith(review_base_name + '.'):
                try:
                    os.remove(os.path.join('review-images', existing_file))
                except Exception as e:
                    print_error('Error removing existing review img', str(e), existing_file)

        try:
            optimize_and_save_image(file, save_path)
            return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
        except Exception as e:
            print_error('Failed to save review image', str(e), filename)
            return jsonify({"error": f"Failed to save file: {str(e)}"}), 500

    # --- DATABASE TEXT/DATA UPDATE LOGIC ---
    else:
        try:
            value = request.get_json(force=True)
        except Exception:
            raw = request.get_data(as_text=True)
            try:
                value = json.loads(raw) if raw else {}
            except Exception:
                return jsonify({"error": "Invalid JSON data"}), 400

        allowed_cols = {'display_order', 'content_title', 'content_desc', 'review_text'}
        if column_name not in allowed_cols:
            return jsonify({"error": "Invalid column"}), 400

        new_value = value.get('value', None)

        con = sqlite3.connect('databases/review-list.db')
        cur = con.cursor()
        try:
            res = cur.execute(f'UPDATE reviews SET {column_name} = ? WHERE review_id = ?', (new_value, review_id))
            con.commit()
            
            if res.rowcount == 0:
                return jsonify({"error": "Review ID not found"}), 404
                
            print_update_db('Reviews', column_name)
            return jsonify({
                "message": f"Column '{column_name}' updated successfully!",
                "column_name": column_name.replace('_', ' ').capitalize()
            }), 200
        except Exception as e:
            print_error('Database update error for review', str(e), f'id={review_id}')
            return jsonify({"error": f"Database update error: {e}"}), 500
        finally:
            con.close()


@reviews_bp.route('/reviews/edit/new-review', methods=['POST'])
def add_review():
    if not is_logged_in():
        print_unauth('Add review')
        return redirect('/login?redirect-path=/reviews/edit')
        
    form = request.form
    try:
        display_order = form.get('display_order')
        content_title = form.get('content_title')
        content_desc = form.get('content_desc')
        review_text = form.get('review_text')
        
        # image_filename usually corresponds to an eBook filename linked to this review
        book_filename = str(form.get('image_filename'))
    except Exception as e:
        print_error('Failed to parse new review form data', str(e))
        return redirect('/reviews/edit')
        
    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()
    try:
        res = cur.execute('''
            INSERT INTO reviews (display_order, content_title, content_desc, review_text) 
            VALUES (?, ?, ?, ?)
        ''', (display_order, content_title, content_desc, review_text))
        con.commit()
        review_id = res.lastrowid
        print_update_db('Reviews', f'Review created (ID: {review_id})')
    except Exception as e:
        print_error('Database update error on new review', str(e))
        con.close()
        return redirect('/reviews/edit')
    finally:
        # Close DB connection immediately before doing heavy IO/Image processing
        con.close()

    # --- IMAGE IMPORT LOGIC ---
    # Attempts to grab the cover image from the eBook system if a filename was provided
    if book_filename and book_filename != "None":
        os.makedirs('review-images', exist_ok=True)
        book_img_filename = book_filename + '.webp'
        book_img_path = os.path.join(COVER_CACHE_DIR, book_img_filename)
        
        target_filename = f'review_{review_id}.jpg'
        target_path = os.path.join('review-images', target_filename)

        # 1. Try to pull from the pre-rendered WebP cache
        if os.path.exists(book_img_path):
            try:
                shutil.copy(book_img_path, target_path)
            except Exception as e:
                print_error('Failed to copy cached cover for review', str(e), target_path)
                
        # 2. If not in cache, try to extract metadata directly from the source eBook
        elif not os.path.exists(target_path):
            try:
                source_book_path = os.path.join(BOOK_DIR, book_filename)
                if os.path.exists(source_book_path):
                    meta = ebookmeta.get_metadata(source_book_path) 
                    
                    if meta and meta.cover_image_data:
                        image_stream = io.BytesIO(meta.cover_image_data)
                        optimize_and_save_image(
                            image_input=image_stream, 
                            target_path=target_path,
                            max_size=(600, 800)
                        )
            except Exception as e:
                # Silently pass - it's acceptable for a review to not have an image
                pass

    return redirect('/reviews/edit')


@reviews_bp.route('/reviews/edit/<review_id>/delete', methods=['POST'])
def delete_review(review_id):
    if not is_logged_in():
        print_unauth('Delete review')
        return redirect('/login?redirect-path=/reviews/edit')
        
    con = sqlite3.connect('databases/review-list.db')
    cur = con.cursor()
    try:
        cur.execute('DELETE FROM reviews WHERE review_id=?', (review_id,))
        con.commit()
        print_update_db('Reviews', f'Review {review_id} deleted')
    except Exception as e:
        print_error('Failed to delete review', str(e), f'review_id={review_id}')
    finally:
        con.close()
        
    # Safely clean up associated image files
    for ext in ALLOWED_IMG_EXTENSIONS:
        image_path = os.path.join('review-images', f'review_{review_id}{ext}')
        if os.path.exists(image_path):
            try:
                os.remove(image_path)
            except Exception as e:
                print_error('Failed to delete orphaned review image', str(e), image_path)
        
    return redirect('/reviews/edit')

# static
@reviews_bp.route('/review-images/<image_name>', methods=['GET'])
def serve_other_image(image_name):
    directory = os.path.join(current_app.root_path, 'review-images')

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