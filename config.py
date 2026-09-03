import os
from socket import gethostname

# --- File Type and Directory Configuration ---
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

# --- Flask Configuration ---
SECRET_KEY = b'J6tq dG4=~MH}{[jfh*&^(?<[,/.aksojIA>?<SDzp>I ,rE.?8 jiF-' 
API_KEY = 'sk-hln#@RginXYEQ$QP3D}Qe0lY$@tOgoexz*SW5c4tqjlOG^/ZENRLMunJy'
GITHUB_SECRET = b',<yN9X-?)kdwVI69{M%#&QD6?K)4EnV9](!O(F0Ngxu#`IK=Ck<qM'

# --- Login Info ---
LOGIN_INFO = {
    'd81d9885a9e237bf0a1ffe5d67af9bd8a1a359352773edfe4f06b64408420bacea976d22132497ac27654378b0c777dd89748d187ecd0603cfa0efb9fc77922d': '95dafae2ad64548970631e6a1f1e29d0455d9ecc96ad546c78c0615d2dda60e3a6b1fc3a88896ba1b5dddaed9396a24cdb53cd3acb9bea491057092ce86ab9bb',
    'd74a089e245dda6fe36d1d0d0821f4d1190465acfbcf932475fbd6bf222d9f1c2cb6852c56cb852df960ac598b69c1d7c35d0d4c2757db74b3e60cef17e00d5f': 'b29d6e68e133b28244c8e7bb9a541d01eefe97993be55df0b9d2db646e6dca2a4e50bbd8ec372cd6e70c62f8808598c409f10a2bcda571e002de01b8f848106b'
}