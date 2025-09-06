import os
import sys
import subprocess
from pathlib import Path
import docx2pdf

def convert_docs_to_pdf():
    """
    Convert all Word documents in the 'worddocs' folder to PDF and save them in the 'tempfolder' directory.
    """
    # Create directories if they don't exist
    worddocs_dir = Path("worddocs")
    tempfolder_dir = Path("tempfolder")
    
    if not worddocs_dir.exists():
        print(f"Creating directory: {worddocs_dir}")
        worddocs_dir.mkdir(exist_ok=True)
    
    if not tempfolder_dir.exists():
        print(f"Creating directory: {tempfolder_dir}")
        tempfolder_dir.mkdir(exist_ok=True)
    
    # Get all Word documents in the worddocs folder
    word_files = list(worddocs_dir.glob("*.docx")) + list(worddocs_dir.glob("*.doc"))
    
    if not word_files:
        print("No Word documents found in the 'worddocs' folder.")
        return
    
    print(f"Found {len(word_files)} Word document(s) to convert.")
    
    # Convert each Word document to PDF
    for word_file in word_files:
        pdf_file = tempfolder_dir / f"{word_file.stem}.pdf"
        print(f"Converting {word_file} to {pdf_file}")
        
        try:
            # Use docx2pdf for conversion
            docx2pdf.convert(str(word_file), str(pdf_file))
            print(f"Successfully converted {word_file.name} to PDF.")
        except Exception as e:
            print(f"Error converting {word_file.name}: {str(e)}")

if __name__ == "__main__":
    print("Starting Word to PDF conversion...")
    convert_docs_to_pdf()
    print("Conversion process completed.")
