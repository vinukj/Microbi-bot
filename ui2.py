# Import Required Libraries
import os
import json
import hashlib
import concurrent.futures
import time
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
import streamlit as st
from streamlit_chat import message
# Import our custom loader that avoids pwd module issue
from custom_loaders import PyPDFLoader
from langchain.text_splitter import CharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain.chains import RetrievalQA
from langchain_community.embeddings import CohereEmbeddings
from langchain.prompts import PromptTemplate
from langchain_community.llms import Cohere
from docx2pdf import convert


st.set_page_config(page_title="🌴 MICROBI BOT ", page_icon=":smile:")

# Initialize session state at the very beginning
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []
if "generated" not in st.session_state:
    st.session_state["generated"] = []
if "past" not in st.session_state:
    st.session_state["past"] = []
if "language" not in st.session_state:
    st.session_state["language"] = "English"

# Language code mapping for Cohere
LANGUAGE_CODES = {
    "English": "en",
    "Kannada": "kn",
    "Telugu": "te",
    "Tamil": "ta",
    "Marathi": "mr",
    "Hindi": "hi",
    "Malayalam": "ml"
}

if not os.path.exists("./tempfolder"):
    os.makedirs("./tempfolder")

if not os.path.exists("./worddocs"):
    os.makedirs("./worddocs")

# File to track processed PDFs
PROCESSED_FILES_TRACKER = "./.processed_pdfs.json"

# Function to handle file uploads
def handle_file_upload(uploaded_file):
    """Handle uploaded files - process docs to PDF and move to appropriate folders"""
    if uploaded_file is not None:
        # Get file extension
        file_extension = Path(uploaded_file.name).suffix.lower()
        
        # Create a temporary file to save the uploaded content
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            temp_path = tmp_file.name
        
        try:
            # Handle different file types
            if file_extension in ['.doc', '.docx']:
                # Save to worddocs folder
                target_path = os.path.join("worddocs", uploaded_file.name)
                shutil.copy(temp_path, target_path)
                
                # Convert to PDF
                pdf_filename = Path(uploaded_file.name).stem + ".pdf"
                pdf_path = os.path.join("tempfolder", pdf_filename)
                
                # Use docx2pdf to convert
                convert(target_path, pdf_path)
                st.sidebar.success(f"Converted and saved {uploaded_file.name} as PDF")
                
                # Process the new PDF
                process_single_pdf(pdf_path)
                
            elif file_extension == '.pdf':
                # Save directly to tempfolder
                target_path = os.path.join("tempfolder", uploaded_file.name)
                shutil.copy(temp_path, target_path)
                st.sidebar.success(f"Saved PDF: {uploaded_file.name}")
                
                # Process the new PDF
                process_single_pdf(target_path)
                
            else:
                st.sidebar.error("Unsupported file format. Please upload .doc, .docx, or .pdf files.")
                
        except Exception as e:
            st.sidebar.error(f"Error processing file: {str(e)}")
        finally:
            # Clean up the temp file
            if os.path.exists(temp_path):
                os.unlink(temp_path)

# Function to get file hash for tracking changes
def get_file_hash(file_path):
    """Calculate MD5 hash of a file to detect changes"""
    with open(file_path, "rb") as f:
        file_hash = hashlib.md5(f.read()).hexdigest()
    return file_hash

# Load the record of processed PDFs
def load_processed_files():
    """Load the record of previously processed PDF files"""
    if os.path.exists(PROCESSED_FILES_TRACKER):
        with open(PROCESSED_FILES_TRACKER, "r") as f:
            return json.load(f)
    return {}

# Save the record of processed PDFs
def save_processed_files(processed_files):
    """Save the record of processed PDF files"""
    with open(PROCESSED_FILES_TRACKER, "w") as f:
        json.dump(processed_files, f)

st.markdown(
    "<h1 style='text-align: center; background: linear-gradient(90deg, #5D9C59, #85B88F); padding: 20px; color: white; border-radius: 15px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);'>Microbi BOT</h1>",
    unsafe_allow_html=True,
)

st.markdown(
    """
    <style>
        body {
            background-color: #2b2727;
        }
        .reportview-container>.main>.block-container {
            background-color: #2b2727;
            border-radius: 10px;
            padding: 20px;
            box-shadow: rgba(0, 0, 0, 0.1) 0px 4px 12px;
            backdrop-filter: blur(10px);
        }
        .stTextInput>div>div>input {
            border: 1px solid #85B88F;
            border-radius: 5px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


st.markdown("""
<style>
    .message-container {
        background-color: transparent;
        padding: 0;
        margin: 0;
        display: flex;
        justify-content: center;
        max-width: 90%;
        margin-left: auto;
        margin-right: auto;
    }
    .message-content {
        background-color: rgba(255, 255, 255, 0.95);
        border-radius: 15px;
        padding: 15px;
        box-shadow: 0 3px 8px rgba(0,0,0,0.12);
        margin-bottom: 12px;
        width: 90%;
        border-top: 1px solid rgba(255,255,255,0.5);
    }
    .message-content.is-user {
        background-color: #ECF8F9;
        color: #2C3333;
        border-left: 4px solid #5D9C59;
    }
    /* Center avatars */
    .stAvatar {
        display: flex;
        justify-content: center;
    }
    /* Loading animation */
    @keyframes pulse {
        0% { opacity: 0.6; transform: scale(1); }
        50% { opacity: 1; transform: scale(1.05); }
        100% { opacity: 0.6; transform: scale(1); }
    }
    .loading-animation {
        display: flex;
        justify-content: center;
        align-items: center;
        margin: 20px 0;
    }
    .loading-animation .dot {
        height: 12px;
        width: 12px;
        margin: 0 6px;
        border-radius: 50%;
        background-color: #5D9C59;
        display: inline-block;
        animation: pulse 1.5s infinite ease-in-out;
    }
    .loading-animation .dot:nth-child(2) {
        animation-delay: 0.2s;
    }
    .loading-animation .dot:nth-child(3) {
        animation-delay: 0.4s;
    }
</style>
""", unsafe_allow_html=True)


# Initialzing Text Splitter
# Using a more robust text splitter configuration with smaller chunks and better handling
text_splitter = CharacterTextSplitter(
    chunk_size=300,
    chunk_overlap=50,
    separator="\n",
    is_separator_regex=False,
    length_function=len,
    keep_separator=True
)

# Initializing Cohere Embedding
# Use standard LangChain community implementation for stability
embeddings = CohereEmbeddings(
    model="large",
    cohere_api_key=st.secrets["cohere_apikey"],
    user_agent=st.secrets["user_agent"]
)

def PDF_loader(document):
    """Load a single PDF document and process it"""
    try:
        # Use standard LangChain community modules for simplicity and stability
        from langchain_community.llms import Cohere
        
        loader = PyPDFLoader(document)  # Changed from OnlinePDFLoader
        documents = loader.load()
        prompt_template = """ 
        You are an AI Chatbot developed to help users by suggesting eco-friendly farming methods, alternatives to chemical pesticides and fertilizers, and maximizing profits. Use the following pieces of context to answer the question at the end. Greet Users!!
        {context}

        {question}
        """
        PROMPT = PromptTemplate(
            template=prompt_template, input_variables=["context", "question"]
        )
        chain_type_kwargs = {"prompt": PROMPT}
        
        # Process documents in smaller batches to avoid thread pool issues
        texts = []
        for doc in documents:
            try:
                # Process one document at a time to prevent overloading thread pools
                doc_texts = text_splitter.split_documents([doc])
                texts.extend(doc_texts)
            except Exception as e:
                st.warning(f"Error splitting document: {str(e)}")
                
        # Add documents to the global database
        global db
        if db is None:
            # Use persist directory to save the database to disk
            db = Chroma.from_documents(
                texts, 
                embeddings,
                persist_directory="./chroma_db"
            )
            db.persist()  # Ensure data is saved to disk
        else:
            # Add to existing database
            db.add_documents(texts)
            db.persist()  # Save changes to disk
        
        retriever = db.as_retriever(search_kwargs={"k": 4})
        global qa
        
        llm = Cohere(
            model="command",
            temperature=0.7,  # Slightly reduced temperature for more consistent responses
            cohere_api_key=st.secrets["cohere_apikey"],
        )
        
        qa = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=retriever,
            return_source_documents=False,
            chain_type_kwargs=chain_type_kwargs,
        )
        return "Ready"
    except Exception as e:
        st.error(f"Error loading PDF: {str(e)}")
        return f"Error: {str(e)}"

def process_single_pdf(file_path):
    """Process a single PDF file and update the database"""
    # Load processed files record
    processed_files = load_processed_files()
    
    try:
        # Calculate file hash
        current_hash = get_file_hash(file_path)
        
        # Check if file is new or modified
        if file_path not in processed_files or processed_files[file_path]["hash"] != current_hash:
            st.sidebar.info(f"Processing file: {os.path.basename(file_path)}")
            PDF_loader(file_path)
            
            # Update processed files record
            processed_files[file_path] = {
                "hash": current_hash,
                "last_processed": datetime.now().isoformat()
            }
            
            # Save updated record
            save_processed_files(processed_files)
            return True
        else:
            st.sidebar.info(f"File already processed: {os.path.basename(file_path)}")
            return False
    except Exception as e:
        st.sidebar.error(f"Error processing file: {str(e)}")
        return False

def process_pdfs_in_folder():
    """Process all PDF files in the tempfolder that haven't been processed yet"""
    # Get all PDF files in tempfolder
    tempfolder_dir = Path("tempfolder")
    pdf_files = list(tempfolder_dir.glob("*.pdf"))
    
    if not pdf_files:
        st.sidebar.warning("No PDF files found in tempfolder.")
        return
    
    # Load record of processed files
    processed_files = load_processed_files()
    
    # On first startup, process all files regardless of previous processing
    # to build the in-memory database
    if "db" not in globals() or db is None:
        st.sidebar.info("Building knowledge base from PDFs...")
        for pdf_file in pdf_files:
            file_path = str(pdf_file)
            process_single_pdf(file_path)
        
        st.sidebar.success(f"Processed {len(pdf_files)} PDF files.")
        return
    
    # Check for new or modified files
    new_files_count = 0
    for pdf_file in pdf_files:
        file_path = str(pdf_file)
        if process_single_pdf(file_path):
            new_files_count += 1
    
    if new_files_count > 0:
        st.sidebar.success(f"Processed {new_files_count} new/modified PDF files.")
    else:
        st.sidebar.info("No new PDF files to process.")

# Initialize global variables
db = None
qa = None

# Check for existing database on disk
if os.path.exists("./chroma_db"):
    try:
        # Try to load the existing database from disk
        db = Chroma(
            persist_directory="./chroma_db",
            embedding_function=embeddings
        )
        st.sidebar.success("Loaded existing knowledge base from disk.")
        
        # Initialize QA system with the loaded database
        retriever = db.as_retriever(search_kwargs={"k": 4})
        qa = RetrievalQA.from_chain_type(
            llm=Cohere(
                model="command",
                temperature=0.7,
                cohere_api_key=st.secrets["cohere_apikey"],
            ),
            chain_type="stuff",
            retriever=retriever,
            return_source_documents=False,
        )
    except Exception as e:
        st.sidebar.error(f"Error loading existing database: {str(e)}")
        db = None
        qa = None

# Process PDFs when the app starts (if needed)
if db is None or qa is None:
    process_pdfs_in_folder()

# If still no data, show a warning
if qa is None:
    st.warning("No documents have been processed yet. Please add PDF files to the tempfolder directory.")

# Session State was initialized at the top of the script

# User Information - Placed at the top of the sidebar
st.sidebar.title("User Settings")
user_name = st.sidebar.text_input("Your Name:", value="Vinay", key="user_name")

# Language Selection - Moved up in the sidebar
selected_language = st.sidebar.selectbox(
    "Response Language:",
    ["English", "Kannada", "Telugu", "Tamil", "Marathi", "Hindi", "Malayalam"],
    key="selected_language",
    index=0
)
st.session_state["language"] = selected_language

# Agriculture type selection
agriculture_type = st.sidebar.selectbox("Type of Agriculture:", ["", "Organic", "Conventional", "Biodynamic"], key="agriculture_type")

# Clear conversation button - Moved up
clear_button = st.sidebar.button("Clear Conversation", key="clear")

if clear_button:
    st.session_state["generated"] = []
    st.session_state["past"] = []
    st.session_state["chat_history"] = []

# Add a separator
st.sidebar.markdown("---")

# File Upload Section in Sidebar - Moved down
st.sidebar.title("Document Upload")
st.sidebar.markdown("Upload documents to enhance the knowledge base")

uploaded_file = st.sidebar.file_uploader(
    "Upload documents (.doc, .docx, .pdf)", 
    type=["doc", "docx", "pdf"],
    help="Upload Word documents or PDFs to add to the knowledge base"
)

# Process uploaded file if any
if uploaded_file:
    handle_file_upload(uploaded_file)

def get_welcome_message():
    """Generate a welcome message based on user info directly in the selected language"""
    user_name = st.session_state.get("user_name", "")
    agriculture_type = st.session_state.get("agriculture_type", "")
    selected_language = st.session_state.get("language", "English")
    language_code = LANGUAGE_CODES.get(selected_language, "en")
    
    # If language is English, return the base message without calling the API
    if selected_language == "English":
        return f"Hello, {user_name}! I am ECO-AGRI BOT, and I'm here to help you with eco-friendly farming methods and alternatives to chemical pesticides and fertilizers. I see that you are interested in or practicing {agriculture_type} agriculture. Let's discuss how I can help you further."
    
    # Otherwise, generate directly in the target language
    try:
        # Create a prompt for generating the welcome message
        welcome_prompt = f"""
        Generate a friendly welcome message for a user named {user_name} who is interested in {agriculture_type} farming.
        The message should introduce yourself as ECO-AGRI BOT who helps with eco-friendly farming methods
        and alternatives to chemical pesticides and fertilizers.
        Keep it friendly and conversational. 
        Respond in {selected_language} language only.
        """
        
        # Use the command-r-plus model with language parameter
        welcome_llm = Cohere(
            model="command-r-plus",
            temperature=0.7,
            cohere_api_key=st.secrets["cohere_apikey"],
        )
        
        # Generate welcome message directly in the target language but without response_format
        welcome_message = welcome_llm.invoke(welcome_prompt)
        
        return welcome_message
    except Exception as e:
        st.sidebar.warning(f"Language generation error: {str(e)}")
        # Fallback to English if there's an error
        return f"Hello, {user_name}! I am ECO-AGRI BOT, and I'm here to help you with eco-friendly farming methods and alternatives to chemical pesticides and fertilizers. I see that you are interested in or practicing {agriculture_type} agriculture. Let's discuss how I can help you further."

# Generating Response
def generate_response(query):
    global qa
    if qa is None:
        return "I'm sorry, but I need some documents to learn from first. Please add PDF files to the tempfolder directory."
    
    try:
        # Ensure chat history is initialized
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = []
            
        # Get the selected language and its code
        selected_language = st.session_state.get("language", "English")
        language_code = LANGUAGE_CODES.get(selected_language, "en")
        
        # Use a timeout to prevent the thread pool from hanging
        import concurrent.futures
        import time
        
        def get_qa_response():
            # Use empty list as default if chat_history isn't available
            chat_history = st.session_state.get("chat_history", [])
            
            # Get context from the retriever first
            retriever = qa.retriever
            context_docs = retriever.get_relevant_documents(query)
            context = "\n\n".join([doc.page_content for doc in context_docs])
            
            # For non-English languages, use Cohere directly with instructions to use the language
            if selected_language != "English":
                prompt_template = f"""
                You are an AI Chatbot developed to help users by suggesting eco-friendly farming methods, 
                alternatives to chemical pesticides and fertilizers, and maximizing profits.
                Use the following pieces of context to answer the question. 
                You must respond in {selected_language} language only.
                
                Context:
                {context}
                
                Question: {query}
                
                Answer in {selected_language} language:
                """
                
                # Use the command-r-plus model with explicit instruction to use the language
                direct_llm = Cohere(
                    model="command-r-plus",
                    temperature=0.7,
                    cohere_api_key=st.secrets["cohere_apikey"],
                )
                
                # Call Cohere without the response_format parameter
                response = direct_llm.invoke(prompt_template)
                
                return {"result": response}
            else:
                # Use the standard QA pipeline for English
                return qa.invoke({"query": query, "chat_history": chat_history})
        
        # Use a new thread executor for each query to avoid thread pool shutdown issues
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(get_qa_response)
            try:
                # Set a reasonable timeout to prevent hanging
                result = future.result(timeout=30)
                return result["result"]
            except concurrent.futures.TimeoutError:
                return "I'm sorry, but it's taking me too long to generate a response. Please try a simpler question or try again later."
    except Exception as e:
        st.error(f"Error generating response: {str(e)}")
        return f"I'm sorry, but there was an error processing your request. Please try again or check the application logs."

response_container = st.container()
container = st.container()

with container:
    st.markdown("""
    <style>
    .stTextInput>div>div>input {
        border: 2px solid #5D9C59;
        border-radius: 8px;
        padding: 8px;
        background-color: rgba(255, 255, 255, 0.9);
    }
    .stButton>button {
        background-color: #5D9C59;
        color: white;
        border-radius: 8px;
        border: none;
        padding: 0.5rem 1rem;
        font-weight: bold;
        margin-left: 10px;
    }
    .stButton>button:hover {
        background-color: #4c8a48;
    }
    /* Form styling for better alignment */
    div[data-testid="column"] {
        display: flex;
        align-items: center;
    }
    div.stForm {
        background-color: rgba(255, 255, 255, 0.1);
        border-radius: 10px;
        padding: 5px;
        margin-bottom: 10px;
    }
    /* Remove padding from form items */
    div.stForm > div {
        padding-top: 0 !important;
        padding-bottom: 0 !important;
    }
    /* Remove extra space at form bottom */
    .stForm [data-testid="stFormSubmitButton"] {
        margin-top: 0 !important;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Function to handle message submission
    def submit_message():
        if st.session_state.input:
            user_message = st.session_state.input
            
            # Set loading state to true before generating response
            st.session_state["is_loading"] = True
            
            # Safely update session state for the user message first
            if "past" not in st.session_state:
                st.session_state["past"] = []
            if "generated" not in st.session_state:
                st.session_state["generated"] = []
            if "chat_history" not in st.session_state:
                st.session_state["chat_history"] = []
                
            # Add user message first so it appears immediately
            st.session_state["past"].append(user_message)
            
            # Generate response (this will take time)
            output = generate_response(user_message)
            
            # Now add the generated response
            st.session_state["generated"].append(output)
            
            # Append to chat history
            st.session_state["chat_history"].append((user_message, output))
            
            # Set loading state to false when response is ready
            st.session_state["is_loading"] = False
            
            # Clear the input after sending
            st.session_state.input = ""
    
    # Initialize loading state if not present
    if "is_loading" not in st.session_state:
        st.session_state["is_loading"] = False
    
    # Custom form layout with better alignment and Enter key support
    with st.form(key="message_form", clear_on_submit=True):
        cols = st.columns([1, 6, 1])
        with cols[0]:
            st.markdown("<div style='padding-top: 10px;'>You:</div>", unsafe_allow_html=True)
        with cols[1]:
            st.text_input(
                label="",
                key="input",
                placeholder="Type your message here...",
                label_visibility="collapsed",
            )
        with cols[2]:
            submit_button = st.form_submit_button("Send", on_click=submit_message)
            
    # Also add a keyboard shortcut for Shift+Enter to add new line
    st.markdown("""
    <script>
    const textareas = window.parent.document.querySelectorAll('textarea');
    textareas.forEach(textarea => {
        textarea.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                const form = textarea.closest('form');
                const submitButton = form.querySelector('button[type="submit"]');
                submitButton.click();
            }
        });
    });
    </script>
    """, unsafe_allow_html=True)
        
if st.session_state["generated"] or len(st.session_state.get("past", [])) > 0:
    with response_container:
        # Get the welcome message with translation if needed
        welcome = get_welcome_message()
        message(
            welcome,
            key="welcome_message",
            avatar_style="bottts",  # Bot-like avatar for the bot
            seed=42,  # Consistent seed for the bot avatar
        )
        
        # Display past conversations
        for i in range(len(st.session_state.get("past", []))):
            # Display user message
            message(
                st.session_state["past"][i],
                is_user=True,
                key=str(i) + "_user",
                avatar_style="personas",  # Human-like avatar for users
                seed=123,
            )
            
            # Display bot response if available
            if i < len(st.session_state.get("generated", [])):
                message(
                    st.session_state["generated"][i], 
                    key=str(i), 
                    avatar_style="bottts", 
                    seed=42
                )
        
        # Show loading animation if we're waiting for a response
        if st.session_state.get("is_loading", False):
            st.markdown(
                """
                <div class="loading-animation">
                    <div class="dot"></div>
                    <div class="dot"></div>
                    <div class="dot"></div>
                </div>
                """,
                unsafe_allow_html=True
            )

# Add background with farming-tech gradient
def add_bg_from_url():
    st.markdown(
         f"""
         <style>
         .stApp {{
             background: linear-gradient(to bottom right, #e1f5c4, #9dc183, #5d9c59);
             background-attachment: fixed;
             background-size: cover
         }}
         </style>
         """,
         unsafe_allow_html=True
     )

add_bg_from_url()
