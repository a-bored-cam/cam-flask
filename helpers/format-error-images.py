import os
import io
from PIL import Image, ImageOps

def optimize_and_save_image(image_input, target_path, max_size=(1600, 1600), quality=90):
    """
    Optimizes an image (fixes orientation, resizes, converts to WebP).
    
    Args:
        image_input: Can be a file path (str), a Flask FileStorage object, or BytesIO.
        target_path: The full path where you want the file saved. 
                     (The extension will be automatically changed to .webp).
        max_size: Tuple (width, height) for max dimensions.
        quality: WebP quality (0-100).

    Returns:
        The new filename (e.g., 'image.webp').
    """
    
    # 1. Open the image based on input type
    if isinstance(image_input, str):
        # It's a file path
        img = Image.open(image_input)
    elif isinstance(image_input, bytes):
        # It's raw bytes (rare, but good fallback)
        img = Image.open(io.BytesIO(image_input))
    else:
        # It's a Flask FileStorage object or BytesIO stream
        # Pillow handles these file-like objects natively
        img = Image.open(image_input)

    # 2. Fix Orientation (Phone camera fix)
    img = ImageOps.exif_transpose(img)

    # 3. Convert mode if necessary (WebP handles RGBA, but P mode can be tricky)
    if img.mode == 'P':
        img = img.convert('RGBA')

    # 4. Resize (Thumbnail respects aspect ratio, only shrinks)
    img.thumbnail(max_size, Image.Resampling.LANCZOS)

    # 5. Construct the new file path with .webp extension
    # Remove any existing extension from the target path
    base_path = os.path.splitext(target_path)[0]
    final_save_path = f"{base_path}.webp"

    # 6. Save
    # Create directory if it doesn't exist (safety check)
    os.makedirs(os.path.dirname(final_save_path), exist_ok=True)
    img.save(final_save_path, 'WEBP', quality=quality)

    # Return just the filename so you can store it in DB/Lists
    return os.path.basename(final_save_path)


for image in os.listdir('error-images'):
    print(image)
    optimize_and_save_image(os.path.join('error-images', image), os.path.join('error-images', f'{image}'))
    os.remove(os.path.join('error-images', image))