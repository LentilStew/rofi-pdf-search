#!/usr/bin/env python3

"""
A command-line Python script to find PDF files within a specified directory and
select one using Rofi.

This script takes a directory path as a command-line argument. It recursively
searches for all PDF files in that directory and presents them in a Rofi menu.
For performance, it uses the 'fd' command-line tool if available, otherwise it
falls back to Python's built-in file walking.

The script's output is designed for integration with other tools:
Line 1: The full path to the selected file, prefixed with "0 ".
"""

import sys
import os
import subprocess
import argparse
import shutil

def run_rofi(choices, prompt):
    """
    Displays a list of choices to the user via Rofi and returns the selected item.
    """
    rofi_command = [
        'rofi', '-dmenu', '-i', '-p', prompt
    ]
    # Rofi expects a newline-separated string for its input
    rofi_input = "\n".join(choices)

    try:
        process = subprocess.run(
            rofi_command,
            input=rofi_input,
            capture_output=True,
            check=False,
            text=True
        )

        if process.returncode == 0:  # Normal accept (Enter)
            return process.stdout.strip()
        if process.returncode == 1:  # Cancel (Esc)
            return None
        # Any other return code indicates an error
        print(f"Rofi error (code {process.returncode}):\n{process.stderr}", file=sys.stderr)
        sys.exit(1)

    except FileNotFoundError:
        print("Error: 'rofi' command not found. Please install rofi.", file=sys.stderr)
        sys.exit(1)

def find_pdfs_in_dir(search_dir):
    """
    Recursively finds all PDF files in a given directory.

    It attempts to use the 'fd' command for a faster search. If 'fd' is not
    found in the system's PATH, it prints a suggestion to stderr and falls
    back to a slower, native Python implementation using os.walk.

    Returns:
        A list of full paths to PDF files.
    Raises:
        FileNotFoundError: If the search_dir does not exist.
    """
    expanded_dir = os.path.expanduser(search_dir)
    if not os.path.isdir(expanded_dir):
        raise FileNotFoundError(f"Directory not found: '{expanded_dir}'")

    # Check if 'fd' command is available in the system's PATH
    if shutil.which('fdfind'):
        try:
            # Use fd to find files: fd --type f --extension pdf . /path/to/search_dir
            command = ['fdfind', '--type', 'f', '--extension', 'pdf', '.', expanded_dir]
            process = subprocess.run(
                command,
                capture_output=True,
                check=True,  # Raise CalledProcessError on non-zero exit codes
                text=True
            )
            return process.stdout.strip().splitlines()
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            # Handle potential errors with fd itself, though fallback is primary
            print(f"Warning: Error using fd: {e}. Falling back to Python's os.walk.", file=sys.stderr)
            # Fall through to the os.walk implementation below

    else:
        # If fd is not found, print a helpful message and prepare to use the fallback
        print("Info: 'fd' command not found. Using Python's slower os.walk for file search.", file=sys.stderr)
        print("      For faster performance, consider installing fd: https://github.com/sharkdp/fd", file=sys.stderr)

    # --- Fallback implementation using os.walk ---
    pdf_files = []
    for root, _, files in os.walk(expanded_dir):
        for file in files:
            if file.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, file))
    return pdf_files

def run_fsearch(search_dir):
    """
    Finds PDFs in a directory, presents them via Rofi, and returns the result.

    Args:
        search_dir (str or Path): The directory to search for PDF files.

    Returns:
        str: A formatted string '0 "/path/to/file.pdf"' on selection,
             '1 'query'' on new input, or None if cancelled.
    """
    try:
        pdf_files = find_pdfs_in_dir(search_dir)
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        # Display the error message directly in Rofi as well
        subprocess.run(['rofi', '-e', str(e)], check=False)
        return None

    if not pdf_files:
        message = f"No PDF files found in '{search_dir}'"
        print(message, file=sys.stderr)
        subprocess.run(['rofi', '-e', message], check=False)
        return None

    # Create a more user-friendly display list for Rofi
    rofi_choices = []
    for path in sorted(pdf_files):
        parent_dir = os.path.basename(os.path.dirname(path))
        filename = os.path.basename(path)
        # Format as "parent_dir/filename.pdf    /full/path/to/filename.pdf"
        # The full path is hidden by default in Rofi but used for the output
        display_name = os.path.join(parent_dir, filename)
        rofi_choices.append(f"{display_name}\t{path}")

    selected_line = run_rofi(rofi_choices, "Select PDF:")

    if not selected_line:
        # User cancelled the Rofi menu (e.g., pressed Esc)
        return None

    # Determine what the user did in Rofi
    try:
        # If the user selected an existing file, the line will contain a tab
        selected_path = selected_line.split('\t')[1]
        return f'0 "{selected_path}"'
    except IndexError:
        # If the user typed new text and pressed Enter, there will be no tab
        return f"1 '{selected_line}'"

def main():
    """
    Main execution flow: parse arguments, run the fsearch logic,
    and print the result to stdout.
    """
    parser = argparse.ArgumentParser(
        description="Find a PDF in a directory and select it via Rofi.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument('search_dir', help='The directory to search for PDF files.')
    args = parser.parse_args()

    result = run_fsearch(args.search_dir)

    if result:
        print(result)
    else:
        # A message was already printed to stderr in run_fsearch or a sub-function
        sys.exit(1)

if __name__ == "__main__":
    main()