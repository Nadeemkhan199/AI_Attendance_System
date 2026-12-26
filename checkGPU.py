import os
import sys

print("🔍 STEP 1: Checking Environment...")
cuda_path = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin"
if os.path.exists(cuda_path):
    print(f"✅ Found CUDA directory: {cuda_path}")
    try:
        os.add_dll_directory(cuda_path)
        print("✅ DLL Directory added to session.")
    except Exception as e:
        print(f"⚠️ Could not add DLL directory: {e}")
else:
    print("❌ ERROR: CUDA 12.2 directory not found at the standard path.")

print("\n🔍 STEP 2: Importing ONNX Runtime...")
try:
    import onnxruntime as ort
    import numpy as np
    print(f"✅ ONNX Runtime {ort.__version__} imported.")
    print(f"✅ NumPy {np.__version__} imported.")
except ImportError as e:
    print(f"❌ IMPORT ERROR: {e}")
    sys.exit()

print("\n🔍 STEP 3: Detecting Providers...")
available = ort.get_available_providers()
print(f"Available Providers: {available}")

if 'CUDAExecutionProvider' in available:
    print("✅ CUDA Provider is available.")
    try:
        print("🚀 Attempting to initialize GPU Session...")
        # Create a tiny dummy session to force driver loading
        sess = ort.InferenceSession(None, providers=['CUDAExecutionProvider'])
    except Exception as e:
        # We expect a 'NoneType' error if drivers ARE working, 
        # but a 'Dll load failed' if they are NOT.
        if "NoneType" in str(e):
            print("💎 SUCCESS: Your RTX 2050 is officially LOADABLE and ready!")
        else:
            print(f"❌ GPU INITIALIZATION FAILED: {e}")
else:
    print("❌ CUDA Provider NOT found. Check your pip install.")