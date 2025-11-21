# RPG Prompt Generator with Gemini

![Python Version](https://img.shields.io/badge/python-3.13+-blue.svg)

## 1. About the Project

This project is a Python application designed to dynamically generate detailed scenarios and prompts for role-playing games (RPGs). Its architecture uses the **Gemini** artificial intelligence as the central narrator of the adventure, relying on a structured database to build coherent and immersive stories.

The application consists of two main parts:
- A **population script** (`main.py`) that queries the Gemini API to generate narrative content (worlds, rules, conditions, etc.) and stores it in a MySQL database.
- A **web interface** (`app.py`) based on Streamlit to visualize and explore the generated data.

## 2. Core Concept: Gemini as Narrator

The goal is to transform Gemini into a custom Game Master (GM). Instead of giving it a simple instruction, the system provides a **complete set of specifications** for each game, based on four pillars:

1.  **The World:** The context and atmosphere of the game.
2.  **Specific Rules:** A set of constraints that the narrator (Gemini) must enforce.
3.  **End Condition:** The main objective that, once achieved, ends the adventure.
4.  **Success Criteria:** Secondary objectives to evaluate player performance.

## 3. Features

![interface](assets/capture.png)

- **AI-Powered Content Generation:** Uses structured prompts (via `prompts.yaml`) to generate rich and varied content with Gemini.
- **Automatic Schema Creation:** The database structure is created automatically from SQLAlchemy models.
- **Session Management:** Saves and resumes conversation history with Gemini for continuous generation sessions.
- **Data Visualization:** Simple and interactive web interface to view rules, scenarios, and other game elements.
- **Data Export:** Functionality to export the database in SQL format.

## 4. Prerequisites

Before you begin, ensure you have the following installed:

- **Python 3.13+**
- **MySQL** (or a compatible database server)
- **MySQL Dump** (`mysqldump`) for the export functionality.
- A **Google AI Studio** account and a **Gemini API key**.

## 5. Installation and Configuration

Follow these steps to set up the project:

**1. Clone the Repository**
```bash
git clone <REPOSITORY_URL>
cd gen_prompt_wbdd
```

**2. Install Python Dependencies**
It is recommended to use a virtual environment.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt 
# Or if you use uv
uv pip install -r requirements.txt
```

**3. Configure the Database**
- Create a database on your MySQL server (e.g., `PROMPT_JDR`).
- Copy the `config.ini.default` file to `config.ini`.
- Edit `config.ini` with your database information (host, user, database name, and **password**).

**4. Configure Secrets**
- The database password is read from the `config.ini` file.
- Export your Gemini API key to your environment:
```bash
export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
```

## 6. Usage

The application has two main entry points.

**A. Populate the Database (`main.py`)**

This script contacts the Gemini API to generate content.

- **Start a new generation session:**
  The script will create the database and tables if they do not exist.
  ```bash
  python main.py
  ```

- **Force table recreation:**
  Warning: This will delete all existing data.
  ```bash
  python main.py --createtable
  ```

- **Export the database:**
  ```bash
  python main.py --export my_backup.sql
  ```

To see all options, use the help command:
```bash
python main.py --help
```

**B. Visualize the Data (`app.py`)**

This script launches a local web application to explore the data.

```bash
streamlit run app.py
```

Open your browser to the displayed address (usually `http://localhost:8501`).

## 7. Project File Structure

```
/
├── app.py                # Streamlit web application for visualization.
├── main.py               # Main script for DB population.
├── classes.py            # SQLAlchemy data models (ORM).
├── prompts.yaml          # Configuration file for Gemini prompts.
├── config.ini            # Database configuration file (to be created).
├── config.ini.default    # Template for the configuration file.
├── default_insert.sql    # Sample data in English.
├── pyproject.toml        # Project definition and dependencies.
└── .sessions/            # Folder where Gemini chat history is saved.
```
