
### System Dependencies![output](https://github.com/user-attachments/assets/df76f654-df90-443b-b399-180944ae772c)

You will need to install the following tools using your system's package manager.
-   **Rofi**: For the interactive menus.
-   **Recoll**: For the full-text search index. Make sure you have indexed your files first! <- This one is needed only for `wsearch.py` and `search.py`
-   **fd** (optional, recommended): For significantly faster filename searching. The package is often named `fd-find`.

First install `python3-recoll` `recoll` and `fd` with your package manager

then you should create a virtual env using `python3 -m venv venv --system-site-packages` (system site packages are needed for recoll) then `pip install PyMuPDF recoll`.

### Config
```ini
[Paths]
pdf_search_dir = ~/Documents

[PDFViewer]
command_format = evince "{file_path}"
command_format_with_page = evince --page-index={page_num} "{file_path}"

[RecollSearch]
max_snippets = 10000
preview_snippets = 3
max_chars = 20000
context_words = 8
```

## File Breakdown

-   `search.py`: The main entry point. It orchestrates the search flow, reads the configuration, and launches the PDF viewer.
-   `fsearch.py`: Handles the initial filename search. It finds all PDFs and presents them in Rofi. Its output tells `search.py` whether a file was chosen or if a new query was entered, if a file was chose it opens it, if a query was made it pipes it to `wsearch.py`.
-   `wsearch.py`: Handles the full-text content search using Recoll. It presents matching documents, and then the relevant snippets or chapters, in Rofi. Its output tells `search.py` which file and page to open.
