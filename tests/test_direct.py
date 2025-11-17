"""Direct test of the predictor without socket."""
import sys
import base64
import io
from PIL import Image
from defect_predictor.predictor import RealTimeDefectPredictor

def test_analyze():
    print('[test] Creating predictor...')
    predictor = RealTimeDefectPredictor()
    
    print('[test] Creating test image...')
    img = Image.new('RGB', (256, 256), (255, 255, 255))
    
    print('[test] Converting to numpy array...')
    import numpy as np
    import cv2
    frame = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    
    print('[test] Analyzing image...')
    result_frame, defect_percent, defect_type, impact_level = predictor.analyze_industrial_image(
        frame, 'metal_nut'
    )
    
    print(f'[test] ✅ Analysis complete:')
    print(f'  defect_percent: {defect_percent}')
    print(f'  defect_type: {defect_type}')
    print(f'  impact_level: {impact_level}')
    
    assert defect_percent >= 0 and defect_percent <= 100, f'Invalid defect_percent: {defect_percent}'
    assert impact_level in ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'], f'Invalid impact_level: {impact_level}'
    
    print('[test] ✅ All tests passed!')
    return True

if __name__ == '__main__':
    try:
        test_analyze()
        sys.exit(0)
    except Exception as e:
        print(f'[test] ❌ Error: {e}')
        import traceback
        traceback.print_exc()
        sys.exit(1)
