# Blog API

A professional RESTful API for a full-featured blogging platform built with Flask and SQLite. This API supports user authentication, post management, comments, likes, and advanced search functionality.

## Features

- **User Management**: Registration, login, profile updates
- **JWT Authentication**: Secure token-based authentication
- **Post Management**: Create, read, update, delete blog posts
- **Image Uploads**: Support for post cover images
- **Comments System**: Create and manage comments on posts
- **Like System**: Toggle likes on posts
- **Search Functionality**: Full-text search across posts
- **Pagination**: Efficient pagination for all list endpoints
- **User Statistics**: Analytics on user activity
- **Popular & Recent Posts**: Curated post feeds

## Tech Stack

- **Framework**: Flask 3.0.0
- **Database**: SQLite3
- **Authentication**: JWT (PyJWT 2.8.0)
- **Password Hashing**: bcrypt 4.1.1
- **File Handling**: Werkzeug utilities

## Installation

1. Clone the repository
2. Create a virtual environment:
   ```bash
   python -m venv venv
   ```
3. Activate the virtual environment:
   - Windows: `venv\Scripts\activate`
   - Unix/MacOS: `source venv/bin/activate`
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Run the application:
   ```bash
   python app.py
   ```

The API will be available at `http://localhost:5000`

## Database Schema

### Users Table
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    bio TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
```

### Posts Table
```sql
CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    cover_image TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
)
```

### Comments Table
```sql
CREATE TABLE comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (post_id) REFERENCES posts(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
)
```

### Likes Table
```sql
CREATE TABLE likes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(post_id, user_id),
    FOREIGN KEY (post_id) REFERENCES posts(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
)
```

## Authentication

Protected endpoints require a JWT token in the Authorization header:
```
Authorization: Bearer <your_jwt_token>
```

Obtain a token by logging in via the `/login` endpoint.

---

## API Endpoints

### Authentication & User Management

#### 1. Register User
**POST** `/register`

Create a new user account.

**Request Body:**
```json
{
  "username": "johndoe",
  "email": "john@example.com",
  "password": "securepassword123",
  "bio": "Software developer and tech enthusiast"
}
```

**Response (201):**
```json
{
  "message": "User registered successfully",
  "user_id": 1
}
```

**Error Responses:**
- `400`: Missing required fields
- `409`: Username or email already exists

---

#### 2. Login
**POST** `/login`

Authenticate and receive a JWT token.

**Request Body:**
```json
{
  "username": "johndoe",
  "password": "securepassword123"
}
```

**Response (200):**
```json
{
  "message": "Login successful",
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Error Responses:**
- `400`: Missing credentials
- `401`: Invalid username or password

---

#### 3. Get User Profile
**GET** `/users/<user_id>`

Retrieve a user's public profile information.

**Response (200):**
```json
{
  "id": 1,
  "username": "johndoe",
  "email": "john@example.com",
  "bio": "Software developer and tech enthusiast",
  "created_at": "2025-10-16 10:30:00"
}
```

**Error Response:**
- `404`: User not found

---

#### 4. Update User Profile
**PUT** `/users/<user_id>`

Update the authenticated user's profile. Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "email": "newemail@example.com",
  "bio": "Updated bio information"
}
```

**Response (200):**
```json
{
  "message": "Profile updated successfully"
}
```

**Error Responses:**
- `401`: Token missing or invalid
- `403`: Unauthorized (can only update own profile)
- `404`: User not found
- `409`: Email already in use

---

#### 5. Get User Statistics
**GET** `/users/<user_id>/stats`

Retrieve statistics for a specific user.

**Response (200):**
```json
{
  "user_id": 1,
  "username": "johndoe",
  "stats": {
    "total_posts": 15,
    "total_comments": 42,
    "total_likes_received": 128
  }
}
```

**Error Response:**
- `404`: User not found

---

### Post Management

#### 6. Create Post
**POST** `/posts`

Create a new blog post. Requires authentication. Supports multipart/form-data for image uploads.

**Headers:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**Form Data:**
- `title` (required): Post title
- `content` (required): Post content
- `cover_image` (optional): Image file (png, jpg, jpeg, gif)

**Response (201):**
```json
{
  "message": "Post created successfully",
  "post_id": 1,
  "cover_image": "uploads/1729077600_image.jpg"
}
```

**Error Responses:**
- `400`: Missing title or content
- `401`: Token missing or invalid
- `500`: Failed to create post

---

#### 7. Get All Posts
**GET** `/posts`

Retrieve paginated list of all posts with comment and like counts.

**Query Parameters:**
- `page` (optional, default: 1): Page number
- `limit` (optional, default: 10): Posts per page

**Response (200):**
```json
{
  "posts": [
    {
      "id": 1,
      "title": "Getting Started with Flask",
      "content": "Flask is a lightweight web framework...",
      "cover_image": "uploads/1729077600_image.jpg",
      "created_at": "2025-10-16 10:30:00",
      "updated_at": "2025-10-16 10:30:00",
      "author": {
        "id": 1,
        "username": "johndoe",
        "email": "john@example.com"
      },
      "comment_count": 5,
      "like_count": 12
    }
  ],
  "pagination": {
    "current_page": 1,
    "total_pages": 3,
    "total_posts": 25,
    "per_page": 10,
    "has_next": true,
    "has_prev": false
  }
}
```

---

#### 8. Get Single Post
**GET** `/posts/<post_id>`

Retrieve a specific post by ID.

**Response (200):**
```json
{
  "post": {
    "id": 1,
    "title": "Getting Started with Flask",
    "content": "Flask is a lightweight web framework...",
    "cover_image": "uploads/1729077600_image.jpg",
    "created_at": "2025-10-16 10:30:00",
    "updated_at": "2025-10-16 10:30:00",
    "author": {
      "username": "johndoe",
      "email": "john@example.com"
    }
  }
}
```

**Error Responses:**
- `404`: Post not found
- `500`: Failed to retrieve post

---

#### 9. Get Post with Full Details
**GET** `/posts/<post_id>/full`

Retrieve a post with comment and like counts included.

**Response (200):**
```json
{
  "id": 1,
  "title": "Getting Started with Flask",
  "content": "Flask is a lightweight web framework...",
  "cover_image": "uploads/1729077600_image.jpg",
  "created_at": "2025-10-16 10:30:00",
  "updated_at": "2025-10-16 10:30:00",
  "author": {
    "id": 1,
    "username": "johndoe",
    "email": "john@example.com"
  },
  "comment_count": 5,
  "like_count": 12
}
```

**Error Response:**
- `404`: Post not found

---

#### 10. Update Post
**PUT** `/posts/<post_id>`

Update an existing post. Only the post author can update. Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**Form Data:**
- `title` (required): Updated title
- `content` (required): Updated content
- `cover_image` (optional): New image file

**Response (200):**
```json
{
  "message": "Post updated successfully",
  "cover_image": "uploads/1729077600_newimage.jpg"
}
```

**Error Responses:**
- `400`: Missing title or content
- `401`: Token missing or invalid
- `403`: Unauthorized (can only edit own posts)
- `404`: Post not found
- `500`: Failed to update post

---

#### 11. Delete Post
**DELETE** `/posts/<post_id>`

Delete a post. Only the post author can delete. Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "message": "Post deleted successfully"
}
```

**Error Responses:**
- `401`: Token missing or invalid
- `403`: Unauthorized (can only delete own posts)
- `404`: Post not found
- `500`: Failed to delete post

---

#### 12. Get User Posts
**GET** `/users/<user_id>/posts`

Retrieve all posts by a specific user with pagination.

**Query Parameters:**
- `page` (optional, default: 1): Page number
- `limit` (optional, default: 10): Posts per page

**Response (200):**
```json
{
  "user_id": 1,
  "posts": [
    {
      "id": 1,
      "title": "Getting Started with Flask",
      "content": "Flask is a lightweight web framework...",
      "cover_image": "uploads/1729077600_image.jpg",
      "created_at": "2025-10-16 10:30:00",
      "updated_at": "2025-10-16 10:30:00"
    }
  ],
  "pagination": {
    "current_page": 1,
    "total_pages": 2,
    "total_posts": 15,
    "per_page": 10
  }
}
```

**Error Response:**
- `404`: User not found

---

#### 13. Search Posts
**GET** `/posts/search`

Search posts by title or content with pagination.

**Query Parameters:**
- `q` (required): Search query
- `page` (optional, default: 1): Page number
- `limit` (optional, default: 10): Results per page

**Example:** `/posts/search?q=flask&page=1&limit=10`

**Response (200):**
```json
{
  "query": "flask",
  "results": [
    {
      "id": 1,
      "title": "Getting Started with Flask",
      "content": "Flask is a lightweight web framework...",
      "cover_image": "uploads/1729077600_image.jpg",
      "created_at": "2025-10-16 10:30:00",
      "updated_at": "2025-10-16 10:30:00",
      "author": {
        "id": 1,
        "username": "johndoe",
        "email": "john@example.com"
      }
    }
  ],
  "pagination": {
    "current_page": 1,
    "total_pages": 1,
    "total_results": 3,
    "per_page": 10
  }
}
```

**Error Response:**
- `400`: Search query required

---

#### 14. Get Popular Posts
**GET** `/posts/popular`

Retrieve posts ordered by like count.

**Query Parameters:**
- `limit` (optional, default: 10): Number of posts to return

**Response (200):**
```json
{
  "popular_posts": [
    {
      "id": 5,
      "title": "Advanced Python Techniques",
      "content": "Discover advanced Python patterns...",
      "cover_image": "uploads/1729077600_python.jpg",
      "created_at": "2025-10-15 14:20:00",
      "updated_at": "2025-10-15 14:20:00",
      "author": {
        "id": 2,
        "username": "pythonista",
        "email": "python@example.com"
      },
      "like_count": 45
    }
  ],
  "count": 10
}
```

---

#### 15. Get Recent Posts
**GET** `/posts/recent`

Retrieve posts from the last 24 hours.

**Query Parameters:**
- `limit` (optional, default: 10): Number of posts to return

**Response (200):**
```json
{
  "recent_posts": [
    {
      "id": 10,
      "title": "Today's Tech News",
      "content": "Breaking news in technology...",
      "cover_image": null,
      "created_at": "2025-10-16 09:15:00",
      "updated_at": "2025-10-16 09:15:00",
      "author": {
        "id": 3,
        "username": "newswriter",
        "email": "news@example.com"
      }
    }
  ],
  "count": 5
}
```

---

### Comments

#### 16. Create Comment
**POST** `/posts/<post_id>/comments`

Add a comment to a post. Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "content": "Great article! Thanks for sharing."
}
```

**Response (201):**
```json
{
  "message": "Comment created successfully",
  "comment_id": 1
}
```

**Error Responses:**
- `400`: Content is required
- `401`: Token missing or invalid
- `404`: Post not found

---

#### 17. Get Post Comments
**GET** `/posts/<post_id>/comments`

Retrieve all comments for a specific post.

**Response (200):**
```json
{
  "post_id": 1,
  "comments": [
    {
      "id": 1,
      "content": "Great article! Thanks for sharing.",
      "created_at": "2025-10-16 11:00:00",
      "author": {
        "id": 2,
        "username": "janedoe",
        "email": "jane@example.com"
      }
    }
  ],
  "count": 5
}
```

**Error Response:**
- `404`: Post not found

---

#### 18. Delete Comment
**DELETE** `/comments/<comment_id>`

Delete a comment. Only the comment author can delete. Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
```

**Response (204):**
No content (successful deletion)

**Error Responses:**
- `401`: Token missing or invalid
- `404`: Comment not found or unauthorized

---

### Likes

#### 19. Toggle Like
**POST** `/posts/<post_id>/like`

Like or unlike a post (toggle). Requires authentication.

**Headers:**
```
Authorization: Bearer <token>
```

**Response (201)** - When liking:
```json
{
  "message": "Post liked"
}
```

**Response (200)** - When unliking:
```json
{
  "message": "Post unliked"
}
```

**Error Responses:**
- `401`: Token missing or invalid
- `404`: Post not found

---

#### 20. Get Post Likes
**GET** `/posts/<post_id>/likes`

Retrieve all users who liked a post.

**Response (200):**
```json
{
  "post_id": 1,
  "like_count": 12,
  "liked_by": [
    {
      "user_id": 2,
      "username": "janedoe"
    },
    {
      "user_id": 3,
      "username": "bobsmith"
    }
  ]
}
```

**Error Response:**
- `404`: Post not found

---

### File Uploads

#### 21. Get Uploaded File
**GET** `/uploads/<filename>`

Serve uploaded image files.

**Example:** `/uploads/1729077600_image.jpg`

**Response:** Returns the image file

---

## Error Handling

The API uses standard HTTP status codes:

| Code | Description |
|------|-------------|
| 200 | Success |
| 201 | Created |
| 204 | No Content (successful deletion) |
| 400 | Bad Request (invalid input) |
| 401 | Unauthorized (invalid/missing token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not Found |
| 409 | Conflict (duplicate entry) |
| 500 | Internal Server Error |

## Security Considerations

- Passwords are hashed using bcrypt with salt
- JWT tokens for authentication
- FOREIGN KEY constraints enabled for referential integrity
- Secure filename handling for uploads
- User authorization checks for protected operations
- Allowed file extensions limited to: png, jpg, jpeg, gif

## Development

To run in development mode with debug enabled, modify `app.py`:

```python
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
```

## Deployment

This application is deployed on Vercel. The database uses SQLite, which is suitable for development and small-scale production use.

For production environments with higher traffic, consider:
- Migrating to PostgreSQL or MySQL
- Implementing rate limiting
- Adding request validation middleware
- Setting up CORS policies
- Using environment variables for SECRET_KEY
- Implementing refresh tokens
- Adding logging and monitoring

## License

This project is proprietary.

## Support

For issues or questions, please contact the development team.

