# RTSP to WebRTC Player

A high-performance, low-latency streaming bridge that ingests RTSP feeds from IP cameras and broadcasts them to web browsers using WebRTC. Built with **Python**, **FastAPI**, and **aiortc**, this project eliminates the need for plugins or Flash, providing a direct and modern streaming experience.

## 🚀 Features

* **Low Latency:** Optimized FFmpeg/PyAV settings (TCP transport, no buffering, low delay flags) for real-time streaming.
* **Dynamic Streaming:** Stream *any* RTSP URL by simply passing it as a query parameter in the browser.
* **Modern Stack:**
    * **Backend:** FastAPI (Python)
    * **WebRTC Engine:** `aiortc`
    * **Media Decoding:** `av` (PyAV) / FFmpeg
* **Browser Compatible:** Works in Chrome, Firefox, Safari, and Edge without external plugins.
* **Stability:** Includes automatic reconnection logic and error handling for corrupted frames or network glitches.

## 🛠️ Tech Stack

* **Python 3.9+**
* **FastAPI** (Web Framework)
* **Uvicorn** (ASGI Server)
* **aiortc** (WebRTC implementation)
* **av** (FFmpeg bindings for Python)

## 📦 Installation

1.  **Clone the repository:**
    ```bash
    git clone [https://github.com/Berlin2003/rtsptowebrtc_player.git](https://github.com/Berlin2003/rtsptowebrtc_player.git)
    cd rtsptowebrtc_player
    ```

2.  **Create a virtual environment (Recommended):**
    ```bash
    python -m venv venv
    # Windows
    venv\Scripts\activate
    # Mac/Linux
    source venv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

## 🚦 Usage

1.  **Navigate to the source directory:**
    To ensure the application finds the static files correctly, navigate into the `webrtc` folder:
    ```bash
    cd webrtc
    ```

2.  **Start the server:**
    Run the application using Uvicorn:
    ```bash
    uvicorn server:app --host 0.0.0.0 --port 8000
    ```

3.  **View the stream:**
    Open your web browser and navigate to the following URL. **Replace the RTSP link with your actual camera URL.**

    ```
    http://localhost:8000/vms/getstream/?url=rtsp://admin:admin@<CAMERA_IP>:<PORT>/<STREAM_PATH>
    ```


## ⚙️ Configuration

You can tune the streaming performance by modifying the `FFMPEG_OPTIONS` dictionary in `server.py`:

```python
FFMPEG_OPTIONS = {
    "rtsp_transport": "tcp",      # Use TCP for reliability
    "fflags": "nobuffer",         # Reduce latency
    "flags": "low_delay",         # Reduce latency
    "threads": "1",               # Increase stability for some streams
    # ...
}
