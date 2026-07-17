import os
import glob
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup
from PIL import Image
from io import BytesIO

TARGET_MIN_KB = 70
TARGET_MAX_KB = 90
TARGET_MIN_BYTES = TARGET_MIN_KB * 1024
TARGET_MAX_BYTES = TARGET_MAX_KB * 1024

ASSETS_DIR = "assets"
if not os.path.exists(ASSETS_DIR):
    os.makedirs(ASSETS_DIR)

def save_webp_with_size_target(img, save_path):
    if img.mode != "RGB" and img.mode != "RGBA":
        img = img.convert("RGB")
    
    # We will try to find a combination of resize and quality that fits.
    # Start with quality 100 and see size
    tmp_buffer = BytesIO()
    img.save(tmp_buffer, format="webp", quality=100)
    size = tmp_buffer.tell()
    
    # If smaller than 70KB, upscale until it's > 70KB at 100 quality
    w, h = img.size
    while size < TARGET_MIN_BYTES:
        w = int(w * 1.1)
        h = int(h * 1.1)
        # Avoid getting infinitely large
        if w > 4000: break
        try:
            img = img.resize((w, h), Image.Resampling.LANCZOS)
        except Exception:
            break
        tmp_buffer = BytesIO()
        img.save(tmp_buffer, format="webp", quality=100)
        size = tmp_buffer.tell()
        
    # If larger than 90KB even at low quality, downscale
    tmp_buffer = BytesIO()
    img.save(tmp_buffer, format="webp", quality=10)
    size_low = tmp_buffer.tell()
    while size_low > TARGET_MAX_BYTES and w > 100:
        w = int(w * 0.9)
        h = int(h * 0.9)
        img = img.resize((w, h), Image.Resampling.LANCZOS)
        tmp_buffer = BytesIO()
        img.save(tmp_buffer, format="webp", quality=10)
        size_low = tmp_buffer.tell()
        
    # Now binary search for the right quality between 1 and 100
    low, high = 1, 100
    best_buffer = None
    best_q = 50
    
    for q in range(100, 0, -5):
        buf = BytesIO()
        img.save(buf, format="webp", quality=q)
        s = buf.tell()
        best_buffer = buf
        if s <= TARGET_MAX_BYTES and s >= TARGET_MIN_BYTES:
            break
        elif s < TARGET_MIN_BYTES:
            break
            
    with open(save_path, "wb") as f:
        f.write(best_buffer.getvalue())
        
    print(f"Saved {save_path} - Size: {best_buffer.tell() / 1024:.2f} KB")

html_files = glob.glob("*.html")
url_to_local_map = {}
img_counter = 1

for file in html_files:
    with open(file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    soup = BeautifulSoup(content, 'html.parser')
    images = soup.find_all('img')
    
    modified = False
    for img_tag in images:
        src = img_tag.get('src')
        if not src:
            continue
            
        new_src = src
        # External URL
        if src.startswith('http://') or src.startswith('https://'):
            if src not in url_to_local_map:
                try:
                    req = Request(src, headers={'User-Agent': 'Mozilla/5.0'})
                    with urlopen(req, timeout=10) as response:
                        img_data = response.read()
                    base_img = Image.open(BytesIO(img_data))
                    local_filename = f"ext_img_{img_counter}.webp"
                    local_filepath = os.path.join(ASSETS_DIR, local_filename)
                    save_webp_with_size_target(base_img, local_filepath)
                    url_to_local_map[src] = f"assets/{local_filename}"
                    img_counter += 1
                except Exception as e:
                    print(f"Failed to process external {src}: {e}")
                    continue
            new_src = url_to_local_map[src]
        else:
            # Local URL
            if src not in url_to_local_map:
                try:
                    if os.path.exists(src):
                        base_img = Image.open(src)
                        fname = os.path.splitext(os.path.basename(src))[0]
                        local_filename = f"{fname}_opt.webp"
                        local_filepath = os.path.join(ASSETS_DIR, local_filename)
                        save_webp_with_size_target(base_img, local_filepath)
                        url_to_local_map[src] = f"assets/{local_filename}"
                except Exception as e:
                    print(f"Failed to process local {src}: {e}")
                    continue
            if src in url_to_local_map:
                new_src = url_to_local_map[src]
        
        if new_src != src:
            # Use strict replacement
            content = content.replace(f'src="{src}"', f'src="{new_src}"')
            content = content.replace(f"src='{src}'", f"src='{new_src}'")
            modified = True
            
    if modified:
        with open(file, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {file}")

print("Done processing images.")
