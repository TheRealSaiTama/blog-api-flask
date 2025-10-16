from flask import Flask, request, jsonify, send_from_directory
from functools import wraps
import sqlite3
import bcrypt
import jwt
import os
import time
from werkzeug.utils import secure_filename 


app = Flask(__name__)
SECRET_KEY = 'chalchalkedikha'
DATABASE = 'blog.db'

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('PRAGMA foreign_keys = ON')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    bio TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    cover_image TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (post_id) REFERENCES posts(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS likes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(post_id, user_id),
    FOREIGN KEY (post_id) REFERENCES posts(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')

    conn.commit()
    conn.close()



init_db()

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            token = auth_header.split(' ')[1]
        except IndexError:
            return jsonify({'error': 'Invalid token format'}), 401
        
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            user_id = payload['user_id']
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(user_id=user_id, *args, **kwargs)
    return decorated



@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    bio = data.get('bio', '')

    if not username or not email or not password:
        return jsonify({'error': 'Username, email and password are required'}), 400

    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())


    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            'INSERT INTO users (username, email, password_hash, bio) VALUES (?, ?, ?, ?)',
            (username, email, hashed_password, bio)
        )

        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return jsonify({'message': 'User registered successfully', 'user_id': user_id}), 201
    except sqlite3.IntegrityError as e:
        conn.close()
        if 'username' in str(e):
            return jsonify({'error': 'Username already exists'}), 400
        elif 'email' in str(e):
            return jsonify({'error': 'Email already exists'}), 400

        return jsonify({'error': 'Registration failed'}), 409


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute('SELECT id, password_hash FROM users WHERE username = ? OR email = ?', (username, username))
    user = cursor.fetchone()
    conn.close()


    if user is None:
        return jsonify({'error': 'Invalid username or password'}), 401


    user_id = user[0]
    stored_hash = user[1]

    if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
        token = jwt.encode({'user_id': user_id}, SECRET_KEY, algorithm='HS256')
        return jsonify({'message': 'Login successful', 'token': token}), 200
    else:
        return jsonify({'error': 'Invalid username or password'}), 401




@app.route('/posts', methods=['POST'])
@token_required
def create_post(user_id):
    # Get form data
    title = request.form.get('title')
    content = request.form.get('content')

    if not title or not content:
        return jsonify({'error': 'Title and content are required'}), 400

    # Handle file upload
    cover_image_path = None
    if 'cover_image' in request.files:
        file = request.files['cover_image']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Add timestamp to avoid filename collisions
            timestamp = str(int(time.time()))
            filename = f"{timestamp}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            cover_image_path = filepath

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:
        cursor.execute(
            'INSERT INTO posts (user_id, title, content, cover_image) VALUES (?, ?, ?, ?)',
            (user_id, title, content, cover_image_path)
        )

        conn.commit()
        post_id = cursor.lastrowid
        conn.close()

        return jsonify({
            'message': 'Post created successfully',
            'post_id': post_id,
            'cover_image': cover_image_path
        }), 201
    except Exception as e:
        conn.close()
        return jsonify({'error': 'Failed to create post'}), 500


@app.route('/posts', methods=['GET'])
def get_all_posts():
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    offset = (page - 1) * limit
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM posts')
    total_posts = cursor.fetchone()[0]
    
    # Get posts with comment and like counts
    cursor.execute('''
        SELECT posts.id, posts.title, posts.content, posts.cover_image, 
               posts.created_at, posts.updated_at, posts.user_id,
               users.username, users.email,
               COUNT(DISTINCT comments.id) as comment_count,
               COUNT(DISTINCT likes.id) as like_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN comments ON posts.id = comments.post_id
        LEFT JOIN likes ON posts.id = likes.post_id
        GROUP BY posts.id
        ORDER BY posts.created_at DESC
        LIMIT ? OFFSET ?
    ''', (limit, offset))
    
    posts = cursor.fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5],
            'author': {
                'id': post[6],
                'username': post[7],
                'email': post[8]
            },
            'comment_count': post[9],
            'like_count': post[10]
        })
    
    total_pages = (total_posts + limit - 1) // limit
    
    return jsonify({
        'posts': posts_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_posts': total_posts,
            'per_page': limit,
            'has_next': page < total_pages,
            'has_prev': page > 1
        }
    }), 200



@app.route('/posts/<int:post_id>', methods=['GET'])
def get_single_post(post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:
        cursor.execute('''
            SELECT posts.id, posts.title, posts.content, posts.cover_image,
                   posts.created_at, posts.updated_at, users.username, users.email
            FROM posts
            JOIN users ON posts.user_id = users.id
            WHERE posts.id = ?
        ''', (post_id,))
        post = cursor.fetchone()
        conn.close()

        if post is None:
            return jsonify({'error': 'Post not found'}), 404

        post_data = {
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5],
            'author': {
                'username': post[6],
                'email': post[7]
            }
        }

        return jsonify({'post': post_data}), 200
    except Exception as e:
        conn.close()
        return jsonify({'error': 'Failed to retrieve post'}), 500


@app.route('/posts/<int:post_id>', methods=['PUT'])
@token_required
def update_post(user_id, post_id):
    # Get form data
    title = request.form.get('title')
    content = request.form.get('content')

    if not title or not content:
        return jsonify({'error': 'Title and content are required'}), 400

    # Handle file upload
    cover_image_path = None
    if 'cover_image' in request.files:
        file = request.files['cover_image']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Add timestamp to avoid filename collisions
            timestamp = str(int(time.time()))
            filename = f"{timestamp}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            cover_image_path = filepath

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:
        # Check if post exists and user owns it
        cursor.execute('SELECT user_id FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()

        if post is None:
            conn.close()
            return jsonify({'error': 'Post not found'}), 404

        if post[0] != user_id:
            conn.close()
            return jsonify({'error': 'You can only edit your own posts'}), 403

        # Update the post
        cursor.execute(
            'UPDATE posts SET title = ?, content = ?, cover_image = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
            (title, content, cover_image_path, post_id)
        )

        conn.commit()
        conn.close()
        return jsonify({
            'message': 'Post updated successfully',
            'cover_image': cover_image_path
        }), 200
    except Exception as e:
        conn.close()
        return jsonify({'error': 'Failed to update post'}), 500


@app.route('/posts/<int:post_id>', methods=['DELETE'])
@token_required
def delete_post(user_id, post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:
        # Check if post exists and user owns it
        cursor.execute('SELECT user_id FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()

        if post is None:
            conn.close()
            return jsonify({'error': 'Post not found'}), 404

        if post[0] != user_id:
            conn.close()
            return jsonify({'error': 'You can only delete your own posts'}), 403

        # Delete the post
        cursor.execute('DELETE FROM posts WHERE id = ?', (post_id,))

        conn.commit()
        conn.close()
        return jsonify({'message': 'Post deleted successfully'}), 200
    except Exception as e:
        conn.close()
        return jsonify({'error': 'Failed to delete post'}), 500



@app.route('/posts/<int:post_id>/comments', methods=['POST'])
@token_required
def create_comment(user_id, post_id):
    data = request.get_json()
    content = data.get('content')

    if not content:
        return jsonify({'error': 'Content is required'}), 400

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute('SELECT user_id FROM posts WHERE id = ?', (post_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'Post not found'}), 404


    cursor.execute('INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)', (post_id, user_id, content))

    comment_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({'message': 'Comment created successfully', 'comment_id': comment_id}), 201



@app.route('/posts/<int:post_id>/comments', methods=['GET'])
def get_comments(post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if post exists
    cursor.execute('SELECT id FROM posts WHERE id = ?', (post_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'Post not found'}), 404
    
    # Get all comments with author info using JOIN
    cursor.execute('''
        SELECT comments.id, comments.content, comments.created_at,
               comments.user_id, users.username, users.email
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id = ?
        ORDER BY comments.created_at DESC
    ''', (post_id,))
    
    comments = cursor.fetchall()
    conn.close()
    
    comments_list = []
    for comment in comments:
        comments_list.append({
            'id': comment[0],
            'content': comment[1],
            'created_at': comment[2],
            'author': {
                'id': comment[3],
                'username': comment[4],
                'email': comment[5]
            }
        })
    
    return jsonify({
        'post_id': post_id,
        'comments': comments_list,
        'count': len(comments_list)
    }), 200


@app.route('/comments/<int:comment_id>', methods=['DELETE'])
@token_required
def delete_comment(user_id, comment_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Delete only if comment belongs to authenticated user
    cursor.execute('DELETE FROM comments WHERE id = ? AND user_id = ?', 
                   (comment_id, user_id))
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        return jsonify({'error': 'Comment not found or unauthorized'}), 404
    
    conn.close()
    return '', 204

@app.route('/posts/<int:post_id>/like', methods=['POST'])
@token_required
def toggle_like(user_id, post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if post exists
    cursor.execute('SELECT id FROM posts WHERE id = ?', (post_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'Post not found'}), 404
    
    # Check if user already liked this post
    cursor.execute('SELECT id FROM likes WHERE post_id = ? AND user_id = ?',
                   (post_id, user_id))
    existing_like = cursor.fetchone()
    
    if existing_like:
        # Unlike (remove like)
        cursor.execute('DELETE FROM likes WHERE post_id = ? AND user_id = ?',
                       (post_id, user_id))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Post unliked'}), 200
    else:
        # Like (add like)
        cursor.execute('INSERT INTO likes (post_id, user_id) VALUES (?, ?)',
                       (post_id, user_id))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Post liked'}), 201


@app.route('/posts/<int:post_id>/likes', methods=['GET'])
def get_likes(post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if post exists
    cursor.execute('SELECT id FROM posts WHERE id = ?', (post_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'Post not found'}), 404
    
    # Get like count and usernames
    cursor.execute('''
        SELECT users.id, users.username
        FROM likes
        JOIN users ON likes.user_id = users.id
        WHERE likes.post_id = ?
    ''', (post_id,))
    
    likes = cursor.fetchall()
    conn.close()
    
    liked_by = []
    for like in likes:
        liked_by.append({
            'user_id': like[0],
            'username': like[1]
        })
    
    return jsonify({
        'post_id': post_id,
        'like_count': len(liked_by),
        'liked_by': liked_by
    }), 200


@app.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, username, email, bio, created_at FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if user is None:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'id': user[0],
        'username': user[1],
        'email': user[2],
        'bio': user[3],
        'created_at': user[4]
    }), 200


@app.route('/users/<int:user_id>/posts', methods=['GET'])
def get_user_posts(user_id):
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    offset = (page - 1) * limit
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'User not found'}), 404
    
    # Get total count
    cursor.execute('SELECT COUNT(*) FROM posts WHERE user_id = ?', (user_id,))
    total_posts = cursor.fetchone()[0]
    
    # Get paginated posts
    cursor.execute('''
        SELECT id, title, content, cover_image, created_at, updated_at
        FROM posts
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    ''', (user_id, limit, offset))
    
    posts = cursor.fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5]
        })
    
    total_pages = (total_posts + limit - 1) // limit
    
    return jsonify({
        'user_id': user_id,
        'posts': posts_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_posts': total_posts,
            'per_page': limit
        }
    }), 200

@app.route('/users/<int:user_id>', methods=['PUT'])
@token_required
def update_user(authenticated_user_id, user_id):
    # Users can only update their own profile
    if authenticated_user_id != user_id:
        return jsonify({'error': 'Unauthorized - You can only update your own profile'}), 403
    
    data = request.get_json()
    bio = data.get('bio')
    email = data.get('email')
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    try:
        cursor.execute('UPDATE users SET bio = ?, email = ? WHERE id = ?',
                       (bio, email, user_id))
        conn.commit()
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'User not found'}), 404
        
        conn.close()
        return jsonify({'message': 'Profile updated successfully'}), 200
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Email already in use'}), 409


@app.route('/posts/search', methods=['GET'])
def search_posts():
    query = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    offset = (page - 1) * limit
    
    if not query:
        return jsonify({'error': 'Search query required (use ?q=keyword)'}), 400
    
    search_pattern = f'%{query}%'
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get total count
    cursor.execute('''
        SELECT COUNT(*) FROM posts 
        WHERE title LIKE ? OR content LIKE ?
    ''', (search_pattern, search_pattern))
    total_results = cursor.fetchone()[0]
    
    # Get paginated results
    cursor.execute('''
        SELECT posts.id, posts.title, posts.content, posts.cover_image,
               posts.created_at, posts.updated_at,
               users.id, users.username, users.email
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.title LIKE ? OR posts.content LIKE ?
        ORDER BY posts.created_at DESC
        LIMIT ? OFFSET ?
    ''', (search_pattern, search_pattern, limit, offset))
    
    posts = cursor.fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5],
            'author': {
                'id': post[6],
                'username': post[7],
                'email': post[8]
            }
        })
    
    total_pages = (total_results + limit - 1) // limit
    
    return jsonify({
        'query': query,
        'results': posts_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_results': total_results,
            'per_page': limit
        }
    }), 200

@app.route('/posts/<int:post_id>/full', methods=['GET'])
def get_post_with_counts(post_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get post with author info
    cursor.execute('''
        SELECT posts.id, posts.title, posts.content, posts.cover_image,
               posts.created_at, posts.updated_at, posts.user_id,
               users.username, users.email
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.id = ?
    ''', (post_id,))
    
    post = cursor.fetchone()
    
    if post is None:
        conn.close()
        return jsonify({'error': 'Post not found'}), 404
    
    # Get comment count
    cursor.execute('SELECT COUNT(*) FROM comments WHERE post_id = ?', (post_id,))
    comment_count = cursor.fetchone()[0]
    
    # Get like count
    cursor.execute('SELECT COUNT(*) FROM likes WHERE post_id = ?', (post_id,))
    like_count = cursor.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        'id': post[0],
        'title': post[1],
        'content': post[2],
        'cover_image': post[3],
        'created_at': post[4],
        'updated_at': post[5],
        'author': {
            'id': post[6],
            'username': post[7],
            'email': post[8]
        },
        'comment_count': comment_count,
        'like_count': like_count
    }), 200


@app.route('/posts/popular', methods=['GET'])
def get_popular_posts():
    limit = request.args.get('limit', 10, type=int)
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get posts with like counts, ordered by most likes
    cursor.execute('''
        SELECT posts.id, posts.title, posts.content, posts.cover_image,
               posts.created_at, posts.updated_at,
               users.id, users.username, users.email,
               COUNT(likes.id) as like_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN likes ON posts.id = likes.post_id
        GROUP BY posts.id
        ORDER BY like_count DESC, posts.created_at DESC
        LIMIT ?
    ''', (limit,))
    
    posts = cursor.fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5],
            'author': {
                'id': post[6],
                'username': post[7],
                'email': post[8]
            },
            'like_count': post[9]
        })
    
    return jsonify({
        'popular_posts': posts_list,
        'count': len(posts_list)
    }), 200

@app.route('/posts/recent', methods=['GET'])
def get_recent_posts():
    limit = request.args.get('limit', 10, type=int)
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get posts from last 24 hours
    cursor.execute('''
        SELECT posts.id, posts.title, posts.content, posts.cover_image,
               posts.created_at, posts.updated_at,
               users.id, users.username, users.email
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.created_at >= datetime('now', '-1 day')
        ORDER BY posts.created_at DESC
        LIMIT ?
    ''', (limit,))
    
    posts = cursor.fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'id': post[0],
            'title': post[1],
            'content': post[2],
            'cover_image': post[3],
            'created_at': post[4],
            'updated_at': post[5],
            'author': {
                'id': post[6],
                'username': post[7],
                'email': post[8]
            }
        })
    
    return jsonify({
        'recent_posts': posts_list,
        'count': len(posts_list)
    }), 200

@app.route('/users/<int:user_id>/stats', methods=['GET'])
def get_user_stats(user_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    
    if user is None:
        conn.close()
        return jsonify({'error': 'User not found'}), 404
    
    # Get post count
    cursor.execute('SELECT COUNT(*) FROM posts WHERE user_id = ?', (user_id,))
    post_count = cursor.fetchone()[0]
    
    # Get comment count
    cursor.execute('SELECT COUNT(*) FROM comments WHERE user_id = ?', (user_id,))
    comment_count = cursor.fetchone()[0]
    
    # Get total likes received on user's posts
    cursor.execute('''
        SELECT COUNT(*) FROM likes
        WHERE post_id IN (SELECT id FROM posts WHERE user_id = ?)
    ''', (user_id,))
    likes_received = cursor.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        'user_id': user_id,
        'username': user[0],
        'stats': {
            'total_posts': post_count,
            'total_comments': comment_count,
            'total_likes_received': likes_received
        }
    }), 200


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)

