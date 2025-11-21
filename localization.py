import json
import streamlit as st
from typing import Callable

# The default language of the application.
DEFAULT_LANGUAGE = "fr"

# The path to the directory containing locale files.
LOCALE_DIR = "locales"

@st.cache_data
def load_locale(lang: str) -> dict:
    """
    Loads a language locale file from the 'locales' directory.

    Args:
        lang: The two-letter code for the language to load (e.g., 'en').

    Returns:
        A dictionary containing the translations for the specified language.
        Returns an empty dictionary if the file is not found.
    """
    try:
        with open(f"{LOCALE_DIR}/{lang}.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        # Fallback to default language if the selected language is not found
        if lang != DEFAULT_LANGUAGE:
            return load_locale(DEFAULT_LANGUAGE)
        return {}

def get_translator(lang: str) -> Callable[[str], str]:
    """
    Returns a translator function for a given language.

    The translator function takes a key and returns the corresponding
    translated string. If the key is not found, it returns the key itself.

    Args:
        lang: The language for which to get the translator.

    Returns:
        A function that translates keys into strings.
    """
    locale = load_locale(lang)
    
    def translate(key: str, **kwargs) -> str:
        """
        Translates a given key using the loaded locale.
        If keyword arguments are provided, they are used for string formatting.
        """
        translated_string = locale.get(key, key)
        if kwargs:
            try:
                return translated_string.format(**kwargs)
            except KeyError as e:
                st.warning(f"Missing key for string formatting in translation for '{key}': {e}")
                return translated_string # Return untranslated string if formatting fails
        return translated_string

    return translate
