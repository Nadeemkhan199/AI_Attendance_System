import cv2
import numpy as np
import pickle
import os
from insightface.app import FaceAnalysis

# Path to your embeddings file
EMBEDDINGS_PATH = os.path.join(os.path.dirname(__file__), "../../embeddings/embeddings.pkl")

# Initialize InsightFace model once to save time
app = FaceAnalysis(name='buffalo_l')
app.prepare(ctx_id=0, det_size=(640, 640)) # ctx_id=0 uses GPU

def process_and_save_embeddings(student_id, uploaded_files):
    """Processes multiple images, extracts faces, and saves the average embedding."""
    embeddings_list = []
    
    for file in uploaded_files:
        # Convert Streamlit uploaded file to OpenCV Image
        file_bytes = np.asarray(bytearray(file.read()), dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        
        # Detect faces in the image
        faces = app.get(img)
        
        if len(faces) == 0:
            return False, f"No face detected in one of the images ({file.name}). Please ensure the face is clear."
        elif len(faces) > 1:
            return False, f"Multiple faces detected in ({file.name}). Please upload solo photos only."
            
        # Get the embedding of the single detected face
        embeddings_list.append(faces[0].normed_embedding)
    
    if not embeddings_list:
        return False, "Failed to extract embeddings."

    # Average the embeddings for higher accuracy
    final_embedding = np.mean(embeddings_list, axis=0)
    # Normalize the final embedding
    final_embedding = final_embedding / np.linalg.norm(final_embedding)

    # Load existing embeddings (or create new dictionary)
    if os.path.exists(EMBEDDINGS_PATH):
        with open(EMBEDDINGS_PATH, 'rb') as f:
            known_embeddings = pickle.load(f)
    else:
        known_embeddings = {}

    # Save the new embedding under the student's ID
    known_embeddings[student_id] = final_embedding

    # Ensure the directory exists, then save
    os.makedirs(os.path.dirname(EMBEDDINGS_PATH), exist_ok=True)
    with open(EMBEDDINGS_PATH, 'wb') as f:
        pickle.dump(known_embeddings, f)

    return True, f"Successfully saved facial data for {student_id}."