import cv2
from src.recognition.pipeline import AttendancePipeline

# 1. Initialize the pipeline
print("Initializing pipeline...")
pipeline = AttendancePipeline(embeddings_path="embeddings/embeddings.pkl")

# 2. Pick a random test image from the dataset (e.g., subject 5, image 3)
test_image_path = "data/students_original/s5/3.pgm"
print(f"\nTesting with image: {test_image_path}")
print("We expect the system to identify this as 's5'.")

# 3. Read the image and process it
frame = cv2.imread(test_image_path, cv2.IMREAD_COLOR)

if frame is None:
    print("Error: Could not read the test image.")
else:
    results, processed_frame = pipeline.process_frame(frame)
    
    if not results:
        print("No faces detected in the test image.")
    else:
        for res in results:
            print("\n--- MATCH RESULT ---")
            print(f"Predicted ID: {res['id']}")
            print(f"Confidence:   {res['confidence']:.2%}")
            
            if res['id'] == "s5":
                print("🎉 IT WORKS! The system correctly identified the student!")
            else:
                print("❌ Mismatch. Something went wrong.")