from flask import Flask, request, render_template, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from pypdf import PdfReader
import io
import os
import json
import time
import urllib.request
from urllib.parse import urlparse
from datetime import datetime
from flask import Flask, request, render_template, jsonify, redirect, url_for, flash, Response, stream_with_context
from langchain_community.llms import Ollama
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.prompts import PromptTemplate
from langchain.chains import RetrievalQA
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
import logging
from dotenv import load_dotenv
import shutil

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'default_secret')

# Database Config
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Login Manager Config
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# User Model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Create tables within context
with app.app_context():
    db.create_all()

# Initialize Ollama model
# Defaults
# OLLAMA_BASE_URL will be determined dynamically

def get_best_server():
    """
    Checks available RAM on configured servers and returns the best one.
    Expects OLLAMA_BASE_URL1 and OLLAMA_BASE_URL2 in env.
    Falls back to OLLAMA_BASE_URL or localhost if checks fail.
    """
    servers = [
        os.getenv('OLLAMA_BASE_URL1'),
        os.getenv('OLLAMA_BASE_URL2')
    ]
    # Filter None or empty strings
    servers = [s for s in servers if s]
    
    if not servers:
        return os.getenv('OLLAMA_BASE_URL', "http://127.0.0.1:11434"), ["NO LB CONFIG FOUND"]

    best_server = servers[0]
    max_free_ram = -1.0
    
    server_logs = []

    for server in servers:
        try:
            # Robust URL parsing
            parsed = urlparse(server)
            hostname = parsed.hostname
            
            # Assumption: Stats server runs on port 5001
            stats_url = f"http://{hostname}:5001/stats"
            
            # Short timeout
            with urllib.request.urlopen(stats_url, timeout=2.0) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    free_ram = float(data.get('free_ram_gb', 0))
                    
                    server_logs.append(f"NODE [{hostname}]: {free_ram} GB FREE")
                    
                    if free_ram > max_free_ram:
                        max_free_ram = free_ram
                        best_server = server
                else:
                    server_logs.append(f"NODE [{hostname}]: HTTP {response.status}")
        except Exception as e:
            server_logs.append(f"NODE [{server}]: OFFLINE/ERROR")
            continue
            
    server_logs.append(f">> SELECTED: {best_server}")
    return best_server, server_logs


# Define the prompt templates
medical_prompt_template = """
You are a medical report generator AI. Your task is to create comprehensive medical reports based on the provided text. Follow this structured format:

**Patient Details:**
[Extract if available, else omit]

**Medical History:**
- Summary:
  - Relevant past illnesses: [Summarize]
  - Chronic conditions: [List]

**Symptoms and Diagnosis:**
- Symptoms: [Summarize]
- Diagnosis: [Provide diagnosis]

**Treatment and Recommendations:**
- Treatment: [List medications/therapies]
- Recommendations: [Follow-up/Lifestyle]

**Current Status:**
- Status: [Describe condition]

Summary must be structured and readable.
Context:
"{context}"
"""

legal_prompt_template = """
You are a legal document assistant. Your task is to create a clear and concise summary of the provided legal document. Follow this structured format:

**Document Type:**
[Identify the type of document, e.g., Contract, Power of Attorney, Will]

**Parties Involved:**
- [List key parties and their roles]

**Key Provisions:**
- [Summarize the main clauses and obligations]

**Legal Implications:**
- [Explain the significant legal effects]

**Dates and Deadlines:**
- [List effective dates, expiration dates, or deadlines]

Summary must be structured and readable.
Context:
"{context}"
"""

# Define the prompt template


# Initialize embeddings globally to avoid reloading
try:
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
except Exception as e:
    logging.error(f"Error initializing embeddings: {e}")
    embeddings = None

# Auth Routes
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists')
            return redirect(url_for('signup'))
            
        new_user = User(username=username, password=generate_password_hash(password, method='scrypt'))
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    return render_template('index.html', user=current_user)

@app.route('/stream_generate', methods=['POST'])
@login_required
def stream_generate():
    text_input = request.form.get('report_text')
    uploaded_file = request.files.get('file')
    doc_type = request.form.get('doc_type', 'medical')
    api_level = request.form.get('api_level', 'basic')

    # Handle file upload if present
    if uploaded_file and uploaded_file.filename != '':
        try:
            if uploaded_file.filename.endswith('.pdf'):
                pdf_reader = PdfReader(uploaded_file)
                text_input = ""
                for page in pdf_reader.pages:
                    text_input += page.extract_text() + "\n"
            elif uploaded_file.filename.endswith('.txt'):
                text_input = uploaded_file.read().decode('utf-8')
        except Exception as e:
             return jsonify({'error': f"Error reading file: {e}"})
    
    if not text_input:
        return jsonify({'error': "No text provided"})

    def generate():
        yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] INITIALIZING SYSTEM PROTOCOLS..."}) + "\n"
        time.sleep(0.5)
        
        if not embeddings:
            yield json.dumps({'type': 'error', 'message': "Embeddings model not initialized."}) + "\n"
            return
            
        try:
            # Step 1: Document Processing
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] INGESTING DOCUMENT DATASHEET..."}) + "\n"
            documents = [Document(page_content=text_input)]
            time.sleep(0.3)
            
            # Step 2: Splitting
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] PARTITIONING DATA STREAMS (CHUNK_SIZE=1500)..."}) + "\n"
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=200)
            split_docs = text_splitter.split_documents(documents)
            time.sleep(0.3)

            # Step 3: Embedding
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] GENERATING VECTOR EMBEDDINGS (HuggingFace)..."}) + "\n"
            vectordb = Chroma.from_documents(
                documents=split_docs,
                embedding=embeddings,
                collection_name="temp_collection" # use a unique name or default
            )
            time.sleep(0.5)

            # Step 4: Model Connection
            model_name = "phi3" if api_level == 'basic' else "llama3.1:8b-instruct-q4_K_M"
            
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] PINGING NODES FOR LOAD BALANCING..."}) + "\n"
            
            selected_url, logs = get_best_server()
            
            for log in logs:
                 yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] NETWORK SCAN: {log}"}) + "\n"

            target_ip = selected_url.split('//')[1].split(':')[0]
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] OPTIMAL NODE LOCKED: {target_ip}"}) + "\n"
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] ESTABLISHING SECURE UPLINK..."}) + "\n"
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] MODEL SELECTED: {model_name}"}) + "\n"
            
            llm = Ollama(
                base_url=selected_url,
                model=model_name
            )

            template_str = medical_prompt_template if doc_type == 'medical' else legal_prompt_template
            prompt = PromptTemplate(
                template=template_str,
                input_variables=["context"]
            )
            
            qa_chain = RetrievalQA.from_chain_type(
                llm=llm,
                retriever=vectordb.as_retriever(),
                chain_type="stuff",
                chain_type_kwargs={"prompt": prompt},
                return_source_documents=False
            )

            # Step 5: Inference
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] RUNNING INFERENCE SEQUENCE..."}) + "\n"
            response = qa_chain.invoke(f"Create a full {doc_type} summary")
            
            # Cleanup
            vectordb.delete_collection()
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] CLEANING UP VECTOR REGISTRIES..."}) + "\n"
            
            # Final Result
            yield json.dumps({'type': 'result', 'content': response["result"]}) + "\n"
            yield json.dumps({'type': 'log', 'message': f"[{datetime.now().strftime('%H:%M:%S')}] TASK COMPLETED SUCCESSFULLY."}) + "\n"

        except Exception as e:
            logging.error(f"Error generating summary: {e}")
            yield json.dumps({'type': 'error', 'message': f"CRITICAL FAILURE: {str(e)}"}) + "\n"

    return Response(stream_with_context(generate()), mimetype='application/json')



if __name__ == '__main__':
    app.run(debug=True, port=5000)