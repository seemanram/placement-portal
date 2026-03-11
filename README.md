# Placement Portal Application

A simple web application for managing campus recruitment activities at an institute.

## Prerequisites

- Python 3.x
- pip (Python package installer)

## Installation

1. Clone or extract the project folder.
2. Open a terminal/command prompt in the project root directory (`IITM`).
3. Install the required dependencies:

```bash
pip install Flask Flask-SQLAlchemy Flask-Login Werkzeug
```

## Running the App

1. In the terminal, run the following command:

```bash
python app.py
```

2. Open your web browser and go to `http://127.0.0.1:5000/`.

## Accounts

### 1. Admin (Pre-created)
- **Username:** `admin`
- **Password:** `admin123`

### 2. Company
- Register a new account as a "Company".
- Account must be approved by the **Admin** before you can log in and post drives.

### 3. Student
- Register a new account as a "Student".
- You can browse approved drives and apply immediately.

## Key Features
- **Admin:** Approve/Reject companies and drives, manage users, search student records.
- **Company:** Post placement drives, view student applicants, shortlist candidates.
- **Student:** Upload resume, apply for drives based on CGPA eligibility, track status.
