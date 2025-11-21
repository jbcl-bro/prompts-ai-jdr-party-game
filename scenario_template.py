import streamlit as st
from localization import get_translator, DEFAULT_LANGUAGE

def display_scenario_template(
    world_data,
    rules_data,
    end_conditions_data,
    success_criteria_data,
    context_directive,
    launch_directive,
    end_directive,
    internal_config_prep,
    other_specifics,
    _
):
    """
    Renders a game scenario template in Streamlit using dynamic data for directives.
    
    Args:
        world_data (dict): Data for the world theme.
        rules_data (list): A list of dictionaries for rules.
        end_conditions_data (list): A list of dictionaries for end conditions.
        success_criteria_data (list): A list of dictionaries for success criteria.
        context_directive (dict): Data for the context directive.
        launch_directive (dict): Data for the launch directive.
        end_directive (dict): Data for the end directive.
        internal_config_prep (dict): Data for the internal config prep section.
        other_specifics (dict): Data for the other specifics section.
        _ (function): The translation function.
    """

    st.subheader(_("theme_and_config_subheader"))
    
    col1, col2 = st.columns([3, 1], gap="large")

    with col1:
        world_title = world_data.get('period', _('world_title_undefined'))
        world_context = world_data.get('context', _('context_undefined'))
        st.info(f"🌍 **{_('starting_theme')} : {world_title}**\n\n{world_context}")

    with col2:
        st.markdown(f"**{_('game_summary')}**")
        st.metric(label=_("random_rules"), value=len(rules_data))
        st.metric(label=_("end_conditions"), value=len(end_conditions_data))
        st.metric(label=_("success_criteria"), value=len(success_criteria_data))

    st.markdown("---")

    col3, col4 = st.columns(2)

    with col3:
    # --- Header Directives (now as collapsible sections) ---
        with st.expander(f"📜 **{context_directive.get('name', _('context_directive_name'))}**", expanded=False):
            st.info(f"{context_directive.get('detail', '')}")

        with st.expander(f"🔧 **{internal_config_prep.get('name', _('internal_prep_name'))}**", expanded=False):
            st.markdown(internal_config_prep.get('detail', ''))

        with st.expander(f"✨ **{other_specifics.get('name', _('other_specifics_name'))}**", expanded=False):
            st.markdown(other_specifics.get('detail', ''))

    with col4:
        with st.expander(f"🚀 **{launch_directive.get('name', _('launch_directive_name'))}**", expanded=False):
            st.success(f"{launch_directive.get('detail', '')}")

        with st.expander(f"🏆 **{end_directive.get('name', _('end_directive_name'))}**", expanded=False):
            st.warning(f"{end_directive.get('detail', '')}")

    st.markdown("---")

    # --- Configuration Elements ---
    st.subheader(_("specific_elements_subheader"))

    # Ajouter des règles Communtes à toutes les parties !

    with st.expander(_("game_rules"), expanded=False):
        if rules_data:
            for i, rule in enumerate(rules_data):
                st.markdown(f"**{rule.get('name', _('rule_unnamed'))}**")
                
                # Format details with proper line breaks and sections
                details_md = f"""
                > **{_('description_label')}** {rule.get('description', _('description_not_provided'))}
                >
                > **{_('prompt_label')}**
                > ```
                > {rule.get('prompt', _('prompt_not_provided'))}
                > ```
                >
                > **{_('consequences_label')}** {rule.get('consequences', _('consequences_not_provided'))}
                """
                st.markdown(details_md)

                if i < len(rules_data) - 1:
                    st.markdown("---")
        else:
            st.markdown(_("no_rules_specified"))

    with st.expander(_("end_conditions"), expanded=False):
        if end_conditions_data:
            for i, cond in enumerate(end_conditions_data):
                st.markdown(f"**{cond.get('name', _('end_condition_unnamed'))}**")
                st.markdown(f"> {cond.get('detail', _('detail_not_provided'))}")
                if i < len(end_conditions_data) - 1:
                    st.markdown("---")
        else:
            st.markdown(_("no_end_conditions_specified"))

    with st.expander(_("success_criteria"), expanded=False):
        if success_criteria_data:
            for i, crit in enumerate(success_criteria_data):
                st.markdown(f"**{crit.get('name', _('criterion_unnamed'))}**")
                st.markdown(f"> {crit.get('detail', _('detail_not_provided'))}")
                if i < len(success_criteria_data) - 1:
                    st.markdown("---")
        else:
            st.markdown(_("no_success_criteria_specified"))


if __name__ == '__main__':
    # This block runs when the script is executed directly, providing a demo of the template.
    
    _ = get_translator(DEFAULT_LANGUAGE)

    st.set_page_config(layout="wide", page_title=_("scenario_display_template_title"))
    st.title(_("scenario_display_template_title"))
    st.caption(_("scenario_display_template_caption"))

    # --- Example Data ---
    mock_world = {
        "period": "Le Royaume des Chats Cosmiques",
        "context": "Dans un univers où les chats ont évolué pour devenir des êtres interstellaires..."
    }
    mock_rules = [
        {"name": "La Règle du 'Si je rentre, je m'assois'", "description": "Description de la règle...", "prompt": "Prompt de la règle...", "consequences": "Conséquences de la règle..."},
    ]
    mock_end_conditions = [
        {"name": "La Litière Retrouvée", "detail": "Détail de la condition de fin..."},
    ]
    mock_success_criteria = [
        {"name": "Élégance Féline", "detail": "Détail du critère de réussite..."},
    ]
    # New mock data for directives
    mock_context_directive = {"name": _("context_directive_name") + " (Exemple)", "detail": _("context_directive_name") + " (Exemple) " + _("context_undefined")}
    mock_launch_directive = {"name": _("launch_directive_name") + " (Exemple)", "detail": _("launch_directive_name") + " (Exemple) " + _("context_undefined")}
    mock_end_directive = {"name": _("end_directive_name") + " (Exemple)", "detail": _("end_directive_name") + " (Exemple) " + _("context_undefined")}
    mock_internal_prep = {"name": _("internal_prep_name") + " (Exemple)", "detail": _("internal_prep_name") + " (Exemple) " + _("context_undefined")}
    mock_other_specifics = {"name": _("other_specifics_name") + " (Exemple)", "detail": _("other_specifics_name") + " (Exemple) " + _("context_undefined")}

    display_scenario_template(
        mock_world, 
        mock_rules, 
        mock_end_conditions, 
        mock_success_criteria,
        mock_context_directive,
        mock_launch_directive,
        mock_end_directive,
        mock_internal_prep,
        mock_other_specifics,
        _
    )
    
    st.sidebar.info(_("use_template_info"))

