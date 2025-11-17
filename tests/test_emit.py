import socketio
import base64
from PIL import Image
import io
import time
import sys

sio = socketio.Client()
result_received = False

@sio.event
def connect():
    print('[test] connected to server')

@sio.event
def disconnect():
    print('[test] disconnected from server')

@sio.on('analysis_result')
def on_result(data):
    global result_received
    print('[test] ✅ analysis_result received:')
    print('  defect_percent:', data.get('defect_percent'))
    print('  defect_type:', data.get('defect_type'))
    print('  impact_level:', data.get('impact_level'))
    result_received = True
    sio.disconnect()

@sio.on('analysis_error')
def on_error(data):
    print('[test] ❌ analysis_error:', data)
    sio.disconnect()

if __name__ == '__main__':
    try:
        print('[test] Connecting to http://127.0.0.1:5000...')
        sio.connect('http://127.0.0.1:5000', transports=['polling'])
        print('[test] Connected. Emitting analyze_image...')
        
        # create a small white test image
        img = Image.new('RGB', (200, 200), (255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
        data_url = 'data:image/jpeg;base64,' + b64
        
        sio.emit('analyze_image', {'image': data_url, 'category': 'metal_nut'})
        print('[test] Waiting for response (max 10 seconds)...')
        
        # wait for response
        for i in range(10):
            time.sleep(1)
            if result_received:
                print('[test] ✅ Test passed!')
                sys.exit(0)
        
        print('[test] ❌ Timeout: no response received')
        sys.exit(1)
    except Exception as e:
        print(f'[test] ❌ Error: {e}')
        sys.exit(1)
