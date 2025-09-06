# Custom file to fix pwd module issue on Windows
from typing import List, Optional, Any, Dict, Union

# Import PyPDF2 for direct PDF handling
import PyPDF2

class CustomPDFLoader:
    """Custom PDF loader that doesn't depend on pwd module"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
    
    def load(self) -> List[Any]:
        """Load PDF and return documents in LangChain format"""
        documents = []
        
        try:
            # Open the PDF file
            with open(self.file_path, 'rb') as file:
                # Create a PDF reader object
                pdf_reader = PyPDF2.PdfReader(file)
                
                # Get the number of pages
                num_pages = len(pdf_reader.pages)
                
                # Extract text from each page
                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    
                    # Skip empty pages
                    if not text or text.isspace():
                        continue
                    
                    # Create a document object with properties
                    class Document:
                        def __init__(self, page_content: str, metadata: Dict[str, Any]):
                            self.page_content = page_content
                            self.metadata = metadata
                    
                    document = Document(text, {"source": self.file_path, "page": page_num})
                    documents.append(document)
            
            return documents
        except Exception as e:
            print(f"Error loading PDF: {str(e)}")
            return []

# This is the class that will be used instead of PyPDFLoader
PyPDFLoader = CustomPDFLoader
