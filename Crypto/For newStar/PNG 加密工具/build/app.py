import base64
import os
import zlib
from io import BytesIO

from flask import Flask, jsonify, render_template, request, session
from PIL import Image
from Crypto.PublicKey import RSA
from werkzeug.utils import secure_filename
import uuid
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', os.urandom(32))

CERT_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'certs')
os.makedirs(CERT_FOLDER, exist_ok=True)

GLOBAL_PEM_PATH = os.path.join(CERT_FOLDER, 'uploaded_cert.pem')
DEFAULT_PUB = os.path.join(CERT_FOLDER, 'default_pub.pem')
GLOBAL_KEY_TYPE = None
SESSION_KEYS = {}

ALLOWED_IMAGE_EXT = {'png'}
ALLOWED_ENC_EXT = {'enc'}


def generate_default_public_key():
    key = RSA.generate(2048, e=2027)
    pub_pem = key.publickey().export_key(format='PEM', pkcs=8)
    with open(DEFAULT_PUB, 'wb') as f:
        f.write(pub_pem)


def session_key_id():
    key_id = session.get('key_id')
    if key_id is None:
        key_id = uuid.uuid4().hex
        session['key_id'] = key_id
    return key_id


def load_uploaded_key():
    entry = SESSION_KEYS.get(session_key_id())
    if entry is None:
        return None
    try:
        return RSA.import_key(entry['data'])
    except (ValueError, IndexError, TypeError):
        return None


def load_effective_public_key():
    key = load_uploaded_key()
    if key is not None:
        return key.publickey() if key.has_private() else key
    if os.path.exists(DEFAULT_PUB):
        data = open(DEFAULT_PUB, 'rb').read()
        try:
            return RSA.import_key(data)
        except Exception:
            return None
    return None


def load_effective_private_key():
    key = load_uploaded_key()
    if key is not None and key.has_private():
        return key
    return None


def is_valid_png(file_data):
    if len(file_data) < 8 or not file_data.startswith(b'\x89PNG\r\n\x1a\n'):
        return False

    offset = 8
    while offset < len(file_data):
        if offset + 12 > len(file_data):
            return False
        length = int.from_bytes(file_data[offset:offset + 4], 'big')
        chunk_type = file_data[offset + 4:offset + 8]
        chunk_data = file_data[offset + 8:offset + 8 + length]
        crc = int.from_bytes(file_data[offset + 8 + length:offset + 12 + length], 'big')
        if zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF != crc:
            return False
        if chunk_type == b'IEND':
            break
        offset += 12 + length
    else:
        return False

    try:
        with Image.open(BytesIO(file_data)) as img:
            img.verify()
    except Exception:
        return False
    return True


def allowed_file(filename, allowed_exts):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_exts


generate_default_public_key()

EPHEMERAL_PUBS = {}
EPHEMERAL_TTL = 300


def _cleanup_ephemeral():
    now = time.time()
    keys = [k for k, v in EPHEMERAL_PUBS.items() if now - v[1] > EPHEMERAL_TTL]
    for k in keys:
        EPHEMERAL_PUBS.pop(k, None)


@app.route('/')
def index():
    _cleanup_ephemeral()
    cert_id = uuid.uuid4().hex
    key = RSA.generate(2048, e=2027)
    pub_pem = key.publickey().export_key(format='PEM', pkcs=8)
    EPHEMERAL_PUBS[cert_id] = (pub_pem, time.time())
    session['certificate_id'] = cert_id
    return render_template('index.html')


def load_ephemeral_public_key():
    """Return the server-issued public key bound to the current browser session."""
    cert_id = session.get('certificate_id')
    if not cert_id:
        return None
    _cleanup_ephemeral()
    entry = EPHEMERAL_PUBS.get(cert_id)
    if entry is None:
        return None
    try:
        return RSA.import_key(entry[0])
    except (ValueError, IndexError, TypeError):
        return None


@app.route('/upload_pem', methods=['POST'])
def upload_pem():
    if 'pem' not in request.files:
        return jsonify({'success': False, 'error': '未找到 pem 文件'}), 400
    f = request.files['pem']
    if f.filename == '':
        return jsonify({'success': False, 'error': '未上传 pem 文件'}), 400

    data = f.read()
    try:
        key = RSA.import_key(data)
    except Exception:
        return jsonify({'success': False, 'error': '无法识别的 PEM 文件'}), 400

    key_type = 'private' if key.has_private() else 'public'
    SESSION_KEYS[session_key_id()] = {'data': data, 'type': key_type}
    return jsonify({'success': True, 'type': key_type})


@app.route('/clear_pem', methods=['POST'])
def clear_pem():
    SESSION_KEYS.pop(session_key_id(), None)
    return jsonify({'success': True})


@app.route('/pem_info')
def pem_info():
    entry = SESSION_KEYS.get(session_key_id())
    key_type = entry['type'] if entry else None
    mode = 'uploaded-' + key_type if key_type else 'default-public'
    return jsonify({'using_uploaded': entry is not None, 'type': key_type, 'mode': mode})


@app.route('/encrypt', methods=['POST'])
def encrypt_file():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '未上传图片'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'success': False, 'error': '未上传图片'}), 400
    if not allowed_file(f.filename, ALLOWED_IMAGE_EXT):
        return jsonify({'success': False, 'error': '仅允许 PNG 图片'}), 400

    data = f.read()
    if not is_valid_png(data):
        return jsonify({'success': False, 'error': '无效 PNG 文件'}), 400

    # User-uploaded certificates take priority. Otherwise use this session's
    # server-issued certificate, which is the intended challenge oracle.
    pub = load_uploaded_key()
    if pub is not None:
        pub = pub.publickey() if pub.has_private() else pub
    else:
        pub = load_ephemeral_public_key() or load_effective_public_key()
    if pub is None:
        return jsonify({'success': False, 'error': '没有可用的公钥用于加密'}), 500

    n = pub.n
    e = pub.e
    k = (n.bit_length() + 7) // 8

    cipher_blocks = []
    for i in range(0, len(data), k):
        chunk = data[i:i + k]
        m = int.from_bytes(chunk, byteorder='big')
        c = pow(m, e, n)
        cipher_blocks.append(c.to_bytes(k, byteorder='big'))

    cipher_bytes = b''.join(cipher_blocks)
    enc_name = secure_filename(f.filename).rsplit('.', 1)[0] + '.enc'
    return jsonify({'success': True, 'enc_name': enc_name, 'enc_size': len(cipher_bytes), 'enc_b64': base64.b64encode(cipher_bytes).decode('ascii')})


@app.route('/upload_enc', methods=['POST'])
def upload_enc():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '未上传密文文件'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'success': False, 'error': '未上传密文文件'}), 400
    if not allowed_file(f.filename, ALLOWED_ENC_EXT):
        return jsonify({'success': False, 'error': '仅允许 .enc 文件'}), 400

    data = f.read()
    return jsonify({'success': True, 'name': secure_filename(f.filename), 'orig_name': os.path.splitext(secure_filename(f.filename))[0] + '.png', 'size': len(data)})


@app.route('/decrypt', methods=['POST'])
def decrypt_file():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '未上传密文文件'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'success': False, 'error': '未上传密文文件'}), 400

    data = f.read()
    uploaded = load_uploaded_key()
    if uploaded is not None and not uploaded.has_private():
        return jsonify({'success': False, 'error': '公钥证书不能用于解密'}), 400

    priv = load_effective_private_key()
    if priv is None:
        return jsonify({'success': False, 'error': '请先上传私钥证书'}), 400

    d = priv.d
    n = priv.n
    k = (n.bit_length() + 7) // 8

    out_blocks = []
    try:
        for i in range(0, len(data), k):
            chunk = data[i:i + k]
            c = int.from_bytes(chunk, byteorder='big')
            m = pow(c, d, n)
            out_blocks.append(m.to_bytes(k, byteorder='big'))
        decrypted = b''.join(out_blocks[:-1]) + out_blocks[-1].lstrip(b'\0')
    except Exception as e:
        return jsonify({'success': False, 'error': 'RSA 解密失败: ' + str(e)}), 400

    orig_name = os.path.splitext(secure_filename(f.filename))[0] + '.png'
    return jsonify({'success': True, 'orig_name': orig_name, 'dec_b64': base64.b64encode(decrypted).decode('ascii'), 'size': len(decrypted)})


@app.route('/encrypt_flag')
def encrypt_flag():
    flag_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flag.png')
    if not os.path.exists(flag_path):
        return jsonify({'success': False, 'error': 'flag not found'}), 500
    with open(flag_path, 'rb') as f:
        data = f.read()

    # Flag encryption is intentionally isolated from uploaded certificates.
    # It can only use a server-issued, per-visit public key.
    pub = load_ephemeral_public_key()
    if pub is None:
        return jsonify({'success': False, 'error': '访问证书不存在或已过期'}), 400

    n = pub.n
    e = pub.e
    k = (n.bit_length() + 7) // 8

    cipher_blocks = []
    for i in range(0, len(data), k):
        chunk = data[i:i + k]
        m = int.from_bytes(chunk, byteorder='big')
        c = pow(m, e, n)
        cipher_blocks.append(c.to_bytes(k, byteorder='big'))

    cipher_bytes = b''.join(cipher_blocks)
    enc_name = 'flag.enc'
    return jsonify({'success': True, 'enc_name': enc_name, 'enc_size': len(cipher_bytes), 'enc_b64': base64.b64encode(cipher_bytes).decode('ascii')})

def gen_flag_qr():
    import qrcode
    import base64
    import random
    import string

    flag = open('flag').read()+'pad.'+''.join(random.choices(string.printable,k=16))
    f = flag.encode()
    for i in range(3):
        f = base64.b32encode(f)

    qr = qrcode.QRCode(version=10,box_size=10,border=2)
    qr.add_data(f.decode())
    qr.make()

    img = qr.make_image(fill_color="black", back_color="white")

    img.save("flag.png")

if __name__ == '__main__':
    gen_flag_qr()
    app.run(host='0.0.0.0', port=5000, debug=False)
