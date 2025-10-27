# PowerAnt_v5.py

import io
import os
import re
import tkinter as tk
from tkinter import ttk, filedialog
import threading
from datetime import datetime, timedelta
from pdfminer.converter import TextConverter
from pdfminer.layout import LAParams
from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
from pdfminer.pdfpage import PDFPage

# ===================== Funções de Lógica e Processamento =====================

# --- State Management ---
active_verticalization_tasks = {}


# --- Date Handling ---
def update_date_display(*args):
    """Callback to update date variables based on the 'yesterday' checkbox."""
    use_yesterday = is_yesterday_var.get()
    target_date = datetime.now() - timedelta(days=1) if use_yesterday else datetime.now()
    date_filename_var.set(target_date.strftime("%Y%m%d"))
    date_display_var.set(target_date.strftime("%d/%m/%Y"))


def get_date_str():
    """Gets the date string (YYYYMMDD) from the global control variable."""
    return date_filename_var.get()


# --- PDF File Handling ---
def open_pdf(part):
    """Opens a dialog for the user to select a PDF and renames it."""
    path = filedialog.askopenfilename(
        title=f"Abrir {'Primeira' if part == 1 else 'Segunda'} Parte",
        filetypes=[("PDF Files", "*.pdf"), ("Todos os Arquivos", "*.*")]
    )
    if not path: return

    date_str = get_date_str()
    part_str = '' if part == 1 else '2'
    new_name = os.path.join(os.path.dirname(path), f"djmginterior{part_str}{date_str}.pdf")
    try:
        if os.path.abspath(path) != os.path.abspath(new_name):
            if os.path.exists(new_name):
                set_status(f"Erro: Arquivo '{os.path.basename(new_name)}' já existe.")
                return
            os.rename(path, new_name)
        state[f"pdf{part}_path"] = new_name
        (nome_caderno1 if part == 1 else nome_caderno2).config(text=os.path.basename(new_name))
        set_status(f"Arquivo da {'primeira' if part == 1 else 'segunda'} parte selecionado.")
    except Exception as e:
        set_status(f"Erro ao renomear/abrir arquivo: {e}")


# --- Status and Feedback Functions ---
def manage_status_bar(tasks_dict, label_widget, final_message=None, task_key=None, is_done=False):
    """Manages the status bar to display multiple concurrent tasks."""
    if task_key:
        if is_done:
            tasks_dict.pop(task_key, None)
        else:
            tasks_dict[task_key] = final_message
    if tasks_dict:
        status_text = " | ".join(tasks_dict.values())
    else:
        status_text = final_message if not is_done else "Verticalização OK \nCriação dos arquivos OK"
    label_widget.config(text=status_text)
    win.update_idletasks()


def set_status(message, task_key=None, is_done=False):
    """Sets a status message on the main status bar (Tab 1)."""
    manage_status_bar(active_verticalization_tasks, status_label, message, task_key, is_done)


def set_comarca_status(message, part):
    """Sets a status message on the comarca processing tabs (Tab 2)."""
    (lbl_msg1 if part == 1 else lbl_msg2).config(text=message)


# --- PDF Verticalization Logic (Tab 1) ---
def criar_sumarios():
    """Creates empty _sumario.txt files if they do not exist."""
    for part in [1, 2]:
        key = f"pdf{part}_path"
        if state.get(key):
            output_base = os.path.splitext(state[key])[0]
            output_filename_sumario = output_base + "_sumario.txt"
            if not os.path.exists(output_filename_sumario):
                with open(output_filename_sumario, "w", encoding="windows-1252", errors='replace') as f:
                    f.write("SUMÁRIO\n")


def verticalizador(filename, linha, margem, pagina_inicial, part):
    """Extracts text from a PDF, saves it to a .txt file, and updates the UI."""
    label = "Primeira parte" if part == 1 else "Segunda parte"
    progressbar = pb1 if part == 1 else pb2
    percent_label = percent_label1 if part == 1 else percent_label2
    if not filename: set_status("Arquivo não selecionado."); return
    try:
        set_status(f"Verticalizando {label}...", task_key=part)
        with open(filename, 'rb') as fp:
            total_pages = sum(1 for _ in PDFPage.get_pages(fp, check_extractable=False))
        criar_sumarios()
        with open(filename, 'rb') as fp:
            rsrcmgr = PDFResourceManager()
            retstr = io.StringIO()
            laparams = LAParams(line_margin=linha, char_margin=margem)
            device = TextConverter(rsrcmgr, retstr, laparams=laparams)
            interpreter = PDFPageInterpreter(rsrcmgr, device)
            output_base = os.path.splitext(filename)[0]
            output_filename_comfiltro = output_base + "_comfiltro.txt"
            with open(output_filename_comfiltro, "w", encoding='windows-1252', errors='replace') as comfiltro_file:
                for pageNumber, page in enumerate(PDFPage.get_pages(fp)):
                    if pageNumber >= pagina_inicial:
                        interpreter.process_page(page)
                        data = retstr.getvalue()
                        retstr.truncate(0)
                        retstr.seek(0)
                        comfiltro_file.write(f'<<<<--- INICIOPAGINA {pageNumber + 1} --->>>>\n{data}\n')
                    progress = ((pageNumber + 1) / total_pages) * 100
                    progressbar['value'] = progress
                    percent_label.config(text=f"{int(progress)}%")
                    win.update_idletasks()
            device.close()
        set_status(f"Verticalização da {label} concluída.", is_done=False)
    except Exception as e:
        set_status(f"Erro ({label}): {e}", is_done=False)
    finally:
        set_status(f"Verticalização da {label} concluída.", task_key=part, is_done=True)


def start_verticalizacao(pdf_part):
    """Starts the verticalization process in a separate thread."""
    path_key = f"pdf{pdf_part}_path"
    if not state.get(path_key): set_status(f"Selecione o PDF da Parte {pdf_part}."); return
    args = (state[path_key], (linha1 if pdf_part == 1 else linha2).get(), (margem1 if pdf_part == 1 else margem2).get(),
            (pagina_inicial1 if pdf_part == 1 else pagina_inicial2).get(), pdf_part)
    threading.Thread(target=verticalizador, args=args, daemon=True).start()


# --- Summary and Comarca Processing Logic (Tab 2) ---
def open_file_dialog(part, file_type):
    """Opens a file dialog to load summary or comfiltro.txt files."""
    var_to_set = sumario_filename_vars[part - 1] if file_type == 'sumario' else minas_filename_vars[part - 1]
    label_to_set = lbl_sumario_arquivo_vals[part - 1] if file_type == 'sumario' else lbl_minas_arquivo_vals[part - 1]
    filename = filedialog.askopenfilename(title=f"Carregar {file_type} (Parte {part})",
                                          filetypes=[("Arquivos de texto", "*.txt")])
    if filename: var_to_set.set(filename); label_to_set.config(text=os.path.basename(filename))


# ======================== MODIFIED FUNCTION START ========================
def _perform_summary_correction(lines):
    """
    Core logic for summary correction. Applies a series of specific text
    replacements and formatting fixes. This function is pure and easily testable.

    Corrections applied:
    - Specific comarca name fixes (e.g., Itamogi -> Itamoji, Passa Quatro -> Passa-Quatro).
    - Special handling for "COMARCA DE SÃO" to avoid incorrect replacements.
    - Replaces the first period in each line with a space.

    Args:
        lines (list): A list of strings (lines from the summary file).

    Returns:
        list: A new list of strings with the corrections applied.
    """
    # Define the specific text replacements as a list of (pattern, replacement) tuples.
    # Using re.sub with re.IGNORECASE and word boundaries (\b) makes these
    # replacements robust and case-insensitive.
    replacements = [
        (r'\bCOMARCA DE ITAMOGI\b', "COMARCA DE ITAMOJI"),
        (r'\bCOMARCA DE ITAPAGIPE\b', "COMARCA DE ITAPAJIPE"),
        (r'\bCOMARCA DE PASSA QUATRO\b', "COMARCA DE PASSA-QUATRO"),
        (r'\bCOMARCA DE PASSA TEMPO\b', "COMARCA DE PASSA-TEMPO"),
        # This special rule ensures "SÃO" is not part of a longer name like "SÃO JOÃO".
        # It matches "COMARCA DE SÃO" only if it's not followed by another word.
        (r'\bCOMARCA DE SÃO\b(?!\s+\w)', "COMARCA DE SÃO DOMINGOS DO PRATA"),
        (r'\bCOMARCA DE TEÓFILO OTONI\b', "COMARCA DE TEÓFILO OTÔNI"),
        (r'\bCOMARCA DE VISCONDE DO RIO BRANCO\b', "COMARCA DE VISCONDE RIO BRANCO"),
    ]

    corrected_lines = []
    for line in lines:
        # Start with the original line
        corrected_line = line

        # Apply all specific, case-insensitive replacements
        for pattern, replacement in replacements:
            corrected_line = re.sub(pattern, replacement, corrected_line, flags=re.IGNORECASE)

        # Finally, apply the original correction: replace the first period with a space.
        corrected_line = re.sub(r'\.', ' ', corrected_line, count=1)

        corrected_lines.append(corrected_line)

    return corrected_lines
# ========================= MODIFIED FUNCTION END =========================


def correct_summary_file(part):
    """
    Reads a summary file, applies correction, and overwrites the original file.
    This function handles file I/O and UI feedback.
    """
    sumario_fn = sumario_filename_vars[part - 1].get()
    if not sumario_fn:
        set_comarca_status("Carregue um arquivo de sumário primeiro.", part)
        return

    try:
        set_comarca_status(f"Corrigindo sumário (Parte {part})...", part)
        with open(sumario_fn, 'r', encoding='windows-1252', errors='replace') as f:
            original_lines = f.readlines()

        # Use the pure function to get corrected lines
        corrected_lines = _perform_summary_correction(original_lines)

        # Overwrite the original file with the corrected content
        with open(sumario_fn, 'w', encoding='windows-1252', errors='replace') as f:
            f.writelines(corrected_lines)
        set_comarca_status(f"Sumário (Parte {part}) corrigido com sucesso.", part)

    except FileNotFoundError:
        set_comarca_status(f"Erro: Arquivo '{os.path.basename(sumario_fn)}' não encontrado.", part)
    except Exception as e:
        set_comarca_status(f"Erro ao corrigir sumário: {e}", part)


def start_correct_summary(part):
    """Starts the summary correction process in a separate thread."""
    threading.Thread(target=correct_summary_file, args=(part,), daemon=True).start()


def preparar_listas(lines):
    """Parses summary lines to extract comarca names."""
    comarca_nome = []
    if not lines: return comarca_nome
    for linha in lines:
        linha = linha.strip()
        if not linha or "SUMÁRIO" in linha.upper(): continue
        match = re.match(r'^(.*?)\.{2,}', linha)
        if match:
            nome = match.group(1).strip()
            # Remove numbering like "1. " or "1 " from the start
            nome_final = re.sub(r'^\d+\s*\.?\s*', '', nome).strip()
            comarca_nome.append(nome_final)
    return comarca_nome


def acrescentar_comarcas(sumario_lines, minas_filename, part):
    """
    Inserts comarca names from the summary into the verticalized text file.

    This function implements a specific logic derived from an older version:
    1. It iterates through the text file line by line.
    2. For every line that matches the header ('DIÁRIO DO JUDICIÁRIO...'),
       it "consumes" one comarca name from the summary list.
    3. The comarca name is only *inserted* into the text if the header line
       is immediately followed by a blank line.
    4. If the header is not followed by a blank line, the comarca name is
       skipped/discarded, but the index advances, keeping the file's headers
       in sync with the summary's list of comarcas.
    """
    if not sumario_lines or not minas_filename:
        set_comarca_status("Carregue o sumário e o TXT com filtro.", part)
        return
    try:
        # Step 1: Prepare the list of comarca names from the summary file.
        comarca_nome = preparar_listas(sumario_lines)
        if not comarca_nome:
            set_comarca_status("Nenhuma comarca encontrada no sumário para inserir.", part)
            return

        # Step 2: Read the target file into memory.
        with open(minas_filename, 'r', encoding='windows-1252', errors='replace') as sujo:
            linhas = sujo.readlines()

        output_buffer = io.StringIO()
        comarca_idx = 0
        header_pattern = r'DIÁRIO DO JUDICIÁRIO DO TJMG'

        # Step 3: Process the file line by line.
        for i, line in enumerate(linhas):
            # Always write the current line to the buffer.
            output_buffer.write(line)

            # If we've already placed all comarcas, no need for further checks.
            if comarca_idx >= len(comarca_nome):
                continue

            # Check if the current line is a header.
            if re.search(header_pattern, line, re.IGNORECASE):
                # It's a header. Check if the next line is blank.
                is_next_line_blank = (i + 1 < len(linhas)) and (len(linhas[i + 1].strip()) <= 1)

                if is_next_line_blank:
                    # VALID INSERTION POINT: Header is followed by a blank line.
                    # Insert the current comarca name right after the header line.
                    output_buffer.write(comarca_nome[comarca_idx] + "\n")
                # else:
                    # NO INSERTION: Header is not followed by a blank line.
                    # Do nothing here, but the comarca index will be incremented below.

                # CRUCIAL LOGIC: Advance the comarca index for *every* header found,
                # whether the name was inserted or not. This keeps the summary list
                # synchronized with all headers in the document.
                comarca_idx += 1

        # Step 4: Overwrite the original file with the modified content.
        with open(minas_filename, 'w', encoding='windows-1252', errors='replace') as novo:
            novo.write(output_buffer.getvalue())

        total_comarcas = len(comarca_nome)
        status_msg = f"Arquivo '{os.path.basename(minas_filename)}' atualizado. {comarca_idx}/{total_comarcas} cabeçalhos correspondidos."
        set_comarca_status(status_msg, part)

    except Exception as e:
        set_comarca_status(f"Erro ao inserir comarcas: {e}", part)


def start_comarca_processing(part):
    """Starts the comarca insertion process in a separate thread."""

    def process_in_thread():
        sumario_fn = sumario_filename_vars[part - 1].get()
        minas_fn = minas_filename_vars[part - 1].get()
        if not sumario_fn or not minas_fn:
            set_comarca_status("Carregue o sumário e o TXT com filtro.", part)
            return
        try:
            with open(sumario_fn, 'r', encoding='windows-1252', errors='replace') as f:
                acrescentar_comarcas(f.readlines(), minas_fn, part)
        except Exception as e:
            set_comarca_status(f"Erro no processamento: {e}", part)

    threading.Thread(target=process_in_thread, daemon=True).start()


# --- Automatic Summary Splitting Logic ---
def _normalize_text(text):
    """Normalizes text by converting to uppercase and removing extra spaces."""
    return ' '.join(str(text).strip().upper().split())


def extract_text_from_pdf(pdf_path, page_numbers=None):
    """Extracts text from specified pages of a PDF file."""
    rsrcmgr = PDFResourceManager()
    retstr = io.StringIO()
    device = TextConverter(rsrcmgr, retstr, laparams=LAParams())
    with open(pdf_path, 'rb') as fp:
        interpreter = PDFPageInterpreter(rsrcmgr, device)
        for page in PDFPage.get_pages(fp, pagenos=set(page_numbers) if page_numbers else None, check_extractable=True):
            interpreter.process_page(page)
    text = retstr.getvalue()
    device.close()
    retstr.close()
    return text


def _find_split_comarca_in_pdf(pdf_path):
    """Finds the first comarca name in the header of a PDF."""
    try:
        text = extract_text_from_pdf(pdf_path, page_numbers=[0])
        if not text: return None
        header_pattern = re.compile(r'di[áa]rio\s+do\s+judici[áa]rio.+?tjmg', re.IGNORECASE)
        lines = text.split('\n')
        for line in lines:
            match = header_pattern.search(line)
            if match:
                remaining_text = line[match.end():].strip()
                comarca_candidate = re.sub(r'^[^\w(]+', '', remaining_text).strip()
                if len(comarca_candidate) > 3: return comarca_candidate
        header_found = False
        for line in lines:
            if header_pattern.search(line.strip()): header_found = True; continue
            if header_found and line.strip() and not line.strip().isdigit() and len(line.strip()) > 3:
                return line.strip()
        return None
    except Exception:
        return None


def _extract_full_summary_from_pdf(pdf_path):
    """Extracts the entire summary section from the end of a PDF."""
    with open(pdf_path, 'rb') as fp:
        total_pages = sum(1 for _ in PDFPage.get_pages(fp, check_extractable=False))
    # Search in the last 30 pages for the summary
    text = extract_text_from_pdf(pdf_path, page_numbers=list(range(max(0, total_pages - 30), total_pages)))
    summary_start_index = text.upper().rfind("SUMÁRIO")
    if summary_start_index == -1: return None
    return text[summary_start_index:].replace('\r\n', '\n')


def split_and_save_summaries():
    """
    Main function to automatically find the split point in a summary,
    divide it into two parts, and save them to their respective files.
    """
    split_status_var.set("Iniciando processo...")
    win.update_idletasks()
    pdf1_path, pdf2_path = state.get("pdf1_path"), state.get("pdf2_path")
    if not pdf1_path or not pdf2_path:
        split_status_var.set("Erro: Selecione os PDFs das Partes 1 e 2 na primeira aba.")
        return
    try:
        split_status_var.set("Procurando comarca divisora no PDF da Parte 2...")
        win.update_idletasks()
        split_comarca_name = _find_split_comarca_in_pdf(pdf2_path)
        if not split_comarca_name:
            split_status_var.set("ERRO: Não foi possível localizar a comarca de divisão no início do PDF.")
            return
        normalized_split_comarca = _normalize_text(split_comarca_name)
        split_status_var.set(f"Divisor: '{split_comarca_name}'. Extraindo o sumário...")
        win.update_idletasks()

        full_summary_content = _extract_full_summary_from_pdf(pdf2_path)
        if not full_summary_content:
            split_status_var.set("ERRO: Seção 'SUMÁRIO' não encontrada no final do PDF.")
            return
        summary_lines = full_summary_content.split('\n')
        split_status_var.set("Sumário extraído. Procurando ponto de divisão...")
        win.update_idletasks()

        split_line_index = -1
        target_with_prefix = "COMARCA DE " + normalized_split_comarca

        for i, line in enumerate(summary_lines):
            match = re.match(r'^(.*?)\.{2,}', line.strip())
            if match:
                summary_comarca_name = re.sub(r'^\d+\s*\.\s*', '', match.group(1).strip()).strip()
                normalized_summary_comarca = _normalize_text(summary_comarca_name)
                if (normalized_summary_comarca == target_with_prefix or
                        normalized_summary_comarca == normalized_split_comarca):
                    split_line_index = i
                    break

        if split_line_index == -1:
            split_status_var.set(f"ERRO: Divisor '{split_comarca_name}' não encontrado no sumário.")
            return

        part1_text = "\n".join(summary_lines[:split_line_index])
        part2_text = "SUMÁRIO\n" + "\n".join(summary_lines[split_line_index:])
        with open(os.path.splitext(pdf1_path)[0] + "_sumario.txt", "w", encoding="windows-1252", errors='replace') as f:
            f.write(part1_text)
        with open(os.path.splitext(pdf2_path)[0] + "_sumario.txt", "w", encoding="windows-1252", errors='replace') as f:
            f.write(part2_text)
        split_status_var.set("Sucesso! Sumários divididos e salvos.")
    except Exception as e:
        split_status_var.set(f"Erro inesperado: {e}")


def start_split_summary():
    """Starts the summary splitting process in a separate thread."""
    threading.Thread(target=split_and_save_summaries, daemon=True).start()


# ===================== Interface Gráfica (UI/UX) =====================
# Main window setup with updated version title
win = tk.Tk()
win.title('Power ANT - Ferramenta Integrada v5.0') # <-- VERSION UPDATED
win.geometry("950x550")
win.minsize(900, 550)
win.option_add("*Font", ("Segoe UI", 11))

# --- Global UI Variables ---
state = {"pdf1_path": None, "pdf2_path": None}
is_yesterday_var = tk.BooleanVar(value=False)
date_filename_var = tk.StringVar()
date_display_var = tk.StringVar()
is_yesterday_var.trace_add("write", update_date_display)
update_date_display()
linha1, margem1, pagina_inicial1 = tk.DoubleVar(value=2.0), tk.DoubleVar(value=6.0), tk.IntVar(value=0)
linha2, margem2, pagina_inicial2 = tk.DoubleVar(value=2.0), tk.DoubleVar(value=6.0), tk.IntVar(value=0)
sumario_filename_vars = [tk.StringVar(), tk.StringVar()]
minas_filename_vars = [tk.StringVar(), tk.StringVar()]
lbl_sumario_arquivo_vals, lbl_minas_arquivo_vals = [], []
split_status_var = tk.StringVar(value="Aguardando ação do usuário...")

# --- Main Window Layout ---
notebook = ttk.Notebook(win)
notebook.pack(fill='both', expand=True, padx=10, pady=10)

# ================== Aba 1: Verticalização dos PDFs ==================
frame_etapa1 = ttk.Frame(notebook, padding=18)
notebook.add(frame_etapa1, text="1. Verticalização dos PDFs")
top_bar = ttk.Frame(frame_etapa1)
top_bar.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 10))
top_bar.columnconfigure(2, weight=1)
ttk.Checkbutton(top_bar, text="O caderno é de ontem?", variable=is_yesterday_var).grid(row=0, column=0, sticky='w')
ttk.Label(top_bar, text="Data usada:").grid(row=0, column=1, padx=(12, 6), sticky='e')
ttk.Label(top_bar, textvariable=date_display_var, foreground='#004488', font=("Segoe UI", 11, "bold")).grid(row=0,
                                                                                                            column=2,
                                                                                                            sticky='w')

lf1 = ttk.LabelFrame(frame_etapa1, text="Primeira Parte", padding=(18, 12))
lf1.grid(row=1, column=0, sticky='nsew', padx=(0, 8), pady=(0, 8))
lf2 = ttk.LabelFrame(frame_etapa1, text="Segunda Parte", padding=(18, 12))
lf2.grid(row=1, column=1, sticky='nsew', padx=(8, 0), pady=(0, 8))
frame_etapa1.columnconfigure(0, weight=1)
frame_etapa1.columnconfigure(1, weight=1)

# --- Controls for Part 1 ---
ttk.Button(lf1, text='Selecionar PDF', command=lambda: open_pdf(1)).grid(row=0, column=0, columnspan=2, pady=(0, 6),
                                                                         sticky='ew')
ttk.Label(lf1, text="Arquivo:").grid(row=1, column=0, sticky='e', pady=(0, 6))
nome_caderno1 = ttk.Label(lf1, text="Nenhum arquivo", foreground='gray')
nome_caderno1.grid(row=1, column=1, sticky='w', pady=(0, 6))
ttk.Label(lf1, text='Dist. linhas:').grid(row=2, column=0, sticky='e', pady=2)
ttk.Entry(lf1, textvariable=linha1, width=8).grid(row=2, column=1, sticky='w', pady=2)
ttk.Label(lf1, text='Dist. caracteres:').grid(row=3, column=0, sticky='e', pady=2)
ttk.Entry(lf1, textvariable=margem1, width=8).grid(row=3, column=1, sticky='w', pady=2)
ttk.Label(lf1, text='Página inicial:').grid(row=4, column=0, sticky='e', pady=2)
ttk.Entry(lf1, textvariable=pagina_inicial1, width=8).grid(row=4, column=1, sticky='w', pady=2)
ttk.Button(lf1, text='Verticalizar', command=lambda: start_verticalizacao(1)).grid(row=5, column=0, columnspan=2,
                                                                                   pady=(12, 4), sticky='ew')
pb1 = ttk.Progressbar(lf1, orient='horizontal', mode='determinate')
pb1.grid(row=6, column=0, columnspan=2, sticky='ew', pady=(4, 0))
percent_label1 = ttk.Label(lf1, text="")
percent_label1.grid(row=7, column=0, columnspan=2, sticky='e', pady=(2, 0))

# --- Controls for Part 2 ---
ttk.Button(lf2, text='Selecionar PDF', command=lambda: open_pdf(2)).grid(row=0, column=0, columnspan=2, pady=(0, 6),
                                                                         sticky='ew')
ttk.Label(lf2, text="Arquivo:").grid(row=1, column=0, sticky='e', pady=(0, 6))
nome_caderno2 = ttk.Label(lf2, text="Nenhum arquivo", foreground='gray')
nome_caderno2.grid(row=1, column=1, sticky='w', pady=(0, 6))
ttk.Label(lf2, text='Dist. linhas:').grid(row=2, column=0, sticky='e', pady=2)
ttk.Entry(lf2, textvariable=linha2, width=8).grid(row=2, column=1, sticky='w', pady=2)
ttk.Label(lf2, text='Dist. caracteres:').grid(row=3, column=0, sticky='e', pady=2)
ttk.Entry(lf2, textvariable=margem2, width=8).grid(row=3, column=1, sticky='w', pady=2)
ttk.Label(lf2, text='Página inicial:').grid(row=4, column=0, sticky='e', pady=2)
ttk.Entry(lf2, textvariable=pagina_inicial2, width=8).grid(row=4, column=1, sticky='w', pady=2)
ttk.Button(lf2, text='Verticalizar', command=lambda: start_verticalizacao(2)).grid(row=5, column=0, columnspan=2,
                                                                                   pady=(12, 4), sticky='ew')
pb2 = ttk.Progressbar(lf2, orient='horizontal', mode='determinate')
pb2.grid(row=6, column=0, columnspan=2, sticky='ew', pady=(4, 0))
percent_label2 = ttk.Label(lf2, text="")
percent_label2.grid(row=7, column=0, columnspan=2, sticky='e', pady=(2, 0))

status_label = ttk.Label(frame_etapa1, text="Aguardando ação.", foreground='#007700')
status_label.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(8, 0))

# ================== Aba 2: Sumário e Comarcas ==================
frame_comarcas = ttk.Frame(notebook, padding=18)
notebook.add(frame_comarcas, text="2. Sumário e Comarcas")
frame_comarcas.columnconfigure([0, 1], weight=1)
frame_comarcas.rowconfigure(2, weight=1)

# --- Step 1: Automatic Summary Splitting ---
lf_auto = ttk.LabelFrame(frame_comarcas, text="Passo 1: Automação de Sumário", padding=12)
lf_auto.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 10))
lf_auto.columnconfigure(0, weight=1)
ttk.Button(lf_auto, text="Extrair e Criar Sumários (Automático)", command=start_split_summary).grid(row=0, column=0,
                                                                                                    sticky='ew', pady=4)
lbl_split_status = ttk.Label(lf_auto, textvariable=split_status_var, foreground="#004488", wraplength=800,
                             justify='center')
lbl_split_status.grid(row=1, column=0, sticky='ew', pady=(4, 0))

# --- Loop to create UI for Part 1 and Part 2 comarca processing ---
for i, part_num in enumerate([1, 2]):
    lf = ttk.LabelFrame(frame_comarcas, text=f"Processamento Manual (Parte {part_num})", padding=12)
    lf.grid(row=1, column=i, rowspan=2, sticky='nsew', padx=(0, 8) if i == 0 else (8, 0))
    lf.columnconfigure(0, weight=1)

    # Passo 2: Carregar arquivos
    lf_load = ttk.LabelFrame(lf, text="Passo 2: Carregar Arquivos", padding=10)
    lf_load.grid(row=0, column=0, sticky='ew', pady=(0, 10))
    lf_load.columnconfigure(1, weight=1)

    ttk.Button(lf_load, text="Carregar sumário", command=lambda p=part_num: open_file_dialog(p, 'sumario')).grid(row=0,
                                                                                                                 column=0,
                                                                                                                 sticky='w',
                                                                                                                 padx=(0, 8),
                                                                                                                 pady=2)
    lbl_sumario = ttk.Label(lf_load, text="(nenhum)", foreground="gray", anchor='w')
    lbl_sumario.grid(row=0, column=1, sticky='ew')
    lbl_sumario_arquivo_vals.append(lbl_sumario)

    ttk.Button(lf_load, text="Carregar txt com filtro", command=lambda p=part_num: open_file_dialog(p, 'minas')).grid(
        row=1, column=0, sticky='w', padx=(0, 8), pady=2)
    lbl_minas = ttk.Label(lf_load, text="(nenhum)", foreground="gray", anchor='w')
    lbl_minas.grid(row=1, column=1, sticky='ew')
    lbl_minas_arquivo_vals.append(lbl_minas)

    # Passo 3: Ações de Processamento
    lf_actions = ttk.LabelFrame(lf, text="Passo 3: Processar Arquivos", padding=10)
    lf_actions.grid(row=1, column=0, sticky='ew')
    lf_actions.columnconfigure([0, 1], weight=1)

    ttk.Button(lf_actions, text="Corrigir Sumário", command=lambda p=part_num: start_correct_summary(p)).grid(row=0,
                                                                                                              column=0,
                                                                                                              pady=4,
                                                                                                              padx=(0, 2),
                                                                                                              sticky='ew')
    ttk.Button(lf_actions, text="Adicionar Comarcas", command=lambda p=part_num: start_comarca_processing(p)).grid(
        row=0, column=1, pady=4, padx=(2, 0), sticky='ew')

    # Status label for this part
    if part_num == 1:
        lbl_msg1 = ttk.Label(lf, text="", foreground="#004488", wraplength=400, justify='left')
        lbl_msg1.grid(row=2, column=0, sticky='ew', pady=(8, 0))
    else:
        lbl_msg2 = ttk.Label(lf, text="", foreground="#004488", wraplength=400, justify='left')
        lbl_msg2.grid(row=2, column=0, sticky='ew', pady=(8, 0))


# --- Utility Functions for Window ---
def center(win_handle):
    """Centers the window on the screen."""
    win_handle.update_idletasks()
    width, height = win_handle.winfo_width(), win_handle.winfo_height()
    x, y = (win_handle.winfo_screenwidth() // 2) - (width // 2), (win_handle.winfo_screenheight() // 2) - (height // 2)
    win_handle.geometry(f'{width}x{height}+{x}+{y}')


if __name__ == "__main__":
    center(win)
    win.mainloop()