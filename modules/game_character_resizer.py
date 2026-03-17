from PIL import Image
import os

def resize_game_character(input_path, output_path, width=64, height=64, 
                         output_format='png', slim_option='normal'):
    """
    Resize image for game character with slim options
    """
    try:
        with Image.open(input_path) as img:
            # Calculate slim dimensions if needed
            if slim_option == 'slim':
                # Compress width by 20%, maintain proportions
                new_width = int(width * 0.8)
                new_height = height
            elif slim_option == 'extra_slim':
                # Compress width by 35%
                new_width = int(width * 0.65)
                new_height = height
            else:
                new_width = width
                new_height = height
            
            # First resize to fit in canvas
            img.thumbnail((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Create canvas
            if output_format.lower() == 'jpg' or output_format.lower() == 'jpeg':
                canvas = Image.new('RGB', (width, height), (255, 255, 255))
            else:
                canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            
            # Center the image
            x = (width - img.width) // 2
            y = (height - img.height) // 2
            
            if img.mode == 'RGBA' and canvas.mode == 'RGBA':
                canvas.paste(img, (x, y), img)
            else:
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
                canvas.paste(img, (x, y), img)
            
            # Handle format conversion
            if output_format.lower() in ['jpg', 'jpeg']:
                if canvas.mode == 'RGBA':
                    bg = Image.new('RGB', canvas.size, (255, 255, 255))
                    bg.paste(canvas, mask=canvas.split()[3])
                    canvas = bg
                save_format = 'JPEG'
            else:
                save_format = 'PNG'
            
            # Save image
            canvas.save(output_path, save_format, quality=95, optimize=True)
            return True
            
    except Exception as e:
        print(f"Error in resize_game_character: {str(e)}")
        raise