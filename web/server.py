import base64
import threading
import time
import io
import cv2
import numpy as np
from PIL import Image
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit

from defect_predictor.predictor import RealTimeDefectPredictor, MVTEC_CATEGORIES


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    return app


app = create_app()
print('[server] Flask app created')
socketio = SocketIO(app, async_mode='threading', cors_allowed_origins='*', ping_timeout=60, ping_interval=25)
print('[server] SocketIO initialized with threading')

# single global predictor instance (lazy-loaded on first use)
predictor = RealTimeDefectPredictor()
print('[server] Predictor object created (model will load on first analysis)')


@app.route('/')
def index():
    return render_template('index.html', categories=MVTEC_CATEGORIES)


@app.route('/test')
def test():
    return render_template('test.html')


@app.route('/set_category', methods=['POST'])
def set_category():
    data = request.json
    category = data.get('category', 'metal_nut')
    if category in MVTEC_CATEGORIES:
        predictor.current_category = category
        return jsonify({'status': 'success', 'category': category})
    return jsonify({'status': 'error', 'message': 'Invalid category'})


@socketio.on('set_category')
def handle_set_category(data):
    try:
        category = data.get('category')
        if category in MVTEC_CATEGORIES:
            predictor.current_category = category
            emit('category_changed', {'status': 'ok', 'category': category})
        else:
            emit('category_changed', {'status': 'error', 'message': 'Invalid category'})
    except Exception as e:
        emit('category_changed', {'status': 'error', 'message': str(e)})


def generate_webcam_frames():
    print('[webcam] Frame generation thread started')
    frame_count = 0
    while predictor.camera_active:
        if predictor.cap is None:
            print('[webcam] Camera not ready, waiting...')
            time.sleep(0.5)
            continue
        success, frame = predictor.cap.read()
        if not success:
            print('[webcam] Failed to read frame, stopping')
            break
        try:
            analyzed_frame, defect_percent, defect_type, impact_level = predictor.analyze_industrial_image(
                frame, predictor.current_category
            )
            # For live feed, show clean frame with just stats (no red circles/heatmap)
            display_frame = frame.copy()
            color = (0, 0, 255) if defect_percent > 15 else (0, 255, 0)
            cv2.putText(display_frame, f'Live: {predictor.current_category}',
                       (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 3)
            cv2.putText(display_frame, f'Defect: {defect_percent}%',
                       (10, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 3)
            cv2.putText(display_frame, f'Type: {defect_type}',
                       (10, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            cv2.putText(display_frame, f'Impact: {impact_level}',
                       (10, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 3)
            _, buffer = cv2.imencode('.jpg', display_frame)
            frame_b64 = base64.b64encode(buffer).decode('utf-8')
            socketio.emit('video_frame', {
                'image': frame_b64,
                'defect_percent': defect_percent,
                'defect_type': defect_type,
                'impact_level': impact_level,
                'category': predictor.current_category
            })
            frame_count += 1
            if frame_count % 10 == 0:
                print(f'[webcam] {frame_count} frames sent')
            time.sleep(0.2)
        except Exception as e:
            print(f"[webcam] Analysis error: {e}")
            import traceback
            traceback.print_exc()
            continue
    print('[webcam] Frame generation thread ended')


@socketio.on('start_webcam')
def handle_start_webcam():
    print('[socket] start_webcam event received')
    try:
        print('[socket] Attempting to start camera...')
        predictor.start_camera()
        print('[socket] Camera started, cap =', predictor.cap)
        if predictor.cap is None or not predictor.cap.isOpened():
            print('[socket] ERROR: Camera failed to open!')
            emit('detection_status', {'status': 'ERROR: Camera not available'})
            return
        print('[socket] Creating frame generation thread...')
        thread = threading.Thread(target=generate_webcam_frames, daemon=True)
        thread.start()
        print('[socket] Thread started successfully')
        emit('detection_status', {'status': 'Real-time analysis active'})
    except Exception as e:
        print(f'[socket] ERROR in start_webcam: {e}')
        import traceback
        traceback.print_exc()
        emit('detection_status', {'status': f'ERROR: {str(e)}'})


@socketio.on('stop_detection')
def handle_stop_detection():
    print('[socket] stop_detection event received')
    predictor.stop_camera()
    emit('detection_status', {'status': 'Analysis stopped'})


@socketio.on('analyze_image')
def handle_analyze_image(data):
    try:
        print('[socket] analyze_image event received')
        print(f'[socket] data keys: {data.keys()}')
        image_data = base64.b64decode(data['image'].split(',')[1])
        print(f'[socket] decoded image size: {len(image_data)} bytes')
        image = Image.open(io.BytesIO(image_data))
        print(f'[socket] image size: {image.size}')
        frame = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        category = data.get('category', predictor.current_category)
        print(f'[socket] analyzing with category: {category}')
        analyzed_frame, defect_percent, defect_type, impact_level = predictor.analyze_industrial_image(
            frame, category
        )
        print(f'[socket] analysis complete: {defect_percent}% {defect_type} {impact_level}')
        color = (0, 0, 255) if defect_percent > 15 else (0, 255, 0)
        cv2.putText(analyzed_frame, f'RESULT: {impact_level} IMPACT',
                   (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)
        cv2.putText(analyzed_frame, f'Defect: {defect_percent}% | {defect_type}',
                   (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        cv2.putText(analyzed_frame, f'Category: {category}',
                   (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        _, buffer = cv2.imencode('.jpg', analyzed_frame)
        result_b64 = base64.b64encode(buffer).decode('utf-8')
        print(f'[socket] encoded result, size: {len(result_b64)} bytes')
        print(f'[socket] emitting analysis_result...')
        emit('analysis_result', {
            'image': result_b64,
            'defect_percent': defect_percent,
            'defect_type': defect_type,
            'impact_level': impact_level,
            'category': category
        })
        print(f'[socket] analysis_result emitted successfully')
    except Exception as e:
        print(f"[socket] Image analysis error: {e}")
        import traceback
        traceback.print_exc()
        emit('analysis_error', {'error': str(e)})
