import os
from PIL import Image

# Update this path to match your actual IMAGE_DIR
IMAGE_DIR = 'path/to/your/images'

def regenerate_image_tiers():
    # Fetch all files in the directory
    all_files = os.listdir(IMAGE_DIR)
    
    # Filter for the high-res files only, so we base everything off the best quality
    high_res_files = [f for f in all_files if '_high-res' in f]
    
    print(f"Found {len(high_res_files)} high-res images to process.")
    
    for filename in high_res_files:
        # Extract base ID and extension (handling cases with and without extensions)
        base_id = filename.split('_high-res')[0]
        ext = f".{filename.split('.')[-1]}" if '.' in filename else ''
        
        hr_path = os.path.join(IMAGE_DIR, filename)
        
        try:
            with Image.open(hr_path) as img:
                # Convert to RGB if it's an RGBA image being saved as JPEG/WebP
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                    
                # 1. Regenerate 4K High-Res (Overwrites the old 6K file)
                img_4k = img.copy()
                img_4k.thumbnail((3840, 3840), Image.Resampling.LANCZOS)
                img_4k.save(hr_path, quality=90, optimize=True)
                
                # 2. Regenerate 2K Standard (Overwrites the old 1200px file)
                img_2k = img.copy()
                img_2k.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
                path_2k = os.path.join(IMAGE_DIR, f"{base_id}{ext}")
                img_2k.save(path_2k, quality=85, optimize=True)
                
                # 3. Generate 1K Thumbnail (Creates new file)
                img_1k = img.copy()
                img_1k.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                path_1k = os.path.join(IMAGE_DIR, f"{base_id}_thumb{ext}")
                img_1k.save(path_1k, quality=80, optimize=True)
                
            print(f"Successfully migrated image ID: {base_id}")
            
        except Exception as e:
            print(f"Error processing {filename}: {e}")

if __name__ == "__main__":
    regenerate_image_tiers()
    print("Migration complete!")