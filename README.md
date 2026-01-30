# MediLex AI - Intelligent Document Analysis

**MediLex AI** is a state-of-the-art, secure, and futuristic platform for summarizing Medical and Legal documents. Built with privacy in mind, it leverages locally running Large Language Models (LLMs) via **Ollama**, ensuring no sensitive data leaves your infrastructure.

![MediLex AI](https://via.placeholder.com/800x400.png?text=MediLex+AI+-+Futuristic+Dashboard)

## 🚀 Key Features

- **🛡️ Secure & Local**: Uses local LLMs (Phi-3, Llama 3.1) via Ollama. No cloud dependencies.
- **⚡ Advanced Load Balancing**: Automatically routes requests to the server with the most available RAM using a custom monitoring agent.
- **🎨 Futuristic UI**: A "Pitch Black" Cyber-aesthetic theme with neon glow effects, animations, and real-time terminal logs.
- **📄 Multi-Format Support**: Ingests PDF reports and raw text streams.
- **🤖 Dynamic Inference**: Switch between Basic (Phi-3) and Advanced (Llama 3.1 Instruct) models on the fly.
- **📝 Rich Summaries**: Generates beautifully formatted Markdown summaries with key insights highlighted.

---

## 🛠️ Prerequisites

1.  **Python 3.8+** installed on the main application server.
2.  **Ollama** installed on your inference nodes (can be the same machine or separate servers).
    - [Download Ollama](https://ollama.com/download)
    - Pull the required models on **ALL** nodes:
      ```bash
      ollama pull phi3
      ollama pull llama3.1:8b-instruct-q4_K_M
      ```

---

## 📥 Installation

### 1. Clone the Repository
```bash
git clone <repository-url>
cd Medical-Report-Summarization
```

### 2. Set Up Virtual Environment
```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

---

## ⚙️ Configuration

Create a `.env` file in the root directory.

### Basic Config (Single Node)
If you are running Ollama on the same machine:
```env
SECRET_KEY=your-super-secure-key
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

### Advanced Load Balancing Config (Multi-Node)
To use the **RAM-based Load Balancer**, you need to define your worker nodes.

1.  **Update `.env`**:
    ```env
    SECRET_KEY=your-super-secure-key
    # Define up to 2 worker nodes
    OLLAMA_BASE_URL1=http://192.168.1.10:11434
    OLLAMA_BASE_URL2=http://192.168.1.11:11434
    ```

2.  **Set Up Worker Nodes**:
    You MUST run the monitoring script on **each** computer that hosts Ollama.
    
    a. Create a file `ollama_stats_server.py` on the worker machine (see `server_setup_guide.md`).
    b. Install dependencies: `pip install flask psutil flask-cors`.
    c. Run it:
       ```bash
       python ollama_stats_server.py
       ```
    d. This opens port `5001` to report RAM usage to the main app.

---

## 🚀 Running the Application

Once your configuration is set and (optionally) your worker stats servers are running:

1.  **Start the Main App**:
    ```bash
    python app.py
    ```

2.  **Access the Dashboard**:
    Open your browser -> `http://127.0.0.1:5000`

3.  **Monitor the Terminal**:
    The web interface features a real-time terminal log. When you generate a summary, you will see:
    - **Pinging Nodes...**
    - **Scanning Network...** (Showing Free RAM per node)
    - **Optimal Node Locked:** (The server selected for inference)
