# display.py

import streamlit as st
import random
import configparser
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, joinedload

# Import custom modules from the project
try:
    from classes import (
        GameConfiguration, 
        GameConfigurationHaveEndCondition, 
        GameConfigurationHaveCriterion,
        World, 
        Rule, 
        EndCondition, 
        SuccessCriterion,
        SpecificConstraint
    )
    from scenario_template import display_scenario_template
    from localization import get_translator, DEFAULT_LANGUAGE
except ImportError as e:
    st.error(f"Erreur d'importation : {e}")
    st.error("Veuillez vous assurer que les fichiers 'classes.py', 'functions.py', 'scenario_template.py' et 'localization.py' sont présents.")
    st.stop()

try:
    from functions import get_info_from_keepass
except:
    pass

# --- Language Selection ---
if 'language' not in st.session_state:
    st.session_state.language = DEFAULT_LANGUAGE

with st.sidebar:
    st.header("Language / Langue")
    selected_language = st.radio(
        "Choose your language:",
        ("fr", "en"),
        index=0 if st.session_state.language == "fr" else 1,
        format_func=lambda lang: "Français" if lang == "fr" else "English",
    )
    if selected_language != st.session_state.language:
        st.session_state.language = selected_language
        st.rerun()

# Get the translator function for the selected language
_ = get_translator(st.session_state.language)

# Try to import PDF generation library
try:
    from weasyprint import HTML
    PDF_EXPORT_ENABLED = True
except ImportError:
    PDF_EXPORT_ENABLED = False

# --- Database Setup ---
KEEPASS_ENABLED = True if 'get_info_from_keepass' in globals() else False

def get_db_config():
    """Reads database configuration from config.ini."""
    config = configparser.ConfigParser()
    config.read('config.ini')
    if 'database' not in config:
        st.error("Section 'database' non trouvée dans config.ini")
        st.stop()
    return config['database']

@st.cache_resource
def get_db_engine():
    """Creates and returns a SQLAlchemy engine. Cached for performance."""
    try:
        db_config = get_db_config()
        db_user = db_config.get('user', 'root')
        if KEEPASS_ENABLED:
            db_password = get_info_from_keepass()
        else:
            db_password = db_config.get('password')
        db_host = db_config.get('host', 'localhost')
        db_name = db_config.get('name', 'PROMPT_JDR')
        
        if not db_password:
            st.error("Impossible de récupérer le mot de passe de la base de données.")
            st.stop()
        
        connection_string = f"mysql+mysqlconnector://{db_user}:{db_password}@{db_host}/{db_name}"
        engine = create_engine(connection_string)
        return engine
    except Exception as e:
        st.error(f"Échec de la création du moteur de base de données : {e}")
        st.stop()

engine = get_db_engine()
Session = sessionmaker(bind=engine)

# --- Data Loading & Export Content Generation ---
@st.cache_data(ttl=60)
def load_all_configurations():
    """Loads all game configurations and their related data from the database."""
    session = Session()
    try:
        configurations = (
            session.query(GameConfiguration)
            .options(
                joinedload(GameConfiguration.world),
                joinedload(GameConfiguration.rules),
                joinedload(GameConfiguration.end_condition_associations).joinedload(GameConfigurationHaveEndCondition.end_condition),
                joinedload(GameConfiguration.success_criterion_associations).joinedload(GameConfigurationHaveCriterion.success_criterion)
            )
            .order_by(GameConfiguration.id.desc())
            .all()
        )
        return configurations
    finally:
        session.close()

@st.cache_data(ttl=300)
def load_directives_data():
    """Loads the specific constraints used for directives from the database."""
    session = Session()
    try:
        ids_to_fetch = [3, 4, 8, 9, 10, 11]
        constraints = session.query(SpecificConstraint).filter(SpecificConstraint.id.in_(ids_to_fetch)).all()
        return {c.id: {'name': c.name, 'detail': c.detail} for c in constraints}
    finally:
        session.close()

def generate_pdf_content(
    world_data, rules_data, end_conditions_data, success_criteria_data,
    context_directive, launch_directive, end_directive,
    internal_config_prep, other_specifics,
    _
):
    """Generates a PDF from the configuration data using an HTML template."""
    with open('scenario_template.html', 'r', encoding='utf-8') as f:
        html_template = f.read()

    # Translate static strings in the HTML template
    html_template = html_template.replace('Template de Scénario', _('scenario_template_html_title'))
    html_template = html_template.replace('Directives', _('directives_html_title'))
    html_template = html_template.replace('Thème de départ', _('starting_theme_html_title'))
    html_template = html_template.replace('Préparation et Spécificités', _('preparation_specifics_html_title'))
    html_template = html_template.replace('Éléments de configuration', _('configuration_elements_html_title'))
    html_template = html_template.replace('Règles', _('rules_html_title'))
    html_template = html_template.replace('Conditions de fin de partie', _('end_conditions_html_title'))
    html_template = html_template.replace('Critères de réussite', _('success_criteria_html_title'))

    replacements = {
        "{context_directive.name}": context_directive.get('name', ''), "{context_directive.detail}": context_directive.get('detail', ''),
        "{launch_directive.name}": launch_directive.get('name', ''), "{launch_directive.detail}": launch_directive.get('detail', ''),
        "{end_directive.name}": end_directive.get('name', ''), "{end_directive.detail}": end_directive.get('detail', ''),
        "{world.period}": world_data.get('period', ''), "{world.context}": world_data.get('context', ''),
        "{internal_config_prep.name}": internal_config_prep.get('name', ''), "{internal_config_prep.detail}": internal_config_prep.get('detail', ''),
        "{other_specifics.name}": other_specifics.get('name', ''), "{other_specifics.detail}": other_specifics.get('detail', ''),
    }
    html_output = html_template
    for key, value in replacements.items():
        html_output = html_output.replace(key, value)

    rules_html = "".join([f"<li><strong>R{i+1}: {rule['name']}</strong><blockquote>{rule['description']}</blockquote></li>" for i, rule in enumerate(rules_data)])
    end_cond_html = "".join([f"<li><strong>F{i+1}: {cond['name']}</strong><blockquote>{cond['detail']}</blockquote></li>" for i, cond in enumerate(end_conditions_data)])
    success_crit_html = "".join([f"<li><strong>E{i+1}: {crit['name']}</strong><blockquote>{crit['detail']}</blockquote></li>" for i, crit in enumerate(success_criteria_data)])

    html_output = html_output.replace('<!-- RULES_LIST -->', rules_html)
    html_output = html_output.replace('<!-- END_CONDITIONS_LIST -->', end_cond_html)
    html_output = html_output.replace('<!-- SUCCESS_CRITERIA_LIST -->', success_crit_html)
    
    return HTML(string=html_output).write_pdf()

def generate_raw_brut(
    config_id, world_data, rules_data, end_conditions_data, success_criteria_data,
    context_directive, launch_directive, end_directive,
    internal_config_prep, other_specifics
):
    """Generates a structured Markdown string for the given configuration."""
    lines = [
        f"# CONFIGURATION DE PARTIE #{config_id}", "---",
        f"## 🌍 THÈME DE DÉPART : {world_data.get('period', '')}", f"{world_data.get('context', '')}", "---",
        "## 📜 DIRECTIVES\n",
        f"### {context_directive.get('name', '')}", f"> {context_directive.get('detail', '')}\n",
        f"### {launch_directive.get('name', '')}", f"> {launch_directive.get('detail', '')}\n",
        f"### {end_directive.get('name', '')}", f"> {end_directive.get('detail', '')}\n", "---",
        "## 🔧 PRÉPARATION ET SPÉCIFICITÉS\n",
        f"### {internal_config_prep.get('name', '')}", f"{internal_config_prep.get('detail', '')}\n",
        f"### {other_specifics.get('name', '')}", f"{other_specifics.get('detail', '')}\n", "---",
        "## ⚙️ ÉLÉMENTS DE CONFIGURATION\n",
        f"### Règles ({len(rules_data)} au total)\n"
    ]
    for i, rule in enumerate(rules_data):
        lines.append(f"- **R{i+1}: {rule.get('name', '')}**")
        lines.append(f"  > **Description:** {rule.get('description', '')}")
        lines.append(f"  > **Prompt:**\n  > ```\n  > {rule.get('prompt', '')}\n  > ```")
        lines.append(f"  > **Conséquences:** {rule.get('consequences', '')}\n")
    
    lines.append(f"### Conditions de fin ({len(end_conditions_data)} au total)\n")
    for i, cond in enumerate(end_conditions_data):
        lines.append(f"- **F{i+1}: {cond.get('name', '')}**")
        lines.append(f"  > {cond.get('detail', '')}\n")

    lines.append(f"### Critères de réussite ({len(success_criteria_data)} au total)\n")
    for i, crit in enumerate(success_criteria_data):
        lines.append(f"- **E{i+1}: {crit.get('name', '')}**")
        lines.append(f"  > {crit.get('detail', '')}\n")

    return "\n".join(lines)

# --- Main Display ---

configurations = load_all_configurations()
directives_data = load_directives_data()
num_configs = len(configurations)

st.set_page_config(layout="wide", page_title=_("see_configurations"))
st.title(f"{_('main_title')} ({num_configs})")

# --- Stop if data is missing ---
required_ids = {3, 4, 8, 9, 10, 11}
if not required_ids.issubset(directives_data.keys()) or not configurations:
    st.warning("Données de configuration ou de directives manquantes. Impossible de continuer.")
    st.stop()

# --- Pagination Logic ---
if 'page_number' not in st.session_state:
    st.session_state.page_number = 0


st.session_state.page_number = min(st.session_state.page_number, num_configs - 1)
current_page = st.session_state.page_number

# --- Prepare data for the current page ---
config = configurations[current_page]
world_data = {'period': config.world.period if config.world else "", 'context': config.world.context if config.world else ""}
rules_data = [{'name': r.name, 'description': r.description, 'prompt': r.prompt, 'consequences': r.consequences} for r in config.rules]
end_conditions_data = [{'name': assoc.end_condition.name, 'detail': assoc.end_condition.detail} for assoc in config.end_condition_associations if assoc.end_condition]
success_criteria_data = [{'name': assoc.success_criterion.name, 'detail': assoc.success_criterion.detail} for assoc in config.success_criterion_associations if assoc.success_criterion]
launch_directive = directives_data[9]
end_directive = directives_data[10]
internal_config_prep = directives_data[8]
other_specifics = directives_data[11]
context_directive = directives_data[random.choice([3, 4])]

# --- Sidebar for Actions ---
with st.sidebar:
    st.header(_("actions_header"))
    if st.button(_("refresh_data_button")):
        st.cache_data.clear()
        st.rerun()
    
    st.markdown("---")

    # --- Scenario Selection ---
    if configurations:
        st.header(_("navigation_header"))
        
        # Search input
        search_query = st.text_input(_("search_placeholder"))

        # Filter configurations based on search
        if search_query:
            filtered_indices = [
                i for i, c in enumerate(configurations)
                if search_query.lower() in (c.world.period.lower() if c.world and c.world.period else "") or \
                   search_query.lower() in (c.world.context.lower() if c.world and c.world.context else "")
            ]
        else:
            filtered_indices = list(range(len(configurations)))

        # Create scenario options for the filtered list, mapping original index to display string
        scenario_options = {
            i: f"{c.world.period if c.world else _('unthemed')}" 
            for i, c in enumerate(configurations) if i in filtered_indices
        }
        
        if scenario_options:
            # A function to format the display in the selectbox
            def format_func(option_index):
                c = configurations[option_index]
                return f"{c.world.period if c.world else _('unthemed')}"

            # Determine the index for the selectbox
            current_selection_index = st.session_state.page_number
            if current_selection_index not in scenario_options:
                # If current selection is not in filtered list, default to the first item
                current_selection_index = next(iter(scenario_options.keys()), 0)

            # The selectbox for scenario selection
            selected_index = st.selectbox(
                _("select_scenario_label"),
                options=list(scenario_options.keys()),
                format_func=format_func,
                index=list(scenario_options.keys()).index(current_selection_index)
            )

            # If the user selects a new scenario, update the session state and rerun
            if selected_index is not None and selected_index != st.session_state.page_number:
                st.session_state.page_number = selected_index
                st.rerun()
        else:
            st.info(_("no_scenario_found"))

    st.markdown("---")
    
    if PDF_EXPORT_ENABLED:
        pdf_bytes = generate_pdf_content(
            world_data, rules_data, end_conditions_data, success_criteria_data,
            context_directive, launch_directive, end_directive,
            internal_config_prep, other_specifics,
            _
        )
        st.download_button(
            label=_("export_pdf_button"),
            data=pdf_bytes,
            file_name=f"config_{config.id}_{world_data['period']}.pdf",
            mime="application/pdf",
        )
    else:
        st.error(_("weasyprint_error"))

    raw_brut_content = generate_raw_brut(
        config.id, world_data, rules_data, end_conditions_data, success_criteria_data,
        context_directive, launch_directive, end_directive,
        internal_config_prep, other_specifics
    )
    st.download_button(
        label=_("export_md_button"),
        data=raw_brut_content,
        file_name=f"config_{config.id}_{world_data['period']}_raw.md",
        mime="text/markdown",
    )

# --- Main Page Layout ---

col1, col2, col3 = st.columns([2, 3, 2])
with col1:
    if st.button(_("previous_button"), use_container_width=True, disabled=(current_page == 0)):
        st.session_state.page_number -= 1
        st.rerun()
with col2:
    st.markdown(f"<h4 style='text-align: center;'>{world_data['period']}</h4>", unsafe_allow_html=True)
with col3:
    if st.button(_("next_button"), use_container_width=True, disabled=(current_page >= num_configs - 1)):
        st.session_state.page_number += 1
        st.rerun()

st.markdown("---")

# Display the selected configuration using the template
display_scenario_template(
    world_data, rules_data, end_conditions_data, success_criteria_data,
    context_directive, launch_directive, end_directive,
    internal_config_prep, other_specifics,
    _
)