import os
from socket import gethostname

# files, dirs, etc
ALLOWED_IMG_EXTENSIONS = {'.webp', '.png', '.jpg', '.jpeg'}
ALLOWED_MD_EXTENSIONS = {'.md'}
ALLOWED_EBOOK_EXTENSIONS = {'.epub', '.mobi'}

host_name = gethostname().split('.')[0]
if host_name != 'raspberry-pi':
    host_name = 'camerons-air'

BOOK_DIRS = {'camerons-air': '/Users/cam/Books/Library/Books', 'raspberry-pi': '/home/cam/Books/Library/Books'}
TEMP_BOOK_DIRS = {'camerons-air': '/Users/cam/Books/Temp', 'raspberry-pi': '/home/cam/Books/Temp'}
METADATA_DIRS = {'camerons-air': '/Users/cam/Books/Metadata', 'raspberry-pi': '/home/cam/Books/Metadata'}
IMAGE_DIRS = {'camerons-air': '/Users/cam/Documents/Website Images', 'raspberry-pi': '/home/cam/Images'}

BOOK_DIR = BOOK_DIRS[host_name]
TEMP_BOOK_DIR = TEMP_BOOK_DIRS[host_name]
METADATA_DIR = METADATA_DIRS[host_name]
IMAGE_DIR = IMAGE_DIRS[host_name]

COVER_CACHE_DIR = "cover-cache"
BACKUPS_DIR = 'backups'
BACKED_UP_DIRS = {'databases', 'projects', 'archive-data', 'cover-cache', 'review-images'}

# flask and github
SECRET_KEY = b'not the secret key' 
API_KEY = 'not the api key'
GITHUB_SECRET = b'not the github secret key'

# login
LOGIN_INFO = {
    # username hash: password hash
}