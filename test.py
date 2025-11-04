import os
import json
import ollama
import pandas as pd
from docx import Document 

# --- 1. CONFIGURATION ---

# !!! CHANGE THIS TO THE FOLDER CONTAINING YOUR .adoc AND .docx FILES !!!
INPUT_FOLDER = "D:\\Projects\\auto-dmc\\documents" 

INFO_CODES_FILE = r'data\info_codes.json'
LLM_MODEL = "llama3.1:8b" # Change this to the model you have pulled in Ollama (e.g., 'mistral', 'phi3')
OUTPUT_CSV_FILE = 'document_info_codes.csv'

# --- END CONFIGURATION ---


# --- 2. LOAD THE INFO CODE STANDARD ---

try:
    # Look for info_codes.json in the same directory as this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    info_codes_path = os.path.join(script_dir, INFO_CODES_FILE)
    
    with open(info_codes_path, 'r', encoding='utf-8') as f:
        info_data = json.load(f)
except Exception as e:
    print(f"Error loading info codes: {e}")
    exit()

# Format the entire list into a string for the LLM prompt
CLASSIFICATION_LIST = ""
for item in info_data:
    CLASSIFICATION_LIST += f"{item['code']}: {item['title']}\n"


# --- 3. DOCUMENT TEXT EXTRACTION FUNCTION ---

def extract_text(filepath):
    """Extracts text content from .adoc or .docx files."""
    _, ext = os.path.splitext(filepath)
    ext = ext.lower()

    if ext == '.adoc':
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                # Read max 8KB of text
                return f.read(8192)
        except Exception:
            return "Error reading .adoc file"

    elif ext == '.docx':
        try:
            doc = Document(filepath)
            content = '\n'.join([p.text for p in doc.paragraphs])
            # Read max 8KB of text
            return content[:8192]
        except Exception:
            return "Error reading .docx file"
    
    return "Unsupported file type"


# --- 4. OLLAMA GENERATION FUNCTION (Unchanged) ---

def generate_info_code_with_ollama(document_text, model=LLM_MODEL):
    """
    Calls Ollama to classify the document text against the provided standard.
    Returns the 3-digit code string.
    """
    if document_text.startswith("Error") or document_text == "Unsupported file type":
        return "ERROR"

    system_prompt = (
        "You are a highly specialized document classifier. Your sole task is to analyze the "
        "provided DOCUMENT CONTENT and match its purpose to the most relevant 3-digit code "
        "from the following INFO CODE LIST. "
        "\nYour output MUST be ONLY the 3-digit code. Do not include any other text, punctuation, or explanation."
        "\nIf you cannot determine a clear match, output '910'." 
    )
    
    prompt = f"{system_prompt}\n\n"
    prompt += "--- INFO CODE LIST ---\n"
    prompt += CLASSIFICATION_LIST
    prompt += "\n----------------------\n"
    prompt += f"DOCUMENT CONTENT:\n---\n{document_text}\n---"
    
    try:
        # Use a low temperature for deterministic classification
        response = ollama.generate(
            model=model,
            prompt=prompt,
            options={"temperature": 0.0, "seed": 42} 
        )
        
        # Clean up the output to get just the code
        info_code = response['response'].strip().upper()
        
        if len(info_code) == 3 and info_code.isdigit():
            return info_code
        else:
            return "FAILED"

    except Exception:
        return "OLLAMA_ERR"

# --- 5. MAIN EXECUTION (Updated to traverse folder) ---

if __name__ == "__main__":
    
    results = []
    files_to_process = []
    
    print(f"Searching for .adoc and .docx files in: {INPUT_FOLDER}")
    
    # Traverse the input folder and find all supported files
    for filename in os.listdir(INPUT_FOLDER):
        if filename.endswith(('.adoc', '.docx')):
            files_to_process.append(os.path.join(INPUT_FOLDER, filename))

    if not files_to_process:
        print("No .adoc or .docx files found in the specified folder.")
        exit()

    for filepath in files_to_process:
        filename = os.path.basename(filepath)
        print(f"\nProcessing: {filename}...")
        
        # Step A: Extract Text
        doc_content = extract_text(filepath)
        
        # Step B: Generate Code
        info_code = generate_info_code_with_ollama(doc_content)
        
        # Step C: Look up details from the JSON list
        match = next((item for item in info_data if item['code'] == info_code), 
                     {'code': info_code, 'title': 'N/A', 'type': 'N/A'})
        
        # Step D: Store Result
        results.append({
            'File_Name': filename,
            'Info_Code': match['code'],
            'Code_Title': match['title'],
            'Code_Type': match['type']
        })
        
        print(f" -> Result: {match['code']} ({match['title']})")

    # Step E: Create DataFrame and save to CSV
    if results:
        results_df = pd.DataFrame(results)
        results_df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), OUTPUT_CSV_FILE), index=False)
        
        print("\n--- RESULTS ---")
        print(f"Successfully generated and saved results to: {OUTPUT_CSV_FILE}")
        
    else:
        # This should only happen if files_to_process was empty, which is checked earlier
        print("No files were processed.")