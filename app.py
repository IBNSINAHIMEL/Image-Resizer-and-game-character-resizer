from flask import Flask, render_template, request, jsonify, send_file, url_for
from werkzeug.utils import secure_filename
import os
import zipfile
from datetime import datetime
import shutil
from config import Config
import time
from threading import Thread
import hashlib

# Import modules
from modules.image_resizer import resize_image
from modules.game_character_resizer import resize_game_character

app = Flask(__name__)
app.config.from_object(Config)

def cleanup_old_folders():
    """Delete folders older than 1 hour"""
    while True:
        try:
            now = time.time()
            for folder in [app.config['UPLOAD_FOLDER'], app.config['DOWNLOAD_FOLDER']]:
                if os.path.exists(folder):
                    for item in os.listdir(folder):
                        item_path = os.path.join(folder, item)
                        if os.path.isdir(item_path):
                            if now - os.path.getctime(item_path) > 3600:
                                shutil.rmtree(item_path)
                        elif os.path.isfile(item_path):
                            if now - os.path.getctime(item_path) > 3600:
                                os.remove(item_path)
        except Exception as e:
            print(f"Cleanup error: {e}")
        time.sleep(3600)

# Start cleanup thread
Thread(target=cleanup_old_folders, daemon=True).start()

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def create_unique_folder():
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    folder = os.path.join(app.config['UPLOAD_FOLDER'], timestamp)
    os.makedirs(folder, exist_ok=True)
    return folder, timestamp

def get_file_hash(file):
    """Generate a unique hash for a file to detect duplicates"""
    # Save cursor position
    pos = file.tell()
    # Read first 1MB for hash (enough for uniqueness)
    content = file.read(1024 * 1024)
    file.seek(pos)  # Reset cursor
    return hashlib.md5(content).hexdigest()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process_images():
    try:
        # Get form data
        tool = request.form.get('tool', 'resizer')
        format_type = request.form.get('format', 'png')
        
        # Get dimensions
        try:
            width = int(request.form.get('width', 64))
            height = int(request.form.get('height', 64))
        except ValueError:
            width, height = 64, 64
        
        # Get resize mode for image resizer
        resize_mode = request.form.get('resize_mode', 'fit')
        
        # Get slim option for game character
        slim_option = request.form.get('slim_option', 'normal')
        
        # Check if files are present
        if 'files[]' not in request.files:
            return jsonify({'error': 'No files uploaded'}), 400
        
        files = request.files.getlist('files[]')
        
        # Remove empty files
        files = [f for f in files if f and f.filename and f.filename.strip()]
        
        if not files:
            return jsonify({'error': 'No valid files selected'}), 400
        
        # ADVANCED DEDUPLICATION - Using multiple methods
        unique_files = []
        seen_signatures = set()
        
        for file in files:
            # Create a unique signature using filename, size, and content hash
            try:
                # Get file size
                file.seek(0, os.SEEK_END)
                size = file.tell()
                file.seek(0)
                
                # Create signature
                signature = f"{file.filename}-{size}"
                
                # Add first few bytes hash for extra uniqueness
                content_start = file.read(100)
                file.seek(0)
                content_hash = hashlib.md5(content_start).hexdigest()[:8]
                signature += f"-{content_hash}"
                
                if signature not in seen_signatures:
                    seen_signatures.add(signature)
                    unique_files.append(file)
            except Exception as e:
                print(f"Error processing file signature: {e}")
                unique_files.append(file)  # Include if we can't check
        
        files = unique_files
        print(f"After deduplication: {len(files)} unique files")
        
        # Create unique folders for this session
        upload_folder, session_id = create_unique_folder()
        output_folder = os.path.join(app.config['DOWNLOAD_FOLDER'], session_id)
        os.makedirs(output_folder, exist_ok=True)
        
        processed_files = []
        failed_files = []
        
        for file_index, file in enumerate(files):
            if file and allowed_file(file.filename):
                try:
                    # Secure the filename
                    filename = secure_filename(file.filename)
                    
                    # Add index to filename to ensure uniqueness
                    name, ext = os.path.splitext(filename)
                    unique_filename = f"{name}_{file_index}{ext}"
                    
                    input_path = os.path.join(upload_folder, unique_filename)
                    file.save(input_path)
                    
                    # Process based on tool
                    if tool == 'resizer':
                        output_filename = f"{name}_resized.{format_type}"
                        output_path = os.path.join(output_folder, output_filename)
                        resize_image(input_path, output_path, width, height, 
                                   format_type, resize_mode)
                        
                    elif tool == 'game_character':
                        output_filename = f"{name}_character.{format_type}"
                        output_path = os.path.join(output_folder, output_filename)
                        resize_game_character(input_path, output_path, width, height,
                                            format_type, slim_option)
                    
                    processed_files.append({
                        'original': filename,
                        'processed': output_filename,
                        'path': output_path
                    })
                    
                except Exception as e:
                    print(f"Error processing {filename}: {str(e)}")
                    failed_files.append({
                        'filename': filename,
                        'error': str(e)
                    })
        
        if not processed_files:
            return jsonify({'error': 'No files were successfully processed'}), 500
        
        # Prepare response
        response_data = {
            'success': True,
            'processed_count': len(processed_files),
            'failed_count': len(failed_files)
        }
        
        # Create ZIP for multiple files
        if len(processed_files) > 1:
            zip_filename = f"{session_id}.zip"
            zip_path = os.path.join(app.config['DOWNLOAD_FOLDER'], zip_filename)
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_info in processed_files:
                    zipf.write(file_info['path'], file_info['processed'])
            
            # Clean up individual files
            shutil.rmtree(output_folder)
            
            response_data.update({
                'download_url': url_for('download_file', filename=zip_filename),
                'single_file': False,
                'filename': zip_filename
            })
        else:
            # Single file
            response_data.update({
                'download_url': url_for('download_file', 
                                       filename=f"{session_id}/{processed_files[0]['processed']}"),
                'single_file': True,
                'filename': processed_files[0]['processed']
            })
        
        return jsonify(response_data)
            
    except Exception as e:
        print(f"Process error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/download/<path:filename>')
def download_file(filename):
    """Download processed file"""
    try:
        return send_file(
            os.path.join(app.config['DOWNLOAD_FOLDER'], filename),
            as_attachment=True,
            download_name=os.path.basename(filename)
        )
    except Exception as e:
        return jsonify({'error': f'File not found: {str(e)}'}), 404

@app.route('/cleanup', methods=['POST'])
def cleanup():
    """Clean up old files"""
    try:
        cleanup_old_folders()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
if __name__ == '__main__':
    # Get your local IP address
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print(f"\n🌐 Access from mobile: http://{local_ip}:8000")
    print("📱 Make sure phone is on same WiFi network\n")
    
    app.run(host='0.0.0.0', port=8000, debug=True, use_reloader=False)