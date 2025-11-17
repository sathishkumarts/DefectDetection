import random
import io
import base64
import time
import numpy as np
import cv2
from PIL import Image

import torch
import torch.nn as nn
import torchvision.transforms as transforms

# Exported categories
MVTEC_CATEGORIES = [
    'bottle', 'cable', 'capsule', 'carpet', 'grid',
    'hazelnut', 'leather', 'metal_nut', 'pill', 'screw',
    'tile', 'toothbrush', 'transistor', 'wood'
]


class RealTimeDefectPredictor:
    """Contains image processing and (simple) model scaffolding for defect detection.

    This class is intentionally self-contained and does not depend on Flask/socket
    so it can be used from any runner or test harness.
    """
    def __init__(self):
        self.current_category = 'metal_nut'
        self.model = None  # Lazy load on first use
        self.transform = transforms.Compose([
            transforms.Resize((256, 256)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                 std=[0.229, 0.224, 0.225])
        ])
        self.camera_active = False
        self.cap = None

    def create_model(self):
        class DefectCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 64, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(128, 256, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                )
                self.classifier = nn.Sequential(
                    nn.AdaptiveAvgPool2d((4, 4)),
                    nn.Flatten(),
                    nn.Linear(256 * 4 * 4, 512),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(512, 2)
                )

            def forward(self, x):
                x = self.features(x)
                x = self.classifier(x)
                return x

        return DefectCNN()

    def analyze_industrial_image(self, image, category):
        """Top-level analyze: returns (visual_result_bgr, defect_percent, defect_type, impact_level)
        - `image` must be a BGR numpy array (as returned by OpenCV)
        """
        original_image = image.copy()
        defect_mask, defect_percent, defect_type, impact_level = self.detect_industrial_defects(
            image, category
        )
        heatmap = self.create_detailed_heatmap(original_image, defect_mask, defect_percent)
        return heatmap, defect_percent, defect_type, impact_level

    def detect_industrial_defects(self, image, category):
        # Lazy-load model on first use
        if self.model is None:
            print('[predictor] Initializing model on first use...')
            self.model = self.create_model()
        h, w = image.shape[:2]
        defect_mask = np.zeros((h, w), dtype=np.uint8)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)

        edges = cv2.Canny(gray, 50, 150)
        edge_defects = np.sum(edges > 0)

        color_std = np.std(lab, axis=2)
        color_defects = np.sum(color_std > 30)

        texture = cv2.Laplacian(gray, cv2.CV_64F).var()
        texture_defects = 1 if texture < 100 else 0

        params = cv2.SimpleBlobDetector_Params()
        params.filterByArea = True
        params.minArea = 20
        params.maxArea = 5000
        detector = cv2.SimpleBlobDetector_create(params)
        keypoints = detector.detect(gray)
        blob_defects = len(keypoints)

        total_defect_evidence = (edge_defects * 0.4 +
                                 color_defects * 0.3 +
                                 texture_defects * 1000 +
                                 blob_defects * 500)

        max_possible = (h * w) * 0.4 + (h * w) * 0.3 + 1000 + 5000
        raw_defect_percent = (total_defect_evidence / max_possible) * 100

        category_multipliers = {
            'bottle': 1.2, 'cable': 0.8, 'capsule': 1.1, 'metal_nut': 1.3,
            'pill': 1.0, 'screw': 1.4, 'tile': 1.1, 'transistor': 0.9
        }
        multiplier = category_multipliers.get(category, 1.0)
        defect_percent = min(100, raw_defect_percent * multiplier)

        if edge_defects > 1000:
            for i in range(int(edge_defects / 500)):
                x1, y1 = random.randint(0, w-1), random.randint(0, h-1)
                x2, y2 = x1 + random.randint(50, 200), y1 + random.randint(50, 200)
                if x2 < w and y2 < h:
                    cv2.line(defect_mask, (x1, y1), (x2, y2), 255, random.randint(3, 8))

        if blob_defects > 0:
            for kp in keypoints[:min(10, len(keypoints))]:
                x, y = int(kp.pt[0]), int(kp.pt[1])
                size = int(kp.size * 2)
                cv2.circle(defect_mask, (x, y), size, 255, -1)

        if color_defects > 5000:
            for i in range(3):
                x, y = random.randint(w//4, w*3//4), random.randint(h//4, h*3//4)
                cv2.ellipse(defect_mask, (x, y),
                            (random.randint(30, 100), random.randint(30, 100)),
                            0, 0, 360, 255, -1)

        defect_type = self.classify_defect_type(edge_defects, color_defects, blob_defects, category)
        impact_level = self.calculate_impact_level(defect_percent, defect_type)

        return defect_mask, round(defect_percent, 2), defect_type, impact_level

    def classify_defect_type(self, edge_defects, color_defects, blob_defects, category):
        if edge_defects > color_defects and edge_defects > blob_defects * 100:
            return "Crack/Scratch"
        elif color_defects > edge_defects and color_defects > blob_defects * 100:
            return "Discoloration/Stain"
        elif blob_defects > 5:
            return "Spot/Hole"
        else:
            return "Surface Defect"

    def calculate_impact_level(self, defect_percent, defect_type):
        if defect_percent < 5:
            return "LOW"
        elif defect_percent < 15:
            return "MEDIUM"
        elif defect_percent < 30:
            return "HIGH"
        else:
            return "CRITICAL"

    def create_detailed_heatmap(self, image, defect_mask, defect_percent):
        heatmap = np.zeros_like(image)
        if np.any(defect_mask):
            dist_transform = cv2.distanceTransform(255 - defect_mask, cv2.DIST_L2, 5)
            dist_transform = cv2.normalize(dist_transform, None, 0, 1.0, cv2.NORM_MINMAX)
            high_impact = (dist_transform < 0.3) & (defect_mask > 0)
            medium_impact = (dist_transform >= 0.3) & (dist_transform < 0.6) & (defect_mask > 0)
            low_impact = (dist_transform >= 0.6) & (defect_mask > 0)
            heatmap[high_impact] = [0, 0, 255]
            heatmap[medium_impact] = [0, 165, 255]
            heatmap[low_impact] = [0, 255, 255]
        else:
            heatmap[:] = [0, 255, 0]
        alpha = 0.4
        result = cv2.addWeighted(image, 1 - alpha, heatmap, alpha, 0)
        return result

    def start_camera(self):
        print('[predictor] Attempting to open camera device 0...')
        self.cap = cv2.VideoCapture(0)
        print(f'[predictor] VideoCapture created: {self.cap}')
        if not self.cap.isOpened():
            print('[predictor] ERROR: Failed to open camera!')
            self.cap = None
            return False
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.camera_active = True
        print('[predictor] Camera opened successfully')
        return True

    def stop_camera(self):
        print('[predictor] Stopping camera...')
        self.camera_active = False
        if self.cap:
            self.cap.release()
            self.cap = None
        print('[predictor] Camera stopped')
