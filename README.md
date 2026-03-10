# AI Lead Generation System

A comprehensive Personal AI Lead Generation Agent Web Application built with a modern, high-performance tech stack. This application automates the process of finding, scraping, and analyzing potential leads using Playwright and Google's Generative AI.

## 🚀 Features

- **Automated Lead Scraping**: Uses Playwright and BeautifulSoup4 to extract leads from various online sources.
- **AI-Powered Analysis**: Integrates with Google GenAI to analyze and qualify leads intelligently.
- **Modern Dashboard**: A fast, responsive frontend built with Next.js 15, React 19, and Tailwind CSS 4.
- **Robust API**: High-performance backend built with FastAPI and SQLAlchemy (Async).
- **Smooth Animations**: Uses Framer Motion for a premium, dynamic user experience.

## 🛠️ Technology Stack

### Frontend
- **Framework**: Next.js 15 (React 19)
- **Styling**: Tailwind CSS 4, PostCSS
- **Animations**: Framer Motion
- **Icons**: Lucide React
- **Language**: TypeScript

### Backend
- **Framework**: FastAPI
- **Database**: SQLite with SQLAlchemy (Asyncio) and aiosqlite
- **Scraping**: Playwright, BeautifulSoup4, lxml
- **AI Integration**: Google GenAI (`google-genai`)
- **Validation**: Pydantic v2

## 📁 Project Structure

- `/frontend`: Next.js web dashboard for managing and viewing AI-generated leads.
- `/backend`: FastAPI service that handles the lead generation pipeline, database operations, and AI analysis.

## ⚙️ Getting Started

### Prerequisites
- Node.js (for frontend)
- Python 3.9+ (for backend)

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create a virtual environment and activate it:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\\Scripts\\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure environment variables (e.g., Google GenAI API key) in `.env`.
5. Start the backend server:
   ```bash
   uvicorn app.main:app --reload
   ```

### Frontend Setup
1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```

## 📄 License

This project is for personal use as an AI Lead Generation tool.
