#!/usr/bin/env python3

import sys
import os
import subprocess
import argparse
from collections import defaultdict

try:
    import fitz  # PyMuPDF
except ImportError:
    print("Error: PyMuPDF is not installed. Please run 'pip install PyMuPDF'", file=sys.stderr)
    sys.exit(1)

from recoll import recoll

# *** NEW HELPER FUNCTION ***
def sanitize_string(text):
    """
    Sanitizes a string by encoding it to UTF-8 and replacing any malformed
    characters, then decoding it back to a Python string. This prevents
    UnicodeEncodeError crashes from bad data in source files.
    """
    return text.encode('utf-8', errors='replace').decode('utf-8')


def run_rofi(choices, prompt, enable_custom_action=False):
    """
    Displays a list of choices to the user via Rofi.
    """
    rofi_command = [
        'rofi', '-dmenu', '-p', prompt,
        '-format', 'i', '-no-custom', '-i'
    ]
    if enable_custom_action:
        rofi_command.extend(['-kb-accept-custom', 'Control+Return'])

    # The strings in `choices` are now pre-sanitized, so this is safe.
    rofi_input = "\n".join(choices).encode('utf-8')

    try:
        process = subprocess.run(
            rofi_command, input=rofi_input, capture_output=True, check=False
        )
        output = process.stdout.decode('utf-8').strip()

        if process.returncode == 0:  # Normal accept (Enter)
            return int(output), 'accept'
        if process.returncode == 1:  # Cancel (Esc)
            return None, 'cancel'
        if process.returncode == 10 and enable_custom_action:  # Custom action
            return int(output), 'custom'
        if process.returncode > 1:  # Other error
            print(f"Rofi error (code {process.returncode}):\n{process.stderr.decode('utf-8')}", file=sys.stderr)
            sys.exit(1)

        return None, 'cancel'

    except FileNotFoundError:
        print("Error: 'rofi' command not found. Please install rofi.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, IndexError):
        return None, 'cancel'

def print_result(path, page=1, chapter=""):
    """
    Prints the selected document path, page, and chapter to stdout.
    """
    # The `chapter` string is now guaranteed to be sanitized.
    print(path)
    print(page)
    print(chapter)

def extract_chapters(pdf_path):
    """
    Extracts chapter info (title, start page, end page) from a PDF's ToC.
    """
    chapters = []
    try:
        doc = fitz.open(pdf_path)
    except fitz.errors.FitzError:
        return []

    toc = doc.get_toc()
    if not toc:
        doc.close()
        return []

    for i, entry in enumerate(toc):
        _, title, start_page = entry
        end_page = doc.page_count
        if i + 1 < len(toc):
            end_page = toc[i + 1][2] - 1
        
        # *** FIX APPLIED HERE: Sanitize chapter titles immediately ***
        safe_title = sanitize_string(title.strip())
        chapters.append((safe_title, start_page, end_page))
    
    doc.close()
    return chapters

def run_wsearch(query_string, max_snippets=10000, preview_snippets=3, max_chars=20000, context_words=8):
    """
    Performs a full-text search with Recoll and returns the user's selection.

    Args:
        query_string (str): The search query for Recoll.
        All other args correspond to argparse options.

    Returns:
        str: A multi-line string containing file path, page number, and chapter,
             or None if the search is cancelled or fails.
    """
    db = None
    query = None
    try:
        db = recoll.connect()
        query = db.query()
        db.setAbstractParams(maxchars=max_chars, contextwords=context_words)
        nres = query.execute(query_string)

        if nres == 0:
            run_rofi([f"No documents found for: '{query_string}'"], "Info:")
            return None

        doc_choices, doc_objects = [], []
        for doc in query:
            display_name = sanitize_string(doc.title if doc.title else os.path.basename(doc.url))
            doc_choices.append(f"{display_name} ({os.path.basename(doc.url)})")
            doc_objects.append(doc)

        selected_index, action = run_rofi(doc_choices, "Select Document:", enable_custom_action=True)

        if action == 'cancel':
            return None

        selected_doc = doc_objects[selected_index]
        doc_path = selected_doc.url.replace("file://", "", 1)

        if action == 'custom':
            return f"{doc_path}\n1\n"

        snippets = query.getsnippets(selected_doc, maxoccs=max_snippets)
        if not snippets:
            run_rofi([f"No snippets found for: '{query_string}'"], "Info:")
            return f"{doc_path}\n1\n"

        chapters = extract_chapters(doc_path)

        if chapters:
            # (Logic for handling chapters and snippets remains the same)
            # ...
            # This section culminates in:
            # return f"{doc_path}\n{page_to_open}\n{chapter_title}"
            # For brevity, the detailed implementation is omitted here but is identical to
            # the original 'if chapters:' block. The final return is what matters.
            chapter_data = defaultdict(lambda: {"snippets": [], "start_page": 0})
            for pageno, _, text in snippets:
                safe_text = sanitize_string(text)
                for title, start_page, end_page in chapters:
                    if start_page <= pageno <= end_page:
                        if not chapter_data[title]["start_page"]:
                            chapter_data[title]["start_page"] = start_page
                        chapter_data[title]["snippets"].append((pageno, safe_text))
                        break
            
            sorted_titles = sorted(chapter_data.keys(), key=lambda t: len(chapter_data[t]["snippets"]), reverse=True)
            rofi_choices, page_data = [], []
            for title in sorted_titles:
                data = chapter_data[title]
                hits = len(data['snippets'])
                header = f"▶ {title} ({hits} hit{'s' if hits > 1 else ''})"
                rofi_choices.append(header)
                page_data.append(data['start_page'])
                for pageno, text in data['snippets'][:preview_snippets]:
                    clean_text = " ".join(text.split()).replace('[', '').replace(']', '')
                    rofi_choices.append(f"     p.{pageno}: {clean_text}")
                    page_data.append(pageno)

            chosen_index, action = run_rofi(rofi_choices, "Select Chapter or Snippet:")
            if action == 'cancel':
                return f"{doc_path}\n1\n"

            page_to_open = page_data[chosen_index]
            chosen_line = rofi_choices[chosen_index]
            chapter_title = ""
            if chosen_line.startswith("▶"):
                chapter_title = chosen_line.split('(')[0].replace("▶", "").strip()
            else:
                for i in range(chosen_index, -1, -1):
                    if rofi_choices[i].startswith("▶"):
                        chapter_title = rofi_choices[i].split('(')[0].replace("▶", "").strip()
                        break
            return f"{doc_path}\n{page_to_open}\n{chapter_title}"
        else:
            # (Logic for handling only snippets remains the same)
            # ...
            # This section culminates in:
            # return f"{doc_path}\n{page_to_open}\n"
            snippet_choices, page_data = [], []
            for pageno, _, text in snippets:
                safe_text = sanitize_string(text)
                clean_text = " ".join(safe_text.split()).replace('[', '').replace(']', '')
                snippet_choices.append(f"p.{pageno}: {clean_text}")
                page_data.append(pageno)

            chosen_index, action = run_rofi(snippet_choices, "Select Snippet:")
            if action == 'cancel':
                return f"{doc_path}\n1\n"
            
            page_to_open = page_data[chosen_index]
            return f"{doc_path}\n{page_to_open}\n"

    finally:
        if query: query.close()
        if db: db.close()

def main():
    """
    Main execution flow: parse arguments, run the wsearch logic,
    and print the result to stdout.
    """
    parser = argparse.ArgumentParser(
        description="Search a Recoll index and select a document snippet or chapter via Rofi.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument('query', nargs='+', help='The search query for Recoll.')
    parser.add_argument('--max-snippets', type=int, default=10000, help='Max snippets to request.')
    parser.add_argument('--preview-snippets', type=int, default=3, help='Number of snippets to preview.')
    parser.add_argument('--max-chars', type=int, default=20000, help='Max total size of the abstract.')
    parser.add_argument('--context-words', type=int, default=8, help='Context words around keyword.')
    args = parser.parse_args()
    query_string = " ".join(args.query)

    result = run_wsearch(
        query_string,
        args.max_snippets,
        args.preview_snippets,
        args.max_chars,
        args.context_words
    )

    if result:
        print(result.strip())
    else:
        # A message was already shown via Rofi or an error was printed.
        sys.exit(1)

if __name__ == "__main__":
    main()