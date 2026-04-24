# Emotiv Cortex Bridge

A simple Python script to bridge data from the Emotiv Cortex API to a local WebSocket server. This allows you to rebroadcast EEG, Performance Metrics, and other data streams to multiple local clients without each client needing to handle the Cortex handshake.

## 🚀 Quick Start

### 1. Prerequisites

- **Python 3.7+**: [Download here](https://www.python.org/downloads/)
- **Emotiv Launcher**: Must be installed and running.
- **Emotiv Headset**: Must be turned on, paired, and fitted correctly.
- **Cortex Credentials**: You need a `client_id` and `client_secret`. You can get these from the [Emotiv Console](https://console.emotiv.com/).

### 2. Setup

1. Clone or download this folder.
2. Open a terminal in this folder and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### 3. Run

Run the script using your credentials:

```bash
python cortex_bridge.py --client_id "YOUR_ID" --client_secret "YOUR_SECRET" --subscriptions met eeg
```

## 🛠️ How it works

1. **Handshake**: The script connects to the local Cortex service and performs the authorization sequence.
2. **Headset Connection**: It automatically waits for the headset scanning to finish and connects to the first available device.
3. **Local Server**: It starts a local WebSocket server on `ws://localhost:8080`.
4. **Bridge**: Every piece of data received from the Emotiv headset is immediately sent to all local clients connected to the bridge.

## ⚙️ Configuration

You can customize the execution with the following flags:

- `--client_id`: (Required) Your Emotiv Client ID.
- `--client_secret`: (Required) Your Emotiv Client Secret.
- `--subscriptions`: List of streams (e.g., `met`, `eeg`, `dev`, `fac`, `mot`, `pow`). Default is `eeg met dev`.
- `--port`: The local port for the bridge server. Default is `8080`.

## 📡 Connecting a Client (TouchDesigner, etc.)

To receive data from the bridge, connect any WebSocket client to:
`ws://localhost:8080`

### 🎨 TouchDesigner Integration
1. Add a **WebSocket DAT**.
2. Set the **Network Address** to `localhost`.
3. Set the **Port** to `8080`.
4. Ensure the **Active** toggle is ON.
5. You will see the JSON data from Cortex appearing in the DAT. You can then use a **JSON DAT** or a **Script DAT** to parse the metrics (like `met` or `eeg`) and drive your visuals.

The data format is exactly as defined in the [Emotiv Cortex API Documentation](https://emotiv.gitbook.io/cortex-api/).
