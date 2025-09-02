# VitalSense - Health & Fitness Tracker

A comprehensive health and fitness tracking application with AI-powered insights and recommendations.

## 🏗️ Project Structure

```
vitalsense/
├── backend/                 # FastAPI backend
│   ├── __init__.py
│   ├── main.py             # FastAPI application entry point
│   ├── database.py         # Database configuration
│   ├── models.py           # SQLAlchemy models
│   └── routers/            # API route handlers
│       ├── __init__.py
│       ├── users.py        # User management
│       ├── workouts.py     # Workout tracking
│       ├── sleep.py        # Sleep tracking
│       └── feedback.py     # Feedback system
├── rag/                    # RAG (Retrieval-Augmented Generation) system
│   ├── __init__.py
│   ├── retriever.py        # Document retrieval
│   ├── generator.py        # Response generation
│   └── fallback.py         # Fallback responses
├── frontend/               # Streamlit frontend
│   ├── __init__.py
│   └── app.py             # Streamlit application
├── tests/                  # Test suite
│   ├── __init__.py
│   └── test_smoke.py      # Smoke tests
├── .env.example           # Environment variables template
├── requirements.txt       # Python dependencies
├── Makefile              # Development commands
├── .gitignore            # Git ignore rules
└── .pre-commit-config.yaml # Code quality hooks
```

<img width="1914" height="957" alt="Screen Shot 2025-09-02 at 7 09 09 PM" src="https://github.com/user-attachments/assets/4f7afee8-8efc-42c6-913e-8fc05f8ab44b" />
<img width="1922" height="949" alt="Screen Shot 2025-09-02 at 7 09 26 PM" src="https://github.com/user-attachments/assets/e9b7a0ee-bf47-4df5-b8ad-50141fd3be38" />


https://github.com/user-attachments/assets/6beb3855-f87e-4834-95d2-01e22ef90af3


https://github.com/user-attachments/assets/738a04e0-9ced-40a8-a715-d0295a94e281






## 🚀 Features

### Core Functionality

- **User Management**: Create, update, and manage user profiles
- **Workout Tracking**: Log workouts with type, duration, and calories burned
- **Sleep Monitoring**: Track sleep duration, quality, and patterns
- **Feedback System**: Collect and manage user feedback

### AI-Powered Features

- **RAG System**: Retrieval-Augmented Generation for intelligent responses
- **Health Insights**: AI-generated health and fitness recommendations
- **Personalized Advice**: Context-aware suggestions based on user data
- **Fallback System**: Reliable responses when external APIs are unavailable

### User Interface

- **Modern Dashboard**: Real-time metrics and analytics
- **Interactive Charts**: Visualize health and fitness data
- **Responsive Design**: Works on desktop and mobile devices
- **Chat Interface**: AI assistant for health queries

## 🛠️ Technology Stack

### Backend

- **FastAPI**: Modern, fast web framework
- **SQLAlchemy**: Database ORM
- **Alembic**: Database migrations
- **Pydantic**: Data validation

### Frontend

- **Streamlit**: Rapid web app development
- **Plotly**: Interactive data visualization
- **Pandas**: Data manipulation

### AI/ML

- **OpenAI GPT**: Language model for responses
- **Sentence Transformers**: Text embeddings
- **FAISS**: Vector similarity search

### Database

- **SQLite**: Default database (can be PostgreSQL/MySQL)

## 📋 Prerequisites

- Python 3.9+
- pip
- Git

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd vitalsense
```

### 2. Install Dependencies

```bash
make install
```

### 3. Setup Environment

```bash
make setup
```

### 4. Configure Environment Variables

Edit the `.env` file with your configuration:

```bash
cp env.example .env
# Edit .env with your settings
```

### 5. Run the Application

#### Backend (FastAPI)

```bash
make run
```

The API will be available at: http://localhost:8000

- API Documentation: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

#### Frontend (Streamlit)

```bash
make run-frontend
```

The frontend will be available at: http://localhost:8501

## 📚 API Documentation

### Users Endpoints

- `POST /api/v1/users/` - Create a new user
- `GET /api/v1/users/` - Get all users
- `GET /api/v1/users/{user_id}` - Get specific user
- `PUT /api/v1/users/{user_id}` - Update user
- `DELETE /api/v1/users/{user_id}` - Delete user

### Workouts Endpoints

- `POST /api/v1/workouts/` - Create a new workout
- `GET /api/v1/workouts/` - Get all workouts
- `GET /api/v1/workouts/user/{user_id}` - Get user's workouts
- `GET /api/v1/workouts/stats/user/{user_id}` - Get workout statistics

### Sleep Endpoints

- `POST /api/v1/sleep/` - Create a new sleep record
- `GET /api/v1/sleep/` - Get all sleep records
- `GET /api/v1/sleep/user/{user_id}` - Get user's sleep records
- `GET /api/v1/sleep/stats/user/{user_id}` - Get sleep statistics

### Feedback Endpoints

- `POST /api/v1/feedback/` - Submit feedback
- `GET /api/v1/feedback/` - Get all feedback
- `GET /api/v1/feedback/stats/overview` - Get feedback statistics

## 🧪 Testing

Run the test suite:

```bash
make test
```

Run specific test categories:

```bash
# API tests
pytest tests/test_smoke.py::TestVitalSenseAPI -v

# User operations
pytest tests/test_smoke.py::TestUserOperations -v

# RAG components
pytest tests/test_smoke.py::TestRAGComponents -v
```

## 🔧 Development

### Code Quality

```bash
# Format code
make format

# Run linting
make lint

# Run security checks
make security
```

### Database Operations

```bash
# Run migrations
make migrate

# Reset database
make reset-db

# Backup database
make backup
```

### Pre-commit Hooks

```bash
# Install pre-commit hooks
make init-hooks
```

## 🐳 Docker Support

Build and run with Docker:

```bash
# Build image
make docker-build

# Run container
make docker-run
```

## 📊 Monitoring and Logging

- Application logs: `logs/vitalsense.log`
- API health check: `GET /health`
- Database status: Check connection in `/health` endpoint

## 🔒 Security

- Password hashing with bcrypt
- CORS configuration
- Input validation with Pydantic
- SQL injection protection with SQLAlchemy

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes
4. Run tests: `make test`
5. Format code: `make format`
6. Commit your changes: `git commit -m 'Add feature'`
7. Push to the branch: `git push origin feature-name`
8. Submit a pull request

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:

- Create an issue in the repository
- Check the API documentation at `/docs`
- Review the test files for usage examples

## 🔮 Roadmap

- [ ] Mobile app development
- [ ] Integration with wearable devices
- [ ] Advanced analytics and insights
- [ ] Social features and challenges
- [ ] Nutrition tracking
- [ ] Goal setting and progress tracking
- [ ] Export data functionality
- [ ] Multi-language support

## 📈 Performance

- FastAPI provides high performance with async support
- SQLAlchemy with connection pooling
- FAISS for efficient vector search
- Caching for frequently accessed data

## 🔧 Configuration

Key configuration options in `.env`:

```bash
# Database
DATABASE_URL=sqlite:///./vitalsense.db

# OpenAI (for RAG)
OPENAI_API_KEY=your_api_key

# Server
HOST=0.0.0.0
PORT=8000

# Security
SECRET_KEY=your_secret_key
```

## 📊 Data Models

### User

- Basic profile information
- Health metrics (age, weight, height)
- Account status

### Workout

- Workout type and duration
- Calories burned
- Notes and date

### Sleep Record

- Sleep duration and quality
- Bedtime and wake time
- Sleep notes

### Feedback

- Feedback type and content
- Rating and status
- User association

---

**VitalSense** - Your Personal Health & Fitness Companion 💪
