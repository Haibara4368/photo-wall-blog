import os
import json
from flask import Flask, request, jsonify, send_from_directory, session, redirect, url_for
from werkzeug.utils import secure_filename
from functools import wraps
from PIL import Image

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'fallback-secret-key')

DATA_DIR = '/data'
ALBUMS_DIR = os.path.join(DATA_DIR, 'albums')
ALBUMS_META = os.path.join(DATA_DIR, 'albums.json')

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
MAX_FILE_SIZE = 10 * 1024 * 1024
THUMB_SIZE = (300, 300)

ADMIN_USER = os.getenv('ADMIN_USER', 'admin')
ADMIN_PASS = os.getenv('ADMIN_PASS', 'password')

os.makedirs(ALBUMS_DIR, exist_ok=True)
if not os.path.exists(ALBUMS_META):
    with open(ALBUMS_META, 'w', encoding='utf-8') as f:
        json.dump({'default': '默认相册'}, f, ensure_ascii=False)

def load_albums():
    with open(ALBUMS_META, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_albums(albums):
    with open(ALBUMS_META, 'w', encoding='utf-8') as f:
        json.dump(albums, f, ensure_ascii=False, indent=2)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def create_thumbnail(image_path, thumb_path):
    try:
        with Image.open(image_path) as img:
            img.thumbnail(THUMB_SIZE)
            img.save(thumb_path, optimize=True, quality=85)
    except Exception as e:
        print(f"缩略图生成失败: {e}")

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == ADMIN_USER and password == ADMIN_PASS:
            session['user'] = username
            return redirect(url_for('index'))
        with open('../frontend/login.html', 'r', encoding='utf-8') as f:
            html = f.read()
        html = html.replace('<!--ERROR-->', '<div class="error">用户名或密码错误</div>')
        return html, 401
    with open('../frontend/login.html', 'r', encoding='utf-8') as f:
        html = f.read()
    return html.replace('<!--ERROR-->', '')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

@app.route('/')
def root():
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def index():
    with open('../frontend/index.html', 'r', encoding='utf-8') as f:
        content = f.read()
    content = content.replace('{{USERNAME}}', session['user'])
    return content

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('../frontend', path)

@app.route('/api/albums', methods=['GET'])
@login_required
def list_albums():
    albums = load_albums()
    result = []
    for name, title in albums.items():
        album_dir = os.path.join(ALBUMS_DIR, name)
        count = len([f for f in os.listdir(album_dir) if allowed_file(f) and not f.startswith('thumb_')]) if os.path.exists(album_dir) else 0
        result.append({'name': name, 'title': title, 'count': count})
    return jsonify(result)

@app.route('/api/albums', methods=['POST'])
@login_required
def create_album():
    data = request.get_json()
    name = secure_filename(data.get('name', '').strip())
    title = data.get('title', '').strip()
    if not name or not title:
        return jsonify({'error': '名称和标题不能为空'}), 400
    albums = load_albums()
    if name in albums:
        return jsonify({'error': '相册名已存在'}), 400
    albums[name] = title
    save_albums(albums)
    os.makedirs(os.path.join(ALBUMS_DIR, name), exist_ok=True)
    return jsonify({'name': name, 'title': title}), 201

@app.route('/api/albums/<album_name>', methods=['DELETE'])
@login_required
def delete_album(album_name):
    if album_name == 'default':
        return jsonify({'error': '默认相册不能删除'}), 400
    albums = load_albums()
    if album_name not in albums:
        return jsonify({'error': '相册不存在'}), 404
    album_dir = os.path.join(ALBUMS_DIR, album_name)
    if os.path.exists(album_dir):
        for f in os.listdir(album_dir):
            os.remove(os.path.join(album_dir, f))
        os.rmdir(album_dir)
    del albums[album_name]
    save_albums(albums)
    return jsonify({'message': '删除成功'}), 200

@app.route('/api/albums/<album_name>/photos', methods=['GET'])
@login_required
def list_photos(album_name):
    albums = load_albums()
    if album_name not in albums:
        return jsonify({'error': '相册不存在'}), 404
    album_dir = os.path.join(ALBUMS_DIR, album_name)
    files = []
    if os.path.exists(album_dir):
        for f in os.listdir(album_dir):
            if allowed_file(f) and not f.startswith('thumb_'):
                files.append(f)
    return jsonify(sorted(files))

@app.route('/photos/<album_name>/<filename>')
@login_required
def serve_photo(album_name, filename):
    albums = load_albums()
    if album_name not in albums:
        return "Album not found", 404
    if not allowed_file(filename):
        return "Invalid file", 403
    return send_from_directory(os.path.join(ALBUMS_DIR, album_name), filename)

@app.route('/api/albums/<album_name>/photos', methods=['POST'])
@login_required
def upload_photo(album_name):
    albums = load_albums()
    if album_name not in albums:
        return jsonify({'error': '相册不存在'}), 404

    if 'file' not in request.files:
        return jsonify({'error': 'No file'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    if file and allowed_file(file.filename):
        file_content = file.read()
        if len(file_content) > MAX_FILE_SIZE:
            return jsonify({'error': 'File too large (>10MB)'}), 400
        
        filename = secure_filename(file.filename)
        album_dir = os.path.join(ALBUMS_DIR, album_name)
        filepath = os.path.join(album_dir, filename)
        
        counter = 1
        name, ext = os.path.splitext(filename)
        while os.path.exists(filepath):
            filename = f"{name}_{counter}{ext}"
            filepath = os.path.join(album_dir, filename)
            counter += 1

        with open(filepath, 'wb') as f:
            f.write(file_content)
        
        thumb_path = os.path.join(album_dir, f"thumb_{filename}")
        create_thumbnail(filepath, thumb_path)

        return jsonify({'filename': filename}), 201
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/api/albums/<album_name>/photos/<filename>', methods=['DELETE'])
@login_required
def delete_photo(album_name, filename):
    albums = load_albums()
    if album_name not in albums:
        return jsonify({'error': '相册不存在'}), 404
    if not allowed_file(filename):
        return jsonify({'error': 'Invalid file'}), 400
    
    album_dir = os.path.join(ALBUMS_DIR, album_name)
    filepath = os.path.join(album_dir, filename)
    thumb_path = os.path.join(album_dir, f"thumb_{filename}")
    
    if os.path.exists(filepath):
        os.remove(filepath)
    if os.path.exists(thumb_path):
        os.remove(thumb_path)
    
    return jsonify({'message': 'Deleted'}), 200
