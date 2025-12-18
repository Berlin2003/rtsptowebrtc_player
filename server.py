import asyncio
import logging
import functools
import os
from typing import Set

# ============================================================================ #
#   ____            _ _                                                        #
#  |  _ \          | (_)                                                       #
#  | |_) | ___ _ __| |_ _ __                                                   #
#  |  _ < / _ \ '__| | | '_ \                                                  #
#  | |_) |  __/ |  | | | | | |                                                 #
#  |____/ \___|_|  |_|_|_| |_|                                                 #
#                                                                              #
#        Author : Berlin                                                       #
# ============================================================================ #


from fastapi import FastAPI, HTTPException, APIRouter # **MODIFIED: Import APIRouter**
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# aiortc/av imports
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import container, VideoFrame

# Set up basic logging
logging.basicConfig(level=logging.INFO)

# --- Configuration ---
pcs: Set[RTCPeerConnection] = set()
# --- End Configuration ---

# Revised FFmpeg options for low latency and stability
FFMPEG_OPTIONS = {
    "rtsp_transport": "tcp",
    "fflags": "nobuffer",
    "flags": "low_delay",
    "probesize": "32",
    "analyzeduration": "1",
    
    # --- ADDITIONS FOR STABILITY AND PACKET ERRORS ---
    # "reorder_queue_size": "0", # Disable packet reordering for lowest latency
    "timeout": "5000000",      # 5-second network I/O timeout (in microseconds)
    "stimeout": "5000000",     # 5-second stream read timeout (in microseconds)
    "threads": "1",            # Force single-threaded decoding for stability
    # ------------------------------------------------
}

class CameraTrack(VideoStreamTrack):
    """
    A VideoStreamTrack that reads frames from a network camera 
    using FFmpeg/av with low-latency settings.
    """
    kind = "video"

    def __init__(self, url: str): # URL is now passed dynamically
        super().__init__()
        self.url = url
        self._av_container = None
        self._av_stream = None
        self._loop = asyncio.get_event_loop()
        logging.info(f"Initialized CameraTrack for URL: {self.url}")

    async def _init_container(self):
        try:
            # Use functools.partial to correctly pass keyword arguments to container.open()
            self._av_container = await self._loop.run_in_executor(
                None, 
                functools.partial(container.open, self.url, options=FFMPEG_OPTIONS)
            )
            
            # Select the first video stream
            self._av_stream = self._av_container.streams.video[0]
            logging.info("AV Container opened successfully with revised flags.")
        except Exception as e:
            logging.error(f"Failed to open AV container for {self.url}: {e}")
            self._av_container = None
            raise

    async def recv(self):
        if self._av_container is None:
            try:
                await self._init_container()
            except:
                # If initialization fails, return an empty frame or wait
                await asyncio.sleep(1)
                return VideoFrame(width=640, height=360, format="rgb24")


        # Read the next packet and decode to frame in a thread executor
        while True:
            try:
                # Demux the next packet from the stream (blocking operation)
                packet = await self._loop.run_in_executor(
                    None, next, self._av_container.demux(self._av_stream)
                )

                # Decode the frame(s) from the packet
                for frame in packet.decode():
                    # Reformat to RGB24 and resize to standard WebRTC resolution
                    if frame.format.name != 'rgb24' or frame.width != 640 or frame.height != 360:
                        frame = frame.reformat(width=640, height=360, format='rgb24')
                    
                    # Set PTS/time_base using aiortc's clock for timing
                    pts, time_base = await self.next_timestamp()
                    frame.pts = pts
                    frame.time_base = time_base
                    
                    return frame
                        
            except StopIteration:
                logging.warning("End of stream detected. Trying to re-open.")
                await self.close()
                await asyncio.sleep(1)
                # Attempt to re-initialize
                try:
                    await self._init_container()
                except:
                    continue # Try again later
                continue
            except Exception as e:
                # Handle decoding errors
                
                error_msg = str(e)
                if "End of file" in error_msg or "avcodec_send_packet" in error_msg:
                    await asyncio.sleep(0.01)
                    continue
                
                logging.error(f"Error reading packet/frame: {e}")
                await asyncio.sleep(0.01)
                continue

    async def close(self):
        if self._av_container:
            await self._loop.run_in_executor(None, self._av_container.close)
            self._av_container = None
            self._av_stream = None
            logging.info("AV Container closed.")
        await super().close()


# Pydantic model for the offer request body
class Offer(BaseModel):
    sdp: str
    type: str
    stream_url: str # Dynamic URL from client

# **MODIFIED: Define an API Router for the core logic**
api_router = APIRouter()

# **MODIFIED: Initialize the main FastAPI app (now called 'app')**
app = FastAPI()

# Mount the static directory on the main app
# *** CORRECTED LINE HERE ***
app.mount("/static", StaticFiles(directory="static"), name="static") 


# **MODIFIED: Use the api_router decorator for the index route**
@api_router.get("/", response_class=HTMLResponse)
async def index():
    """Serves the index.html file. The client must provide the stream URL 
    as a query parameter, e.g., /vms/getstream/?url=http://admin:admin@..."""
    
    # Updated path to reflect the 'static' directory change
    html_path = "static/index.html" 
    if not os.path.exists(html_path):
        # Fallback for systems where 'static' might be inside a 'webrtc' folder
        # You may need to uncomment and test this if the first fix fails:
        # html_path = "webrtc/static/index.html" 
        if not os.path.exists(html_path):
            raise HTTPException(status_code=404, detail=f"Static file not found at {html_path}")
    
    with open(html_path, "r") as f:
        return HTMLResponse(content=f.read())


# **MODIFIED: Use the api_router decorator for the offer route**
@api_router.post("/offer", response_class=JSONResponse)
async def offer(offer_data: Offer):
    """Handle the WebRTC offer/answer signaling."""
    
    stream_url = offer_data.stream_url
    logging.info(f"Received offer for stream: {stream_url}")

    pc = RTCPeerConnection()
    pcs.add(pc)

    # Clean up peer connection on close
    @pc.on("iceconnectionstatechange")
    async def on_iceconnectionstatechange():
        if pc.iceConnectionState in ("failed", "closed", "disconnected"):
            await pc.close()
            pcs.discard(pc)
            logging.info(f"Peer connection closed ({pc.iceConnectionState}).")

    pc.addTransceiver("video", direction="sendonly")
    
    # Use the dynamic URL
    try:
        pc.addTrack(CameraTrack(stream_url))
    except Exception as e:
        logging.error(f"Failed to add CameraTrack: {e}")
        await pc.close()
        pcs.discard(pc)
        raise HTTPException(status_code=500, detail="Failed to initialize camera track.")


    await pc.setRemoteDescription(
        RTCSessionDescription(offer_data.sdp, offer_data.type)
    )

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return JSONResponse({
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type
    })

# **MODIFIED: Include the router with the desired prefix**
app.include_router(api_router, prefix="/vms/getstream")


# Application shutdown event to close all connections
# **MODIFIED: on_event is now on the main 'app' instance**
@app.on_event("shutdown")
async def on_shutdown():
    """Close all active peer connections when the application shuts down."""
    if pcs:
        logging.info("Closing all peer connections on shutdown.")
        # Ensure we wait for all connection closures
        await asyncio.gather(*[pc.close() for pc in pcs])
        pcs.clear()