import socketio
import base64
import time

# Create a Socket.IO client
sio = socketio.Client()

@sio.on('connect')
def on_connect():
    print('[TEST] Connected to server')

@sio.on('analysis_result')
def on_analysis_result(data):
    print(f"[TEST] analysis_result received!")
    print(f"   - Defect percent: {data['defect_percent']}")
    print(f"   - Defect type: {data['defect_type']}")
    print(f"   - Impact level: {data['impact_level']}")
    print(f"   - Category: {data['category']}")
    exit(0)

@sio.on('analysis_error')
def on_analysis_error(data):
    print(f"[TEST] ERROR: {data['error']}")
    exit(1)

@sio.on('disconnect')
def on_disconnect():
    print('[TEST] Disconnected from server')

try:
    print('[TEST] Connecting to server...')
    sio.connect('http://localhost:5000')
    print('[TEST] Connected! Waiting for response...')
    
    # Try to load an image
    try:
        with open('download.jpg', 'rb') as f:
            img_data = base64.b64encode(f.read()).decode('utf-8')
        print(f'[TEST] Loaded image: {len(img_data)} bytes')
        full_data = f'data:image/jpeg;base64,{img_data}'
        print(f'[TEST] Emitting analyze_image with data URL...')
        sio.emit('analyze_image', {'image': full_data, 'category': 'metal_nut'})
    except FileNotFoundError:
        print('[TEST] download.jpg not found')
        exit(1)
    
    # Wait for response
    time.sleep(15)
    print('[TEST] Timeout - no response from server')
    exit(1)

except Exception as e:
    print(f'[TEST] Error: {e}')
    import traceback
    traceback.print_exc()
    exit(1)
