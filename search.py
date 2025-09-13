#!/usr/bin/env python3

"""
A smart launcher that reads its configuration from an external file, then uses
fsearch.py and wsearch.py to find and open PDF documents.
"""

import sys
import os
import subprocess
import shlex  # <-- Import shlex for safe command parsing
import configparser
from pathlib import Path

# --- Script Discovery & Configuration ---

from fsearch import run_fsearch
from wsearch import run_wsearch


# --- Configuration Handling ---
CONFIG_DIR = Path(__file__).parent.absolute()
CONFIG_FILE = CONFIG_DIR / "config.ini"

# (The create_default_config and load_config functions remain the same as the previous version)
def create_default_config():
    """Creates a default configuration file if one doesn't exist."""
    print(f"Configuration file not found. Creating a default at: {CONFIG_FILE}")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        config = configparser.ConfigParser()
        config['Paths'] = {'pdf_search_dir': '~/Documents'}
        config['PDFViewer'] = {
            'command_format': 'evince "{file_path}"',
            'command_format_with_page': 'evince --page-index={page_num} "{file_path}"'
        }
        config['RecollSearch'] = {
            'max_snippets': '10000',
            'preview_snippets': '3',
            'max_chars': '20000',
            'context_words': '8'
        }
        config['Rofi'] = {'theme': '', 'extra_args': ''}
        config.write(f)
    print("\nPlease review the configuration file and adjust it to your needs.")
    sys.exit(1)

def load_config():
    """Loads settings from the config.ini file."""
    if not CONFIG_FILE.is_file():
        create_default_config()
    config = configparser.ConfigParser()
    config.read(CONFIG_FILE)
    return config

# --- Main Application Logic ---
def main():
    """Main execution flow."""
    config = load_config()

    try:
        pdf_search_dir = Path(config.get('Paths', 'pdf_search_dir')).expanduser()
        viewer_config = config['PDFViewer']
        recoll_config = config['RecollSearch']
    except (KeyError, configparser.NoSectionError) as e:
        print(f"Error: Corrupted or missing configuration section in {CONFIG_FILE}: {e}", file=sys.stderr)
        sys.exit(1)

    # 1. Run fsearch logic
    fsearch_result = run_fsearch(pdf_search_dir)
    if not fsearch_result:
        print("Search cancelled by user.", file=sys.stderr)
        sys.exit(0)

    code, result_str = fsearch_result.split(maxsplit=1)

    # 2. Act based on the result
    if code == '0':
        file_path = result_str.strip('"')
        print(f"File found directly. Opening '{file_path}'...")
        
        # Format the command from the config file
        command_str = viewer_config['command_format'].format(file_path=file_path)
        command = shlex.split(command_str) # Safely split the command string
        
        subprocess.Popen(command)

    elif code == '1':
        query = result_str.strip("'")
        print(f"File not found. Passing query '{query}' to wsearch...")

        wsearch_result = run_wsearch(
            query_string=query,
            max_snippets=recoll_config.getint('max_snippets'),
            preview_snippets=recoll_config.getint('preview_snippets'),
            max_chars=recoll_config.getint('max_chars'),
            context_words=recoll_config.getint('context_words')
        )

        if not wsearch_result:
            print("Full-text search cancelled or failed.", file=sys.stderr)
            sys.exit(0)

        try:
            file_path, page_num, _ = wsearch_result.strip().splitlines()
            print(f"Snippet found in '{file_path}' on page {page_num}. Opening...")

            # Format the command with page number from the config file
            command_str = viewer_config['command_format_with_page'].format(
                file_path=file_path,
                page_num=page_num
            )
            command = shlex.split(command_str) # Safely split the command string
            
            subprocess.Popen(command)
        except (ValueError, IndexError, KeyError):
            print(f"Error: Could not parse wsearch output or format viewer command.", file=sys.stderr)
            sys.exit(1)

if __name__ == "__main__":
    main()