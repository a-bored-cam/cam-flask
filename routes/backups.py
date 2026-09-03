import os
import shutil
import sqlite3
from datetime import datetime

from flask import Blueprint, redirect, render_template, current_app, request
from colorama import Fore

from config import BACKUPS_DIR, BACKED_UP_DIRS, API_KEY
from utils import (
    is_logged_in, 
    print_unauth, 
    print_error, 
    print_warning, 
    format_bytes, 
    get_folder_size, 
    print_update_db, 
    print_backup,
    remake_all_project_html_files
)

backups_bp = Blueprint('backups', __name__)

# ==========================================
# DATABASE & HELPER FUNCTIONS
# ==========================================

def get_db_connection():
    """Returns a connection to the backup history database with row_factory enabled."""
    con = sqlite3.connect('databases/backup-history.db')
    con.row_factory = sqlite3.Row  
    return con


def clean_backups():
    """
    Syncs the database with the filesystem. 
    Removes DB entries if the backup folder is missing, and removes folders if the DB entry is missing.
    """
    con = get_db_connection()
    cur = con.cursor()
    timestamps_in_db = []
    try:
        res = cur.execute('SELECT * FROM backups')
        raw_backups = res.fetchall()
        
        ids_to_delete = []

        for raw_backup in raw_backups:
            timestamp = raw_backup['timestamp']
            timestamps_in_db.append(timestamp)
            
            backup_folder_path = os.path.join(BACKUPS_DIR, timestamp)
            if timestamp and not os.path.exists(backup_folder_path):
                ids_to_delete.append(raw_backup['id'])

        for _id in ids_to_delete:
            cur.execute('DELETE FROM backups WHERE id=?', (_id,))
        
        con.commit()
    except Exception as e:
        print_error('Error during backup database cleaning', str(e))
    finally:
        con.close()

    # Perform File System cleanups safely after DB connection is closed
    if os.path.exists(BACKUPS_DIR):
        for backup_dir_timestamp in os.listdir(BACKUPS_DIR):
            folder_path = os.path.join(BACKUPS_DIR, backup_dir_timestamp)
            if not os.path.isdir(folder_path):
                continue
                
            if backup_dir_timestamp not in timestamps_in_db:
                try:
                    shutil.rmtree(folder_path)
                except Exception as e:
                    print_error(f'Error cleaning up unindexed backup folder {backup_dir_timestamp}', str(e))


def create_backup(backup_location=BACKUPS_DIR, dir_to_backup=None, save_to_db=True, notes='', return_status=False):
    """
    Creates a full backup of all tracked system directories. 
    Handles its own DB connections safely to avoid long-lived locks.
    """
    clean_backups()

    backup_size = 0
    timestamp = datetime.now().strftime('%Y-%m-%d %H-%M-%S')
    backup_path = os.path.join(backup_location, timestamp)
    
    # --- STEP 1: COPY FILES (No DB Connection Open during IO) ---
    for path in BACKED_UP_DIRS:
        if dir_to_backup:
            current_path = os.path.join(dir_to_backup, path)
        else:
            current_path = path

        if os.path.exists(current_path):
            folder_size = get_folder_size(current_path)
            backup_size += folder_size

            new_path = os.path.join(backup_path, path)
            try:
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

    print_backup('BACKUP CREATED', f'[{backup_path}] [{format_bytes(backup_size)}]')
    
    if return_status:
        return True
    else:
        return backup_path, timestamp


# ==========================================
# ROUTES
# ==========================================

@backups_bp.route('/backups', methods=['GET'])
def serve_backups_page():
    if not is_logged_in():
        print_unauth('Access edit backups')
        return redirect('/login?redirect-path=/backups')

    clean_backups()

    # Clear temp folder if it exists from previous attempts
    if os.path.exists('temp-backup'):
        try:
            shutil.rmtree('temp-backup')
        except Exception as e:
            print_error('Error deleting temp-backup folder', str(e))

    con = get_db_connection()
    try:
        res = con.cursor().execute('SELECT * FROM backups ORDER BY id DESC')
        raw_backups = res.fetchall()
    except Exception as e:
        print_error('Failed to fetch backup history', str(e))
        raw_backups = []
    finally:
        con.close()

    total_size = 0
    backups = []
    for raw_backup in raw_backups:
        b_size = int(raw_backup['backup_size'])
        total_size += b_size
        
        try:
            formatted_time = datetime.strptime(raw_backup['timestamp'], '%Y-%m-%d %H-%M-%S').strftime('%m/%d/%y %I:%M:%S %p')
        except ValueError:
            formatted_time = raw_backup['timestamp']

        backups.append({
            'id': raw_backup['id'],
            'timestamp': formatted_time,
            'backup_size': format_bytes(b_size),
            'notes': raw_backup['notes']
        })

    return render_template(os.path.join('admin', 'edit-backups.html'), backups=backups, title='Edit Backups', total=format_bytes(total_size, 1))


@backups_bp.route('/backups/new', methods=['POST'])
def new_backup():
    if not is_logged_in():
        print_unauth('New backup')
        return redirect('/login?redirect-path=/backups')

    create_backup() 
    return redirect('/backups')


@backups_bp.route('/backups/new/weekly', methods=['GET'])
def new_weekly_backup():
    if not is_logged_in() and request.headers.get('X-API-Key') != API_KEY: # Note: API_KEY is imported or checked via config
        print_unauth('New weekly backup')
        return 'nope', 401

    if create_backup(notes='Weekly save', return_status=True):
        return 'ok', 200
    else:
        return 'backup creation failed D:', 500


@backups_bp.route('/backups/<id>/delete', methods=['POST'])
def delete_backup(id):
    if not is_logged_in():
        print_unauth('Delete backups')
        return redirect('/login?redirect-path=/backups')

    # 1. Fetch timestamp info
    con = get_db_connection()
    cur = con.cursor()
    try:
        res = cur.execute('SELECT timestamp FROM backups WHERE id=?', (id,))
        row = res.fetchone()
    finally:
        con.close()

    if row:
        timestamp = row['timestamp']
        backup_path = os.path.join(BACKUPS_DIR, timestamp)

        # 2. Delete Physical Files
        try:
            if os.path.exists(backup_path):
                shutil.rmtree(backup_path)
        except Exception as e:
            print_error('Error when deleting physical backup folder', str(e), backup_path)

        # 3. Delete DB Entry
        con = get_db_connection()
        try:
            con.cursor().execute('DELETE FROM backups WHERE id=?', (id,))
            con.commit()
        except Exception as e:
            print_error('Failed to delete backup entry from database', str(e), f'id={id}')
        finally:
            con.close()
            
        current_app.logger.info(f'{Fore.LIGHTCYAN_EX}BACKUP DELETED{Fore.RESET} - [{backup_path}]{Fore.RESET}')

    return redirect('/backups')


@backups_bp.route('/backups/<id>/restore', methods=['POST'])
def restore_to_backup(id):
    if not is_logged_in():
        print_unauth('Restore to backup')
        return redirect('/login?redirect-path=/backups')

    # --- 1. Get Target Backup Info ---
    con = get_db_connection()
    try:
        res = con.cursor().execute('SELECT timestamp FROM backups WHERE id=?', (id,))
        row = res.fetchone()
    finally:
        con.close()

    if not row:
        print_error('Backup restore failed', f'Backup ID {id} not found.')
        return redirect('/backups')

    target_timestamp = row['timestamp']
    restore_source_path = os.path.join(BACKUPS_DIR, target_timestamp)

    if not os.path.exists(restore_source_path):
        print_error('Backup restore failed', f'Source directory missing: {restore_source_path}')
        return redirect('/backups')

    # --- 2. Create "Pre-Restore" Snapshot ---
    temp_backup_dir = 'temp-backup'
    if os.path.exists(temp_backup_dir):
        shutil.rmtree(temp_backup_dir, ignore_errors=True) 
        
    temp_backup_path_timestamp, _ = create_backup(backup_location=temp_backup_dir, save_to_db=False, return_status=False) # type: ignore


    # --- 3. SAFETY: Preserve Current Backup History DB ---
    db_file_path = 'databases/backup-history.db'
    preserved_db_path = 'temp-backup-history.db.save'
    try:
        shutil.copy2(db_file_path, preserved_db_path)
    except Exception as e:
        print_error('Failed to preserve backup history DB during restore', str(e))
        return redirect('/backups')

    # --- 4. Restore Files ---
    for path in BACKED_UP_DIRS:
        source_path = os.path.join(restore_source_path, path)
        destination_path = path 

        if os.path.exists(source_path):
            if os.path.exists(destination_path):
                try:
                    shutil.rmtree(destination_path)
                except Exception as e:
                    print_warning(f'Skipping live path deletion for {destination_path}', str(e))
                    continue
            
            try:
                shutil.copytree(source_path, destination_path)
            except Exception as e:
                print_error(f'Restore failed for directory tree {path}', str(e))
        else:
            print_warning('Backup archive missing tracked folder', f'path={source_path}')

    # --- 5. SAFETY: Put Preserved History DB Back ---
    try:
        if os.path.exists(preserved_db_path):
            shutil.move(preserved_db_path, db_file_path)
    except Exception as e:
        print_error('Failed to restore preserved history database', str(e))

    # --- 6. Archive Snapshot & APPEND Note to Log ---
    day_formatted = datetime.now().strftime('%Y-%m-%d')
    
    create_backup(
        dir_to_backup=temp_backup_path_timestamp, 
        notes=f'Pre-restore on {day_formatted}',
        save_to_db=True
    )

    # Update note on the backup we just restored FROM
    con = get_db_connection()
    try:
        cur = con.cursor()
        cur.execute('SELECT notes FROM backups WHERE timestamp = ?', (target_timestamp,))
        note_row = cur.fetchone()
        current_note = note_row['notes'] if note_row and note_row['notes'] else ""
        
        new_note_part = f"Restored on {day_formatted}"
        if new_note_part not in current_note:
            final_note = f"{current_note} | {new_note_part}" if current_note else new_note_part
            cur.execute('UPDATE backups SET notes = ? WHERE timestamp = ?', (final_note, target_timestamp))
            con.commit()
    except Exception as e:
        print_error('Failed to update restore note on backup entry', str(e))
    finally:
        con.close()

    # Clean up temp files
    if os.path.exists(temp_backup_dir):
        try:
            shutil.rmtree(temp_backup_dir)
        except Exception as e:
            print_error('Error cleaning up temp-backup folder after restore', str(e))

    current_app.logger.info(f'{Fore.LIGHTCYAN_EX}BACKUP RESTORED{Fore.RESET} - [{restore_source_path}]{Fore.RESET}')

    # Regenerate templates/html files since project files were restored
    remake_all_project_html_files()

    return redirect('/backups')