from PIL import Image, ImageOps
import os

# Try to import HEIC support
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()  # This adds HEIC/HEIF support to Pillow
    HEIC_SUPPORTED = True
    print("✅ HEIC/HEIF support enabled")
except ImportError:
    HEIC_SUPPORTED = False
    print("⚠️ HEIC/HEIF support not available. Install with: pip install pillow-heif")

def resize_image(input_path, output_path, width, height, output_format='png', mode='fit'):
    """
    Resize image with given mode and fix orientation.
    Supports HEIC/HEIF if pillow-heif is installed.
    """
    try:
        with Image.open(input_path) as img:
            # Fix orientation using EXIF data
            img = ImageOps.exif_transpose(img)
            
            # Convert to RGBA early if we might need transparency
            if mode in ('fit', 'crop') and output_format.lower() not in ('jpg', 'jpeg'):
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
            
            if mode == 'stretch':
                # Simple stretch
                img_resized = img.resize((width, height), Image.Resampling.LANCZOS)
                
            elif mode == 'fit':
                # Resize to fit inside target, then paste on canvas
                img.thumbnail((width, height), Image.Resampling.LANCZOS)
                # Create canvas
                if output_format.lower() in ('jpg', 'jpeg'):
                    canvas = Image.new('RGB', (width, height), (255, 255, 255))
                else:
                    canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
                
                x = (width - img.width) // 2
                y = (height - img.height) // 2
                
                if img.mode == 'RGBA' and canvas.mode == 'RGBA':
                    canvas.paste(img, (x, y), img)
                else:
                    if img.mode != 'RGBA':
                        img = img.convert('RGBA')
                    canvas.paste(img, (x, y), img)
                img_resized = canvas
                
            elif mode == 'crop':
                # Scale to cover target, then crop center
                target_ratio = width / height
                img_ratio = img.width / img.height
                
                if img_ratio > target_ratio:
                    # Image wider: match height, scale width
                    new_height = height
                    new_width = int(img.width * (height / img.height))
                else:
                    # Image taller: match width, scale height
                    new_width = width
                    new_height = int(img.height * (width / img.width))
                
                img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                # Center crop
                left = (new_width - width) // 2
                top = (new_height - height) // 2
                img_resized = img_resized.crop((left, top, left+width, top+height))
                
                # After crop, if output is JPG and image has alpha, convert
                if output_format.lower() in ('jpg', 'jpeg') and img_resized.mode == 'RGBA':
                    bg = Image.new('RGB', img_resized.size, (255, 255, 255))
                    bg.paste(img_resized, mask=img_resized.split()[3])
                    img_resized = bg
            else:
                raise ValueError(f"Unknown mode: {mode}")
            
            # Final format conversion
            if output_format.lower() in ('jpg', 'jpeg'):
                if img_resized.mode != 'RGB':
                    img_resized = img_resized.convert('RGB')
                save_format = 'JPEG'
            else:
                if img_resized.mode != 'RGBA':
                    img_resized = img_resized.convert('RGBA')
                save_format = 'PNG'
            
            # Save image
            img_resized.save(output_path, save_format, quality=95, optimize=True)
            return True
            
    except Exception as e:
        print(f"Error in resize_image: {str(e)}")
        raise