import pickle
import numpy as np
from insightface.app import FaceAnalysis

class AttendancePipeline:
    def __init__(self, embeddings_path):
        print("⚙️ Initializing FaceAnalysis...")

        try:
            # Try GPU first - Targeted for RTX 2050
            self.app = FaceAnalysis(
                name='buffalo_l',
                root='../models/pretrained',
                providers=['CUDAExecutionProvider', 'CPUExecutionProvider']
            )
            self.app.prepare(ctx_id=0)
            print("✅ GPU MODE ACTIVE")

        except Exception as e:
            print("❌ GPU FAILED → Switching to CPU")
            print("Error:", e)

            # Fallback to CPU
            self.app = FaceAnalysis(
                name='buffalo_l',
                root='../models/pretrained',
                providers=['CPUExecutionProvider']
            )
            self.app.prepare(ctx_id=-1)
            print("✅ CPU MODE ACTIVE")

        # Load known face embeddings
        with open(embeddings_path, 'rb') as f:
            self.embeddings = pickle.load(f)

    def process_frame(self, frame):
        faces = self.app.get(frame)

        results = []
        for face in faces:
            box = face.bbox.astype(int)
            embedding = face.normed_embedding

            best_match = "UNKNOWN"
            best_score = 0

            # Cosine similarity matching
            for student_id, stored_emb in self.embeddings.items():
                score = np.dot(embedding, stored_emb)

                if score > best_score and score > 0.45: # Threshold adjusted slightly
                    best_score = score
                    best_match = student_id

            results.append({
                "box": box,
                "id": best_match,
                "confidence": float(best_score)
            })

        return results, frame