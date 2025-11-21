# -*- coding: utf-8 -*-
"""
Main application file for initializing the database, interacting with Gemini,
and populating the database based on structured prompt jobs.
"""

import os
import json
import random
import re
import sys
import subprocess
import time
import shutil # Import shutil for file copying
# import ipdb
import yaml
import argparse
import google.generativeai as genai
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
import configparser
from google.api_core.exceptions import ResourceExhausted, InternalServerError

from localization import get_translator, DEFAULT_LANGUAGE

# Initialize translator for English
_ = get_translator('en')

# --- Configuration File Setup ---
def setup_config_files():
    files_to_check = {
        "prompts.yaml": "prompts.yaml.default",
        "config.ini": "config.ini.default"
    }

    for dest_file, src_file in files_to_check.items():
        if not os.path.exists(dest_file):
            print(_("copying_file", source_file=src_file, destination_file=dest_file))
            shutil.copy(src_file, dest_file)
        else:
            print(_("file_exists_skipping", file_name=dest_file))

setup_config_files()

# Import data classes (used for structure reference)
try:
    from functions import get_info_from_keepass
    KEEPASS_ENABLED = True
except ImportError:
    KEEPASS_ENABLED = False
from classes import (
    Base, World, Rule, SpecificConstraint, GameConfiguration, EndCondition,
    SuccessCriterion, PromptHistory, GameConfigurationFactory
)
from localization import get_translator, DEFAULT_LANGUAGE

# Initialize translator for English
_ = get_translator('en')

QTY_BY_REQUEST = 10

def parse_arguments():
    tm = time.time()
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description=_("argparse_description"),
        epilog="""
Examples:
  # Start a new session and populate the database
  python main.py

  # Start a new session, force table recreation, and populate
  python main.py --createtable

  # Continue a previous session
  python main.py --session_id session_1763566708

  # Export the database to a default file (e.g., export_1763490253.637625.sql)
  python main.py --export

  # Export the database to a specific file
  python main.py --export my_database_dump.sql

  # Display
    streamlit run app.py

""",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        '--createtable',
        action='store_true',
        help=_('argparse_createtable')
    )
    parser.add_argument(
        '--createparty',
        action='store_true',
        help=_('argparse_createparty')
    )
    parser.add_argument(
        '--export',
        type=str,
        nargs='?',
        const=f'export_{tm}.sql',
        default=None,
        help=_('argparse_export')
    )
    parser.add_argument(
        '--session_id',
        type=str,
        default=None,
        help=_('argparse_session_id')
    )
    return parser.parse_args()

# --- SQLAlchemy Initialization ---

def get_db_config():
    """Reads database configuration from config.ini."""
    config = configparser.ConfigParser()
    config_file = "config.ini"
    
    if not os.path.exists(config_file):
        raise FileNotFoundError(_("config_not_found", config_file=config_file))
    
    config.read(config_file)
    
    if 'database' not in config:
        raise ValueError(_("config_section_missing"))
        
    return config['database']

try:
    db_config = get_db_config()
    DB_USER = db_config.get('user', 'root')
    if KEEPASS_ENABLED:
        print(_("keepass_found"))
        DB_PASSWORD = get_info_from_keepass()
    else:
        DB_PASSWORD = db_config.get('password')
        if not DB_PASSWORD:
            raise ValueError(_("db_password_missing"))
    DB_HOST = db_config.get('host', 'localhost')
    DB_NAME = db_config.get('name', 'PROMPT_JDR')

    DATABASE_URL = f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"

    engine = create_engine(DATABASE_URL, echo=False)
    Session = sessionmaker(bind=engine)

    from sqlalchemy_utils import database_exists, create_database
    if not database_exists(engine.url):
        print(_("db_not_found", DB_NAME=DB_NAME))
        create_database(engine.url)
        print(_("db_created"))

except (FileNotFoundError, ValueError) as e:
    print(_("db_setup_error", e=e))
    print(_("ensure_config_exists"))
    exit(1)

# --- Schema Definition and Handling ---

db_tables = {
    'WORLD': World,
    'RULE': Rule,
    'SPECIFIC_CONSTRAINT': SpecificConstraint,
    'SUCCESS_CRITERION': SuccessCriterion,
    'END_CONDITION': EndCondition
}

def create_db_schema(force_recreation=False):
    """
    Manages the database schema using SQLAlchemy ORM. If force_recreation is True,
    it drops and recreates all tables. Otherwise, it only creates tables if they
    don't already exist.
    """
    inspector = inspect(engine)
    
    if not force_recreation and inspector.get_table_names():
        print(_("schema_exists"))
        return

    if force_recreation:
        print(_("forcing_recreation"))
        Base.metadata.drop_all(engine)
        print(_("tables_dropped"))

    print(_("creating_schema"))
    Base.metadata.create_all(engine)
    print(_("schema_created"))

def execute_sql_script(script_path, session=None):
    """Executes a SQL script from a file."""
    print(_("executing_sql_script", script_name=script_path))
    if not os.path.exists(script_path):
        print(_("sql_script_not_found", script_name=script_path))
        return

    _session = session if session else Session()
    try:
        with open(script_path, 'r', encoding='utf-8') as f:
            sql_commands = f.read()
        
        for cmd in sql_commands.split(';'):
            if cmd.strip():
                _session.execute(text(cmd))
        
        if not session: # Only commit and close if we created the session internally
            _session.commit()
            _session.close()
        print(_("sql_script_success", script_name=script_path))
    except Exception as e:
        if not session: # Only rollback and close if we created the session internally
            _session.rollback()
            _session.close()
        print(_("sql_script_error", script_name=script_path, e=e))
        raise # Re-raise the exception if it's not handled by an external session


# --- Gemini and Data Handling ---

def save_chat_history(session_id, history):
    """Saves the chat history to a JSON file."""
    sessions_dir = '.sessions'
    if not os.path.exists(sessions_dir):
        os.makedirs(sessions_dir)
    history_path = os.path.join(sessions_dir, f'{session_id}.json')
    
    serializable_history = []
    for content in history:
        try:
            entry = {'role': content.role, 'parts': [part.text for part in content.parts]}
            serializable_history.append(entry)
        except Exception as e:
            print(_("history_serialization_warning", e=e))

    with open(history_path, 'w', encoding='utf-8') as f:
        json.dump(serializable_history, f, indent=2)

def load_chat_history(session_id):
    """Loads chat history from a JSON file."""
    history_path = os.path.join('.sessions', f'{session_id}.json')
    if os.path.exists(history_path):
        with open(history_path, 'r', encoding='utf-8') as f:
            try:
                history = json.load(f)
                print(_("history_loaded", session_id=session_id))
                return history
            except json.JSONDecodeError:
                print(_("history_parse_warning", session_id=session_id))
                return []
    return []

def initialize_gemini_chat(session_id):
    """
    Initializes the Gemini 'flash' model.
    """
    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(_("gemini_api_key_missing"))
        genai.configure(api_key=api_key)
        # model = genai.GenerativeModel('gemini-3-pro-preview',
        # model = genai.GenerativeModel('gemini-2.5-flash',
        model = genai.GenerativeModel('gemini-2.0-flash',
                                      generation_config={"response_mime_type": "application/json"})
        
        history = load_chat_history(session_id)
        chat = model.start_chat(history=history)
        print(_("gemini_initialized"))
        return chat
    except Exception as e:
        print(_("gemini_init_error", e=e))
        return None

def clean_and_parse_json(raw_text: str):
    """
    Cleans markdown formatting from a string and parses it as JSON.
    """
    match = re.search(r'```json\s*([\s\S]*?)\s*```', raw_text)
    json_text = match.group(1) if match else raw_text
    return json.loads(json_text)

def populate_from_gemini(gemini_chat_session, job, first_prompt=None):
    """
    Executes a single prompt job: sends a prompt to Gemini, parses the response,
    and populates the target database table using SQLAlchemy ORM.
    """
    print(_("running_job", job_id=job['id']))
    print(_("job_description", description=job['description']))

    try:

        # 1. Send prompt to Gemini
        print(_("sending_prompt"))
        message = ""
        if first_prompt is not None :
            message = message + first_prompt
        message = message + job['prompt']
        response = gemini_chat_session.send_message(message)
        
        # 2. Parse response
        print(_("parsing_response"))
        
        data = json.loads(response.text) # clean_and_parse_json(response.text)

        if isinstance(data, dict):
            key_with_list = next((k for k, v in data.items() if isinstance(v, list)), None)
            if key_with_list:
                items_list = data[key_with_list]
        
        elif isinstance(data, list):
            items_list = next((v for d in data if isinstance(d, dict) for v in d.values() if isinstance(v, list)), data)

        else :
             raise ValueError("Parsed JSON does not contain a list or dict of items.")

        # ipdb.set_trace()
        print(_("parsing_success", count=len(items_list)))

        # 3. Prepare data for insertion
        records_to_insert = []
        target_model = db_tables[job['target_table']]
        
        for item_dict in items_list:
            record_data = {}
            for column_map in job['columns']:
                db_col = column_map['name']
                json_key = column_map['json_key']
                value = item_dict.get(json_key)
                if value:
                    record_data[db_col] = value
                else:
                    print(_("missing_key_warning", json_key=json_key, item_dict=item_dict))
            records_to_insert.append(target_model(**record_data))

        # 4. Insert into DB via ORM session
        if not records_to_insert:
            print(_("no_records_to_insert"))
            return

        session = Session()
        try:
            session.add_all(records_to_insert)
            session.commit()
            print(_("insert_success", count=len(records_to_insert), table_name=job['target_table']))
        except Exception as e:
            session.rollback()
            print(_("insert_error", job_id=job['id'], e=e))
        finally:
            session.close()

    except (json.JSONDecodeError, ValueError) as e:
        print(_("processing_error", job_id=job['id'], e=e))
        print(_("raw_response_header"))
        print(response.text if 'response' in locals() else _("no_response"))
        print(_("raw_response_footer"))
    # Let API errors like ResourceExhausted propagate to the main loop for retry handling.

def export_database(output_filename):
    """Exports the database to a SQL file using mysqldump."""
    print(_("exporting_db", output_filename=output_filename))
    
    try:
        db_config = get_db_config()
        db_user = db_config.get('user', 'root')
        if KEEPASS_ENABLED:
            db_password = get_info_from_keepass()
        else:
            db_password = db_config.get('password')
        db_host = db_config.get('host', 'localhost')
        db_name = db_config.get('name', 'PROMPT_JDR')

        dump_command = [
            'mysqldump',
            f'--host={db_host}',
            f'--user={db_user}',
            db_name
        ]
        
        mysql_env = os.environ.copy()
        mysql_env['MYSQL_PWD'] = db_password

        with open(output_filename, 'w', encoding='utf-8') as f:
            process = subprocess.run(
                dump_command,
                check=True,
                text=True,
                env=mysql_env,
                stdout=f
            )
        
        print(_("export_success", db_name=db_name, output_filename=output_filename))

    except FileNotFoundError:
        print(_("mysqldump_not_found"))
    except subprocess.CalledProcessError as e:
        print(_("export_error", e=e))
        if e.stderr:
            print(_("export_stderr", stderr=e.stderr))
    except Exception as e:
        print(_("unexpected_export_error", e=e))
def handle_quota_error(e, max_retries=3):
    """
    Handles ResourceExhausted exceptions by waiting for the suggested retry delay.
    """
    delay_seconds = 60  # Default delay
    
    # Try to parse the recommended delay from the error message
    error_str = str(e)
    match = re.search(r"Please retry in ([\d.]+)s", error_str)
    
    if match:
        try:
            # Add a small buffer to the suggested delay
            delay_seconds = float(match.group(1)) + 1
        except (ValueError, IndexError):
            # Fallback to default if parsing fails
            pass

    print(_("quota_exceeded", delay_seconds=delay_seconds))
    time.sleep(delay_seconds)
    print(_("retrying_request"))

def main():
    """
    Main function to initialize the database and populate it using prompt jobs.
    """
    args = parse_arguments()

    if args.export:
        export_database(args.export)
        return

    if args.createparty:
        session = Session()
        try:
            factory = GameConfigurationFactory(session)
            factory.create_configuration_for_each_world()
        finally:
            session.close()
        return

    # --- Session Management ---
    session_id = args.session_id
    if not session_id:
        session_id = f"session_{int(time.time())}"
        print(_("new_session", session_id=session_id))
    else:
        print(_("continuing_session", session_id=session_id))

    print(_("task_starting"))
    
    # 1. Set up the database schema
    print(_("step1"))
    create_db_schema(force_recreation=args.createtable)

    # Execute default insert scripts
    if (args.createtable):
        execute_sql_script('default_insert.sql')
        execute_sql_script('default_insert_FR.sql')

    # session = Session()
    # try:
    #     # ID gestion de l'ID
    #     criterion_objects = [SuccessCriterion(**data) for data in success_criteria_data]
    #     session.add_all(criterion_objects)
    #     session.add_all(criterion_objects)
    #     session.add_all(criterion_objects)
    #     session.commit()
    # except Exception as e:
    #     session.rollback()
    #     print(f"Error during database insertion for job '{job['id']}': {e}")
    # finally:
    #     session.close()

    # 2. Initialize the Gemini chat model
    print(_("step2"))
    gemini_chat_session = initialize_gemini_chat(session_id)

    if not gemini_chat_session:
        print(_("setup_failed"))
        return

    # 3. Load and run prompt jobs
    print(_("step3"))
    try:
        with open("prompts.yaml", "r", encoding="utf-8") as f:
            prompt_jobs_data = yaml.safe_load(f)
            prompt_jobs = prompt_jobs_data.get('prompt_jobs', [])
            first_prompt = prompt_jobs_data.get('global_context', None)
        
        if not prompt_jobs:
            print(_("no_prompt_jobs"))
            return
        
        for job in prompt_jobs:
            current = 0
            while current < job['quantity'] :
                try :
                    if job['target_table'] in db_tables:
                        if first_prompt is not None :
                            populate_from_gemini(gemini_chat_session, job, first_prompt)
                            first_prompt = None  
                        else :
                            populate_from_gemini(gemini_chat_session, job)
                        
                        save_chat_history(session_id, gemini_chat_session.history)
                        current += QTY_BY_REQUEST
                    else:
                        print(_("skipping_job", job_id=job['id']))
                        print(_("table_not_defined", table_name=job['target_table']))
                        break
                        
                except (ResourceExhausted, InternalServerError) as e:
                    print(_("api_error", e=e))
                    handle_quota_error(e)
                except Exception as e:
                    print(_("unexpected_job_error", job_id=job['id'], e=e))
                    break
                

    except FileNotFoundError:
        print(_("prompts_yaml_not_found"))
    except yaml.YAMLError as e:
        print(_("prompts_yaml_error", e=e))

    print(_("task_finished"))

if __name__ == "__main__":
    main()
