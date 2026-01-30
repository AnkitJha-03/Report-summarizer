# Windows Server Setup Guide for Load Balancing

To enable the MediLex AI application to choose the best server based on available RAM, you need to run a small monitoring script on **BOTH** of your Windows laptops hosting Ollama.

## 1. Prerequisites

On **each** Windows laptop that is acting as a server:
1.  **Install Python**: Ensure Python is installed and added to PATH.
2.  **Install Dependencies**: Open PowerShell or Command Prompt and run:
    ```powershell
    pip install flask psutil flask-cors
    ```

## 2. The Monitoring Script

Create a new file named `ollama_stats_server.py` on your Desktop (or any folder) and paste the following code:

```python
import psutil
from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)
# Enable CORS to allow the main Linux app to query this server
CORS(app)

@app.route('/stats', methods=['GET'])
def get_stats():
    # Get memory details
    memory = psutil.virtual_memory()
    
    # Convert bytes to Gigabytes (GB)
    free_ram_gb = memory.available / (1024 ** 3)
    total_ram_gb = memory.total / (1024 ** 3)
    
    return jsonify({
        'free_ram_gb': round(free_ram_gb, 2),
        'total_ram_gb': round(total_ram_gb, 2),
        'percent_used': memory.percent
    })

if __name__ == '__main__':
    # Run on all interfaces (0.0.0.0) at port 5001
    print("Starting RAM Monitor on Port 5001...")
    print("Ensure Windows Firewall allows inbound traffic on TCP 5001")
    app.run(host='0.0.0.0', port=5001)
```

## 3. How to Run

1.  Open **PowerShell** or **Command Prompt** as Administrator (to ensure network access).
2.  Navigate to the folder where you saved the file.
3.  Run the script:
    ```powershell
    python ollama_stats_server.py
    ```
4.  You should see: `Running on http://0.0.0.0:5001`.
5.  **Keep this window open**. The script must be running for the Load Balancer to see this server.

## 4. Firewall Setting (Important)

If the main Linux app cannot see the Windows server, it is likely the Windows Firewall.
To allow port 5001:
1.  Open **Windows Defender Firewall with Advanced Security**.
2.  Click **Inbound Rules** -> **New Rule**.
3.  Select **Port** -> **TCP** -> Specific local ports: `5001`.
4.  **Allow the connection**.
5.  Name it "Ollama Stats Server" and finish.

## 5. Verify

From your Linux machine (where the main app runs), try to ping the stats endpoint in your browser or terminal:
```bash
curl http://<WINDOWS_IP>:5001/stats
```
If you get a JSON response like `{"free_ram_gb": 12.5, ...}`, it is working!
