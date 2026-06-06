import joblib
import pickle
import sys

def inspect_model(filepath, out):
    out.write(f"\n--- Inspecting {filepath} ---\n")
    try:
        model = joblib.load(filepath)
    except Exception as e:
        out.write(f"joblib failed: {e}. Trying pickle directly...\n")
        try:
            with open(filepath, 'rb') as f:
                model = pickle.load(f)
        except Exception as e2:
            out.write(f"pickle failed: {e2}\n")
            return

    out.write("Model Type: " + str(type(model)) + "\n")
    if type(model).__name__ == "Booster":
        out.write("Model is a raw LightGBM Booster.\n")
        out.write("Feature Names: " + str(model.feature_name()) + "\n")
        out.write("Feature Importances: " + str(model.feature_importance()) + "\n")

with open("model_info.txt", "w", encoding="utf-8") as out:
    inspect_model(r"c:\Users\82103\OneDrive\바탕 화면\프로젝트\aiSystemPro\lgbm_full_1시간뒤_정답_y_.pkl", out)
    inspect_model(r"c:\Users\82103\OneDrive\바탕 화면\프로젝트\aiSystemPro\lgbm_full_2시간뒤_정답_y_.pkl", out)
